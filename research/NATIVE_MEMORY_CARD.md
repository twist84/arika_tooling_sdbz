# Memory card dialogs

Loading and saving on the EU beta `SLES_541.61`, as the options, the character
select, Dragon Summoning and Customize open them. `arika/screens/native_memory_card.py`
holds the dialogs; `arika/screens/memory_card_preview.py` holds the made-up cards, and
`arika/screens/card_files.py` those that are files of PCSX2.

## Using it

- **Options**: Memory Card, then Save or Load. With Auto-Save on, leaving the
  options saves too.
- **Select** (key S) on the character select, Dragon Summoning and Customize's
  card list loads. Creating, changing or erasing a card in Customize saves.
- While a dialog is open, **Slot 1** and **Slot 2** say what is in each slot:
  a save, no save, a full card, one that is not formatted, a damaged save or no
  card. Change one to see what the game says; it also works in the middle of a
  question.
- Both slots start without a save, so save first and load then.

**Memory cards** above the menu, or the last entries of a slot, put a card file of PCSX2
there, or make a new one. Such a card (`Mcd001.ps2`) is a file or a folder. With saves of
several versions on it, the menu also asks which one to use. Load it in the game as above.
Saving writes to that card, and the first time keeps a copy beside it (`Mcd001.ps2.bak`). Close PCSX2
before, as it writes its cards whenever it likes. Made-up cards last until the editor
closes, and nothing of them is written.

## The dialogs

| Dialog | Code | Opened by |
| --- | --- | --- |
| Load | `0x404540`, steps `0x404660` | `0x358CE0`, `0x3FC6B0`, `0x418BE0`, `0x41DB50` |
| Save, choosing a slot | `0x410E60`, steps `0x411040` | `0x358BD0` |
| Save to a given slot | `0x411FA0`, steps `0x412090` | `0x40DD30`, `0x41CBF0` |
| Save what changed | `0x4031E0`, steps `0x403350` | `0x418B20`, `0x4192C0`, and after matches |

- Every question before writing starts at No. The one before loading starts at
  Yes.
- The last dialog does nothing while Auto-Save is off (`0x4FD940`). It asks
  before overwriting only when the card has not been written to since the game
  started or since it went wrong (`0x4FD944`). Refusing it leads to the
  question whether to turn Auto-Save off.
- Each slot belongs to one of the two saves of character cards. The settings
  are taken from slot 1 only (`0x405498`).
- Dragon Summoning reads slot 1 only.
- After loading, the card list starts at its last card (`0x340CA0`).
- The message window lies above the fade (depth 150 against 100, `0x4F8D98`),
  so the dialog on the way out of the options is seen on black.

## Not reproduced

- How long the console takes. The waits here are made up.
- Two of the three rankings in a save, which nothing here shows. They are kept as they
  were.
- After a match of Z Survivor the original saves before the wheel turns, here after it.

## The save

A folder of the card, 110 KB with its room in the table (`0x32FF80`, `0x32F800`):

| File | Bytes | What it is |
| --- | --- | --- |
| `icon.sys` | 964 | title, colours and lights for the browser of the console (`0x32EFE0`) |
| `view.ico` | 87664 | `icon/memo.ico` of the archive |
| like the folder, and `sys` | 3072 | the settings, twice |
| `char`, `char_bk` | 5120 | the cards, twice |

The last four begin with an MD5 (`0x32EC50`) of what follows, 16 bytes, and its length, 4
bytes (`0x32F690`). If one of them is wrong, the save counts as damaged (`0x32FE30`), so
the second copies do not help. Saving again to slot 2 writes only the cards (`0x32F980`).

Each version has its own name for the folder:

| Version | Folder |
| --- | --- |
| EU beta | `BISLES-54161SDBZ` |
| Europe | `BESLES-54161SDBZ` |
| USA | `BASLUS-21442SDBZ` |
| Japan | `BISLPS-25642SDBZ` |

But for the title in `icon.sys` nothing else tells their saves apart, so a renamed one works
in another version; the file that is called like the folder needs the new name, too:

    python -m arika.formats.memory_card copy Mcd001.ps2 BASLUS-21442SDBZ BISLES-54161SDBZ

The editor takes a save under any name and leaves the name as it is.

### Settings, `0x7F8` bytes (`0x32D170`, `0x32D400`)

| Offset | What it is |
| --- | --- |
| `0x000` | version 7 |
| `0x004` | of the wishes: bits, 12 states, how often the original game was finished, how many were granted (`0x5E8470`) |
| `0x018` | difficulty 1, 3, 5 or 8; damage; time; rounds 0 to 2 for 1, 3 and 5; stage select |
| `0x01D` | screen position x and y, upper and lower gauges, wallpaper; then 3 and 3, unknown |
| `0x024` | ranking: 20 of 48 bytes: name 17, fighter, 12 digits with the last one first, rest unknown |
| `0x3E4` | 20 of 22 bytes: name 17, fighter, a number from 9 down to 3 |
| `0x59C` | 20 of 28 bytes: name 17, fighter, at 20 a number from 1200 down |
| `0x7CC` | who is free: bits `0x30` 11, `0xC0` 27, `0x300` 28, `0xC00` 30, `0x3000` 29, `0xC000` 26 |
| `0x7D0` | the buttons of both players, eight masks each (`0x4A4770`) |
| `0x7F0` | vibration of both, Auto-Save, stereo, narrator, volumes of music, effects and voices |

Whoever has a card in either slot is free as well (`0x405610`).

### Cards, `0x133C` bytes

Version 1, then 30 cards of 164 bytes (`0x5E3CE0`); `c_card` has the fields. A place
without a card has the fighter -1, level 1 and a power of 1000 (`0x2C9E70`). Names are in
code page 932, and what is behind their end is left over from before.

`arika/screens/save_file.py` changes a save by hand, and `save_editor.py` is the window for
it. Open: here nothing raises the count of how often the original game was finished
(`0x381DB0`), which also marks the card with which that was done.

## How it was checked

`tests/save_oracle.py` changes the options in the original and in the model and compares
the settings that both would save, lets the original take ours over, and compares every
file of a new save. `tests/test_save_data.py` runs it. The card itself was checked with
another program (mymcplus 3.0.5), which read and changed ours, and the other way around.

Six saves that the game itself wrote in PCSX2, one of the EU beta and the others of all
three later versions, come back byte for byte when they are read and packed again. Only
the bits of Buu were added where he has a card, as the beta does when it loads. The first
8 bytes of the second page of such a card have no right correction; they are not touched.

The other way around, the EU beta in PCSX2 loaded a card file that was made here, with a
changed character card on it.


`tests/memory_card_oracle.py` runs the four original dialogs beside the model with
random cards, faults, waits and buttons, and with cards that are swapped
meanwhile. The window, texts, sounds, the answer and both Auto-Save flags agree
in every frame of 200 runs, which show all 25 messages. The library that talks
to the card is replaced on both sides.

    python tests/memory_card_oracle.py path/to/SLES_541.61 --runs 50

How the options wait for the dialog is read from the code and was not compared.
