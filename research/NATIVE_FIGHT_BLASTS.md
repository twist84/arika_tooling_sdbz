# Ki blasts

`arika/fight/blasts.py` flies them, `arika/fight/fight_view.py` draws them.
`tests/blasts_oracle.py` runs the flight of the EU-beta ELF, which calls them shells
(`CShellMgr`, `CShellBase`), and `tests/test_blasts.py` compares both, the
frames at which all 18 fighters throw, and what a hit does.

## Throwing

A blow with ahead just pressed (kinds 4 and 5, `0x312DB0`) lets go of a blast
at frame 10; 22 at 14, 23 at 12. Heavy blows of 4, 9 and 11 throw a second one
at 20 or 19. A fighter has room for 16. It starts at a hand
(`0x3CFDC0`; bone 12 is `LHand`, 15 `RHand`, 11 `LForearm`, 4 `Ground`).

A record of 72 bytes tells the rest (`0x4AD910`, light and heavy; `0x4ADA30`
for 22, `0x4B0B90` for 4 without another path):

| Offset | Meaning | Light | Heavy |
| --- | --- | --- | --- |
| 4 | speed; 2.3 and 3.25 for 22 | 1.3 | 1.5 |
| 8, 12, 16 | radius for bodies, blasts, the stage | 2, 2, 4 | 2, 2, 4 |
| 20 | up or down to the opponent at first, at most | 45 degrees | 45 |
| 36, 40 | turn in a frame; no turn beyond | 0.25, 45 degrees | same |
| 48 | how many times it hits | 1 | 1 |
| 56 | frames | 140 | 110 |

## Flying

The first aim is from the middle of the thrower at the height of the hand, only
up or down. Then pitch and yaw follow a point 10 above the ground under the
opponent, unless that is less than 10 away along the ground. The yaw is
compared as a plain number, so a blast does not follow across half a turn.

It counts as a line from the last place to this one, in the first frame from
the middle of the thrower. A body, another's blast, a wall or the floor ends it.
After its time it fades for ten frames and hits nothing.

What it does is hit 1 of the motion of the blow. The thrower does not stand
still for it, but gets its share of the super gauge.

## Batting back

A blow whose hit has the flag `0x10000` ends a blast. With `0x2000000` the blast
goes back (`0x3B7200`): three frames still, then the other way as the other's,
with its time anew. The first six times it takes the next hit of the motion and
flies 1.5, 1.7, 2.0, 2.3, 2.6 and 3.0 times as fast; the eleventh ends it.

Everybody can do that with a swing (state 46, motions 145 and 445): with guard
held, back and then ahead (`0x1D8F40`), on the ground or hovering. Who caught
one goes on while guard is held (47), each time for 6, 5, 4 and then 3 ki. The
rest is 48, from which the next catch asks for no ki.

## What it looks like

The nose of the model is its z axis, turned by pitch and yaw (`0x302170`). Its
node `root` flies, turns about that axis and swells (`0x3B7710`).

Its node `fire` does not fly. `0x3D0CF0` puts it once where the blast begins,
along the first aim, as a flash of 11 frames; one sent back makes no other. It
turns 15 degrees a frame. `FiAA` has size 1, then 1.6 and 0.1 more each frame.
`FiAB` is 1.5 wide and 1 long, then 1.1 and 0.6 and 0.1 more, first 0.3 and then
0.6 ahead. From the third frame both fade by a tenth. The classes for this
(number at `+0x59C`: 0, 1, and 12 for the throw of 3) do the same.

Of the other shots only those have such a light whose move sets that number, about 25
moves (`arika/fight/launch.py`); it is -1 else (`0x3CF87C`). 14 of its 23 kinds were compared:
some move only one part, sink, tumble or whirl. 13 was not read. Beams have kinds 2 to
5, which last as long as the beam and are not here yet: they show the plain one.

The flash at the hand adds its light to what is behind it, except for kinds 3 and 12, which
take light away (`0x2BAA50`, `0x2BC4B0`). Kind 3 is the disc at the hand for the beam of move
106, and kind 4 that of its longest one (`0x3B6178`). It trembles, gets smaller, and fades
within 10 frames once the beam has come 102.6 units far (`0x3B5A48`). Beam and disc begin
where the hand is after the pose of that frame (`0x3CFE10`); other shots here still take the
one before.

## How a shot goes over what is behind it

`+0x1CC` of a model is a row of three tables at `0x4630F0`: 0 solid, 1 transparent, 2 adds,
3 takes away. A new model has 1 (`0x19CFC0`), and `0x19D7C0` sets another one for a model or
a part of it. `arika/fight/shot_blend.py` has what each kind of shot sets, with its address, and
the colors and strengths (`0x19D690`, `0x19D620`) that do not change. Some change:

- a bomb that sticks to somebody beats red once a second, and four times in its last three
  (`0x3D4D44`);
- a mine on the floor is red and plain in turn for 5 frames each before it goes off (`0x3D5F2C`);
- the lance pales within 4 frames (`0x3DDEE8`).

The burst of a bomb or a shell is three copies of its part, 5, 5 and 10 frames late (`0x3D36F0`).
The first takes light away. The other two turn by 40 degrees a frame and go from yellow and from
light blue to nothing within 20, by key frames (`0x4B0E30`, `0x4B0F30`).
For the throw of 22 it was not looked up.

Some show only parts of their model: the shot of 23 into the floor `HdAA` and `HdAB` and its
burst the other four (`0x3AAE40`, `0x3ABCE0`), and what 3 spits `HdAA` or `HdBA` (`0x3B90D0`,
`0x3B9CF0`).

What is clear is drawn last, from far to near (`0x19C6B0`, `0x1BE7A0`). `+0x1BC` of a part
makes it count as further away: 50 for the light around the ball of move 105 (`0x3C8ED0`),
which so is behind the ball, and -50 for the dark parts of the beam of 106 (`0x3B51B8`).

`0x19D7C0` has a fourth argument: whether the part hides what is behind it. The light around
the lumps of move 14 does not (`0x3B8A84`), but the lumps do. The burst of move 16 adds light:
`0x3A3FD8` takes 2 and not 3 as its argument is 1 (`0x1FEEAC`). In move 106 parts are dark
unless it is the longest beam, and only that one is red (`0x3B509C`).

Checked beside footage of the original: moves 16, 67, 105 and 106. Of 13 and 14 there was none.

## Not played yet

The swing out of a blow, and from guarding with a skill; blasts of skills
(records 2 and 3); sparks, trails, bursts and sounds.


## What shots meet on the stage

Each reference to a hit object in the `.stg` file has flags. `0x23CE38` turns them
into marks: 1 it breaks, 2 shots do not meet it, 4 fighters do not. Shots are tried
(`0x2AE540`) against

1. what breaks (`0x2AEBA0`, `0x3D1450`; kind 4 with flag 1),
2. walls and floors without flag 2 (`0x2AEC50`, `0x3D1790`),

with the radius for the stage. The lid over an arena and the walls around what breaks
have flag 2. Objects of kind 4 without flag 1 are never met. A shot has to come from
behind a face or move against it. Where it lands there are the spark of its hit and
sound 11 of the stage, heard up to 100 from what the camera looks at (`0x2AF1C0`,
`0x240E20`).

`compare_shots` of `tests/stage_walls_oracle.py` runs the original for whole flights: about
one in a hundred differs, when it grazes a corner. On the planet all objects have
flags 2 and 4; what the game does there instead was not looked up. What a shot
breaks is in `NATIVE_FIGHT_BREAKS.md`.
