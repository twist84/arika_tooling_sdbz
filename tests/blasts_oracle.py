"""Run the flight of a ki blast of the original beside `arika/fight/blasts.py`.

The launch (0x312E90) and each frame (0x3D0D70) of a "shell" of an EU-beta ELF
supplied locally, on the fighters of `fighter_oracle.py`. Its model, its light
and the list the engine keeps are left out.
"""
import math
import random
import struct
from types import SimpleNamespace

import numpy as np

from arika.fight.blasts import (
    FADES, FLASHES, FLIES, GONE, WAITS, c_blast, c_flash)
from arika.fight.beams import (
    ENDS, FLIES as BEAMS, HITS, c_beam)
from arika.fight.shots import (
    ENDS as SHOT_ENDS, FADES as SHOT_FADES, FLIES as SHOT_FLIES,
    GONE as SHOT_GONE, HITS as SHOT_HITS, c_bomb, c_called, c_charged,
    c_dashes, c_seeker, c_shot, c_shot_kind, c_strewn)
from arika.fight.fighter import c_moves, flat_floor
from fighter_oracle import STARTS_OF_SHOTS, THROWN_BLASTS, c_native_match
from stage_break_oracle import STACK, c_break_oracle

SHELL, STATES = 0x4F50A0, (0x4FE1CC, 0x4FE1D0, 0x4FE1D4, 0x4FE1D8, 0x4FE1DC)
BLOW, BLOW_CLASS, CONTROL = 0x4FD518, 0x4EE1D0, 0x4FDED0
SPEEDS, RECORDS, LOOKS = 0x4AD8A0, 0x4AD910, 0x49FF70
NAMES = {FLIES: (1,), WAITS: (5,), FADES: (6,), GONE: (7, 8)}


class c_native_blast:
    """Two fighters and what the first of them throws."""

    def __init__(self, elf, numbers, lengths, heavy, angle, hand):
        self.m_match = match = c_native_match(
            elf, [c_moves(number, lengths) for number in numbers],
            ((0, 0, 0), (0, 0, 0)), flat_floor, None)
        match.m_ee.m_stubs.pop(0x3CFE10, None)      # here a shot has bones
        self.m_ee = ee = match.m_ee
        self.m_at, model = ee.allocate(0xA00), ee.allocate(0x400)
        for place in STATES:
            ee.write_int(place, ee.m_classes[place], 4)
        ee.write_int(BLOW, BLOW_CLASS, 4)
        ee.write_int(self.m_at, SHELL, 4)
        for address in (*THROWN_BLASTS, 0x1D1BB0):   # that turns it
            del ee.m_stubs[address]
        ee.m_stubs.update({address: lambda *_: 0 for address in (
            0x2D6120, 0x3D0690, 0x2FFB10, 0x2FFA60, 0x2B7430,
            0x1A5E50, 0x19D7C0, 0x171CF0, 0x1F11A0, 0x2C9120, 0x1F0190,
            0x1A3490, 0x19D620, 0x1BE200, 0x19EC00, 0x1A2130, 0x1A5B30)})
        ee.m_stubs.update({
            0x1CD6D0: lambda *_: self.m_at, 0x1D0140: lambda *_: model,
            0x19E2F0: lambda *_: model, 0x110950: lambda *_: ee.allocate(512),
            0x1A4480: lambda *_: ee.allocate(512)})
        self.m_flashes = []                         # place, rotation
        ee.m_stubs[0x2B86F0] = self._flash
        ee.call(0x3CF860, self.m_at)
        one, two = match.m_fighters
        for fighter in (one, two):
            nodes = ee.word(fighter.m_at + 0x7B0)
            for offset in range(0, 128, 4):
                if not ee.word(nodes + offset):
                    ee.write_int(nodes + offset, ee.allocate(0x200), 4)
                ee.write(ee.word(nodes + offset) + 0xF0, struct.pack(
                    '<16f', 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *hand, 1))
        ee.write_int(two.m_at + 0x348, one.m_at, 4)
        hits = ee.allocate(0x100)
        self.m_hits = [ee.allocate(0x60) for _index in range(16)]
        for index, place in enumerate(self.m_hits):
            ee.write_int(hits + 8 + 4 * index, place, 4)
        ee.write_int(one.m_at + 0x183C, hits, 4)
        ee.write_int(one.m_at + 0x548, heavy, 4)
        ee.write_float(one.m_at + 0x2C4, angle)

    def _flash(self, _effect, _shell, _node, place, *_):
        self.m_flashes.append((struct.unpack('<3f', self.m_ee.read(
            place, 12)), struct.unpack('<4f', self.m_ee.read(
                self.m_ee.m_registers[8] & 0xFFFFFFFF, 16))))
        return 0

    def put(self, index, place):
        """Where a fighter stands, given its middle."""
        at, (x, y, z) = self.m_match.m_fighters[index].m_at, place
        self.m_ee.write(at + 0x30, struct.pack('<4f', x, y, z, 1))
        ground = self.m_ee.word(self.m_ee.word(at + 0x7B0) + 28)
        self.m_ee.write(ground + 0x70, struct.pack('<4f', x, y - 6, z, 1))

    def launch(self):
        self.m_ee.call(0x312E90, BLOW, self.m_match.m_fighters[0].m_at, 0)

    def send_back(self):
        self.m_ee.call(0x3CF980, self.m_at, 5)

    def step(self):
        self.m_ee.call(0x3D0D70, CONTROL, self.m_at)

    def state(self):
        """Its state, place, pitch and yaw, life, and which hit it is."""
        def floats(offset, count):
            return struct.unpack('<%df' % count, self.m_ee.read(
                self.m_at + offset, 4 * count))
        return (self.m_ee.read_int(self.m_at + 0x526, 2), floats(0x30, 3),
                floats(0x4E0, 2), max(0.0, floats(0x534, 1)[0]),
                self.m_hits.index(self.m_ee.word(self.m_at + 0x558)))


