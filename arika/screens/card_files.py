"""The two slots with memory card files in them.

`c_card_files` is `c_memory_cards` with cards of PCSX2 (`Mcd001.ps2`, a file or
a folder) in place of the made-up ones, in one slot or both. Such a card is read again before each
step, since somebody else may have changed it, and written at once when the
game writes. A save of another version is taken as well, and keeps its name.
"""
from pathlib import Path

from arika.formats.memory_card import HEAD, c_card_image, open_card
from arika.screens.native_memory_card import (
    DAMAGED, FAILED, OK, SAVE_KB, c_memory_cards)
from arika.screens.save_data import (
    CARDS, c_damaged, files_of, is_save, own_folder, save_of)


def saves_on(card):
    """The folders with a save of any version, that of this one first."""
    own = own_folder()
    return sorted((name for name in card.folders() if name == own or (
        is_save(name, card.names(name)))), key=lambda name: name != own)


class c_card_files(c_memory_cards):
    """`m_icon` is the picture of a new save, `icon/memo.ico`."""

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_paths, self.m_icon = [None, None], None
        self.m_chosen = [None, None]        # which of several saves

    def put(self, slot, path):
        """Use a file from now on, or a made-up card again with None."""
        if path is not None:
            path = Path(path)
            path = path.parent if path.name == HEAD else path
            open_card(path)                         # it has to be one
        self.m_paths[slot], self.m_chosen[slot] = path, None
        self.m_conditions[slot], self.m_saves[slot] = 'empty', None
        self.m_known.discard(slot)
        self.m_running = {key: frames for key, frames in (
            self.m_running.items()) if key[1] != slot}
        self._look(slot)

    def make(self, slot, path):
        """An empty card in a new file, and that in the slot."""
        with open(path, 'xb') as file:              # never over another one
            file.write(c_card_image.new().m_raw)
        self.put(slot, path)

    def _card(self, slot):
        if not self.m_paths[slot].exists():
            raise FileNotFoundError(self.m_paths[slot])
        return open_card(self.m_paths[slot])

    def saves(self, slot):
        """The names of the saves on a card, and the one that is used."""
        try:
            names = [] if self.m_paths[slot] is None else saves_on(
                self._card(slot))
        except (OSError, ValueError):
            names = []
        chosen = self.m_chosen[slot]
        return names, chosen if chosen in names else next(iter(names), None)

    def choose(self, slot, name):
        """Use this save from now on, where there are several."""
        self.m_chosen[slot] = name
        self.m_known.discard(slot)

    def _look(self, slot):
        """What is in the slot now."""
        if self.m_paths[slot] is None:
            return
        try:
            card = self._card(slot)
            if not card.m_formatted:
                now = 'unformatted'
            elif saves_on(card):
                now = 'save'
            else:
                now = 'full' if card.free_kb() < SAVE_KB else 'empty'
        except OSError:
            now = 'none'
        except ValueError:
            now = 'damaged'
        self.m_conditions[slot] = now

    def present(self, slot):
        answer = super().present(slot)
        if answer is None or self.m_paths[slot] is None:
            return answer
        return self.m_paths[slot].exists()

    def check(self, slot):
        answer = super().check(slot)
        if answer is None or self.m_paths[slot] is None:
            return answer
        self._look(slot)
        self.m_running['check', slot] = self.m_waits['check']
        return super().check(slot)                  # with what is there now

    def _write(self, name, slot, data, condition):
        before = self.m_conditions[slot], self.m_saves[slot]
        answer = super()._write(name, slot, data, condition)
        if answer != OK or self.m_paths[slot] is None:
            return answer
        try:
            card = self._card(slot)
            if name == 'format':
                card.format()
            else:
                folder = self.saves(slot)[1] or own_folder()
                card.write(folder, self._files(name, slot, data, folder))
            card.save(self.m_paths[slot])
        except (OSError, ValueError):
            self.m_conditions[slot], self.m_saves[slot] = before
            return FAILED
        return OK

    def _files(self, name, slot, data, folder):
        """A new save is written whole; later the second slot only gets its
        cards, as the settings belong to the first (0x32F980)."""
        if name == 'create':
            files = files_of(data, self.m_icon or b'', folder)
            return files if self.m_icon else {
                key: value for key, value in files.items()
                if key != 'view.ico'}
        files = files_of(data, folder=folder)
        return {key: files[key] for key in CARDS} if slot else files

    def load(self, slot):
        answer = super().load(slot)
        if answer != OK or self.m_paths[slot] is None:
            return answer
        try:
            card = self._card(slot)
            folder = self.saves(slot)[1] or own_folder()
            self.m_saves[slot] = save_of(card.read(folder) or {}, folder)
        except OSError:
            return FAILED
        except (c_damaged, ValueError):
            return DAMAGED
        return OK
