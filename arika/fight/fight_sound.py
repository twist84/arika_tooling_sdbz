"""What a match sounds like: fighters, the referee and the music.

`c_fighter.m_heard` tells the sounds of a frame. This picks who makes them, how
loud and from which side, as 0x1E5B00 and 0x2FC320 of the EU-beta ELF do, and
gives them to the mixer of the menus. It draws nothing and needs no window.
"""
import math
import random

import numpy as np

from arika.fight.fight_screen import (
    DRAW, FINAL, KNOCKOUT, LOST, PERFECT, ROUND, TIME_UP, WINNER)
from arika.fight.native_sound_data import COMMON, CRIES, CRY, LIES, VOICE

# How many of a kind one fighter makes at once; the next ends the first.
PLACES = {VOICE: 1, 'own': 3, COMMON: 3}
LOUD = {VOICE: 1.0, 'own': 0.57, COMMON: 0.57}          # 0x49A700
NEAR, FAR = 60.0, 150.0         # between them it moves more and more aside
ASPECT = 4 / 3
EFFECTS = 'snd/comeff'
STAGE, STAGE_PLACES = 'stage', 4        # a guess: how many at once
REFEREE = 3                     # the bank, and what is said at which frame
SAYS = {KNOCKOUT: {10: 7}, DRAW: {0: 8}, PERFECT: {10: 7, 125: 9},
        TIME_UP: {0: 10}}
READY, LAST, FIGHT, FIRST = 0, 1, 6, 2
# The music of a stage, and that of two rivals (0x23A750).
STAGES = {0: 1, 1: 2, 2: 3, 3: 4, 4: 7, 5: 8, 6: 10, 7: 11, 8: 12, 9: 13,
          10: 14, 11: 15, 12: 16}
RIVALS = {frozenset((1, 2)): 18, frozenset((5, 22)): 20}
STRONGER = {2: 20, 5: 18}       # opponents of one player, by their place
SURVIVING, SURVIVES = 17, {2: 20, 5: 18, 8: 20, 9: 19}      # in Z Survivor
VICTORY, ENTRANCES, BOSS = 26, 21, 22                   # 0x3E6CF0, 0x3E6D20
ENDING, CREDITS, GAME_OVER, ASKING = 23, 24, 28, 29
CONGRATULATES = 36                                      # 0x3E35CC


def own_file(number):
    return 'ply/p%02d/p%02d' % (number, number)


def said(words):
    """0x2CFCB0: the number in the referee's file, or None."""
    if words.m_what == ROUND:
        final = words.m_value == FINAL
        return {10: LAST if final else READY, 90: FIGHT, 40: None if final
                else FIRST + min(3, words.m_value)}.get(words.m_age)
    return SAYS.get(words.m_what, {}).get(words.m_age)


def side(camera, place):
    """0x1E5B00: -1 is left, 1 is right; close to the camera all is centred."""
    eye, target = camera[:2]
    much = min(1.0, max(0.0, math.dist(eye, target) - NEAR) / (FAR - NEAR))
    return max(-1.0, min(1.0, across(camera, place))) * much


def beside(camera, place):
    """0x240E20: as `side`, but by how far it is from what is looked at."""
    eye, target = camera[:2]
    x, _y, z = np.subtract(place, target)
    far = math.dist(target, place)
    right = np.cross((0.0, 1.0, 0.0), np.subtract(eye, target))
    size = math.hypot(x, z) * float(np.linalg.norm(right))
    much = min(1.0, max(0.0, far - NEAR) / (FAR - NEAR))
    return much * float(x * right[0] + z * right[2]) / size if size else 0.0


def loudness(camera, place, reach):
    """0x240E20: full up to half of how far it is heard, then less and less.

    It goes by what the camera looks at.
    """
    far = math.dist(camera[1], place)
    return max(0.0, min(1.0, 2 - 2 * far / reach))


def across(camera, place):
    """Where on the picture it is: -1 at its left edge, 1 at the right."""
    eye, target, _roll, view = camera
    back = np.subtract(eye, target)
    back = back / (np.linalg.norm(back) or 1.0)
    right = np.cross((0.0, 1.0, 0.0), back)
    right = right / (np.linalg.norm(right) or 1.0)
    offset = np.subtract(place, eye)
    depth = -float(offset @ back)
    if depth <= 0:
        return 0.0
    return float(offset @ right) / (
        depth * math.tan(math.radians(view) / 2) * ASPECT)


