"""Run the original fighter code beside `arika/fight/fighter.py`.

The frame of a fighter in the EU-beta ELF (0x1CEED0) with its buttons
(0x1D86A0), all states, blows and the ki, speed and gravity (0x1CB6E0), the
floor (0x2FFE90), pushing apart (0x2AC440), the walls (0x1D0E60) and the look
at the opponent (0x1D07F0) run on two fighters. Compared in every frame are the
state, the place, the angle, the speed, the stance, whether the fighter stands
on the floor, and the action; also the camera (0x2B2EC0). The ELF is supplied
locally.
Replaced are the engine's drawing, sound and particles, the search in the stage
(`stage_walls_oracle.py` compares that) and the player of the actions; both
sides share those.
"""
import argparse
import math
from pathlib import Path
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.motion.actions import c_elf_reader
from arika.fight.fight_camera import c_fight_camera
from arika.rules import row, step_match
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, JUMP, LIGHT, TURN, TURN_STEP, UP,
    SPECIAL, THROWS, c_fighter, c_moves, flat_floor)
from arika.fight.fighter_specials import burning, c_specials
from arika.fight.native_hit_data import WEIGHT
from arika.fight.native_special_data import SPECIALS
from arika.fight.native_sound_data import (
    COMMON, CRY, EFFECT, LIES, OWN, SPARK, VOICE)
from arika.fight.native_shot_data import RECORDS
from arika.fight.shots import c_disc, c_shot, c_spirit
from arika.fight.skills import c_skills
from arika.stage.stage_walls import side_of
from arika.fight.sword import DRAWN, FADES, GLOWS, RISES, SHEATHED
from stage_break_oracle import STACK, c_break_oracle

# Chi-Chi's own states 32 and 54 also call this.
NIMBUS, ON_NIMBUS = 0x2D9780, (0x5CC, 0x624)
CLASS, STATES, WORLD, ENGINE = 0x4E4460, 0x49C8B0, 0x4FE4F8, 0x4FE500
OWN_CLASSES = {
    1: 0x4EE8A0, 2: 0x4EEA50, 3: 0x4EEC10, 4: 0x4EEF30, 5: 0x4EF1E0,
    9: 0x4EC040, 10: 0x4EC280, 11: 0x4EF870, 12: 0x4EC9A0, 22: 0x4ECD20,
    23: 0x4ECF70, 24: 0x4EC4C0, 25: 0x4EC600, 26: 0x4F0A50, 27: 0x4F10F0,
    28: 0x4F0BD0, 29: 0x4F0D10, 30: 0x4F0FA0}
# What a throw does with the blast it lets go of.
THROWN_BLASTS = (0x3D0690, 0x1BE200, 0x19EC00, 0x1A5B30, 0x1A2130, 0x3B6330,
                 0x3B90D0, 0x3D0900, 0x3B64F0, 0x19D7C0, 0x360D40, 0x360E20)
CONSTRUCTORS = range(0x4D8000, 0x4E4400, 4)
READ, FRAME, LOOK = 0x1D86A0, 0x1CEED0, 0x1D07F0
LINE, PUSH, SETTLE = 0x1D4720, 0x2AC440, 0x1D0E60
ENDS, ACTION_TABLE = 0x49FC70, 0x49E5C0
OWN_TABLES = {
    1: (0x318F70,), 2: (0x31B900,), 3: (0x31DF00,), 4: (0x320770,),
    5: (0x323C40,), 9: (0x2D63E0,), 10: (0x2D9050,), 11: (0x2D63E0, 0x32B4B0),
    12: (0x2E6190,), 22: (0x2ED940,), 23: (0x2F0E70,), 24: (0x2DC650,),
    25: (0x2DC650,), 29: (0x31B900, 0x35DD50),
    26: (0x35BE90,), 27: (0x361A00,), 28: (0x35D580,), 30: (0x360230,)}
ATTACKS, GLOBALS = 0x49CA00, 0x4FF370
ARMOUR = 0xF70000                       # what a list of armour adds up to
MOVES, BODIES, HOVER, KI = 0x49FBF0, 0x49FDF0, 0x49FCF0, 0x49FE70
REACTIONS = 0x49CA50
# What start-up puts into the rows of special moves, by these functions, and
# the rows: 44 bytes each (0x318F70 and those of the others).
ROWS_BEGIN = (0x4DE470, 0x4DE6C0, 0x4DE930, 0x4DEAC0, 0x4DEC80, 0x4DEF40,
              0x4DF210, 0x4E0390, 0x4E0890, 0x4E0AF0, 0x4E0D20, 0x4E0F50,
              0x4E1180, 0x4E1560, 0x4E1C70, 0x4E1E70, 0x4E2050)
ROWS = {
    1: (0x4A1260, 6), 2: (0x4A19B0, 6), 3: (0x4A21C0, 4), 4: (0x4A2D90, 5),
    5: (0x4A3640, 6), 9: (0x491D30, 6), 10: (0x492660, 4), 11: (0x4A4240, 5),
    12: (0x4956C0, 5), 22: (0x496140, 4), 23: (0x496940, 5),
    24: (0x493890, 5), 25: (0x494150, 4), 26: (0x4A6FC0, 4),
    27: (0x4A9280, 5), 28: (0x4A7C90, 4), 29: (0x4A7FA0, 6),
    30: (0x4A87F0, 4)}
CARD_ROWS = {
    1: 0x4A1370, 2: 0x4A1AC0, 3: 0x4A2270, 4: 0x4A2E70, 5: 0x4A3750,
    9: 0x491E40, 10: 0x492710, 11: 0x4A4320, 12: 0x4957A0, 22: 0x4961F0,
    23: 0x496A20, 24: 0x493970, 25: 0x494200, 26: 0x4A7070, 27: 0x4A9360,
    28: 0x4A7D40, 29: 0x4A80B0, 30: 0x4A88A0}
SWINGS = {26, 27, 53, 54}               # where +0x698 counts
# 0x3B7920, 0x3B1D70 and so on: what begins each kind of shot.
STARTS_OF_SHOTS = (
    0x3B7920, 0x3B1D70, 0x3DE460, 0x3C9970, 0x3CA120, 0x3C8E50, 0x3BFF30,
    0x3B8220, 0x3D3BE0, 0x3A3F70, 0x3A4F30, 0x3B4FB0, 0x3B90D0, 0x3B9CF0,
    0x3BD070, 0x3BD880, 0x3BAB20, 0x3D1F30, 0x3CB150, 0x3B7C80, 0x3B8980,
    0x3C1330, 0x3D3BE0, 0x3BE7D0, 0x3BF070, 0x3C8900, 0x3AA130, 0x3BF410,
    0x3ADE30, 0x3AAE40, 0x3BB6A0, 0x3BC3D0, 0x3D8960, 0x3D9BA0, 0x3DA730,
    0x3DB300, 0x3DC090, 0x3DD420, 0x3DF580, 0x3C04A0, 0x3A85F0, 0x3C0AD0,
    0x3C0E30, 0x3CBD90, 0x3C1780, 0x3C3050, 0x3AE0B0, 0x3C7C70, 0x3BB180,
    0x3C3DC0, 0x3AEB30, 0x3C4450, 0x3C6890, 0x3D4480, 0x3D4230, 0x3D47A0,
    0x3DD910, 0x3AF740, 0x3DB590, 0x3C82E0, 0x3A98C0, 0x3CEA70, 0x3D8B40)
KEYS = (
    'state', 'health', 'super', 'combo', 'stop', 'position', 'angle', 'speed',
    'stance', 'ground', 'action', 'ki', 'safe', 'sword', 'homes', 'heard',
    'since')


VOICE_LISTS = {2: 0x4A1BA0, 9: 0x491ED0, 11: 0x4A43B0, 24: 0x493A30,
               25: 0x494290, 28: 0x4A7DD0, 29: 0x4A8140}
