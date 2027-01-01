# How the fighters are shaded and outlined

Read from the EU beta (`SLES_541.61`): its code, and the VU1 microcode at
`0x427F80` to `0x439180`. The table of the programs is at `0x439850`: 32 bytes each,
with where a program is and how long, its kind, and what is sent to it.
Implemented in `arika/fight/shade.py`, `arika/fight/outline.py` and the shader of
`arika/screens/wish_view.py`.

## Three times the same model

The programs with skin and outline (`0x42FFE0`) and without skin (`0x42DFC0`) send
each strip three times:

1. **The model** with its texture. What shows its back is left out.
2. **The line**: each corner goes outward along its own normal, by the width of
   `0x2F4070`. A triangle is drawn only when it shows its back *before* it grows
   (`0x42E378`); one without area is not, which keeps a closed mouth clean.
3. **The shade**: the model again, with `dis/toon.pix` as its texture. The column is the
   sum of what each light gives, `max(0, normal . -light)`.

`toon.pix` is 32 columns of black that are more or less clear. The first is 43/128
solid, the next twelve 20/128, the others not at all. So there are three flat tones, 0.664,
0.844 and 1, with hard edges at 1/32 and 13/32. In footage of the original they
are 0.66 and 0.845.

## The light

Each of the two fighters has a light of its own (`0x2F3020`). It moves half of the way to
the light of the stage in each frame, and begins as (0, 0, -1).

- A stage sets it when it begins or changes areas (`0x23B140`): (0, 0, -1), but straight down
  for stage 11.
- In a match `0x3E6EF0` then sets it in each frame: the direction of the camera, turned by
  45 degrees (`0x4B2464`) around the vertical. So it always comes from the left of the
  screen, and from above when the camera looks down.

## The colour of a stage

A body whose colour slots are all free is not white but has the colour of the stage
(`0x1F1EB8`, `0x23AC50`). It is white except in the second area of stage 5
(0.843, 0.882, 0.882), stage 8 (0.549, 0.667, 0.588) and stage 9 (1, 0.784, 0.706).

## The shadow (`0x2C9610`, `0x2C96F0`)

One picture (`shd/shd`) for each fighter, half clear, 0.5 above the floor below the bone
`Top0`. It is four times as wide as the second number of the fighter at `0x49FDF0`, and
gets smaller with the height: half as wide from 15 up. It tilts with the ground up to
45 degrees.

## The flames of a Super Saiyan (`0x2DEAC0`, `0x2B5DC0`)

Eight bones have three flames each: the picture `BdAA` of `eff/e05/e05345p01`, which looks
at the camera and is added to what is behind it. One lives for 20 frames (`0x4F8D50`): it
rises faster and faster, gets a little higher, shrinks and fades. It comes again after 10
frames, or up to 15 more or less. Gohan has four with other colours while he is
stronger (`0x323E30`).

## The ball of a beam (kind 2 of `0x2B7430`)

`FiAA` of the beam's model stays at the hands as it is while more of the beam comes out of
them, and then fades within 10 frames (`0x2B9F50`). It is as large as the record of the
beam says (+0x18): 2 for the great Kamehameha. The head of a beam turns by 6 degrees a
frame, with its tip ahead (`0x3B2CB0`).

## Other lights

- What shines around the Spirit Bomb (`BlBA`) is (0.745, 0.545, 0), and is drawn once more 1.15
  times as large (`0x3CBD90`).
- The flash of a super (`0x2D4C30`) is blue for the first, and redder for the second and the
  third in a row (`0x4C98F8`). It is at the head unless the move names a bone.
- The one of a move out of a guard is at the hips (`0x1F12E0`).

## Not done

- Two effects are lights, too (`0x2F2F50`): Solar Flare (`0x226D90`), and one whose class has
  `0x2F8190`. Shots and blasts are none.
- The scene of the wishes has no shade or outlines yet.
