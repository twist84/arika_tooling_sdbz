# Faces, and importing edits

Expressions and how they move, and bringing edited models and motions back.

- [Facial animation playback](#facial-animation-playback)
- [Facial event timelines](#facial-event-timelines)
- [Importing edits and working with expressions](#importing-edits-and-working-with-expressions)

## Facial animation playback

Python 3.9+, standard library only. Run these commands from the tools directory, with the extracted assets under `extracted`. The supplied European beta SLES_541.61 is the reference build.

### Export animated faces

```sh
python -m arika.formats.faces animate extracted/ply/p01/p01.ani facial.gltf --model extracted/ply/p01/p01a.mdl --group 0 --program 0 --duration 12 --seed 0
```

Combine the face with a skeletal motion in one animation clip:

```sh
python -m arika.formats.faces animate extracted/ply/p01/p01.ani facial_body.gltf --model extracted/ply/p01/p01a.mdl --motion extracted/ply/p01/p01sel.pmt --motion-index 1 --loop-motion --duration 12 --seed 0
```

The sibling `.pix` supplies textures automatically; use `--textures path.pix` to override. The self-contained glTF embeds textures and buffers. `examples/goku_facial_playback.gltf` contains the second example, and `previews/facial_playback.gif` previews it.

Options:

| Option | Meaning |
| --- | --- |
| `--group N --program N` | Zero-based ANI group and program indices; default 0/0 |
| `--duration SECONDS` | Export length, greater than zero and at most 600 seconds |
| `--rate N` | Sampling rate: 25, 30, 50, 60, 100 or 120; default 60 |
| `--seed N` | Unsigned 64-bit random state; decimal or `0x` hexadecimal; default 1 |
| `--no-blink` | Disable automatic idle blinks |
| `--super-form` | Select the super branch and disable idle blinking as in the controller |
| `--left-hand A --right-hand A` | Choose hand variants where available |
| `--motion FILE --motion-index N` | Add a zero-based skeletal motion from an RFSM/MOT2 package |
| `--loop-motion` | Repeat the body motion across the facial clip; requires `--motion` |

Without an explicit duration, the export ends half a second after the last ANI event. Programs with very long holds require an explicit duration. Body and facial clips start together; this does not recover their original gameplay trigger relationship. Hands can follow the motion HandAni track using `--auto-hands`; see docs/ACTIONS.md. Hair and form remain explicit export choices. External gameplay triggers are not reconstructed.

### Controller behavior

Playback includes timed expression changes, rise/hold/fall phases, randomized speech pulses, idle blinks, END reset, and texture endpoint changes. Events execute in file order, preserving the original nonmonotonic timestamps. Missing head pairs and texture endpoints use the original carry-forward fallback.

The port uses explicit float32 arithmetic and the original 64-bit linear congruential random generator. A seed reproduces the isolated controller. The full game shares random state with other systems, so matching a seed alone does not reproduce an arbitrary gameplay recording. The controller also consumes a random value during initialization for the first blink delay.

`--rate` sets the controller tick interval as well as the sample rate. Frame zero stores the pose after the first tick. A terminal sample is included. Float32 clock accumulation is preserved, including the occasional one-tick difference at an event boundary.

The glTF uses LINEAR morph-weight animation for facial deformation and STEP node-scale animation to switch geometry/material instances. Texture endpoints are selected with the original `int(blend + 0.5)` rule. This matters for eyelids: an AB pair can have identical geometry but different eye textures. No custom glTF extension or runtime plugin is required.

These baked playback files are for viewing and downstream animation work. They duplicate face instances for visibility switches, and are deliberately rejected by the model importer. For importing edits back into the game, export an unbaked model with `arika/formats/models.py` and follow [Importing edits and working with expressions](#importing-edits-and-working-with-expressions). Edit ANI events through `arika/formats/faces.py json` / `import-json`.

### Inspect samples or use the Python controller

```sh
python -m arika.formats.faces sample extracted/ply/p01/p01.ani facial_samples.json --duration 12 --seed 0
```

```python
from arika.formats.face_player import c_face_player

player = c_face_player(records, seed=0, blink=True, super_form=False)
pose = player.tick(1 / 60)
print(pose['pair'], pose['blend'], pose['texture_endpoint'])
```

`records` is one parsed ANI program's record list. The JSON sampler also records event index, phase time, flags and random state for inspection.

### Evidence and checks

The original routines used as evidence are controller initialization at `0x1E6480`, program start at `0x1E60A0`, tick at `0x1E6550`, phase helper at `0x1E7680`, face selection at `0x1D5A50`, geometry fallback at `0x1D5730`, and random generator at `0x190450`.

The portable implementation matched state and output pose against a research interpreter executing those original ELF instructions:

- All 325 facial programs: 104,000 compared ticks at 60 Hz with seeds 0 and 1.
- All 325 programs: another 78,000 ticks at 50/120 Hz with seed 13.
- Long holds were advanced equally in both implementations to exercise late events. This is controller equivalence testing, not a complete gameplay replay or a PS2 hardware capture.
- Normal, super-form and 50 Hz glTF samples: zero Khronos validator errors or warnings.
- 38 unit tests pass across archive, model, import and facial tooling.

The reports are `tests/validation/face_reference_validation.json`, `tests/validation/face_rates_validation.json` and `tests/validation/facial_gltf_validation.json`. Reference ELF SHA-256: `80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.

## Facial event timelines

You can now start several ANI programs at chosen points in one body-and-hands animation export. This supports aligning facial events to a captured runtime trace or building a preview schedule. Geometry, skeletal motion, hand selection, expressions, texture endpoint switching and optional idle blinks use the existing exporters.

### Delay one program

`sample` and `animate` accept `--face-start` in seconds. Body motion begins at export time zero. Before the facial start, the controller runs its usual idle/blink behavior. For example:

```sh
python -m arika.formats.faces animate extracted/ply/p01/p01.ani delayed.gltf --model extracted/ply/p01/p01a.mdl --motion extracted/ply/p01/p01act.pmt --motion-index 4 --group 0 --program 0 --face-start 0.3 --duration 4 --auto-hands
```

If duration is omitted, the default includes the delay, the program's last authored timestamp, and the existing half-second tail. `--no-blink` makes the idle period neutral. `--super-form` remains a static setting for the whole export.

### Schedule several starts

Create an event file like `examples/goku_face_events.json`:

```json
{
  "format": "ARIKA_FACE_EVENTS",
  "events": [
    {"time": 0.3, "group": 0, "program": 0},
    {"time": 2.0, "group": 1, "program": 0}
  ]
}
```

An optional `source_sha256` binds the schedule to the original ANI bytes. The supplied example includes Goku's reference hash. Group and program indices refer to the same ANI pointer tables used by `json`, `catalog`, `sample`, and `animate`. Programs that share the same on-disk pointer are valid selections.

Export samples as JSON:

```sh
python -m arika.formats.faces timeline-sample extracted/ply/p01/p01.ani examples/goku_face_events.json timeline.json --duration 4 --rate 60
```

Export an animated model:

```sh
python -m arika.formats.faces timeline-animate extracted/ply/p01/p01.ani examples/goku_face_events.json timeline.gltf --model extracted/ply/p01/p01a.mdl --motion extracted/ply/p01/p01act.pmt --motion-index 4 --auto-hands --duration 4 --rate 60
```

The two facial starts and motion index 4 in this example are an explicit demonstration schedule. They do not establish a native gameplay pairing. The example glTF is included as `examples/goku_face_events.gltf`.

### Timing and interruption behavior

Each event starts before the first sample tick at or after its requested time. Both requested and sampled times are recorded in JSON `program_events` and glTF animation extras `facial_program_events`. Events must be ordered, inside the requested duration, and occupy distinct ticks at the selected sample rate. Conflicting same-tick starts are rejected rather than silently discarding a program.

Program starts follow `SLES_541.61` routine `0x001E60A0`: replace the program, reset its event index and clock, and apply the original flag mask. They preserve random-generator state, blink countdown, current pose, and phase state. A new event can therefore interrupt a running expression without constructing a fresh controller. The previous program's remaining events are abandoned. Existing exports with no delay retain their previous sampled poses.

Body motion and automatic HandAni selection continue from their export-time clocks across facial starts. Body selection can use a package index or the CHT ID/variant lookup in docs/ACTIONS.md. Goku ID 232 variants 0/1 select m01232m0a.mot / m01232m0l.mot through actual CHT records.

### Native readiness clarification

The voice-event wrapper at `0x001F5810` tail-calls the audio readiness query with channel index 15; its incoming context argument is discarded. It tests state 0/1 in a `0x28` byte channel record, in the table at `0x005D2D00`. The catalog now records this evidence. Elapsed streaming/voice wait time is not stored in ANI, so these tools require an explicit schedule instead of inventing the readiness timestamp.

### Verification

All 58 Python tests passed, including six new tests for delayed starts, preserved controller state, interrupted-program sampling, source/selection validation, tick collisions, and unchanged default playback. Explicit synthetic schedules exercised all 235 ANI group/program references across 18 supplied character files, producing 4,083 checked samples. These schedules test playback robustness, not native gameplay timing.

The supplied four-second Goku example contains 241 samples, body motion `m01210m0.mot`, automatic hands, and starts at 0.3 and 2.0 seconds. All 142 glTF accessors were read back and checked for bounds and finite values; its hierarchy, sampler times and animation output counts were checked through the package reader. This pass did not run the Khronos validator. See `tests/validation/timeline_validation.json`.

## Importing edits and working with expressions

This pass adds working importers, not just resource inspection. All tools require Python 3.9+ and use only its standard library. Always use the original asset as the import template; output goes to a different file. This release edits existing topology and channel layouts. It does not build new meshes or motion-channel bindings from scratch.

### Model editing through glTF

Export with this version, edit, then import:

```sh
python -m arika.formats.models model-gltf extracted/ply/p01/p01a.mdl goku.gltf --mesh MeshBody --mesh MeshHair --mesh ShapeHeadAB --mesh MeshLHandA --mesh MeshRHandA
# Edit goku.gltf in an editor which retains custom vertex attributes.
python -m arika.formats.importing model-gltf extracted/ply/p01/p01a.mdl goku_edited.gltf p01a_modified.mdl
```

The exporter adds a `_ARIKA_VERTEX` custom scalar attribute identifying each original vertex. Keep it through the editor's import/export cycle. The importer uses it to handle vertex and face reordering, and requires unchanged oriented triangle topology and material-section grouping. If a source vertex is split into several editor vertices, their imported values must agree. Missing source vertices are retained unchanged. Missing `_ARIKA_VERTEX` produces an error; the importer does not guess vertex correspondence. The previous release's glTF files do not have this attribute and must be exported again.

This workflow has been tested with the tools' own glTF files and synthetic accessor mutations. A particular editor's handling of custom attributes, skinning and morph targets still needs checking; an editor roundtrip is not claimed as validated.

Supported inputs are glTF 2.0 JSON and GLB, embedded or adjacent external binary buffers, interleaved accessors, and normalized integer attributes. Required extensions/compressed geometry and sparse accessors are rejected. Import positions, normals, UVs, existing vertex colors, joint weights, and existing morph endpoint geometry. Object transforms on rigid meshes are converted back to the source bone's local space. For skinned meshes keep the original armature rest transforms and inverse bind matrices, and apply mesh-object transforms before exporting.

Keep topology, mesh identities, and material groups. Shader/material/texture edits in the glTF are not imported: edit material fields through JSON and edit/rebuild textures separately. Nonzero default morph-pose weights are runtime expression controls, so those preview files are rejected for geometry import. Edit morph target geometry with the preview weight reset to zero. Negative-weight prop exports that needed clamping are also rejected for glTF import; use JSON to preserve their authored weights.

Changes below roughly 1e-6 relative/absolute float precision are treated as conversion noise. Untouched normals, quaternion signs, normalized weights and clamped color previews are restored to their original float values when equivalent. This allows byte-identical no-op imports rather than baking export normalization into the game data.

### Model editing through JSON

```sh
python -m arika.formats.models model-json extracted/ply/p01/p01a.mdl goku.json
# Edit goku.json.
python -m arika.formats.importing model-json extracted/ply/p01/p01a.mdl goku.json p01a_modified.mdl
```

Editable fields:

- `meshes[].vertices[]`: position, normal, uv, color_ps2 where present, joints/weights where present, and morph_position/morph_normal where present.
- `nodes[]`: scale, translation, and either euler_degrees or rotation quaternion. Do not edit both rotation representations at once.
- `materials[]`: color_a, color_b, and an existing texture index.

Keep mesh/vertex counts, names, flags, topology, ADC/orientation, hierarchy links and palettes unchanged. Joint references are hierarchy-node indices; when a nonzero influence needs a bone absent from a mesh palette, the importer fills an unused palette slot and updates its palette mask. Maximum 32 palette slots. Signed weights are allowed in JSON and must sum to one. Existing indices and packet bytes remain intact.

When positions/endpoints change, the importer recomputes that mesh's XCUD sphere to cover both endpoints. Other unknown fields and padding are preserved. JSON source checksums reject a different source revision. The completed output is parsed again before it is written.

### Animation editing

JSON path:

```sh
python -m arika.formats.models motion-json extracted/ply/p01/p01sel.pmt selection.json
# Edit selection.json: motions[].nodes[].tracks.<component>.values.
python -m arika.formats.importing motion-json extracted/ply/p01/p01sel.pmt selection.json p01sel_modified.pmt
```

An individual MOT2 file is also accepted by both JSON commands. Edit `nodes[].tracks.translation/rotation/scale.values`; rotation is unit XYZW. Preserve frame count, fps, node descriptors, animated flags, channel identities, key counts and bone bindings. `constant_vectors` and descriptor indices are inspection fields; edit component values instead. JSON can change the shared time array only when all animated channels in that component group receive the same replacement times.

Shared constant vectors use copy-on-write: changing a constant component clones its vector and changes only that node's reference. Other components sharing the old vector remain untouched. A cloned pool may grow MOT2 by multiples of 16 bytes. The RFSM importer updates motion sizes and aligned payload offsets, preserving shared bone metadata. Unmodified package imports return the original bytes exactly, including original padding.

glTF path:

```sh
python -m arika.formats.models model-gltf extracted/ply/p01/p01a.mdl animated.gltf --motion extracted/ply/p01/p01sel.pmt --mesh MeshBody --mesh MeshHair --mesh ShapeHeadAB --mesh MeshLHandA --mesh MeshRHandA
# Edit its named animation curves.
python -m arika.formats.importing motion-gltf extracted/ply/p01/p01sel.pmt animated_edited.gltf p01sel_modified.pmt --animation m01075m0l.mot
```

Without --animation, all animations present in the glTF are imported by their exact source names. The flag can be repeated. Bone names map through the original RFSM tables. LINEAR and STEP curves are sampled at the original component-group key times. Rotation sampling uses shortest-path quaternion interpolation. Curves must cover the original times. New animated channels, changed duration/frame count, and CUBICSPLINE samplers are not supported in this pass. A previously constant component can be changed to another constant but cannot become time-varying. Missing curves/motions remain unchanged. Texture, visibility, morph-weight and scene-control channels are outside MOT2 and rejected by this importer.

### Repack into INFO.DAT / GAME.DAT

The game reads its internal archives, so editing files under `extracted` alone does not change what it loads. Put changed assets into a replacement tree using their original relative names:

```text
replacements/
  ply/p01/p01a.mdl
  ply/p01/p01sel.pmt
  ply/p01/p01.ani
```

Then:

```sh
python -m arika.formats.dat repack INFO.DAT GAME.DAT rebuilt --replacements replacements
```

Use the rebuilt INFO.DAT/GAME.DAT pair together in the disc folder, keeping originals as backups. The archive repacker adjusts internal sizes/sectors while retaining the original outer DAT sizes. Motion growth therefore fits in the existing unindexed capacity. These tools do not modify the source ELF or regenerate recompilation code for asset-only edits.

Validation included a modified FMDL vertex, a modified constant causing MOT2/RFSM growth, and a changed facial record. Repacking and reading all 1,934 assets recovered the three exact replacements; all 1,931 other payloads were byte-identical. GAME.DAT retained its original 730,050,560-byte size. This was a binary/container test; actual playback in the game has not been tested.

### Facial ANI files

Export/edit/import:

```sh
python -m arika.formats.faces json extracted/ply/p01/p01.ani face.json
# Edit records[].time, expression or behavior inside programs[].
python -m arika.formats.faces import-json extracted/ply/p01/p01.ani face.json p01_modified.ani
```

The parser handles all 20 supplied .ani files, including ply/sel.ani and p22's extra group. They contain 325 unique programs and 4,865 records. Some program offsets are shared; JSON lists each physical program once, so aliases cannot accidentally receive conflicting edits. Keep groups, offsets, record counts and END flags unchanged. Times are seconds and execute in file order, not sorted order. A few original programs contain nonmonotonic timestamps, so those are preserved rather than “fixed.”

| File offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | u32 | Group count |
| 0x04 | bytes[12] | Reserved in sample |
| 0x10 | group[count] | u32 program_count, u32 absolute offset of u32 program pointers |

Each program consists of 8-byte records:

| Record offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | float | Due time in seconds |
| 0x04 | u8 | Expression selector |
| 0x05 | u8 | Behavior selector |
| 0x06 | u16 | Flags; 0x1000 ends the program |

All supplied flags are 0 or 0x1000. The runtime has additional branch/jump handling for 0x4000, but it does not occur in these samples and is rejected rather than inferred by the tool.

Evidence from the original ELF:

- 0x3A1D10 relocates group pointers and each program pointer; 0x3A1DE0 returns a group's table.
- 0x1E60A0 starts a program in the player controller.
- 0x1E6674–0x1E66C8 compares record times, reads END/jump flags and advances record indices.
- 0x1E6838 reads the previous record's expression and behavior bytes.
- Table 0x47C1D0 maps expression indices 0..7 to pair states `[1,3,2,4,5,0,0,0]`.
- Table 0x47C1F0 maps behavior indices to amplitudes `[0.7,0.1,0.3,0.5,1,0,0,0]`. Behaviors 5 and 6 have dedicated logic: timed pulses versus repeated randomized pulses. They are not ordinary amplitude-zero events.
- 0x1D5A50 selects a head pair, blend and normal/super branch; 0x1D5BB0 selects left/right hand variants. Blinking also has independent controller state, so an ANI timeline alone is not the entire facial system.

### Expression previews

The six ordinary pair states are AB, AC, AD, BC, BD and CD. Super variants use SAD aliases. The actual available meshes vary by model. Preview an existing pair:

```sh
python -m arika.formats.faces pose extracted/ply/p01/p01a.mdl face.gltf --pair AC --blend 0.5
python -m arika.formats.faces pose extracted/ply/p01/p01a.mdl blink.gltf --pair AB --blend 1
python -m arika.formats.faces pose extracted/ply/p01/p01a.mdl super_face.gltf --pair SAD --blend 0.5 --super-hair
```

`--left-hand B` and `--right-hand C` choose available hand variants. This produces a textured static glTF expression with a morph weight. Runtime 0x1D5B44–0x1D5BA0 selects a texture endpoint by rounding blend + 0.5; the preview follows the resulting endpoint material's texture through the HeadTex control mesh. Thus changing AB can close Goku's eyelids even when its two geometry copies are identical. AC/AD also deform his mouth, as shown in previews/expression_endpoints.png.

Automatic facial playback now exports timed expressions, randomized speech pulses, idle blinks and texture switches, optionally combined with skeletal motion. See [Facial animation playback](#facial-animation-playback) for commands and validation. External gameplay triggers and script-driven hair/form transitions remain explicit export choices. HandAni-driven hand switching is now supported; see docs/ACTIONS.md.

### Checks

- 476/476 model JSON roundtrips bit-identical.
- 57/57 RFSM JSON roundtrips bit-identical, covering all 1,399 MOT2 motions.
- 20/20 facial ANI JSON roundtrips bit-identical.
- Selected and all-variant Goku glTF geometry/animation roundtrips plus rigid stage/shadow/effect samples checked.
- Mutation tests exercise vertex edits/culling bounds, source IDs, dynamic keys, shared-constant isolation, RFSM relocation, alias programs, malformed structure, and source-file protection.
- 38 unit tests pass. C/C++ structure sizes compile with static assertions.

The ZIP retains the earlier archive tools and research notes. tests/validation/import_validation.json, tests/validation/gltf_import_validation.json and tests/validation/import_integration.json record this pass.
