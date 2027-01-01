"""The demo fight that comes when nobody presses Start at the title (EU beta).

App 9 (0x3E0DF0) lets the computer play two fighters for twenty seconds. App 6
draws them, and the stage (0x3E0B80). Nobody can be knocked out, no gauges are
shown, and as on a machine in an arcade the picture says GAME OVER.
"""
import random

from arika.fight.computer import c_computer
from arika.fight.fight import c_fight
from arika.fight.game import LEVELS, c_rating
from arika.fight.rounds import FIGHT, c_rounds
from arika.fight.scenes import c_behind_the_ranking
from arika.fight.skills import brought
from arika.fight.training import c_no_words
from arika.screens.native_cards import c_fade
from arika.screens.native_options_menu import sprite
from arika.screens.native_ranking import FRAME, _single

TEXTURES = {'demo words': ('dis/d00/d00t0101.pix', 0)}
STAGES = 1, 2, 3, 4, 5, 6, 7, 9                 # 0x4B2360
FIGHTERS = 1, 2, 3, 4, 5, 9, 12, 23, 25         # 0x4B2390
SECRET = 24, 10                                 # and these, once they are free
CARDS = 6                                       # each brings one of the first
SECONDS, FADES = 20.0, 60                       # 0x3E12CC, frames
HEALTH, SUPER = 100, 240                        # 0x3E189C, 0x3E18C4
WORDS = 206.5, 217.5, (0, 71, 99, 84)           # 0x3E1900


class c_demo:
    """What is drawn by lot for one demo fight."""

    def __init__(self, known=(), level=LEVELS[1], chooser=random):
        """`known` are the fighters that are free."""
        fighters = list(FIGHTERS)
        for secret in SECRET:                   # 0x3E0BDC: one after the other
            if secret in known:
                fighters = [*FIGHTERS, *SECRET[:SECRET.index(secret) + 1]]
        self.m_stage = chooser.choice(STAGES)
        self.m_fighters = chooser.sample(fighters, 2)
        self.m_skills = [brought(number, chooser.randrange(CARDS))
                         for number in self.m_fighters]
        self.m_shown = chooser.choice(self.m_fighters)  # while it loads
        self.m_level = level


class c_demo_clock:
    """Twenty seconds between two fades; they pass whatever the fight does."""

    PLAYS, READY, LAST, LEAVES, GONE, OVER = range(6)

    def __init__(self):
        self.m_fade, self.m_state, self.m_time = c_fade(True), None, 0.0

    def step(self):
        """0x3E1260"""
        if self.m_state is None:
            self.m_state = self.PLAYS
            self.m_fade.start(False, FADES)
        else:
            self.m_fade.update()
        if self.m_state == self.PLAYS:
            self.m_time = _single(self.m_time + FRAME)
            if self.m_time > SECONDS:
                self.m_state = self.READY
        elif self.m_state == self.LAST:
            self.m_fade.start(True, FADES)
            self.m_state = self.LEAVES
        elif self.m_state != self.LEAVES or not self.m_fade.busy():
            self.m_state = min(self.OVER, self.m_state + 1)

    def over(self):
        return self.m_state == self.OVER


class c_demo_rounds(c_rounds):
    """One round without an end, and without words or gauges."""

    def __init__(self):
        super().__init__(None, 1)

    def begin(self, fighters):
        super().begin(fighters)
        self.m_words = c_no_words()
        for fighter in fighters:
            fighter.m_held, fighter.m_counts = False, True
            fighter.m_unbeaten = fighter.m_endless_super = True
            fighter.m_health, fighter.m_super = HEALTH, SUPER
        self._go(FIGHT)

    def won(self):
        """Nobody ever does."""

    def _fight(self):
        """It goes on."""

    def sprites(self):
        return []


class c_demo_fight(c_fight):
    """The stage alone until `skip`, for the ranking; `over` ends the fight."""

    def __init__(self, files, demo, place=0):
        self.m_demo, self.m_rating = demo, c_rating(demo.m_level)
        self.m_scripts = files
        super().__init__(files, demo.m_stage, demo.m_fighters, place,
                         computers=(0, 0), skills=demo.m_skills)

    def restart(self):
        self.m_clock = c_demo_clock()
        super().restart()
        self.m_before = c_behind_the_ranking(
            self.m_scripts, self.m_stage, self.m_fighters,
            self.m_camera.camera(), self._pose)

    def _make_rounds(self):
        return c_demo_rounds()

    def _computers(self):
        """Both play as well as the first opponent of the original game."""
        for side, fighter in enumerate(self.m_fighters):
            fighter.m_computer = c_computer(
                fighter, 0, None, rating=self.m_rating)
            fighter.m_sees = lambda other=1 - side: (
                None, self.m_blasts.of(self.m_fighters[other]))

    def step(self, buttons=(0, 0)):
        if self.m_before is None:
            self.m_clock.step()
        return super().step((0, 0))

    def pauses(self):
        """Start leads to the title instead."""
        return False

    def over(self):
        return self.m_clock.over()

    def dark(self):
        return 0.0 if self.m_before is not None else (
            self.m_clock.m_fade.m_value or super().dark())

    def white(self):
        return not self.m_clock.m_fade.m_value and super().white()

    def letters(self):
        if self.m_before is not None:
            return []
        x, y, part = WORDS
        return [sprite('demo words', x, y, 1.0, part)]
