"""The 3D side of the wish scene, frame by frame (EU beta, app 43).

`c_wish_stage` follows the parts of the cutscenes: the arrival (0x401430), the
call (0x3FE350), the rise (0x3FFE20, 0x4003B0), "Select one" (0x4007B0), "Very
well" (0x4153F0) and the farewell (0x4018A0, 0x4021D0). One wish has a scene of
its own in between and after (0x414760, 0x4152A0). It says where the
camera, the dragon, the seven balls, the six rings of light and the fighter are;
nothing here draws. `tests/wish_stage_oracle.py` runs the original code beside
it.
"""
import math
import random

from arika.fight.effects import c_effect
from arika.formats.face_player import c_face_player
from arika.formats.faces import parse_face

PLACE, CENTRE = (-170.0, 29.0, 12.0), 0.2       # 0x4010D0
# The parts of stg/sgmk36/sgmk36eff in the order of the game (0x48E100).
NODES = ('BDAA', 'BDAB', 'BDBA', 'BLBF', 'BLBG', 'BLAA', 'BLAB', 'BLBA',
         'BLBB', 'BLBC', 'BLBD', 'BLBH', 'BLBE', 'BDBB', 'HDAA', 'HDAB',
         'HDBA', 'HDBA 2', 'HDBA 3', 'HDBA 4')
BALLS, RINGS = (5, 6, 7, 8, 9, 10, 12), (14, 15, 16, 17, 18, 19)
CALL_PATHS = (17, 19, 21, 23, 25, 27, 29)       # the balls, by part
RISE_PATHS = (18, 20, 22, 24, 26, 28, 30)
LEAVE_PATHS = (50, 51, 52, 53, 54, 55, 56)
RING_PATHS = (31, 33, 35, 32, 34, 36)
# Some fighters call the dragon longer (0x4B38A0): another camera, and a wait.
SPEECHES = {fighter: 1 for fighter in (
    2, 3, 4, 5, 9, 11, 23, 24, 25, 27, 29, 30)} | {
    fighter: 2 for fighter in (1, 22, 26)}
WAITS = (0, 60, 120)
NIGHT = 0.8                                     # how dark it gets
WAIT_FOR, RISES, LOOKS, LOWERS, TALKS = range(5)
DRAGON_MOTIONS = {WAIT_FOR: 'msgmk3601l', RISES: 'msgmk3602',
                  LOOKS: 'msgmk3603l', LOWERS: 'msgmk3601l',
                  TALKS: 'msgmk3603l'}
# Oolong, stg/sgmk40, by the order of 0x48E4D0 (0x2A0160).
OOLONG_MOTIONS = (('msgmk4001l',), ('msgmk4001l',),
                 ('msgmk4002a', 'msgmk4002l'), ('msgmk4003',),
                 ('msgmk4004l',))
OOLONG_BANK, OOLONG_LINE = 15, 5                  # snd/srngal
# The game means to pick one of 9 to 12, but asks for the first or for memory
# behind the list (0x414090).
OUTRAGED = 9
# The effects: sgmk36eff.ebz, and number 27 of the common ones.
BURST, RUSH = 'burst', 'rush'
CENTRE_OF_BALLS, AHEAD = (0.0, 9.18, 21.62945), 200.0
# The channels of the looping sounds.
BREATH, ROAR, WIND, CLOTH = 0x21, 0x22, 0x23, 0x24
FIGHTER_BANK = 10               # and his number: ply/pXX/pXXsrn
# The poses of ply/snr by number, from the table at 0x49E5C0.
FIGHTER_MOTIONS = {
    10: ('msnr0001l',), 11: ('msnr0002a', 'msnr0002l'), 12: ('msnr0003l',),
    13: ('msnr0010l',), 14: ('msnr0011',), 15: ('msnr0012a', 'msnr0012l'),
    16: ('msnr0013',), 17: ('msnr0014l', 'msnr0014z')}
POSE_TIMES = {17: 2.0}          # seconds of the first; else it plays once


