#!/usr/bin/env python3
"""Trace the scalar native MOT2 clock, without the pose/callback backend."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys
from arika.formats.models import require, parse_motions
from arika.formats.cht import parse_cht,load_banks,lookup,resolve
from arika.formats.importing import write_output
from arika.rules import c_native_clock


ACTIVE=0x01000000
PAUSED=0x04000000
DIRTY=0x02000000
WRAPPED=0x08000000
REVERSE=0x00020000
LOOP=0x00010000


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cht');p.add_argument('output')
    p.add_argument('--id',type=int,required=True);p.add_argument('--variant',type=int,default=0)
    p.add_argument('--bank',action='append',required=True);p.add_argument('--duration',type=float,required=True)
    p.add_argument('--rate',type=int,default=60);p.add_argument('--speed',type=float,default=1)
    p.add_argument('--start-frame',type=float,default=0);p.add_argument('--end-frame',type=float,default=-1)
    p.add_argument('--blend',type=float,default=0);p.add_argument('--stop-after',type=float,default=-1)
    p.add_argument('--reverse',action='store_true');p.add_argument('--loop',action='store_true')
    args=p.parse_args()
    try:
        require(math.isfinite(args.duration) and 0<args.duration<=600,'duration must be in (0,600]')
        require(args.rate in (25,30,50,60,100,120),'unsupported clock rate')
        banks=load_banks(args.bank);cht=parse_cht(Path(args.cht).read_bytes())
        binding=resolve(lookup(cht,args.id,args.variant),banks)
        require(binding['status']=='resolved','unresolved clock motion: '+binding['status'])
        binding.update(motion_id=args.id,cht_sha256=cht['source_sha256'])
        motion=parse_motions(Path(binding['package']).read_bytes())['motions'][binding['package_index']]
        clock=c_native_clock(motion['fps'],motion['frame_count'],args.start_frame,args.end_frame,args.speed,
            args.blend,args.reverse,args.loop,args.stop_after,motion['channel_counts'][2])
        samples=[dict(tick=0,wall_time=0,**clock.snapshot())]
        for tick in range(1,math.ceil(args.duration*args.rate)+1):
            samples.append(dict(tick=tick,wall_time=tick/args.rate,**clock.step(1/args.rate)))
        result=dict(format='ARIKA_NATIVE_SEGMENT_CLOCK',motion_binding=binding,sample_rate=args.rate,
            motion_timing=dict(fps=motion['fps'],frame_count=motion['frame_count'],frame_period=clock.m_frame_period,
                scale_channels=motion['channel_counts'][2]),
            setup=dict(start_frame=args.start_frame,end_frame=args.end_frame,speed=args.speed,blend=args.blend,
                stop_after=args.stop_after,reverse=args.reverse,loop=args.loop),
            samples=samples,initialization_tick=clock.m_initialization_tick,
            scope='Scalar clock only: fresh segment setup before tick 1, including the zero-timer/zero-range setup update. Native pose blending, callbacks, motion lists and action-startup orchestration are not simulated. Blend weight is the scalar countdown coefficient.')
        write_output(args.output,json.dumps(result,indent=2).encode(),[args.cht]+[b['path'] for b in banks.values()])
        print('Wrote '+args.output)
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,struct.error) as error:
        print('error: '+str(error),file=sys.stderr);return 1
    return 0


if __name__=='__main__':sys.exit(main())
