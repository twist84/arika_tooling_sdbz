"""What Original, Z Survivor, Versus and Training open (app 10, 0x3F5620).

App 10 draws the rolling background and runs one of three screens on top: the
character select, then the opponent ladder or, when a second player joined,
the stage select. The other modes need neither: those apps end at once there.
Between the background and the grid the original also shows the chosen
fighters as 3D models; those are not part of this model. It ends with
`m_result` set to 'menu' or 'match'; `match` tells who fights and where. One
player in Original has a `c_run` there, which comes back after each match.
"""
import random

from arika.fight.game import LEVELS, c_duel, c_run
from arika.screens.native_cards import c_card_background
from arika.screens.native_select import (
    NOBODY, ORIGINAL, TRAINING, Z_SURVIVOR, c_native_select_screen)
from arika.screens.native_select_data import FIGHTERS, LOCKED
from arika.screens.native_stage_select import (
    LAST_STAGE, PLACE_OF, c_native_ladder_screen,
    c_native_stage_select_screen)
from arika.fight.skills import c_skills
from arika.fight.survivor import c_survivor


class c_native_select_flow:
    """The whole of app 10; `m_state` ends as 'done'."""

    def __init__(self, cards=(), mode=ORIGINAL, chooser=random,
                 others=(), fighters=FIGHTERS - LOCKED, level=LEVELS[1],
                 run=None, choose=True, forces=lambda: None, joined=False):
        """With a `run` that one goes on; `choose` asks for a fighter first.

        `forces` tells a stage that every match is on, or None. With `joined`
        somebody else came into the game, and both choose.
        """
        self.m_forces = forces
        self.m_mode, self.m_chooser = mode, chooser
        self.m_level, self.m_run = level, run
        self.m_background = c_card_background()
        self.m_screen = c_native_select_screen(
            mode, cards, second=joined, others=others, fighters=fighters,
            player=getattr(run, 'm_pad', 0))
        self.m_events = []
        self.m_state, self.m_result = 'run', None
        self.m_match = self.m_duel = None
        if run is not None and not choose:
            self.m_match, self.m_screen = {}, self._ladder()

    def step(self, pressed=(), second=()):
        """Advance one frame; returns the sounds."""
        if self.m_state == 'done':
            return ()
        sounds = self.m_screen.step(pressed, second)
        self.m_events = getattr(self.m_screen, 'm_events', [])
        if self.m_screen.m_result:
            self._follow(self.m_screen.m_result)
        return sounds

    def _follow(self, result):
        before, following = self.m_screen, None
        if self.m_mode == ORIGINAL and result == 'stage':
            following = c_native_stage_select_screen(
                before.m_other, roll=lambda: self.m_chooser.randrange(1000))
        if self.m_match is None:
            self.m_match = self._match_of(before)
        if self.m_mode == ORIGINAL and result in ('ladder', 'stage'):
            who = self.m_match['fighters'][0], self.m_match['costumes'][0]
            if self.m_run is None:
                self.m_run = c_run(*who, self.m_level, self.m_chooser)
                self.m_run.m_pad = before.m_active
            self.m_run.become(*who, self.m_match['skills'][0],
                              self.m_match['cards'][0])
            if result == 'ladder':
                following = self._ladder()
            else:
                self.m_run.m_forces = self.m_forces
                self.m_duel = c_duel(self.m_run, self.m_level)
        if self.m_mode == Z_SURVIVOR and result != 'menu':
            self.m_run = c_survivor(
                self.m_match['fighters'][0], self.m_match['costumes'][0],
                self.m_chooser, self.m_match['skills'][0],
                (self.m_match.get('cards') or (None,))[0])
            self.m_run.m_forces = self.m_forces
        if isinstance(before, (c_native_ladder_screen,
                               c_native_stage_select_screen)):
            self.m_match['stage'] = before.m_map.m_stage
        if following is None:
            self.m_state = 'done'
            self.m_result = 'menu' if result == 'menu' else 'match'
            return
        # The cover is the game's own, so it goes on from where it is.
        following.m_fade.m_value = before.m_fade.m_value
        following.m_fade.start(False)
        self.m_screen = following

    @staticmethod
    def _match_of(screen):
        """Who was chosen; the opponent or the stage may still be open."""
        players = [screen.m_cursors[player] for player in (
            screen.m_active, screen.m_other) if player != NOBODY]
        cards = [screen.m_drivers[player].m_card for player in (
            screen.m_active, screen.m_other) if player != NOBODY]
        return dict(
            fighters=[cursor.fighter() for cursor in players],
            costumes=[cursor.costume() for cursor in players],
            skills=[c_skills.of(card) if card.valid else c_skills()
                    for card in cards],
            cards=[card if card.valid else None for card in cards],
            stage=next((driver.m_stage for driver in screen.m_drivers
                        if driver.m_stage is not None), None))

    def match(self):
        """The chosen match; what nobody chose is drawn by lot."""
        if self.m_run is not None and self.m_duel is None:
            return self.m_run.match()
        match = dict(self.m_match)
        if len(match['fighters']) < 2:
            other = self.m_chooser.choice(sorted(FIGHTERS - LOCKED))
            match['fighters'] = [*match['fighters'], other]
            match['costumes'] = [*match['costumes'], int(
                other == match['fighters'][0])]
            match['skills'] = [*match['skills'], c_skills()]
            match['cards'] = [*match['cards'], None]
        if self.m_mode != TRAINING and self.m_forces():
            match['stage'] = self.m_forces()
        elif not match['stage']:
            match['stage'] = self.m_chooser.choice(
                [stage for stage in PLACE_OF if stage not in (0, LAST_STAGE)])
        if self.m_duel is not None:
            self.m_duel.m_match = dict(match)
            match['duel'] = self.m_duel
        return match

    def _ladder(self):
        run = self.m_run
        run.m_forces = self.m_forces
        return c_native_ladder_screen(
            run.m_opponents, run.m_place, run.stage(),
            unlocked=run.stage() == LAST_STAGE,
            player=getattr(self.m_screen, 'm_active', 0))

    def loaded(self, cards=None, others=()):
        """End the memory card dialog, with both saves' cards if it read one."""
        self.m_screen.loaded(cards, others)

    def fade(self):
        return self.m_screen.fade()

    def draw(self):
        """The sprites and texts of this frame."""
        out = []
        self.m_background.draw(out)
        return out + self.m_screen.draw()
