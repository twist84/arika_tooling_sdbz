"""Grabbing the opponent and throwing it, from the EU-beta ELF.

Like the blows in `fighter_attacks.py` these are scripts with a step for
every frame. While it lasts the thrower moves both: the other one plays
motions out of the thrower's own set, until it is let go into a reaction.
See `research/NATIVE_FIGHT_THROWS.md`.
"""
import math

from arika.fight.native_sound_data import LAUNCHED, OWN, VOICE, VOICES
from arika.fight.sword import CALLED, DRAWN, FADES, GLOWS, RISES, SHEATHED

GROUND, AIR, HOVERING = 0, 1, 2
FALL, HIT, LIE, GRABS, THROWS, HELD, RECOVER, LIE_FACE = (
    35, 36, 37, 49, 50, 51, 55, 60)
# From where one may grab (0x4A0C60), and whom (0x4A0C80).
MAY_GRAB = {*range(9), 43, 45, 52, 53, 55, 76, 77, 78}
GRABBED = {*range(32, 36), 43, *range(45, 50), *range(52, 56), 61,
           *range(31), *range(67, 83)}  # 31 is there, but its sign spoils it
# Reactions of somebody let go: a flight, onto the back, down, once more up.
THROWN, FLOORED, SENT_DOWN, SKIPS, BOUNCES = 16, 22, 24, 25, 27
LANDS = 17
CAGED = 21                              # in a ball, until the floor
SLAMMED = 28                            # like BOUNCES, with a ring
# Reactions out of which every grab takes somebody (0x4F9790): dazed, shut in,
# or stuck on a wall; and those that a long arm and a ride also reach.
HELPLESS = {10, 11, 13, 18}
FLYING, RIDDEN = {6, 12, 15, 19}, {6, 12, 19}   # 0x1FCA74, 0x20A030
LONG_SAFE = 240
_TUMBLES = 0.4383618, 1.047198, 0.2094395       # turning over, in a frame


def grab(fighter):
    """0x1DB0E0, 0x1DB200: reach out; what it touches is thrown."""
    fighter.face()
    fighter.play(225 if fighter.m_stance != HOVERING else 525, blend=0.02)
    fighter.m_backward = fighter.holds(4)
    fighter.halt()
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.enter(RECOVER)


def held(fighter):
    """0x1DFBA0: whoever holds it moves it."""
    fighter.halt()
    fighter.m_still, fighter.m_stance = False, AIR
    while True:
        yield


