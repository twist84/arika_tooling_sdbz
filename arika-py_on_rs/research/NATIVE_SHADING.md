# How the fighters are shaded and outlined

Read from the EU beta (`SLES_541.61`): its code, and the VU1 microcode at
`0x427F80` to `0x439180`. The table of the programs is at `0x439850`: 32 bytes each,
with where a program is and how long, its kind, and what is sent to it.
Implemented in `arika_shade.py`, `arika_outline.py` and the shader of
`arika_wish_view.py`.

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

## Not done

- Some effects are lights, too (`0x2F2F50`), which shine on who is near.
- The round shadow on the ground.
- The scene of the wishes has no shade or outlines yet.
