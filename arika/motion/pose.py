#!/usr/bin/env python3
"""Sample the native per-bone blend structure with an isolated segment clock."""
import argparse
import bisect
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


_THREE,_FOUR,_SIX,_EIGHT=(struct.Struct('<%df'%count) for count in (3,4,6,8))


CLOSE=f32(1e-5)
# These two run for each bone in each frame, so they round many at a time.
def lerp_vector(current,target,weight,three=_THREE.pack,back=_THREE.unpack):
    weight=f32(weight)
    if len(current)==len(target)==3:
        a,b,c,x,y,z=_SIX.unpack(_SIX.pack(*current,*target))
        x,y,z=back(three(x-a,y-b,z-c))
        x,y,z=back(three(x*weight,y*weight,z*weight))
        return list(back(three(a+x,b+y,c+z)))
    return [f32(f32(a)+f32(f32(f32(b)-f32(a))*weight)) for a,b in zip(current,target)]


def blend_quaternion(current,target,weight):
    weight=f32(weight);pack,unpack=_FOUR.pack,_FOUR.unpack
    a,b,c,d,x,y,z,w=_EIGHT.unpack(_EIGHT.pack(*current,*target))
    one,two,three,four=unpack(pack(b*y,a*x,c*z,d*w))
    dot=f32(f32(f32(one+two)+three)+four)
    if dot<0:
        dot=-dot;x,y,z,w=-x,-y,-z,-w
    old_weight=f32(1-weight);new_weight=weight
    if f32(1-dot)>f32(.001):
        angle=f32(math.acos(max(-1,min(1,dot))))
        denominator=f32(math.sin(angle))
        old_weight=f32(f32(math.sin(f32(angle*old_weight)))/denominator)
        new_weight=f32(f32(math.sin(f32(angle*weight)))/denominator)
    # The native near-parallel path does not normalize its linear result.
    a,b,c,d=unpack(pack(old_weight*a,old_weight*b,old_weight*c,old_weight*d))
    x,y,z,w=unpack(pack(new_weight*x,new_weight*y,new_weight*z,new_weight*w))
    return list(unpack(pack(x+a,y+b,z+c,w+d)))


def rounded(track):
    """The times of a track, those as floats, and its values as floats."""
    keys,values=track['times'],track['values']
    require(keys and len(keys)==len(values),'invalid pose track')
    return keys,list(map(f32,keys)),[list(map(f32,value)) for value in values]


def sample_native_track(track,time,path):
    return sample_rounded(*rounded(track),f32(time),path)


def sample_rounded(keys,singles,values,time,path):
    """The list it returns may be one of `values`: it is not to be changed."""
    index=0;factor=0.0
    if time>0:
        # Keys that are clearly over need no look.
        first=min(bisect.bisect_left(keys,time-1e-4),len(keys)-1)
        for j in range(first,len(keys)):
            key=keys[j]
            if abs(f32(singles[j]-time))<CLOSE:index=j;break
            if key>time:
                require(j>0,'track begins after requested positive time')
                index=j-1;factor=f32(f32(time-singles[index])/f32(singles[j]-singles[index]));break
            index=j
    if factor==0 or index==len(values)-1:return values[index]
    return blend_quaternion(values[index],values[index+1],factor) if path=='rotation' else lerp_vector(values[index],values[index+1],factor)


def apply_bone(current,target,rest,mask,weight,blend_active=True,scale_enabled=True):
    require(type(mask) is int and 0<=mask<=255,'invalid bone component flags')
    require(math.isfinite(weight) and 0<=weight<=1,'invalid pose blend coefficient')
    output=dict(current);weight=f32(weight)     # a path gets a new list below
    for bit,path in ((1,'translation'),(2,'rotation'),(4,'scale')):
        if not mask&bit or path=='scale' and not scale_enabled:continue
        fallback=[1,1,1] if path=='scale' else rest[path]
        value=target[path] if target is not None and path in target else fallback
        require(len(value)==(4 if path=='rotation' else 3) and all(map(math.isfinite,value)),'invalid pose component')
        if blend_active:
            output[path]=blend_quaternion(current[path],value,weight) if path=='rotation' else lerp_vector(current[path],value,weight)
        else:output[path]=list(map(f32,value))
    return output


