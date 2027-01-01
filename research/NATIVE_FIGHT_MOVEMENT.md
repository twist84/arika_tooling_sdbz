# How fighters move in a match

`arika/fight/fighter.py` plays standing, walking, jumping, falling and turning around
one frame at a time. `tests/fighter_oracle.py` runs the original code of the EU-beta
`SLES_541.61` on two fighters beside it and compares the state, the place, the
angle, the speed and the action in every frame. Matches of 400 frames with all
18 fighters, buttons held at random, an edge to fall from and fighters who
start on top of each other are equal in all 36 states they reach. After each
compared frame the model takes over the original's 32-bit numbers, so that
rounding does not add up.

## States

A fighter is in one of 76 numbered states (`+0x538`). Each is an object of one
word, its class; start-up code after `0x4D8000` fills them in, and `0x49C8B0`
lists them. The methods of a class:

| Offset | Does |
| --- | --- |
| `+0x0C` | enter (from `0x1CBD10`, which changes the state) |
| `+0x10` | update: moves the fighter |
| `+0x14` | leave |
| `+0x1C` | which state follows if this one is wanted now; -1 for none |
| `+0x20` | choose: asks a list of states in turn, the first answer wins |

| State | Is | Class |
| --- | --- | --- |
| 0 | stand | `0x4E4950` |
| 1-8 | walk: ahead, back, up, down, then the four between | `0x4E4CE0` |
| 9, 12, 15 | crouch before a jump ahead, back, straight up | `0x4E4BF0` |
| 10, 13, 16 | in the air | `0x4E4BC0` |
| 11, 14, 17 | land | `0x4E4B90` |
| 67-75 | the same nine for the higher jump, with "up" held | |
| 35 | fall from an edge | `0x4E4920` |
| 52 | turn around on the spot | `0x4E4CB0` |
| 55 | recover after landing | `0x4E4C50` |
| 18, 19 | dash ahead, back | `0x4E48C0` |
| 20, 21 | dash around the opponent, up or down in the picture | `0x4E48C0` |
| 32 | begin to hover, then state 0 | `0x4E4770` |
| 34 | jump down while hovering | `0x4E47A0` |
| 43 | guard | `0x4E4AD0` |
| 53 | strike | `0x4E4710` |

22-25 are more dashes. 26 and 27 (guard with an attack button), the Homing Attack
of the command list, stand in `NATIVE_FIGHT_HOMING.md`. 46 (back, then ahead with guard) stands in
`NATIVE_FIGHT_BLASTS.md`, 49 (a grab) in `NATIVE_FIGHT_THROWS.md`.

`+0x540` tells whether one stands (0), jumps (1) or hovers (2). Hovering
fighters use the same states with actions 300 further on.

## A frame

`0x1CEED0`, for each fighter:

1. `0x1D86A0` stores the buttons five times: as held, and with left and right,
   or also up and down, exchanged when the camera is behind (`+0x520` flag 2)
   or the back is turned to the opponent (flag 1).
2. The state chooses, and the state (perhaps a new one) updates.
3. `0x1CB6E0` adds the speed (`+0x2D0`) to the place, then the pull of
   `+0x2F0` to the speed. Nobody gets further than 100 from the opponent or
   higher than 250.
4. `0x2FFE90` looks for the floor.

When both have moved:

5. `0x2AC440` pushes them apart: who is closer than both bodies are wide (3.7
   each for most) goes half of the overlap.
6. `0x1D0E60` looks for walls, and for the floor a second time.
7. The camera moves, and `0x1D07F0` checks who has the back turned.

The order of 5 to 7 follows from what they need; the order in which the game
visits these objects was not traced.

## Dash, guard and ki

Guard is `0x80`, jump `0x200`. A dash follows (`0x1DC530`)

- when a direction is pressed twice (`0x1D8380`): let go within 14 frames and
  pressed again within 14 more, without guard held; or
- when jump and guard are pressed together, at most a frame apart, or guard
  while jump is held. The held direction counts; without one it goes ahead.

It costs 20 ki, one bar, and needs as much. Ahead it lasts 18 frames at 1.93 and
ends within 5 more, back 18 frames at 1.3 and stops at once. To the side one
circles the place where the opponent was at the start, in 15 frames: by 75
degrees from 10 away, by 18.75 from 100 away. One may dash from standing,
walking, guarding, crouching and in the air, not from a dash. An air dash ends
hovering, or falling when no ki is left.

The guard (`0x1DFA30`) holds as long as its button, and turns to the opponent
only when it begins. What it does against a hit is in `NATIVE_FIGHT_HITS.md`.

In a jump one hovers from the seventh frame on by pressing jump or guard, with
any ki left. Hovering costs 0.14 ki a frame, walks 1.8 times as fast as the
table says, bobs by 0.71 while standing still, and ends by jumping down, by
walking onto a floor or when the ki is gone.

