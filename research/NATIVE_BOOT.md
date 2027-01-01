# From power-on to the main menu

**Boot game** plays the screens before the main menu in the main menu's place,
and then the menu itself. `arika/boot/native_boot.py` holds one class for each app of
the EU beta `SLES_541.61`; `arika/boot/boot_preview.py` shows them.

## Using it

1. Open INFO.DAT + GAME.DAT and go to **Menu**. Press **Boot game**.
2. It goes on by itself. A key hands the current screen over to you: arrows
   move, Enter chooses, Enter or Space is Start. Untick **By itself** to do
   everything yourself.
3. **Skip** ends the current screen, **Restart** begins again, **Main menu**
   goes straight there.
4. In the main menu Escape goes back to the title, as in the game.

The other tabs still show each screen alone. Their tools are behind
**Details**.

The opening movie is not in GAME.DAT. Keep the disc's `MOVIE` folder beside
INFO.DAT and it plays after the logos; without it the title follows at once. Qt
decodes it.

## The order

| App | Class | Screen | Asks for |
| ---: | --- | --- | --- |
| 5 | `CAppMonitorSelect`, `0x41ECA0` | 50Hz, 60Hz, TEST, To Game | 1 at `0x41F070` |
| 1 | `CAppWarning`, `0x3FA9A0` | health warning | 6 at `0x3FADA4` |
| 6 | `CAppDemoMain`, `0x3E03E0` | none; runs the next two | 3 |
| 4 | `CAppLogoMain`, `0x41E620` | three logos | (child of 6) |
| 7 | `CAppDemoMovie`, `0x3E1BD0` | opening movie | (child of 6) |
| 3 | `CAppTitleMain`, `0x3F7150` | title, PRESS START BUTTON | 42 at `0x3F786C` |
| 42 | `CAppMenuMain`, `0x3FDD60` | main menu | 3 when cancelled |

- That app 5 comes first is read from this chain: nothing else asks for it. The
  code that starts it was not traced.
- The logos are Bandai Namco Games, Crafts & Meister and Sofdec/ADX. The last
  one is the picture that the editor used to call the title screen. App 2
  (`CAppCRISofdec`) shows it too, but no code asks for app 2.
- The health warning has its own app. The editor used to go from the video mode
  straight to the logos.

## Fades

`0x2C0C90` picks the colour: 0 black, anything else white. `0x2C08A0(1|2,
frames, from)` uncovers or covers.

- The health warning leaves to white; the first two logos come from and go to
  white, the last one ends in black.
- Start covers the title in white within three frames, then the title comes back
  and fades to black over fifteen (`0x3F79A0`).
- The main menu fades in over fifteen frames (`0x3FDFE0`).

## Not reproduced

- The card demo (app 8) and the demo fight (app 9) after twenty seconds at the
  title. The title comes back instead.
- The search for a save on the memory cards before the health warning
  (`0x405AE0`). It draws nothing in the model.
- Which narrator says the title's line. The model always takes the same one, and
  the editor plays no sound.

## How it was checked

`tests/boot_oracle.py` runs apps 5, 1, 4, 7 and 3 of the original beside the model, alone
and with random buttons. Sprites, texts, sounds, the fade and its colour, and
the next app agree in every frame.

    python tests/boot_oracle.py path/to/SLES_541.61 --runs 6

## What the demo app runs

App 6 keeps the number of its next part (`+0x29`) and goes on where it stopped:
logos (4), movie (7), card demo (8), demo fight (9), and from the start
(`0x3E0864`). The movie and the fight end the round (`0x4FE39C`): after the
movie comes the title, after the fight app 6 itself. Start in the logos skips
only the one on show; in the movie it leads to the title. The movie ends after
83 seconds, when it is over or with Start, in fifteen frames to white
(`0x3E1DF0`).
