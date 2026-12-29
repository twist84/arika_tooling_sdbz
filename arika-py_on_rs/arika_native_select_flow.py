"""What Original, Z Survivor, Versus and Training open (app 10, 0x3F5620).

App 10 draws the rolling background and runs one of three screens on top: the
character select, then the opponent ladder or, when a second player joined,
the stage select. The other modes need neither: those apps end at once there.
Between the background and the grid the original also shows the chosen
fighters as 3D models; those are not part of this model. It ends with
`m_result` set to 'menu' or 'match'; `match` tells who fights and where.
"""
import random

from arika_native_cards import c_card_background
from arika_native_select import NOBODY, ORIGINAL, c_native_select_screen
from arika_native_select_data import FIGHTERS, LOCKED
from arika_native_stage_select import (
    LAST_STAGE, OPPONENTS, PLACE_OF, c_native_ladder_screen,
    c_native_stage_select_screen)


class c_native_select_flow:
    """The whole of app 10; `m_state` ends as 'done'."""

    def __init__(self, cards=(), mode=ORIGINAL, chooser=random,
                 others=(), fighters=FIGHTERS - LOCKED):
        self.m_mode, self.m_chooser = mode, chooser
        self.m_background = c_card_background()
        self.m_screen = c_native_select_screen(
            mode, cards, others=others, fighters=fighters)
        self.m_events = []
        self.m_state, self.m_result = 'run', None
        self.m_match = None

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
        elif self.m_mode == ORIGINAL and result == 'ladder':
            following = self._ladder()
        if self.m_match is None:
            self.m_match = self._match_of(before)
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
        return dict(
            fighters=[cursor.fighter() for cursor in players],
            costumes=[cursor.costume() for cursor in players],
            stage=next((driver.m_stage for driver in screen.m_drivers
                        if driver.m_stage is not None), None))

    def match(self):
        """The chosen match; what nobody chose is drawn by lot."""
        match = dict(self.m_match)
        if len(match['fighters']) < 2:
            other = getattr(self.m_screen, 'm_next', None)
            if other is None:
                other = self.m_chooser.choice(sorted(FIGHTERS - LOCKED))
            match['fighters'] = [*match['fighters'], other]
            match['costumes'] = [*match['costumes'], int(
                other == match['fighters'][0])]
        if not match['stage']:
            match['stage'] = self.m_chooser.choice(
                [stage for stage in PLACE_OF if stage not in (0, LAST_STAGE)])
        return match

    def _ladder(self):
        """The game draws the opponents and stages by lot; so does this."""
        opponents = self.m_chooser.sample(sorted(FIGHTERS - LOCKED), OPPONENTS)
        stage = self.m_chooser.choice(
            [stage for stage in PLACE_OF if stage not in (0, LAST_STAGE)])
        return c_native_ladder_screen(
            opponents, 0, stage, player=self.m_screen.m_active)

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
