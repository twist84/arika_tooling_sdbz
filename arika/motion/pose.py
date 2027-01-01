#!/usr/bin/env python3
"""Sample the native per-bone blend structure with an isolated segment clock.

The blending itself is in Rust (`arika-rs/arika_rules/src/pose.rs`).
"""
import argparse
import copy
import json
import math
from pathlib import Path
import struct
import sys
from arika.formats import models
from arika.formats.models import require
from arika.motion.clock import c_native_clock
from arika.formats.cht import parse_cht,load_banks,lookup,resolve
from arika.formats.face_player import f32,sample_program
from arika.motion.actions import sample_hands
from arika.formats.importing import write_output
from arika.rules import c_native_pose


def sample_pose(model,package,motion,duration,rate,blend=.17,speed=1,reverse=False,loop=False):
    require(math.isfinite(duration) and 0<duration<=60,'pose duration must be in (0,60] seconds')
    require(rate in (25,30,50,60,100,120),'unsupported pose rate')
    rest={n['name']:{p:list(map(f32,n[p])) for p in ('translation','rotation','scale')} for n in model['nodes']}
    player=c_native_pose(rest,{b['name']:b['flags'] for b in package['bones']})
    clock=c_native_clock(motion['fps'],motion['frame_count'],speed=speed,blend=blend,reverse=reverse,loop=loop,
        scale_channels=motion['channel_counts'][2])
    state=clock.snapshot();left=right=0
    if clock.m_initialization_tick:
        state=clock.m_initialization_tick
        if state['advanced']:
            player.apply(motion,state['sample_time'],state['blend_weight'],state['blend_remaining']>0)
            hand=sample_hands(motion,[state['sample_time']],initial=(left,right))[0]
            left,right=hand['left'],hand['right']
    samples=[dict(time=0,clock=state,pose=copy.deepcopy(player.m_pose),hands=[left,right])]
    for tick in range(1,math.ceil(duration*rate)+1):
        state=clock.step(1/rate)
        if state['advanced']:
            if state['wrap_fraction'] is not None:
                player.apply(motion,state['end_time'],state['blend_weight'],state['blend_remaining']>0,
                    second_time=state['start_time'],fraction=state['wrap_fraction'])
            else:player.apply(motion,state['sample_time'],state['blend_weight'],state['blend_remaining']>0)
            hand=sample_hands(motion,[state['sample_time']],initial=(left,right))[0]
            left,right=hand['left'],hand['right']
        samples.append(dict(time=tick/rate,clock=state,pose=copy.deepcopy(player.m_pose),hands=[left,right]))
    return samples


def synthetic_motion(samples,rate):
    times=[s['time'] for s in samples];nodes=[]
    for name in samples[0]['pose']:
        if name=='HandAni':continue
        nodes.append(dict(name=name,tracks={p:dict(times=times,values=[s['pose'][name][p] for s in samples]) for p in ('translation','rotation','scale')}))
    nodes.append(dict(name='HandAni',tracks=dict(translation=dict(times=times,values=[[s['hands'][0],0,s['hands'][1]] for s in samples]))))
    return dict(name='native_pose_blend',fps=rate,frame_count=len(samples),duration=times[-1]+1/rate,last_frame_time=times[-1],nodes=nodes)


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for command in ('sample','animate'):
        q=sub.add_parser(command);q.add_argument('cht');q.add_argument('output');q.add_argument('--model',required=True)
        q.add_argument('--id',type=int,required=True);q.add_argument('--variant',type=int,default=0);q.add_argument('--bank',action='append',required=True)
        q.add_argument('--duration',type=float,required=True);q.add_argument('--rate',type=int,default=60)
        q.add_argument('--blend',type=float,default=.17);q.add_argument('--speed',type=float,default=1);q.add_argument('--reverse',action='store_true')
        q.add_argument('--loop',action='store_true')
        if command=='animate':q.add_argument('--textures')
    args=p.parse_args()
    try:
        banks=load_banks(args.bank);cht=parse_cht(Path(args.cht).read_bytes());binding=resolve(lookup(cht,args.id,args.variant),banks)
        require(binding['status']=='resolved','unresolved pose motion: '+binding['status'])
        package=models.parse_motions(Path(binding['package']).read_bytes());motion=package['motions'][binding['package_index']]
        model=models.parse_model(Path(args.model).read_bytes())
        samples=sample_pose(model,package,motion,args.duration,args.rate,args.blend,args.speed,args.reverse,args.loop)
        metadata=dict(format='ARIKA_NATIVE_POSE',motion_binding=binding,model_sha256=model['source_sha256'],
            cht_sha256=cht['source_sha256'],motion_id=args.id,sample_rate=args.rate,blend=args.blend,speed=args.speed,reverse=args.reverse,loop=args.loop,
            scope='Isolated segment from model rest pose, including two-source loop-gap blending. Host trig/IEEE float32 approximate EE math; full action startup, root motion and contextual binding are not simulated. HandAni retains discrete clamped-time preview sampling.')
        inputs=[args.cht,args.model]+[b['path'] for b in banks.values()]
        if args.command=='sample':write_output(args.output,json.dumps(dict(metadata,samples=samples),indent=2).encode(),inputs)
        else:
            from arika.formats.face_bake import bake_gltf
            texture=args.textures or (Path(args.model).with_suffix('.pix') if Path(args.model).with_suffix('.pix').exists() else None)
            require(all(Path(args.output).resolve()!=Path(path).resolve() for path in inputs),'output must differ from inputs')
            playback=sample_program([],samples[-1]['time'],args.rate,blink=False)
            playback['native_pose']=metadata;playback['motion_binding']=binding
            print(json.dumps(bake_gltf(model,playback,args.output,texture,synthetic_motion(samples,args.rate),name='native_pose_%d_%d'%(args.id,args.variant),auto_hands=True)))
        print('Wrote '+args.output)
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,struct.error) as error:
        print('error: '+str(error),file=sys.stderr);return 1
    return 0


if __name__=='__main__':sys.exit(main())
