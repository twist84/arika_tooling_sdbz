"""Memory card files, and the save of the game on them."""
import os
from pathlib import Path
import random
import tempfile
import unittest

from arika.formats.memory_card import (
    BACKUP, HEAD, INDEX, PAGE, SPARE, c_card_image, copy_folder, correction,
    open_card)
from arika.screens.card_files import c_card_files
from arika.screens.native_cards import c_card
from arika.screens.native_memory_card import DAMAGED, OK, c_load_dialog
from arika.screens.native_options_menu import default_settings
from arika.screens.native_wishes import c_wish_save
from arika.screens.save_data import (
    AGAIN, CARDS, CARDS_FILE, FOLDER, SETTINGS_FILE, c_damaged, files_of,
    icon_sys, pack_cards, pack_settings, save_of, unpack_cards,
    unpack_settings)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
NO_WAITS = dict.fromkeys(
    ('present', 'check', 'create', 'overwrite', 'load', 'format'), 0)
OTHER = 'BXXXXX-00000SDBZ'                  # as another version may call it


def a_card(chooser, fighter=1):
    return c_card(
        '\uff21\uff22\uff23', fighter, chooser.randrange(1, 9),
        chooser.randrange(2000), chooser.randrange(5), chooser.randrange(5),
        chooser.randrange(10 ** 12), chooser.randrange(128),
        *(chooser.randrange(256) for _index in range(6)),
        wins=chooser.randrange(1000), losses=chooser.randrange(1000),
        record=chooser.random() < 0.5, serial=chooser.randbytes(16),
        path=chooser.randbytes(40), taken=3, wishes=chooser.randbytes(19),
        granted=7, marks=5, finish=1, colors=0x1F, color=2)


def a_save(seed=1):
    chooser = random.Random(seed)
    settings, wishes = default_settings(), c_wish_save()
    settings.update(difficulty=3, damage=8, rounds=5, time=4, wallpaper=9,
                    stage_select=1, speakers=1, narration=5, bgm_volume=0,
                    se_volume=3, voice_volume=7, auto_save=0,
                    position=[-4, 7], layout=[4, -2])
    settings['keys'][1].update(button_0=9, button_5=5, vibration=0)
    wishes.bits, wishes.finished, wishes.wishes = 0x3F0, 2, 11
    wishes.states = [chooser.randrange(5) for _index in range(12)]
    wishes.fighters |= {11, 29}
    return dict(settings=settings, wishes=wishes,
                cards=[a_card(chooser), a_card(chooser, 29)],
                ranking=tuple(('NAME%d' % place, 5, 10 ** 11 + place)
                              for place in range(20)))