EFFECTS, TRAIL = 0x63C000, 22           # that of the homing attack
BLOW_VOICES, HIT_SOUNDS, LETS_GO = 0x47CB20, 0x47C150, 0x47CBC0


def signed_byte(value):
    return value - 256 if value > 127 else value


def signed(value):
    return (value & 0xFFFF ^ 0x8000) - 0x8000


def bits(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]


def number_of(value):
    return struct.unpack('<f', struct.pack('<I', value & 0xFFFFFFFF))[0]


class c_native_fighter:
    def __init__(self, ee, moves, position, shared=0, own=0):
        self.m_ee, self.m_moves = ee, moves
        self.m_shared, self.m_own = shared, own
        self.m_drawn = self.m_glows = False         # the sword
        allocate, write, number = ee.allocate, ee.write_int, moves.m_number
        self.m_at = at = allocate(0x1D00)
        own = allocate(0x200)               # with the throw of its class
        ee.write(own, ee.read(ee.m_class, 0x200))
        for offset in (208, 212, 216, 224, 260, 264, 296, 304, 308, 312,
                       *((316, 320) if number == 23 else ())):
            write(own + offset, ee.word(OWN_CLASSES[number] + offset), 4)
        write(at, own, 4)
        write(at + 0x24, 0x40000, 4)
        write(at + 0x528, number, 4)
        write(at + 0x1890, -1, 4)                   # no state is ordered
        write(at + 0x698, 99, 4)                    # blows are not cancelled
        for state in range(83):
            write(at + 0x54C + 4 * state, ee.word(STATES + 4 * state), 4)
        for kind in range(20):
            write(at + 0x75C + 4 * kind, ee.word(ATTACKS + 4 * kind), 4)
        for offset, place in read_own(ee, number).items():
            if 0x75C <= offset < 0x7AC or offset in (0x5B4, 0x5B8) or (
                    number == 10 and offset in ON_NIMBUS):
                write(at + offset, place, 4)
                write(place, ee.m_classes[place], 4)
                if number in (12, 27):              # what it holds
                    write(place + 4, ee.m_blade, 4)
        self.m_pad = pad = allocate(0x100)
        write(at + 0x534, pad, 4)
        ee.write(pad + 4, b'\1')                    # nothing to set up
        write(pad + 8, number, 4)
        self.m_clock, self.m_body = allocate(0x100), allocate(0x40)
        write(at + 0x7B8, self.m_clock, 4)
        write(at + 0x187C, self.m_body, 4)
        for offset, value in ((0x10, moves.m_thick), (0x14, moves.m_tall),
                              (0x18, moves.m_wide), (0x1C, moves.m_height)):
            ee.write_float(self.m_body + offset, value)
        for offset in (0xC, 0x28):
            ee.write_float(self.m_body + offset, moves.m_size)
        time = allocate(0x20)
        write(at + 0x1864, time, 4)
        write(time + 8, 1, 4)
        ee.write_float(time + 12, 1.0)
        for offset in (0x718, 0x7B0, 0x1840, 0x1844, 0x185C, 0x1860, 0x186C,
                       0x1870, 0x1878, 0x1880, 0x1884, 0x1888):
            write(at + offset, allocate(0x400), 4)
        for index in range(4):
            write(ee.word(at + 0x186C) + 72 + 4 * index, allocate(0x40), 4)
        self._learn()
        write(ee.word(at + 0x1870) + 4, at, 4)      # its sounds
        self.m_heard = []
        if number in VOICE_LISTS:
            for offset in (4, 8, 0x34):             # 0x1D21C0, 0x2DEDF0
                write(at + 0x18C0 + offset, VOICE_LISTS[number], 4)
        self.m_gauge = gauge = ee.word(at + 0x1840)
        write(gauge + 4, at, 4)
        for offset in (0x10, 0x14):
            ee.write_float(gauge + offset, 20.0 * moves.m_bars)
        write(gauge + 0x18, moves.m_bars, 4)
        write(gauge + 12, 250, 4)
        for kind in range(29):
            write(at + 0x6A0 + 4 * kind, ee.word(REACTIONS + 4 * kind), 4)
        write(self.m_body + 0x24, moves.m_number and WEIGHT.get(
            moves.m_number, 1), 4)
        self.m_record, self.m_holders = allocate(0x40), {0: ()}
        self.m_hung = None, 0
        nodes = ee.word(at + 0x7B0)
        for offset in (24, 28, 32, 40, 44, 48, 60, 72, 84, 92, 96, 124):
            write(nodes + offset, allocate(0x200), 4)
        table, nothing = allocate(0x100), 0xF30000
        write(ee.word(at + 0x1878), table, 4)
        for offset in range(0, 0x100, 4):
            write(table + offset, nothing, 4)
        ee.m_stubs[nothing] = self._zero
        # What makes it stronger (0x1EFDA0) and faster (0x1EFE40, 0x1EFE50).
        stats, sums = ee.word(at + 0x1878), allocate(0x40)
        write(stats + 4, sums, 4)
        write(sums + 12, 0x1EFEF0, 4)
        for offset, place in ((0x10, 0x38), (0x24, 0x11C), (0x28, 0x120)):
            write(table + offset, nothing + 4 + offset, 4)
            ee.m_stubs[nothing + 4 + offset] = lambda which, *_, at=place: (
                self._float(which + at))
        armour, adds = ee.word(at + 0x1880) + 12, allocate(16)     # 0x1F0B70
        write(armour, at, 4)
        write(armour + 4, adds, 4)
        write(adds + 12, ARMOUR, 4)
        if number == 23:
            write(at + 0x18DC, 0xFFFFFFFF, 4)
        self.m_action, self.m_ended = None, False
        self.m_other_sword = False                  # of 27
        for offset in (0x2D0, 0x2E0, 0x2F0):
            ee.write_float(at + offset + 12, 1.0)
        x, y, z = position
        self._put((x, y + moves.m_height, z))
        ee.write_float(at + 0x714, y + moves.m_height)
        self._remember()
        self._play(at, 101, 0)

    def _learn(self):
        """0x318F70: the special moves that the model has too."""
        ee, number = self.m_ee, self.m_moves.m_number
        mine, (row, count) = ee.word(self.m_at + 0x186C), ROWS[number]
        kinds = [kind for kind, _commands in c_specials(number).m_moves]
        for place in range(20):
            if self.m_shared >> place & 1:
                ee.call(0x1EBA30, mine, self.m_at, 0x49F720 + 44 * place)
        for place in range(row, row + 44 * count, 44):
            if ee.word(place) - 137 in kinds:
                ee.call(0x1EBA30, mine, self.m_at, place)
        for place in range(6):
            if self.m_own >> place & 1:
                ee.call(0x1EBA30, mine, self.m_at,
                        CARD_ROWS[number] + 44 * place)
        ee.call(0x1EBAE0, mine)

    def _float(self, place):
        self.m_ee.m_floats[0] = self.m_ee.word(place)
        return 0

    def _zero(self, *_):
        self.m_ee.m_floats[0] = 0
        return 0

    def _put(self, position):
        self.m_ee.write(self.m_at + 0x30, struct.pack('<4f', *position, 1))

    def _remember(self):
        self.m_ee.write(self.m_at + 0x2B0, self.m_ee.read(self.m_at + 0x30, 16))

    def _floats(self, offset, count):
        return struct.unpack('<%df' % count, self.m_ee.read(
            self.m_at + offset, 4 * count))

    def _play(self, _fighter, slot, index, *_, moves=None):
        """0x1CD860, 0x1CD8F0: both forget to stay without `Trans`."""
        self.m_slot, flags = slot, self.m_ee.word(self.m_at + 0x520)
        self.m_ee.write_int(self.m_at + 0x520, flags & ~0x10004 | (
            0x10000 if moves else 0), 4)
        blend, = struct.unpack('<f', struct.pack(
            '<I', self.m_ee.m_floats[12] & 0xFFFFFFFF))
        self.m_action = (moves or self.m_moves).action(slot, index, blend if (
            0 <= blend <= 1) else 0, self.m_action)
        self.m_ee.write(self.m_at + 0x510, self.m_ee.read(
            self.m_at + 0x2C0, 16))
        self._show()

    def _advance(self, *_):
        old = self.m_action.m_index
        # Rounded, as else a loop may end a frame earlier on one side.
        self.m_action.step(round(number_of(
            self.m_ee.m_floats[12]), 5) / 60)
        self.m_ended = self.m_action.m_finished or old != self.m_action.m_index
        self._hang()                            # 0x1D7870: only now
        self._show()

    def _hang(self):
        """0x1D754C: the hits of the motion, in 16 places of a container."""
        ee, action = self.m_ee, self.m_action
        record = action.m_records[max(0, min(
            action.m_index, len(action.m_records) - 1))]
        hits = self.m_moves.m_hits.get(
            (record['motion_id'], record['variant'])) or ()
        if hits is not self.m_hung[0]:
            self.m_hung = hits, 0
            holder = next(at for at, those in (
                *self.m_holders.items(), (None, hits)) if those is hits or (
                    not those and not hits))
            if holder is None:              # each motion keeps its own ones
                holder = ee.allocate(0x60)
                self.m_holders[holder] = hits
                for place, hit in enumerate(hits):
                    at = ee.allocate(0x40)
                    ee.write_int(holder + 8 + 4 * place, at, 4)
                    ee.write(at, hit.m_data[:36])
            ee.write_int(self.m_at + 0x183C, holder, 4)
        return hits

    def level(self):
        """0x1CFBC0: which of these hits it is at."""
        hits, level = self.m_hung
        while level < len(hits) and hits[level].m_last < self.m_action.frame:
            level += 1
        self.m_hung = hits, level
        self.m_ee.write_int(self.m_at + 0x1814, level, 4)

    def _show(self):
        write = self.m_ee.write_int
        write(self.m_clock + 0x90, -1 if self.m_action.m_finished else
              self.m_action.m_index, 4)
        write(self.m_clock + 0x98, self.m_action.frame, 4)
        write(self.m_clock + 0x9C, self.m_action.length, 4)
        write(self.m_clock + 0xA9, self.m_ended, 1)
        self.m_ee.write(self.m_clock + 0x30, struct.pack(
            '<4f', *self.m_action.m_moved, 1))
        self.m_ee.write(self.m_clock + 0x50, struct.pack(
            '<4f', *self.m_action.m_turned))

    def step(self, buttons):
        self.m_ee.call(READ, self.m_pad, self.m_at, 0, buttons)
        self.m_ee.call(FRAME, self.m_at)

    def take(self, hit, one, angle, flew=False, pitch=0.0):
        """Queue a hit like 0x2FFB20, and work through the queue."""
        ee, entry = self.m_ee, self.m_at + 0x3B0
        ee.write(self.m_record, hit.m_data[:36])
        ee.write(entry, struct.pack(
            '<4I4f', self._shell(one) if flew else one.m_at, self.m_record,
            0, 0, pitch, angle, 0, 1))
        ee.write_int(self.m_at + 0x3A0, 1, 4)
        ee.call(0x1CC220, self.m_at)
        ee.write_int(self.m_at + 0x3A0, 0, 4)

    def _shell(self, owner):
        """What stands for something that the owner threw."""
        ee = self.m_ee
        if not hasattr(self, 'm_shell'):
            self.m_shell = ee.allocate(0x600)
            ee.write_int(self.m_shell, 0x4F50A0, 4)     # `CShellBase`
            ee.write_int(self.m_shell + 0x24, 0x80000, 4)
        ee.write_int(self.m_shell + 0x4F8, owner.m_at, 4)
        return self.m_shell

    def look(self):
        self._remember()                            # 0x300C60
        x, y, z = self._floats(0x30, 3)             # 0x19D340: its matrix
        angle, = self._floats(0x2C4, 1)
        c, s = math.cos(angle), math.sin(angle)
        self.m_ee.write(self.m_at + 0xF0, struct.pack(
            '<16f', c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, x, y, z, 1))
        state = self.m_ee.word(self.m_at + 0x54C + 4 * self.m_ee.word(
            self.m_at + 0x538))                     # 0x1CEBB0
        self.m_ee.call(self.m_ee.word(self.m_ee.word(state) + 40),
                       state, self.m_at)
        if not self.m_ee.word(self.m_at + 0x520) & 0x200:
            self.m_ee.call(0x1D2DB0, self.m_ee.word(self.m_at + 0x1844),
                           self.m_ee.word(self.m_at + 0x1864))
        self.m_ee.call(LOOK, self.m_at)

    def state(self):
        word = self.m_ee.word
        return dict(
            state=word(self.m_at + 0x538), position=self._floats(0x30, 3),
            angle=self._floats(0x2C4, 1), speed=self._floats(0x2D0, 3),
            stance=word(self.m_at + 0x540),
            ki=struct.unpack('<f', self.m_ee.read(self.m_gauge + 0x10, 4)),
            super=word(self.m_gauge + 0x1C),
            health=word(self.m_gauge + 12), combo=word(self.m_at + 0x1854),
            stop=word(self.m_at + 0x1850),
            ground=bool(word(self.m_at + 0x340) & 16),
            action=(self.m_slot, self.m_action.m_index, self.m_action.frame),
            safe=self._timers(), sword=(self.m_drawn, self.m_glows),
            since=self._since(), homes=self._homes(),
            heard=heard(self.m_heard))

    def _since(self):
        """What 0x1CCDF0 asks: how long a swing lasts, may it be left?"""
        word = self.m_ee.word
        if word(self.m_at + 0x538) not in SWINGS:
            return 0, 0
        return (min(17, word(self.m_at + 0x698)), word(
            self.m_at + 0x520) >> 10 & 1)

    def _homes(self):
        """0x1DA8A0: may the blow become a homing attack?"""
        word = self.m_ee.word
        return word(self.m_at + 0x538) == 53 and bool(
            word(0x47BC20) >> word(self.m_at + 0x544) & 1) and not (
                word(self.m_at + 0x520) & 0x400) and (
                    word(self.m_at + 0x698) <= 10)

    def _timers(self):
        """0x1D2EE0: frames without being hit, grabbed, pushed."""
        at = self.m_ee.word(self.m_at + 0x1844)
        return tuple(max(0, value) for value in (struct.unpack(
            '<h', self.m_ee.read(at + offset + 4, 2))[0]
            for offset in (4, 12, 20)))


