"""Loading from and saving to the memory cards (EU beta).

Three dialogs of the original, frame by frame: loading (0x404660), saving to
one card (0x411040 and 0x412090) and saving after cards were changed
(0x403350). Each owns a message window; `step` returns the sounds and `done`
says when the dialog is over.

`c_memory_cards` stands in for the two cards and the library that reads them.
How long the console takes is not known, so the waits are made up.
"""
import copy

from arika.screens.native_cards import c_message_window
from arika.screens.native_memory_card_data import MESSAGES

SAVE_KB = 110                                       # 0x32FF80
OK, NO_CARD, UNFORMATTED, DAMAGED, FULL, FAILED = 1, 0, 2, 4, 5, 6
CONDITIONS = ('save', 'empty', 'full', 'unformatted', 'damaged', 'none')
CHOICE, TIMED, CONFIRMED, STILL = (
    c_message_window.CHOICE, c_message_window.TIMED,
    c_message_window.CONFIRMED, c_message_window.STILL)


class c_memory_cards:
    """Two memory cards in memory. Nothing is ever written to a real one.

    Every question returns None until its answer is there, as the original's
    library does. `m_faults` names operations that go wrong: 'check', 'create',
    'overwrite', 'load' and 'format'.
    """

    WAITS = {'present': 2, 'check': 20, 'create': 90, 'overwrite': 60,
             'load': 60, 'format': 90}

    def __init__(self, conditions=('empty', 'empty'), saves=(None, None),
                 waits=None):
        self.m_conditions, self.m_saves = list(conditions), list(saves)
        self.m_waits = dict(waits or self.WAITS)
        self.m_faults = set()
        self.m_running = {}
        self.m_auto_save = False                    # 0x4FD940, bit 0
        self.m_known = set()                        # 0x4FD944: written before

    def _ready(self, name, slot):
        """Count an operation's frames; true when its answer is there."""
        waited = self.m_running.get((name, slot), 0) + 1
        self.m_running[name, slot] = waited
        if waited <= self.m_waits[name]:
            return False
        del self.m_running[name, slot]
        return True

    def present(self, slot):
        if self._ready('present', slot):
            return self.m_conditions[slot] != 'none'
        return None

    def check(self, slot):
        """(result, whether there is a save), 0x330390."""
        if not self._ready('check', slot):
            return None
        if 'check' in self.m_faults:
            return FAILED, False
        condition = self.m_conditions[slot]
        return {'save': OK, 'empty': OK, 'full': FULL, 'damaged': DAMAGED,
                'unformatted': UNFORMATTED, 'none': NO_CARD}[
                    condition], condition == 'save'

    def _write(self, name, slot, data, condition):
        if not self._ready(name, slot):
            return None
        if self.m_conditions[slot] == 'none':
            return NO_CARD
        if name in self.m_faults:
            return FAILED
        self.m_conditions[slot] = condition
        self.m_saves[slot] = copy.deepcopy(data)
        return OK

    def create(self, slot, data):
        return self._write('create', slot, data, 'save')

    def overwrite(self, slot, data):
        return self._write('overwrite', slot, data, 'save')

    def format(self, slot):
        return self._write('format', slot, None, 'empty')

    def load(self, slot):
        """0x330910; the save itself is then in `m_saves`."""
        if not self._ready('load', slot):
            return None
        if self.m_conditions[slot] == 'none':
            return NO_CARD
        return DAMAGED if 'load' in self.m_faults else OK


class c_dialog:
    """What the three dialogs share: the window and the pictures of a card."""

    def __init__(self, cards, player=0):
        self.m_cards, self.m_player = cards, player
        self.m_window = c_message_window(player)
        self.m_window.m_icon_y = 405.0  # where 0x345EB0 puts it
        self.m_over = False

    def done(self):
        return self.m_over

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        if self.m_over:
            return ()
        sounds = self.m_window.update(frozenset(pressed))
        self.m_over = bool(self._run())
        return tuple(sounds)

    def draw(self, out):
        self.m_window.draw(out)

    def _show(self, message, mode, choices=(), choice=0, default=0, values=(),
              opened=True):
        self.m_window.show(MESSAGES[message], mode, choices, choice, default,
                           values)
        if opened:
            self.m_window.open()

    def _busy(self):
        return self.m_window.busy()

    def _refused(self):
        return self.m_window.m_choice != 0


