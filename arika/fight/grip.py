"""Two fighters during a special move that holds the opponent.

The throws have this in Rust, as `arika_rules::grip`; the special moves
still use this one.
"""
import math

from arika.fight.fighter_throws import HELD, HIT, LANDS, THROWN
from arika.fight.native_sound_data import VOICE

HOVERING = 2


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