class c_native_match:
    def __init__(self, elf, moves, positions, floor, wall, shared=0, own=0):
        self.m_ee = ee = c_break_oracle(elf)
        classes = self._constructors()
        for place in [*(ee.word(STATES + 4 * state) for state in range(83)), *(
                ee.word(ATTACKS + 4 * kind) for kind in range(20)), *(
                ee.word(REACTIONS + 4 * kind) for kind in range(29))]:
            if place in classes:
                ee.write_int(place, classes[place], 4)
        for place, kind in classes.items():         # what throws are run by
            if 0x4FC000 <= place < 0x4FF000 and not ee.word(place):
                ee.write_int(place, kind, 4)
        ee.call(0x4DA8D0)               # start-up: the numbers of a side dash
        ee.call(0x4E0848)               # and of steep hits
        ee.call(0x4DA9D0)               # and how long the sword spins
        for function in ROWS_BEGIN:
            ee.call(function)
        for address in (0x1110C0, 0x1DA010):
            ee.m_stubs[address] = lambda size, *_: ee.allocate(
                size + 15 & ~15)
        nothing = lambda *_: 0
        world, table, engine = (ee.allocate(size) for size in (16, 256, 1024))
        ee.write_int(engine + 132, ee.allocate(1024), 4)
        ee.m_classes, ee.m_class = classes, ee.allocate(512)
        ee.m_nothing = world
        ee.write(ee.m_class, ee.read(CLASS, 296))
        for offset in range(296, 512, 4):           # only its own class has
            ee.write_int(ee.m_class + offset, 0xF50000, 4)
        ee.write_int(WORLD, world, 4)
        ee.write_int(world, table, 4)
        ee.write_int(ENGINE, engine, 4)
        for offset in range(0, 0x100, 4):
            ee.write_int(table + offset, 0xF40000, 4)
        ee.m_blade, kind = ee.allocate(16), ee.allocate(64)
        ee.write_int(ee.m_blade, kind, 4)
        for offset in range(0, 64, 4):
            ee.write_int(kind + offset, 0xF60000 + offset, 4)
        ee.m_stubs.update({
            0xF6000C: lambda *_: 0,             # which of two swords
            0xF60010: self._streak, 0xF60014: self._glow,
            0xF60018: self._hold, 0x391390: self._cuts,
            0x361EF0: lambda at, blade, *rest: self._hold(blade, at, *rest),
            0x3621C0: lambda at, blade, *rest: self._glow(blade, at, *rest)})
        ee.m_stubs.update({address: nothing for address in (
            0x3B25A0, 0x1D00F0, 0x38A0C0, 0x1E5850,
            0x3A8780, 0x19EC00, 0x1BE200, 0x19E2F0,         # rings
            0xF40000, 0xF50000, 0x2E78C0, 0x2E77C0, 0x361FB0,
            0x31D600, 0x31D6E0, 0x35BD00, 0x35BD90,
            0x2D9EA0, 0x2F0660, 0x1D0150, 0x1D0110,
            0x30E840, 0x30E8A0,
            0x190450, 0x308EC0, 0x308EE0, 0x308F00, 0x308F20,
            0x308F40, 0x308F60, 0x309010, 0x309060, 0x1EDFB0, 0x1CBA70,
            0x30DEE0, 0x22CB50, 0x22D0F0, 0x1F1430, 0x1F1420,
            0x1F1450, 0x1F12B0, 0x1F0480, 0x1E60D0, 0x1E6440,
            0x1F10D0, 0x1CA310, 0x1F10F0, 0x1F1150, 0x32A5C0,
            0x1BE6E0, 0x1C3FD0,
            0x1D1BB0,
            0x1F0580, 0x1F0600,
            0x389C60, 0x38A150, 0x38A0B0,
            0x1F1020, 0x308FF0, 0x309030,
            0x2B86F0, 0x3C9020, 0x3C90F0, 0x2F0550, 0x2F0660, 0x3C0110,
            0x1C9960, 0x1E6550, 0x32A510, 0x32A5E0,
            0x1E5AC0, 0x1F1B70, 0x1C9B00, 0x1D9730, 0x1D9770, 0x1D9800,
            0x1E6130, *THROWN_BLASTS)})
        ee.m_stubs.update({
            0x1E5500: self._hears(VOICE), 0x1E5780: self._hears(OWN),
            0x1E57F0: self._hears(COMMON), 0x1E5630: self._hears(CRY),
            0x31D060: lambda at, *_: at, 0x31D500: self._stretches,
            0x2EE070: lambda *_: 0, 0x2EDEF0: lambda *_: 0,
            0x1CB670: lambda *_: 0, 0x2EE470: lambda *_: 0xFFFFFFFF,
            0x2EE040: lambda at, *_: at + 0x30,
            ARMOUR: self._armoured,
            0x2D60E0: lambda *_: ee.m_blade, 0x23AC50: lambda *_: ee.m_blade,
            0x361310: lambda at, *_: int(self._of(at).m_other_sword),
            0x361240: self._changes, 0x360E20: self._takes,
            0x1E4680: self._walks,
            0x2F06E0: lambda *_: 0, 0x2F09C0: lambda *_: 0,
            0x2F03F0: self._ring,
            0x31D5A0: self._stretched, 0x1FCC90: lambda *_: 0,
            0x1FCEC0: lambda *_: 0, 0x1FD160: lambda *_: 0,
            0x1FD190: lambda *_: 0,
            0x3BD190: self._aims, 0x3BD270: lambda *_: 0,
            0x3CC2D0: self._spirit, 0x3CC2E0: self._spirit_aims,
            0x3CC3A0: lambda *_: 0,
            0x3CFE10: lambda *_: 0,
            0x3BD380: lambda *_: 0, 0x3A3B10: lambda *_: 0,
            0x2D4C30: self._stops_time, 0x1E5570: self._lets_go, 0x1E56F0: self._blow_voice, 0x1E5860: self._hit_sound,
            0x2B8A80: self._spark, 0x3899D0: self._particle,
            0x389B10: lambda one, kind, _camera, group, *_: (
                self._particle(one, kind, group)),
            0x38A120: self._puts, 0x38A180: self._sizes,
            0x18E168: self._fill, 0x18DFB0: self._copy,
            0x1A4B80: self._sweep,
            0x3F5580: lambda *_: 2,
            0x1F1490: self._none, 0x1D1800: nothing,
            0x1F1160: self._one, 0x2E7710: self._sword,
            # Numbers of 64 bits stay floats here, as their bits.
            0x197C20: lambda *_: ee.m_floats[12],
            0x185DD8: lambda one, two, *_: bits(math.atan2(
                number_of(one), number_of(two))),
            0x185038: lambda one, *_: one & 0x7FFFFFFF,
            0x171800: lambda one, two, *_: number_of(one) > number_of(two),
            0x1987D8: self._to_float,
            0x185C78: lambda *_: self._trigonometry(math.sin),
            0x1859D8: lambda *_: self._trigonometry(math.cos),
            0x1CD860: lambda at, *rest: self._of(at)._play(at, *rest),
            0x1CD8F0: lambda one, at, *rest: self._of(at)._play(
                at, *rest, moves=self._of(one).m_moves),
            0x1CD980: lambda at, *_: self._of(at)._advance()})
        self.m_floor, self.m_wall, self.m_thrown = floor, wall, []
        self.m_sparks, self.m_effect = [], ee.allocate(0x100)
        self.m_shakes = []
        ee.m_stubs[0x2B0380] = lambda kind, *_: self.m_shakes.append(
            (kind, round(number_of(ee.m_floats[12]), 3))) or 0
        self.m_met = {kind: ee.allocate(0x100) for kind in (1, 2)}
        for met in self.m_met.values():
            ee.write_int(met + 184, ee.allocate(0x10), 4)
        ee.m_stubs[0x1CD6D0] = self._leaves
        ee.m_stubs[0x3B1060] = nothing              # how the nimbus looks
        self.m_cloud = ee.allocate(0x700)
        self.m_fired, self.m_owners, self.m_discs = [], {}, ()
        self.m_kept = None
        self.m_long = bits(1.0)
        for address in STARTS_OF_SHOTS:
            ee.m_stubs[address] = self._fires
        ee.m_stubs[0x3B2970] = lambda *_: self.m_may_grow()
        ee.m_stubs[0x2DE7D0] = (
            lambda at, on, *_: ee.write_int(at + 0x18E0, on, 4))
        self.m_may_grow = lambda: False
        self.m_blast = ee.allocate(0xA00)           # for those of throws
        ee.write_int(self.m_blast, 0x4F50A0, 4)
        for offset in (0x594, 0x598):
            ee.write_int(self.m_blast + offset, ee.allocate(0x200), 4)
        self.m_fighters = [
            c_native_fighter(ee, *pair, shared, own * (not place))
            for place, pair in enumerate(zip(moves, positions))]
        one, two = self.m_fighters
        self.m_line, manager = ee.allocate(0x100), ee.allocate(0x100)
        ee.write_int(manager + 0xE8, self.m_line, 4)
        ee.m_stubs.update({
            0x2D6100: lambda *_: manager, 0x2D4BF0: lambda *_: one.m_at,
            0x2D4C10: lambda *_: two.m_at})
        ee.write_int(one.m_at + 0x348, two.m_at, 4)
        ee.write_int(two.m_at + 0x348, one.m_at, 4)
        ee.write_int(one.m_at + 0x530, two.m_at, 4)
        ee.write_int(two.m_at + 0x530, one.m_at, 4)
        for fighter in self.m_fighters:
            ee.write_int(fighter.m_at + 0x340, 16, 4)
            ee.write_int(fighter.m_at + 0x398, 1 + (fighter is two), 4)

    def _aims(self, _control, shot, *_):
        """0x3BD190: from a disc to the opponent; the disc is only here."""
        one = self.m_owners[shot]
        two = next(who for who in self.m_fighters if who is not one)
        a, _b, c = struct.unpack('<3f', self.m_ee.read(two.m_at + 0x30, 12))
        x, _y, z = next(
            disc.m_place for who, disc in self.m_discs
            if disc.m_held and self.m_fighters[who] is one)
        self.m_ee.m_floats[0] = bits(math.atan2(a - x, c - z))
        return 0

    def _stretches(self, *_):
        """0x31D500: how long an arm is now."""
        self.m_long = self.m_ee.m_floats[12]
        return 0

    def _stretched(self, *_):
        self.m_ee.m_floats[0] = self.m_long
        return 0

    def _of(self, address):
        return next(fighter for fighter in self.m_fighters
                    if fighter.m_at == address)

    def _copy(self, place, source, size, *_):
        self.m_ee.write(place, self.m_ee.read(source, size))
        return place

    def _fill(self, place, value, size, *_):
        self.m_ee.write(place, bytes([value & 0xFF]) * size)
        return place

    def _none(self, *_):
        self.m_ee.m_floats[0] = 0
        return 0

    def _one(self, *_):
        self.m_ee.m_floats[0] = bits(1.0)
        return 0

    def _cuts(self, _throw, at, on, *_):
        """0x391390: the sword of 27 in his throw."""
        one = self._of(at)
        if one.m_moves.m_number == 27:
            one.m_drawn = one.m_glows = bool(on)
        return 0

    def _hears(self, channel):
        def hear(source, number, *_):
            if not number & 0x80000000:
                self._of(self.m_ee.word(source + 4)).m_heard.append(
                    (channel, number))
            return 0
        return hear

    def _ring(self, at, *_):
        """Of 16, on the floor or in the air, with a sound of its own."""
        number = self.m_ee.m_registers[8] & 0xFFFFFFFF
        self.m_shakes.append((1, 1.0))
        return self._hears(COMMON)(self.m_ee.word(at + 0x1870), (
            45 if number == 0xFFFFFFFF else number))

    def _blow_voice(self, source, kind, *_):
        """0x1E56F0"""
        at = self.m_ee.word(source + 4)
        number = signed_byte(self.m_ee.read(
            BLOW_VOICES + 5 * self.m_ee.word(at + 0x528) + kind, 1)[0])
        return self._hears(VOICE)(source, number & 0xFFFFFFFF)

    def _stops_time(self, _world, at, *_):
        """0x2D4F60: what is seen and heard of it."""
        self._of(at).m_heard.append((COMMON, 6))
        self.m_sparks.append([EFFECTS, 3, 0, (0, 0, 0), 1.0])
        self._aside(0x1EBBC0, self.m_ee.word(at + 0x186C))
        return 0

    def _aside(self, function, *arguments):
        """Call something from within a call."""
        ee = self.m_ee
        registers, floats = ee.m_registers, list(ee.m_floats)
        kept = ee.read(STACK - 0x4000, 0x4000)      # which it uses as well
        ee.call(function, *arguments)
        ee.write(STACK - 0x4000, kept)
        ee.m_registers = registers
        ee.m_floats[:] = floats

    def _lets_go(self, source, which, place, *_):
        """0x1E5570"""
        number = signed_byte(self.m_ee.read(
            LETS_GO + 124 * which + 4 * self.m_ee.word(
                self.m_ee.word(source + 4) + 0x528) + place, 1)[0])
        return self._hears(VOICE)(source, number & 0xFFFFFFFF)

    def _hit_sound(self, source, kind, guarded, *_):
        """0x1E5860"""
        if kind == 9999:
            return 0
        ee = self.m_ee
        number = ee.word(ee.word(source + 4) + 0x528)
        return self._hears(COMMON)(source, ee.word(
            ee.word(HIT_SOUNDS + 4 * number) + 8 * kind + 4 * (guarded & 255)))

    def _triple(self, address):
        return struct.unpack('<3f', self.m_ee.read(address, 12))

    def _spark(self, kind, place, *_):
        """0x2B8A80"""
        self.m_sparks.append([SPARK, kind, 0, self._triple(place), number_of(
            self.m_ee.m_floats[12])])
        return 0

    def _particle(self, _list, kind, group, *_):
        """0x3899D0, 0x389B10: an effect; what is next says where."""
        self.m_sparks.append([_list, kind, group, None, None])
        return self.m_effect

    def _puts(self, _effect, place, *_):
        if self.m_sparks and self.m_sparks[-1][3] is None:  # not a moved one
            self.m_sparks[-1][3] = self._triple(place)
        return 0

    def _sizes(self, _effect, size, *_):
        if self.m_sparks and self.m_sparks[-1][4] is None:
            self.m_sparks[-1][4] = self._triple(size)[0]
        return 0

    def _reaches(self, at, frame):
        return frame & 0x80000000 != 0 or (
            self._of(at).m_action.frame >= frame)

    def _sword(self, at, which, frame, *_):
        """0x2E7710: 12 draws it, and so on; is the motion that far?"""
        one, reaches = self._of(at), self._reaches(at, frame)
        if reaches and which in (GLOWS, FADES):
            one.m_glows = which == GLOWS
        elif reaches and which in (SHEATHED, DRAWN):
            self._hold(None, at, which == DRAWN, frame)
        elif reaches and which == RISES:
            one.m_glows = False
        return reaches

    def _streak(self, _blade, _at, _on, *_):    # it only draws while it glows
        return 0

    def _glow(self, _blade, at, on, frame, *_):
        if self._reaches(at, frame):
            self._of(at).m_glows = bool(on)
        return 0

    def _hold(self, _blade, at, on, frame, *_):
        """0x38AC90: in the hand, or on the back."""
        one = self._of(at)
        if self._reaches(at, frame) and one.m_drawn != bool(on):
            one.m_drawn, one.m_glows = bool(on), False
        return 0

    def _armoured(self, at, *_):
        """Which kinds of hits the six entries of a list keep off."""
        kinds = 0
        for entry in range(at + 4, at + 52, 8):
            if self.m_ee.read(entry + 4, 1)[0]:
                kinds |= self.m_ee.word(entry)
        self.m_ee.write_int(at + 0x34, kinds, 4)
        return 0

    def _changes(self, at, which, *_):
        """0x361240: the sword that counts now."""
        self._of(at).m_other_sword = bool(which)
        for place in (0x11C, 0x120):
            self.m_ee.write_float(self.m_ee.word(at + 0x1878) + place, (
                self.m_ee.read_float(0x4FA3A0) if which else 0.0))
        return 0

    def _walks(self, _state, at, *_):
        """0x38A7E0: how fast the motion of a walk goes, as for 27."""
        self.m_ee.m_floats[0] = bits(self.m_ee.read_float(
            0x4FA934) if self._of(at).m_other_sword else 1.0)
        return 0

    def _takes(self, at, _which, how, *_):
        """0x360E20: on the back, or in a hand."""
        self._of(at).m_drawn = bool(how)
        return 0

    def _to_float(self, value, *_):
        self.m_ee.m_floats[0] = value
        return 0

    def _trigonometry(self, function):
        ee = self.m_ee
        value, = struct.unpack('<f', struct.pack(
            '<I', ee.m_floats[12] & 0xFFFFFFFF))
        ee.m_floats[0], = struct.unpack('<I', struct.pack(
            '<f', function(value)))
        return 0

    def _constructors(self):
        """Start-up code gives each state its class: place to class."""
        registers, found = {}, {}
        for address in CONSTRUCTORS:
            word = self.m_ee.word(address)
            op, source, target = word >> 26, word >> 21 & 31, word >> 16 & 31
            if op == 15:
                registers[target] = (word & 0xFFFF) << 16
            elif op == 9 and source in registers:
                registers[target] = registers[source] + signed(word)
            elif op == 0x2B and source == 28 and target in registers:
                found[GLOBALS + signed(word)] = registers[target]
        return found

    def _gives(self, value):
        self.m_ee.m_floats[0], = struct.unpack('<I', struct.pack('<f', value))
        return 0

    def _spirit(self, *_):
        """How strong the ball of the model is before this frame."""
        return self._gives(self.m_spirit.m_power if self.m_spirit else 15.0)

    def _spirit_aims(self, *_):
        return self._gives(self.m_spirit.aim())

    def _leaves(self, at, *_):
        if self.m_ee.m_registers[31] >> 8 == NIMBUS >> 8:
            return self.m_cloud
        self.m_thrown.append(at)
        ee = self.m_ee
        if ee.word(at + 0x538) == THROWS:
            return self.m_blast
        if ee.word(at + 0x538) != SPECIAL:
            return 0
        shot = ee.allocate(0x700)
        for offset in (0x594, 0x598):
            part = shot
            for _depth in range(4):                 # models in models
                new = ee.allocate(0x200)
                ee.write_int(part + offset, new, 4)
                part, offset = new, 16
        ee.write_int(shot, 0x4F50A0, 4)
        ee.write_int(shot + 0x4F4, self.m_blast, 4)
        self.m_fired.append((self._of(at), shot, [0, 0, 0]))
        self.m_owners[shot] = self._of(at)
        return shot

    def _fires(self, _control, shot, *_):
        """The start of a shot: which record, and which hit it is at."""
        registers = self.m_ee.m_registers
        for _who, one, what in self.m_fired:        # none is of a throw
            if one == shot:
                what[:] = (registers[10] & 0xFFFFFFFF, registers[9] & 0xFF,
                           registers[8] & 0xFFFFFFFF)
        return 0

    def fired(self, fighter):
        """Record, hit, bone, place on it and turn of new shots of one."""
        ee, out = self.m_ee, []
        for one, shot, (record, level, _hits) in self.m_fired:
            if one is fighter and record in RECORDS:
                floats = struct.unpack('<3f', ee.read(shot + 0x540, 12))
                turns = struct.unpack('<2f', ee.read(shot + 0x4E0, 8))
                out.append((record, level, ee.read_int(shot + 0x550, 1), *(
                    round(value, 3) + 0.0 for value in (*floats, *turns))))
        return out

    def burns_out(self, fighter):
        """0x1CD7F0: nothing of the last move 32 is left; it tells nobody."""
        word = self.m_ee.word
        index = [kind for kind, _commands in SPECIALS[4]].index(32)
        self.m_ee.write_int(word(
            word(fighter.m_at + 0x186C) + 8 + 4 * index) + 32, 0, 4)

    def keep(self, fighter, ball):
        """0x3C1780: the ball of move 69 is there, and maybe called."""
        ee = self.m_ee
        if self.m_kept is None:
            self.m_kept = ee.call(0x1CD7F0, fighter.m_at, ee.call(
                0x1CC1E0, fighter.m_at))
        ee.write_int(self.m_kept, ball.m_state != 'gone', 4)
        ee.write_int(self.m_kept + 4, ee.word(
            self.m_kept + 4) & ~1 | ball.m_call, 4)

    def carried(self, fighter):
        """The hits that new shots of one bring along."""
        return [id(fighter.m_holders[hits] or None)
                for one, _shot, (record, _level, hits) in self.m_fired
                if one is fighter and record in RECORDS]

    def _sweep(self, *_):
        ee = self.m_ee
        start, end = (struct.unpack('<3f', ee.read(ee.m_registers[index], 12))
                      for index in (9, 10))
        stop = (self.m_floor(start, end) if ee.m_registers[6] == 2 else
                self.m_wall and self.m_wall(start, end, 3.5))
        if not stop:
            return 0
        normal, flags = side_of(stop)
        ee.write(ee.m_registers[11], struct.pack('<4f', *stop, 1))
        ee.write(ee.read_int(ee.m_registers[29] + 8, 4), struct.pack(
            '<4f', *normal, 1))
        met = self.m_met[ee.m_registers[6]]
        ee.write_int(ee.word(met + 184) + 8, flags, 4)
        return met

    def bones(self, all_of_them=False):
        """Where 4 leaps from, and to: the middle, and five below a head.

        Move 137 looks for hands and a chest as well.
        """
        ee = self.m_ee
        for fighter in self.m_fighters:
            x, y, z = fighter._floats(0x30, 3)
            nodes = ee.word(fighter.m_at + 0x7B0)
            for offset in (32, 44, 60, 72, 84, 92, 96)[
                    :None if all_of_them else 1]:
                ee.write(ee.word(nodes + offset) + 0x70, struct.pack(
                    '<4f', x, y, z, 1))
            turn, = fighter._floats(0x2C4, 1)
            c, s, ground = math.cos(turn), math.sin(turn), ee.word(
                nodes + 28)
            ee.write(ground + 0x70, struct.pack('<4f', x, y, z, 1))
            ee.write(ground + 0xF0, struct.pack(
                '<16f', c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, x, y, z, 1))
            ee.write(ee.word(nodes + 40) + 0xF0, struct.pack(
                '<16f', 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1))

    def step(self, buttons):
        self.m_thrown.clear()
        self.m_fired.clear()
        self.m_sparks.clear()
        self.m_shakes.clear()
        for fighter in self.m_fighters:
            fighter.m_heard.clear()
        for fighter, held in zip(self.m_fighters, buttons):
            fighter.step(held)
        self.m_ee.call(LINE, self.m_line)
        self.m_ee.call(PUSH, 0)
        for fighter in self.m_fighters:
            self.m_ee.call(SETTLE, fighter.m_at)