class c_grip:
    """Two fighters during a throw."""

    def __init__(self, me):
        self.m_me, self.m_it = me, me.m_other
        self.m_back = me.m_backward
        self.m_high = me.m_stance == HOVERING
        self.m_slot = 526 if self.m_high else 226
        self.m_held, self.m_spins = True, False
        me.halt()

    def begin(self, mine, its, gap, blend=0.02, turns=False):
        """Take the other in front, as far away as the size asks for."""
        me, it = self.m_me, self.m_it
        if turns:
            me.face()
        me.play(self.m_slot, mine, blend)
        it.enter(HELD)
        x, _y, z = me.ahead()
        far = gap * me.m_moves.m_size
        it.m_position = [me.m_position[0] + x * far, me.m_position[1],
                         me.m_position[2] + z * far]
        it.face()
        it.follow(me, self.m_slot, its, 0.02)

    def keep(self):
        """0x30D650: what stops one of them stops the other too."""
        for one, two in ((self.m_it, self.m_me), (self.m_me, self.m_it)):
            old = list(one.m_position)
            walled = one.settle()
            if walled:
                two.m_position[0] += one.m_position[0] - old[0]
                two.m_position[2] += one.m_position[2] - old[2]
            if one.m_grounded:
                two.m_position[1] += one.m_position[1] - old[1]

    def move(self, keeps=True, safe=True, its=True):
        """One frame of both."""
        me, it = self.m_me, self.m_it
        me.advance()
        self.drift(me)
        if self.m_held and its:
            it.advance()
            self.drift(it, False)
            if keeps:
                self.keep()
        self.guard(safe)

    def drift(self, one, floor=True):
        one.drift(floor)
        if self.m_spins:
            one.spin()

    def guard(self, safe=True):
        """Nobody else hits them, and they do not push each other."""
        for one in (self.m_me, *((self.m_it,) if self.m_held else ())):
            one.m_unpushed = 1
            if safe:
                one.keep_safe()

    def mine(self, index, blend=0.0, advance=True):
        self.m_me.play(self.m_slot, index, blend)
        if advance:
            self.m_me.advance()

    def its(self, index, blend=0.0, advance=True):
        self.m_it.follow(self.m_me, self.m_slot, index, blend)
        if advance:
            self.m_it.advance()

    def over(self):
        return self.m_me.m_action.m_finished

    def its_over(self):
        return self.m_it.m_action.m_finished

    def frame(self):
        return self.m_me.m_action.frame

    def careful(self, mine, its, rising=False):
        for one, value in ((self.m_me, mine), (self.m_it, its)):
            one.m_careful = value
            if rising:
                one.m_rising = value

    def turn(self):
        self.m_me.turn_round()
        self.m_it.turn_round()

    def hurt(self, index, hits=None):
        """0x30E400"""
        self.m_it.lose(self.damage(index, hits))
        self.m_it.shaken_by((hits or self.m_hits)[index])

    def strike(self, index):
        """One that also fills the super gauge, as only 4, 5 and 27 do."""
        self.hurt(index)
        self.m_me.gain(self.m_hits[index].m_reward)

    def damage(self, index, hits=None):
        """0x30E120: less for one who was already hit in a row."""
        return self.m_it.thrown_damage((hits or self.m_hits)[index])

    def push(self, speed, rise, angle=None):
        """The speed of the other, up by an angle, ahead of the thrower."""
        rise = math.radians(rise)
        x, _y, z = self.m_me.ahead()
        flat = speed * math.cos(rise)
        self.m_it.m_speed = [flat * x, speed * math.sin(rise), flat * z]

    def let_go(self, speed, rise, pull, kind=THROWN, then=LANDS, damage=0):
        """0x3157F0: it flies away; `damage` waits for the floor."""
        it = self.m_it
        self.push(speed, rise)
        it.m_pull, it.m_drag = [0.0, pull, 0.0], [0.0] * 3
        it.m_careful = it.m_rising = False
        it.enter(HIT, (kind, then, damage))

    def release(self):
        self.m_held = False

    def struck(self, number, spark):
        """The sound and the flash of a blow of the throw."""
        if number is not None:
            self.m_it.struck(number)
        self.m_me.spark(spark, self.m_it.m_position)

    def say(self, number):
        self.m_me.sound(number, VOICE)


def rest(grip, loosens=True):
    me = grip.m_me
    me.m_careful = me.m_rising = me.m_still = False
    if grip.m_held and loosens:
        grip.m_it.m_careful = grip.m_it.m_rising = False
    me.come_to_rest()


SWINGS_ROUND = {44, 63, 79, 93, 104, 114, 124}      # 0x4A1590


def goku(grip):
    """0x31A8E0, 0x31ABD0: round and round, and down out of a leap."""
    me, it = grip.m_me, grip.m_it
    grip.m_spins = True
    grip.begin(0, 3, 9.0)
    grip.careful(True, True, True)
    grip.m_hits = me.motion_hits()
    phase = timer = 0
    says = True
    while True:
        yield
        timer += 1
        if timer in SWINGS_ROUND:
            me.sound(43)
        me.advance()
        me.m_unpushed = 1
        me.keep_safe()
        if says and phase == 0 and grip.frame() >= 20:
            says = False
            grip.say(21)
        if grip.m_held:
            it.advance()
            it.m_unpushed = 1
            it.keep_safe()
        if phase in (0, 1) and grip.over():
            phase = 2 if phase or not grip.m_back else 1
            grip.mine(phase, 0.02)
            grip.its(3 + phase, 0.02)
            if phase == 2 or grip.m_back:
                grip.say(22)
        elif phase == 2 and grip.its_over():
            phase = 3
            x, _y, z = me.ahead()
            me.m_speed = [-2.0 * x, 2.0, -2.0 * z]
            me.m_pull = [0.06 * x, -0.105, 0.06 * z]
            grip.careful(False, False, True)
            it.m_angle = me.m_angle
            it.turn_round()
            grip.let_go(3.0, -45.0, -0.1, then=BOUNCES, damage=grip.damage(1))
            grip.its(6, 0.02)
            grip.hurt(0)
            it.keep_safe(LONG_SAFE)
            me.sound(44)
            grip.release()
        elif phase == 3 and me.m_speed[1] <= 0:
            phase = 4
            me.m_speed = [0.0, me.m_speed[1], 0.0]
            me.m_pull = [0.0, me.m_pull[1], 0.0]
        elif phase == 4 and grip.over():
            me.enter(FALL)
            me.play(736, 1, 0.17)
            continue
        grip.drift(me)
        if grip.m_held:
            grip.drift(it, False)
            grip.keep()


