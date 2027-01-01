"""PlayStation 2 memory cards as files, such as `Mcd001.ps2` of PCSX2.

`c_card_image` reads and writes the folders on one. The card has pages of 512
bytes, each with 16 more for error correction that some files leave out; two
pages are a cluster, and a table says which cluster follows which.

    python -m arika.formats.memory_card list Mcd001.ps2
    python -m arika.formats.memory_card extract Mcd001.ps2 FOLDER target
    python -m arika.formats.memory_card copy Mcd001.ps2 FOLDER NEWNAME
"""
import argparse
import datetime
import os
from pathlib import Path
import shutil
import struct

MAGIC, VERSION = b'Sony PS2 Memory Card Format ', b'1.2.0.0'
PAGE, SPARE, CLUSTER, PER_BLOCK = 512, 16, 1024, 8
CLUSTERS, ENTRIES, ENTRY = 8192, 256, 512
LIST, FIRST_TABLE, DATA, DATA_ENDS = 8, 9, 41, 8135     # of a new card
USED, LAST, FREE = 0x80000000, 0xFFFFFFFF, 0x7FFFFFFF
FILE, FOLDER, EXISTS = 0x10, 0x20, 0x8000
NEW_FILE, NEW_FOLDER, NEW_PARENT = 0x8497, 0x8427, 0xA426
CONSOLE_TIME = datetime.timezone(datetime.timedelta(hours=9))
BACKUP = '.bak'


def _odd(value):
    return bin(value).count('1') & 1


ODD = bytes(_odd(value) for value in range(256))
COLUMNS = bytes(sum(ODD[value & mask] << place for place, mask in enumerate(
    (0x55, 0x33, 0x0F, 0x00, 0xAA, 0xCC, 0xF0))) for value in range(256))


def correction(page):
    """The 16 bytes behind a page: three for each 128 of its bytes."""
    out = bytearray()
    for start in range(0, PAGE, 128):
        column, ones, zeros = 0x77, 0x7F, 0x7F
        for place, value in enumerate(page[start:start + 128]):
            column ^= COLUMNS[value]
            if ODD[value]:
                ones ^= ~place & 0x7F
                zeros ^= place
        out += bytes((column, ones, zeros))
    return bytes(out).ljust(SPARE, b'\0')


def console_time(now=None):
    """The clock of the console, which counts in the time of Japan."""
    now = now or datetime.datetime.now(CONSOLE_TIME)
    return struct.pack('<6BH', 0, now.second, now.minute, now.hour, now.day,
                       now.month, now.year)


class c_entry:
    """One file or folder, 512 bytes."""

    def __init__(self, data):
        self.m_data = bytearray(data)

    @classmethod
    def new(cls, mode, name, length=0, first=0, parent=0):
        entry = cls(bytes(ENTRY))
        struct.pack_into('<H2xI8sII8s', entry.m_data, 0, mode, length,
                         console_time(), first, parent, console_time())
        entry.m_data[0x40:0x40 + len(name)] = name.encode('ascii')
        return entry

    def _word(offset, form='<I'):
        return property(
            lambda self: struct.unpack_from(form, self.m_data, offset)[0],
            lambda self, value: struct.pack_into(
                form, self.m_data, offset, value))

    m_mode, m_length, m_first = _word(0, '<H'), _word(4), _word(0x10)

    @property
    def m_name(self):
        return bytes(self.m_data[0x40:0x60]).split(b'\0')[0].decode(
            'ascii', 'replace')

    def changed(self):
        self.m_data[0x18:0x20] = console_time()