class c_load_dialog(c_dialog):
    """0x404540: choose a card and read its save.

    `closed` holds the slots that this screen does not load from. Afterwards
    `m_loaded` says whether a save was read and `m_slot` from where.
    """

    (FIRST, FIRST_AGAIN, SECOND, CHOOSE, WAIT, CARD_THERE, WARN, NONE_THERE,
     SURE, READ, AGAIN, CLOSE, NO_CARDS) = range(13)

    def __init__(self, cards, player=0, closed=()):
        super().__init__(cards, player)
        self.m_closed = frozenset(closed)
        self.m_stage = self.m_part = self.m_sub = 0
        self.m_present = [False, False]
        self.m_slot = self.m_code = 0
        self.m_broken = self.m_stopped = self.m_loaded = False

    def _present(self, slot):
        """Whether the card is there; a missing one is no longer trusted."""
        present = self.m_cards.present(slot)
        if present is False:
            self.m_cards.m_known.discard(slot)
        return present

    def _run(self):
        return (self._first, self._first, self._second, self._second,
                self._wait, self._card_there, self._warn, self._none_there,
                self._sure, self._read, self._again, self._close,
                self._no_cards)[self.m_stage]()

    def _first(self):
        present = self._present(0)
        if present is not None:
            self.m_stopped = self.m_broken = False
            self.m_present[0] = present
            self.m_stage += 1

    def _second(self):
        present = self._present(1)
        if present is None:
            return
        self.m_present[1] = present
        if self.m_stage != self.CHOOSE:
            self.m_stage = self.CHOOSE
            return
        if not any(self.m_present) or (
                self.m_closed and
                not self.m_present[1 if 0 in self.m_closed else 0]):
            self.m_stage = self.NO_CARDS
            return
        self._show(225, CHOICE, (1, 2), 0, -1)
        self.m_window.m_disabled = self.m_closed
        self.m_stage = self.WAIT

    def _wait(self):
        if self._busy():
            return
        if self.m_window.m_cancelled:
            self.m_stage, self.m_stopped = self.CLOSE, True
        else:
            self.m_stage = self.CARD_THERE
            self.m_slot = self.m_window.m_choice

    def _card_there(self):
        if self._present(self.m_slot) is not None:
            self.m_stage = self.WARN

    def _warn(self):
        present = self._present(self.m_slot)
        if present is None:
            return
        self.m_present[self.m_slot] = present
        if present:
            self.m_broken = False
            self._show(228, CHOICE, (3, 4), 0, 1)
            self.m_stage = self.SURE
        else:
            self._show(233, CONFIRMED, values=(self.m_slot + 1,))
            self.m_stage = self.NONE_THERE

    def _none_there(self):
        if not self._busy():
            self.m_stage = self.AGAIN

    def _sure(self):
        if self._busy():
            return
        if self._refused():
            self.m_stage, self.m_stopped = self.AGAIN, True
        else:
            self.m_stage = self.READ

    def _read(self):
        """0x404BA0."""
        result = (self._ask_first, self._ask_card, self._check, self._load,
                  self._success, self._failure)[self.m_part]()
        if result is None:
            return False
        self.m_part = 0
        if result:
            self.m_loaded, self.m_stage = True, 0
            self.m_cards.m_known.add(self.m_slot)
            return True
        self.m_stage = self.AGAIN
        return False

    def _ask_first(self):
        if self.m_cards.present(0) is not None:
            self.m_part = 1

    def _ask_card(self):
        if self.m_cards.present(self.m_slot) is not None:
            self.m_part = 2

    def _check(self):
        """0x404D60."""
        if self.m_sub:
            if not self._busy():
                self.m_sub, self.m_part = 0, 5
            return
        answer = self.m_cards.check(self.m_slot)
        if answer is None:
            return
        self.m_code, exists = answer
        if self.m_code >= FAILED:
            self._show(231, CONFIRMED)
            self.m_sub = 1
        elif self.m_code == OK and exists:
            self._show(229, STILL, values=(self.m_slot + 1,))
            self.m_part = 3
        else:
            self.m_part = 5

    def _load(self):
        code = self.m_cards.load(self.m_slot)
        if code is None:
            return
        self.m_code = code
        self.m_broken = code != OK
        self.m_part = 5 if self.m_broken else 4

    def _success(self):
        """0x404F00."""
        if self.m_sub == 0:
            self._show(232, CONFIRMED)
            self.m_sub = 1
        elif self.m_sub == 1:
            if not self._busy():
                self.m_window.close()
                self.m_sub = 2
        elif self.m_window.is_closed():
            self.m_sub = 0
            return True
        return None

    def _failure(self):
        """0x404FC0: that it failed, then why."""
        if self.m_sub == 0:
            if self.m_broken:
                self._show(231, CONFIRMED)
            self.m_sub = 1 if self.m_broken else 2
        elif self.m_sub == 1:
            if not self._busy():
                self.m_sub = 2
        elif self.m_sub == 2:
            if self.m_code < FAILED:
                self._show({0: 233, 3: 233, DAMAGED: 230}.get(
                    self.m_code, 227), CONFIRMED, values=(self.m_slot + 1,))
            self.m_sub = 3
        elif self.m_sub == 3:
            if not self._busy():
                self.m_window.close()
                self.m_sub = 4
        elif self.m_window.is_closed():
            self.m_sub = 0
            return False
        return None

    def _again(self):
        """0x4052D0."""
        if self.m_sub == 0:
            self._show(235, CHOICE, (1, 2), 0, 1)
            self.m_sub = 1
        elif not self._busy():
            self.m_sub = 0
            self.m_stage = self.CLOSE if self._refused() else 0

    def _close(self):
        if self.m_sub == 0:
            self.m_window.close()
            self.m_sub = 1
        elif self.m_window.is_closed():
            self.m_sub = self.m_stage = 0
            if not self.m_stopped:
                self.m_cards.m_known.discard(self.m_slot)
            return True
        return False

    def _no_cards(self):
        """0x405190."""
        if self.m_sub == 0:
            if self.m_cards.present(0) is None:
                return False
            if self.m_closed:
                self._show(233, CONFIRMED,
                           values=(2 if 0 in self.m_closed else 1,))
            else:
                self._show(226, CONFIRMED)
            self.m_sub = 1
        elif self.m_sub == 1:
            if not self._busy():
                self.m_window.close()
                self.m_sub = 2
        elif self.m_window.is_closed():
            self.m_sub = self.m_stage = 0
            return True
        return False


