"""Compare the stage select and the ladder with apps 13 and 12 of the ELF.

Runs the original code through `native_app_oracle.py` beside
`arika/screens/native_stage_select.py` and compares sounds, the fade and every
sprite of each frame.
"""
import argparse
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_select_data import FIGHTERS
from arika.screens.native_stage_select import (
    OPPONENTS, PLACE_OF, c_native_ladder_screen, c_native_stage_select_screen)
from native_app_oracle import c_native_app
from select_oracle import (
    DEFAULT_OPTIONS, FIGHTERS_3D, FIRST_PLAYER, MODE, QUIET, RESET_PLAYERS,
    SECOND_PLAYER, SET_OPTIONS, SOUND_BANK, UNLOCKED, random_pads)
from summoning_oracle import NEW_SAVE, NEXT_APP, TEXTS, compare_commands

LADDER, STAGES, APP_SIZE = 0x3F5EC0, 0x3F66C0, 0x80
STAGE_UNLOCKED, RANDOM, CLOCK = 0x381F30, 0x190450, 0x1BF1F0
OPPONENT, CURRENT, STAGE, JOINED = 0x3EC280, 0x3EBA80, 0x3EC330, 0x3EB470
FLICKER = 0x4FE50E


class c_native_stages(c_native_app):
    """Either screen, with the parts of the game that lead to it given."""

    def __init__(self, elf, ladder=None, unlocked=False, second=False,
                 player=0, roll=lambda: 500):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next = None
        clock = self.allocate(16)
        ee.write_float(clock + 4, 1 / 60)
        ee.m_stubs.update({
            NEXT_APP: lambda _app, number, *_: setattr(self, 'm_next', number),
            MODE: lambda *_: 1, UNLOCKED: lambda *_: 1,
            STAGE_UNLOCKED: lambda *_: int(unlocked),
            RANDOM: lambda *_: roll() << 5, CLOCK: lambda *_: clock,
            JOINED: lambda *_: 2,
            FIGHTERS_3D: lambda *_: 0xF0A000, SOUND_BANK: lambda *_: 0xF0B000,
            **{address: lambda *_: 0 for address in QUIET}})
        if ladder:
            opponents, current, stage = ladder
            ee.m_stubs.update({
                OPPONENT: lambda _player, index, *_: opponents[index],
                CURRENT: lambda *_: current, STAGE: lambda *_: stage})
        ee.call(TEXTS)
        ee.call(NEW_SAVE)
        ee.call(SET_OPTIONS, ee.call(DEFAULT_OPTIONS))
        ee.write(FLICKER, b'\1')

        def before():
            ee.call(RESET_PLAYERS)
            ee.call(FIRST_PLAYER, player, 0)
            if second:
                ee.call(SECOND_PLAYER)
        self.begin(LADDER if ladder else STAGES, APP_SIZE, player, before)

    def result(self):
        return 'match' if self.m_ended else None


def compare_stages(native, model, pads):
    """Feed the same buttons to both; return (result, frames, commands)."""
    commands = 0
    for frame, (first, second) in enumerate(pads):
        where = 'frame %d after %s and %s' % (frame, first, second)
        sounds = native.step(first, second), model.step(first, second)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        if native.result() != model.m_result:
            raise AssertionError('ELF divergence in the end, %s: %r != %r' % (
                where, native.result(), model.m_result))
        if model.m_result:
            return model.m_result, frame + 1, commands
        lists = native.draw(), model.draw()
        compare_commands(*lists, where)
        commands += len(lists[0])
    return None, len(pads), commands


def random_run(elf, seed, frames):
    """The ladder for even seeds, the stage select for odd ones."""
    chooser = random.Random(seed)
    unlocked, player = bool(seed & 2), seed >> 2 & 1
    if seed & 1:
        second = chooser.random() < 0.7
        rolls = [random.Random(seed) for _ in range(2)]
        native, model = (lambda: rolls[0].randrange(1000),
                         lambda: rolls[1].randrange(1000))
        pair = (c_native_stages(elf, None, unlocked, second, player, native),
                c_native_stage_select_screen(
                    1 - player if second else 2, unlocked, model))
    else:
        stages = [stage for stage in PLACE_OF if stage]
        ladder = (chooser.choices(sorted(FIGHTERS), k=OPPONENTS),
                  chooser.randrange(OPPONENTS), chooser.choice(stages))
        pair = (c_native_stages(elf, ladder, unlocked, False, player),
                c_native_ladder_screen(*ladder, unlocked, player))
    return compare_stages(*pair, random_pads(chooser, frames))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--first', type=int, default=0)
    parser.add_argument('--runs', type=int, default=8)
    parser.add_argument('--frames', type=int, default=600)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    for seed in range(arguments.first, arguments.first + arguments.runs):
        print(seed, *random_run(elf, seed, arguments.frames), flush=True)


if __name__ == '__main__':
    main()