class c_native_camera:
    """0x2B2EC0; how far down the picture a point is comes from the model."""

    def __init__(self, match):
        self.m_ee, self.m_match = match.m_ee, match
        ee, write = self.m_ee, self.m_ee.write_int
        self.m_at = at = ee.allocate(0x400)
        self.m_scene, self.m_data = ee.allocate(0x400), ee.allocate(0x400)
        owner, link = ee.allocate(0x40), ee.allocate(0x40)
        write(at + 8, owner, 4)
        write(owner + 16, self.m_scene, 4)
        write(self.m_scene + 0x1B0, self.m_data, 4)
        write(0x4FD070, link, 4)
        ee.write_float(at + 0x2B0, 1.0)
        for offset in (0x2E8, 0x3B0):
            for index, fighter in enumerate(match.m_fighters):
                write(at + offset + 4 * index, fighter.m_at, 4)
        for offset in (0x324, 0x364, 0x3A4):
            ee.write_float(at + offset, 30.0)
        ee.m_stubs.update({
            0x1CB640: lambda *_: 1, 0x1CB670: lambda *_: 0,
            0x1C4550: lambda *_: 0, 0x1C4B80: lambda *_: 0,
            0x2B59E0: self._still, 0x1C42A0: self._down})
        self._feet()
        ee.call(0x2B3330, at)

    def _still(self, _shaker, place, *_):
        self.m_ee.write(place, bytes(16))

    def _floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(
            address, 4 * count))

    def state(self):
        roll, = self._floats(self.m_data + 0x1A4, 1)
        view, = self._floats(self.m_at + 0x324, 1)
        return (*self._floats(self.m_data + 0x150, 3),
                *self._floats(self.m_data + 0x160, 3),
                math.degrees(roll), view)

    def _down(self, _scene, point, place, *_):
        *place_, roll, view = self.state()
        self.m_ee.write_float(place + 4, row(
            (place_[:3], place_[3:], roll, view), self._floats(point, 3)))

    def _feet(self):
        ee = self.m_ee
        for fighter in self.m_match.m_fighters:
            x, y, z = fighter._floats(0x30, 3)
            ee.write(ee.word(ee.word(fighter.m_at + 0x7B0) + 24) + 0x70,
                     struct.pack('<4f', x, y - 5.8, z, 1))

    def step(self):
        self._feet()
        self.m_ee.call(0x2B2EC0, self.m_at, self.m_scene)


