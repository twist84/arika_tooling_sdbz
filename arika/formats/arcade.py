"""The files of the arcade disc "DB1 Ver. B", as the later versions call them.

It is half a year older than the others. Music and the effects of the stages are
in other folders, and effects (`.eb3`) say in named parts what the later files
(`.ebz`) have packed. Each of the 53 has a later one of the same name, from which
the meaning of the parts was told.
"""
from collections import namedtuple
import struct

MUSIC, LATER_MUSIC = 'bgm/', 'sqm/'
STAGE_EFFECTS, LATER_STAGE_EFFECTS = 'stg/se00/', 'eff/se00/'
# An effect: who faces the camera, and what begins when; each element is what one
# emitter copies. `curves` has the keys by the name of the part.
c_arcade_effect = namedtuple('c_arcade_effect', 'whole tracks elements')
c_track = namedtuple('c_track', 'element mask size turn place start')
c_element = namedtuple(
    'c_element', 'times every count reach shape axis spread pivot life mode '
    'depth faces corners picture cells curves')
# How many numbers a key has; the last one is its frame.
KEYS = {'LMOVE': 6, 'EMOVE': 6, 'LROT': 6, 'EROT': 6, 'LSIZE': 10,
        'TEXANIM': 3, 'VTXCOL0': 9, 'VTXCOL1': 9, 'VTXCOL2': 9, 'VTXCOL3': 9}
MAGIC = b'EFF\0'


def as_later(files):
    """The same data by the names that the later versions have."""
    out = {}
    for name, data in files.items():
        name = name.replace('\\', '/').lower().lstrip('/')
        for old, new in ((MUSIC, LATER_MUSIC),
                         (STAGE_EFFECTS, LATER_STAGE_EFFECTS)):
            if name.startswith(old):
                name = new + name[len(old):]
        if name.endswith('.eb3'):
            name = name[:-4] + '.ebz'
        out[name] = data
    return out


class c_reader:
    def __init__(self, data):
        self.m_data, self.m_at = data, 0

    def take(self, layout):
        layout = '<' + layout
        values = struct.unpack_from(layout, self.m_data, self.m_at)
        self.m_at += struct.calcsize(layout)
        return values

    def word(self, size):
        """A name in a field of so many bytes."""
        raw = self.m_data[self.m_at:self.m_at + size]
        self.m_at += size
        return raw.split(b'\0')[0].decode('ascii')

    def ends(self):
        """Is this part the last one?"""
        if self.m_data[self.m_at:self.m_at + 4] != b'END\0':
            return False
        self.m_at += 4
        return True


def parse_effect(data):
    """An `.eb3` file."""
    if data[:4] != MAGIC:
        raise ValueError('not an effect of the arcade disc')
    file = c_reader(data)
    file.m_at = 12
    if file.word(8) != 'REFELE':
        raise ValueError('an effect without elements')
    elements = [_element(file) for _index in range(*file.take('I'))]
    if file.word(8) != 'ELEDATA':
        raise ValueError('an effect without tracks')
    _seconds, whole, count = file.take('f2I')
    tracks = []
    for _index in range(count):
        element, mask = file.take('2I')
        tracks.append(c_track(
            element, mask, file.take('3f'), file.take('4f'),
            file.take('3f'), *file.take('I')))
    if not file.ends() or file.m_at != len(data):
        raise ValueError('something follows the effect')
    return c_arcade_effect(whole == 1, tracks, elements)


def _element(file):
    file.take('I')
    if file.word(4) != 'ELE':
        raise ValueError('not an element')
    file.take('2I')
    parts, curves = {}, {}
    while not file.ends():
        part = file.word(8)
        if part == 'EMITTER':
            _one, _other, *numbers = file.take('2H4h2f2I6f3f')
            parts.update(
                times=numbers[0], every=numbers[2], count=numbers[3],
                reach=numbers[4:6], shape=numbers[6], axis=numbers[7],
                spread=numbers[8:14], pivot=tuple(numbers[14:17]))
        elif part == 'OBJECT':
            life, _again, mode, depth, _zero, faces = file.take('6I')
            parts.update(
                life=life - 1, mode=mode, depth=depth, faces=faces,
                corners=[file.take('5f') for _corner in range(4)])
        elif part == 'TEXTURE':
            end = file.m_data.index(b'\0', file.m_at)
            size = (end - file.m_at) // 4 * 4 + 4
            parts.update(picture=file.word(size).rsplit('.', 1)[0],
                         cells=file.take('2H'))
        elif part in KEYS:
            count, _also = file.take('2I')
            layout = '3i' if part == 'TEXANIM' else '%dfi' % (KEYS[part] - 1)
            curves[part] = {
                key[-1]: key[:-1] for key in (
                    file.take(layout) for _key in range(count))}
        else:
            raise ValueError('an effect has an unknown part %r' % part)
    return c_element(curves=curves, **parts)