def compare_flight(elf, lengths, seed, frames=300):
    """Fighters wander about, and now and then it is sent back."""
    chance = random.Random(seed)
    heavy, angle = chance.randint(0, 1), chance.uniform(-3, 3)
    hand = [chance.uniform(-3, 3), chance.uniform(3, 20),
            chance.uniform(-3, 3)]
    native = c_native_blast(elf, (1, 3), lengths, heavy, angle, hand)
    pair = [SimpleNamespace(
        m_position=[chance.uniform(-60, 60), chance.uniform(6, 36),
                    chance.uniform(-60, 60)], m_angle=angle, m_state=54,
        sound_far=lambda *_: None,
        m_moves=SimpleNamespace(m_number=number, m_height=6))
        for number in (1, 3)]
    pair[0].m_other, pair[1].m_other = pair[1], pair[0]
    native.launch()
    blast, seen = c_blast(pair[0], heavy, hand, [None] * 16), set()
    ours = None
    for frame in range(frames):
        for index, fighter in enumerate(pair):
            fighter.m_position = [part + chance.uniform(-0.6, 0.6)
                                  for part in fighter.m_position]
            native.put(index, fighter.m_position)
        if blast.m_state == FLIES and chance.random() < 0.02:
            blast.send_back()
            native.send_back()
        blast.step()
        ours = blast.launched() or ours
        native.step()
        state, place, (pitch, yaw), life, level = native.state()
        seen.add(blast.m_state)
        if blast.m_state == GONE and state in NAMES[GONE]:
            break
        if state not in NAMES[blast.m_state] or level != blast.m_level or (
                abs(life - max(0, blast.m_life)) > 0.01) or max(
                *(abs(a - b) for a, b in zip(place, blast.m_place)),
                abs(pitch - blast.m_pitch), abs(math.remainder(
                    yaw - blast.m_yaw, math.tau))) > 0.02:
            raise AssertionError('seed %d, frame %d: %r, not %r' % (
                seed, frame, (state, place, pitch, yaw, life, level), (
                    blast.m_state, blast.m_place, blast.m_pitch, blast.m_yaw,
                    blast.m_life, blast.m_level)))
    (place, (x, y, z, w)), = native.m_flashes       # never a second one
    lean, half = ours.m_pitch / 2, ours.m_yaw / 2
    turned = (math.sin(lean) * math.cos(half), math.cos(lean) * math.sin(half),
              -math.sin(lean) * math.sin(half),
              math.cos(lean) * math.cos(half))
    same = abs(sum(a * b for a, b in zip((x, y, z, w), turned)))
    if max(abs(a - b) for a, b in zip(place, ours.m_place)) > 1e-4 or (
            abs(same - 1) > 1e-5):
        raise AssertionError('seed %d: flash %r' % (seed, native.m_flashes))
    return seen