def compare_hand_over(elf, lengths, apart, other, frames=80):
    """0x2B3130: the match goes on from the camera of a script."""
    places = (-apart / 2, 0, 0), (apart / 2, 0, 0)
    moves = [c_moves(number, lengths) for number in (1, 2)]
    match = c_native_match(elf, moves, places, flat_floor, None)
    fighters = [c_fighter(*pair) for pair in zip(moves, places)]
    fighters[0].m_other, fighters[1].m_other = fighters[::-1]
    camera, native = c_fight_camera(fighters), c_native_camera(match)
    ee = match.m_ee
    scene, (eye, target, roll, view) = ee.allocate(0x400), other
    way = [(b - a) / math.dist(eye, target) for a, b in zip(eye, target)]
    for offset, values in ((0x150, (*eye, 1)), (0x160, (*target, 1)),
                           (0x180, (*way, 0)),
                           (0x1A4, (math.radians(roll),)),
                           (0x1C8, (math.radians(view),))):
        ee.write(scene + offset, struct.pack('<%df' % len(values), *values))
    ee.call(0x2B3130, native.m_at, scene)
    camera.take_over(other)
    seen = []
    for frame in range(frames):
        eye, target, roll, view = camera.camera()
        left, right = native.state(), (*eye, *target, roll, view)
        if max(abs(a - b) for a, b in zip(left, right)) > 0.02:
            raise AssertionError('frame %d: camera %r, not %r' % (
                frame, left, right))
        seen.append(right)
        camera.step()
        native.step()
    return seen


