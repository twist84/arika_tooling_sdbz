"""The skill tree of a character card (EU beta).

`c_skill_tree` holds the rules: which skills a card has passed, which one
comes next and what learning it costs. `c_tree_panel` (0x3669E0) slides in
from the right and shows the tree.
"""
from arika.screens.native_card_data import (
    OTHER_ICONS, OWN_ICONS, RANK_POINTS, SECOND_ICONS, THIRD_ICONS,
    YOUNG_LEVEL, YOUNG_POINTS)
from arika.screens.native_cards import CANCEL, CONFIRM, CURSOR, c_corner_cursor
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import _follow, sprite
from arika.screens.native_skill_tree_data import BRANCHES, TREES

OWN, SECOND, THIRD, OTHER, TITLE, FIRST = 1, 2, 4, 8, 16, 32
LIT, SHOWN, CHOICE, MARKED = 1, 4, 8, 16        # flags of skills and branches
NONE = -1
YELLOW = (0.94, 1.0, 0.0, 1.0)
GREY = (0.5, 0.5, 0.5, 1.0)
MARK_LEFT, MARK_RIGHT = 32, 64
# The branch kinds that end in a choice -> the columns to choose from and what
# is added to the branch flag to put the mark beside the middle (0x4C8D00).
CHOICES = {3: ((0, 2), 0), 7: ((0, 1, 2), 0), 16: ((0, 1, 2), 0),
           19: ((0, 1, 2), 0), 21: ((0, 1), MARK_LEFT),
           23: ((1, 2), MARK_RIGHT)}
LONG_BRANCHES = range(15, 20)
PATH_BYTES = 40


def _column(flags):
    return 2 if flags & 4 else 1 if flags & 2 else 0


class c_skill_tree:
    """One fighter's tree and the way a card has taken through it.

    `path[0]` counts the entries; each entry holds the branch flags of one row.
    """

    def __init__(self, fighter, path=()):
        self.m_fighter = fighter
        self.m_path = list(path) + [0] * (PATH_BYTES - len(path))
        self.m_rows = [([list(cell) for cell in row[:2]],
                        [list(cell) for cell in row[2:]])
                       for row in TREES[fighter]]
        self.m_options, self.m_flags = [], []
        self.m_choice, self.m_fork = 0, None
        self._follow_path()

    def _step(self, index):
        return self.m_path[index + 1] if index < self.m_path[0] else 0

    def _follow_path(self):
        """Light what the card has passed (0x2C5E50)."""
        taken = 0
        for branches, skills in self.m_rows[1:]:
            if not self._step(taken) & 7:
                continue
            for branch in branches:
                if branch[0] == NONE:
                    continue
                branch[1] = flags = self.m_path[taken + 1]
                if flags & 7:
                    for column, skill in enumerate(skills):
                        skill[3] = 3 * (column == _column(flags))
                taken += 1

    def advance(self, points, extra, rank):
        """Go on to the next skill; returns (points it costs, its level).

        Leaves the skills to choose from in `m_options` (0x2C5F80).
        """
        self.m_options, self.m_flags = [], []
        self.m_choice, self.m_fork = 0, None
        costs = YOUNG_POINTS[self.m_fighter]
        rows, path = self.m_rows, self.m_path
        taken, column, level, row = 0, 1, 0, 0
        while row < len(rows):
            if row and taken < path[0]:
                for kind, _flags in rows[row][0]:
                    if kind != NONE and path[taken + 1] & 7:
                        column = _column(path[taken + 1])
                        taken += 1
            cost = (costs[min(extra, 6)] if level < YOUNG_LEVEL
                    else RANK_POINTS)
            if taken >= path[0]:
                if points < cost and rank <= 0:
                    return cost, level
                for branches, skills in rows[row + 1:]:
                    if any(flags & CHOICE for _kind, flags in branches):
                        level = skills[column][2]
                        break
                if rank > 0:
                    points = (costs[extra + rank] if extra + rank < 7
                              else RANK_POINTS)
                points -= cost
                for branches, skills in rows[row + 1:]:
                    kind, fork, column = self._pass(branches, column)
                    if fork:
                        self._offer(kind, fork, column, skills)
                        return cost, level
                    if column != 3 and skills[column][0]:
                        skill = skills[column]
                        skill[3] |= CHOICE | SHOWN
                        self.m_options, self.m_flags = [skill], [0]
                        return cost, skill[2]
                row = len(rows) - 1
            if path[0] == 0:
                return cost, level
            row += 1
        return RANK_POINTS, level

    def _pass(self, branches, column):
        """Walk down one row; stops at a branch that asks for a choice."""
        last, fork = NONE, None
        for branch in branches:
            kind, flags = branch
            if kind == NONE:
                continue
            last, free = kind, not flags & CHOICE
            if kind == 21 and column != 0:
                column, free = 2, True
            elif kind == 23 and column != 2:
                column, free = 0, True
            if free:
                self.m_path[0] += 1
                if column < 3:
                    self.m_path[self.m_path[0]] |= 1 << column
                    branch[1] |= 1 << column
            else:
                fork = branch
        return last, fork, column

    def _offer(self, kind, fork, column, skills):
        """Light the skills behind a branch and mark the first."""
        columns, side = CHOICES.get(kind, ((column,), None))
        if side is None:
            flags = [1 << column]
        else:
            flags = [side | MARKED | CHOICE | 1 << index for index in columns]
        fork[1] = flags[0]
        self.m_fork, self.m_flags = fork, flags
        self.m_options = [skills[index] for index in columns]
        for skill in self.m_options:
            skill[3] |= SHOWN
        self.m_options[0][3] |= CHOICE

    def choose(self, step):
        """Mark the next or last skill; true when there was one (0x2C6740)."""
        choice = self.m_choice + step
        self.m_choice = min(len(self.m_options) - 1, max(0, choice))
        if self.m_fork:
            self.m_fork[1] = self.m_flags[self.m_choice]
        for skill in self.m_options:
            skill[3] &= ~CHOICE
        self.option()[3] |= CHOICE
        return choice == self.m_choice

    def option(self):
        return self.m_options[self.m_choice] if self.m_options else None

    def take(self):
        """Write the choice down in the path; returns the skill."""
        self.m_path[self.m_path[0] + 1] = (
            self.m_flags[self.m_choice] & ~MARKED)
        self.m_path[0] += 1
        return self.option()

    def height(self):
        """0x367BEC."""
        total = 0.0
        for branches, skills in self.m_rows:
            for kind, _flags in branches:
                if kind != NONE:
                    total += (40.0 if kind in LONG_BRANCHES else
                              12.0 if kind >= 20 else 24.0)
            total += 12.0 if skills[1][0] == TITLE else 48.0
        return total

    def depth(self):
        """How far down the next skill is (0x2C6A10)."""
        depth, taken = 0.0, 0
        for branches, skills in self.m_rows[1:]:
            if not self._step(taken) & 7:
                continue
            types = [skill[0] for skill in skills]
            depth += (12.0 if TITLE in types else 48.0 if any(types) else 0.0)
            for kind, flags in branches:
                if kind != NONE:
                    depth += 40.0 if kind in LONG_BRANCHES else 24.0
                    if flags & MARKED:
                        return depth + 12.0
            if any(skill[3] & CHOICE for skill in skills):
                return depth + 12.0
            taken += 1
        return depth


