# EU-beta kind-6 breakable stage objects

**Target:** Super Dragon Ball Z **EU beta** `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
This is not EU retail. No game executable or assets are included.

A kind-6 control is a breakable object with an intact half (primary target)
and a broken half (secondary target). The original class is named
`CStageObst`.

**Correction:** earlier versions of this document called object `+0x60` a
countdown and `0x2403D0` a timer. It is hit points. `0x2403D0` subtracts the
damage passed in its second argument, and no time or frame counter is involved.

## Object fields

| Offset | Meaning | Evidence |
|---|---|---|
| `+0x24` | type word: `0x08000000` kind-6 control, `0x20` hit node | `0x240C2C`, `0x2409AC` |
| `+0x28` | `0x100` stops updates, `0x200` stops drawing, for the whole subtree | `0x1BDE18`, `0x1BDDB8` |
| `+0x54` | phase: 0 intact, 1 broken, 2 switched | `0x240C78`, `0x2404B0`, `0x240840` |
| `+0x58` | hit-point index, STG record word `+0x08` (`parameter_index`) | `0x23CCFC`, `0x240320` |
| `+0x5C`, `+0x60` | maximum and current hit points | `0x240340`, `0x240338` |
| `+0x64`, `+0x68` | [break handler](NATIVE_STAGE_BREAK_EFFECTS.md) object and its index, STG record word `+0x0C` | `0x23CD08` |
| `+0x6C`, `+0x70` | primary and secondary target | `0x240290` |

Hit points come from the table at `0x4858A0`:

| Index | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hit points | 1 | 20 | 30 | 50 | 60 | 70 | 90 | 100 | 130 | 200 | 8000 | 12000 | 500 | 500 | 165000 | 0 | 1 |

Index 15 (0 hit points) can never break, because `0x2403D0` changes the phase
only when hit points were above zero on entry (`0x2403E0`).

## What happens

1. **Hit.** Attack code at `0x2AE35C` and `0x2AF2C0` calls `0x2403D0` with a
   damage amount. While hit points stay above zero, only a sound and sometimes
   a shake follow.
2. **Break.** At zero or below, the phase becomes 1. Every control nested in
   the primary half is then hit for 165000 (`0x2405BC`, `0x240860`), so it
   breaks too. Controls nested in the secondary half are not touched.
3. **Switch.** The next scene update pass (`0x1C4180`) calls `0x240710`, which
   hides the primary, shows the secondary and sets the phase to 2. A control
   inside a hidden half is not reached and stays at phase 1.
4. **Collision.** Hiding a half sets bit `0x10` on the hit blocks below it
   (`0x1ABD80`) and showing it clears the bit (`0x1ABD44`). The hit query at
   `0x1AC110` skips blocks with that bit (`0x1AC26C`).
5. **Reset.** `0x240220` sets every control to phase 0 with full hit points,
   then puts the outermost controls back to their initial halves. A control
   inside a hidden half gets its halves back when that half is next shown.

Showing a half also puts the controls nested in it back to their initial halves
(`0x2409F0`). Its test of `+0x24` is a check for node type, not an event.

## Drawing evidence

`0x1BDDA0` calls a node's draw slot (vtable `+0x1C`) only when `0x200` is
clear, and the traversal skips the children of a node that returned 0
(`0x1BDF98`). `CMeshNode` fills that slot with `0x19D9B0`, which queues the
mesh for drawing. `CClipNode` sets the same bit when it is out of view
(`0x1C5418`). A hidden half therefore hides everything nested in it. Earlier
previews left a nested control's primary visible in that case; 23 objects in the
shipped stages were affected.

## Editor

*Viewport → Native stage runtime (diagnostic)*:

| Command | Effect |
|---|---|
| Reset controller state | Reload the initial state (editor only) |
| Run native stage reset | `0x240220` |
| Hit object… | `0x2403D0` with the damage you enter; plays the shake |
| Break object | `0x2403D0` with 165000 damage; plays recovered debris |
| Advance one update pass | `0x1C4180`: broken objects switch |
| Invoke gated switch callback | `0x240710` on one control |
| Invoke direct restore helper | `0x240910` on one control |
| Inspect | Hit points, phase and break-effect class of every control |

When recovered debris plays, the first update pass runs by itself, so the
object swaps to its broken half as it does in the game. Otherwise use *Advance
one update pass*.

The model is in memory only. It never changes STG bytes, the glTF document,
Show/Hide, collision wireframes, saved projects or undo history.

## Validation

`arika_native_stage_damage.py` holds the instruction words and the hit-point
table, checked against the exact ELF when one is supplied.

`stage_damage_oracle.py` runs the **original machine code** for loading,
damage, update pass, stage reset and restore beside the model and compares every
control, flag word and hit block after each step. All 13 shipped stages matched
over 1,259 compared states.

```sh
cd arika-py_on_rs
python -m unittest test_arika_native_stage_state_runtime -v
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest test_arika_native_stage_state_runtime -v
python stage_damage_oracle.py /path/to/SLES_541.61 extracted/stg/s06/s06a.stg
```

The oracle uses synthetic node objects. Break handlers are left empty, clip and
LOD nodes are treated as active, and three engine helpers are stubbed.

## Still unresolved

- How often the game runs the update pass. The editor says "pass", not "frame".
- Some debris motion, and all particle effects. See
  [break effects](NATIVE_STAGE_BREAK_EFFECTS.md) for what is recovered.
- Camera culling. The game does not update controls below a clip node that is
  out of view, so a broken object there waits. The editor treats all as in view.
- The condition at `0x23B3E4` that decides whether a stage reset runs.
- Damage amounts per attack. They come from `0x30DD40`, which is not modelled.
- Nothing here has been observed in a running game.
