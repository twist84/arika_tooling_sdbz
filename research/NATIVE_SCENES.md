# The scenes around a match

`arika_rules::scene_script` reads and runs the scripts and `arika_rules::scene_camera`
moves their camera and veil (both in `arika-rs/arika_rules/src/`);
`arika/fight/scene_script.py` splits a file into its scripts, `arika/fight/scenes.py` does
what the scripts call and keeps the order of the scenes, and `arika/fight/fight.py` shows
them.
`tests/scenes_oracle.py` runs the interpreter and the camera functions of the EU-beta
ELF on the same files, and `tests/test_scenes.py` compares the cameras, fades
and hidden fighters in every frame.

## Files

`spt/stg/stgNN00.spt` shows a stage, `spt/fgt/defNN.spt` the entrance of a
fighter, `winNN.spt` its victory and `lse00.spt` anybody beaten. `spt/ply/` has
throws and special moves in the same format.

A file is a count, that many sizes, then the scripts. After a header of 28 bytes
follow tokens: a byte and 32 bits.

| byte | 32 bits |
|---:|---|
| 0 | a float |
| 1 | the length of a string that follows, with a zero |
| 2 | a function in the low half; the high half counts bytes that follow |
| 3 | a variable; `0x1xxxx` holds a string |
| 4 | a sign: `: = ( ) , + - * / { } < > &`, `==`, `!=`, `<=`, `>=` |

So it is compiled C without its semicolons. Functions 6 to 9 begin the sections
once, begin, every frame, and end. The third goes on as long as it *returns*
(function 10); reaching its end finishes the scene (`0x2DF2D0`).

## Functions

The list is made at `0x2F9CF0`; these are used by the scenes above.

| function | does |
|---:|---|
| `14` | tells whether a flag is set: how the winner cheers |
| `19` | takes the camera from the match, or gives it back |
| `1B`, `1E` | eye and target: beside whom, x, y, z, in how many frames |
| `1C`, `3D`, `3E` | view angle, roll, and a sway that is always 0 |
| `1F`-`21`, `22`-`24`, `3F`-`41` | curves of eye, target, and roll with angle |
| `25`, `26` | play a motion; is it over |
| `27` | carry a fighter somewhere: 3 flies away |
| `37`, `39` | a random number; the frames that went by |
| `3B`, `3C` | cover or uncover the picture; is that done |
| `46`, `48` | the name of a fighter, at its head or as it stands |
| `47` | show or hide a fighter |
| `18`, `1A` | a button; is a part of the camera done: 29 may be looked at |
| `4A`, `4B` | is a voice over; let the picture tremble |

Beside `W` a place is in the world, beside `1P` it turns with a fighter around
its head, and beside `1PF` around its middle.

The camera (`0x2B0E20`) moves each of its parts in equal steps; roll and angle
begin a frame later than eye and target. Curves are Bezier pieces through all
points, with handles from the points next to them (`0x30B3D0`).

## Order

- App 19 uncovers the stage in 15 frames and writes SKIP. A button, or 15 frames
  before the length at `0x4B2540`, covers it again.
- App 18 (`0x3E42D0`) shows player 1, then player 2: action 55, the other one
  hidden. A button covers the picture in 5 frames.
- After the last round the picture is covered in 15 frames. Both get a place at
  `0x485DF0`; the winner is shown with action 232 or 233, while WINNER is
  written for 260 frames (`0x3E5160`, `0x1EBFB0`).
- Against the machine it is always the player who is shown, under YOU WIN, or
  under YOU LOSE with action 235 and the camera of `lse00` around it.
- Which way a winner cheers belongs to what it says, see below.

## The last match

Two scenes are not scripts but code of stage 7 (`arika/fight/last_fight.py`). State 59
runs both; the stage does what flag `0x20000` or `0x40000` at its `+4` asks for.

- **Cell arrives** (app 16, `0x2924E0`) in the place of the stage and both
  entrances, before the last match of the original game. He floats above, clears the
  ground with ten blasts, comes down and speaks (`ply/p22/voi/enter`).