def vegeta(grip):
    """0x31C620, 0x31C850: thrown up, and a blast sent after it."""
    back = 4 if grip.m_back else 0
    grip.begin(back, 5 if back else 2, 9.0)
    grip.careful(True, True)
    while True:
        yield
        grip.move()
        if grip.over():
            break
    if grip.m_back:
        grip.turn()
    grip.mine(1, advance=False)
    grip.its(3, advance=False)
    grip.let_go(1.75, 75.0, -0.038)
    grip.m_me.sound(43)
    waits = True
    while True:
        yield
        grip.move(safe=False, its=False)
        if waits and grip.frame() >= 43:
            waits = False
            grip.m_me.shoot('vegeta')
            grip.m_me.sound(31)
            grip.say(VOICES[grip.m_me.m_moves.m_number][3])
        elif not waits and grip.over():
            rest(grip, False)


def piccolo(grip):
    """0x31F780, 0x31FA60: whirled round by a long arm, then a blast."""
    me, it = grip.m_me, grip.m_it
    grip.m_spins = True
    grip.begin(4 if grip.m_back else 0, 5 if grip.m_back else 2, 9.0)
    it.m_rising = True
    old = me.m_moves.m_number == 30
    grip.say(14 if old else 10)
    while True:
        yield
        grip.move()
        if grip.over():
            break
    if not old:
        grip.say(15)
    grip.mine(1, 1 / 12)
    grip.its(3, 0.02)
    while True:
        yield
        grip.move()
        if grip.frame() >= 41:
            break
    me.shoot('piccolo')
    me.sound(31)
    it.play(158, 0, 0.5)
    it.advance()
    grip.let_go(1.85, 65.0, -0.08)
    while True:
        yield
        grip.move(safe=False, its=False)
        if grip.over():
            rest(grip, False)


