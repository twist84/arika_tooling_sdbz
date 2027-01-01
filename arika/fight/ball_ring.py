"""The seven Dragon Balls around the clock (the object at 0x5DFD80).

Alone they are those of one's card, and all seven together glow. What a match
brings comes into the ring while the results are shown. In other modes, seven
balls of stone lie there.
"""
import math
import random

from arika.fight.fight_screen import (
    ALL_SEVEN, BALLS, BALL_GLOW, BALL_STARS, WHITE, between, sprite)

SEVEN = 0x7F
MIDDLE, RADIUS = (256.0, 45.0), 30.0                # 0x304880
PLACES = [(MIDDLE[0] + RADIUS * math.cos(math.pi / 2 - ball * math.tau / 7),
           MIDDLE[1] - RADIUS * math.sin(math.pi / 2 - ball * math.tau / 7))
          for ball in range(7)]                     # 0x303440
PICTURES = [(15 * (ball % 4), 15 * (ball // 4), 15, 15) for ball in range(8)]
STONE = PICTURES[7]                                 # 0x49B300
COMES, SHINES = (0, 0, 32, 32), (32, 0, 32, 32)     # 0x49A9B0
HALO, HALO_COLOR = (0, 21, 128, 105), (0.0, 0.992157, 0.784314)
STARS = (32, 0, 16, 16), (32, 16, 16, 16), (32, 32, 16, 16)
STARS_OF_A_BALL, MOST_STARS, STAR_LASTS = 5, 10, 30
GROWS, OVER = (0, 10, 20), 50                       # 0x49A9D0
CHIME = 2, 0x49


class c_star:
    """0x303A64: one of five that fly off a new ball."""

    def __init__(self, place, chooser):
        self.m_x, self.m_y = place
        self.m_aside = 2.0 * (2 * chooser.random() - 1)
        self.m_down = -(1 + 3 * chooser.random())
        self.m_pull = 0.1 + 0.2 * chooser.random()
        self.m_age = self.m_picture = 0

    def step(self):
        """0x303768; returns whether it is still there."""
        self.m_age += 1
        self.m_down += self.m_pull
        self.m_x += self.m_aside
        self.m_y += self.m_down
        if self.m_age % 2 == 0:
            self.m_picture = (self.m_picture + 1) % len(STARS)
        return self.m_age < STAR_LASTS


def _middle(picture, x, y, z, rect, scale, color):
    """A sprite around its middle."""
    return sprite(picture, x - rect[2] * scale / 2, y - rect[3] * scale / 2,
                  z, scale, scale, rect, color)


class c_ball_ring:
    LIES, WINS, GLOWS = 'lies', 'wins', 'glows'

    def __init__(self, balls=None, chooser=random):
        """`balls` are the bits of those to show; None is stone."""
        self.m_chooser = chooser
        self.show(balls)

    def show(self, balls):
        """0x3E80C0, 0x309200"""
        self.m_stone = balls is None
        self.m_balls = SEVEN if self.m_stone else balls & SEVEN
        self.m_new, self.m_stars, self.m_chimed = 0, [], False
        self.m_state = self.GLOWS if (
            self.m_balls == SEVEN and not self.m_stone) else self.LIES
        self.m_age, self.m_begins = 0, True
        self.m_alpha = 0.0

    def win(self, new):
        """0x359710: `new` ones come to those that are there."""
        self.show(self.m_balls & ~new)
        self.m_state, self.m_new = self.WINS, new & SEVEN

    def step(self):
        """0x3035A0, a frame; returns the sounds."""
        if self.m_state == self.GLOWS:              # 0x3045A0
            self.m_alpha = between((0.0, 0.3), (0, 10), self.m_age) if (
                self.m_begins) else between(
                    (0.3, 0.7, 0.3), (0, 30, 60), self.m_age)
            self.m_age += 1
            if self.m_age >= (10 if self.m_begins else 60):
                self.m_age, self.m_begins = 0, False
        elif self.m_state == self.WINS:             # 0x3038B0
            return self._wins()
        return ()

    def _wins(self):
        self.m_stars = [star for star in self.m_stars if star.step()]
        if not self.m_new:
            self.m_state = self.LIES
            return ()
        self.m_balls |= self.m_new
        self.m_scale = between((1.0, 1.5, 1.0), GROWS, self.m_age)
        self.m_alpha = between((0.0, 1.0, 0.0), GROWS, self.m_age)
        self.m_age += 1
        sounds = ()
        if not self.m_chimed and self.m_age > GROWS[-1]:
            self.m_chimed, sounds = True, (CHIME,)
            for ball in range(7):
                if self.m_new >> ball & 1:
                    self.m_stars += [
                        c_star(PLACES[ball], self.m_chooser) for _star in (
                            range(min(STARS_OF_A_BALL, MOST_STARS - len(
                                self.m_stars))))]
        if self.m_age > OVER:
            self.m_state, self.m_new, self.m_alpha = self.LIES, 0, 0.0
        return sounds

    def sprites(self):
        """0x302E10"""
        out = []
        for ball, (x, y) in enumerate(PLACES):
            if not self.m_balls >> ball & 1:
                continue
            new = self.m_new >> ball & 1
            out.append(_middle(
                BALLS, x, y, 9.0, STONE if self.m_stone else PICTURES[ball],
                self.m_scale if new else 1.0, WHITE))
            if self.m_alpha and (new or self.m_state == self.GLOWS):
                out.append(_middle(
                    BALL_GLOW, x, y, 10.0, COMES if new else SHINES, 1.0,
                    (1.0, 1.0, 1.0, self.m_alpha)))
        if self.m_state == self.GLOWS and self.m_alpha:
            out.append(_middle(ALL_SEVEN, *MIDDLE, 8.0, HALO, 1.0,
                               (*HALO_COLOR, self.m_alpha)))
        return out + [_middle(
            BALL_STARS, star.m_x, star.m_y, 8.0, STARS[star.m_picture], 1.0,
            (1.0, 1.0, 1.0, between((1.0, 1.0, 0.0), (0, 20, 30),
                                    star.m_age))) for star in self.m_stars]
