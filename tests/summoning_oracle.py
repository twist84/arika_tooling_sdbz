"""Compare the Dragon Summoning model with app 44 of the EU-beta ELF.

Runs the original code through `native_app_oracle.py` beside
`arika/screens/native_summoning.py` and compares sounds, the fade, every sprite
and text of each frame, and where the screen leads.
"""
import argparse
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_cards import SKILL_PLACES, c_card
from arika.screens.native_card_data import ALL_BALLS, FIGHTERS, OWN_ICONS
from arika.screens.native_summoning import c_native_summoning_screen
from native_app_oracle import CARDS, CARD_SIZE, c_native_app
from options_menu_oracle import _same

APP, APP_SIZE = 0x41D230, 0x80
NEXT_APP, NEW_SAVE, TEXTS = 0x3DFB00, 0x32CB10, 0x3A2780
RESULTS = {0x2A: 'menu', 0x2B: 'wish'}
OPEN_DIALOG, DIALOG_DONE, CLOSE_DIALOG, DRAW_DIALOG = (
    0x404540, 0x404660, 0x404B30, 0x404B20)
DIALOG_VTABLE = 996             # its place in the dialog object (0x41DC2C)


class c_native_summoning(c_native_app):
    """The original screen with the given cards in the save."""

    def __init__(self, elf, cards=()):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next, self.m_dialog = None, False
        self.m_read = False         # whether the last dialog read a save
        ee.m_stubs.update({
            NEXT_APP: lambda _app, number, *_: setattr(
                self, 'm_next', RESULTS[number]),
            0x404480: self._dialog, OPEN_DIALOG: self._open_dialog,
            DIALOG_DONE: self._dialog_done,
            CLOSE_DIALOG: lambda *_: 0, DRAW_DIALOG: lambda *_: 0,
        })
        ee.call(TEXTS)
        self.save(cards)
        self.begin(APP, APP_SIZE)

    def save(self, cards):
        self.m_ee.call(NEW_SAVE)
        for index, card in enumerate(cards):
            self.m_ee.write(CARDS + 4 + CARD_SIZE * index, card.pack())

    def _dialog(self, address, *_):
        """A dialog object whose destructor does nothing."""
        table = self.allocate(16)
        self.m_ee.write_int(table + 8, 0x111020, 4)
        self.m_ee.write_int(address + DIALOG_VTABLE, table, 4)
        return address

    def _dialog_done(self, _dialog, answer, *_):
        if self.m_dialog:
            return 0
        self.m_ee.write_int(answer, int(self.m_read), 1)
        return 1

    def _open_dialog(self, *_):
        self.m_dialog = True


def random_card(chooser):
    """A card with a plausible mix of skills, balls and points."""
    fighter = chooser.choice(tuple(FIGHTERS))
    letters = ''.join(chr(ord(letter) + 0xFEE0) for letter in
                      FIGHTERS[fighter] if letter.isalnum())
    bit = lambda count: 1 << chooser.randrange(count)
    card = c_card(
        name=letters[:chooser.randrange(1, 9)], fighter=fighter,
        level=chooser.randrange(9), points=chooser.randrange(1800),
        rank=chooser.randrange(8), extra=chooser.randrange(3),
        power=chooser.randrange(10 ** chooser.randrange(1, 13)),
        balls=chooser.choice((ALL_BALLS, chooser.randrange(127))),
        own_skills=chooser.randrange(1 << len(OWN_ICONS[fighter])),
        first_skills=chooser.choice((0, bit(20), bit(20) | bit(20))),
        second_skills=chooser.choice((0, bit(11))),
        third_skills=chooser.choice((0, bit(17), bit(17) | bit(17))),
        fourth_skills=chooser.choice((0, bit(17))))
    while card.skills() > SKILL_PLACES:         # more never fit on a card
        card.own_skills &= card.own_skills - 1
    return card


def random_presses(chooser, frames, leave=0.02):
    """Moves through the list with answers and rests in between."""
    presses = [()] * 45
    while len(presses) < frames:
        kind = chooser.random()
        if kind < leave:
            presses.append(('cancel',))
        elif kind < 2 * leave:
            presses.append(('select',))
        elif kind < 0.3:
            presses.append(('confirm',))
        elif kind < 0.7:
            presses.append((chooser.choice(('left', 'right', 'up', 'down')),))
        elif kind < 0.75:
            presses.append(tuple(chooser.sample(
                ('left', 'right', 'up', 'down', 'confirm'), 2)))
        presses += [()] * chooser.choice((0, 0, 1, 7, 30))
    return presses[:frames]


def compare_commands(native, model, where):
    """Raise with the first command that differs."""
    for index, pair in enumerate(zip(native, model)):
        if not _same(*pair):
            raise AssertionError(
                'ELF divergence in command %d, %s:\n %r\n %r' % (
                    (index, where) + pair))
    if len(native) != len(model):
        raise AssertionError('ELF divergence in length, %s: %d != %d' % (
            where, len(native), len(model)))


def compare_summoning(elf, cards, presses):
    """Feed the same buttons to both; return (result, frames, commands)."""
    native = c_native_summoning(elf, cards)
    model = c_native_summoning_screen(cards)
    commands = 0
    for frame, pressed in enumerate(presses):
        where = 'frame %d after %s' % (frame, sorted(pressed))
        sounds = native.step(pressed), model.step(pressed)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        if native.m_next != model.m_result:
            raise AssertionError('ELF divergence in the end, %s: %r != %r' % (
                where, native.m_next, model.m_result))
        if native.m_dialog != (('load', None) in model.m_events):
            raise AssertionError('ELF divergence in the dialog, ' + where)
        lists = native.draw(), model.draw()
        compare_commands(*lists, where)
        commands += len(lists[0])
        if native.m_dialog:
            native.m_dialog = False
            native.m_read = not native.m_read
            native.step(), native.draw()
            model.m_fade.update()
            for part in (model.m_row, model.m_heading):
                part.update(*((frozenset(),) if part is model.m_row else ()))
            model.loaded(cards if native.m_read else None)
            model.draw()
        if model.m_result:
            return model.m_result, frame + 1, commands
    return None, len(presses), commands


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--runs', type=int, default=8)
    parser.add_argument('--frames', type=int, default=400)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    for seed in range(arguments.runs):
        chooser = random.Random(seed)
        cards = [random_card(chooser) for _ in range(chooser.randrange(6))]
        print(seed, len(cards), *compare_summoning(
            elf, cards, random_presses(chooser, arguments.frames)))


if __name__ == '__main__':
    main()