class c_native_beam(c_native_blast):
    """A beam (0x3B24E0): what fires it stays out."""

    def __init__(self, elf, lengths, data, pieces, level, bone, offset, angle,
                 hand):
        super().__init__(elf, (1, 3), lengths, 0, angle, hand)
        ee, self.m_level = self.m_ee, level
        for address in (0x3B25A0, 0x3B2970, *STARTS_OF_SHOTS):
            ee.m_stubs.pop(address, None)
        ee.m_stubs.update({address: lambda *_: 0 for address in (
            0x1BE040, 0x1BDD10, 0x3B2CB0, 0x3B2B30, 0x110820)})
        ee.m_stubs[0x1A5620] = lambda *_: ee.allocate(0x200)
        ee.m_stubs[0x110A10] = ee.m_stubs[0x110950]
        self.m_control = ee.call(0x3B24E0)
        self.m_data, self.m_pieces = data, pieces
        self.m_bone, self.m_offset = bone, offset
        self.m_guide, self.m_init = ee.allocate(16), 0x3B25A0

    def launch(self):
        ee, one = self.m_ee, self.m_match.m_fighters[0]
        ee.write_int(STACK, self.m_pieces, 4)
        ee.call(self.m_init, self.m_control, self.m_at, one.m_at, 0, ee.word(
            one.m_at + 0x183C), self.m_level, self.m_data, 0)
        ee.call(0x3B2900, self.m_control, self.m_at, self.m_guide)
        ee.write(self.m_guide, b'\1')
        ee.write_int(self.m_at + 0x550, self.m_bone, 1)
        ee.write(self.m_at + 0x540, struct.pack('<4f', *self.m_offset, 1))
        ee.write_int(self.m_at + 0x5A0, ee.word(self.m_at + 0x5A0) | 16, 4)

    def step(self):
        self.m_ee.call(0x3D0D70, self.m_control, self.m_at)

    def meet(self):
        self.m_ee.call(0x3CF980, self.m_at, 2)

    def grow(self):
        return self.m_ee.call(0x3B2970, self.m_control, self.m_at)

    def state(self):
        ee, at = self.m_ee, self.m_at
        count = ee.read_int(at + 0x631, 1)
        lit, = struct.unpack('<h', ee.read(at + 0x52A, 2))
        points = [struct.unpack('<3f', ee.read(ee.word(
            at + 0x618) + 16 * index, 12)) for index in range(count + 1)]
        return dict(
            state=ee.read_int(at + 0x526, 2), count=count, lit=lit,
            points=points, left=ee.read_int(at + 0x632, 1),
            level=self.m_hits.index(ee.word(at + 0x558)),
            place=struct.unpack('<3f', ee.read(at + 0x30, 12)),
            angles=struct.unpack('<2f', ee.read(at + 0x4E0, 8)))


def native_kind(ee, place):
    """The record of a shot, from the ELF."""
    flags, *rest, count, _again, pause, life = struct.unpack(
        '<I10f2I2f', ee.read(place, 60))
    (speed, radius, wide, stage, cone, looks, _one, steers, turns,
     widest) = rest
    return c_shot_kind(flags, speed, radius, wide, stage, cone, looks, turns,
                       widest, steers, _again, pause, life)


def _models(native):
    """Models that copy themselves, for shots that look like several."""
    ee, table = native.m_ee, native.m_ee.allocate(0x100)
    for slot in range(0, 0x100, 4):
        ee.write_int(table + slot, 0x19E7F0, 4)

    def new(*_):
        one = ee.allocate(0x300)
        ee.write_int(one, table, 4)
        return one
    ee.m_stubs.update({address: lambda *_: 0 for address in (
        0x19E4E0, 0x19ED30, 0x19E4D0, 0x19EC00, 0x1C4F30, 0x1BE6E0,
        0x1D1CB0, 0x19FE30, 0x273D80, 0x253C70, 0x29C9F0, 0x1BE200)})
    for address in (0x19E7F0, 0x1110C0, 0x1B9F70, 0x19E2F0):
        ee.m_stubs[address] = new
    part, offset = native.m_at, 0x594
    for _depth in range(4):
        ee.write_int(part + offset, new(), 4)
        part, offset = ee.word(part + offset), 16
        ee.write_int(part + 8, new(), 4)            # one beside it


