# Options menu (app 46)

The seventh main-menu item starts `CAppOptionModeMain`. Its pages are now
reproduced in `arika_native_options_menu.py` and run inside the editor's
**Main menu** tab. Addresses are from the EU beta `SLES_541.61`.

## Using it

1. Open INFO.DAT + GAME.DAT and go to **Menu > Main menu**.
2. Pick OPTIONS and press Enter on the picture, or **Confirm route**.
3. Arrows move and change values, Enter confirms, Escape goes back. S is the
   Select button. On Layout, hold U (upper) or L (lower) with up/down.

The row that appears above the layer toggles has the same buttons for the
mouse, a switch that sends input to controller 2 (Key Config has a window for
each player), and **Extras unlocked** for the wallpapers and narrators that a
fresh save does not have. Settings last until another archive is opened;
nothing is written to a save.

## What was recovered

| Page | Class code | Contents |
| --- | --- | --- |
| Options | `0x335310`, `0x339C40` | seven rows, help line |
| Game Options | `0x33A220` | difficulty, damage, rounds, time, stage select, wallpaper |
| Key Config | `0x334D00`, `0x3340E0` | two windows, eight buttons, vibration |
| Sound Options | `0x33AE50` | speakers, narration, three volumes |
| Monitor Options | `0x34A720` | opens the two pages below |
| Screen Position | `0x34AA30` | -20 to 20 in both axes |
| Layout | `0x387C70` | -20 to 20 for the upper and lower gauges |
| Save/Load | `0x358810` | save, load, auto-save |

- Pages share one life cycle (`0x333920`): open over five frames, run, close
  over five frames, then hand over (`0x1BF6F0`). A page ignores input for its
  first two frames.
- Windows are nine sprites around a stretched middle and grow from their
  centre line (`0x337D50`). Text is laid out in 24-unit cells, half for ASCII.
- The heading slides in over ten frames and out over five (`0x3A2470`). Monitor
  Options updates it a second time each frame, so there it moves twice as fast.
- Values that differ from the default are orange; bars turn from green to
  yellow. A row with a single choice is grey and rejects input.
- The app itself (`0x4192C0`) waits for a fade, starts the list at (32, 96) and
  fades over 15 frames when it ends.
- The English text on Screen Position and Layout is wider than its window.
  That is how the beta draws it, not an error of the preview.

## How it was checked

`options_menu_oracle.py` runs the original menu code in the repository's R5900
interpreter next to the Python model. Both get the same random button presses,
and every sprite, text line, sound and event of every frame must agree.

    python options_menu_oracle.py path/to/SLES_541.61 --frames 300

`test_arika_native_options_menu.py` does a shorter run when
`SDBZ_EU_BETA_ELF` names the file.

## Not reproduced

- **Ranking** (app 47): choosing it reopens the list with a note.
- The memory card dialogs behind Save, Load and leaving the menu.
- The fighter gauges that the Layout page shows behind its panel.
- The effect of the settings: screen offsets, volumes and key assignments are
  stored but nothing else in the editor reads them. Sounds are not played.
- The fade is drawn in black, and text is drawn over all sprites. The fade's
  colour and the font's place in the console's depth order were not traced.
- Holding a direction repeats at the keyboard's rate, not the game's.
