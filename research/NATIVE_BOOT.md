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
| 6 | `CAppDemoMain`, `0x3E03E0` | none; runs the next four | 3 |
| 4 | `CAppLogoMain`, `0x41E620` | three logos | (child of 6) |
| 7 | `CAppDemoMovie`, `0x3E1BD0` | opening movie | (child of 6) |
| 8 | `CAppDemoMain`, `0x3E2160` | the ranking | (child of 6) |
| 9 | `CAppDemoPlay`, `0x3E0DF0` | a fight of two computers | (child of 6) |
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

## When nobody presses Start

After twenty seconds at the title app 6 goes on with its third part. It draws the stage and two
fighters (`0x3E0B80`), loads them behind the loading screen, and then shows:

1. The ranking (app 8, `0x3E2160`): the same class as in the options menu (`0x419710`), so this is
   no demo of cards. It leaves five seconds after the first place has landed (`0x3E25D0`).
   It lies over the stage of the fight, without fighters, while the camera flies through it by a
   script of its own (`spt/stg/titNN00.spt`, table `0x4B2600`, the sixth kind at `0x3EFD30`); the
   bars of the ranking are half clear for that. The music of the stage plays already.
   `arika/boot/title_ranking.py`, `c_behind_the_ranking` of `arika/fight/scenes.py`
2. A fight of two computers (app 9, `0x3E0DF0`, `arika/fight/demo.py`) for twenty seconds, between
   two fades of one second. After it the logos come again.

Start in either leads to the title, in white (`0x3E2600`, `0x3E19E0`).

| Of the fight | |
| --- | --- |
| stage | 1 to 7 or 9 (`0x4B2360`) |
| fighters | two of 1, 2, 3, 4, 5, 9, 12, 23 and 25, with 24 and then 10 once they are free (`0x4B2420`) |
| what they know | one of the first six cards of an opponent (`0x1CAB50`) |
| at first | 100 of 250 health, and a full super gauge that stays full (`0x3E17F0`) |
| nobody goes down | flag `0x800` of a fighter (`0x1D0750`) |
| on the picture | no gauges or clock, only GAME OVER of `d00t0101`, as in an arcade (`0x3E1900`) |

`tests/boot_oracle.py` compares the ranking in every frame, and the fades and words of the fight;
`tests/test_scenes.py` the way of the camera behind the ranking, for all stages.
The fight itself is the one of the other matches. Open: how skilled both are. Here it is as the
first opponent of the original game, by difficulty. At the end the original also lets the music
fade (`0x3E1360`); here it stops with the picture.