class _c_writer(c_dialog):
    """The steps that both ways of saving share."""

    def __init__(self, cards, data, player=0):
        super().__init__(cards, player)
        self.m_data = data              # one save for each slot
        self.m_slot = self.m_code = 0
        self.m_stage = self.m_part = self.m_sub = 0

    def _absent(self):
        """Whether the card was pulled out while a question is open."""
        return self.m_cards.present(self.m_slot) is False

    def _write(self, name):
        code = getattr(self.m_cards, name)(
            self.m_slot, *(() if name == 'format' else (
                self.m_data[self.m_slot],)))
        if code is not None:
            self.m_code = code
        return code

    def _slot_value(self):
        return (self.m_slot + 1,)


class c_save_dialog(_c_writer):
    """Save to one card, chosen here (0x411040) or before (0x412090)."""

    CHOOSE, WAIT, SAVE, CLOSE = range(4)
    (START, PRESENT, CHECK, FORMAT, CREATE, OVERWRITE, SUCCESS,
     GIVE_UP) = range(8)

    def __init__(self, cards, data, player=0, slot=None):
        super().__init__(cards, data, player)
        self.m_choosing = slot is None
        self.m_slot = slot or 0
        self.m_first = self.CHOOSE if self.m_choosing else self.SAVE
        self.m_step = self.m_first

    def _run(self):
        if self.m_step == self.CHOOSE:
            self._show(223, CHOICE, (1, 2), 0, -1)
            self.m_step = self.WAIT
        elif self.m_step == self.WAIT:
            if not self._busy():
                if self.m_window.m_cancelled:
                    self.m_window.close()
                    self.m_step = self.CLOSE
                else:
                    self.m_slot = self.m_window.m_choice
                    self.m_step = self.SAVE
        elif self.m_step == self.SAVE:
            if self._save():
                self.m_window.close()
                self.m_step = self.CLOSE
        else:
            return self.m_window.is_closed()
        return False

    def _save(self):
        """0x4111A0."""
        if self.m_stage in (self.START, self.PRESENT):
            if self.m_stage == self.START:
                self.m_part = self.m_sub = 0
                self.m_stage = self.PRESENT
            present = self.m_cards.present(self.m_slot)
            if present is not None:
                if not present:
                    self.m_cards.m_known.discard(self.m_slot)
                self.m_stage = self.CHECK
        elif self.m_stage == self.CHECK:
            if self._check():
                self.m_stage = self.GIVE_UP
        elif self.m_stage in (self.FORMAT, self.CREATE, self.OVERWRITE):
            result = self._ask_and_write()
            if result is not None:
                self.m_stage = (self.GIVE_UP if not result else
                                self.CREATE if self.m_stage == self.FORMAT
                                else self.SUCCESS)
        elif self.m_stage == self.SUCCESS:
            if self.m_part == 0:
                self._show(222, CONFIRMED)
                self.m_part = 1
            elif not self._busy():
                self.m_part = self.m_stage = 0
                self.m_cards.m_known.add(self.m_slot)
                return True
        else:
            return self._give_up()
        return False

    def _check(self):
        """0x4113B0; true after an error."""
        if self.m_part == 0:
            answer = self.m_cards.check(self.m_slot)
            if answer is None:
                return False
            self.m_code, exists = answer
            if self.m_code >= FAILED:
                self._show(219, CONFIRMED)
                self.m_part = 2
            elif self.m_code == OK:
                self.m_stage = self.OVERWRITE if exists else self.CREATE
            elif self.m_code == UNFORMATTED:
                self.m_stage = self.FORMAT
            else:
                self.m_part = 1
            return False
        if self._explained() if self.m_part == 1 else not self._busy():
            self.m_part = 0
            return True
        return False

    # Question, its lines, what is shown meanwhile, the operation.
    WRITING = {FORMAT: (215, (3, 4), 216, 'format', 217),
               CREATE: (213, (2, 3), 218, 'create', 219),
               OVERWRITE: (212, (3, 4), 218, 'overwrite', 219)}

    def _ask_and_write(self):
        """0x411550, 0x4117E0 and 0x411A40; true, false or None."""
        question, lines, meanwhile, name, failure = self.WRITING[self.m_stage]
        late = self.m_stage == self.OVERWRITE   # takes one frame more here
        part = self.m_part
        if part == 'asked':
            if self._absent():
                self.m_code, self.m_part = NO_CARD, 'explain'
            elif not self._busy():
                if self._refused():
                    self.m_part = 0
                    return False
                self.m_part = 'agreed'
                if not late:
                    self._show(meanwhile, STILL, values=self._slot_value())
                    self.m_part = 'present'
        elif part == 0:
            self._show(question, CHOICE, lines, 1, 1, self._slot_value())
            self.m_part = 'asked'
        elif part == 'agreed':
            self._show(meanwhile, STILL, values=self._slot_value())
            self.m_part = 'present'
        elif part == 'present':
            if self.m_cards.present(self.m_slot) is not None:
                self.m_part = 'write'
        elif part == 'write':
            code = self._write(name)
            if code == OK and name == 'format':
                self._show(237, CONFIRMED)
                self.m_part = 'formatted'
            elif code == OK:
                self.m_part = 0
                return True
            elif code is not None:
                self._show(failure, CONFIRMED)
                self.m_part = 'failed'
        elif part == 'failed':
            if not self._busy():
                self.m_part = 'explain'
        elif part == 'explain':
            if self._explained():
                self.m_part = 0
                return False
        elif not self._busy():
            self.m_part = 0
            return True
        return None

    def _explained(self):
        """Say what is wrong with the card (0x411D50); true when read."""
        if self.m_sub == 0:
            if self.m_code == DAMAGED:
                self._show(224, CONFIRMED, values=self._slot_value())
            elif self.m_code == FULL:
                self._show(214, CONFIRMED,
                           values=(self.m_slot + 1, SAVE_KB))
            elif self.m_code in (0, 2, 3):
                self._show(211, CONFIRMED, values=self._slot_value())
            self.m_sub = 1
        elif not self._busy():
            self.m_sub = 0
            return True
        return False

    def _give_up(self):
        """0x411EB0: end without saving, or start again."""
        if self.m_part == 0:
            self._show(220, CHOICE, (4, 5), 1, 1, (SAVE_KB, self.m_slot + 1))
            self.m_part = 1
        elif not self._busy():
            self.m_part = self.m_stage = 0
            if not self._refused():
                return True
            self.m_step = self.m_first
        return False