def quaternion(degrees):
    """(x, y, z, w) of three angles, as 0x3FF7F4 puts them together."""
    halves = [0.5 * math.pi * value / 180.0 for value in degrees]
    sx, sy, sz = map(math.sin, halves)
    cx, cy, cz = map(math.cos, halves)
    return (cz * (sx * cy) - sz * (cx * sy), sz * (sx * cy) + cz * (cx * sy),
            sz * (cx * cy) - cz * (sx * sy), sz * (sx * sy) + cz * (cx * cy))


class c_place:
    """Where one thing is, and whether it is shown."""

    def __init__(self, position=(0.0, 0.0, 0.0), shown=False):
        self.m_position, self.m_shown = position, shown
        self.m_rotation = self.m_scale = None   # None: as the model has it

    def follow(self, paths, index, frame, base, only=(0, 1, 2)):
        position, rotation, scale = paths.object(index, frame)
        if 0 in only:
            self.m_position = tuple(map(sum, zip(position, base)))
        if rotation is not None and 1 in only:
            self.m_rotation = quaternion(rotation)
        if scale is not None and 2 in only:
            self.m_scale = scale


class c_wish_stage:
    """`play` starts a scene, `step` moves it on; `done` once it is over."""

    def __init__(self, paths, fighter=1, height=6.55, chooser=random,
                 ground=None, lips=None, effects=None):
        """`ground` gives the height of the floor at an x and z, or None.

        `lips` is stg/s11/shen.ani; without it the fighter's face rests.
        `effects` are the files of the two effects, BURST and RUSH.
        """
        self.m_number, self.m_programs = fighter, None
        if lips is not None:
            source = parse_face(lips)
            programs = {program['offset']: program['records']
                        for program in source['programs']}
            self.m_programs = [[programs[offset] for offset in group[
                'program_offsets']] for group in source['groups']]
            self.m_face = c_face_player(seed=chooser.getrandbits(32))
        self.m_files, self.m_effects = effects or {}, {}
        self.m_expression = None        # what the face shows in this frame
        self.m_spoken = None            # (track, line) that has just begun
        self.m_chooser, self.m_ground = chooser, ground
        self.m_paths, self.m_speech = paths, SPEECHES.get(fighter, 0)
        x, y, z = PLACE
        self.m_base = (x, y - (height - CENTRE), z)
        self.m_middle = PLACE           # the fighter's middle stands here
        self.m_dragon = c_place()
        self.m_nodes = [c_place() for _ in NODES]
        self.m_fighter = c_place(PLACE, True)
        self.m_oolong, self.m_prize = c_place(), c_place()
        self.m_oolong_motion, self.m_oolong_age = 0, 0
        self.m_oolong_line, self.m_oolong_line_age = 0, 0
        self.m_night, self.m_shade = 0.0, 1.0
        self.m_age = 0                  # frames that the water has moved
        self.m_motion, self.m_dragon_age = WAIT_FOR, 0
        self.m_pose, self.m_pose_age = 10, 0
        self.m_flare = 0                # frames since the balls lit up
        self.m_flash = 0                # frames left of the white flash
        self.m_line, self.m_line_age = 0, 0     # of shen.ani; 0 is silence
        self.m_camera, self.m_view = 0, None
        self.m_parts, self.m_frame, self.m_summons = [], 0, False
        self.m_sounds, self.m_hums = [], []     # started in this frame
        self._look(0)

    # What the scenes are made of.

    def play(self, scene):
        self.m_parts = list({
            'summon': [self._arrive, self._call, self._rise, self._lower,
                       self._ask],
            'answer': [self._ask],
            'popular': [self._meet, self._shout, self._wonder, self._agree,
                        self._steal],
            'leave': [self._leave, self._morning],
            'alone': [self._alone]}[scene])
        self.m_summons, self.m_frame = scene == 'summon', 0

    def done(self):
        return not self.m_parts

    def skip(self):
        """Start ends a scene at once (0x400C40, 0x4158F0, 0x4148E4)."""
        self.m_hums = [(None, 0.0)]                     # 0x2FCBA0
        self.m_effects.pop(RUSH, None)
        if not self.m_summons:
            self.m_parts, self.m_line = [], 0
            self.m_oolong.m_shown = self.m_prize.m_shown = False
            return
        self.m_parts, self.m_motion, self.m_dragon_age = [], TALKS, 0
        self.m_line = 0
        self.m_camera = 6
        self._look(self.m_paths.length(6))
        self._turn(42, 180)
        self.m_dragon.m_shown = True
        self._stand(39, 30, 13)
        self.m_night = 1.0
        self._hum(ROAR, 15, 1.0)
        self._hum(BREATH, 13, 0.15)
        for index in BALLS + RINGS:
            self.m_nodes[index].m_shown = False

    def step(self):
        """One frame; returns the sounds that start in it.

        `m_hums` has the looping ones (0x2FC320): (channel, bank, number,
        volume) starts one, (channel, seconds) fades it out, and (None, 0.0)
        ends them all. A `skip` adds to those of its frame.
        """
        self.m_sounds, self.m_hums, self.m_spoken = [], [], None
        self.m_dragon_age += 1
        self.m_age += 1
        self.m_pose_age += 1
        self.m_line_age += 1
        self.m_oolong_age += 1
        self.m_oolong_line_age += 1
        self.m_flare += self.m_flare > 0
        self.m_flash -= self.m_flash > 0
        if self.m_parts and not self.m_parts[0](self.m_frame):
            self.m_parts.pop(0)
            self.m_frame = 0
            if self.m_parts:
                self.m_parts[0](0)
        self.m_frame += 1
        self.m_effects = {kind: effect for kind, effect in
                          self.m_effects.items() if effect[0].step()}
        if self.m_programs is not None:
            self.m_expression = self.m_face.tick()
        return tuple(self.m_sounds)

    def light(self):
        """How bright the stage is, from 1 down to 0.2."""
        return 1.0 - NIGHT * self.m_night

    # Pieces that the parts share.

    def _look(self, frame):
        self.m_view = [*self.m_paths.camera(self.m_camera, frame)]
        for index in (0, 1):
            self.m_view[index] = tuple(map(sum, zip(
                self.m_view[index], self.m_base)))

    def _follow(self, camera, frame):
        """Move the camera; false when its path is over."""
        self.m_camera = camera
        self._look(frame)
        return frame <= self.m_paths.length(camera)

    def _turn(self, index, frame):
        self.m_dragon.follow(self.m_paths, index, frame, self.m_base)

    def _stand(self, index, frame, pose=None, turn=(0,)):
        self.m_fighter.follow(
            self.m_paths, index, frame, self.m_middle, turn)
        if pose is not None:
            self.m_pose, self.m_pose_age = pose, 0

    def _move(self, motion):
        self.m_motion, self.m_dragon_age = motion, 0

    def _burst(self):
        """Light around the balls (0x28FC10)."""
        if BURST in self.m_files:
            self.m_effects[BURST] = c_effect(
                self.m_files[BURST], 1, self.m_chooser), tuple(
                    map(sum, zip(self.m_base, CENTRE_OF_BALLS)))

    def _rush(self, new=False):
        """Lines that rush past the camera, always ahead of it."""
        if new and RUSH in self.m_files:
            self.m_effects[RUSH] = c_effect(
                self.m_files[RUSH], 2, self.m_chooser), None
        if RUSH in self.m_effects:
            eye, target = self.m_view[:2]
            way = [b - a for a, b in zip(eye, target)]
            far = AHEAD / (math.hypot(*way) or 1.0)
            self.m_effects[RUSH] = self.m_effects[RUSH][0], tuple(
                a + far * b for a, b in zip(eye, way))

    def _speak(self, line):
        self.m_line, self.m_line_age = line, 0

    def _balls(self, indices, frame):
        for node, index in zip(BALLS, indices):
            self.m_nodes[node].follow(
                self.m_paths, index, frame, self.m_base, (0,))

    def _show(self, nodes, shown=True):
        for node in nodes:
            self.m_nodes[node].m_shown = shown

    def _hum(self, channel, number, volume=1.0, bank=7):
        self.m_hums.append((channel, bank, number, volume))

    def _fade(self, channel, seconds=1.0):
        self.m_hums.append((channel, seconds))      # 0x2FCB30

    def _play(self, *numbers):
        self.m_sounds.extend((7, number) for number in numbers)

    def _walk(self, index, frame, turn=True):
        """Move Oolong; his feet stay on the ground (0x1A4B80)."""
        self.m_oolong.follow(self.m_paths, index, frame, self.m_base,
                            (0, 1) if turn else (0,))
        x, _y, z = self.m_oolong.m_position
        floor = self.m_ground(x, z) if self.m_ground else None
        if floor is not None:
            self.m_oolong.m_position = x, floor, z

    def _act(self, motion):
        self.m_oolong_motion, self.m_oolong_age = motion, 0

    def _say(self, *numbers):
        number = self.m_chooser.choice(numbers)
        self.m_sounds.append((OOLONG_BANK, number))
        return numbers.index(number) if number in numbers else 0

    def _talk(self, track, line):
        """Move the fighter's face to a line (0x1E60A0)."""
        self.m_spoken = track, line
        if self.m_programs is not None:
            self.m_face.start_program(self.m_programs[track][line])

    # The parts, by frame; false when there is nothing left to do.

    def _arrive(self, frame):
        if frame == 0:
            self.m_dragon.m_shown = False
            self._play(0)
        return self._follow(0, frame)

    def _call(self, frame):
        if not self._follow(1 + self.m_speech, frame):
            return False
        # From frame 44 on everything waits for a longer speech.
        at = frame - (WAITS[self.m_speech] if frame > 44 else 0)
        if frame == 0:
            self._show(BALLS)
            self._stand(37, 0, 10)
            self.m_night = 0.0
        elif frame == 14:
            self._stand(37, frame, 11)
            self.m_sounds.append((FIGHTER_BANK, 0))
            self._talk(0, self.m_number)
        elif frame == 44:
            self._play(1)
        elif at == 205:
            self._play(2)
        elif at == 266:
            self.m_flare = 1
            self._play(3)
        elif at == 420:
            self._play(4)
        elif at == 466:
            self._play(5, 19)
            self._burst()
        elif at == 573:
            self._show(RINGS)
            self._play(7, 8)
        elif at == 686:
            self.m_dragon.m_shown = True
            self._move(RISES)
            self._play(9)
        elif at in (700, 710):
            self._play(10 if at == 700 else 11)
            if at == 710:
                self._rush(True)
        elif at == 780:
            self.m_effects.pop(RUSH, None)
            self._show(RINGS, False)
            self._hum(BREATH, 13, 0.5)
        if at > 205:
            self.m_night = min(1.0, (at - 205) / 30.0)
        self._stand(37, max(at, min(frame, 44)))    # never steps back
        self._turn(40, at)
        self._balls(CALL_PATHS, at)
        for node, index in zip(RINGS, RING_PATHS):
            self.m_nodes[node].follow(self.m_paths, index, at, self.m_base)
        return True

    def _rise(self, frame):
        if not self._follow(4, frame):
            return False
        if frame == 0:
            self._stand(38, 0, 12)
            self._move(LOOKS)
        self._stand(38, frame)
        self._balls(RISE_PATHS, frame)
        return True

    def _lower(self, frame):
        if not self._follow(5, frame):
            return False
        if frame == 0:
            self._move(LOWERS)
            self._hum(ROAR, 15)
        self._stand(39, frame)
        self._turn(41, frame)
        return True

    def _ask(self, frame):
        if not self._follow(6, frame):
            self._show(BALLS + RINGS, False)        # 0x400AE0
            return False
        if frame == 0 and len(self.m_parts) == 1 and self.m_motion != TALKS:
            self._move(TALKS)
        if frame == 0:
            self._speak(1 if self.m_summons else 2)
            if self.m_summons:
                self._hum(BREATH, 13, 0.15)
        self.m_dragon.m_shown = True
        self._turn(42, frame)
        return True

    def _leave(self, frame):
        if not self._follow(12, frame):
            return False
        if frame == 0:
            self._speak(3)
            self._hum(WIND, 21)
            self._hum(BREATH, 13, 0.5)
            self._move(LOOKS)
            self.m_flare = 1
            self.m_dragon.m_shown = True
            self._show(BALLS)
        elif frame == 321:
            self.m_flash = 15
            self.m_dragon.m_shown = False
            self._play(16)
        elif frame == 500:
            self._fade(BREATH)
            self._play(19)
        elif frame == 547:
            self._play(17, 18)
        # He turns black, then he is gone in the flash.
        self.m_shade = max(0.0, min(1.0, (300 - frame) / 60.0))
        self._turn(57, frame)
        self._balls(LEAVE_PATHS, frame)
        return True

    def _morning(self, frame):
        if frame == 0:
            self._fade(ROAR)
            self._fade(WIND)
        self.m_night = max(0.0, 1.0 - (frame + 1) / 30.0)
        return frame < 90

    # "I want to be popular": a scene instead of the usual answer.

    def _meet(self, frame):
        if not self._follow(7, frame):
            return False
        if frame == 0:
            self.m_dragon.m_shown = False
            self.m_oolong.m_shown = True
            self._stand(44, 0, 13)
            self._act(0)
            self._talk(2, self._say(0, 1))
        elif frame == 108:
            self._act(1)
        self._stand(44, frame)
        self._walk(46, frame)
        return True

    def _shout(self, frame):
        if not self._follow(8, frame):
            return False
        if frame == 11:
            self._act(2)
            self.m_oolong_line, self.m_oolong_line_age = OOLONG_LINE, 0
            self._say(8)
        self._rush(frame == 30)
        self._stand(44, frame)
        self._walk(46, frame + 152, False)
        return True

    def _wonder(self, frame):
        if not self._follow(9, frame):
            return False
        if frame == 0:
            self.m_effects.pop(RUSH, None)
            self.m_dragon.m_shown = True
        elif frame == 12:
            self.m_pose, self.m_pose_age = 14, 0
            self._talk(2, 2 + self._say(2, 4))
        self._stand(44, frame)
        self._walk(47, frame, False)
        self._turn(49, frame)
        return True

    def _agree(self, frame):
        if not self._follow(10, frame):
            return False
        if frame == 0:
            self._speak(2)
        self.m_dragon.m_shown = True
        self._turn(42, frame)
        return True

    def _steal(self, frame):
        if not self._follow(11, frame):
            self.m_oolong.m_shown = self.m_prize.m_shown = False
            return False
        if frame == 0:
            self._act(3)
            self._stand(45, 0, 15)
            self.m_dragon.m_shown = False
        elif frame == 10:
            self._say(3)
            self._talk(2, 4)
        elif frame == 47:
            self._hum(CLOTH, 13, bank=OOLONG_BANK)
        elif frame == 92:
            self.m_prize.m_shown = True
        elif frame == 187:
            self._fade(CLOTH, 0.0)
            self._say(14)
        elif frame == 196:
            self.m_pose, self.m_pose_age = 16, 0
            self._say(OUTRAGED)
        elif frame == 200:
            self._act(4)
            self._hum(CLOTH, 15, bank=OOLONG_BANK)
        elif frame == 280:
            self._fade(CLOTH)
        self._stand(45, frame)
        self._walk(48, frame)
        self.m_prize.follow(self.m_paths, 43, frame, self.m_base, (0, 2))
        return True

    def _alone(self, frame):
        if not self._follow(13, frame):
            return False
        if frame == 0:
            self._show(BALLS, False)
            self.m_pose, self.m_pose_age = 17, 0
        elif frame == 100:
            self._say(5, 7)
        elif frame == 230:
            self._play(22)
        self._stand(58, frame, turn=(0, 1))
        return True
