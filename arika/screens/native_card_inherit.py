"""Inheriting a skill from another card (EU beta).

`c_offer` holds what one card can teach another, and `c_offer_panel`
(0x3706B0) shows it for both kinds of skill.
"""
from arika.formats import builds
from arika.screens.native_card_data import FIRST_ICONS, THIRD_ICONS
from arika.screens.native_card_frame import BROWN, skill_text
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import _follow, sprite
from arika.screens.native_select import text_width
from arika.screens.native_select_data import SQUARES
from arika.screens.native_skill_data import SKILL_TEXTS

TECHNIQUE, SYSTEM = 0, 1
KINDS = 32, 4                       # as `skill_text` numbers them
# The one technique that others inherit from a fighter (0x2CAF90).
TECHNIQUES = {fighter: index for index, fighter in enumerate(SQUARES)}
OWN_SYSTEM = 7, 10                  # these two are never passed on


def _last(bits, without=()):
    return max((bit for bit in range(32)
                if bits >> bit & 1 and bit not in without), default=-1)


class c_offer:
    """What `other` can teach `card` (0x2CAA60)."""

    def __init__(self, card, other):
        system = _last(other.third_skills, OWN_SYSTEM)
        self.m_new = TECHNIQUES[other.fighter], system
        self.m_old = _last(card.first_skills), _last(card.fourth_skills)
        self.m_can = (
            self.m_new[0] != self.m_old[0],
            system >= 0 and system != self.m_old[1] and
            system != _last(card.third_skills, OWN_SYSTEM))

    def name(self, kind, number):
        text = skill_text(KINDS[kind], number, 1)[0]
        return builds.message(SKILL_TEXTS[text], text)[0]


def inherit(card, kind, new, old):
    """0x2CA5B0."""
    field = ('first_skills', 'fourth_skills')[kind]
    bits = getattr(card, field) | (1 << new if new >= 0 else 0)
    setattr(card, field, bits & ~(1 << old) if old >= 0 else bits)
    card.taken = min(100, card.taken + 1)
    card.level = min(8, card.level + 1)
    if card.rank > 0:
        card.rank -= 1
    else:
        card.points = 0


class c_offer_panel:
    """0x3707F0."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    Y, Z = 1.0, 1.0
    ANSWERS = 'inherited!', 'You already have that skill.'

    def __init__(self, player=0):
        self.m_player = player
        self.m_state = self.m_age = self.m_kind = 0
        self.m_cards, self.m_offer = (), None
        self.m_x = 0.0
        self._place()

    def set(self, card, other):
        self.m_cards, self.m_offer = (other, card), c_offer(card, other)
        self.m_kind = TECHNIQUE

    def choose(self, kind):
        self.m_kind = TECHNIQUE if kind == TECHNIQUE else SYSTEM

    def open(self):
        if self.m_state in (self.HIDDEN, self.CLOSING):
            self.m_state = self.OPENING

    def close(self):
        if self.m_state in (self.OPENING, self.OPEN):
            self.m_state = self.CLOSING

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def _place(self):
        self.m_x = float(int(_follow((512.0, 232.0, 252.0), (0.0, 8.0, 10.0),
                                     float(self.m_age))))

    def update(self):
        if self.m_state == self.OPENING:
            self.m_age += 1
            self._place()
            if self.m_age > 10:
                self.m_state = self.OPEN
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            self._place()
            if self.m_age < 0:
                self.m_state = self.HIDDEN

    def _part(self, out, texture, x, y, z, left, top, width, height,
              color=WHITE, scale=(1.0, 1.0)):
        out.append(sprite(
            texture, self.m_x + x, self.Y + y, self.Z + z,
            (left, top, left + width, top + height), color, scale))

    def _middle(self, out, text, x, y, scale, color):
        out.append(('text', self.m_x + x - 0.5 * text_width(text, scale),
                    self.Y + y, scale, text, color))

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        brown = (*BROWN, 1.0 - fade)
        self._part(out, 'custom46', 0.0, 0.0, 0.0, 256 * self.m_player, 0,
                   256, 440)
        for card, middle, left in zip(self.m_cards, (69.0, 189.0),
                                      (36.0, 157.0)):
            self._middle(out, card.name, middle, 57.0, 0.584, brown)
            self._part(out, SQUARES[card.fighter], left, 65.0, 1.0, 0, 0, 64,
                       64)
        for kind, top in ((TECHNIQUE, 148.0), (SYSTEM, 283.0)):
            self._offer(out, kind, top, brown)

    def _offer(self, out, kind, top, color):
        """One skill, the one it replaces and whether it fits (0x3710F0)."""
        offer, below = self.m_offer, (240.0, 374.0)[kind]
        if self.m_kind != kind:
            self._part(out, 'custom40', 16.0, top, 11.0, 50, 56, 1, 1,
                       (0.0, 0.0, 0.0, 0.5), (225.0, 132.0))
        for number, left in ((offer.m_new[kind], 52.0),
                             (offer.m_old[kind], 160.0)):
            texture, corner = self._picture(kind, number)
            self._part(out, texture, left, top + 43.0, 1.0, *corner, 48, 48)
        if not offer.m_can[kind]:
            self._part(out, 'custom25', 114.0, (202.0, 336.0)[kind], 2.0, 137,
                       197, 32, 32)
        self._middle(out, offer.name(kind, offer.m_new[kind]), 132.0,
                     below, 0.667, color)
        self._middle(out, self.ANSWERS[not offer.m_can[kind]], 132.0,
                     below + 17.0, 0.667, color)

    @staticmethod
    def _picture(kind, number):
        if number < 0:
            return 'custom33', (432, 432)
        left, top = (FIRST_ICONS, THIRD_ICONS)[kind][number]
        late = kind == TECHNIQUE or number >= 12
        return 'custom33' if late else 'custom32', (2 * left, 2 * top)
