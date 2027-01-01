"""How a fighter is coloured: its body, and the line around it (0x1F1970).

Each of both has seven slots. A slot goes to its colour, stays there, and goes
back to that of the next slot in use, or to the plain one. The first slot
that is in use counts; one that blinks is plain in each second frame.
See `research/NATIVE_FIGHT_SKILLS.md`.
"""
IN, STAYS, ENDS, OUT = range(1, 5)
PLAIN, BLACK = (1.0, 1.0, 1.0, 1.0), (0.0, 0.0, 0.0, 1.0)   # 0x439FC0
SLOTS, FOR_EVER = 7, -1.0


class c_slot:
    def __init__(self, color, start, comes, stays, goes, blinks):
        self.m_color, self.m_age = tuple(color), 0.0
        self.m_comes, self.m_stays, self.m_goes = comes, stays, goes
        self.m_phase, self.m_blinks = IN if comes > 0 else STAYS, blinks
        self.m_step = self._towards(start, color, comes)

    @staticmethod
    def _towards(one, two, frames):
        return [(b - a) / (frames if frames > 0 else 1.0)
                for a, b in zip(one, two)]


class c_tint:
    def __init__(self, plain=PLAIN):
        self.m_plain, self.m_now, self.m_body = plain, plain, plain == PLAIN
        self.m_slots = [None] * SLOTS

    def begin(self, slot, color, comes=0.0, stays=FOR_EVER, goes=0.0,
              blinks=False):
        """0x1F2070"""
        self.m_slots[slot] = c_slot(
            color, self.m_now, comes, stays, goes, blinks)

    def end(self, slot=None):
        """0x1F1A10: one of them, or all."""
        for index in range(SLOTS) if slot is None else (slot,):
            self.m_slots[index] = None

    def step(self):
        """0x1F1DE0"""
        free, off = True, False
        for index, slot in enumerate(self.m_slots):
            if slot is None:
                continue
            may = free and not (off and (self.m_body or slot.m_blinks))
            counts = self._step(index, slot, may)
            if may:
                free, off = not counts, off or not counts
        if free:
            self.m_now = self.m_plain

    def _step(self, index, slot, free):
        """0x1F2340: whether it counts now, and does not blink."""
        if slot.m_phase == ENDS:
            self._leaves(slot)
        slot.m_age += 1
        if slot.m_phase == IN:
            if slot.m_age >= slot.m_comes:
                slot.m_phase, slot.m_age = STAYS, 0.0
                self.m_now = slot.m_color if free else self.m_now
            elif free:
                self.m_now = self._further(self.m_now, slot.m_step)
        elif slot.m_phase == STAYS:
            if slot.m_stays > 0:
                if slot.m_age >= slot.m_stays:
                    slot.m_phase = ENDS
            elif slot.m_age >= 2:
                slot.m_age -= 2
            if slot.m_blinks and int(slot.m_age) % 2 == 0:
                return False
            if free:
                self.m_now = slot.m_color
        elif slot.m_age >= slot.m_goes:
            if free:
                self.m_now = self._next(slot)
            self.m_slots[index] = None
        else:
            slot.m_color = self._further(slot.m_color, slot.m_step)
            if free:
                self.m_now = slot.m_color
        return True

    def _leaves(self, slot):
        """0x1F2A20"""
        slot.m_phase, slot.m_age = OUT, 0.0
        slot.m_step = slot._towards(
            slot.m_color, self._next(slot), slot.m_goes)

    def _next(self, slot):
        """0x1F2C40: that of the second slot in use."""
        used = [one for one in self.m_slots if one is not None]
        return used[1].m_color if len(used) > 1 else self.m_plain

    @staticmethod
    def _further(color, step):
        return tuple(a + b for a, b in zip(color, step))
