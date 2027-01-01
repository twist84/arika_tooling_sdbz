#!/usr/bin/env python3
"""Trace automatic common-action startup and scalar clock carry."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys
from arika.motion.actions import common_tables
from arika.rules import c_action,startup_control
from arika.formats.cht import parse_cht,load_banks,lookup,resolve
from arika.formats.face_player import f32
from arika.formats.models import parse_motions,require
from arika.formats.importing import write_output


def startup_settings(record,blend_request):
    return dict(speed=f32(record['speed']),start_frame=f32(record['start_frame']),end_frame=f32(record['end_frame']),
        blend_request=f32(blend_request),stop_after=-1.,flags=0)


def load_action(elf,cht_path,bank_specs,slot):
    tables=common_tables(Path(elf).read_bytes())
    action=next((a for a in tables['actions'] if a['slot']==slot),None)
    require(action is not None,'common action slot is empty or out of range')
    cht=parse_cht(Path(cht_path).read_bytes());banks=load_banks(bank_specs);cache={};segments={};index=0
    while index not in segments:
        control=startup_control(action['records'],index);record=action['records'][index]
        binding=resolve(lookup(cht,record['motion_id'],record['variant']),banks)
        require(binding['status']=='resolved','unresolved action motion: '+binding['status'])
        path=binding['package']
        if path not in cache:cache[path]=parse_motions(Path(path).read_bytes())
        segments[index]=dict(record=record,package=cache[path],motion=cache[path]['motions'][binding['package_index']],binding=binding,control=control)
        if control['segment'] is None:break
        index=control['segment']
    plan=dict(format='ARIKA_COMMON_ACTION_STARTUP',action_slot=slot,elf_sha256=tables['elf_sha256'],
        cht_sha256=cht['source_sha256'],segments=[dict(segment=i,record=s['record'],binding=s['binding'],control=s['control']) for i,s in segments.items()],
        scope='Common defaults with resolved CHT names; supported automatic transition and scalar startup/carry only. Initial blend is caller input. No gameplay callbacks, overrides, root transforms, contextual binding, or pose evaluation.')
    return plan,segments,[elf,cht_path]+[b['path'] for b in banks.values()]


class c_action_clock(c_action):
    """Also keeps what began, and tells `on_evaluate` of each pose."""

    def __new__(cls,segments,initial_blend=0,on_evaluate=None):
        return super().__new__(cls,segments,initial_blend)

    def __init__(self,segments,initial_blend=0,on_evaluate=None):
        self.m_segments=segments;self.m_events=[];self.m_on_evaluate=on_evaluate
        self._note()

    def _note(self):
        for index,reason,carry,blend,state in self.m_began:
            self.m_events.append(dict(segment=index,reason=reason,carry_in=carry,
                settings=startup_settings(self.m_segments[index]['record'],blend),
                clock_setup=state,clears_previous_bridge=True))

    def step(self,delta):
        self.go_on(delta)
        # Native pose dispatch precedes terminal cleanup/completion callback.
        for index,state,blends in self.m_ticks if self.m_on_evaluate is not None else ():
            self.m_on_evaluate(index,dict(state,pose_dispatch='helper' if blends else 'animated_channels'))
        self._note()
        return self.snapshot()

    def snapshot(self):
        return dict(segment=self.m_index,finished=self.m_finished,carry=self.m_carry,clock=self.m_state,
            event_count=len(self.m_events))


def sample_action(segments,duration,rate,initial_blend=0):
    require(math.isfinite(duration) and 0<duration<=60,'action duration must be in (0,60]')
    require(rate in (25,30,50,60,100,120),'unsupported action sample rate')
    player=c_action_clock(segments,initial_blend);samples=[dict(time=0,**player.snapshot())]
    for tick in range(1,math.ceil(duration*rate)+1):samples.append(dict(time=tick/rate,**player.step(1/rate)))
    return samples,player.m_events


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for command in ('plan','sample'):
        p=sub.add_parser(command);p.add_argument('elf');p.add_argument('cht');p.add_argument('output')
        p.add_argument('--slot',type=int,required=True);p.add_argument('--bank',action='append',required=True)
        if command=='sample':
            p.add_argument('--duration',type=float,required=True);p.add_argument('--rate',type=int,default=60)
            p.add_argument('--initial-blend',type=float,default=0)
    args=parser.parse_args()
    try:
        plan,segments,inputs=load_action(args.elf,args.cht,args.bank,args.slot)
        if args.command=='sample':
            samples,events=sample_action(segments,args.duration,args.rate,args.initial_blend)
            plan.update(samples=samples,events=events,sample_rate=args.rate,initial_blend=args.initial_blend)
        write_output(args.output,json.dumps(plan,indent=2).encode(),inputs);print('Wrote '+args.output)
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,struct.error) as error:
        print('error: '+str(error),file=sys.stderr);return 1
    return 0


if __name__=='__main__':sys.exit(main())
