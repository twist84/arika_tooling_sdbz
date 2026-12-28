# EU-beta stage break effects

**Target:** Super Dragon Ball Z **EU beta** `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
No game executable or assets are included.

This covers what plays when a
[breakable stage object](NATIVE_STAGE_RUNTIME_STATE_MACHINE.md) is hit or broken.

| Part | State |
|---|---|
| Which effect each object uses, all stages | Recovered: 145 classes |
| Debris model group, sounds, shake flags, particle IDs | Recovered for every class |
| Shake motion | Recovered |
| Debris motion | Recovered for 19 stage 06 classes: outer walls, inner walls, statue faces, monuments and the block |
| Debris motion of the other classes | **Not recovered** |
| Particle effects | **ID and position only** |

The recovered motion covers 67 of the 101 stage 06 objects that make debris.
Trees, bushes, rocks, houses, cars and boxes in every stage use other routines.

## Choosing the effect

STG control record word `+0x0C` is an index into a table that belongs to the
stage. The stage object returns the table from vtable slot `+0x80`; entry 0 is
null. Stages 00 and 11 have empty tables. Stage 08 uses the same classes as
stage 01, and stage 09 the same as stage 02.

Stage 05 uses index 19 although its table ends at 18. The word after the table is
zero, so those objects have no effect.

Handler vtable slots:

| Slot | Meaning |
|---|---|
| `+0x14`, `+0x18` | play the hit sound, the break sound |
| `+0x1C`, `+0x20` | shake when hit, shake the broken half |
| `+0x28`, `+0x2C` | create the debris, update it |
| `+0x34` | debris group, looked up by name under the STG `EFFECT` root |
| `+0x38` onward | for the wall classes: piece names, piece count, crumbling count, particle ID |

The group variable of three car classes (`Wagon1`, `Fiat2`, `Fiat4`) is never
set. No shipped stage uses them.

## Order of events

`0x2403D0` does this:

- **Hit, still standing** (or an unbreakable object): hit sound, then a shake if
  the class asks for one.
- **Broken:** create the debris (`0x2404D0`), damage nested controls, play the
  break sound (`0x2404F8`), then shake the broken half if the class asks for it.

The debris group is cloned and placed exactly like the object's first transform
node (`0x1BE3B0`). It is then drawn from its own list, so hiding the object does
not hide it.

## Shake (`0x241310`, `0x2413A0`)

`height = base + amplitude * sin(2 * pi * 25 * seconds)`. The amplitude starts
at 0.4 and loses 0.035 each update. The original height returns when it reaches
zero, on the 12th update.

## Wall debris (`0x26AD30`, `0x26BCC0`; update `0x26B8D0`)

There are always eight pieces. When a class has fewer models, later slots are
copies. The first *crumbling count* slots crumble and the rest fly.

| | Outer wall | Inner wall |
|---|---|---|
| Flying speed by slot | 1.3 1.7 1 1.5 3 4.2 2.8 3.5 | 0.3 0.7 0.2 0.5 1 1.2 0.8 0.25 |
| Flying direction | toward the hit position | toward it or away, at random |
| Crumble delay, added to the previous piece's | 5 to 14 | 0 to 4 |
| Particles | slot 0 or every 4th crumbling slot, and one at the hit | crumbling slots except every 4th |

- **Flying** pieces start up to 2 units out of place, turn up to 45 degrees from
  their direction, and rise at 2 to 3.5 units per update. They fall at 0.15.
- **Crumbling** pieces wait, then slide forward and drop.
- **Ground** is height zero of the group. A piece bounces at a quarter of its
  speed and keeps 30% of its sideways speed and 40% of its spin. It rests once
  the bounce is slower than 0.3.
- **Life** is 120 steps, fading over the last 20. A step is 60 times the frame
  time, but position changes by the velocity once per *update*. The effect
  therefore lasts two seconds at any frame rate, while pieces move faster at
  higher ones.

Random numbers come from `0x190450`, a 64-bit generator
(`state * 0x5851F42D4C957F2D + 1`) that returns bits 32 to 62.

## Sounds (`0x240E20`)

A sound is a bank, a cue and a radius. Volume is full within half the radius and
falls to zero at the radius. The audio data itself is not linked here.

## Editor

*Viewport → Native stage runtime → Break object* plays recovered debris, and
*Hit object…* plays the shake. For other classes the status bar names the class
and says that the motion is not recovered. Nothing is saved.

Two things are the editor's own choices: it places the hit just outside the
object on the camera's side, and it runs 60 updates a second.

## Validation

`arika_native_stage_break_effects.py` holds the catalogue. With the exact ELF it
checks every table, class name, routine address, group name, sound, shake flag,
piece list and motion constant. Particle IDs are checked for outer walls only;
the others were read from the create and update routines. Every group and piece
used by a shipped stage was also found in that stage's STG file.

`stage_break_oracle.py` runs the **original machine code** beside the model.
All 19 classes were compared after every update until the effect ended, with
random placements, hits and seeds (133 runs), and shaking at three frame rates.
Every run matched.

```sh
cd arika-py_on_rs
python -m unittest test_arika_native_stage_break_effects -v
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest test_arika_native_stage_break_effects -v
python stage_break_oracle.py /path/to/SLES_541.61
```

The oracle replaces node cloning, memory pools and particle starts. It uses host
float32 arithmetic. The PS2 truncates instead of rounding, so on real hardware a
piece may settle one bounce sooner or later.

## Still unresolved

- Debris motion of the classes outside stage 06's walls and statues.
- What the particle IDs look like (`0x28FC10`).
- Which sound files the cues play.
- The game's own frame time, which sets how fast pieces move.
- Nothing here has been observed in a running game.