def of_model(fighter):
    return dict(
        state=fighter.m_state, position=fighter.m_position,
        angle=(fighter.m_angle,), speed=fighter.m_speed,
        super=fighter.m_super, health=fighter.m_health,
        combo=fighter.m_combo, stop=fighter.m_stop,
        stance=fighter.m_stance, ki=(fighter.m_ki,), ground=fighter.m_grounded,
        action=(fighter.m_slot, fighter.m_action.m_index,
                fighter.m_action.frame),
        safe=(fighter.m_safe, fighter.m_ungrabbed, fighter.m_unpushed),
        sword=(False, False) if fighter.m_sword is None else (
            fighter.m_sword.m_state != SHEATHED, fighter.m_sword.m_way > 0),
        since=(min(17, fighter.m_since), int(fighter.m_locked))
        if fighter.m_state in SWINGS else (0, 0),
        homes=fighter.homes_late(), heard=heard(near_sounds(fighter)))


def near_sounds(fighter):
    """Without those of shots, which do not fly in the original here."""
    far = list(fighter.m_far)
    return [sound for sound in fighter.m_heard if not (
        sound in far and far.remove(sound) is None)]


def heard(sounds):
    """What is up to chance is not compared."""
    return sorted(str(sound) for sound in sounds if sound[0] != CRY or (
        sound[1] not in (LIES, LIES + 1)))