- **The ending** (app 17, `0x294EC0`) after that match is won. He speaks four times
  (`voi/ending`, lips from the fourth group), and blows up while the other one gets
  away. A second later the credits roll while the camera looks around (`0x4B3740`).

Each goes from one camera film to the next (`0x1C61D0`): keys of the eye, of what it
looks at, of how it leans and of its angle. The eye and the target bend through four
keys at a time (`0x1C1030`). What moves goes straight from key to key, but takes only
one key further in a frame (`0x291730`). The meshes are in `stg/se07`.

The ten blasts (`0x2919B0`) are ordinary shots of record `0x4AD8C0`, and meet what
all shots do (`NATIVE_FIGHT_BLASTS.md`). The hit comes from Cell's motion 57, 2:
spark 23 and 200 damage, more than the 130 hit points of a tank. Seven break one
(`NATIVE_STAGE_BREAK_EFFECTS.md`), with the dust of `NATIVE_FIGHT_BREAKS.md`; three meet a wall. Only
the first few are near enough to what the camera looks at to be heard. The code puts
the tanks back only for another try and the next opponent of Z Survivor
(`0x23F850`), so they stay broken in the match.

Chi-Chi gets away on the flying nimbus (`eff/e10/e10401`, `arika/fight/nimbus.py`). In a
fight it comes when she begins to hover (`0x327630`) or a special move in the air
(`0x327660`), and fades once she does not hover.

Only after Chi-Chi's victory does the picture tremble in the ending, when she is
gone (`0x296038`). `tests/last_fight_oracle.py` runs the original code beside ours.

## How the picture trembles

`arika/fight/tremble.py`: `0x2B0380` starts one of seven rows (`0x48F2D0`) with a
strength. Each frame takes the next value (`0x2B5A10`), and the eye and the target
move by it, up or sideways. Row 3 goes on until `0x2B0390`. The entrances
of 2, 3, 26, 29 and 30 and the victories of 10, 11, 27 and 30 ask for it. In fights
a hit does by two of its flags (`0x30E7D0`): `0x20000000` row 2 at 0.75, `0x40000000`
row 0 at 1.125, both row 1 at 0.75. So does who hits a wall (row 1) or the floor
(row 0), who lands hard, the throws of 16, and a knockout most of all (`0x2D5220`,
row 2 at 3). `tests/fighter_oracle.py` compares them in each frame. Two more belong to
moves of cards, one to a guard with a card (`0x1F0D80`).

## What is said

`ply/pNN/voi` has the lines, one in each file. `0x1F5870` picks three when the
match loads: for the arrival, a victory and a defeat. They depend on the opponent
and on luck; `arika/fight/native_speech_data.py` has all of them, `arika/fight/speech.py`
picks. Nine files are never picked.

A line begins in the third frame of an entrance (`0x1ECAD0`), a cheer (`0x1EC0E0`)
or a defeat (`0x1EC580`): one frame each to forget the last one, to load, and to
begin. The game may take longer to load it. It comes from the middle, as loud as
the voices are. Function `4A` lets an entrance wait for its end, and leaving the
scene cuts it off (`0x1F5840`).

The lips follow a program of `ply/pNN/pNN.ani` (`0x1E60A0`); its first three groups
belong to the arrival, a victory and a defeat. Which one it is comes with the line.
At other times the eyes blink (`0x1E6550`), also in a fight.

The music of the entrances (`sqm/knrn`, or `sqm/boss` before the last opponent)
begins when all is loaded (`0x3E6C8C`), that of the stage with the first round,
and that of the winner with its words. Who loses against the computer hears none.

## Different here

- The game wants its button 0x10 for scenes, and only that of the player who
  arrives. Here any button of either does it.
- Fighter 29 cannot be looked at from closer with the shoulder buttons.
- After the scene the same match begins again, without the scenes before it.
- When both win the last round there is no scene, only DRAW GAME; how the game
  goes on was not traced.
- Stages 3 to 5 have another place for the winner once they are broken, which
  they never are here.
