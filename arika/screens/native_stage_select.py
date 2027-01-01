"""The stage select and the opponent ladder (apps 13 and 12 of the EU beta).

Both draw the same map with the marked places, the picture of the chosen stage
and a strip along the bottom: the stages to pick from, or the opponents of the
game for one player. The screens step once per frame and draw the same sprites
as the original; `tests/select_stage_oracle.py` runs both side by side.
"""
import math

from arika.formats import builds
from arika.screens.native_cards import (
    CENTRE, CHOSEN, _follow, _single, c_corner_cursor, c_fade, sprite)

SMALL = 0, 4                    # the short click of the lists
# Place in the map -> (mark x, mark y, name x, name y, stage) (0x48F690).
PLACES = (
    None, (164, 130, 136, 109, 1), (56, 130, 12, 109, 2),
    (56, 216, 14, 195, 3), (433, 306, 388, 335, 4), (433, 130, 398, 108, 5),
    (56, 306, 14, 335, 6), (244, 130, 226, 110, 7), (433, 216, 376, 195, 12))
# The names are pictures of another width in two of the final versions.
OTHER_PLACES = {
    builds.EUROPE: (*PLACES[:4], (433, 306, 378, 335, 4), *PLACES[5:]),
    builds.JAPAN: (
        None, (152, 130, 148, 109, 1), (56, 130, 44, 109, 2),
        (56, 216, 32, 195, 3), (433, 300, 420, 279, 4),
        (433, 130, 406, 108, 5), (56, 300, 29, 279, 6),
        (244, 130, 220, 109, 7), (433, 216, 422, 195, 12))}
LAST_STAGE = 12                 # has to be unlocked first
PLACE_OF = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 1, 9: 2, 12: 8}
# The strip from left to right; the second row of each holds the night stages.
ORDER = ((0, 6, 3, 2, 1, 7, 5, 4), (0, 6, 3, 9, 8, 7, 5, 4))
ORDER_ALL = ((0, 6, 3, 2, 1, 7, 5, 12, 4), (0, 6, 3, 9, 8, 7, 5, 12, 4))
STRIP_X = tuple(range(14, 435, 60))
STRIP_X_ALL = tuple(range(5, 446, 55))
SHUFFLE, SHUFFLE_ALL = (6, 3, 2, 1, 7, 5, 4), (6, 3, 2, 1, 7, 5, 8, 4)
TURNS = 3, 4                    # places in the strip with a night stage
THUMBS = dict(enumerate(
    'custom%d' % number for number in range(71, 82))) | {12: 'custom82'}
NAME_TOPS = {1: 0, 2: 16, 3: 32, 4: 48, 5: 64, 6: 80, 7: 96, 8: 0, 9: 16,
             12: 112}
PICTURE_TOPS = {0: 60, 1: 0, 2: 20, 3: 40, 4: 60, 5: 80, 6: 100, 7: 0, 8: 20,
                9: 40, 12: 80}
OPPONENTS = 7
OPPONENT_X = tuple(range(41, 408, 61))
FACES = {fighter: 'custom%d' % index for index, fighter in enumerate(
    (1, 2, 3, 4, 5, 9, 10, 11, 12, 22, 23, 24, 25, 26, 27, 28, 29, 30))}
UNKNOWN_FACE = 'custom19'
TEXTURES = {'custom%d' % index: ('dis/d02.pix', index) for index in (
    *range(20), 22, 24, 40, 43, *range(51, 69), *range(71, 83))}


