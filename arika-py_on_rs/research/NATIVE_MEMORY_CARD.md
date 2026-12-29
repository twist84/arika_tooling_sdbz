# Memory card dialogs

Loading and saving on the EU beta `SLES_541.61`, as the options, the character
select, Dragon Summoning and Customize open them. `arika_native_memory_card.py`
holds the dialogs; `arika_memory_card_preview.py` holds the made-up cards.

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

Nothing is read from or written to a file. The cards last until the editor
closes.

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
- Writing real memory card files.
- The character select shows the first save only. A save read from slot 2 is
  listed in Customize.
- Fighters and other extras that a loaded save unlocks (`0x405610`).

## How it was checked

`memory_card_oracle.py` runs the four original dialogs beside the model with
random cards, faults, waits and buttons, and with cards that are swapped
meanwhile. The window, texts, sounds, the answer and both Auto-Save flags agree
in every frame of 200 runs, which show all 25 messages. The library that talks
to the card is replaced on both sides.

    python memory_card_oracle.py path/to/SLES_541.61 --runs 50

How the options wait for the dialog is read from the code and was not compared.