def learn(card, skill):
    """Give a card the skill it chose (0x2C6BD0)."""
    kind, number, level, _flags = skill
    name = {OWN: 'own_skills', SECOND: 'second_skills', THIRD: 'third_skills',
            OTHER: 'other_skill'}.get(kind)
    if name:
        card.level = level
        setattr(card, name, getattr(card, name) | 1 << number)
    card.extra += 1
    if card.rank > 0:
        card.rank -= 1
    else:
        card.points = 0
    if card.level >= YOUNG_LEVEL:
        card.rank = 0


def train(card, choose=0):
    """Learn the next skill of the tree; nothing when there is none left.

    `choose` is the place among the skills of a choice.
    """
    tree = c_skill_tree(card.fighter, card.path)
    tree.advance(RANK_POINTS, card.extra, 0)
    if not tree.m_options:
        return None
    if len(tree.m_options) > 1:
        for _ in range(choose):
            tree.choose(1)
        tree.take()
    card.path = bytes(tree.m_path)
    learn(card, tree.option())
    return tree.option()


class c_tree_panel:
    """0x366B40."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    REST, LOOK, CHOOSE, GET = range(4)
    Y, LEFT = 1.0, 262.0
    ONE, SOME, OLD, READY, FAR, NEAR = 1, 2, 4, 8, 16, 32
    # Where the skills of a row stand, by how its branches end (0x4A9B90).
    COLUMNS = ((None, 58.5, None), (20.5, None, 96.5), (5.0, 58.5, 111.5))

    def __init__(self, player=0, z=1.0):
        self.m_player, self.m_z = player, z
        self.m_state = self.m_age = 0
        self.m_mode = self.m_step = self.m_wait = 0
        self.m_x, self.m_scroll, self.m_height = 0.0, self.Y + 50.0, 0.0
        self.m_pulse = 0
        self.m_tree, self.m_result, self.m_skill = None, 0, None
        self.m_cursor = c_corner_cursor(
            'custom22', 'custom24', 'custom43', (10.0, 10.0),
            (-100.0, -100.0, 15.0), 9.0, 4.0, sign_offset=-25.0)
        self._place()

    def set(self, card, points=0, rank=0):
        """Show a card's tree; returns the points of its next skill."""
        self.m_tree = tree = c_skill_tree(card.fighter, card.path)
        self.m_skill = None
        cost, level = tree.advance(points, card.extra, rank)
        self.m_result = (self.ONE * (len(tree.m_options) > 0) |
                         self.SOME * (len(tree.m_options) > 1) |
                         self.OLD * (level >= YOUNG_LEVEL))
        if card.level >= YOUNG_LEVEL:
            self.m_result |= (
                self.READY if points >= cost else
                self.FAR if points / cost < 0.75 else self.NEAR)
        if len(tree.m_options) == 1:
            self.m_skill = tree.option()
        self.m_height = tree.height() - 280.0
        depth = tree.depth()
        if depth >= 0.0:
            self._scroll_to(self.m_scroll - depth + 200.0)
        return cost

    def _scroll_to(self, y):
        top = self.Y + 50.0
        self.m_scroll = min(top, max(top - self.m_height, y)
                            if y <= top else top)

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

    def run(self, mode):
        self.m_mode = mode

    def busy(self):
        return self.m_mode != self.REST

    def _place(self):
        self.m_x = float(int(_follow((512.0, 232.0, 252.0), (0.0, 8.0, 10.0),
                                     float(self.m_age))))

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        sounds = []
        if self.m_state == self.OPENING:
            self.m_age += 1
            self._place()
            if self.m_age > 10:
                self.m_state = self.OPEN
        elif self.m_state == self.OPEN:
            if self.m_mode == self.LOOK:
                if self._look(pressed):
                    sounds.append(CANCEL)
                    self.m_mode = self.REST
            elif self.m_mode == self.CHOOSE:
                self._choose(pressed, sounds)
            elif self.m_mode == self.GET:
                self._get(sounds)
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            self._place()
            if self.m_age < 0:
                self.m_state = self.HIDDEN
        self.m_cursor.update()
        return sounds

    def _look(self, pressed):
        """Up and down roll the tree (0x3670C0)."""
        top = self.Y + 50.0
        if 'up' in pressed:
            self.m_scroll = min(top, self.m_scroll + 2.0)
        elif 'down' in pressed:
            self.m_scroll = max(top - self.m_height, self.m_scroll - 2.0)
        else:
            return 'confirm' in pressed or 'cancel' in pressed
        return False

    def _go(self, state, sounds):
        sounds += self.m_cursor.set(state)
        self.m_step += 1

    def _choose(self, pressed, sounds):
        """Pick one of the skills behind a branch (0x3673B0)."""
        cursor, tree = self.m_cursor, self.m_tree
        if self.m_step == 0:
            self._go(cursor.ARRIVING, sounds)
        elif self.m_step == 2:
            self.m_pulse += 1
            if self.m_pulse > 30:
                self.m_pulse = 0
            self._look(pressed)
            if 'right' in pressed or 'left' in pressed:
                if tree.choose(1 if 'right' in pressed else -1):
                    sounds.append(CURSOR)
            elif 'confirm' in pressed:
                self.m_skill = tree.take()
                sounds.append(CONFIRM)
                self._go(cursor.CHOOSING, sounds)
            elif 'cancel' in pressed:
                sounds.append(CANCEL)
                self._go(cursor.LEAVING, sounds)
                self.m_step += 1
        elif not cursor.busy():
            if self.m_step == 4:
                self.m_step, self.m_mode = 0, self.REST
            else:
                self._go(cursor.IDLE if self.m_step == 1 else cursor.LEAVING,
                         sounds)

    def _get(self, sounds):
        """The only skill there is chooses itself (0x367220)."""
        cursor = self.m_cursor
        if self.m_step == 0:
            self.m_wait = 0
            self._go(cursor.ARRIVING, sounds)
        elif self.m_step == 2:
            self.m_wait += 1
            if self.m_wait > 60:
                sounds.append(CONFIRM)
                self._go(cursor.CHOOSING, sounds)
        elif not cursor.busy():
            if self.m_step == 4:
                self.m_step, self.m_mode = 0, self.REST
            else:
                self._go(cursor.STILL if self.m_step == 1 else cursor.LEAVING,
                         sounds)

    def _part(self, out, texture, x, y, z, left, top, width, height,
              color=WHITE, scale=(1.0, 1.0)):
        out.append(sprite(texture, x, y, z,
                          (left, top, left + width, top + height), color,
                          scale))

    def draw(self, out, _fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        left, x, y, z = 256 * self.m_player, self.m_x, self.Y, self.m_z - 1.0
        self._part(out, 'custom45', x, y, z + 0.9, left, 0, 256, 440)
        for top in (13, 383):
            self._part(out, 'custom45', x, y + top, z + 0.98, left, top, 256,
                       49, (1.0, 1.0, 1.0, 0.03))
        self._part(out, 'custom40', x + 195.0, y + 41.0, 5.0, 154, 125, 54, 43)
        self._part(out, 'custom40', x + 195.0, y + 361.0, 5.0, 154, 168, 54,
                   43)
        if self.m_mode == self.CHOOSE:
            self._part(out, 'custom45', x + 37.0, y + 388.0, 5.0, 0, 440, 177,
                       35)
        if self.m_state != self.OPEN:
            return
        y = self.m_scroll + 25.0
        for branches, skills in self.m_tree.m_rows:
            for branch in branches:
                y += self._branch(out, branch, self.LEFT, y)
            y += self._skills(out, branches, skills, x + 10.0, y)

    def _seen(self, y):
        return self.Y + 13.0 < y < self.Y + 383.0

    def _branch(self, out, branch, x, y):
        """Lines between two rows; returns their height (0x368430)."""
        kind, flags = branch
        if flags & MARKED and self._seen(y):
            self._mark(out, x - 6.0 + 38.0 * (
                -1 if flags & MARK_LEFT else
                1 if flags & MARK_RIGHT else 0), y)
        height, pieces = BRANCHES.get(kind, (0, ()))
        for across, down, left, top, width, tall, mask in pieces:
            if self._seen(y + down):
                self._part(out, 'custom25', x + across, y + down, 0.94, left,
                           top, 4, 4, YELLOW if flags & mask else WHITE,
                           (float(width), float(tall)))
        return height

    def _mark(self, out, x, y):
        """The arrows that breathe above a choice (0x36DE00)."""
        age = float(self.m_pulse)
        scale = 1.0 + 0.015 * age
        for shift, down, size, rect in (
                (98.0 - 0.1 * age, 0.0, 1.0, (240, 118, 253, 130)),
                (88.5 - 5.5 * scale, 6.0 - 5.5 * scale, scale,
                 (229, 118, 240, 129)),
                (65.0 + 0.1 * age, 0.0, 1.0, (253, 118, 240, 130))):
            out.append(sprite('custom25', x + 35.0 + shift, y + down, 0.94,
                              rect, YELLOW, (size, size)))

    def _skills(self, out, branches, skills, x, y):
        """The skills of a row; returns their height (0x367EE0)."""
        last = next((kind for kind, _flags in reversed(branches)
                     if kind != NONE), NONE)
        columns = self.COLUMNS[0 if last < 3 else 1 if last < 7 else 2]
        for column, (kind, number, _level, flags) in zip(columns, skills):
            if kind == TITLE:
                if self._seen(y):
                    self._part(out, 'custom25', x + 76.0, y, 0.94, 152, 177,
                               82, 16, (1.0, 1.0, 0.0, 1.0))
                return 16.0
            if not kind or column is None:
                continue
            if flags & 6 and flags & CHOICE:
                at = x + 35.0 + column + 24.0, y + 23.0
                self.m_cursor.m_position = *at, self.m_cursor.m_position[2]
                if self._seen(y - 3.0):
                    self.m_cursor.draw(out)
            texture, (left, top) = (
                self.picture(kind, number) if flags & 6
                else ('custom32', (0, 0)))          # not known yet
            color = (YELLOW if flags & LIT else WHITE if flags & SHOWN
                     else GREY)
            if self._seen(y):
                for depth, shade in ((0.93, color), (0.931, YELLOW))[
                        :1 + bool(flags & CHOICE)]:
                    self._part(out, texture, x + 35.0 + column, y, depth,
                               2 * left, 2 * top, 48, 48, shade)
        return 48.0

    def picture(self, kind, number):
        icons, texture = {
            OWN: (OWN_ICONS[self.m_tree.m_fighter], 'custom33'),
            SECOND: (SECOND_ICONS, 'custom32'),
            THIRD: (THIRD_ICONS, 'custom32'),
            OTHER: (OTHER_ICONS, 'custom33')}[kind]
        return texture, icons[number]