class c_save_all_dialog(_c_writer):
    """0x4031E0: save every card that changed, when Auto-Save is on.

    `changed` holds the slots. `quiet` leaves out what goes without saying.
    """

    FIRST, SECOND, CLOSE = range(3)
    (START, PRESENT, CHECK, FORMAT, CREATE, OVERWRITE, SUCCESS, GIVE_UP,
     EXPLAIN) = range(9)

    def __init__(self, cards, data, player=0, changed=(0,), quiet=False):
        super().__init__(cards, data, player)
        self.m_slots = [slot if slot in changed else None for slot in (0, 1)]
        self.m_talks = not quiet
        self.m_step = self.FIRST
        self.m_missing = [False, False]

    def _run(self):
        if self.m_step == self.CLOSE:
            return self.m_window.is_closed()
        slot = self.m_slots[self.m_step]
        if slot is not None:
            self.m_slot = slot
        if slot is None or self._save():
            if self.m_step == self.SECOND:
                self.m_window.close()
            self.m_step += 1
        return False

    def _save(self):
        """0x4034A0."""
        if self.m_stage in (self.START, self.PRESENT):
            if self.m_stage == self.START:
                self.m_part = 0
                if not self.m_cards.m_auto_save:
                    return True
                self.m_stage = self.PRESENT
            present = self.m_cards.present(self.m_slot)
            if present is not None:
                if not present:
                    self.m_code, self.m_missing[self.m_slot] = NO_CARD, True
                    self.m_cards.m_known.discard(self.m_slot)
                self.m_stage = self.CHECK
        elif self.m_stage == self.CHECK:
            self._check()
        elif self.m_stage == self.FORMAT:
            if self._format():
                self.m_part = 0
                self.m_stage = (self.CREATE if self.m_code == OK
                                else self.GIVE_UP)
        elif self.m_stage in (self.CREATE, self.OVERWRITE):
            result = (self._create if self.m_stage == self.CREATE
                      else self._overwrite)()
            if result is not None:
                self.m_part = 0
                self.m_stage = (self.GIVE_UP if not result else self.SUCCESS
                                if self.m_code == OK else self.EXPLAIN)
                if self.m_stage == self.SUCCESS:
                    self.m_cards.m_known.add(self.m_slot)
        elif self.m_stage == self.SUCCESS:
            if self.m_part == 0:
                if self.m_talks:
                    self._show(222, TIMED)
                self.m_part = 1
            elif not self._busy():
                self.m_part = self.m_stage = 0
                return True
        elif self.m_stage == self.EXPLAIN:
            self._explain()
        else:
            return self._give_up()
        return False

    def _check(self):
        """0x403770."""
        if self.m_part:
            if not self._busy():
                self.m_part, self.m_code = 0, FAILED
                self.m_stage = self.EXPLAIN
            return
        answer = self.m_cards.check(self.m_slot)
        if answer is None:
            return
        self.m_code, exists = answer
        if self.m_code == OK and exists:
            self.m_stage = self.OVERWRITE
            return
        self.m_talks = True
        if self.m_code >= FAILED:
            self._show(219, CONFIRMED)
            self.m_part = 1
        else:
            self.m_stage = {OK: self.CREATE, UNFORMATTED: self.FORMAT}.get(
                self.m_code, self.EXPLAIN)

    def _asked(self, gone):
        """Wait for an answer: true, false, None, or `gone` with the card."""
        if self._absent():
            return gone
        return None if self._busy() else not self._refused()

    def _format(self):
        """0x403950; `m_code` tells how it went."""
        part = self.m_part
        if part == 0:
            self._show(215, CHOICE, (3, 4), 1, 1, self._slot_value())
            self.m_part = 1
        elif part == 1:
            answer = self._asked('gone')
            if answer == 'gone':
                self._no_card()
            elif answer is not None:
                if not answer:
                    return True
                self._show(216, STILL, values=self._slot_value(),
                           opened=False)
                self.m_part = 2
        elif part == 2:
            if self.m_cards.present(self.m_slot) is not None:
                self.m_part = 3
        elif part == 3:
            code = self._write('format')
            if code is not None:
                self._show(237 if code == OK else 217, CONFIRMED,
                           opened=code == OK)
                self.m_part = 6 if code == OK else 4
        elif not self._busy():
            if part == 4 and self.m_code == NO_CARD:
                self._no_card()
            else:
                return True
        return False

    def _no_card(self):
        self.m_code, self.m_part = NO_CARD, 5
        self._show(211, CONFIRMED, values=self._slot_value(), opened=False)

    def _create(self):
        """0x403C20."""
        if self.m_part == 0:
            self._show(213, CHOICE, (2, 3), 1, 1, self._slot_value())
            self.m_part = 1
        elif self.m_part == 1:
            answer = self._asked('gone')
            if answer == 'gone':
                self.m_code = NO_CARD
                return True
            if answer is not None:
                if not answer:
                    return False
                self._show(218, STILL, values=self._slot_value(),
                           opened=False)
                self.m_part = 2
        elif self.m_part == 2:
            if self.m_cards.present(self.m_slot) is not None:
                self.m_part = 3
        elif self.m_part == 3:
            code = self._write('create')
            if code == OK:
                return True
            if code is not None:
                self._show(219, CONFIRMED, opened=False)
                self.m_part = 4
        elif not self._busy():
            return True
        return None

    def _overwrite(self):
        """0x403E40; a card that was written before needs no question."""
        part, cards = self.m_part, self.m_cards
        if part == 0:
            if (not self.m_missing[self.m_slot] and
                    self.m_slot in cards.m_known):
                self.m_part = 3
                return None
            self.m_talks = True
            self._show(212, CHOICE, (3, 4), 1, 1, self._slot_value())
            cards.m_known.discard(self.m_slot)
            self.m_part = 1
        elif part in (1, 2):
            present = cards.present(self.m_slot)
            if present is None:
                return None
            if not present:
                self.m_code = NO_CARD
                return True
            if part == 1:
                self.m_part = 2
            elif not self._busy():
                if self._refused():
                    return False
                self.m_part = 3
        elif part == 3:
            if self.m_talks:
                self._show(218, STILL, values=self._slot_value())
            self.m_part = 4
        elif part == 4:
            if cards.present(self.m_slot) is not None:
                self.m_part = 5
        elif part == 5:
            code = self._write('overwrite')
            if code == OK:
                return True
            if code is not None:
                self._show(219, CONFIRMED)
                self.m_talks, self.m_part = True, 6
        elif not self._busy():
            return True
        return None

    def _explain(self):
        """0x4041E0."""
        if self.m_part == 0:
            if self.m_code < FAILED:
                message = {DAMAGED: 224, FULL: 214}.get(self.m_code, 211)
                self._show(message, CONFIRMED, values=self._slot_value() + (
                    (SAVE_KB,) if message == 214 else ()), opened=False)
            self.m_window.open()
            self.m_part = 1
        elif not self._busy():
            self.m_part, self.m_stage = 0, self.GIVE_UP
            self.m_cards.m_known.discard(self.m_slot)

    def _give_up(self):
        """0x404320: start again, or end and perhaps turn Auto-Save off."""
        if self.m_part == 0:
            self._show(220, CHOICE, (4, 5), 1, 1, (SAVE_KB, self.m_slot + 1),
                       opened=False)
            self.m_part = 1
        elif not self._busy():
            if self.m_part == 2:
                self.m_cards.m_auto_save = self._refused()
                self.m_part = self.m_stage = 0
                return True
            if self._refused():
                self.m_part = self.m_stage = 0
                self.m_step = self.FIRST
            else:
                self._show(221, CHOICE, (2, 3), 0, 1, opened=False)
                self.m_part = 2
        return False
