# Training

The fourth choice of the main menu plays the usual match in an application of
its own (15, `0x406D20` to `0x408000`). `arika_training.py` does the same;
`test_arika_training.py` runs the original code beside it.

## The fight

- It is always in stage 10 (`0x3F5F94`), a room of the Capsule Corporation.
- No scenes, no words, no marks for rounds that were won, no clock
  (`0x3E9220`, `0x306160`, `0x309E00`). Nobody is knocked out (`0x3E9290`).
- 20 frames after the last hit health comes back, 3 a frame, and so does the
  super gauge when it is on "Default" (`0x407C80`). The frames only count
  while neither is hit, held, down or guarding.
- Select makes both stand still where they are (`0x407150`); Backspace here.
- ATK is the last hit and the highest one, Total ATK the last combo and the
  highest one. A new record blinks for 30 frames (`0x4072A0`).
- The history has up to 20 entries, one each time that something else is held:
  an arrow and the four buttons below it (`0x407450`).

## The pause menu

Twelve rows (`0x33E140`). Opponent, Display and both gauges change at once.
"Ultimate Gauge" is endless or empty, "Action Gauge" endless. "Data Reset"
clears the numbers and fills all gauges (`0x4079D0`).

"Opponent Status" tells the opponent what to do (`0x407D60`), by the state it
was in before:

| Row | After the states |
| --- | --- |
| After Knockdown | 36, hit |
| After Guard | 44 |
| After Block | 79 to 82, the ways to escape |
| After Move Boost | 37 to 42, lying and getting up |

Each is nothing, a light or a strong attack, or a move of a table by fighter:
Super (`0x4B39F0`) and Ultimate (`0x4B3A30`). "Guard" is asked at `0x1CA310`:
on its own it guards for 30 frames after a combo. "Block" is how it escapes
(`0x1F485C`), "Move Boost" how it gets up (`0x1DD254`).
It is hurt, and hurts, like a player, not like the computer (`0x30DD40`).

## What stands in the room

The file of stage 10 has every obstacle over the others: a box, a pillar and a
stand, each low, medium, high and indestructible, under names such as
`at00_In1`. `0x297030` hides them all and shows those that were asked for: the
one in the middle, or several (nine boxes, five pillars, three stands without
the middle one). At first there are none. When the page changed something both
go back to where they began (`0x407920`).

## Open

- The obstacles do not break here yet, so their strength changes nothing.
- One in the middle can hide both fighters. Whether the game does something
  about that was not looked up.
- The marks around a row of the obstacle page are an empty part of its
  picture in the beta; the pointer of the other pages is shown instead.