Ki grows by 0.381 a frame again 45 frames after the last cost. Most have four
bars, Chi-Chi and Videl five, Android 16 three (`0x49FE70`).

## Blows

`0x100` strikes light, `0x40` heavy. State 53 asks for one of 20 kinds
(`0x1CD1B0`); each is an object of its own at `+0x75C`, by default from
`0x49CA00`.

| Kind | When | Action |
| --- | --- | --- |
| 0, 1 | light, heavy | 200, 201 |
| 4, 5 | a ki blast: ahead has been held for 1 to 10 frames, and nothing else | 210, 211 |
| 6, 7 | during a dash; goes on with its speed, turning 2 degrees a frame | 205, 206 |
| 8-15 | the same eight while hovering | 300 more |
| 16, 17 | in a jump; lands into state 11 | 800, 801 |

2, 3, 10, 11, 18 and 19 seem to follow a blow against a guard. A blow is over at
a frame that depends on the fighter (`0x49FC70`) or with its action.

A blow moves the fighter by the bone `Trans` of its motion (`0x1D0FA0`): every
frame by as much as the bone moved, times the size of the fighter, in the
direction it had when the action began or last turned. When the action is over,
the last step repeats until the next action.

Most fighters have their own class for some kinds, with strings of blows. A
string waits for buttons in an order (`0x2D3730`) and looks during certain
frames how many of them came. `arika-rs/arika_rules/src/strings.rs` has them as a table:
after a light blow of 2-5, 9-12, 22-24, 26-28 and 30, after a heavy one of 3-5,
10, 12, 22, 23, 26, 27 and 30, and Goku's (`0x3194C0`) after a light one. 25 and
29 have none. 11 has those of 9, 30 those of 3, and 27 the light one of 5 and
the heavy one of 12.

Some do more than follow the table (`arika-rs/arika_rules/src/blows.rs`):

- Goku leaps over the opponent (`0x31A1D8`), and with heavy kicks on the way
  down. His body turns over by 24 degrees a frame (`0x31A390`), on top of the
  motion, which only holds him curled up. 26 turns by 17.1 in his leap
  (`0x35CCBC`). Both are upright again when they strike, land or are hit.
- 9 and 11 appear 30 further on (light, heavy, heavy; `0x2D7858`), and their
  heavy blow after a dash waits while heavy is held (`0x2D7CB0`).
- 12 leaps at the opponent, up to 30 degrees aside, up or down (`0x2EA210`), and
  with 27 goes round the opponent with up or down (`0x2E9198`).
- 22 holds the third heavy blow as long as heavy is held, up to frame 56, or
  calls it off with guard (`0x2EEA84`).
- 26 leaps with jump (`0x35CB64`) and may strike, dash or hover on the way down.
- 3 and 30 cannot hover right after a blow in the air (`0x31F020`).

## Limbs that grow

`arika-rs/arika_rules/src/limbs.rs`. While some blows last, the game changes the scale of bones by
the frame of the motion: from 1 up to a size, a while like that, and back. Hits
hang on the same bones, so such blows reach further.

- Piccolo's arms get 5 times as long in `201`, `216` and 4 times in `800` and
  `801`: the upper arm along x, and the hand by as much less (`0x31D600`,
  `0x31E420`). 30 has only those on the ground.
- Buu's hands and feet swell 2.5 to 5 times in `201`, `205`, `206`, `215`,
  `216`, `801`, and 3.5 times in his throw (`0x35BD00`, `0x35C2A0`). His `206`
  also turns him by the bone `Trans` (`0x364E00`).
- `0x31EEE0` makes both arms of 3 6.8 times as long in motion `207`, a blow
  that is not played yet.

Every class sets its model up in virtual `0x118`. It hides what belongs to
special moves: the lump of flesh of 26 (`0x35C370`), the long tail of 22
(`0x2EDEF0`), the second sword of 27 (`0x360E20`), the weapons of 10 and 23.

Fighter 4 may go on from its heavy string with light (`0x321574`): from frame 16
of the second blow on, it vanishes as in its afterimage move (34, `0x4A2E38`).

## The floor

A ball of radius 1.5 goes from the last place, 5.5 above the middle of the
body, to a point below the feet. Where its way crosses a floor it is put on
top, straight above; if the floor is only near its end, straight above that.
One stands where the ball is. On level ground that is 1 % short of the step,
twice a frame.

One comes down to a floor up to 3.5 below, and only 0.1 below while falling
from an edge. While a jump still rises there is no search at all. Where no
floor is, -10 is the end.

## Stages

`arika/stage/stage_walls.py` reads the `.hit` file: objects of flat polygons, with a
kind of 1 for walls (`Wal`), 2 for floors (`Flr`) and 4 for things that can
break (`Evt`, `Brk`). The `.stg` file places them by name. The second look of
a thing that can break, and its walls, are hidden until it breaks.

