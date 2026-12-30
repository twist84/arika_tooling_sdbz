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
| 4 | Goku | a kick on the way up; heavy goes higher and hits five times |
| 5 | Goku | ahead; light dives at the opponent, heavy hops |
| 6 | Goku | 40 health for 64 of the super gauge; never the last of it |

`eff/eNN/eNNmmm.ebz` is the effect of a move, named after its slot on the
ground. The one of move 6 goes along with the fighter until the move is over.

## Checked

`test_arika_specials.py` compares with the ELF: the table of moves and
commands, each of the 30 commands frame by frame, and the three moves on the
ground, in the air and out of a blow. Random fights with the motions and hits
of the game were equal too; those need the game's files.

## Not there yet

All others: about 100 moves, 75 of them with shots of their own, the
supers and ultimates with their camera, moves and skills from cards, the
messages for a move just in time, and going on from one move into the next.