class c_image_tests(unittest.TestCase):
    def test_files_come_back(self):
        chooser = random.Random(2)
        files = {name: chooser.randbytes(size) for name, size in (
            ('icon.sys', 964), ('view.ico', 87664), ('a', 1024), ('b', 1025),
            ('nothing', 0))}
        for spare in (True, False):
            card = c_card_image.new(spare)
            self.assertEqual(len(card.m_raw), 16384 * (PAGE + 16 * spare))
            empty = card.free_kb()
            card.write('ONE', files)
            card.write('TWO', {'c': b'1'})
            self.assertEqual(card.read('ONE'), files)
            used = empty - card.free_kb()
            self.assertLessEqual(used, card.needs_kb(files) + (
                card.needs_kb({'c': b'1'})) + 1)
            files['b'] = b'shorter'                 # and longer
            files['a'] = bytes(5000)
            card.write('ONE', {key: files[key] for key in ('a', 'b')})
            again = c_card_image(bytes(card.m_raw))
            self.assertEqual(again.read('ONE'), files)
            self.assertEqual(list(again.folders()), ['ONE', 'TWO'])
            self.assertIsNone(again.read('THREE'))

    def test_every_page_has_its_correction(self):
        card = c_card_image.new()
        card.write('ONE', {'a': bytes(range(256)) * 9})
        step = PAGE + SPARE
        for at in range(0, len(card.m_raw), step):
            page = bytes(card.m_raw[at:at + step])
            if page != b'\xFF' * step:
                self.assertEqual(correction(page[:PAGE]), page[PAGE:])
        self.assertEqual(correction(bytes(PAGE)),
                         bytes((0x77, 0x7F, 0x7F)) * 4 + bytes(4))

    def test_a_full_card_stays_as_it_was(self):
        card = c_card_image.new()
        card.write('ONE', {'a': bytes(1024 * (card.free_kb() - 8))})
        before = bytes(card.m_raw)
        with self.assertRaises(OSError):
            card.write('TWO', {'b': bytes(9000)})
        self.assertEqual(before, bytes(card.m_raw))

    def test_what_is_no_card(self):
        for data in (b'', b'x' * 1000):
            with self.assertRaises(ValueError):
                c_card_image(data)
        self.assertFalse(c_card_image(b'\xFF' * 16384 * 528).m_formatted)

    def test_a_save_moves_to_another_version(self):
        card = c_card_image.new()
        files = files_of(a_save(), b'icon')
        card.write(FOLDER, files)
        copy_folder(card, FOLDER, OTHER)
        moved = card.read(OTHER)
        self.assertEqual(moved[OTHER], files[FOLDER])
        self.assertNotIn(FOLDER, moved)
        self.assertEqual(save_of(moved, OTHER), save_of(files))
        with self.assertRaises(ValueError):
            copy_folder(card, FOLDER, OTHER)