def krillin(grip):
    """0x3224F0, 0x322780: a kick, a leap onto it, and off again."""
    me, it = grip.m_me, grip.m_it
    high = grip.m_high = it.m_stance != GROUND      # here the other one's
    grip.m_slot = 526 if high else 226
    it.enter(HELD)
    it.face()
    x, _y, z = it.ahead()
    me.m_position = [it.m_position[0] + 9.0 * x, it.m_position[1],
                     it.m_position[2] + 9.0 * z]
    me.face()
    me.play(grip.m_slot, 0, 0.05)
    it.follow(me, grip.m_slot, 1, 0.02)
    grip.careful(True, True)
    grip.m_hits = me.motion_hits()
    phase, step, last = 0, (0.0, 0.0), 95

    def lies():
        it.advance()
        it.drift()
        it.m_unpushed = 1
        it.keep_safe()

    def lets_go():
        me.m_still = False
        rest(grip)
        if it.m_state == HELD:
            it.enter(LIE_FACE)

    def end():
        """What follows once it stands on its feet again."""
        if grip.over():
            lets_go()
    yield
    me.m_position[0] += 0.01                    # as the game does (0x323364)
    first = True
    while True:
        if not first:
            yield
        first = False
        me.advance()
        me.drift()
        me.m_unpushed = 1
        me.keep_safe()
        frame = grip.frame()
        if phase == 1 and frame >= 19:
            x, _y, z = me.ahead()
            it.m_position = [me.m_position[0] + 13.0 * x, me.m_position[1],
                             me.m_position[2] + 13.0 * z]
        if phase == 0:
            phase = 1
        if phase == 1:
            if frame >= 19:
                phase = 2
                grip.strike(0)
                grip.struck(1, grip.m_hits[0].m_spark)
                grip.say(12)
        elif phase == 2:
            if frame >= 35:
                phase = 3
                me.sound(10)
        elif phase == 3:
            if frame >= 44:
                phase, me.m_still = 4, True
                spot = me.reach(it, 'Head', (0.0, -5.0, 0.0))
                step = tuple((spot[axis] - me.m_last[axis]) / 43
                             for axis in (0, 2))
        elif phase == 4:
            me.m_position[0] += step[0]
            me.m_position[1] += me.m_action.m_moved[1] * me.m_moves.m_size
            me.m_position[2] += step[1]
            me.m_tumble += _TUMBLES[0]
            if frame >= 87:
                phase, me.m_still = 10, False
                if high:
                    grip.mine(3)
                    me.drift()
                    last = 7
        elif phase == 10:
            if frame >= last:
                phase = 11
                grip.strike(1)
                grip.struck(None, grip.m_hits[1].m_spark)
                me.sound(17)
                grip.say(17)
                it.cry(LAUNCHED)
                if high:
                    phase = 15
                    it.m_careful = False
                    it.play(161, 1, 0.0)
                    grip.let_go(3.1, -90.0, -0.1, then=BOUNCES)
        elif phase == 11:
            if frame >= 111:
                phase = 20 if grip.m_back else 12
        elif phase == 12:
            if grip.over():
                phase = 30
                grip.mine(2)
                me.drift()
        elif phase == 15:
            if frame >= 31:
                phase = 30
                if grip.m_back:
                    phase = 25
                    x, _y, z = me.toward_opponent()
                    flat = math.hypot(x, z) or 1.0
                    me.m_speed = [2.0 * x / flat, 0.0, 2.0 * z / flat]
        elif phase == 20:
            me.turn_by(math.pi / 8)
            if grip.over():
                phase = 30
                grip.mine(2)
                me.drift()
        elif phase == 25:
            me.turn_by(-0.241661)
            if frame >= 45:
                me.m_speed, phase = [0.0] * 3, 30
        elif phase == 30:
            end()
        if me.m_state == THROWS and (not high or phase < 11):
            lies()


def gohan(grip):
    """0x3250D0, 0x325300: kicked up, overtaken, and struck down."""
    me, it = grip.m_me, grip.m_it
    young = me.m_moves.m_number == 5
    it.enter(HELD)
    it.face()
    x, _y, z = me.ahead()
    far = 9.0 * me.m_moves.m_size
    it.m_position = [me.m_position[0] + x * far, me.m_position[1],
                     me.m_position[2] + z * far]
    me.play(grip.m_slot, 0, 0.05)
    it.follow(me, grip.m_slot, 1, 0.02)
    grip.m_hits = me.motion_hits()
    phase = timer = 0
    plays = True
    while True:
        yield
        if plays:
            me.advance()
        me.drift()
        if grip.m_held:
            it.advance()
            it.drift(False)
            grip.keep()
        grip.guard()
        timer += 1
        frame = grip.frame()
        if phase == 0:
            phase = 1
        if phase == 1 and frame >= 20:
            phase, timer = 2, 0
            x, _y, z = it.ahead()
            away = 0.0 if young else (
                0.1 if grip.m_back else -0.1) * it.m_moves.m_size
            it.m_speed = [away * x, 3.2, away * z]
            it.m_drag = [0.0, -0.05, 0.0]
            it.play(154, 0, 0.02)
            it.m_careful = True
            grip.strike(0)
            grip.struck(None, 4)
            me.sound(17)
            grip.say(12 if young else 14)
        elif phase == 2 and timer >= 10:
            phase, timer = 3, 0
            grip.its(4, 0.17, False)
        if phase == 3 and grip.over():
            phase, timer = 10, 0
            me.sound(10)
            me.m_speed, me.m_drag = [0.0, 4.2, 0.0], [0.0, -0.093, 0.0]
            me.m_careful = True
        elif phase == 10 and timer >= 10:
            phase, timer, plays = 11, 0, False
            grip.its(5, 0.17, False)
            if grip.m_back:
                me.m_angle = it.m_angle
                x, _y, z = it.ahead()
                me.m_position[0] = it.m_position[0] - 9.0 * x
                me.m_position[2] = it.m_position[2] - 9.0 * z
            grip.mine(2, 0.02, False)
            me.sword(DRAWN)                     # 0x391390: only 27 has one
            me.sword(GLOWS)
        elif phase == 11 and timer >= 5:
            phase, plays = 20, True
        elif phase == 20 and frame >= (19 if young else 21):
            phase, timer = 21, 0
            grip.let_go(3.0, -90.0, it.m_moves.m_fall, then=BOUNCES)
            it.m_careful = False
            grip.strike(1)
            grip.struck(1 if young else None, 5 if young else 6)
            if not young:
                me.sound(24)
            grip.say(9 if young else 13)
            it.keep_safe(LONG_SAFE)
            me.m_rising = False
            grip.release()
        elif phase == 21 and timer >= 12:
            phase = 30
        if phase == 30 and grip.over():
            phase = 31
            me.play(431, 0, 0.17)
            me.sword(SHEATHED)
            me.m_pull, me.m_drag = [0.0, me.m_moves.m_fall, 0.0], [0.0] * 3
        elif phase == 31 and me.m_grounded:
            me.m_careful = False
            me.enter(FALL)


