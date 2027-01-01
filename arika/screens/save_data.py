"""What the EU beta writes to a memory card, and back.

The folder `BISLES-54161SDBZ`, which other versions call otherwise, holds an
icon, the settings and the cards of one slot (0x32F800). Both of the last two
are there twice. Each begins with the MD5 of what it holds and its length
(0x32F690).

The settings are 0x7F8 bytes (0x32D170): what the wishes opened, how a match
goes, three rankings, the fighters, the buttons and the sound. The cards are
thirty of 164 bytes behind a version (0x5E3CE0).
"""
import copy
import hashlib
import struct

from arika.formats import builds
from arika.screens.native_cards import (
    CARD_BYTES, CARDS_PER_SAVE, POWER_DIGITS, c_card)
from arika.screens.native_options_menu import default_settings
from arika.screens.native_ranking import (
    ENTRIES, FRESH, SCORE_DIGITS, fresh_entries)
from arika.screens.native_wishes import c_wish_save

FOLDER, ICON = 'BISLES-54161SDBZ', 'icon/memo.ico'
AGAIN, CARDS = 'sys', ('char', 'char_bk')  # the settings are in FOLDER, too
SETTINGS_FILE, CARDS_FILE = 0xC00, 0x1400
SETTINGS_BYTES, SETTINGS_VERSION, CARDS_VERSION = 0x7F8, 7, 1
WISHES, MATCH, RANKING, FIGHTERS, BUTTONS, SOUND = (
    0x04, 0x18, 0x24, 0x7CC, 0x7D0, 0x7F0)
RANK_BYTES = 48, 22, 28                     # of an entry in the three rankings
# The bits that free a fighter (0x32A680, 0x405610).
FREED = {11: 0x30, 27: 0xC0, 28: 0x300, 30: 0xC00, 29: 0x3000, 26: 0xC000}
DIFFICULTIES, ROUNDS = (1, 3, 5, 8), (1, 3, 5)
# The masks of what a button does (0x4A4770), and the order of the buttons.
ACTIONS = (0x100, 0x40, 0x180, 0xC0, 0x140, 0x240, 0x80, 0x200, 0x280, 0)
BUTTON_ORDER = 2, 3, 0, 1, 4, 5, 6, 7
# Names and fighters of the other two rankings of a fresh save (0x4B4340);
# nothing here shows them.
JAPANESE = (
    '孫悟空', 'セル', 'フリーザ', '人造人間１８号', '人造人間１６号',
    'ベジータ', 'ピッコロ', 'トランクス', '孫悟飯', 'クリリン')
# How the versions call the folder, and so one of the files in it.
VERSIONS = {FOLDER: 'EU beta', 'BESLES-54161SDBZ': 'Europe',
            'BASLUS-21442SDBZ': 'USA', 'BISLPS-25642SDBZ': 'Japan'}
FOLDERS = dict(zip((builds.BETA, builds.EUROPE, builds.USA, builds.JAPAN),
                   VERSIONS))
# What the console shows below the icon, and after how many bytes it goes on in
# a second line.
TITLES = {
    FOLDER: ('SUPER DRAGON BALL Z SAVE DATA', 0x12),
    **dict.fromkeys(('BESLES-54161SDBZ', 'BASLUS-21442SDBZ'), (
        'ＳＵＰＥＲＤＢＺＳＡＶＥＤＡＴＡ', 0x10)),
    'BISLPS-25642SDBZ': ('超ドラゴンボールＺセーブデータ', 0x12)}
# What the game leaves in a place without a card (0x2C9E70).
NOBODY = c_card(fighter=-1, level=1, power=1000, valid=False)
VIEW = b'view.ico'


class c_damaged(ValueError):
    """A file that is not what its check sum says, or that is missing."""


def wrap(data, size):
    """0x32F690: the check sum and the length, then the data."""
    return (hashlib.md5(data).digest() + struct.pack('<I', len(data)) + (
        data)).ljust(size, b'\0')


def unwrap(data):
    """0x32FDC0"""
    length, = struct.unpack_from('<I', data, 16)
    inside = data[20:20 + length]
    if len(inside) != length or hashlib.md5(inside).digest() != data[:16]:
        raise c_damaged('the check sum is wrong')
    return inside


def own_folder():
    """How the version in use calls a new save."""
    return FOLDERS.get(builds.current(), FOLDER)


