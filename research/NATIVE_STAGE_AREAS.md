# Stages with two areas

Stages 3 and 4 have a second layout with walls and models of its own (`s03b`, `s04b`).
A stage is in a state (`+0x24`), which `0x23A430` changes and `0x23B140` puts into
effect; the state tells which area is shown.

## Which blow does it

- `0x1CC954` asks the stage about each unguarded blow (its method `+0x24`), before the
  one who is hit moves. It has to be the first hit of a combo (`+0x1854` counts them, this
  one included), and that one was neither slammed nor carried off before in the same fall
  (`0x24` of `0x1F5440`). **Correction:** this was read as "in the air" before.
- Stage 4, first area (`0x252BC0`): kinds 6 and 7, 45 degrees or steeper down, with both
  above the open ground, whose object has the flag 8. The roofs do not have it.
- Stage 4, second area: kinds 6, 7 and 12, 45 degrees or steeper up.
- Stage 3, only the first area (`0x279850`): kinds 6 and 7, further than 300 from the
  middle, when 60 more along the blow are further than 345.
- `0x2AD780` then wants a blow out of a dash (kinds 6, 7, 14, 15 of state 53) or the heavy
  homing attack (state 27), both with health, time on the clock, and nobody in armour.

So for everybody it is the heavy blow out of a dash (206, 70 degrees down) that goes down
in stage 4, the light one (205, up) that comes back, and these heavy blows and the heavy
homing attack (223, 30 degrees up) that go over the edge of stage 3.

## Stage 4 (`0x256D80`, `0x256EE0`)

State 59 of the attacker plays it, the other one is held (state 51).

1. The other one goes down, or up, at 3.5 a frame while the blow ends. Through the ground
   there are three golden puffs of dust and a sound of `stg/s04/s04.ase`.
2. The camera takes 120 frames to above the hole, or looks up from where it is.
3. The attacker follows at 2.5 a frame, turned to the other; then all turns white in 10
   frames (`0x2C0C90` with 1).
4. Both arrive beside the middle of a line for the quarter of the stage they were in
   (`0x486CF0`, `0x486D70`), falling from 200 and 100, or coming up through the ground.
   The other one then falls as after a throw and is thrown up by the floor once.

## Stage 3 (`0x27E0F0`, `0x27E820`)

The other one is pushed outward for three frames. Then a film of 240 frames (`0x489760`)
takes over, wherever it happened: both follow ways with a turn (`0x489780` to `0x489C70`)
over the edge and 1,300 down through a tunnel. The sea `_1ksea` is gone meanwhile.

- The tunnel (`TubA`, `TubB`), the wind (`WiAA`), a ring (`Sonic`) and the letters of the
  second blow (`KkAA`) are in `stg/se03/se0301`. They are drawn with the stage and hide
  nobody (`0x23FC20`; `+0x1C8` without 2 writes no depth), the largest `+0x1BC` first.
- The attacker shouts at 50, strikes again at 144 (motion 121, 3) and hits at 180, with a
  sound of `stg/s03/s03.ase`. From 210 all turns white in 30 frames.
- They arrive by the quarter of the stage they were in (`0x48A4F0`), beyond the first end
  of a line, at 200 and 100. The camera looks from the side it was on before.
- At its last keys the game takes both places from what lies on the stack; the picture is
  white then, and here they stay where they are.

`tests/test_stage_areas.py` compares each frame of both with the original code, and the
questions of the stages for random blows.

## Rounds

The area stays for the next round, with starting lines of its own, and for the scene of
the winner (the second word of each stage at `0x485EF0`). A new match begins in the first.

## Stage 5

One layout has both looks (`0x270150` looks the pieces up): those with `an` in their
names are of the first, those with `bn` and the obstacles `HitBncy` of the second. In the
first (`0x26E520`) all 27 groups `Figm` are at 0, in the second (`0x26ED00`) most are at
their places. **Correction:** until now both looks were shown at once, so that the ground
of the second hid the fighters.

- What breaks counts (`0x2708F0` at `0x4FCEE0`): trees 1, houses 3, rocks 5. From 10 on
  the next round is in the second look (`0x26E470`); what broke stays broken.
- There 14 groups begin on the ground and rise in five steps while a round is fought
  (`0x26F830`; seconds to wait and to rise at `0x4881D0`: 13 and 7, 4 and 3, 2 and 5, 5 and
  8, 8 and 5; which, at `0x4881B0`). This goes on in the round after.
- The picture trembles all the time (row 3, 0.2), more every 120 to 179 frames (row 4,
  0.65), and when a step is up (row 5, 2.15).
- The water `_1UV?nsgmk19` has eight pictures for 20 frames each, in the ruins for 10;
  four pieces of the first look have four.

`tests/test_ruin.py` compares a minute of it with the original code. Not there yet: the
dust along the pieces that rise (`0x296800`), and the sky, which turns by 0.14 degrees in
a second.
