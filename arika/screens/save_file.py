"""One save on a memory card, to be changed by hand.

`c_save_file` reads it, keeps what was changed and writes it back. The
functions below make and check character cards; the game itself takes more than it gives,
so `doubts` only tells what it would not do on its own.
"""
import copy
from pathlib import Path
import random

from arika.formats.memory_card import HEAD, open_card
from arika.screens.card_files import saves_on
from arika.screens.native_card_data import (
    FIGHTERS, RANK_POINTS, YOUNG_LEVEL)
from arika.screens.native_cards import (
    CARDS_PER_SAVE, NAME_BYTES, SKILL_PLACES, c_card)
from arika.screens.native_options_menu import default_settings
from arika.screens.native_ranking import fresh_entries
from arika.screens.native_skill_data import (
    FIRST_SKILLS, OTHER_SKILLS, OWN_SKILLS, SECOND_SKILLS, SKILL_TEXTS,
    THIRD_SKILLS)
from arika.screens.native_skill_tree import c_skill_tree, train
from arika.screens.native_wishes import c_wish_save
from arika.screens.save_data import VERSIONS, files_of, save_of

MOST_LEVEL, MOST_RANK = 8, 8
# Where a card keeps its skills, and what the editor calls them.
SKILLS = (('own_skills', 'Own moves', None),
          ('other_skill', 'Swords', OTHER_SKILLS),      # only of Trunks
          ('first_skills', 'Move of another fighter', FIRST_SKILLS),
          ('second_skills', 'Stats', SECOND_SKILLS),
          ('third_skills', 'System skills', THIRD_SKILLS),
          ('fourth_skills', 'Inherited system skill', THIRD_SKILLS))
ONE_EACH = 'first_skills', 'fourth_skills'      # a new one replaces the old
SWORDSMAN = 12


class c_save_file:
    """A memory card, and the save on it that is being changed."""

    def __init__(self, path, icon=None):
        path = Path(path)
        self.m_path = path.parent if path.name == HEAD else path
        self.m_icon = icon                      # for a save that is new
        self.m_name = self.m_save = self.m_files = self.m_before = None
        names = self.names()
        if names:
            self.take(names[0])

    def names(self):
        """The saves of this game on the card, by their folders."""
        return saves_on(open_card(self.m_path))

    def take(self, name):
        """Begin to change this save."""
        files = open_card(self.m_path).read(name)
        self.m_save = save_of(files or {}, name)
        self.m_name, self.m_files = name, files
        self.m_before = self._packed()

    def begin(self, name):
        """A new save, which is on the card once it is written."""
        if name in self.names():
            raise ValueError('there is such a save already')
        self.m_save = dict(
            settings=default_settings(), wishes=c_wish_save(), cards=[],
            ranking=fresh_entries(), kept=None)
        self.m_name, self.m_files, self.m_before = name, None, None

    def _packed(self, icon=None):
        return files_of(self.m_save, icon, self.m_name)

    def changed(self):
        return self.m_save is not None and self._packed() != self.m_before

    def elsewhere(self):
        """Whether somebody else has written this save since it was read."""
        return open_card(self.m_path).read(self.m_name) != self.m_files

    def write(self):
        """Put it on the card, of which a copy is kept the first time."""
        card = open_card(self.m_path)
        if not card.m_formatted:
            raise ValueError('the card is not formatted')
        new = self.m_files is None
        if new and not self.m_icon:
            raise ValueError('a new save needs the files of the game for its '
                             'icon; open INFO.DAT and GAME.DAT first')
        card.write(self.m_name, self._packed(self.m_icon if new else None))
        card.save(self.m_path)
        self.take(self.m_name)


def title(name):
    """What to call the save in this folder."""
    return '%s (%s)' % (VERSIONS[name], name) if name in VERSIONS else name


def new_card(fighter=1, chooser=random):
    """As the game makes one, but with the name of the fighter."""
    return c_card(FIGHTERS[fighter][:NAME_BYTES], fighter, 1,
                  serial=new_serial(chooser))


def new_serial(chooser=random):
    return bytes(chooser.randrange(10) for _digit in range(16))


def another(card, chooser=random):
    """The same card once more, for this save or another one."""
    return copy.copy(_with(card, serial=new_serial(chooser)))


def _with(card, **changes):
    card = copy.copy(card)
    for name, value in changes.items():
        setattr(card, name, value)
    return card


def forget(card):
    """Without skills, at the top of its tree, as Shenron does it."""
    card.level, card.extra, card.path = 1, 0, bytes(40)
    for field, _title, _texts in SKILLS:
        setattr(card, field, 0)


def skills_for(fighter, field):
    """(name, description) for each bit of a field."""
    texts = OWN_SKILLS.get(fighter, ()) if field == 'own_skills' else next(
        texts for name, _title, texts in SKILLS if name == field)
    if field == 'other_skill' and fighter != SWORDSMAN:
        return []
    return [(SKILL_TEXTS[one][0], ' '.join(SKILL_TEXTS[one][1:]).replace(
        '- ', ''))
            for one in (text[0] if isinstance(text, tuple) else text
                        for text in texts)]


def teaches(card, field, bit, on):
    """Put a skill on a card or take it off."""
    value = 1 << bit
    if on and field in ONE_EACH:
        setattr(card, field, value)
    else:
        old = getattr(card, field)
        setattr(card, field, old | value if on else old & ~value)


def next_skills(card):
    """The names of what the tree offers next; several are a choice."""
    if card.fighter not in OWN_SKILLS:
        return []
    tree = c_skill_tree(card.fighter, card.path)
    tree.advance(RANK_POINTS, card.extra, 0)
    out = []
    for choice in range(len(tree.m_options)):
        after = copy.copy(card)
        skill = train(after, choice)
        for field, _title, _texts in SKILLS:
            new = getattr(after, field) & ~getattr(card, field)
            if new:
                out.append(skills_for(card.fighter, field)[
                    new.bit_length() - 1][0])
                break
        else:
            out.append('a skill that it has (%d)' % skill[1])
    return out


def doubts(card):
    """What the game would not make itself, in words; nothing is forbidden."""
    out = []
    if not card.name.strip():
        out.append('It has no name.')
    if card.skills() > SKILL_PLACES:
        out.append('It has %d skills; the card shows only %d.' % (
            card.skills(), SKILL_PLACES))
    beyond = [name for field, name, _texts in SKILLS if getattr(
        card, field) >> len(skills_for(card.fighter, field))]
    if beyond:
        out.append('It has skills that do not exist: %s.' % (
            ', '.join(beyond).lower()))
    for field, name, _texts in SKILLS:
        if field in ONE_EACH and bin(getattr(card, field)).count('1') > 1:
            out.append('%s: it keeps only one.' % name)
    if card.level < YOUNG_LEVEL and card.taken:
        out.append('It inherited before level %d.' % YOUNG_LEVEL)
    if not card.colors >> card.color & 1:
        out.append('It wears a costume that it does not have.')
    return out


def name_fits(name):
    """Whether the game can keep this name: 16 bytes in its code page."""
    try:
        return len(name.encode('cp932')) <= NAME_BYTES
    except UnicodeEncodeError:
        return False


def has_room(save):
    return len(save['cards']) < CARDS_PER_SAVE