def _matrix(pitch, yaw):
    """Of the way ahead: only its third row matters to a shot."""
    flat = math.cos(pitch)
    return (*(0.0,) * 8, flat * math.sin(yaw), -math.sin(pitch),
            flat * math.cos(yaw), 0.0, *(0.0,) * 3, 1.0)


def thrown_up(pitch, speed, pull, brake=0.0):
    """What a move does to a shot it lets go: a way, a weight, a brake."""
    def set_up(native, yaw):
        ee, at, place = native.m_ee, native.m_at, native.m_ee.allocate(16)
        way = -math.sin(pitch) if not brake else 0.0
        flat = math.cos(pitch)
        ee.write(at + 0x4E0, struct.pack('<2f', pitch, yaw))
        for function, numbers in ((0x300E10, [
                speed * flat * math.sin(yaw), speed * way,
                speed * flat * math.cos(yaw)]), (0x301130, [0, pull, 0]), (
                    0x300FA0, [speed * flat * math.sin(yaw) * brake, 0,
                               speed * flat * math.cos(yaw) * brake])):
            ee.write(place, struct.pack('<4f', *numbers, 1))
            ee.call(function, at, place)
    return set_up


def waved(eye=None):
    """What `turn_at` needs so that a wind sees the fan or a standing one."""
    def set_up(ee, _pad):
        cell, other = ee.allocate(16), ee.allocate(0xA00)
        ee.write_int(cell, eye is None, 4)
        ee.write_int(other, SHELL, 4)
        ee.write(other + 0x30, struct.pack('<4f', *(eye or (0, 0, 0)), 1))
        ee.m_stubs.update({
            0x2D9750: lambda *_: cell, 0x3C4B40: lambda *_: 0,
            0x2D96F0: lambda *_: 0 if eye is None else other,
            0x1CD6D0: lambda *_: 0})

    def sees(ours):
        ours.m_owner.m_waves = eye is None
        ours.m_owner.m_eye = eye and SimpleNamespace(
            m_state=SHOT_FLIES, m_place=np.array(eye, float),
            grow=lambda: None)
    return 20, (set_up,), (sees,)


def told(address):
    """What `turn_at` needs for a button; `address` is how it then ends."""
    def set_up(ee, pad):
        ee.write_int(pad - 0x20 + 0x10, 0x40, 2)
        ee.m_stubs.update({0x1CB9E0: lambda *_: pad - 0x20,
                           address: lambda *_: 0})

    def hears(ours):
        ours.m_owner.presses = lambda _buttons: True
    return 9, (set_up,), (hears,)