class c_unfolding:
    """A sprite that opens from its middle line (0x2FE280, 0x2FE3C0)."""

    def __init__(self, place, size=0):
        self.m_place = self.m_now = float(place)
        self.m_size, self.m_scale = size, 1.0

    def set(self, age):
        self.m_scale = _follow((0.0, 1.0), (0.0, 10.0), float(age))
        self.m_now = _follow((self.m_place + self.m_size // 2, self.m_place),
                             (0.0, 10.0), float(age))


class c_stage_map:
    """Title, places, picture and strip (0x2C3C70)."""

    def __init__(self, unlocked, picking):
        self.m_picking = picking
        places = OTHER_PLACES.get(builds.current(), PLACES)
        self.m_places = places if unlocked else places[:-1]
        self.m_marks = [place and c_unfolding(place[1])
                        for place in self.m_places]
        self.m_names = [place and c_unfolding(place[3])
                        for place in self.m_places]
        self.m_strip = c_unfolding(390.0)
        self.m_stage = 0
        self.m_place, self.m_hidden = 0, -1
        self.m_title_x = self.m_info_y = 0.0
        self.m_faces_x = []

    def choose(self, stage, mark=True):
        """0x2C4410."""
        self.m_stage = stage
        if mark:
            self.m_place, self.m_hidden = PLACE_OF[stage], -1

    def blink(self, age, period=10.0):
        """Hide and show the chosen mark."""
        if math.fmod(age, period) > 0.0:
            return
        if self.m_hidden < 0:
            self.m_place, self.m_hidden = -1, self.m_place
        else:
            self.m_place, self.m_hidden = self.m_hidden, -1

    def slide(self, age, columns):
        """Everything moves in over ten frames (0x2C44A0, 0x2C50A0)."""
        times, age = (0.0, 10.0), float(age)
        self.m_title_x = _follow((-500.0, 0.0), times, age)
        for piece in (*self.m_marks[1:], *self.m_names[1:], self.m_strip):
            piece.set(age)
        start = -100.0 if self.m_picking else -50.0
        self.m_faces_x = [_follow((start, float(x)), times, age)
                          for x in columns]
        self.m_info_y = _follow((480.0, 187.0), times, age)

    def draw_title(self, out):
        pieces = [('custom51', 0, 0, 128), ('custom51', 128, 64, 128),
                  ('custom52', 256, 0, 16)]
        if self.m_picking:
            pieces = [('custom53', 0, 0, 128), ('custom53', 128, 64, 128),
                      ('custom54', 256, 0, 64), ('custom52', 320, 0, 16)]
        for texture, x, top, width in pieces:
            out.append(sprite(texture, self.m_title_x + x, 32.0, 3.0,
                              (0, top, width, top + 64)))

    def draw_places(self, out, chosen):
        """0x2C2100."""
        for index, place in enumerate(self.m_places):
            if not place:
                continue
            mark = self.m_marks[index]
            x, scale = float(place[0]), (1.0, mark.m_scale)
            left = 24
            if index == chosen:
                left = 0
                out.append(sprite(
                    'custom68', x + 12.0, mark.m_now + 12.0 * mark.m_scale,
                    3.0, (0, 0, 64, 64), scale=(0.72, 0.72 * mark.m_scale),
                    anchor=CENTRE))
            out.append(sprite('custom66', x, mark.m_now, 3.0,
                              (left, 0, left + 24, 24), scale=scale))
            mark.m_size = 24
        for index, place in enumerate(self.m_places):
            if not place:
                continue
            name, top = self.m_names[index], NAME_TOPS[place[4]]
            out.append(sprite('custom64', float(place[2]), name.m_now, 3.0,
                              (0, top, 128, top + 16),
                              scale=(1.0, name.m_scale)))
            name.m_size = 16

    def draw_strip(self, out):
        self.m_strip.m_size = 26
        out.append(sprite('custom67', 0.0, self.m_strip.m_now, 3.0,
                          (192, 3, 218, 29),
                          scale=(36.0, self.m_strip.m_scale)))

    def draw_info(self, out, flicker):
        """0x2C27E0."""
        x, y, stage = 132.0, self.m_info_y, self.m_stage
        out.append(sprite('custom67', x, y, 5.0, (0, 32, 242, 178)))
        out.append(sprite('custom67', x + 23.0, y - 15.0, 8.0,
                          (0, 0, 192, 32)))
        top = PICTURE_TOPS[stage]
        out.append(sprite('custom63' if 1 <= stage <= 6 else 'custom65',
                          x + 57.0, y - 9.0, 9.0, (0, top, 128, top + 20)))
        x, y = x + 10.0, y + 10.0
        if stage:
            row = 8 if stage == LAST_STAGE else stage - 1
            top = 128 * (stage in (2, 4, 6, 8, LAST_STAGE))
            out.append(sprite('custom%d' % (57 + min(row // 2, 4)), x, y, 7.0,
                              (0, top, 224, top + 128)))
            return
        # A question mark: two pictures turned over by turns (0x2C2600).
        step = flicker >> 1
        top = 128 * (step & 1)
        left, right, bottom = 0, 224, top + 128
        if step & 2:
            left, right = right, left
        if step & 4:
            top, bottom = bottom, top
        if step & 6 == 2:
            x -= 1.0
        out.append(sprite('custom56', x, y, 7.0, (left, top, right, bottom)))


class c_native_stage_select_screen:
    """Pick the stage for two players (app 13)."""

    OPENING, CHOOSING, CHOSEN, CLOSING, DONE = range(5)

    def __init__(self, player=2, unlocked=False, roll=lambda: 500):
        self.m_player, self.m_roll = player, roll
        self.m_order = ORDER_ALL if unlocked else ORDER
        self.m_shuffle = SHUFFLE_ALL if unlocked else SHUFFLE
        self.m_columns = STRIP_X_ALL if unlocked else STRIP_X
        self.m_map = c_stage_map(unlocked, True)
        self.m_index = 0
        self.m_nights = [0] * len(self.m_columns)
        # The random stage on show and the frames it has been there.
        self.m_shown, self.m_wait = roll() % 7, 0
        self.m_cursor = c_corner_cursor(
            'custom22', 'custom24', 'custom43', (15.0, 15.0), (0.0, 0.0, 15.0),
            9.0, 4.0, kind=player, sign_offset=(-25.0, -54.0, 0.0)[player])
        self.m_state, self.m_age = self.OPENING, 0
        self.m_count = self.m_flicker = self.m_bob = 0
        self.m_result, self.m_sounds = None, []
        self.m_fade = c_fade()
        self.m_fade.start(False)
        self.m_started = False
        self.m_map.slide(0, self.m_columns)
        self._point()

    def _stage(self, index):
        return self.m_order[self.m_nights[index]][index]

    def _point(self):
        self.m_cursor.m_position = (
            32.0 + self.m_columns[self.m_index], 406.0, 15.0)
        self.m_map.choose(self._stage(self.m_index))
        self.m_wait = 0

    def step(self, pressed=(), second=()):
        """Advance one frame; returns the sounds."""
        self.m_sounds = []
        if self.m_started:
            self.m_fade.update()
        self.m_started = True
        pads = frozenset(pressed), frozenset(second)
        self.m_cursor.update()
        (self._open, self._choose, self._chosen, self._close,
         lambda _pads: None)[self.m_state](pads)
        return tuple(self.m_sounds)

    def _open(self, _pads):
        self.m_age += 1
        self.m_map.slide(self.m_age, self.m_columns)
        if self.m_age >= 5:
            self.m_sounds += self.m_cursor.set(c_corner_cursor.ARRIVING)
        if self.m_age >= 10 and not self.m_cursor.busy():
            self.m_state = self.CHOOSING

    def _choose(self, pads):
        pressed = pads[0] | pads[1] if self.m_player == 2 \
            else pads[self.m_player]
        step = -1 if 'left' in pressed else int('right' in pressed)
        if step:
            self.m_index = (self.m_index + step) % len(self.m_columns)
            self.m_sounds.append(SMALL)
            self._point()
        night = self.m_nights[self.m_index]
        if self.m_index in TURNS and ('up' in pressed and not night
                                      or 'down' in pressed and night
                                      and 'up' not in pressed):
            self.m_nights[self.m_index] = 1 - night
            self.m_map.choose(self._stage(self.m_index), False)
            self.m_sounds.append(SMALL)
        self._blink()
        if 'confirm' not in pressed:
            return
        if self.m_map.m_stage == 0:
            self.m_map.choose(self._random())
        self.m_state, self.m_count = self.CHOSEN, 0
        self.m_sounds.append(CHOSEN)

    def _blink(self):
        """0x2C5580."""
        if self.m_index:
            self.m_map.blink(self.m_count)
        else:
            self.m_wait += 1
            if self.m_wait >= 3:
                self.m_shown = (self.m_shown + 1) % len(self.m_shuffle)
                self.m_wait = 0
                self.m_sounds.append(SMALL)
        self.m_count = 1 if self.m_count >= 60 else self.m_count + 1

    def _random(self):
        """The stage on show, sometimes at night (0x2C57D0)."""
        place = self.m_shuffle[self.m_shown]
        stage = PLACES[place][4]
        if stage in (1, 2) and self.m_roll() < 250:
            stage += 7
        return stage

    def _chosen(self, pads):
        if 'start' in pads[0] | pads[1]:
            self.m_count = 120
        if self.m_count == 0:
            self.m_sounds += self.m_cursor.set(c_corner_cursor.CHOOSING)
        self.m_map.blink(self.m_count, 5.0)
        if self.m_count >= 120 and not self.m_cursor.busy():
            self.m_fade.start(True)
            self.m_state = self.CLOSING
        else:
            self.m_count += 1

    def _close(self, _pads):
        self.m_map.slide(self.m_age, self.m_columns)
        self.m_sounds += self.m_cursor.set(c_corner_cursor.LEAVING)
        if (self.m_age <= 0 and not self.m_cursor.busy()
                and not self.m_fade.busy()):
            self.m_state, self.m_result = self.DONE, 'match'
        else:
            self.m_age -= 1

    def fade(self):
        return self.m_fade.m_value

    def draw(self):
        """The sprites of this frame."""
        out, shown = [], self.m_map
        shown.draw_title(out)
        chosen = shown.m_place
        if chosen == 0:
            chosen = self.m_shuffle[self.m_shown]
        shown.draw_places(out, chosen)
        shown.draw_strip(out)
        for index, x in enumerate(shown.m_faces_x):
            out.append(sprite(THUMBS[self._stage(index)], x, 372.0, 10.0,
                              (0, 0, 64, 64)))
        shown.draw_info(out, self.m_flicker)
        self.m_flicker = (self.m_flicker + (shown.m_stage == 0)) % 16
        self.m_cursor.draw(out)
        if self.m_index in TURNS:
            self._arrow(out)
        return out

    def _arrow(self, out):
        """Which way the night stage lies (0x2C5890)."""
        self.m_bob = self.m_bob + 1 if self.m_bob < 30 else 0
        night = self.m_nights[self.m_index]
        y = 406.0 + (20.0 if night else -46.0) + 3.0 * math.sin(
            math.pi * self.m_bob / 15.0)
        out.append(sprite('custom40', 32.0 + self.m_columns[self.m_index], y,
                          16.0, (22, 120, 46, 130),
                          angle=math.pi if night else 0.0, anchor=CENTRE))


class c_native_ladder_screen:
    """The next opponent of the game for one player (app 12)."""

    OPENING, WAITING, TURNING, SHOWN, CLOSING, DONE = range(6)

    def __init__(self, opponents, current=0, stage=1, unlocked=False,
                 player=0):
        self.m_player, self.m_current = player, current
        self.m_faces = [fighter if index < current else 0
                        for index, fighter in enumerate(opponents)]
        self.m_next = opponents[current]
        self.m_map = c_stage_map(unlocked, False)
        self.m_map.choose(stage)
        self.m_turn = c_unfolding(OPPONENT_X[current], 64)
        self.m_state, self.m_age, self.m_count = self.OPENING, 0, 0
        self.m_time = 0.0
        self.m_turned = False
        self.m_result, self.m_sounds = None, []
        self.m_fade = c_fade()
        self.m_fade.start(False)
        self.m_started = False
        self.m_map.slide(0, OPPONENT_X)

    def _slide(self):
        self.m_map.slide(self.m_age, OPPONENT_X)
        self.m_turned = False

    def _turn(self):
        """The covered face turns over (0x2C46F0)."""
        if self.m_count >= 10:
            self.m_faces[self.m_current] = self.m_next
        self.m_turn.set(abs(10 - self.m_count))
        self.m_turned = True
        return self.m_count > 20

    def step(self, pressed=(), second=()):
        """Advance one frame; returns the sounds."""
        if self.m_started:
            self.m_fade.update()
        self.m_started = True
        if 'start' in (pressed, second)[self.m_player]:
            self._skip()
        (self._open, self._wait, self._reveal, self._show, self._close,
         lambda: None)[self.m_state]()
        return ()

    def _skip(self):
        if self.m_state == self.OPENING:
            self.m_age, self.m_state = 10, self.WAITING
            self._slide()
        elif self.m_state in (self.WAITING, self.TURNING):
            self.m_count = 20
            self._turn()
            self.m_state = self.SHOWN
        elif self.m_state == self.SHOWN:
            self.m_state = self.CLOSING
            self._slide()

    def _open(self):
        self._slide()
        self.m_age += 1
        if self.m_age > 10:
            self.m_state = self.WAITING

    def _wait(self):
        self.m_time = min(1.0, _single(self.m_time + _single(1 / 60)))
        self.m_count += 1
        self.m_map.blink(self.m_count)
        if self.m_time >= 1.0:
            self.m_count, self.m_state = 0, self.TURNING

    def _reveal(self):
        if self._turn():
            self.m_count, self.m_state = 0, self.SHOWN
        self.m_count += 1
        self.m_map.blink(self.m_count)

    def _show(self):
        self.m_count += 1
        self.m_map.blink(2 * self.m_count)
        if self.m_count > 180:
            self.m_count, self.m_state = 0, self.CLOSING
            self.m_fade.start(True)
        self.m_count += 1

    def _close(self):
        self._slide()
        self.m_age -= 1
        if self.m_age < 0 and not self.m_fade.busy():
            self.m_state, self.m_result = self.DONE, 'match'

    def fade(self):
        return self.m_fade.m_value

    def draw(self):
        """The sprites of this frame."""
        out, shown = [], self.m_map
        shown.draw_title(out)
        shown.draw_places(out, shown.m_place)
        shown.draw_strip(out)
        for index, fighter in enumerate(self.m_faces):
            x, scale = shown.m_faces_x[index], 1.0
            if index == self.m_current:
                scale = self.m_turn.m_scale
                if self.m_turned:
                    x = self.m_turn.m_now
            out.append(sprite(FACES.get(fighter, UNKNOWN_FACE), x, 372.0, 10.0,
                              (0, 0, 64, 64), scale=(scale, 1.0)))
        shown.draw_info(out, 0)
        return out