def apply_bone_pair(current,first,second,rest,mask,fraction,weight,blend_active=True,scale_enabled=True):
    require(math.isfinite(fraction) and 0<=fraction<=1,'invalid source blend fraction')
    if first is None and second is None:
        return apply_bone(current,None,rest,mask,weight,blend_active,scale_enabled)
    # Missing first source reverses the native interpolation operands.
    base=second if first is None else first
    other=second if first is not None and second is not None else None
    mix=f32(1-f32(fraction)) if first is None else f32(fraction)
    mixed={}
    for bit,path in ((1,'translation'),(2,'rotation'),(4,'scale')):
        if not mask&bit or path=='scale' and not scale_enabled:continue
        fallback=[1.,1.,1.] if path=='scale' else rest[path]
        a=base.get(path,fallback);b=other.get(path,fallback) if other is not None else fallback
        mixed[path]=blend_quaternion(a,b,mix) if path=='rotation' else lerp_vector(a,b,mix)
    return apply_bone(current,mixed,rest,mask,weight,blend_active,scale_enabled)


class c_native_pose:
    def __init__(self,rest_pose,bone_flags):
        self.m_rest=copy.deepcopy(rest_pose)
        self.m_pose=copy.deepcopy(rest_pose)
        self.m_flags=dict(bone_flags)
        self.m_known={}             # by its id: a motion, and its tracks

    def _tracks(self,motion):
        """Of each bone that has some, rounded once and not in each frame."""
        known=self.m_known.get(id(motion))
        if known is None:           # the motion is held, so its id stays taken
            paths=[(1,'translation'),(2,'rotation')]
            if motion['channel_counts'][2]>0:paths.append((4,'scale'))
            known=self.m_known[id(motion)]=motion,{
                node['name']:{path:rounded(node['tracks'][path]) for bit,path in paths
                    if self.m_flags.get(node['name'],0)&bit}
                for node in motion['nodes'] if 'name' in node and node['name'] in self.m_pose}
            for tracks in known[1].values():
                for path,(_keys,_singles,values) in tracks.items():
                    require(all(len(value)==(4 if path=='rotation' else 3) and all(map(math.isfinite,value))
                        for value in values),'invalid pose component')
        return known[1]

    def pose(self):
        """The pose of now; its lists are never changed, only replaced."""
        return {name:dict(bone) for name,bone in self.m_pose.items()}

    def apply(self,motion,time,weight,blend_active=True,second_time=None,fraction=None):
        nodes=self._tracks(motion);time=f32(time)
        if second_time is not None:second_time=f32(second_time)
        for name,current in self.m_pose.items():
            mask=self.m_flags.get(name,0)
            if not mask&7:continue
            source=nodes.get(name)
            target=None if source is None else {
                p:sample_rounded(*track,time,p) for p,track in source.items()}
            if second_time is None and not blend_active and target is not None:
                self.m_pose[name]={**current,**target}
            elif second_time is None:
                self.m_pose[name]=apply_bone(current,target,self.m_rest[name],mask,weight,blend_active,
                    motion['channel_counts'][2]>0)
            else:
                second=None if source is None else {
                    p:sample_rounded(*track,second_time,p) for p,track in source.items()}
                self.m_pose[name]=apply_bone_pair(current,target,second,self.m_rest[name],mask,fraction,weight,
                    blend_active,motion['channel_counts'][2]>0)
        return self.pose()

    def apply_sources(self,first_motion,first_time,second_motion,second_time,fraction,weight,blend_active=True):
        first_nodes={n['name']:n for n in first_motion['nodes'] if 'name' in n}
        second_nodes={n['name']:n for n in second_motion['nodes'] if 'name' in n}
        scale=second_motion['channel_counts'][2]>0
        require(not scale or first_motion['channel_counts'][2]>0,'mixed scale-channel transition is unsupported')
        for name,current in self.m_pose.items():
            mask=self.m_flags.get(name,0)
            if not mask&7:continue
            def target(nodes,time):
                source=nodes.get(name)
                return {p:sample_native_track(source['tracks'][p],time,p) for bit,p in ((1,'translation'),(2,'rotation'),(4,'scale'))
                    if mask&bit and (p!='scale' or scale)} if source else None
            self.m_pose[name]=apply_bone_pair(current,target(first_nodes,first_time),target(second_nodes,second_time),
                self.m_rest[name],mask,fraction,weight,blend_active,scale)
        return self.pose()

    def apply_animated(self,motion,time):
        # 0x1B0C30 walks the animated channel forward map; constants are untouched.
        for node in motion['nodes']:
            name=node.get('name')
            if name not in self.m_pose:continue
            for path,track in node['tracks'].items():
                if path in ('translation','rotation','scale') and track['animated']:
                    self.m_pose[name][path]=sample_native_track(track,time,path)
        return self.pose()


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
