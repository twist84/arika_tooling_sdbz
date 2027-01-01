"""Compare the memory card dialogs with the original code of the EU-beta ELF.

Runs the loading dialog (0x404540), both ways of saving to one card (0x410E60,
0x411FA0) and the dialog after changing cards (0x4031E0) beside
`arika/screens/native_memory_card.py`. Every sprite, text and sound, the answer
and the Auto-Save flags are compared in each frame. The ELF is supplied
locally.

Replaced on top of `native_app_oracle.py`: the memory card library, whose
answers come from a second `c_memory_cards`, and packing the save.
"""
import argparse
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_memory_card import (
    CONDITIONS, c_load_dialog, c_memory_cards, c_save_all_dialog,
    c_save_dialog)
from native_app_oracle import c_native_app
from summoning_oracle import compare_commands

TEXTS, DRAW_WINDOW = 0x3A2780, 0x346930
AUTO_SAVE, KNOWN = 0x4FD940, 0x4FD944
KINDS = 'load', 'save', 'save slot', 'save all'
SIZE = 0x410


class c_native_dialog(c_native_app):
    """One original dialog with a stand-in for the cards."""

    def __init__(self, elf, kind, cards, player=0, slot=0, closed=(),
                 changed=(), quiet=False):
        super().__init__(elf)
        ee, self.m_cards, self.m_kind = self.m_ee, cards, kind
        nothing = lambda *_: 0
        for address in (0x32D170, 0x32CFC0, 0x32CCD0, 0x32D620, 0x32D630,
                        0x32CBB0, 0x32CCB0, 0x32D3D0, 0x405460, 0x32FFE0,
                        0x33A030):
            ee.m_stubs[address] = nothing
        ee.m_stubs.update({
            0x32D610: lambda *_: 1, 0x32CCC0: lambda *_: 1,
            0x3302B0: self._present, 0x330320: self._present,
            0x330390: self._check,
            0x3305A0: self._operation('create', 10),
            0x3307A0: self._operation('overwrite', 10),
            0x330910: self._operation('load', 10),
            0x330AE0: self._operation('format', 6)})
        ee.call(TEXTS)
        ee.write_int(AUTO_SAVE, int(cards.m_auto_save), 1)
        ee.write_int(KNOWN, sum(1 << slot for slot in cards.m_known), 1)
        self.m_app = self.allocate(SIZE)
        self.m_answer = self.allocate(16, 0)
        if kind == 'load':
            ee.call(0x404480, self.m_app)
            mask = self.allocate(16, 0)
            ee.write_int(mask, sum(
                1 << slot for slot in (0, 1) if slot not in closed), 1)
            ee.call(0x404540, self.m_app, player, 1, mask if closed else 0)
        elif kind == 'save all':
            ee.call(0x403110, self.m_app)
            mask = self.allocate(16, 0)
            ee.write_int(mask, sum(1 << slot for slot in changed), 1)
            ee.call(0x4031E0, self.m_app, player, mask, int(quiet))
        else:
            ee.call(0x410E60 if kind == 'save' else 0x411FA0, self.m_app)
            ee.call(0x410F30, self.m_app, player)
            if kind == 'save slot':
                ee.call(0x412140, self.m_app, slot)

    def _present(self, _library, slot, result, *_):
        present = self.m_cards.present(slot & 0xFF)
        if present is None:
            return 0
        self.m_ee.write_int(result & 0xFFFFFFFF, int(present), 4)
        return 1

    def _check(self, _library, slot, _size, exists, *_):
        answer = self.m_cards.check(slot & 0xFF)
        if answer is None:
            return 0
        self.m_ee.write_int(exists & 0xFFFFFFFF, int(answer[1]), 4)
        self.m_ee.write_int(self.m_ee.m_registers[8] & 0xFFFFFFFF, answer[0],
                            4)
        return 1

    def _operation(self, name, register):
        def run(_library, slot, *_):
            data = () if name in ('load', 'format') else ('data',)
            code = getattr(self.m_cards, name)(slot & 0xFF, *data)
            if code is None:
                return 0
            self.m_ee.write_int(
                self.m_ee.m_registers[register] & 0xFFFFFFFF, code, 4)
            return 1
        return run

    def step(self, pressed=()):
        self.m_pressed, self.m_sounds = (tuple(pressed),) * 2, []
        ee = self.m_ee
        if self.m_kind == 'load':
            over = ee.call(0x404660, self.m_app, self.m_answer)
        elif self.m_kind == 'save all':
            over = ee.call(0x403350, self.m_app)
        else:
            over = ee.call(ee.word(ee.word(self.m_app + 0x400) + 8),
                           self.m_app)
        self.m_ended = bool(over & 0xFF)
        return tuple(self.m_sounds)

    def draw(self):
        self.m_out = []
        self.m_ee.call(DRAW_WINDOW, self.m_app + 0x10)
        return self.m_out

    def state(self):
        ee = self.m_ee
        return (self.m_ended, ee.read(AUTO_SAVE, 1)[0] & 1,
                ee.read(KNOWN, 1)[0] & 3, bool(ee.read(self.m_answer, 1)[0]))