# 0x491F40: where it appears next to the other, how it is turned, what it
# plays; at which frame it strikes, up by how much, how fast, the pull,
# whether that turns the other round, and which motion that one plays.
# Last which sound (0x2D83BC).
_STRIKES = (
    (0.0, 0.0, 180.0, 0, 11, 85.0, 3.0, -0.1, True, 3, 2),
    (-10.0, -5.0, 0.0, 2, 8, 15.0, 2.8, -0.08, True, 3, 1),
    (-25.0, 0.0, 0.0, 5, 8, -60.0, 1.5, -0.05, True, 6, 0),
    (3.0, -15.0, 180.0, 7, 9, 90.0, 2.4, -0.06, True, 8, 1),
    (-14.0, -15.0, 0.0, 7, 9, 90.0, 2.4, -0.06, False, 8, 1),
    (0.0, 0.0, 0.0, 0, 3, -90.0, 3.0, -0.1, True, None, 2))


def frieza(grip):
    """0x2D7E30, 0x2D8040: gone, and there again before it comes down."""
    me, it = grip.m_me, grip.m_it
    grip.begin(0, 1, 9.0, blend=0.17)
    grip.careful(True, True)
    grip.m_hits = me.motion_hits()
    first, voices, says = True, VOICES[me.m_moves.m_number], [6]
    for strike in (0, 1, 2, 4 if grip.m_back else 3, 5):
        (along, up, turn, index, frame, rise, speed, pull, round_, its,
         sound) = (
            _STRIKES[strike])
        if strike == 5:
            while not grip.over():
                yield
                free(grip)
            me.m_speed, me.m_pull = [0.0, 3.3, 0.0], [0.0, -0.1, 0.0]
            grip.mine(10, advance=False)
            for count in range(30):
                yield
                free(grip)
                me.m_tumble += _TUMBLES[1 if count < 15 else 2]
            grip.mine(11)
            grip.say(voices[7])
        elif not first:
            while True:
                yield
                free(grip)
                if grip.over():
                    break
            x, _y, z = it.ahead()
            me.m_position = [it.m_position[0] + along * x,
                             it.m_position[1] + up,
                             it.m_position[2] + along * z]
            me.m_angle = it.m_angle
            me.turn_by(math.radians(turn))
            grip.mine(index)
            me.sound(0, OWN)
            grip.say(voices[6])
        while True:
            yield
            if first:
                grip.move()
            else:
                free(grip)
            while says:
                grip.say(voices[says.pop()])
            if grip.frame() >= frame:
                break
        first = False
        it.m_careful = False
        it.m_angle = me.m_angle
        if round_:
            it.turn_round()
        grip.let_go(speed, rise, pull, then=BOUNCES if its is None
                    else FLOORED)
        if its is None:
            it.follow(me, 458, 0, 0.0)
            me.m_pull = [0.0, -0.05, 0.0]
            grip.hurt(1)
        else:
            grip.its(its, advance=False)
            grip.hurt(0)
        grip.struck(sound, 5 if its is None else 4)
        it.advance()
    while True:
        yield
        free(grip)
        if me.m_grounded:
            rest(grip)


