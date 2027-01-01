"""Compare the results after a match with the apps of the EU-beta ELF.

Runs the original code through `native_app_oracle.py` beside
`arika/screens/native_results.py`: sounds, the fade, every sprite and text of
each frame, and what is chosen.
"""
import argparse
from pathlib import Path
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_results import c_versus_results
from menu_strip_oracle import bits
from native_app_oracle import (
    FADE_STATE, FADE_VALUE, PLAYER_SIZE, PLAYERS, c_native_app)
from options_menu_oracle import (
    BUTTONS, FONT_VTABLE)
from select_oracle import (
    DEFAULT_OPTIONS, FIRST_PLAYER, RESET_PLAYERS, SECOND_PLAYER, SET_OPTIONS)
from summoning_oracle import NEW_SAVE, TEXTS, compare_commands

VERSUS, VERSUS_SIZE = 0x40FF50, 0x1700
WINNER, DRAWS, ANSWER, GAME_MODE = 0x4FE3A4, 0x4FE3BC, 0x4FE3C8, 0x32A5E0
WINS_OF = PLAYERS + 45                      # 0x3EC700


class c_native_versus(c_native_app):
    """App 38: who won, how often, and what comes next."""

    SYSTEM = {**c_native_app.SYSTEM, 2: ('balls', 64, 64),
              3: ('marks', 128, 128), 10: ('result', 512, 512)}

    def __init__(self, elf, winner=0, wins=(1, 0), draws=0):
        super().__init__(elf)
        ee, nothing = self.m_ee, lambda *_: 0
        ee.m_stubs.update({
            0x2D12C0: nothing, 0x2CF740: lambda *_: 0xF0A000,
            0x372530: lambda *_: 1, 0x2E4B30: lambda *_: 0xF0B000,
            0x2E5E50: nothing,      # the counts of the arcade's edge
            GAME_MODE: lambda *_: 3,
            **{address: self._button(name)
               for name, address in BUTTONS.items()}})
        font = self.allocate(0x40)
        ee.write_int(font, FONT_VTABLE, 4)
        for offset in (4, 8):
            ee.write_int(font + offset, bits(24.0), 4)
        ee.call(0x338BF0, font, floats=(0.75,))
        for start in (0x4E1710, 0x4D9A30, TEXTS):
            ee.call(start)
        ee.call(NEW_SAVE)
        ee.call(SET_OPTIONS, ee.call(DEFAULT_OPTIONS))
        ee.write_int(0x4FE50E, 1, 1)

        def before():
            ee.call(RESET_PLAYERS)
            ee.call(FIRST_PLAYER, 0, 0)
            ee.call(SECOND_PLAYER)
            ee.write_int(WINNER, winner, 1)
            ee.write_int(DRAWS, draws, 1)
            for player in range(2):
                ee.write_int(WINS_OF + PLAYER_SIZE * player, wins[player], 1)
            ee.call(0x3546A0)
            ee.write_int(FADE_STATE, 0, 1)          # the match is in sight
            ee.write_int(FADE_VALUE, 0, 4)
            ee.call(0x2C08A0, 4, 30, floats=(-1.0, 0.5))    # app 28, 0x40BB00
        self.begin(VERSUS, VERSUS_SIZE, 0, before)

    def _button(self, name):
        """Pad 2 stands for both."""
        return lambda pad, *_: int(any(
            name in pressed for which, pressed in enumerate(self.m_pressed)
            if pad in (which, 2)))

    def shade(self):
        return self.floats(FADE_VALUE + 0x60, 1)[0]

    def answer(self):
        return self.m_ee.read(ANSWER, 1)[0]


def compare_versus(elf, pads, **options):
    """Feed the same buttons to both; returns the answer and the frames."""
    native, model = c_native_versus(elf, **options), c_versus_results(
        **options)
    for frame, (first, second) in enumerate(pads):
        where = 'frame %d after %s and %s' % (frame, first, second)
        sounds = native.step(first, second), model.step(first, second)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        fades = [(one.fade(), one.shade()) for one in (native, model)]
        if any(abs(one - two) > 1e-4 for one, two in zip(*fades)):
            raise AssertionError('ELF divergence in a fade, %s: %r != %r' % (
                where, *fades))
        if native.m_ended != (model.m_result is not None):
            raise AssertionError('ELF divergence in the end, %s: %r, %r' % (
                where, native.m_ended, model.m_result))
        if native.m_ended:
            return native.answer(), model.m_result, frame + 1
        compare_commands(native.draw(), model.draw(), where)
    return None, None, len(pads)


def random_pads(chooser, frames):
    """Presses of both players with rests in between."""
    def one():
        out = [()] * chooser.randrange(0, 160)
        while len(out) < frames:
            out.append((chooser.choice((
                'confirm', 'cancel', 'up', 'down', 'up', 'down', 'start')),))
            out += [()] * chooser.choice((0, 0, 1, 7, 30))
        return out[:frames]
    return list(zip(one(), one()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--runs', type=int, default=20)
    options = parser.parse_args()
    elf, chooser = options.elf.read_bytes(), random.Random(1)
    for run in range(options.runs):
        print(run, compare_versus(
            elf, random_pads(chooser, 700), winner=run % 3,
            wins=(chooser.randrange(100), chooser.randrange(100)),
            draws=chooser.randrange(100)))


if __name__ == '__main__':
    main()