def icon_sys(folder=FOLDER):
    """What the browser of the console shows (0x32EFE0)."""
    title, breaks = TITLES.get(folder, TITLES[FOLDER])
    gray = 128, 128, 128, 0
    return struct.pack(
        '<4sHHII16i28f68s64s64s64s', b'PS2D', 0, breaks, 0, 0x60,
        *gray, *gray, *(0,) * 8,
        0.0, 0.0, -0.0, 1.0, 0.0, -0.0, 0.0, 1.0, -0.0, 0.0, -0.0, 1.0,
        0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.8, 0.0, 1.0,
        1.0, 1.0, 1.0, 1.0, title.encode('cp932'), VIEW, VIEW, VIEW).ljust(0x3C4, b'\0')


def fresh_bytes():
    """The settings of a save with nothing in it, but for what is packed."""
    data = bytearray(SETTINGS_BYTES)
    struct.pack_into('<I', data, 0, SETTINGS_VERSION)
    data[MATCH + 10:MATCH + 12] = 3, 3
    at = RANKING + ENTRIES * RANK_BYTES[0]
    for index in range(ENTRIES):
        name = JAPANESE[index % len(JAPANESE)].encode('cp932')
        fighter = FRESH[index % len(FRESH)][1]
        struct.pack_into('<17sbB', data, at, name, fighter, 9 - index // 3)
        at += RANK_BYTES[1]
    for index in range(ENTRIES):
        name = JAPANESE[index % len(JAPANESE)].encode('cp932')
        fighter = FRESH[index % len(FRESH)][1]
        struct.pack_into('<17sbxxi', data, at, name, fighter,
                         1200 - 50 * index)
        at += RANK_BYTES[2]
    return bytes(data)


def pack_settings(save):
    """`save` has 'settings', 'wishes' and maybe 'ranking' and 'kept'.

    `kept` is what was read before, so that nothing unknown gets lost.
    """
    data = bytearray(save.get('kept') or fresh_bytes())
    settings, wishes = save['settings'], save['wishes']
    struct.pack_into('<I12sBB', data, WISHES, wishes.bits,
                     bytes(wishes.states), wishes.finished, wishes.wishes)
    struct.pack_into(
        '<5b4bb', data, MATCH, DIFFICULTIES[settings['difficulty']],
        settings['damage'], settings['time'],
        ROUNDS.index(settings['rounds']), settings['stage_select'],
        *settings['position'], *settings['layout'], settings['wallpaper'])
    for index, (name, fighter, score) in enumerate(
            save.get('ranking') or fresh_entries()):
        at = RANKING + RANK_BYTES[0] * index
        letters = name.encode('cp932')
        if data[at:at + 16].split(b'\0')[0] != letters:    # or keep the rest
            data[at:at + 17] = letters.ljust(17, b'\0')
        data[at + 17] = fighter
        for place in range(SCORE_DIGITS):
            data[at + 18 + place] = score // 10 ** place % 10
    freed, = struct.unpack_from('<I', data, FIGHTERS)
    for fighter, bits in FREED.items():
        freed = freed | bits if fighter in wishes.fighters else freed & ~bits
    struct.pack_into('<I', data, FIGHTERS, freed)
    for player, keys in enumerate(settings['keys']):
        struct.pack_into('<8H', data, BUTTONS + 16 * player, *(
            ACTIONS[keys['button_%d' % button]] for button in BUTTON_ORDER))
        data[SOUND + player] = keys['vibration'] == 0
    data[SOUND + 2:SOUND + 8] = (
        settings['auto_save'] == 0, settings['speakers'] == 0,
        settings['narration'], settings['bgm_volume'], settings['se_volume'],
        settings['voice_volume'])
    return bytes(data)


def unpack_settings(data):
    """The other way around (0x32D400)."""
    if len(data) != SETTINGS_BYTES or data[:4] != struct.pack(
            '<I', SETTINGS_VERSION):
        raise c_damaged('settings of another version')
    settings, wishes = default_settings(), c_wish_save()
    wishes.bits, states, wishes.finished, wishes.wishes = struct.unpack_from(
        '<I12sBB', data, WISHES)
    wishes.states = list(states)
    (difficulty, settings['damage'], settings['time'], rounds,
     settings['stage_select'], *places, settings['wallpaper']) = (
         struct.unpack_from('<5b4bb', data, MATCH))
    if not 0 <= settings['wallpaper'] < 10:                 # 0x2AFE24
        settings['wallpaper'] = 0
    settings['difficulty'] = DIFFICULTIES.index(difficulty) if (
        difficulty in DIFFICULTIES) else 1
    settings['rounds'] = ROUNDS[rounds % len(ROUNDS)]
    settings['position'], settings['layout'] = places[:2], places[2:]
    ranking = []
    for index in range(ENTRIES):
        at = RANKING + RANK_BYTES[0] * index
        digits = data[at + 18:at + 18 + SCORE_DIGITS]
        ranking.append((
            data[at:at + 16].split(b'\0')[0].decode('cp932', 'replace'),
            data[at + 17], sum(digit % 10 * 10 ** place for place, digit in (
                enumerate(digits)))))
    freed, = struct.unpack_from('<I', data, FIGHTERS)
    wishes.fighters |= {fighter for fighter, bits in FREED.items()
                        if freed & bits}
    for player, keys in enumerate(settings['keys']):
        masks = struct.unpack_from('<8H', data, BUTTONS + 16 * player)
        for button, mask in zip(BUTTON_ORDER, masks):
            if mask in ACTIONS:
                keys['button_%d' % button] = ACTIONS.index(mask)
        keys['vibration'] = int(not data[SOUND + player])
    auto_save, stereo, settings['narration'], *volumes = data[
        SOUND + 2:SOUND + 8]
    settings['auto_save'], settings['speakers'] = (
        int(not auto_save), int(not stereo))
    for name, volume in zip(('bgm', 'se', 'voice'), volumes):
        settings[name + '_volume'] = min(10, volume)
    return dict(settings=settings, wishes=wishes, ranking=tuple(ranking),
                kept=bytes(data))


def unpack_card(data):
    """A `c_card` of its 164 bytes, or None for a place without one."""
    flags, = struct.unpack_from('<I', data, 4)
    if not flags & 4:
        return None
    fighter, points, level = struct.unpack_from('<bhb', data, 0x1B)
    first, second, third, fourth = struct.unpack_from('<IHxxII', data, 0x38)
    wins, losses = struct.unpack_from('<II', data, 0x20)
    marks, = struct.unpack_from('<I', data, 0x4C)
    granted, = struct.unpack_from('<h', data, 0x34)
    colors, color = struct.unpack_from('<Hb', data, 0x9E)
    return c_card(
        data[0x0A:0x1A].split(b'\0')[0].decode('cp932', 'replace'), fighter,
        level, points, data[0x9B], data[0x9C], sum(
            data[0x28 + index] % 10 * 10 ** index
            for index in range(POWER_DIGITS)), data[0x49], data[0x36],
        data[0x37], first, second, third, fourth, True, colors, color, wins,
        losses, bool(marks & 2), bytes(data[0x8B:0x9B]),
        bytes(data[0x63:0x8B]), data[0x09], bytes(data[0x50:0x63]), granted,
        marks & ~2, data[0x48], bytes(data))


def pack_cards(cards):
    places = [*cards][:CARDS_PER_SAVE]
    places += [NOBODY] * (CARDS_PER_SAVE - len(places))
    return struct.pack('<I', CARDS_VERSION) + b''.join(
        card.pack() for card in places)


def unpack_cards(data):
    if len(data) != 4 + CARDS_PER_SAVE * CARD_BYTES or data[:4] != (
            struct.pack('<I', CARDS_VERSION)):
        raise c_damaged('cards of another version')
    return [card for card in (
        unpack_card(data[at:at + CARD_BYTES])
        for at in range(4, len(data), CARD_BYTES)) if card is not None]


def is_save(folder, files):
    """Whether a folder holds a save of this game, of whatever version.

    Each version has a folder name of its own, which one file in it shares.
    Nothing else tells them apart, so that a renamed one works in another.
    """
    return {folder, AGAIN, *CARDS} <= set(files)


def files_of(save, icon=None, folder=FOLDER):
    """Every file of the folder; without an icon only the two that change."""
    settings = wrap(pack_settings(save), SETTINGS_FILE)
    cards = wrap(pack_cards(save['cards']), CARDS_FILE)
    out = {} if icon is None else {
        'icon.sys': icon_sys(folder), 'view.ico': icon}
    out.update(dict.fromkeys((folder, AGAIN), settings))
    out.update(dict.fromkeys(CARDS, cards))
    return out


def save_of(files, folder=FOLDER):
    """What a folder holds. All four files have to be right (0x32FE30)."""
    try:
        settings, _again = [unwrap(files[name]) for name in (
            folder, AGAIN)]
        cards, _again = [unwrap(files[name]) for name in CARDS]
    except (KeyError, struct.error) as error:
        raise c_damaged('a file is missing or too short') from error
    save = unpack_settings(settings)
    save['cards'] = unpack_cards(cards)
    # Whoever has a card can be chosen (0x405610).
    save['wishes'].fighters |= {
        card.fighter for card in save['cards'] if card.fighter in FREED}
    return copy.deepcopy(save)
