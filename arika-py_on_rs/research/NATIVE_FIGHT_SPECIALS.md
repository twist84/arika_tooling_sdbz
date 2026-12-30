# Special moves

`arika_commands.py` reads the commands, `arika_fighter_specials.py` runs the
moves, `arika_native_special_data.py` has the numbers. From the EU-beta ELF.

## Which moves a fighter has

The class of a fighter fills a list (`0x1EBA30`) from rows of 44 bytes: the
number of the move, what runs it, its rank, up to four commands and which
variant it is. In the game the number is 137 higher; the slots of the motions
are that number plus 100 on the ground and plus 400 in the air. The list is
sorted by rank (`0x1EBAE0`), highest first.

| Where from | How many |
| --- | --- |
| the fighter itself | 4 to 6 |
| its card (`0x1EDD70`) | up to 6 more |
| skills for everybody (`0x49F720`, `0x1EDE00`) | 20, with light and heavy together |

Start-up code writes some of the rows (`0x4DE470` and 16 others).

## Commands

A command is a kind, how to read it, a row of directions and the buttons that
end it (`0x2D22E0`).

| Kind | Meaning |
| --- | --- |
| 0 | directions, then a button in the frame of the last one or later |
| 1 | the same, but the button may come before the last direction |
| 3 | a circle, either way round, from any side |

- Each direction has to be exactly the one that is held. There are 9 frames
  for each, 15 when read slowly (2), and 5 more for one with `0x20`.
- The game never says that a command went wrong. The time runs out, and it
  starts over; 255 more frames may pass until it notices again.
- Also letting go of the button counts, unless `16` asks for a new press.
- `1` wants all the buttons together, `4` counts directions from the opponent
  and not from the camera, `8` also turns up and down.
- Light or heavy is kept with the command that did it (`0x2D22B0`).

Each frame the moves are asked in order (`0x1CBAA0`). The first command that is
complete and may begin wins, and the ones behind it do not see that frame.

## When one may begin

`0x22B0D0`: on the ground, or with ki left in the air; from standing, moving,
dashing, jumping, landing and hovering; after letting go of guard; and out of
a blow or a homing attack up to 10 frames after it began, once it hit
(`0x1CCDF0`). A super costs 80 of the super gauge, an ultimate 240.

Then the fighter is in state 54 (`0x1E29B0`). In the air it hovers from there
on. One that begins just when the fighter is up again, or has stopped
guarding, adds 10 to the super gauge.

## Hits of special moves

- They hurt through a guard, but 70 or 75 percent less (`0x1CCAD0`).
- With `0x8000` they throw everybody as far as the lightest.

## The moves that are there

| Number | Whose | What |
| --- | --- | --- |
| 3, 33 | Goku, Krillin | the Kamehameha; held for longer it gets longer |
| 4 | Goku | a kick on the way up; heavy goes higher and hits five times |
| 5 | Goku | ahead; light dives at the opponent, heavy hops |
| 6 | Goku | 40 health for 64 of the super gauge; never the last of it |
| 9 | Vegeta, Majin Vegeta | a row of blows; Vegeta's ends unless the first hit |
| 12 | Frieza, Cyborg Frieza | to one of four places around the opponent |
| 20 | Gohan | a kick, and when it hits many more |
| 34 | Krillin | an afterimage; dash, jump, home in or go on from it |
| 43 | Android 17, 18 | a kick |
| 104 | Goku | a great Kamehameha; pressing on makes it longer |
| 134 | Goku, Vegeta, Gohan, Trunks | a Super Saiyan for the rest of the round |

`18` of the `88` moves that fighters have without a card are there. The effect
of a move is `eff/eNN/eNNmmm.ebz`, named after its slot on the ground.

## Beams

`arika_beams.py`, after the class at `0x4F3A20`. A beam is a row of points
that starts at the hands. The first flies on (`0x3B3F60`), every eighth frame
another stays behind, and once all pieces are out the last one follows. When
it meets a body, the stage or another shot it stands still and loses a piece
(`0x3B3620`); after the first time the later hits count. Up and down turn its
way by 1.5 degrees a frame, for as long as the move goes on.

## Supers

They cost 80 of the super gauge. All stand still for 50 frames
(`0x2D4C30`, `0x2D54B0`), and commands begun before are forgotten. A Super
Saiyan does 5 percent more with blows, and beams grow thicker.

## Checked

`test_arika_specials.py` compares with the ELF: the table of moves and
commands, each of the 30 commands frame by frame, 160 random beams, and the moves on
the ground, in the air and out of a blow. Random fights with the motions and hits
of the game were equal too; those need the game's files.

## Not there yet

- The other 70 moves: most have a shot of their own, some need more of the
  fighters, such as parries, which look for blows and not for bodies.
- Moves and skills from cards, the camera and the darker stage of supers, the
  messages for a move just in time, and going on from one move into the next.
- The golden light on a Super Saiyan's body; only the hair changes.