def free(grip):
    """Only the thrower moves; the other flies on by itself."""
    grip.move(its=False)


def chichi(grip):
    """0x2DB3C0, 0x2DB6B0: slaps, and a last one that sends it off."""
    me, it = grip.m_me, grip.m_it
    grip.m_spins = True
    grip.begin(1, 0, 9.0, turns=True)
    grip.careful(True, True, True)
    grip.m_hits = me.motion_hits()
    slaps, phase = [37, 45, 53, 61, 69, 77], 0
    says = [6, 34, 42, 50, 58, 66, 74]          # 0x4935A0
    while True:
        yield
        grip.move()
        if phase == 0:
            if says and grip.frame() >= says[0]:
                grip.say(32 if says.pop(0) == 6 else 23)
            if slaps and grip.frame() >= slaps[0]:
                slaps.pop(0)
                grip.hurt(0)
                grip.struck(0, 0)
            elif grip.over():
                phase = 1
                grip.mine(3 if grip.m_back else 2, 0.02, False)
        elif phase == 1 and grip.its_over():
            phase = 2
            if grip.m_back:
                it.turn_round()
            x, _y, z = it.ahead()
            it.m_speed = [-4.0 * x, 0.0, -4.0 * z]
            speed = it.m_speed
            me.m_careful = me.m_rising = False
            grip.let_go(0.0, 0.0, -0.11)
            it.m_speed = speed
            it.play(458, 0, 0.0)
            it.advance()
            grip.hurt(1)
            grip.struck(1, 5)
            grip.say(26)
            grip.release()
        elif phase == 2 and grip.over():
            rest(grip)


# 0x2E6A60 and 0x2EBC20: how far a cut pushes, only for one frame.
_PUSHES = (4.0, 3.0, 4.0, 4.0)