def flashed(sparks):
    """What began, with its size where that is not up to chance."""
    return sorted((what, kind, group, 0 if what == SPARK or (
        kind, group) in ((25, 1), (29, 0)) else round((size or 1.0) + 1e-4, 2))
        for what, kind, group, _place, size, *_turn in sparks)


def differs(one, two, tolerance=2e-3):
    if not isinstance(one, tuple) or not isinstance(two, tuple):
        if not isinstance(one, (tuple, list)) or isinstance(one, list) and (
                not one or isinstance(one[0], str)):
            return one != two
    if isinstance(one[0], int) and isinstance(two[0], int):
        return tuple(one) != tuple(two)
    return any(abs(a - b) > tolerance for a, b in zip(one, two))


def read_numbers(elf, number):
    """What `arika/fight/native_fight_data.py` says of a fighter, from the
    ELF."""
    reader = c_elf_reader(elf)

    def table(address, count):
        pointer, = struct.unpack('<I', reader.read(address + 4 * number, 4))
        return struct.unpack('<%df' % count, reader.read(pointer, 4 * count))
    size, thick, tall, wide, height, *_rest = table(BODIES, 7)
    moves = table(MOVES, 41)
    return ((size, thick, tall, wide, height, *moves[:5]),
            [moves[place:place + 3] for place in range(5, 23, 3)], moves[40],
            (moves[23], moves[25], moves[39], *struct.unpack(
                '<f', reader.read(HOVER + 4 * number, 4)),
             struct.unpack('<I', reader.read(struct.unpack(
                 '<I', reader.read(KI + 4 * number, 4))[0], 4))[0]))



def read_own(reader, number):
    """What the class of a fighter puts into it: offset to value.

    The functions in `OWN_TABLES` do so; 11 begins like 9.
    """
    def word(address):
        return struct.unpack('<I', reader.read(address, 4))[0]
    out = {}
    for address in OWN_TABLES.get(number, ()):
        registers, last = {28: GLOBALS}, False
        while True:
            code = word(address)
            op, source = code >> 26, code >> 21 & 31
            target = code >> 16 & 31
            if op == 15:
                registers[target] = (code & 0xFFFF) << 16
            elif op == 9 and source in registers:
                registers[target] = registers[source] + signed(code)
            elif op == 0x2B and target in registers and source != 29:
                out[code & 0xFFFF] = registers[target]
            if last:
                break
            last = code == 0x03E00008               # and what follows it
            address += 4
    return out


def read_attacks(elf, number, slots):
    """When its blows are over, and these of its actions, from the ELF."""
    reader = c_elf_reader(elf)

    def word(address):
        return struct.unpack('<I', reader.read(address, 4))[0]
    ends, own = word(ENDS + 4 * number), read_own(reader, number)
    out = {}
    for slot, count in slots.items():
        place = own.get(0x800 + 4 * slot) or word(ACTION_TABLE + 4 * slot)
        out[slot] = []
        for at in range(place, place + 20 * count, 20):
            motion, variant, speed, start, end, flags = struct.unpack(
                '<HHfffI', reader.read(at, 20))
            out[slot].append((motion, variant, start, end, flags, speed))
    return [word(ends + 4 * kind) for kind in (*range(8), 16, 17)], out