class c_folder_tests(unittest.TestCase):
    """The cards of PCSX2 that are folders."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.m_path = Path(folder.name) / 'Mcd001.ps2'
        (self.m_path / FOLDER).mkdir(parents=True)
        (self.m_path / HEAD).write_bytes(c_card_image.new().head())
        self.m_files = files_of(a_save(), b'icon')
        for name, data in self.m_files.items():
            (self.m_path / FOLDER / name).write_bytes(data)
        self.m_index = self.m_path / FOLDER / INDEX
        self.m_index.write_text(
            '{$ROOT: {timeCreated: 5,timeModified: 6},%s: {order: 1,'
            'timeCreated: 7,timeModified: 8},sys: {order: 2,timeCreated: 9,'
            'timeModified: 10}}' % FOLDER)

    def test_reading(self):
        card = open_card(self.m_path / HEAD)
        self.assertTrue(card.m_formatted)
        self.assertEqual(list(card.folders()), [FOLDER])
        self.assertEqual(card.read(FOLDER), self.m_files)
        self.assertLess(card.free_kb(), 8134)
        self.assertEqual((self.m_path / HEAD).stat().st_size, 8192)

    def test_writing(self):
        card = open_card(self.m_path)
        card.write(FOLDER, {'sys': b'new'})
        card.write(OTHER, {'a': b'1'})
        self.assertEqual(self.m_files, open_card(self.m_path).read(FOLDER))
        card.save(self.m_path)
        again = open_card(self.m_path)
        self.assertEqual(again.read(FOLDER), {**self.m_files, 'sys': b'new'})
        self.assertEqual(again.read(OTHER), {'a': b'1'})
        text = self.m_index.read_text()
        self.assertTrue(text.startswith('{$ROOT: {timeCreated: 5,'))
        self.assertIn('%s: {order: 1,timeCreated: 7,timeModified: 8}' % (
            FOLDER), text)
        self.assertIn('sys: {order: 2,timeCreated: 9,', text)
        self.assertNotIn('timeModified: 10}', text)
        kept = open_card(self.m_path.with_name('Mcd001.ps2' + BACKUP))
        self.assertEqual(kept.read(FOLDER), self.m_files)

    def test_no_other_folder(self):
        with self.assertRaises(ValueError):
            open_card(self.m_path / FOLDER)
        with self.assertRaises(ValueError):
            open_card(self.m_path).write('../out', {'a': b''})

    def test_one_of_several_saves(self):
        card = open_card(self.m_path)
        copy_folder(card, FOLDER, OTHER)
        card.write(OTHER, {'char': files_of(dict(a_save(), cards=[]))['char'],
                           'char_bk': files_of(
                               dict(a_save(), cards=[]))['char']})
        card.save()
        slots = c_card_files(waits=NO_WAITS)
        slots.put(0, self.m_path)
        self.assertEqual(slots.saves(0), ([FOLDER, OTHER], FOLDER))
        slots.load(0)
        self.assertEqual(len(slots.m_saves[0]['cards']), 2)
        slots.choose(0, OTHER)
        slots.load(0)
        self.assertEqual(slots.m_saves[0]['cards'], [])
        self.assertEqual(slots.overwrite(0, a_save(4)), OK)
        card = open_card(self.m_path)
        self.assertEqual(card.read(FOLDER), self.m_files)
        self.assertEqual(save_of(card.read(OTHER), OTHER)['cards'],
                         a_save(4)['cards'])


class c_save_tests(unittest.TestCase):
    def test_everything_comes_back(self):
        save = a_save()
        back = save_of(files_of(save))
        for name in ('settings', 'wishes', 'cards', 'ranking'):
            self.assertEqual(back[name], save[name], name)
        self.assertEqual(pack_settings(back), pack_settings(save))
        self.assertEqual(pack_cards(back['cards']), pack_cards(save['cards']))

    def test_what_is_not_known_stays(self):
        data = bytearray(pack_settings(a_save()))
        data[0x16], data[0x500], data[0x7CD] = 9, 77, 0xFF
        self.assertEqual(pack_settings(unpack_settings(bytes(data))), data)
        cards = bytearray(pack_cards(a_save()['cards']))
        cards[4 + 1], cards[4 + 0xA3], cards[4 + 5] = 5, 6, 7
        self.assertEqual(pack_cards(unpack_cards(bytes(cards))), cards)

    def test_who_has_a_card_is_free(self):
        save = dict(a_save(), wishes=c_wish_save())
        self.assertIn(29, save_of(files_of(save))['wishes'].fighters)

    def test_an_empty_place_is_as_the_game_leaves_it(self):
        empty = pack_cards([])[4:168]
        self.assertEqual((empty[0x1B], empty[0x1E], empty[0x2B]), (255, 1, 1))

    def test_what_is_behind_a_name_stays(self):
        cards = bytearray(pack_cards(a_save()['cards']))
        cards[4 + 0x0A:4 + 0x1A] = b'AB\0rest of before'[:16].ljust(16, b'x')
        self.assertEqual(pack_cards(unpack_cards(bytes(cards))), cards)

    def test_damage_is_seen(self):
        files = files_of(a_save())
        for name in (FOLDER, AGAIN, *CARDS):
            bad = bytearray(files[name])
            bad[100] ^= 1
            with self.assertRaises(c_damaged):
                save_of({**files, name: bytes(bad)})
            with self.assertRaises(c_damaged):
                save_of({key: data for key, data in files.items()
                         if key != name})


class c_slot_tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.m_path = Path(folder.name) / 'Mcd001.ps2'
        self.m_cards = c_card_files(waits=NO_WAITS)
        self.m_cards.m_icon = b'icon'
        self.m_cards.make(0, self.m_path)

    def test_saving_and_loading(self):
        cards, save = self.m_cards, a_save()
        self.assertEqual(cards.check(0), (OK, False))
        self.assertEqual(cards.create(0, save), OK)
        self.assertEqual(cards.check(0), (OK, True))
        self.assertEqual(set(c_card_image.open(self.m_path).read(FOLDER)), {
            'icon.sys', 'view.ico', FOLDER, AGAIN, *CARDS})
        fresh = c_card_files(waits=NO_WAITS)
        fresh.put(0, self.m_path)
        self.assertEqual(fresh.m_conditions[0], 'save')
        self.assertEqual(fresh.load(0), OK)
        self.assertEqual(fresh.m_saves[0]['cards'], save['cards'])
        self.assertEqual(fresh.overwrite(0, dict(save, cards=[])), OK)
        self.assertEqual(cards.load(0), OK)         # it reads it again
        self.assertEqual(cards.m_saves[0]['cards'], [])

    def test_the_first_writing_keeps_a_copy(self):
        before = self.m_path.read_bytes()
        kept = self.m_path.with_name(self.m_path.name + BACKUP)
        self.m_cards.create(0, a_save())
        self.assertEqual(kept.read_bytes(), before)
        self.m_cards.overwrite(0, a_save(2))
        self.assertEqual(kept.read_bytes(), before)

    def test_the_second_slot_keeps_its_settings(self):
        cards, save = self.m_cards, a_save()
        cards.create(0, save)
        cards.put(1, self.m_path)
        cards.overwrite(1, dict(save, settings=default_settings(), cards=[]))
        cards.load(1)
        self.assertEqual(cards.m_saves[1]['settings'], save['settings'])
        self.assertEqual(cards.m_saves[1]['cards'], [])

    def test_a_save_of_another_version(self):
        card = c_card_image.open(self.m_path)
        card.write('SOMETHING', {'SOMETHING': b'1'})
        card.write(OTHER, files_of(a_save(), b'icon', OTHER))
        card.save(self.m_path)
        self.assertEqual(self.m_cards.check(0), (OK, True))
        self.assertEqual(self.m_cards.load(0), OK)
        self.assertEqual(self.m_cards.overwrite(0, a_save(5)), OK)
        card = c_card_image.open(self.m_path)
        self.assertEqual(list(card.folders()), ['SOMETHING', OTHER])
        self.assertEqual(save_of(card.read(OTHER), OTHER)['cards'],
                         a_save(5)['cards'])

    def test_what_goes_wrong(self):
        cards = self.m_cards
        cards.create(0, a_save())
        card = c_card_image.open(self.m_path)
        card.write(FOLDER, {'char': bytes(CARDS_FILE)})
        card.save(self.m_path)
        self.assertEqual(cards.load(0), DAMAGED)
        self.m_path.unlink()
        self.assertFalse(cards.present(0))
        cards.check(0)
        self.assertEqual(cards.m_conditions[0], 'none')
        with self.assertRaises(OSError):
            cards.put(1, self.m_path)
        self.assertIsNone(cards.m_paths[1])

    def test_never_over_another_file(self):
        with self.assertRaises(FileExistsError):
            self.m_cards.make(1, self.m_path)

    def test_the_dialog_reads_it(self):
        self.m_cards.create(0, a_save())
        dialog = c_load_dialog(self.m_cards)
        for frame in range(600):
            dialog.step(('confirm',) if frame % 20 == 19 else ())
            if dialog.done():
                break
        self.assertTrue(dialog.m_loaded)
        self.assertEqual(self.m_cards.m_saves[dialog.m_slot]['cards'],
                         a_save()['cards'])


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_the_options_in_a_save(self):
        from save_oracle import PAGES, compare_page
        for page in PAGES:
            with self.subTest(page=page):
                compare_page(self.m_elf, page, 1)

    def test_it_takes_our_settings_over(self):
        from save_oracle import taken_over
        data = pack_settings(a_save())
        self.assertEqual(taken_over(self.m_elf, data), data)

    def test_the_files_of_a_new_save(self):
        from save_oracle import c_native_files
        save, icon = a_save(), bytes(range(256)) * 342 + bytes(112)
        native = c_native_files(self.m_elf).files(
            pack_settings(save), pack_cards(save['cards']), icon)
        self.assertEqual(native, files_of(save, icon))
        self.assertEqual(len(native[FOLDER]), SETTINGS_FILE)
        self.assertEqual(native['icon.sys'], icon_sys())


if __name__ == '__main__':
    unittest.main()
