"""The commands of special moves, read as by the EU-beta ELF (0x2D22E0).

A command is a row of directions and the buttons that end it. Every direction
has to be exactly the one held, and there are some frames for each. Nothing
says when one goes wrong: the time runs out and it starts over.
"""
AHEAD, BACK, DOWN = 8, 4, 2
LIGHT, HEAVY = 0x40, 0x100
BLOWS, ALL = 0x3C0, 0xF
# Kinds of commands.
PLAIN, EARLY, CIRCLE = 0, 1, 3
# How they are read (the second number of a command).
TOGETHER, SLOWLY, FACING, UPRIGHT, NEWLY = 1, 2, 4, 8, 16
LONGER = 0x20                           # five frames more for a direction
FRAMES, SLOW_FRAMES, MORE = 9, 15, 5
AROUND = 1, 8, 2, 4                     # up, ahead, down, back


class c_pad:
    """What a fighter's buttons were in the last three frames."""

    def __init__(self):
        self.m_raw = 0, 0
        self.m_views = {way: (0, 0, 0) for way in (
            0, FACING, UPRIGHT, FACING | UPRIGHT)}

    def step(self, buttons, plain, facing, upright, both):
        """0x1D86A0: the buttons, and as four views see them."""
        self.m_raw = buttons, self.m_raw[0]
        for way, seen in ((0, plain), (FACING, facing), (UPRIGHT, upright),
                          (FACING | UPRIGHT, both)):
            self.m_views[way] = seen, *self.m_views[way][:2]

    def held(self, flags):
        """0x2D3B00"""
        return self.m_views[flags & (FACING | UPRIGHT)][0] & ALL

    def ended(self, flags, wanted):
        """0x2D39E0: the buttons that end a command, or 0."""
        now, before, older = self.m_views[0]
        if flags & NEWLY:                           # else also let go
            new = late = now & ~before
        else:
            new, late = now ^ before, before ^ older
        if flags & TOGETHER:
            both = new | late
            return both & wanted if both & BLOWS == wanted else 0
        return new & wanted


def strength(buttons):
    """0x2D22B0: light, or how heavy."""
    return 3 if buttons & 0x200 else 2 if buttons & 0x280 else int(
        bool(buttons & LIGHT))


class c_command:
    """`row` is the kind, how to read it, the directions and the buttons."""

    def __init__(self, row):
        self.m_kind, self.m_flags, *self.m_steps = row
        self.m_window = SLOW_FRAMES if self.m_flags & SLOWLY else FRAMES
        self.m_time, self.m_strength, self.m_buttons = 0, 0, 0
        self.m_corner, self.m_way = 0, 0
        self.reset()

    def reset(self):
        """0x2D2180"""
        self.m_at, self.m_wanted = 0, self.m_steps[0]

    @property
    def m_left(self):
        return len(self.m_steps) - 1 - self.m_at

    def _next(self):
        """0x2D2250"""
        self.m_time = self.m_window
        self.m_at += 1
        self.m_wanted = self.m_steps[self.m_at]
        if self.m_wanted & LONGER:
            self.m_wanted &= ~LONGER
            self.m_time += MORE

    def _held(self, pad):
        """Is the direction there that is wanted now?"""
        if self.m_kind != CIRCLE:
            return pad.held(self.m_flags) == self.m_wanted
        new = pad.m_raw[0] & ~pad.m_raw[1]
        if not self.m_at:                           # 0x2D2E40
            if pad.m_raw[0] & ALL not in AROUND:
                return False
            self.m_corner = AROUND.index(pad.m_raw[0] & ALL)
            return True
        if self.m_at == 1:                          # 0x2D2ED0: which way?
            for way in (1, -1):
                if new & AROUND[self.m_corner + way & 3]:
                    self.m_way = way
                    self.m_corner = self.m_corner + 2 * way & 3
                    return True
            return False
        if not new & AROUND[self.m_corner]:         # 0x2D2FA0
            return False
        self.m_corner = self.m_corner + self.m_way & 3
        return True

    def _end(self, pad):
        buttons = pad.ended(self.m_flags, self.m_wanted)
        if buttons:
            self.m_strength = strength(buttons)
        return buttons

    def step(self, pad):
        """The buttons in the frame in which it is complete, else 0."""
        if not self.m_time:
            self.reset()
        buttons = self._read(pad)
        if self.m_time:
            self.m_time -= 1
        else:               # over: this frame may also begin the next one,
            self.reset()                # but then it tells nobody of an end
            self.m_time = 255           # it is a byte that went below 0
            self._read(pad)
            self.m_time -= 1
        if buttons:
            self.m_buttons = buttons
        return buttons

    def _read(self, pad):
        return self._early(pad) if self.m_kind == EARLY else self._plain(pad)

    def _plain(self, pad):
        left = self.m_left
        if left and self._held(pad):
            self._next()
        return self._end(pad) if not left or (
            left == 1 and not self.m_left) else 0

    def _early(self, pad):
        """0x2D2680: the last direction may come after the button."""
        left = self.m_left
        if not left:
            return self._end(pad)
        if left > 2:
            if self._held(pad):
                self._next()
            return 0
        if left == 2:
            if not self._held(pad):
                return 0
            self._next()
        self.m_wanted = self.m_steps[self.m_at + 1]
        buttons = self._end(pad)
        if buttons:
            self.m_at += 1
            return buttons
        self.m_wanted = self.m_steps[self.m_at]
        if self._held(pad):
            self._next()
        return 0