def trunks(grip):
    """0x2EAD00, 0x2EB0A0, 0x2EB530: strikes while the sword is in the air.

    He throws it up, leaps, catches it and cuts from above.
    """
    me, it, back = grip.m_me, grip.m_it, grip.m_back
    me.play(grip.m_slot, 0, 0.05)
    it.enter(HELD)
    x, _y, z = me.ahead()
    it.m_position = [me.m_position[0] + 11.0 * x, me.m_position[1],
                     me.m_position[2] + 11.0 * z]
    it.face()
    phase = part = cuts = 0
    cut = angle = None
    fell = sent = False

    def slash():
        """One hit of the motion, when its frames begin."""
        nonlocal cut, cuts, part, sent
        hits, now = me.hits(), grip.frame()
        level = next((hit for hit in hits if hit.m_last >= me.m_shown), None)
        if level is None or level is cut or not (
                level.m_first <= now < level.m_last):
            return False
        x, _y, z = me.ahead()
        if cuts < 3:
            if not back and cuts >= 2:
                grip.its(2, 0.02, False)
            else:
                it.m_still = True
                it.follow(me, 154, 0, 0.02)
                it.m_still = True
        elif it.m_grounded:
            grip.its(6, 0.02, False)
        else:
            it.enter(HIT, (SENT_DOWN, FLOORED, 0))
            sent, part = True, part + 1
        it.lose(it.thrown_damage(level))
        it.shaken_by(level)                         # 0x30E270
        me.spark(level.m_spark, it.m_position)
        if cuts < 3:
            it.struck(0)
        else:
            me.sound(24)
            grip.say(21)
        far = _PUSHES[min(cuts, 3)]
        it.m_speed = [far * x, 0.0, far * z]
        it.m_drag = [-far * x, 0.0, -far * z]
        cut, cuts = level, cuts + 1
        return True
    while True:
        yield
        me.advance()
        me.drift()
        if not fell:
            it.advance()
            it.drift(False)
            grip.keep()
            if it.m_state == HIT:
                fell = True
        for one in (me, it):
            one.m_unpushed = 1
            one.keep_safe()
        frame = grip.frame()
        if phase == 0:
            if frame >= 3:
                phase = 1
                x, _y, z = me.ahead()
                it.m_position = [me.m_position[0] + 8.5 * x, me.m_position[1],
                                 me.m_position[2] + 8.5 * z]
        elif phase == 1:
            me.sword(DRAWN, 9)
            phase += frame >= 9
        elif phase == 2:
            me.sword(RISES, 27)
            if frame >= 27:
                phase, it.m_careful = 3, False
        elif not back:
            if phase == 3:
                slash()
                me.sword(CALLED, 53)
                if frame >= 53:
                    phase, me.m_careful, part = 4, True, part + 1
            elif phase == 4:
                slash()
                if frame >= 63:
                    phase, me.m_still = 5, False
                    me.sound(10)
            elif phase == 5:
                me.sword(DRAWN, 78)
                me.sword(GLOWS, 78)
                if frame >= 78:
                    phase, me.m_careful = 6, False
            elif phase == 6:
                phase += bool(slash())
            elif phase == 7:
                me.sword(FADES, 110)
                me.sword(SHEATHED, 136)
                if frame >= 136:
                    phase, me.m_careful, me.m_still = 8, False, False
        elif phase == 3:
            slash()
            if frame >= 63:
                phase, me.m_careful, part = 4, True, part + 1
        elif phase == 4:
            phase = 5
            grip.mine(3, advance=False)
        elif phase == 5:
            phase = 6
            angle = it.m_angle
            me.turn_round()
        elif phase == 6:
            me.sword(CALLED, 2)
            me.sword(DRAWN, 32)
            me.sword(GLOWS, 32)
            phase += frame >= 32
        elif phase == 7:
            phase += bool(slash())
        elif phase == 8:
            me.sword(FADES, 50)
            if grip.over():
                phase = 9
                grip.mine(5, 0.02, False)
                me.m_careful, me.m_still = False, True
        elif phase >= 9:
            phase, me.m_still = 10, False
            me.sword(SHEATHED, 44)
        if part == 0:
            part = 1
            grip.its(1, 0.02, False)
        elif part == 2 and not back:
            if phase >= 4:
                part, it.m_still = 3, False
                grip.its(2, 0.02, False)
        elif part == 2 and phase >= 6:
            part, it.m_still = 3, False
            grip.its(4, 0.0, False)
        elif part == 3 and back and it.m_state == HELD:
            it.m_angle = angle
        if grip.over() and phase >= (10 if back else 7):
            rest(grip)
            if not sent:
                it.enter(LIE_FACE)
        me.m_shown = frame


def cell(grip):
    """0x2EF520, 0x2EF7E0: lifted, and a blast right through it."""
    me, it = grip.m_me, grip.m_it
    grip.m_spins = True
    first = 4 if grip.m_back else 0
    grip.begin(first, first + 2, 8.16)
    grip.careful(True, True)
    grip.m_hits = me.motion_hits()
    says = True
    while True:
        yield
        grip.move()
        if says and grip.frame() >= 20:
            says = False
            grip.say(15)
        if grip.its_over():
            break
    if grip.m_back:
        grip.turn()
    me.shoot('cell')
    me.sound(31)
    it.sound(33)
    grip.struck(None, 4)
    grip.hurt(0)
    grip.mine(first + 1)
    grip.its(first + 3)
    while True:
        yield
        grip.move()
        if it.m_action.frame >= 48:
            break
    me.m_careful = False
    if grip.m_high:
        grip.let_go(1.0, -90.0, -0.105)
        it.play(458, 1, 0.17)
        it.advance()
        grip.release()
    thuds = [] if grip.m_high else [9]
    while True:
        yield
        grip.move()
        if thuds and grip.frame() >= 58:
            me.sound(thuds.pop())
        if grip.frame() >= 64:
            if grip.m_held:
                it.enter(LIE)
            rest(grip)