class c_fight_sound:
    def __init__(self, sound, chooser=random):
        """`sound` is a `c_menu_sound`, or None for silence."""
        self.m_sound, self.m_chooser = sound, chooser
        self.m_words, self.m_heard = None, False
        self.m_speech = None

    def _pick(self, number, channel, what):
        """The channel and sample; chance tells which cry it is."""
        if channel != CRY:
            return channel, what
        if what == LIES:                            # 0x1DD360
            if self.m_chooser.randrange(6):
                return None
            what += self.m_chooser.randrange(2)
        cries = CRIES[number][what]
        return VOICE, self.m_chooser.choice(cries)

    def step(self, fight, camera, moved=True):
        """After each frame of the match."""
        if self.m_sound is None or not self.m_sound.start():
            return
        for index, fighter in enumerate(fight.m_fighters if moved else ()):
            number, at = fighter.m_moves.m_number, None
            for sound in fighter.m_heard:
                picked = self._pick(number, *sound)
                if picked is None:
                    continue
                channel, what = picked
                at = side(camera, fighter.m_position) if at is None else at
                self.m_sound.play_at(
                    (index, channel), PLACES[channel],
                    EFFECTS if channel == COMMON else own_file(number), what,
                    LOUD[channel], at, channel == VOICE)
        for number, reach, place in fight.landed() if moved else ():
            volume = loudness(camera, place, reach)
            if volume:
                name, number = number if isinstance(number, tuple) else (
                    EFFECTS, number)
                self.m_sound.play_at(STAGE, STAGE_PLACES, name, number,
                                     volume, beside(camera, place), False)
        self.m_heard = True
        words = fight.m_rounds.m_words
        line = said(words)
        if line is not None and (words, words.m_age) != self.m_words:
            self.m_sound.play([(REFEREE, line)])
        self.m_words = words, words.m_age
        self._speak(fight.speech())
        if fight.m_clicks:
            self.m_sound.play(fight.m_clicks)
        self.m_sound.music(self._music(fight))

    def _speak(self, speech):
        """What is said in a scene ends with it."""
        if speech is not self.m_speech:
            if self.m_speech is not None:
                self.m_sound.hush()
            self.m_speech = speech
        if speech is not None and speech.m_begins is not None:
            self.m_sound.say(*(
                (speech.m_begins, speech.m_line) if getattr(
                    speech, 'm_line', 0) else (speech.m_begins,)))

    def _music(self, fight):
        run, joins = fight.m_run, getattr(fight, 'm_joins', None)
        if joins is not None:                           # 0x2CFE30
            return joins.MUSIC if joins.m_age >= joins.MUSIC_AT else None
        if getattr(fight, 'm_demo', None) is not None:  # 0x23A7C8
            return STAGES.get(fight.m_stage, 1)
        if fight.m_before is not None:
            return BOSS if run is not None and run.last() else ENTRANCES
        if fight.m_asks is not None:
            return ASKING
        if fight.m_finale is not None:
            return ENDING if fight.m_finale.m_credits is None else CREDITS
        words = fight.m_rounds.m_words
        if words.m_what == WINNER or fight.m_after is not None:
            return None if words.m_value == LOST else VICTORY
        if run is not None and not run.m_rated:             # 0x23A7F4
            return SURVIVES.get(run.m_place, SURVIVING)
        if run is not None:             # one player has another rule
            stage = STAGES.get(fight.m_stage, 1)
            return STRONGER.get(run.m_place, stage) if (
                run.stronger()) else stage
        numbers = frozenset(
            fighter.m_moves.m_number for fighter in fight.m_fighters)
        return RIVALS.get(numbers, STAGES.get(fight.m_stage, 1))

    def click(self, sounds):
        """What a menu over the match sounds like."""
        if sounds and self.m_sound is not None and self.m_sound.start():
            self.m_sound.play(sounds)

    def scene(self, music):
        """What is heard on a screen after a match."""
        if self.m_sound is not None and self.m_sound.start():
            self.m_heard = True
            self.m_sound.music(music)

    def stop(self):
        if self.m_sound is not None and self.m_heard:
            self.m_heard, self.m_speech = False, None
            self.m_sound.silence()
            self.m_sound.music(None)