def compare(elf, numbers=(2, 29), seed=0, frames=600, positions=(
        (-15, 0, 0), (15, 0, 0)), lengths=None, script=None, floor=flat_floor,
            wall=None, trails=None, steer=None, hits=None,
            meets=None, pose=None, blasts=None, moves=None, gauge=0,
            shared=0, own=0):
    chooser = random.Random(seed)
    if moves is None:
        moves = [c_moves(number, lengths, trails, hits) for number in numbers]
    native = c_native_match(elf, moves, positions, floor, wall, shared, own)
    fighters = [c_fighter(*pair, floor, wall, c_skills(
        shared=shared, own=own * (not place)))
        for place, pair in enumerate(zip(moves, positions))]
    fighters[0].m_other, fighters[1].m_other = fighters[1], fighters[0]
    for left, fighter in zip(native.m_fighters, fighters):
        fighter.m_first = True              # replaced in the original
        fighter.m_super = gauge
        native.m_ee.write_int(left.m_gauge + 0x1C, gauge, 4)
    if blasts is not None:
        blasts = blasts(fighters)
    native.m_may_grow = lambda: any(
        beam.may_grow() for beam in blasts.m_beams
        if hasattr(beam, 'may_grow')) if blasts else False
    camera, native_camera = c_fight_camera(fighters), c_native_camera(native)
    held, taps, seen = [0, 0], [[], []], set()
    for frame in range(frames):
        if steer is not None:
            held = steer(fighters)
        for index in range(2 if steer is None else 0):
            if script is not None:
                held[index] = script(index, frame)
            elif taps[index]:
                held[index] = taps[index].pop()
            elif chooser.random() < 0.05:           # blows, not with guard
                taps[index] = [button for _blow in range(chooser.randint(1, 5))
                               for button in (0, 0, chooser.choice(
                                   (LIGHT, LIGHT, HEAVY)) | chooser.choice((
                                       0, 0, UP, DOWN, AHEAD, BACK)))
                               for _frame in range(chooser.randint(1, 5))]
            elif chooser.random() < 0.02:           # a direction twice
                way = chooser.choice((UP, DOWN, AHEAD, BACK))
                taps[index] = [way] * chooser.randint(1, 5) + [
                    0] * chooser.randint(1, 16) + [way] * chooser.randint(1, 5)
            elif chooser.random() < 0.08:
                held[index] = chooser.choice((0, UP, DOWN)) | chooser.choice(
                    (0, AHEAD, BACK)) | chooser.choice(
                        (0, 0, JUMP, GUARD, JUMP | GUARD))
        native.bones(any(
            getattr(one, 'm_kind', None) == 137 for one in fighters))
        native.m_discs = [
            (fighters.index(shot.m_owner), shot) for shot in getattr(
                blasts, 'm_beams', ()) if isinstance(shot, c_disc)]
        native.m_spirit = next((shot for shot in getattr(
            blasts, 'm_beams', ()) if isinstance(shot, c_spirit)), None)
        for left, right in zip(native.m_fighters, fighters):
            if right.m_ball is not None:
                native.keep(left, right.m_ball)
        native.step(held)
        for two, hit, one, angle in step_match(
                fighters, held, camera, meets,
                pose and (lambda: pose(fighters)), blasts):
            pair = [native.m_fighters[fighters.index(which)]
                    for which in (two, one)]
            pair[0].take(hit, pair[1], angle)
        for two, hit, one, angle, pitch in blasts.m_met if blasts else ():
            pair = [native.m_fighters[fighters.index(which)]
                    for which in (two, one)]
            pair[0].take(hit, pair[1], angle, True, pitch)
            seen.add('blast')
        for left, right in zip(native.m_fighters, fighters):
            if right.m_grown != 1 and abs(
                    left._floats(0x318, 1)[0] - right.m_grown) > 1e-3:
                raise AssertionError('frame %d: as large as %r' % (
                    frame, right.m_grown))
            if native.m_thrown.count(left.m_at) != len(right.m_thrown):
                raise AssertionError('frame %d: throws %d, not %d (%r)' % (
                    frame, native.m_thrown.count(left.m_at),
                    len(right.m_thrown), right.m_slot))
            theirs = native.fired(left)
            ours = [shot.fired() for shot, _hits in right.m_thrown if (
                isinstance(shot, c_shot))]
            if len(theirs) != len(ours) or any(
                    one[:3] != two[:3] or max(abs(a - b) for a, b in zip(
                        one[3:], two[3:])) > 0.003
                    for one, two in zip(theirs, ours)):
                raise AssertionError('frame %d: shots %r, not %r' % (
                    frame, theirs, ours))
            theirs = native.carried(left)
            ours = [id(shot.m_hits or None)     # those of the same motion
                    for shot, _hits in right.m_thrown
                    if isinstance(shot, c_shot)]
            if theirs != ours:
                raise AssertionError('frame %d: shots bring %r, not %r' % (
                    frame, theirs, ours))
        for left in native.m_fighters:
            left.level()
        for left, right in zip(native.m_fighters, fighters):
            if blasts and right.m_moves.m_number == 4 and not burning(right):
                native.burns_out(left)
        for left, right in zip(native.m_fighters, fighters):
            if right.m_caught:              # by a sphere of its motion
                native.m_ee.call(0x1CB5E0, left.m_at, 0x200000, 1)
            if right.m_parried and right.m_safe:    # 0x2AE1A0
                native.m_ee.call(0x1CB5E0, left.m_at, 0x4000, 1)
                native.m_ee.call(0x1D2C50, native.m_ee.word(
                    left.m_at + 0x1844), 1)
            if right.m_landed:              # 0x2AD54C
                native.m_ee.call(0x1CB5E0, left.m_at, 0x1000, 1)
        native_camera.step()                # it tells who is mirrored
        for fighter in native.m_fighters:
            fighter.look()
            if fighter.m_moves.m_number == 10 and native.m_ee.word(
                    fighter.m_at + 0x540) != 2:     # 0x3B12D0
                native.m_ee.call(0x2D98D0, fighter.m_at)
        for fighter in fighters:
            if fighter.m_stance != 2:           # and leaves here, too
                for cloud in fighter.m_clouds:
                    cloud.m_leaves = True
        theirs = flashed(
            (SPARK if what == SPARK else EFFECT, *rest)
            for what, *rest in native.m_sparks if (
                what in (SPARK, EFFECTS) and rest[0] != TRAIL))
        ours = [one for right in fighters for one in right.m_shakes]
        if sorted(native.m_shakes) != sorted(ours):
            raise AssertionError('frame %d: trembles %r, not %r (%r)' % (
                frame, native.m_shakes, ours, [
                    one.m_state for one in fighters]))
        ours = flashed([
            one for right in fighters for one in right.m_sparks] + [
                (EFFECT, news[1], 0, None, 1.0) for right in fighters
                for news in right.m_news if news[0] == 'dazed'])
        if theirs != ours:
            raise AssertionError('frame %d: flashes %r, not %r (%r)' % (
                frame, theirs, ours, [one.m_state for one in fighters]))
        for index, fighter in enumerate(fighters):
            if fighter.m_state == TURN and (
                    fighter.m_left > math.pi - TURN_STEP - 0.001):
                # Facing exactly away, rounding tells left from right.
                fighter.m_way, = native.m_fighters[index]._floats(0x318, 1)
                fighter.m_angle, = native.m_fighters[index]._floats(0x2C4, 1)
            left = native.m_fighters[index].state()
            right = of_model(fighter)
            seen.add(left['state'])
            for key in KEYS:
                if key == 'angle':
                    right[key] = tuple(
                        one + math.remainder(two - one, math.tau)
                        for one, two in zip(left[key], right[key]))
                if differs(left[key], right[key]):
                    raise AssertionError(
                        'frame %d, fighter %d, buttons %#x: %s is %r, not %r'
                        ' (state %d)' % (frame, index, held[index], key,
                                         left[key], right[key],
                                         left['state']))
            # Equal again, so that the rounding of 32 bits does not add up.
            fighter.m_position = list(left['position'])
            fighter.m_speed = list(left['speed'])
            fighter.m_angle, = left['angle']
            fighter.m_last = list(fighter.m_position)
        eye, target, roll, view = camera.camera()
        left, right = native_camera.state(), (*eye, *target, roll, view)
        if differs(left, right, 0.02):
            raise AssertionError('frame %d: camera %r, not %r' % (
                frame, left, right))
    return seen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--frames', type=int, default=600)
    parser.add_argument('--seeds', type=int, default=4)
    args = parser.parse_args()
    elf, seen = args.elf.read_bytes(), set()
    for seed in range(args.seeds):
        seen |= compare(elf, seed=seed, frames=args.frames)
    print('equal in %d frames; states %s' % (
        args.seeds * args.frames, sorted(seen)))


if __name__ == '__main__':
    main()