def model_dialog(kind, cards, player=0, slot=0, closed=(), changed=(),
                 quiet=False):
    data = 'data', 'data'
    if kind == 'load':
        return c_load_dialog(cards, player, closed)
    if kind == 'save all':
        return c_save_all_dialog(cards, data, player, changed, quiet)
    return c_save_dialog(cards, data, player,
                         None if kind == 'save' else slot)


def compare_dialog(elf, kind, make_cards, presses, changes=(), **options):
    """Run both to the end; returns the texts that were seen."""
    both = make_cards(), make_cards()
    native = c_native_dialog(elf, kind, both[0], **options)
    model = model_dialog(kind, both[1], **options)
    changes, seen = dict(changes), []
    for frame, pressed in enumerate(presses):
        for cards in both:                  # somebody swaps a card
            if frame in changes:
                slot, condition = changes[frame]
                cards.m_conditions[slot] = condition
        where = '%s %r, frame %d after %s' % (kind, options, frame, pressed)
        sounds = native.step(pressed), model.step(pressed)
        state = native.state(), (
            model.done(), int(both[1].m_auto_save),
            sum(1 << slot for slot in both[1].m_known),
            getattr(model, 'm_loaded', False))
        if sounds[0] != sounds[1] or state[0] != state[1]:
            raise AssertionError('ELF divergence in %s: %r != %r' % (
                where, (sounds[0], state[0]), (sounds[1], state[1])))
        out = []
        model.draw(out)
        compare_commands(native.draw(), out, where)
        text = tuple(item[4] for item in out if item[0] == 'text')
        if text and text not in seen:
            seen.append(text)
        if model.done():
            break
    if both[0].m_conditions != both[1].m_conditions:
        raise AssertionError('the cards differ in ' + where)
    return seen, model.done()


def random_run(elf, seed, frames=900):
    """A dialog with random cards, faults, swaps and buttons."""
    chooser = random.Random(seed)
    kind = KINDS[seed % len(KINDS)]
    conditions = [chooser.choice(CONDITIONS) for _slot in range(2)]
    faults = {name for name in ('check', 'create', 'overwrite', 'load',
                                'format') if chooser.random() < 0.15}
    waits = {name: chooser.choice((0, 1, 5, 12)) for name in (
        'present', 'check', 'create', 'overwrite', 'load', 'format')}
    known = {slot for slot in range(2) if chooser.random() < 0.5}
    automatic = chooser.random() < 0.85

    def make_cards():
        cards = c_memory_cards(conditions, waits=waits)
        cards.m_faults, cards.m_known = set(faults), set(known)
        cards.m_auto_save = automatic
        return cards

    options = {'player': chooser.randrange(2)}
    if kind == 'load':
        options['closed'] = chooser.choice(((), (), (0,), (1,)))
    elif kind == 'save slot':
        options['slot'] = chooser.randrange(2)
    elif kind == 'save all':
        options['changed'] = chooser.choice(((0,), (1,), (0, 1), ()))
        options['quiet'] = chooser.random() < 0.5
    presses = []
    while len(presses) < frames:
        presses += [()] * chooser.choice((0, 1, 8, 20))
        presses.append((chooser.choice((
            'confirm', 'confirm', 'confirm', 'up', 'down', 'cancel')),))
    changes = {chooser.randrange(frames): (
        chooser.randrange(2), chooser.choice(CONDITIONS))
        for _ in range(chooser.choice((0, 0, 2, 6)))}
    return (kind,) + compare_dialog(
        elf, kind, make_cards, presses[:frames], changes, **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--runs', type=int, default=40)
    parser.add_argument('--first', type=int, default=0)
    parser.add_argument('--frames', type=int, default=900)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    texts = set()
    for seed in range(arguments.first, arguments.first + arguments.runs):
        kind, seen, done = random_run(elf, seed, arguments.frames)
        texts |= {text[0] for text in seen}
        print(seed, kind, 'done' if done else 'open', len(seen), flush=True)
    print('%d different messages' % len(texts))
    for text in sorted(texts):
        print('   ', text)


if __name__ == '__main__':
    main()