A wall stops a ball of radius 3.5 that goes from the last place to the new one
(`0x1A4F90`): it is pushed out of every face it touches, twice, and only if
there was none, off the edges. So one slides along walls.

`tests/stage_walls_oracle.py` runs the original search on the same polygons. 400
balls in each of the 12 stages that have these files gave the same result, but
for 7 at corners, where the last bit of a 32-bit number decides whether two
faces are touched in one point. Which way a wall faces was the same in all, and
for a floor in 99 of 100; the others are corners again.

## The planet

Stage 12 has no edge: `CStage12` rolls it below the fighters (`0x29F350`, slot 6
of `0x4EACD0`) in every frame of a match (mode 6 of `0x32A5C0`).

- Its node `move` goes along x and z as far as the point the camera looks at
  (`+0x160`) went. The ground `Hitchi00` and a lid at 400 hang on it.
- `_1star` in it, a ball around 150 below zero with houses, trees and their walls,
  turns by the angles whose sines are the parts of (x, 300, z) made a unit: by
  that of x about z, then against that of z about x. So the grass underfoot
  stays where it is.
- `0x29F0D0` puts both back, here before each round and for the winner's scene.

`arika/stage/planet.py` does this, `tests/test_planet.py` compares it.

## Numbers

`0x49FBF0` holds the moves of each fighter: speeds ahead, back, sideways and
between, then for each jump how fast it goes up, along, and its pull.

| | Up | Along | Pull |
| --- | --- | --- | --- |
| jump | 2.56 | 1.275 | -0.147 |
| high jump | 3.1 | 0.85 | -0.105 |
| high jump back | 3.32 | 0.85 | -0.105 |

Fighter 1 jumps only 1.02 far. `0x49FDF0` holds the bodies; the fifth number,
6.0 for all, is how high the middle is above the floor.

- A crouch lasts four frames, a landing until its motion is at frame 4. Then
  one may move again, but the landing motion goes on if nothing is pressed.
- A walk always turns to the opponent, unless within 4 of it.
- State 52 follows when the opponent is more than 100 degrees around and at
  least 5 away. It turns by 7 degrees a frame.
- A high jump straight up may be steered once, on the way down, with speed 0.5.
- Motions of these states move no one; the bone `Trans`, which carries a
  fighter along in attacks and hits, stays still in them.

## The camera

`arika/fight/fight_camera.py`, from `0x2B2EC0`; compared in the same matches, also
with floors of two heights. In each frame it decides what it wants (`0x2B4620`)
and goes a part of the way there.

- Left in the picture is who is closer to a point 30,000 away on the left. That
  one gets its buttons as held, the other one mirrored.
- It looks from the side. When the fighters go around each other it stays until
  they have turned by 30 degrees, then follows. Meanwhile it looks a little
  more at the closer one.
- Its distance is 1.52 times that of the fighters, at least 60.8, and more if a
  head (8 above the middle) would come within 124 lines of the edge of 448.
- It looks down by 13.75 degrees with an angle of view of 30, and at a point
  above the fighters. If they stand on grounds that are 40 or more apart in
  height, it looks down more, leans by up to 12 degrees and sees up to 45.

| | Part of the way | At most |
| --- | --- | --- |
| point looked at | 1/6 | 10 |
| down / around / lean | 1/16, 1/8, 1/10 | 1, 16, 1.5 degrees |
| angle of view | 1/8 | 0.5 degrees |
| distance, growing / shrinking | 1/4, 1/12 | 6, 3 |

## Where a match begins

`0x23AC90` takes a line of the stage from `0x4858F0`, up to five for each, and
puts the fighters 15 to each side of its middle, on the ground below 100.
Stage 12 is a hill of 150; how the game comes down on top of it there was not
traced, so the ground is then searched from higher up.

## In the editor

"Fight" in the Main menu tab starts a match, and so does choosing one in the
menus. What nobody chose there, like the opponent in Training, is drawn by lot.

`arika/fight/fight_view.py` draws it. A fighter's model is scaled by the first number
of its body, its feet are 5.8 below the middle (`0x1CED30`), and motions flow
into each other with the blend that the states ask for. Some fighters have
their own actions for standing and walk with motions 1.2 times as fast, which
does not change how far they go.

There are three kinds of camera. Only the first is the game's, and it always
runs, as it tells who is left:

- the camera of the game;
- a free one, with the controls of the scene editor and keys to fly;
- the eyes of either fighter: steady, looking at the opponent, or fixed to the
  head. These two are additions. Buttons keep the meaning they have for the
  camera of the game.

In narrow places the game's camera can come to stand behind a wall. Whether the
original hides such walls was not looked at.

## Not included

Sound, shadows, blinking, ki blasts that fly, and what breaks on a stage. The
skills that change speeds and ki.
