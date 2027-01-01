# What is in the way of the camera

Each frame of a match the stage looks for what is in the way (`0x23E4D0`, from
its update `0x23F288`). `arika/fight/sight.py` does the same.

| From | To | Ball | What it does |
| --- | --- | --- | --- |
| the eye, `20 - 5p` higher | `22p` ahead | `20 - min(4, 3p)` | goes wholly |
| the eye | 20 ahead | 0.3 | goes wholly |
| each fighter, 5 above | the eye | 1 | fades to a quarter |

`p` is how far the eye is from what it looks at, over 50. "Ahead" is towards that.

A hit object counts when `0x1AB230` meets it: the ball itself, then where the way
goes through a polygon, then only the point of its border that is closest to where
that way begins. `tests/test_sight.py` runs the original beside it; in 1,200 tries
nothing differed.

Flags of the reference in the `.stg` file: `0x40` is never in the way, `0x100` goes
wholly also before a fighter. What fades is all under the node above the one with
the reference, unless that is the whole stage; 20 things at most (`0x23FB80`).

How fast, in a frame (`0x1A18B0`): `0.0625` to nothing, `0.075` to a quarter, and
`0.1` back.

## Open

- A second list of hit objects is asked too (`0x4FCD58`). What it holds was not
  looked up.
- Only the camera of the game does this here, not the free one or the eyes of a
  player, and it does not during scenes.