class c_card_image:
    """A memory card. `write` changes it in memory, and `save` the file."""

    def __init__(self, data):
        self.m_spare = len(data) % (PAGE + SPARE) == 0
        step = PAGE + SPARE * self.m_spare
        if not data or len(data) % step or len(data) // step % 2:
            raise ValueError('this is not the size of a memory card')
        self.m_raw, self.m_step = bytearray(data), step
        self._begin()

    def _begin(self):
        head = self._pages(0, 1)
        self.m_formatted = head.startswith(MAGIC)
        if not self.m_formatted:
            return
        size, pages = struct.unpack_from('<HH', head, 0x28)
        self.m_data, self.m_ends = struct.unpack_from('<II', head, 0x34)
        self.m_lists = struct.unpack_from('<32I', head, 0x50)
        if (size, size * pages) != (PAGE, CLUSTER):
            raise ValueError('a memory card of an unknown kind')
        self.m_root, = struct.unpack_from('<I', head, 0x3C)

    @classmethod
    def open(cls, path):
        return cls(Path(path).read_bytes())

    @classmethod
    def new(cls, spare=True):
        """An empty card of 8 MB."""
        card = cls(b'\xFF' * (2 * CLUSTERS * (PAGE + SPARE * spare)))
        card.format()
        return card

    def format(self):
        self.m_raw[:] = b'\xFF' * len(self.m_raw)
        head = bytearray(CLUSTER)
        struct.pack_into('<28s12sHHHHIIIIII', head, 0, MAGIC, VERSION, PAGE,
                         2, 16, 0xFF00, CLUSTERS, DATA, DATA_ENDS, 0,
                         CLUSTERS // PER_BLOCK - 1, CLUSTERS // PER_BLOCK - 2)
        struct.pack_into('<32I', head, 0x50, LIST, *(0,) * 31)
        struct.pack_into('<32I', head, 0xD0, *(LAST,) * 32)
        head[0x150:0x152] = 2, 0x2A | self.m_spare
        self._put(0, head)
        tables = CLUSTERS // ENTRIES
        self._put(LIST, struct.pack('<%dI' % ENTRIES, *(
            FIRST_TABLE + place if place < tables else LAST
            for place in range(ENTRIES))))
        for place in range(tables):
            self._put(FIRST_TABLE + place,
                      struct.pack('<I', FREE) * ENTRIES)
        self._begin()
        self._link(0, LAST)
        self._put(self.m_data, bytes(
            c_entry.new(NEW_FOLDER, '.', 2).m_data + (
                c_entry.new(NEW_PARENT, '..').m_data)))

    # -- pages and clusters -------------------------------------------------

    def _pages(self, first, count):
        return b''.join(
            bytes(self.m_raw[page * self.m_step:page * self.m_step + PAGE])
            for page in range(first, first + count))

    def _get(self, cluster):
        return self._pages(2 * cluster, 2)

    def _put(self, cluster, data):
        for index in range(2):
            page = bytes(data[index * PAGE:(index + 1) * PAGE]).ljust(
                PAGE, b'\0')
            at = (2 * cluster + index) * self.m_step
            self.m_raw[at:at + PAGE] = page
            if self.m_spare:
                self.m_raw[at + PAGE:at + PAGE + SPARE] = correction(page)

    def _place(self, cluster):
        """The cluster of the table that tells of this one, and where."""
        table, place = divmod(cluster, ENTRIES)
        which, index = divmod(table, ENTRIES)
        listed = struct.unpack_from(
            '<I', self._get(self.m_lists[which]), 4 * index)[0]
        return listed, 4 * place

    def _next(self, cluster):
        table, at = self._place(cluster)
        return struct.unpack_from('<I', self._get(table), at)[0]

    def _link(self, cluster, value):
        table, at = self._place(cluster)
        data = bytearray(self._get(table))
        struct.pack_into('<I', data, at, value)
        self._put(table, data)

    def _chain(self, first):
        out, cluster = [], first
        while cluster != LAST & FREE:
            if len(out) > self.m_ends or cluster >= self.m_ends:
                raise ValueError('the card has a broken chain')
            out.append(cluster)
            value = self._next(cluster)
            if not value & USED:
                raise ValueError('the card has a broken chain')
            cluster = value & FREE
        return out

    def _free(self):
        """Every cluster that nothing uses."""
        out = []
        for start in range(0, self.m_ends, ENTRIES):
            table, _at = self._place(start)
            out += [start + place for place, value in enumerate(
                struct.unpack('<%dI' % ENTRIES, self._get(table)))
                if not value & USED and start + place < self.m_ends]
        return out

    def free_kb(self):
        return len(self._free()) * CLUSTER // 1024

    # -- files --------------------------------------------------------------

    def _read(self, first, length):
        clusters = self._chain(first) if length else []
        return b''.join(self._get(self.m_data + one) for one in clusters)[
            :length]

    def _take(self, count):
        """So many clusters in a row of the table, linked to each other."""
        free = self._free()
        if len(free) < count:
            raise OSError('the memory card is full')
        for one, after in zip(free[:count], (*free[1:count], LAST & FREE)):
            self._link(one, after | USED)
        return free[:count]

    def _store(self, data, first=None):
        """Write a file, where it was if it still fits; its first cluster."""
        count = -(-len(data) // CLUSTER)
        clusters = [] if first is None else self._chain(first)
        if len(clusters) != count:
            taken = self._take(count)
            for one in clusters:
                self._link(one, FREE)
            clusters = taken
        for index, one in enumerate(clusters):
            self._put(self.m_data + one,
                      data[index * CLUSTER:(index + 1) * CLUSTER])
        return clusters[0] if clusters else LAST

    def _entries(self, first, count=None):
        """The entries of a folder that begins at this cluster."""
        if count is None:
            count = c_entry(self._get(self.m_data + first)[:ENTRY]).m_length
        data = self._read(first, count * ENTRY)
        return [c_entry(data[at:at + ENTRY])
                for at in range(0, len(data), ENTRY)]

    def _put_entry(self, first, index, entry):
        cluster = self.m_data + self._chain(first)[index // 2]
        data = bytearray(self._get(cluster))
        data[index % 2 * ENTRY:(index % 2 + 1) * ENTRY] = entry.m_data
        self._put(cluster, data)

    def _add_entry(self, first, entries, entry):
        """Returns where it is; the one above has to learn the new length."""
        index = next((place for place, one in enumerate(entries)
                      if not one.m_mode & EXISTS), len(entries))
        if index == len(entries):
            entries.append(entry)
            chain = self._chain(first)
            if index // 2 >= len(chain):
                more, = self._take(1)
                self._link(chain[-1], more | USED)
                self._put(self.m_data + more, b'')
        else:
            entries[index] = entry
        self._put_entry(first, index, entry)
        return index

    def folders(self):
        """The entry of each folder by its name."""
        if not self.m_formatted:
            return {}
        return {one.m_name: one for one in self._entries(self.m_root)[2:]
                if one.m_mode & EXISTS and one.m_mode & FOLDER}

    def names(self, folder):
        """Of the files in a folder."""
        entry = self.folders()[folder]
        return [one.m_name for one in self._entries(
            entry.m_first, entry.m_length)[2:]
                if one.m_mode & EXISTS and one.m_mode & FILE]

    def read(self, folder):
        """The files in it by their names, or None without the folder."""
        entry = self.folders().get(folder)
        if entry is None:
            return None
        return {one.m_name: self._read(one.m_first, one.m_length)
                for one in self._entries(entry.m_first, entry.m_length)[2:]
                if one.m_mode & EXISTS and one.m_mode & FILE}

    def needs_kb(self, files):
        """How much room a new folder with these takes."""
        return sum(-(-len(data) // CLUSTER) for data in files.values()) + (
            (len(files) + 3) // 2) + 1

    def write(self, folder, files):
        """Put files into a folder, which is made if it is not there."""
        root = self._entries(self.m_root)
        place = next((index for index, one in enumerate(root) if (
            index > 1 and one.m_mode & EXISTS and one.m_mode & FOLDER and (
                one.m_name == folder))), None)
        if place is None:
            if self.free_kb() < self.needs_kb(files):
                raise OSError('the memory card is full')
            first, = self._take(1)
            entry = c_entry.new(NEW_FOLDER, folder, 2, first)
            place = self._add_entry(self.m_root, root, entry)
            self._put(self.m_data + first, bytes(
                c_entry.new(NEW_FOLDER, '.', 0, self.m_root, place).m_data + (
                    c_entry.new(NEW_FOLDER, '..').m_data)))
            root[0].m_length = len(root)
            self._put_entry(self.m_root, 0, root[0])
        entry = root[place]
        inside = self._entries(entry.m_first, entry.m_length)
        for name, data in files.items():
            index = next((index for index, one in enumerate(inside) if (
                index > 1 and one.m_mode & EXISTS and one.m_name == name)),
                None)
            if index is None:
                self._add_entry(entry.m_first, inside, c_entry.new(
                    NEW_FILE, name, len(data), self._store(data)))
                continue
            one = inside[index]
            one.m_first = self._store(
                data, one.m_first if one.m_length else None)
            one.m_length = len(data)
            one.changed()
            self._put_entry(entry.m_first, index, one)
        entry.m_length = len(inside)
        entry.changed()
        self._put_entry(self.m_root, place, entry)

    def copy(self, folder, name):
        """The same files in a folder of another name.

        A file that is called like the folder gets the new name, too. That is
        how a save of Super Dragon Ball Z moves to another version.
        """
        files = self.read(folder)
        if files is None or name in self.folders():
            raise ValueError('there is no %s, or there is a %s already' % (
                folder, name))
        self.write(name, {name if one == folder else one: data
                          for one, data in files.items()})

    def save(self, path):
        """Write the file whole. What was there before is kept once."""
        path = Path(path)
        kept = path.with_name(path.name + BACKUP)
        if path.exists() and not kept.exists():
            shutil.copy2(path, kept)
        fresh = path.with_name(path.name + '.new')
        fresh.write_bytes(self.m_raw)
        os.replace(fresh, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    listing = commands.add_parser('list', help='the folders and their files')
    taking = commands.add_parser('extract', help='the files of one folder')
    copying = commands.add_parser(
        'copy', help='a folder under another name, for another version')
    for one in listing, taking, copying:
        one.add_argument('card', type=Path)
    copying.add_argument('folder')
    copying.add_argument('name')
    taking.add_argument('folder')
    taking.add_argument('target', type=Path)
    options = parser.parse_args()
    card = c_card_image.open(options.card)
    if options.command == 'list':
        for folder in card.folders():
            print(folder)
            for name, data in card.read(folder).items():
                print('  %-32s %8d' % (name, len(data)))
        print('%d KB free' % card.free_kb() if card.m_formatted else (
            'not formatted'))
        return
    if options.command == 'copy':
        try:
            card.copy(options.folder, options.name)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        card.save(options.card)
        return
    files = card.read(options.folder)
    if files is None:
        parser.error('there is no folder %s' % options.folder)
    options.target.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (options.target / Path(name).name).write_bytes(data)


if __name__ == '__main__':
    main()
