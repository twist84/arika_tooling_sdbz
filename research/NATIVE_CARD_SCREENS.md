# Character card screens

The main menu leads to several screens that share one set of parts: the save's
character cards, a message window, a heading and a corner cursor. They run
inside the editor's **Main menu** tab. Addresses are from the EU beta
`SLES_541.61`.

## Using them

1. Open INFO.DAT + GAME.DAT and go to **Menu > Main menu**.
2. Pick an item and press Enter on the picture, or **Confirm route**.
3. Arrows move, Enter confirms, Escape goes back, S is the Select button.
4. On the character select Space is Start, and **Player 2** sends the keys and
   buttons to the second controller.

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
  `arika/screens/native_card_data.py` were told from the faces.

## Dragon Summoning (app 44, `0x41D230`)

- Cards without all seven balls are dark and refuse to be chosen (`0x341940`).
- A chosen card is asked about once more, with "No" selected first.
- "Yes" fades out to app 43 (`0x402550`), the wish scene: `NATIVE_WISHES.md`.
- Select closes the window and opens the memory card dialog
  (`NATIVE_MEMORY_CARD.md`).

## Character select (app 10, `0x3F5620`, and app 11, `0x3FAEF0`)

Original, Z Survivor, Versus and Training all open app 10. It draws the
background and runs app 11 on top, the grid of fighters:

- With cards in the save, each player first picks a card or goes on without
  one. A card brings its fighter, its costume and its skills. The question
  that follows can also show those skills and their commands.
- Six fighters are locked in a new save and stay question marks.
- Start changes the costume, or lets the other player join in Original.
  Versus always has two players. In Training one player picks both fighters.
- Versus adds a panel for the handicap and the stage.
- Z Survivor needs a card and says so when the save has none (`0x3FCC30`). With
  two players both of them move that one window, so it moves twice as fast.
- Select puts everything away and opens the memory card dialog.

The pictures are in `dis/d02.pix`. Its first 49 are the same as those of
`dis/custom.pix`. The save's skill names and commands are in
`arika/screens/native_skill_data.py`.

**Not reproduced:** the rows of wins and losses on a card's panel, and what a
chosen fighter says.

### The fighters behind the grid

App 10 shows whom each player stands on in 3D (object `0x3ECDA0`).
`arika/screens/native_stands.py` knows who is there, `arika/screens/stands_view.py` draws.

- The screen has files of its own: `ply/pNN/pNNasel.mdl` to `jsel` for the ten
  costumes, and `pNNsel.pmt` with one motion of 130 frames for each player.
- A model comes after 31 frames on the same fighter and costume (`0x3ECF70`),
  at once for who is chosen (`0x3EF0D0`). Only one is read at a time. The old
  one stays until then, but is hidden on a question mark (`0x3FCF80`).
- State 57 (`0x1DB4C0`) leans each by 0.07 and turns it to the middle by the
  table at `0x47BC50`. The chest stays at the place in `0x47BCD0`, whatever the
  motion does; the second player's side is mirrored.
- The camera (`0x2B0780`) is at (0, 8, 60), looks at (0, 10, 0), and sees 30
  degrees.

`tests/select_oracle.py` also compares who stands there, how long somebody is waited
for and what is hidden. It showed that the costume of a chosen fighter was one
too high (`0x1F3470` takes one off): everybody wore the second one.

## Stage select and opponents (apps 13, `0x3F66C0`, and 12, `0x3F5EC0`)

- When a second player joined in Original, the stage select follows. The second player picks. Up and down
  switch two of the stages to their night version, and the question mark draws
  one: whichever is lit, in one case of four at night. The code still has
  parts of a 32 second clock (`0x2C4F8C`), but nothing advances it.
- One player in Original gets the map with seven opponents. The next one turns over.
  Start skips ahead.
- Z Survivor, Versus and Training skip both: their apps end at once, and
  Versus has the stage on its panel.
- A stage and an opponent (`LAST_STAGE`, and those in `LOCKED`) have to be
  unlocked first.

The opponents and stages of the game for one player are drawn by lot before
this screen. The editor draws its own, so they only stand in for a real run.
After these screens the match starts (app 14 or 15), which is where the editor
returns to the main menu.

## Customize (app 45, `0x409930`)

A menu of three lines (`0x40E2D0`) with a screen behind each. The pictures are
in `dis/custom.pix`.

- **Create Character Card** (`0x40CF30`): choose one of the two saves, then a
  fighter, then a name on the card's own keyboard (`0x352E70`). An empty name
  becomes the fighter's, and the names in `msg/key.txt` are refused. The new
  card gets sixteen digits drawn at random. A save holds 30 cards; a full one
  says so.
- **Erase Character Card** (`0x41C2B0`): choose a card from either save and
  confirm. The save dialog follows for each save that lost a card.
- **Character Customization** (`0x416040`): choose a card, then one of six
  lines. What changed is offered for saving on the way out.

The large sheet that slides in with a card is `0x3559D0`. The editor keeps the
created and erased cards until it closes. The dialogs that follow are in
`NATIVE_MEMORY_CARD.md`. The 3D fighter beside the sheet is not reproduced.

### Changing a card

- **Skill Tree** (`0x3669E0`): rolls through the fighter's tree. Skills that
  are not known yet stay question marks.
- **Train New Skill** (`0x417550`): only for cards below level 5, for a full
  gauge or a rank. A fork in the tree lets the player choose; else the next
  skill arrives by itself. At level 5 the tree is done.
- **Skill Inheritance** (`0x417C60`): only for cards of level 5 and up. Another
  grown card, of another fighter, passes on its fighter's one technique or the
  last of its system skills. Each kind has one place, so a second one replaces
  the first. Two system skills, 7 and 10, are never passed on.
- **Special Skills**, **Change Color**, **Player Name**: the description of each
  skill, the costumes the card has, and the keyboard with the old name.

Quirks of the original that the model keeps: replacing the inherited skill
number 0 does not ask first, a card with nine skills draws the ninth at the
corner of the others, and an odd last letter is missing on the small card.

`arika/screens/native_skill_tree_data.py` has the trees and the lines between their
rows, read out by running `0x368430` for each kind of branch.

## How it was checked

`tests/native_app_oracle.py` starts an app of the original ELF in the repository's
R5900 interpreter. Each screen's oracle feeds the same random cards and buttons
to it and to the Python model. Every sprite, text line, sound and fade value of
every frame must agree, and so must the screen that follows.

    python tests/summoning_oracle.py path/to/SLES_541.61 --runs 8
    python tests/select_oracle.py path/to/SLES_541.61 --runs 8
    python tests/select_stage_oracle.py path/to/SLES_541.61 --runs 8
    python tests/skill_tree_oracle.py path/to/SLES_541.61
    python tests/customize_oracle.py path/to/SLES_541.61 --guided --runs 8
    python tests/customize_oracle.py path/to/SLES_541.61 --line 1 --runs 8
    python tests/customize_oracle.py path/to/SLES_541.61 --line 2 --runs 8

`--guided` looks at the model to walk through the menu of a card; both sides
get the same buttons. The checks cover the drawing commands. How the console blends them is not
part of them.
