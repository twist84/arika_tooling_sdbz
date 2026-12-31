# Stages with two areas

Stages 3 and 4 have a second layout with walls and models of its own (`s03b`, `s04b`).
A stage is in a state (`+0x24`), which `0x23A430` changes and `0x23B140` puts into
effect; the state tells which area is shown.

## Which blow does it

- `0x1CC954` asks the stage about each unguarded blow (its method `+0x24`), before the
  one who is hit takes it. That one has to be in the air (`+0x1854`), and neither slammed
  nor carried off before in the same fall (`0x24` of `0x1F5440`).
- Stage 4, first area (`0x252BC0`): kinds 6 and 7, 45 degrees or steeper down, with both
  above the open ground, whose object has the flag 8. The roofs do not have it.
- Stage 4, second area: kinds 6, 7 and 12, 45 degrees or steeper up.
- Stage 3, only the first area (`0x279850`): kinds 6 and 7, further than 300 from the
  middle, when 60 more along the blow are further than 345.
- `0x2AD780` then wants a blow out of a dash (kinds 6, 7, 14, 15 of state 53) or the heavy
  homing attack (state 27), both with health, time on the clock, and nobody in armour.

## Stage 4 (`0x256D80`, `0x256EE0`)

State 59 of the attacker plays it, the other one is held (state 51).

1. The other one goes down, or up, at 3.5 a frame while the blow ends. Through the ground
   there are three golden puffs of dust and a sound of `stg/s04/s04.ase`.
2. The camera takes 120 frames to above the hole, or looks up from where it is.
3. The attacker follows at 2.5 a frame, turned to the other; then it gets dark in 10
   frames.
4. Both arrive beside the middle of a line for the quarter of the stage they were in
   (`0x486CF0`, `0x486D70`), falling from 200 and 100, or coming up through the ground.
   The other one then falls as after a throw and is thrown up by the floor once.

`test_arika_stage_areas.py` compares each frame of this with the original code.

## Rounds

The area stays for the next round, with starting lines of its own, and for the scene of
the winner (the second word of each stage at `0x485EF0`). A new match begins in the first.

## Not there yet

- The scene of stage 3 (`0x27E0F0`, `0x27E820`).
- Stage 5 has a second state with the same layout (`0x26E4AC`).