def android16(grip):
    """0x2F2370, 0x2F2610: swung round and dashed to the floor."""
    me, it = grip.m_me, grip.m_it
    first = 4 if grip.m_back else 0
    grip.begin(first, 5 if first else 2, 6.65, blend=0.1166667)
    it.m_careful = True
    while True:
        yield
        grip.move()
        if grip.its_over():
            break
    if grip.m_back:
        grip.turn()
    grip.mine(1)
    grip.its(3)
    phase = 0
    while True:
        yield
        grip.move()
        if phase == 0:
            phase = int(grip.frame() >= 10)
            if phase:
                grip.say(16)
        elif phase == 1 and grip.its_over():
            phase = 2
            if grip.m_high:
                grip.its(6, advance=False)
            grip.let_go(2.5, -80.0, -0.15, BOUNCES, 2,
                        grip.damage(0, me.hits()))
            me.sound(43)
            grip.release()
        elif phase == 2 and grip.over():
            rest(grip)


def android17(grip):
    """0x2DD960, 0x2DDCD0: over the shoulder."""
    me, it = grip.m_me, grip.m_it
    grip.m_spins = True
    back = grip.m_back
    grip.begin(3 if back else 0, 5 if back else 2, 9.0, turns=True)
    grip.careful(True, True, True)
    number, phase = me.m_moves.m_number, 0
    says = [0 if number == 28 else 25]
    if number == 28:
        grip.say(VOICES[number][7])
        says.pop()
    while True:
        yield
        grip.move()
        if says and grip.frame() >= says[0]:
            says.pop()
            grip.say(VOICES[number][7])
        if phase == 0 and grip.its_over():
            if back:
                it.turn_round()
            if grip.m_high:
                phase = 1
                grip.its(7)
            else:
                phase = 2
                x, _y, z = it.ahead()
                it.m_position[0] -= 8.0 * x
                it.m_position[2] -= 8.0 * z
                grip.careful(False, False, True)
                grip.let_go(2.0, -90.0, -0.15, BOUNCES, 3,
                            grip.damage(0, me.hits()))
                grip.its(6)
                it.m_still = True
                grip.release()
        elif phase == 1 and grip.its_over():
            phase = 2
            x, _y, z = it.ahead()
            grip.careful(False, False, True)
            damage = grip.damage(0, me.hits())
            grip.let_go(2.5, -90.0, -0.1, then=BOUNCES, damage=damage)
            grip.release()
            flat, down = 2.5 * math.cos(math.radians(100)), -2.5 * math.sin(
                math.radians(100))
            it.m_speed = [flat * x, down, flat * z]
        elif phase == 2 and grip.over():
            if back:
                me.turn_round()
                me.play(401 if grip.m_high else 101, 0, 0.0)
                me.advance()
            rest(grip)


def buu(grip):
    """0x364F10, 0x3651C0: held up, and thrown far."""
    me = grip.m_me
    grip.m_spins = True
    first = 4 if grip.m_back else 0
    grip.begin(first, first + 2, 10.16)
    grip.careful(True, True)
    swings = [40 if first else 20]
    while True:
        yield
        grip.move()
        if swings and grip.frame() >= swings[0]:
            swings.pop()
            me.sound(22)
            grip.say(22)
        if grip.its_over():
            break
    if grip.m_back:
        grip.turn()
    grip.mine(first + 1)
    grip.its(first + 3)
    swings = [1, 17, 31]
    while True:
        yield
        grip.move()
        if swings and grip.frame() >= swings[0]:
            swings.pop(0)
            me.sound(22)
        if grip.frame() >= 61:
            break
    grip.careful(False, False, True)
    grip.let_go(4.0, 30.0, -0.11)
    grip.hurt(0, me.hits())
    grip.struck(1, 5)
    grip.say(23)
    grip.release()
    while True:
        yield
        grip.move()
        if grip.over():
            rest(grip)


OWN_THROWS = {
    1: goku, 2: vegeta, 3: piccolo, 4: krillin, 5: gohan, 9: frieza,
    10: chichi, 11: frieza, 12: trunks, 22: cell, 23: android16,
    24: android17, 25: android17, 26: buu, 27: gohan, 28: android17,
    29: vegeta, 30: piccolo}


def throw(fighter):
    """0x1DAF30"""
    fighter.m_still = False
    fighter.sound(42)
    fighter.m_news.append(('film', 2 + 2 * fighter.m_mirrored + (
        fighter.m_backward)))                       # 0x31AB30
    return OWN_THROWS[fighter.m_moves.m_number](c_grip(fighter))