def compare_shot(elf, lengths, control, data, seed, shot=c_shot, level=1,
                 frames=220, weight=None, wide=60, turn_at=None,
                 alone=False, **more):
    """One of `arika/fight/shots.py`: it flies, is steered and meets somebody.

    `turn_at` has a frame, what the original calls then, and a method.
    When it is alone, it meets nobody.
    """
    chance = random.Random(seed)
    angle = chance.uniform(-3, 3)
    hand = [chance.uniform(-3, 3), chance.uniform(3, 20),
            chance.uniform(-3, 3)]
    native = c_native_beam(elf, lengths, data, 0, level, 15, (0, 0, 0),
                           angle, hand)
    if 'held' in more:                              # life and strength
        native.m_pieces = native.m_ee.allocate(16)
        native.m_ee.write(native.m_pieces, struct.pack(
            '<fI', 40 + 5 * (more['held'] // 6), 0))
    if 'way' in more:
        native.m_pieces = more['way']
    if 'goal' in more:
        native.m_pieces = native.m_ee.allocate(16)
        native.m_ee.write(native.m_pieces, struct.pack(
            '<4f', *more['goal'], 1))
    if 'late' in more or 'waits' in more or 'lasts' in more:
        native.m_pieces = more.get('waits', more.get('index', more.get(
            'lasts')))
    elif 'index' in more:                             # flags, and which bit
        place = native.m_pieces = native.m_ee.allocate(32)
        native.m_ee.write_int(place, place + 16, 4)
        native.m_ee.write_int(place + 4, more['index'], 4)
    if 'course' in more:                            # whose part, and which
        place, parent = (native.m_ee.allocate(size) for size in (16, 0xA00))
        native.m_ee.write_int(parent, SHELL, 4)
        native.m_ee.write(parent + 0x30, struct.pack('<4f', *hand, 1))
        native.m_ee.write(parent + 0x2C0, struct.pack(
            '<4f', *more['course'], 0, 1))
        native.m_ee.write(place, struct.pack('<2I', parent, more['index']))
        native.m_pieces = place
    if 'bend' in more or 'burst' in more and 'power' in more:
        place = native.m_pieces = native.m_ee.allocate(64)
        native.m_ee.write(place, struct.pack(
            '<2I2f4f', place + 8, place + 16, more['bend'], 0,
            *more['goal'], 1) if 'bend' in more else struct.pack(
                '<2If', place + 16, 1, more['power']))
    elif 'power' in more:                           # of 120 frames
        native.m_pieces = int(more['power'] * 120)
    if shot is c_strewn:
        native.m_pieces = more['index']
    if 'back' in more:
        native.m_pieces = more['back'].m_at
    ee, one = native.m_ee, native.m_match.m_fighters[0]
    ee.m_stubs.update({address: lambda *_: 0 for address in (
        0x3B64F0, 0x20FA00, 0x19D7C0, 0x19D690, 0x19D620,
        0x2B86F0)})
    ee.m_stubs.update({address: lambda *_: 0 for address in (
        0x1F5480, 0x1F5440, 0x309310, 0x309330)})
    _models(native)
    pad = ee.allocate(0x40)
    for place in turn_at[1] if turn_at else ():
        ee.m_stubs.pop(place, None)
    if shot is c_strewn:                            # the floor is at 0
        ee.m_stubs[0x3002D0] = lambda at, *_: ee.write(
            at + 0x380, ee.read(at + 0x30, 4) + bytes(4) + ee.read(
                at + 0x38, 8))
    if shot is c_charged:                           # no room for another
        ee.m_stubs[0x1CD6D0] = lambda *_: 0
    if shot is c_called:                            # 0x1CD7F0
        ee.m_stubs[0x1CD7F0] = lambda *_: pad + 0x20
    if 'button' in more:                            # 0x1CB9E0
        ee.m_stubs.update({0x1CB9E0: lambda *_: pad,
                           0x1CD7F0: lambda *_: pad + 0x20})
    native.m_control = ee.call(control)
    native.m_init = ee.word(ee.word(native.m_control) + 12)
    kind = native_kind(ee, data)
    pair = [SimpleNamespace(
        m_position=[chance.uniform(-wide, wide), chance.uniform(6, 36),
                    chance.uniform(-wide, wide)], m_angle=angle, m_state=54,
        m_attack=None, m_flares=[], m_waves=False, m_eye=None,
        presses=lambda _buttons: False, floor_below=lambda _place: 0.0,
        sound_far=lambda *_: None,
        m_seen=[(0, 0)], m_moves=SimpleNamespace(m_number=number, m_height=6))
        for number in (1, 3)]
    pair[0].m_other, pair[1].m_other = pair[1], pair[0]
    for index, fighter in enumerate(pair):
        native.put(index, fighter.m_position)
    native.launch()
    ee.write_int(one.m_at + 0x538, 54, 4)
    if shot is c_dashes:                            # as long as it dashes
        ee.write_int(native.m_at + 0x5D0, 54, 4)
    if more.get('late') or more.get('heavy'):
        ee.write_int(native.m_at + 0x528, 1, 2)

    def reach(_other, _bone, offset):
        chest = ee.word(ee.word(
            native.m_match.m_fighters[1].m_at + 0x7B0) + 44) + 0xF0
        rows = np.array(struct.unpack('<16f', ee.read(chest, 64))).reshape(
            4, 4)
        return (np.array((*offset, 1.0)) @ rows)[:3]
    pair[0].reach = reach
    if weight is not None:
        weight(native, angle)
    if shot is c_seeker:                            # 0x302750 says so
        more['turn'] = -angle
    ours = shot(pair[0], kind, [None] * 16, 15, (0.0, 0.0, 0.0), level,
                **more)
    if shot is c_called:                            # 0x2136F0
        ee.write_int(pad + 0x24, 2 + 4 * ours.m_eager, 4)
    seen = set()
    for frame in range(frames):
        held = chance.choice((0, 0, 1, 2)) if frame % 9 == 0 else (
            pair[0].m_seen[0][1])
        holds = more.get('button', 0) * (frame < 25 * (seed + 1))
        pair[0].m_seen = [(held | holds, held)]
        ee.write_int(one.m_pad + 0x38, held, 2)
        ee.write_int(pad + 0xC, held | holds, 2)
        for index, fighter in enumerate(pair):
            fighter.m_position = [part + chance.uniform(-0.6, 0.6)
                                  for part in fighter.m_position]
            native.put(index, fighter.m_position)
        if not frame:
            ours.start(hand)
        if turn_at and frame == turn_at[0]:
            for place in turn_at[1]:
                if callable(place):
                    place(ee, pad + 0x20)
                else:
                    ee.call(place, native.m_control, native.m_at)
            for name in turn_at[2]:
                name(ours) if callable(name) else getattr(ours, name)()
            ee.write_int(native.m_at + 0x5A0, ee.word(      # steered now?
                native.m_at + 0x5A0) & ~0x400 | ours.m_flags & 0x400, 4)
        if ours.m_state == SHOT_FLIES and ours.m_solid and frame and (
                chance.random() < 0.05 * (not alone)):
            stage = chance.random() < 0.3
            if stage:
                ee.write_int(native.m_at + 0x5A0, ee.word(
                    native.m_at + 0x5A0) | 4, 4)
            elif shot is c_bomb:                    # whom it sticks to
                ee.write_int(native.m_at + 0x5D8, native.m_match.m_fighters[
                    1].m_at, 4)
            ours.meet(stage, not stage)
            native.meet()
        # Where it points is worked out after its turn, for the next one.
        pitch, yaw = struct.unpack('<2f', ee.read(native.m_at + 0x4E0, 8))
        ee.write(native.m_at + 0x170, struct.pack('<16f', *_matrix(
            pitch, yaw)))
        ours.step()
        native.step()
        state = ee.read_int(native.m_at + 0x526, 2)
        if shot is c_bomb and ours.m_state == SHOT_FLIES and (
                ours.m_phase != 'flies'):
            state -= state == 2                     # it sticks, or falls
        seen.add(ours.m_state)
        if ours.m_state in (SHOT_ENDS, SHOT_FADES, SHOT_GONE):
            if state not in (6, 7, 8):
                raise AssertionError('seed %d, frame %d: state %d, not %s' % (
                    seed, frame, state, ours.m_state))
            return seen

        def floats(offset, count):
            return struct.unpack('<%df' % count, ee.read(
                native.m_at + offset, 4 * count))
        theirs = (state, native.m_hits.index(ee.word(native.m_at + 0x558)))
        mine = ({SHOT_FLIES: 1, SHOT_HITS: 2}[ours.m_state], ours.m_level)
        far = max(*(abs(a - b) for a, b in zip(
            floats(0x30, 3), ours.m_place)), abs(
                floats(0x4E0, 1)[0] - ours.m_pitch), abs(math.remainder(
                    floats(0x4E4, 1)[0] - ours.m_yaw, math.tau)))
        if theirs != mine or far > 0.03:
            raise AssertionError('seed %d, frame %d: %r, not %r' % (
                seed, frame, (theirs, floats(0x30, 3), floats(0x4E0, 2)), (
                    mine, ours.m_place, ours.m_pitch, ours.m_yaw)))
    return seen


def compare_beam(elf, lengths, data, kind, seed, level=1, frames=260):
    """It flies, is bent, grows and meets somebody now and then."""
    chance = random.Random(seed)
    angle, pieces = chance.uniform(-3, 3), chance.randint(2, 6)
    hand = [chance.uniform(-3, 3), chance.uniform(3, 20),
            chance.uniform(-3, 3)]
    offset = (0.0, 10.0, 10.0) if seed % 2 else (0.0, 0.0, 0.0)
    native = c_native_beam(elf, lengths, data, pieces, level, 15, offset,
                           angle, hand)
    pair = [SimpleNamespace(
        m_position=[chance.uniform(-60, 60), chance.uniform(6, 36),
                    chance.uniform(-60, 60)], m_angle=angle, m_state=54,
        m_attack=None, sound_far=lambda *_: None,
        m_seen=[(0, 0)], m_moves=SimpleNamespace(m_number=number, m_height=6))
        for number in (1, 3)]
    pair[0].m_other, pair[1].m_other = pair[1], pair[0]
    for index, fighter in enumerate(pair):
        native.put(index, fighter.m_position)
    native.launch()
    beam = c_beam(pair[0], kind, pieces, [None] * 16, 15, offset, level, guided=True)
    ee, one = native.m_ee, native.m_match.m_fighters[0]
    beam.start([a + b for a, b in zip(hand, offset)])
    seen = set()
    for frame in range(frames):
        held = chance.choice((0, 0, 1, 2)) if frame % 9 == 0 else (
            pair[0].m_seen[0][1])
        pair[0].m_seen = [(held, held)]
        ee.write_int(one.m_pad + 0x38, held, 2)
        if beam.m_state == BEAMS and beam.m_solid and frame and (
                chance.random() < 0.05):
            beam.meet()
            native.meet()
        if chance.random() < 0.1 and beam.grow() != bool(native.grow()):
            raise AssertionError('seed %d, frame %d: grows' % (seed, frame))
        beam.step()
        native.step()
        theirs = native.state()
        seen.add(beam.m_state)
        if beam.m_state == ENDS:
            if theirs['state'] not in (6, 7, 8):
                raise AssertionError('seed %d, frame %d: %r' % (
                    seed, frame, theirs))
            return seen
        ours = dict(state={BEAMS: 1, HITS: 2}[beam.m_state],
                    count=len(beam.m_points) - 1, lit=beam.m_lit,
                    left=beam.m_left, level=beam.m_level)
        far = max(abs(a - b) for one, two in [
            *zip(theirs['points'], beam.m_points),
            (theirs['place'], beam.m_place),
            (theirs['angles'], (beam.m_pitch, beam.m_yaw))]
            for a, b in zip(one, two))
        if any(theirs[key] != value for key, value in ours.items()) or (
                far > 0.02):
            raise AssertionError('seed %d, frame %d: %r, not %r' % (
                seed, frame, theirs, (ours, beam.m_points)))
    return seen


def compare_flash(elf, control):
    """Each frame of the flash of a class of the original (0x2B7430)."""
    ee = c_break_oracle(elf)
    at, model, who, clock = (ee.allocate(size) for size in (
        0x100, 0x200, 0x2000, 0x40))
    nodes, over = {}, []

    def find(_model, name, *_):
        name = ee.read(name, 4).decode()
        if name not in nodes:
            nodes[name] = node = ee.allocate(0x400)
            ee.write(node + 48, struct.pack('<8f', 0, 0, 0, 1, 0, 0, 0, 1))
            ee.write_float(node + 488, 1.0)
        return nodes[name]
    ee.m_stubs.update({0x19E2F0: find, 0x2B86A0: lambda *_: over.append(1)})
    for place, value in ((at, control), (at + 0x54, who), (at + 0x58, model),
                         (who + 0x1864, clock)):
        ee.write_int(place, value, 4)
    ee.write_float(clock + 12, 1.0)
    ee.call(ee.word(control + 44), at, 0)
    flash = c_flash(SimpleNamespace(
        m_number=1, m_kind=None, m_place=(0, 0, 0), m_pitch=0, m_yaw=0))
    for flash.m_age in range(FLASHES + 1):
        ee.call(ee.word(control + 52), at)
        if over:
            break
        for name, node in nodes.items():
            theirs = [struct.unpack('<%df' % count, ee.read(
                node + offset, 4 * count)) for offset, count in (
                    (48, 3), (64, 4), (96, 3), (488, 1))]
            ahead, turn, size = flash.part(name)
            ours = ((0, 0, ahead), (0, 0, math.sin(turn / 2), math.cos(
                turn / 2)), size, (flash.m_shown,))
            if max(abs(a - b) for one, two in zip(theirs, ours)
                   for a, b in zip(one, two)) > 1e-4:
                raise AssertionError('%x, frame %d, %s: %r' % (
                    control, flash.m_age, name, theirs))
    return flash.m_age, sorted(nodes)


def aimed(elf, pitch, yaw):
    """0x302170: how the original turns a blast by its angles."""
    ee = c_break_oracle(elf)
    at, angles = ee.allocate(0x2000), ee.allocate(16)
    ee.write(angles, struct.pack('<4f', pitch, yaw, 0, 1))
    ee.call(0x302170, at, angles)
    return struct.unpack('<4f', ee.read(at + 0x40, 16))
