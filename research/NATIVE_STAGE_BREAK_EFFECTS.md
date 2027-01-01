# EU-beta stage break effects

**Target:** Super Dragon Ball Z **EU beta** `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
No game executable or assets are included.

This covers what plays when a
[breakable stage object](NATIVE_STAGE_STATE.md#eu-beta-kind-6-breakable-stage-objects) is hit or broken.

| Part | State |
|---|---|
| Which effect each object uses, all stages | Recovered: 145 classes |
| Debris model group, sounds, shake flags, particle IDs | Recovered for every class |
| Shake motion | Recovered |
| Debris motion | Recovered for all 143 classes that make debris |
| Particle effects | [Recovered](NATIVE_FIGHT_BREAKS.md) |

The two remaining classes, `CStg03KarinTowerFunc` and `CStg06PuarBreakFunc`,
make no debris and belong to objects that cannot break. Between them the ten
shipped stage files hold 551 objects with a debris group. 543 of them show it;
the taxi and seven rockets hide theirs, as the original does.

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
| `+0x38` onward | piece names, then counts, a variant or a particle ID, depending on the family |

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

## Thrown debris

Boxes, rocks, boards, barrels, road sections, houses and the `itif` rocks. Each
family has its own create and update routine; the addresses are in
`arika_native_stage_break_effects.FAMILIES`. They share one pattern:

- A piece is thrown **away from the hit**, turned up to 45 degrees (22.5 for
  houses and roads), or **outward** from the middle of the group. Boards, roads
  and `itif` rocks pick a variant at random. Barrels and large rocks always
  throw outward, and so do a house's main pieces.
- In most families the extra copies start up to 2 units out of place.
- **Ground** is height 1 of the group. A piece bounces at a quarter of its speed
  (half for boards and barrels) and rests once slower than 0.3. `itif` pieces
  stick at height 0 instead, and only in one of their two variants.
- **Fading** starts 20 steps after the first piece lands and takes 50 steps.
  Life ends at 120 steps whatever happens. `CStg05Rock06Func`
  has no ground check, so its pieces keep falling and are cut off half faded.
- Boxes, rocks and `itif` pieces move at the same speed at any frame rate.
  Boards, barrels, roads and houses move faster at higher ones, like walls.
- `itif_1` shrinks its whole group to 0.7. One `itif` break in four also lets
  out the lizard described below.

## Leaves and tree trunks

- **Bushes** (`bush`, `bush_02`, `bush_06`, `agessa_bush`): 8 or 16 pieces burst
  away from the hit with a limited falling speed. When drag has stopped a leaf,
  a random sideways gust of up to 0.05 takes over. There is no ground. Life is
  240 steps, fading at the very end.
- **Trees** (`tree`, `tree_02`, `tree_03`, `tree_06`, `tree_12`, `agessa`): slot
  0 is the trunk. It slides away from the hit, topples faster and faster up to
  0.01 radians a step, and fades from step 50 to 150. The other slots are leaves
  that start higher up, fall at 0.25 at most and drift on gusts of up to 0.1.
  They burst back toward the hit, except in `tree_06`. In `tree_03`, and in
  slots 4 and 5 of `tree`, some leaves skip the limit and the gusts. Life is 300
  steps, with leaves fading over the last 20.
- `tree_02`, `tree_03` and `tree_06` put their debris at height zero. Their
  leaves use the direction handed over with the hit, not the hit position.

## Single objects

The other 27 families, 54 classes, mostly have one routine per kind of object.
They are modelled in `arika/stage/native_stage_debris_objects.py`.

| Objects | What happens |
|---|---|
| Cars, sky cars, stage 07 tanks | Parts fly along the attack. Each bounces at the height of its own mesh radius; tank parts fall through the floor. A car body in stage 02 rebounds once at world X 222 to 232 |
| Airplane, two more tanks, yellow car, tent | Parts fly away from the hit and turn into a set pose once they land |
| Dust box, telephone box, post box | The shell topples over and the contents scatter |
| Towers of stages 03 and 07 | Sections drop off the base and stop dead where they land |
| Stage 04 tower, both halves | Sections slide, tip off the edge and fall; a hard hit throws them instead |
| Street lights, parasol, stage 03 palms | The pole or trunk tips over. The palm and parasol rebound a little |
| Coconut palm | Two coconuts drop and roll while the leaves burst away |
| Stage 01 large rocks | The upper part is thrown, hangs for a moment and drops; the rest slides outward |
| Space pod, capsule house | Fly off whole. The house can rebound from two walls |
| Fire hydrant | Stays put beside a spout of water, animated by its texture |
| Taxi, stage 07 rocket | The debris group is hidden, so only particles and sound remain |

Some details that are easy to miss:

- **Lizard and mouse.** A dust box always lets out a mouse. One large rock or
  `itif` break in four lets out a lizard, which is twice as big one time in
  eight. Both run toward the hit, with separate models for each pose.
- **Pieces by position.** Street lights name no pieces. They take the first
  seven children of their group in file order. The hydrant, post box, space pod
  and capsule house find one piece that way.
- The two tanks `CStg07TankHFunc` and `CStg07TankFFunc` read a table of angles
  that nothing fills in, so their parts settle level.
- Several routines add the group's position to a piece without the group's turn,
  so dust can appear slightly to one side. The model keeps this.
- Meshes in a group that no class names, such as tower bases, stay where they
  are and fade with the rest.

Random numbers come from `0x190450`, a 64-bit generator
(`state * 0x5851F42D4C957F2D + 1`) that returns bits 32 to 62.

## Sounds (`0x240E20`)

A sound is a bank, a cue and a radius. Volume is full within half the radius and
falls to zero at the radius. The audio data itself is not linked here.

## Editor

*Viewport → Native stage runtime → Break object* plays the debris, and
*Hit object…* plays the shake. For the taxi and the rocket the status bar says
that their debris is never drawn. The hydrant's water is shown without its
moving texture. Nothing is saved.

Three things are the editor's own choices: it places the hit just outside the
object on the camera's side, assumes the attack travels from there to the
object, and runs 60 updates a second.

## Validation

`arika/stage/native_stage_break_effects.py` holds the catalogue. With the exact ELF it
checks every table, class name, routine address, group name, sound, shake flag,
piece list and motion table. Particle IDs are checked for outer walls only;
the others were read from the create and update routines. Every group and piece
used by a shipped stage was also found in that stage's STG file.

`tests/stage_break_oracle.py` runs the **original machine code** beside the model. All
143 classes were compared after every update until the effect ended, with random
placements, hits and seeds, and shaking at three frame rates. The runs also
reach the car's wall, the house's two walls, the pod's trail and both ways the
stage 04 tower falls. Every run matched. Except for walls, the starting values
are compared first, then copied to the model: a leaf stops when drag has used up
its speed exactly, which hangs on the last bit.

```sh
python -m unittest discover -s tests -p 'test_native_stage_break_effects.py' -v
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest discover -s tests -p 'test_native_stage_break_effects.py' -v
python tests/stage_break_oracle.py /path/to/SLES_541.61
```

The oracle replaces node cloning, memory pools, camera shake and particle starts. It uses host
float32 arithmetic. The PS2 truncates instead of rounding, so on real hardware a
piece may settle one bounce sooner or later.

## Still unresolved

- Which sound files the cues play.
- The game's own frame time, which sets how fast pieces move.
- Nothing here has been observed in a running game.
