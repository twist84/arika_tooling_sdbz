# Options menu (app 46) and Ranking (app 47)

The seventh main-menu item starts `CAppOptionModeMain`. Its pages are now
reproduced in `arika_native_options_menu.py`, the Ranking screen it opens in
`arika_native_ranking.py`, and both run inside the editor's **Main menu** tab. Addresses are from the EU beta `SLES_541.61`.

## Using it

1. Open INFO.DAT + GAME.DAT and go to **Menu > Main menu**.
2. Pick OPTIONS and press Enter on the picture, or **Confirm route**.
3. Arrows move and change values, Enter confirms, Escape goes back. S is the
   Select button. On Layout, hold U (upper) or L (lower) with up/down.
4. On Ranking, Escape goes back and holding L runs it at twice the speed.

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

## Ranking

`CAppOptionRanking` (`0x41BF70`) adds fades and the Cancel button to
`CAppRankingBase` (`0x419710`), which holds the table.

- Twenty entries slide in from the right, the last place first: half a second
  apart, then a second apart for the top four (`0x419948`). Each slides for a
  third of a second and drops to its line at 100 units a second (`0x419AD8`).
- Places 11 to 20 have no line. They fall off the bottom and stay hidden, so
  the finished table shows ten. The first place lands after about 11 seconds.
- The first three places have taller strips with yellow scores. A score has up
  to twelve digits, is right aligned and gets commas (`0x41A410`).
- A save without scores holds ten names twice, from 100,000 down to 5,000 in
  steps of 5,000 (`0x4B3F30`, `0x4E28A4`). The editor shows these.
- The button with mask `0x200`, on either controller, doubles the speed
  (`0x41C200`).
- The app sets up two arrow pictures and blinks them, but its drawing code
  (`0x419D40`) never submits them, so nothing appears.
- Options fades out before the screen and in again after it, and returns to
  the Ranking row (`0x4193E0`, `0x4194AC`).

## How it was checked

`options_menu_oracle.py` runs the original menu code in the repository's R5900
interpreter next to the Python model. Both get the same random button presses,
and every sprite, text line, sound and event of every frame must agree.

    python options_menu_oracle.py path/to/SLES_541.61 --frames 300

`ranking_oracle.py` does the same for Ranking, including the fade, with the
fresh scores and with random names, fighters and scores.

    python ranking_oracle.py path/to/SLES_541.61 --runs 3

`test_arika_native_options_menu.py` and `test_arika_native_ranking.py` do
shorter runs when `SDBZ_EU_BETA_ELF` names the file.

## Not reproduced

- Ranking shows the fresh scores only: nothing is read from a save, and the
  code that enters a new score (`0x41B670`) is not reproduced. The time the
  disc needs to load the screen is left out.
- The console's own rounding differs slightly from the interpreter's, so a fade
  or a row may be one frame off on real hardware. The 50 Hz mode has a taller
  picture (`0x41F090`), where falling entries disappear a little later.
- The fighter gauges that the Layout page shows behind its panel.
- The memory card files. The dialogs behind Save, Load and leaving the menu work
  on made-up cards (`NATIVE_MEMORY_CARD.md`).
- The effect of the settings: screen offsets, volumes and key assignments are
  stored but nothing else in the editor reads them. Sounds are not played.
- The fade is drawn in black, and text is drawn over all sprites. The fade's
  colour and the font's place in the console's depth order were not traced.
- Holding a direction repeats at the keyboard's rate, not the game's.
