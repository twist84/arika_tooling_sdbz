# What breaks on a stage: its state

Controls of kind 6: what they hide at first, how they break, and how they switch.

- [EU-beta stage kind-6 control — original state masks and diagnostic preview](#eu-beta-stage-kind-6-control--original-state-masks-and-diagnostic-preview)
- [EU-beta kind-6 breakable stage objects](#eu-beta-kind-6-breakable-stage-objects)
- [EU-beta kind-6 stage state switch / restore audit](#eu-beta-kind-6-stage-state-switch--restore-audit)

## EU-beta stage kind-6 control — original state masks and diagnostic preview

> **Update:** the break trigger, the consumers of bits `0x100`/`0x200` and the
> collision effect are now recovered. Object `+0x60` is hit points, not a
> countdown. Where this page calls them unresolved, see
> [breakable stage objects](NATIVE_STAGE_STATE.md#eu-beta-kind-6-breakable-stage-objects).

**Target executable:** Super Dragon Ball Z **EU beta** `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`
(**not** European retail).

### Why this milestone

Stage sky/clear colours have already been solved by per-class original
ELF constants; they are not a PIX texture-border heuristic.
The next unresolved stage-editor behaviour is the game-owned **kind-6
runtime state control**, which holds primary and secondary named
descendant targets, a parameter index and a handler index. The stage
parser already recovers those names and resolves the original
first-depth-first match. Previously the scene editor showed both
geometries without a way to inspect their native initial state.

### Directly verified original EE behaviour

Original EU-beta instructions at **`0x00240290`** set up a
state control's primary/secondary object pointers (`+0x6C`, `+0x70`)
then change the **runtime object's `+0x28` flag word**:

| EE address | Original operation | Meaning |
|---|---|---|
| `0x002402B4` | `addiu v1,zero,-0x301` | Construct mask `~0x300` |
| `0x002402C0`, `0x002402C4` | `and`, `sw +0x28` | **Clear both bits `0x300` on the primary object** |
| `0x002402F4`, `0x002402F8` | `ori 0x300`, `sw +0x28` | **Set both bits `0x300` on the secondary object** |
| `0x00240864`–`0x0024087C` | load object `+0x28`, `andi 0x300`, conditional branch | An original native callback **skips further work** if both mask bits are already set |
| `0x00240750`, `0x00240788` | set primary, clear secondary | Separate native event path reverses the mask assignment |
| `0x00240A64`–`0x00240AA0` | clear primary, set secondary | Original reset/event path restores the initial mask pattern |

The instruction checker in `arika/stage/native_stage_controls.py`
verifies **18 exact original machine words**, their original
addresses and the EU-beta executable SHA-256. This research does
not depend on an emulator trace. There are no original game files
committed.

These bits are real **runtime state flags**, not fields in
the authored STG header or per-node `flags` byte. Their full
consumption by PS2 rendering, collision, animation and destruction
systems has **not yet been proven**.

### New stage editor feature

**Viewport → Preview native stage initial state (kind 6)** is
an explicit opt-in *editor diagnostic*.

- Uses the existing parser's original first-depth-first named
  targets and only traverses live `EFFECT` and `STAGE` roots,
  excluding template-only controls.
- Reports primary `clear 0x300` and secondary
  `set 0x300` actions with exact source instruction locations.
- **For visual inspection only**, suppresses the secondary
  target and its descendants in the WebGPU viewport. This
  is an approximation of the native initial-state appearance,
  not a demonstrated PS2 visibility or destruction simulation.
- On ambiguous mappings (deleted/duplicated native glTF source
  objects, missing targets, or one object used as both a secondary and a
  primary target) the affected subtree is **not hidden**.
- Maps source STG node indices into glTF by **original source
  byte offset, kind and name**. No match by unqualified
  texture or mesh name. Collision-wireframe clones are
  deliberately untouched because the native collision consumer
  needs separate verification.
- The effect is not stored in `.arika-scene.json`, exported glTF,
  or STG bytes. It does not change authored **Show/Hide** checkboxes
  or lock flags; turning it off restores the normal authored
  visibility filter. Undo/redo and project loading recompute it
  from the currently parsed original stage and edited glTF nodes.

### Reproduction

Run without an original executable or original stage assets:

```bash
python -m unittest discover -s tests -p 'test_native_stage_controls.py' -v
```

Run the exact-ELF oracle if the locally owned, exact
EU-beta ELF is available:

```bash
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest discover -s tests -p 'test_native_stage_controls.py' -v
```

Windows (PowerShell):

```powershell
$env:SDBZ_EU_BETA_ELF = "C:\\Games\\SDBZ_EU_BETA\\SLES_541.61"
python -m unittest discover -s tests -p 'test_native_stage_controls.py' -v
```

All ordinary tests, including the Qt opt-in toggle, run on both
Windows and Ubuntu CI using a tiny **synthetic kind-6 STG fixture**;
the original game ELF is intentionally optional.

### Evidence boundary / follow-up

This is **not** a complete native screen/state implementation.
Next investigate the consumers of runtime bits `0x100` and `0x200`
in GS submission, collision and the
`0x001BE040` object traversal, including when a node's own
flag word rather than its descendants gates work. Determine
whether mask propagation to child nodes agrees with the
editor's subtree-hidden visual approximation. Compare actual
PCSX2 stage screenshots in both initial and alternate states
before enabling automatic visibility by default.

### Follow-on native state-switch research

The [original switch/restore audit](NATIVE_STAGE_STATE.md#eu-beta-kind-6-stage-state-switch--restore-audit) validates
28 further EU-beta instruction words and adds opt-in **Initial**, **Switched**
(with hypothetical phase `+0x54 == 1`), and **Restored** editor preview
scenarios. The original flag consumers, collision consequences and actual
runtime destruction trigger remain unverified.

## EU-beta kind-6 breakable stage objects

**Target:** Super Dragon Ball Z **EU beta** `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
This is not EU retail. No game executable or assets are included.

A kind-6 control is a breakable object with an intact half (primary target)
and a broken half (secondary target). The original class is named
`CStageObst`.

**Correction:** earlier versions of this document called object `+0x60` a
countdown and `0x2403D0` a timer. It is hit points. `0x2403D0` subtracts the
damage passed in its second argument, and no time or frame counter is involved.

### Object fields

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

### What happens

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

### Drawing evidence

`0x1BDDA0` calls a node's draw slot (vtable `+0x1C`) only when `0x200` is
clear, and the traversal skips the children of a node that returned 0
(`0x1BDF98`). `CMeshNode` fills that slot with `0x19D9B0`, which queues the
mesh for drawing. `CClipNode` sets the same bit when it is out of view
(`0x1C5418`). A hidden half therefore hides everything nested in it. Earlier
previews left a nested control's primary visible in that case; 23 objects in the
shipped stages were affected.

### Editor

*Viewport → Native stage runtime (diagnostic)*:

| Command | Effect |
|---|---|
| Reset controller state | Reload the initial state (editor only) |
| Run native stage reset | `0x240220` |
| Hit object… | `0x2403D0` with the damage you enter; plays the shake |
| Break object | `0x2403D0` with 165000 damage; plays its debris |
| Advance one update pass | `0x1C4180`: broken objects switch |
| Invoke gated switch callback | `0x240710` on one control |
| Invoke direct restore helper | `0x240910` on one control |
| Inspect | Hit points, phase and break-effect class of every control |

When debris plays, the first update pass runs by itself, so the
object swaps to its broken half as it does in the game. Otherwise use *Advance
one update pass*.

The model is in memory only. It never changes STG bytes, the glTF document,
Show/Hide, collision wireframes, saved projects or undo history.

### Validation

`arika/stage/native_stage_damage.py` holds the instruction words and the hit-point
table, checked against the exact ELF when one is supplied.

`tests/stage_damage_oracle.py` runs the **original machine code** for loading,
damage, update pass, stage reset and restore beside the model and compares every
control, flag word and hit block after each step. All 13 shipped stages matched
over 1,259 compared states.

```sh
python -m unittest discover -s tests -p 'test_native_stage_state_runtime.py' -v
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest discover -s tests -p 'test_native_stage_state_runtime.py' -v
python tests/stage_damage_oracle.py /path/to/SLES_541.61 extracted/stg/s06/s06a.stg
```

The oracle uses synthetic node objects. Break handlers are left empty, clip and
LOD nodes are treated as active, and three engine helpers are stubbed.

### Still unresolved

- How often the game runs the update pass. The editor says "pass", not "frame".
- Camera culling. The game does not update controls below a clip node that is
  out of view, so a broken object there waits. The editor treats all as in view.
- The condition at `0x23B3E4` that decides whether a stage reset runs.
- Nothing here has been observed in a running game.

## EU-beta kind-6 stage state switch / restore audit

> **Update:** the break trigger, the consumers of bits `0x100`/`0x200` and the
> collision effect are now recovered. Object `+0x60` is hit points, not a
> countdown. Where this page calls them unresolved, see
> [breakable stage objects](NATIVE_STAGE_STATE.md#eu-beta-kind-6-breakable-stage-objects).

**Original game:** *Super Dragon Ball Z*, `SLES_541.61` **EU beta**, not EU retail.  
**Exact ELF SHA-256:** `80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`  
**Prerequisite:** [initial kind-6 mask audit](NATIVE_STAGE_STATE.md#eu-beta-stage-kind-6-control--original-state-masks-and-diagnostic-preview)  
**Implementation:** `../arika_native_stage_state_switch.py`

### Distinct original native functions

The original game stores **runtime** flags (not STG asset bytes) at object
offset `+0x28`. A kind-6 control stores its primary target pointer at
`+0x6C`, its secondary pointer at `+0x70`, and its phase/status integer
at `+0x54`. The earlier audit recovered initial `0x300` mask assignment.
The new work independently checked **38 additional original EE opcodes**
plus **one original vtable pointer word**, on top of the 18 previous
initial-state signatures. The 38 comprise 28 switch/restore/event
instructions and 10 loader/constructor/phase progression instructions.

| Original EE function | Conditions | Proven effect on object `+0x28` |
|---|---|---|
| `0x00240290` — initial setup | primary or secondary object pointer is nonzero | **Primary:** clear `0x300`; **secondary:** set `0x300` |
| `0x00240710` — phase-gated switch | the control's **`+0x54 == 1`** at `0x240720`–`0x240724` | **Primary:** set `0x300` at `0x240750`–`0x240754`; **secondary:** clear `0x300` at `0x240788`–`0x24078C`; increment control phase word at `0x240838`–`0x240840` |
| `0x00240910` — direct restore | invoked with non-null target pointers | **Primary:** clear `0x300` at `0x240940`–`0x240944`; **secondary:** set `0x300` at `0x240970`–`0x240974` |
| `0x002409F0` — event callback | original object's `+0x24` flag `0x08000000` set | enters a separate restoration branch, clearing primary at `0x240A64`–`0x240A70` and setting secondary at `0x240A9C`–`0x240AA0` |
| `0x002409F0` — other branch | bit `0x08000000` clear and bit `0x20` set in object `+0x24` | calls `0x1ABD30` or `0x1ABD70` with mask `0x10`, depending on the callback argument. **Neither helper is treated as a known rendering/collision/destruction mechanism** |

#### Confirmed kind-6 callback ownership and phase-1 path

The native kind-6 loader calls the initial setup helper **directly**
at `0x23CCF4`. The kind-6 constructor at `0x240C20` installs vtable
base `0x4E7110` into object `+0` (writes at `0x240C40`).
The vtable pointer at **`0x4E7128`**, offset **`+0x18`** from the
base, is exactly **`0x240710`**. Thus this is a registered
virtual callback for the kind-6 runtime object, not an unowned
function discovered merely by nearby addresses.

The constructor initializes its controller `+0x54` word to zero
at `0x240C78`. A native reset path at `0x2408DC` also stores
zero there and refills hit points `+0x60` from `+0x5C`.
The damage routine `0x2403D0` can store value **1**
at `0x2404B0`; the virtual callback `0x240710` only
switches the masks if that word is 1 and increments it afterward.
No frame frequency, damage threshold, scheduler dispatch or
actual gameplay event is inferred from those static instructions.

**Important:** Recovering a function, branch predicate, object flag mutation
or callback argument does not establish **whether or when that path ran**
in an actual game session. In particular, `0x240710` is not an
unconditional “stage destruction” switch. It acts only if the native
control's `+0x54` value is 1.

The `0x2409F0` callback is kept **separate** from the direct restore
routine. Its event gate is inspected independently through
`inspect_native_stage_event_callback()`. A caller and target object
must be observed before claiming an event restored a particular
stage; no such event is fabricated here.

### Editor implementation

The previously added **Viewport → Preview native stage state (kind 6)**
toggle now has a **Viewport → Native stage state scenario** submenu:

- **Initial — secondary suppressed:** uses static mask effects from
  `0x240290` (same behaviour as the previous preview).
- **Switched — assume original phase 1:** models the branch at
  `0x240710` *under the explicitly hypothetical assumption* that the
  control's `+0x54` is 1. The editor visually suppresses the primary
  target and exposes the secondary target.
- **Restored — direct helper outcome:** models the direct restore
  routine `0x240910`; its visual output normally matches the initial
  mode, although the callback provenance is distinct.

These three choices visualize **possible stage configurations**, not
timed animations or confirmed gameplay destruction. They do not
advance the game's phase counter, generate collision events, create
objects or execute native EE callbacks. The engine's actual meaning
of object bits `0x100` / `0x200` for GS and collision remains
unresolved. Suppression of a whole subtree is still a **conservative
editor-only visual approximation**.

A separate query, `inspect_native_stage_scenario(scene,
'switched', assumed_phase_word=...)`, **refuses to apply** the
switched outcome when the phase word is absent or is not exactly 1.
The Qt menu deliberately supplies a hypothetical phase word of 1
and always labels the result as such. This avoids incorrectly
presenting the branch as unconditional.

The same source-offset / kind / name mapping from the prior
implementation applies to every state: ambiguous, duplicated or
deleted nodes are **not** arbitrarily hidden. State conflicts are
detected before suppression. Authored Show/Hide remains a separate
visibility layer. Collision clone geometry, STG data, project
serialization and exported glTF are untouched. Disabling the preview
restores the authored viewport state.

### Reproduction and acceptance

Pure tests and optional Qt integration:

```sh
python -m unittest discover -s tests -p 'test_native_stage_controls.py' -v
python -m unittest discover -s tests -p 'test_native_stage_state_switch.py' -v
```

An exact **original EU-beta ELF** oracle can be opted into locally
without distributing the executable:

```sh
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 python -m unittest discover -s tests -p 'test_native_stage_state_switch.py' -v
```

Acceptance criteria:

1. Previous 18 original opcode signatures plus **38 new instruction**
   signatures and **one exact vtable pointer** match the EU-beta
   ELF, guarded by SHA-256.
2. Suppression for “switched” is refused unless the caller supplies
   `+0x54 == 1`; unspecified or other status values produce **no
   inferred switched visual outcome**.
3. Switched state reverses primary/secondary mask operations;
   direct restoration reverses them back.
4. Contradictory active/hidden targets and ambiguous glTF mappings
   never produce arbitrary object suppression.
5. Qt scenario choices alter only the effective *viewport* hidden
   set; project, STG and glTF content are unchanged.
6. Windows and Ubuntu CI runs all existing scene-editor and lifecycle
   suites alongside the new tests.

### Next evidence to collect

Trace the **callers and return conditions** of `0x240710`,
`0x240910` and `0x2409F0` during real gameplay. Capture
control `+0x54`, object `+0x24` and `+0x28`, original target
pointers, and GS/collision visibility **before and after** an actual
event. Only that can establish whether a particular state switch is
a destruction trigger, when it occurs, how it animates, and whether
the native renderer filters a parent or every descendant.

The preview is intentionally opt-in until the observed PS2
rendering and collision behaviour is known.
