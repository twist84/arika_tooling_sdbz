# Character card screens

The main menu leads to several screens that share one set of parts: the save's
character cards, a message window, a heading and a corner cursor. They run
inside the editor's **Main menu** tab. Addresses are from the EU beta
`SLES_541.61`.

## Using them

1. Open INFO.DAT + GAME.DAT and go to **Menu > Main menu**.
2. Pick an item and press Enter on the picture, or **Confirm route**.
3. Arrows move, Enter confirms, Escape goes back, S is the Select button.

A fresh save has no character cards, so the row above the layer toggles offers
**Example cards**. They are made up for the preview. Switch them off to see
what a fresh save shows. Nothing is written to a save.

## Shared parts

| Part | Code | Notes |
| --- | --- | --- |
| Cards | `0x5E3CE0` | 30 cards of 164 bytes; fields in `c_card` |
| Message window | `0x345D70` | grows over ten frames; questions, timed and plain messages |
| Heading | `0x342D90` | slides in over ten frames |
| Corner cursor | `0x351C00` | turns in and out over 25 frames, pulses when a card is chosen |
| Card panel | `0x347570` | face, name, power, rank bar, skill places, Dragon Balls |
| Background | `0x2C1580` | one picture rolls behind another, once round in 1080 frames |

- Card names are up to eight full-width letters.
- A card below level 5 has the NEW badge and a fixed number of skill places by
  fighter (`0x1EF4D0`). Later cards have the star, and only the places their
  skills use (`0x2C7890`).
- The rank bar fills towards 1800 points, or fewer for a young card, which
  depends on the fighter and the rank (`0x2C6E60`).
- The game keeps fighter numbers with the cards, not names. The names in
  `arika_native_card_data.py` were told from the faces.

## Dragon Summoning (app 44, `0x41D230`)

- Cards without all seven balls are dark and refuse to be chosen (`0x341940`).
- A chosen card is asked about once more, with "No" selected first.
- "Yes" fades out to app 43 (`0x402550`), the wish scene. That one is a 3D
  stage with Shenron and is **not reproduced**: the preview says so and returns
  to the main menu.
- Select closes the window and opens the memory card dialog, which is not
  reproduced here either.

## How it was checked

`native_app_oracle.py` starts an app of the original ELF in the repository's
R5900 interpreter. Each screen's oracle feeds the same random cards and buttons
to it and to the Python model. Every sprite, text line, sound and fade value of
every frame must agree, and so must the screen that follows.

    python summoning_oracle.py path/to/SLES_541.61 --runs 8

The checks cover the drawing commands. How the console blends them is not
part of them.
