# Actions: which motion plays when

How an action of a fighter becomes motions, and the tools that list, sample and play them.

- [Action control and animated hands](#action-control-and-animated-hands)
- [CHT action-to-motion bindings](#cht-action-to-motion-bindings)
- [Common action sequence previews](#common-action-sequence-previews)
- [Common-action startup and clock chaining](#common-action-startup-and-clock-chaining)
- [Automatic common-action skeletal previews](#automatic-common-action-skeletal-previews)
- [Explicit clip transitions](#explicit-clip-transitions)
- [Native segment clock research](#native-segment-clock-research)
- [Native pose sampling](#native-pose-sampling)

## Action control and animated hands

This pass identifies common motion-sequence tables in the original executable and adds automatic hand selection to glTF playback. It does not yet reconstruct a complete gameplay action, its branches, or the logic that chooses its facial program and transformations.

### Format correction

ASE and AMS are audio resources. The reference executable contains the class names `CSEDataASE` and `CBGMDataAMS` at `0x4C0678` and `0x4C0668`. Their files contain audio block data, rather than player action commands. Earlier descriptions of ASE/AMS as animation-control scripts were incorrect. CHT belongs to the hit/collision system (`CHitchtData`, `CHitchtHandle`); it is not an ordinary animation script either.

Player action playback uses native code and motion-sequence tables in the executable. Other script resources and native gameplay handlers still need tracing before facial triggers, branches and form changes can be exported as coordinated actions.

### Export a motion with automatic hand changes

Run from the tools folder, with the archive extracted under `extracted`:

```sh
python -m arika.motion.actions motion extracted/ply/p01/p01act.pmt goku_hands.gltf --model extracted/ply/p01/p01a.mdl --motion-index 4 --no-blink
```

This exports Goku's `m01210m0.mot` with its authored skeletal movement and hand changes. No ANI program is selected by this command. The face is neutral with optional automatic blinking; `--no-blink` disables it. Duration defaults to the motion's duration. Options include `--duration`, `--rate`, `--loop-motion`, `--seed`, `--super-form` and `--textures`. The sibling `.pix` supplies textures automatically. `examples/goku_hand_motion.gltf` and `previews/hand_playback_contact.png` show this example.

To add automatic hands to an explicitly selected facial program:

```sh
python -m arika.formats.faces animate extracted/ply/p01/p01.ani face_and_hands.gltf --model extracted/ply/p01/p01a.mdl --motion extracted/ply/p01/p01act.pmt --motion-index 4 --duration 0.6 --auto-hands
```

The ANI program and body motion start together by explicit user choice. This does not establish that gameplay normally pairs them. `--auto-hands` requires `--motion` and replaces manual hand selection.

Inspect hand indices without exporting geometry:

```sh
python -m arika.motion.actions hands extracted/ply/p01/p01act.pmt hands.json --motion-index 4 --rate 60
```

### HandAni semantics

The RFSM bone binding names a control node `HandAni`. Its translation X and Z components select the left and right hand mesh indices. Y is not used by the hand-selection call examined here. This control node is not a physical translation to apply to the hand itself.

| Index | Mesh variant |
| --- | --- |
| 0..9 | A..J for the corresponding `MeshLHand` / `MeshRHand` prefix |
| Negative converted integer | Keep the current hand selection |
| Missing HandAni track | Request index zero for both hands |

Missing variants carry forward the preceding available mesh, starting with the unsuffixed `MeshLHand` / `MeshRHand` fallback. Indices of ten or greater are rejected by the exporter.

Evidence chain in SLES_541.61:

- `0x1D6F70` locates the HandAni binding using the string at `0x4C1090`.
- `0x1D7C24..0x1D7C4C` samples its translation through `0x1B7E30`, passing `t1=1`.
- `0x1B7E88..0x1B7EA4` makes that argument disable interpolation. The key search snaps within float32 `1e-5` seconds of an authored key.
- `0x1CD9A4..0x1CD9C4` converts X/Z to integers and calls `0x1D5BB0`.
- `0x1D5BB0` changes left/right visibility, skipping negative indices.
- `0x1D55B4..0x1D5628` constructs ten-entry carry-forward fallback tables.

The exporter uses stepped selection, including the key-search tolerance, rather than interpolating through intermediate mesh indices. Playback starts with index zero selected. It does not import a previous gameplay action's retained hand state.

The glTF uses STEP animation for visibility. For skinned variants, each switched mesh receives an independent copy of the joint hierarchy and a common visibility parent. Scaling that parent to zero collapses the hidden geometry; body animation channels are shared with the cloned joints. Scaling the mesh node alone would be ignored by glTF skinning. Rigid variants use their geometry node directly. These are baked playback exports and cannot be imported as model-edit templates.

### Inspect common action tables

Supported common-table sequence playback previews are now available through `arika/motion/sequence.py`; see [Common action sequence previews](#common-action-sequence-previews). The transition graph is checked against the native branch-selection prefix. Preview timing remains separate from native tick/blend behavior and event-driven action changes.

The following CHT lookup layer is now decoded. `arika/motion/actions.py resolve` maps common action segments to exact package entries, and `motion-id` exports a logical motion/variant without a manual package index. See [CHT action-to-motion bindings](#cht-action-to-motion-bindings). Complete action sequencing and native overrides remain separate from this lookup.

```sh
python -m arika.motion.actions tables SLES_541.61 common_actions.json
```

The reference ELF is required; the tool checks its SHA-256 before using fixed addresses. It reads the 1,000-slot pointer table at `0x49E5C0`, copied into player offset `+0x800` by `0x1CE300..0x1CE35C`. There are 153 populated slots pointing to 150 distinct tables. Physical table boundaries and zero alignment padding are validated. The JSON retains aliases, addresses and raw flags.

Each sequence record is 20 bytes:

| Offset | Type | Meaning |
| --- | --- | --- |
| +0x00 | u16 | Logical motion ID |
| +0x02 | u16 | Motion subindex passed to the resource lookup |
| +0x04 | float | Playback speed |
| +0x08 | float | Start frame |
| +0x0C | float | End frame; negative uses the motion's last frame |
| +0x10 | u32 | Sequencer flags, including control-flow behavior |

`0x1CD860` selects a slot; `0x1D6FE0` selects its segment. `0x1D78C4` reads the motion ID/subindex, and `0x1D7AF4` forwards speed/start/end to playback setup. `0x1D7120` advances or redirects the sequence. Its `0x10000` branch ends sequencing by setting the segment index to -1; `0x20000` retains the current segment for replay. Other flags are preserved as raw bits and are not fully reconstructed by this tool.

For the Goku example, common slot 210 points to `0x49D890`: motion ID 210, subindex 0, speed 1, start 0, end -1, flags `0x10000`. Goku's action package includes the corresponding named motion `m01210m0.mot` at package index 4. Its HandAni keys change the left hand from A to C to B while the right stays A. The example exports that motion; it does not execute the character's full native gameplay handler.

Character-specific native handlers can override the common pointers through `0x1CD850`. Therefore the common table dump is not a complete per-character action map. One concrete override registration is `0x1F5DAC`, which registers the table at `0x47D570` for slot 240. The table is independently inspectable with an explicit record count:

```sh
python -m arika.motion.actions table SLES_541.61 sequence_240.json --address 0x47D570 --count 5
```

The explicit-count command makes no automatic boundary claim for arbitrary override addresses. It checks ELF bounds and finite float fields. No code here patches the executable or writes inferred control scripts back into the game.

### Validation

- 38 unit tests cover the existing archive/model/import/facial tools plus action-table bounds, key stepping/tolerance, retained hand state, looping, missing variants and hand visibility export.
- 70,432 requested left/right hand-index samples across all 1,107 motions with HandAni matched a research interpreter executing the original `0x1B7E30` sampler. Checks include authored keys, nearby times on either side, and interior times. Integer conversion is applied by the checker; this is not a full gameplay replay or a PS2 hardware capture.
- Both new glTF examples have zero Khronos validator errors or warnings.
- 7,512 skinned hand vertex poses were checked: visible variants match the original animated skeleton, and hidden variants collapse to a single point. Maximum position error was zero in that check.

Reports: `tests/validation/hand_reference_validation.json`, `tests/validation/hand_skinning_validation.json`, `tests/validation/action_gltf_validation.json`. Common and override table examples are included under `examples`.

## CHT action-to-motion bindings

Logical motion IDs and variants now resolve through the companion CHT file to exact RFSM package entries. The CHT variant selects the full stored name, including `a`/`l` suffixes; the tools do not derive the mapping from filename digits.

### Use

For complete supported common-table paths rather than individual motion resolution, use `arika/motion/sequence.py`; see [Common action sequence previews](#common-action-sequence-previews). It adds transition planning and offline preview export while keeping native runtime-dependent behavior explicit.

Extract CHT and PMT assets with the normal archive tool. For character actions, bank 0 is the companion action PMT and bank 1 is the shared `ply/p00/p00x.pmt`:

```sh
python -m arika.formats.cht map extracted/ply/p01/p01act.cht goku_motion_map.json --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt
```

Selection/finisher CHT files use their own companion PMT for bank 0. These bank numbers refer to the encoded CHT values, not necessarily absolute runtime registration slots. `json` instead of `map` dumps the CHT without loading motion packages.

Resolve all segments of a common action slot:

```sh
python -m arika.motion.actions resolve SLES_541.61 extracted/ply/p01/p01act.cht action_232.json --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt
```

The result retains segment speed, start/end frames, flags, CHT offsets, bank, exact name, package hash and package index. It distinguishes missing CHT entries, missing banks and absent package motions. This inspects common defaults; it does not execute native overrides or complete sequence control flow.

Export by logical motion ID and variant, with automatic hands:

```sh
python -m arika.motion.actions motion-id extracted/ply/p01/p01act.cht motion_232_1.gltf --id 232 --variant 1 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --model extracted/ply/p01/p01a.mdl --duration 2 --no-blink
```

This previews the resolved motion, without applying an action segment's speed/frame range or sequencer flags. Looping remains an explicit `--loop-motion` preview option.

Facial `animate` and `timeline-animate` accept the same lookup in place of `--motion`/`--motion-index`:

```sh
python -m arika.formats.faces timeline-animate extracted/ply/p01/p01.ani examples/goku_face_events.json bound.gltf --model extracted/ply/p01/p01a.mdl --cht extracted/ply/p01/p01act.cht --motion-id 232 --variant 1 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 4 --auto-hands --loop-motion
```

The supplied schedule is an authored demonstration, not recovered gameplay timing. Animation extras record `source_motion_binding` and its hashes. Existing manual-index commands remain available. Unresolved lookups fail before exporting.

### Goku reference results

| Logical ID | Variant | Bank | Exact package entry | Index |
| --- | --- | --- | --- | --- |
| 55 | 0 | 0 | `m01056m0.mot` | 37 |
| 210 | 0 | 0 | `m01210m0.mot` | 4 |
| 232 | 0 | 0 | `m01232m0a.mot` | 40 |
| 232 | 1 | 0 | `m01232m0l.mot` | 39 |
| 233 | 0 | 0 | `m01233m0a.mot` | 18 |
| 233 | 1 | 0 | `m01233m0l.mot` | 19 |
| 235 | 0 | 1 | `m00235m0l.mot` | 106 |

Logical ID 55 demonstrates why filename-number guesses fail. A common action record can also refer to a variant absent from the selected CHT; it remains unresolved instead of being replaced with another variant.

### Native evidence and CHT layout

The lookup chain is `0x1D7870` (read ID and variant from the sequence record), `0x1D74A0`, and `0x2AF5B0` (select a 136-byte CHT variant record). `0x2AF470` loads CHT through `0x2AC930`. `0x1D6DD0` and `0x1B9CF0` bind its names to RFSM entries by exact comparison. `0x1B12F0` copies 15 bytes of the directory name, terminates it and replaces dots with NUL. The Python resolver preserves case, applies this truncation, and uses the first matching package entry.

The supported header version is `0x00010000`, followed by `CHT `. All integers are little-endian. The u32 name count is at `+0x10`; 32-byte CP932 name records begin at `+0x14`. These are followed by 18 u32 presence values. For each value the loader aligns the file cursor to 16 bytes, then consumes a 32-byte block if present. Next is a 4,000-byte runtime pointer workspace; its on-disk contents are ignored and cleared by the loader.

Logical-motion groups continue to EOF: u32 logical ID, u32 variant count, ignored runtime pointer, then contiguous `0x88` byte variant records. IDs address a 1,000-entry table. Duplicate groups use the final occurrence at runtime and in the Python lookup.

| Variant offset | Type | Role |
| --- | --- | --- |
| `0x00` | u32 | Runtime name pointer, rebuilt on load |
| `0x04` | u16 | CHT name index |
| `0x06` | u16 | Resource bank |
| `0x08` | u32[16] | Presence values for 68-byte children |
| `0x48` | u32[8] | Presence values for 12-byte children |
| `0x68` | u32[8] | Presence values for 36-byte children |

After the variant array, each variant's children are visited in this order: 16 possible 68-byte blocks, eight possible 36-byte blocks, then eight possible 12-byte blocks. Each 68/36-byte child is followed by alignment to 16 bytes, then optional 32-byte subblocks. Eight presence values select these at child offsets `+0x24` and `+0x04` respectively. Serialized pointer values are treated as presence flags; they are never followed as file offsets. Every consumed extent is bounds checked. Collision payload meanings remain unimplemented.

`0x1D74A0` has an additional contextual fallback: when runtime resource slot 2 selects a bank-1 record, it retries against the primary CHT. This requires the actual registration context. The tools resolve the explicitly supplied CHT/bank mapping and do not infer that context.

### Verification

All 64 unit tests pass. Six new tests cover nested traversal, malformed input, ignored runtime pointers, duplicate IDs, name handling, bank selection, missing mappings and action metadata retention.

All 43 supplied CHT files parse to exact EOF: 3,931 groups and 8,533 variant references. Companion/common packages resolve 8,525 references. Eight exact-name references remain absent in the p02/p09/p30 action packages and are listed in `tests/validation/cht_mapping_validation.json` without substitutions.

The supplied RAM snapshot independently confirms 916 relocated name pointers and packed bank/name indices: 467 records in loaded `p01act.cht`, and 449 in `p25act.cht`. Reproduce the audit with:

```sh
python -m tests.validation.validate_cht_mapping extracted tests/validation/cht_mapping_validation.json --snapshot stage_stall.bin
```

The optional snapshot must begin with 32 MiB of raw EE RAM. This validates loaded table relocations, not whole-game behavior. Repeated `--gltf file.gltf` arguments add buffer/accessor and animation checks. The new logical-motion and combined facial examples pass with 108/126 accessors and 211/215 animation channels respectively. This uses the package reader; the Khronos validator was not run in this pass.

## Common action sequence previews

`arika/motion/sequence.py` follows the confirmed common-table transition graph, resolves each reachable segment through CHT, and exports a body-and-hands sequence. An optional facial event schedule runs alongside it. This is an offline local-track preview: it does not reproduce native tick carry, pose blending, root-motion accumulation, IK, native table overrides or event-driven transitions.

### Plan and inspect

```sh
python -m arika.motion.sequence plan SLES_541.61 extracted/ply/p01/p01act.cht sequence.json --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt
```

The JSON includes ordered reachable segments, motion bindings, frame ranges, effective speeds, transitions and any repeating cycle. It visits each segment once when building the graph; loops do not produce an unbounded list. Unresolved motions, invalid jumps, table fall-throughs and unsupported reachable flags cause an error. Unreachable records do not prevent a valid path from being previewed.

Goku's common action 232 advances from variant 0 (`m01232m0a.mot`) to variant 1 (`m01232m0l.mot`), which replays. The authored-frame preview has a 1.333333-second opening and a 1.666667-second repeating section. These durations describe the preview clock, not measured native transition timestamps.

Inspect sampled segment and motion times:

```sh
python -m arika.motion.sequence sample SLES_541.61 extracted/ply/p01/p01act.cht samples.json --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 60
```

### Animated model

```sh
python -m arika.motion.sequence animate SLES_541.61 extracted/ply/p01/p01act.cht sequence.gltf --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --model extracted/ply/p01/p01a.mdl --duration 5 --no-blink
```

Duration is required for sampled/exported previews and must be in `(0, 600]` seconds. Rates are 25, 30, 50, 60, 100 or 120. The sibling PIX supplies textures automatically; `--textures` selects another file. Automatic HandAni selection is always included. Negative hand requests retain the last selection across segment changes; a missing HandAni track requests the default hands. Missing named skeletal nodes use the model's rest transform. Geometry and independent skin visibility use the existing exporter.

Add explicit facial starts using the previous timeline feature:

```sh
python -m arika.motion.sequence animate SLES_541.61 extracted/ply/p01/p01act.cht sequence_faces.gltf --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --model extracted/ply/p01/p01a.mdl --ani extracted/ply/p01/p01.ani --events examples/goku_face_events.json --duration 5 --no-blink
```

`--ani` and `--events` must be supplied together. Facial starts preserve the controller's random and phase state, while body segments follow their own preview clock. The supplied facial schedule is a user-authored demonstration, not a recovered gameplay pairing. `--seed` and static `--super-form` are also available. Exported animation extras retain `action_sequence`, its bindings and its timing model. Baked outputs are playback previews, not model-edit import templates.

### Confirmed transitions

The branch-selection prefix of native `0x001D7120` establishes this order:

| Flag | Effect |
| --- | --- |
| `0x20000` | Replay the current segment; takes precedence over stop/jump |
| `0x10000` | Stop sequencing; takes precedence over jump |
| `0x40000` | Jump to zero-based segment index `flags & 0xFF` |
| None of these | Advance to the next record |

The native replay mask also contains `0x100000`, whose advancement can be controlled through `0x001D7580`. That requires runtime context and is rejected by this preview. `0x200000` affects transition blend timing and is likewise unsupported. Root-state flags such as `0x400000` and `0x800000`, other unknown bits and unused low-byte flags are rejected on reachable records. The tool does not silently clear them.

### Preview clock

The newly ported scalar native clock can be inspected separately with `arika/motion/clock.py`; see [Native segment clock research](#native-segment-clock-research). It is not yet connected to complete action-startup and skeletal blending orchestration, so these glTF previews continue to use the convention below.

For a resolved MOT2, start is clamped to `[0, frame_count - 1]`; a negative end selects the last authored frame. Positive end is clamped to the last frame. Reversed ranges are rejected. Speed has the observed native floor of `0.01`.

The preview deliberately gives every authored frame, including the final frame, a complete frame interval:

```text
segment_duration = (end_frame - start_frame + 1) / (fps * effective_speed)
```

Within a segment, motion time advances with speed and holds at its final frame during that final interval. Stopped sequences hold their final pose for the remaining export duration. Cycles use modulo arithmetic, so even a long preview does not enumerate every repeated segment. Exact native float32 startup updates, overshoot carry and blend windows are not modeled. glTF LINEAR channels interpolate the sampled local poses between export ticks; native inter-motion blending is not inferred from that interpolation.

### Verification

All 70 unit tests pass. Six added tests cover transition precedence and rejection, stop/hold, replay, large cycle skips, jump cycles, unreachable unsupported records, clamped ranges, speed flooring, rest-pose fallback and hand retention across segments.

`validate_sequence.py` executes the original ELF's integer branch-selection prefix, including MIPS branch delay slots, and stops before root reset or motion lookup. All 284 supported common-record transitions and 79 synthetic jump/precedence cases match the Python index selection. This validates transitions only, not the preview clock or whole-game execution.

Across 18 supplied character action CHT files, 2,474 of 2,754 common-slot/character combinations produced preview plans. The remaining 280 are reported as absent IDs, absent variants or missing exact-name motions. Native overrides/contextual fallback are not inferred to fill these gaps. Sampling checks include segment boundaries and cycles. See `tests/validation/sequence_validation.json`.

The five-second examples `goku_action_232_sequence.gltf` and `goku_action_232_faces.gltf` include the opening-to-replay path, automatic hands and, in the second file, explicit facial events. The package reader checks all buffers/accessors, finite values, sampler ordering and animation output counts. The Khronos validator was not run in this pass.

Reproduce the audit with optional repeated glTF checks:

```sh
python -m tests.validation.validate_sequence SLES_541.61 extracted tests/validation/sequence_validation.json --gltf examples/goku_action_232_sequence.gltf --gltf examples/goku_action_232_faces.gltf
```

## Common-action startup and clock chaining

`arika/motion/action_clock.py` resolves a common action table through CHT and advances its scalar clock automatically. It follows supported advance, replay, stop, and jump records, forwards wall-time carry to the next clock, and preserves or resets the blend countdown according to recovered startup arguments. No authored switch schedule is required.

This is a scalar research tool. Skeletal integration is now available separately through `arika/motion/action_player.py`; see [Automatic common-action skeletal previews](#automatic-common-action-skeletal-previews). It uses common defaults; character-specific table overrides, gameplay callbacks, contextual binding, root transforms, and full action execution remain unported.

### Commands

```sh
python -m arika.motion.action_clock plan SLES_541.61 extracted/ply/p01/p01act.cht startup_plan.json --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt
python -m arika.motion.action_clock sample SLES_541.61 extracted/ply/p01/p01act.cht action_clock.json --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 120 --initial-blend 0.17
```

`plan` records each reachable segment once, its resolved motion binding, and outgoing control behavior. `sample` additionally records clock snapshots and startup events, including carry-in and the raw initializer settings. Duration must be in `(0,60]` seconds; rates are 25, 30, 50, 60, 100, or 120 Hz. A sample at the first tick on or after the requested duration is included.

The initial blend belongs to caller context, so `--initial-blend` is explicit and defaults to zero. Later settings are recovered from the common action records. The supplied five-second `examples/goku_action_232_native_clock.json` uses an initial blend of 0.17 and follows ID 232 variant 0 into repeated variant 1. Its startup events include the float32 carry passed between clocks. These are simulated clock values, not measurements from an in-game capture.

### Recovered startup rules

Native `0x1D7120` selects the next common record. Its call at `0x1D737C` passes through wrapper `0x1D7470` into initializer `0x1B9690`.

| Initializer input | Recovered value |
| --- | --- |
| Motion index | Low 16 bits of the resolved CHT binding |
| Resource selection | Resolved bank, with native caller-context arithmetic |
| Speed | Incoming common record `speed` |
| Start/end frame | Incoming common record `start_frame` / `end_frame` |
| Stop timer | -1 |
| Initializer flags | 0 |
| Blend request | -1, or float32 0.17 under the outgoing flag rule below |

Replay (`0x20000`) takes precedence over stop (`0x10000`), which takes precedence over jump (`0x40000`, low byte target), otherwise advancing to the next record. For an advancing or jumping outgoing record, `0x200000` changes the incoming blend request to float32 0.17. Replay and stop bypass that reset even if the bit is also present.

An initializer blend request below zero keeps both the existing total and remaining countdown. It does not restart a new blend of that length. A nonnegative request assigns both fields to the requested value. `c_native_clock` now accepts an optional `inherited_blend=(total, remaining)` to express this behavior before any special setup update.

The initializer clears the previous-motion bridge pointer. Consequently, common-action startup must not automatically reuse the outgoing/incoming first-frame bridge policy from the explicitly authored transition tool. This scalar tool records that clear but does not evaluate poses.

After startup, native `0x1D73A8` sends the outgoing clock's unused wall-time carry to the new clock. With zero carry the new clock stays at its baseline until a later positive tick. A large delta can cross several clips or replay periods; the tool iterates those transitions and limits one update to 4,096 startups. Terminal stop holds the final clock state and returns unused time.

### Supported subset

Reachable records may use only advance/replay/stop/jump and the `0x200000` blend-request bit. Other flags, including context-dependent `0x100000` and root-state flags, are rejected. Fall-through past the table, invalid jumps, unresolved exact-name CHT references, and zero-range setup are rejected. The latter invokes a special initializer update whose interaction with the high-level action caller still needs tracing. The standalone native clock continues to support its isolated zero-range case.

Native motion-list callbacks, table overrides, resource-context fallback, root accumulation and full special-node behavior are not reconstructed by this clock chain. `arika/motion/action_player.py` now connects the supported chain to local poses, evaluating the outgoing pose before common startup and applying each positive carry update. The authored-frame sequence exporter and explicit-switch exporter retain their documented behavior.

### Verification

All 117 unit tests pass. Thirteen action-clock tests cover startup record inputs, zero/positive carry, blend inheritance/reset, transition precedence, multiple replays per delta, terminal stop, unsupported context flags, zero-range rejection, initializer ordering, and automatic sampling without switch times.

`validate_action_clock.py` executes the original R5900 control/startup prefix and wrapper, stopping at the initializer entry. A successful CHT lookup is stubbed to bank 1 / index 7; the checks verify lookup ID/variant, selected record, raw float arguments, flags, bank, and resource-pointer arithmetic. There are 285 matching common cases and 158 synthetic cases, including blend-request precedence combinations. A separate initializer-prefix interpreter checks 36 inheritance/reset combinations and the previous-reference clear. Root stores may be executed along the path but their semantic correctness is not part of the comparison.

The scalar clock's existing instruction audit still passes 4,444 steps. These independent prefix checks and unit tests do not establish whole-chain equivalence to native gameplay. They use the reference ELF and the documented host IEEE float32 model, not a PS2 hardware capture. See `tests/validation/action_startup_validation.json` and `tests/validation/native_clock_validation.json`.

```sh
python -m tests.validation.validate_action_clock SLES_541.61 tests/validation/action_startup_validation.json
python -m tests.validation.validate_native_clock SLES_541.61 tests/validation/native_clock_validation.json
python -m unittest discover -s tests
```

## Automatic common-action skeletal previews

`arika/motion/action_player.py` connects the supported common-action clock chain to local skeletal poses and discrete HandAni selections. It resolves the common table and CHT references, advances automatically, applies each evaluated clip pose, and exports JSON traces or glTF animation. No authored switch schedule is required.

This covers the supported common-default subset, not complete gameplay execution. Character-specific table overrides, gameplay callbacks, contextual skeleton/resource rebinding, root transforms, IK, and special-node callback behavior remain outside the preview.

### Commands

```sh
python -m arika.motion.action_player animate SLES_541.61 extracted/ply/p01/p01act.cht action.gltf --model extracted/ply/p01/p01a.mdl --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 120 --initial-blend 0.17
python -m arika.motion.action_player sample SLES_541.61 extracted/ply/p01/p01act.cht poses.json --model extracted/ply/p01/p01a.mdl --slot 232 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 120 --initial-blend 0.17
```

`animate` exports body and automatic hands with neutral facial playback. The sibling PIX supplies textures, or `--textures` selects another file. `sample` records local TRS, hands, clock snapshots, segment selection, startup events, and the pose evaluations performed within each output tick. These evaluations include intermediate outgoing/incoming clips when carry crosses a boundary.

The initial pose is model rest. Initial blend remains a caller input, defaults to zero, and is not inferred from the action ID. Supported rates are 25, 30, 50, 60, 100, and 120 Hz; duration must be in `(0,60]` seconds. Output ends at the first sample on or after the requested duration.

The examples `goku_action_232_native_poses.gltf` and `.json` run five seconds at 120 Hz with initial blend 0.17. They contain game animation, so they are not in the repository; export your own with `animate` and `sample`. The opening advances into variant 1 and replays automatically. Their clock states and startup events match the previously exported scalar trace `examples/goku_action_232_native_clock.json`. They are simulation outputs, not in-game captures.

### Evaluation order

Each positive clock update evaluates the current clip pose before its completion causes another common-record startup. With zero carry, the incoming clock stays at its baseline and the outgoing final pose remains visible until a later positive update. Positive carry evaluates the incoming clip in the same output tick. A large delta can evaluate multiple clips in sequence; each update changes the live pose before the next update reads it.

The native completion tail after `0x1B89B0` performs terminal cleanup and invokes the completion callback after returning from pose dispatch. The standalone controller reproduces this ordering for the supported common-action transition path. It does not execute arbitrary native callbacks.

Common startup clears the previous-motion pointer, so there is no outgoing/incoming entry bridge. The first incoming update uses its clamped endpoint as the target. Its live-pose blend coefficient either inherits the old countdown or resets to float32 0.17 according to the outgoing record. See [Common-action startup and clock chaining](#common-action-startup-and-clock-chaining) for transition precedence and initializer settings. Replay is a fresh common-record startup, distinct from the isolated motion sampler's native loop-gap path.

### Pose dispatch

Native `0x1B8948` chooses between the per-bone helpers and the direct animated-channel path. The player uses helpers when the clock is dirty, blending remains active, or the blend expires on this update and marks the clock dirty. Helpers apply named component masks, constant values, and missing-bone rest/unit-scale fallbacks as documented in [Native pose sampling](#native-pose-sampling).

Once those conditions clear, the native `0x1B0C30` path walks only animated channels. The port updates named tracks marked `animated` and leaves constants and missing bones untouched. It does not reapply helper fallback values on every bulk update. Bulk channel routing uses the parsed named forward mapping; contextual native rebinding is not inferred. Across action packages, named component masks must match or the tool rejects the action.

The older isolated-pose and explicit-transition samplers retain their helper-based evaluation contracts. This automatic player adds the direct-channel dispatch path. Raw pose traces retain native-style quaternion results; glTF rotations are normalized by the existing exporter.

HandAni uses discrete sampled requests and carries negative requests across evaluated clips. That is a preview policy, not an emulation of the full native special-node callback pipeline. Facial programs, world/root-state resets and root-motion accumulation are not applied.

### Verification

All 130 unit tests pass. Thirteen player tests cover initial state, constant/missing-track preservation in bulk mode, animated sampling, terminal pose before startup, positive carry ordering, cleared entry bridges, blend reset/expiry dispatch, multiple replays, terminal hold, hand retention, contextual-mask rejection, and automatic sampling.

`validate_action_player.py` composes original-instruction oracles for scalar timing, dispatch selection, startup arguments and constant-bone helper math. It checks 128 synthetic chains: 768 input steps and 880 pose evaluations across advance, replay, jump, blend-reset, eight component masks, scale enablement and two speeds. It also checks reference tail instructions showing pose return precedes terminal callback. This is not a single full-program emulator: constructors, binding fixtures and the high-level composition remain supplied by the validation harness. Animated key sampling and HandAni are covered by regression/integration checks, not this constant-pose instruction oracle.

The Goku integration check reads 601 pose samples and 603 evaluations (24 helper, 579 animated-channel updates), compares scalar states/startup events with the saved clock trace, checks finite local transforms and hand ranges, and validates glTF buffer/accessor and animation counts. It does not establish rendered fidelity or whole-game equivalence. Host IEEE float32 and substituted trig functions retain the precision limits in [Native pose sampling](#native-pose-sampling).

```sh
python -m unittest discover -s tests
python -m tests.validation.validate_action_player SLES_541.61 tests/validation/action_pose_validation.json --gltf examples/goku_action_232_native_poses.gltf --pose-trace examples/goku_action_232_native_poses.json --clock-trace examples/goku_action_232_native_clock.json
```

Unsupported common flags, unresolved motions, table fall-through, invalid jumps, zero-range common startup, and excessive per-tick transition counts retain the rejections documented in [Common-action startup and clock chaining](#common-action-startup-and-clock-chaining). See `tests/validation/action_pose_validation.json` for the audit report.

## Explicit clip transitions

`arika/motion/transitions.py` previews a user-authored schedule of motion switches. It combines the recovered native scalar clock and one-/two-source bone helpers across different MOT2 clips. It retains the current live pose and hand selections when switching clips.

Switch times and blend settings are explicit inputs. They are not recovered game events or measured native action-transition timestamps. The existing common-table sequence preview remains separate.

### Use

```sh
python -m arika.motion.transitions animate extracted/ply/p01/p01act.cht examples/goku_transition_schedule.json transitions.gltf --model extracted/ply/p01/p01a.mdl --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 120
python -m arika.motion.transitions sample extracted/ply/p01/p01act.cht examples/goku_transition_schedule.json transitions.json --model extracted/ply/p01/p01a.mdl --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 5 --rate 120
```

`animate` exports a body-and-hands glTF with neutral facial playback. Textures are found beside the model, or selected using `--textures`. `sample` records local TRS, clock state, selected segment, hands, and any two-source entry bridge. Output metadata includes the normalized schedule, each switch's resolved binding, and the outgoing sample time. The first clip starts from model rest.

The included five-second `examples/goku_explicit_transitions.gltf` switches from ID 232 variant 0 to variant 1 with looping, then returns to variant 0 in reverse. Its switch times are a demonstration chosen in `examples/goku_transition_schedule.json`.

### Schedule

```json
{
  "segments": [
    {"at": 0, "motion_id": 232, "variant": 0, "blend": 0.17},
    {"at": 1.3333333333333333, "motion_id": 232, "variant": 1, "blend": 0.17, "loop": true},
    {"at": 3.2, "motion_id": 232, "variant": 0, "blend": 0.25, "reverse": true}
  ]
}
```

| Field | Meaning | Default |
| --- | --- | --- |
| `at` | Wall-time switch point, in seconds | Required |
| `motion_id` | CHT logical motion ID | Required |
| `variant` | Zero-based CHT variant | 0 |
| `blend` | Incoming live-pose blend duration in scaled clock time | 0.17 |
| `speed` | Incoming clock speed, with native floor 0.01 | 1 |
| `start_frame` | First frame of incoming range | 0 |
| `end_frame` | Last frame; a negative value selects the clip's last frame | -1 |
| `reverse` | Play incoming range backward | false |
| `loop` | Repeat incoming range, including its one-frame seam | false |

The first switch must be at zero; subsequent times must strictly increase. Unknown fields, nonfinite values, invalid booleans, negative blends, unresolved CHT motions, and switches after the requested duration are rejected. At most 1,000 segments and 60 seconds are supported. Sample rates are 25, 30, 50, 60, 100, and 120 Hz.

### Transition structure

On a switch, the preview freezes the outgoing clip at its current clamped motion time and resets the incoming clock to its fresh baseline. The live bone pose is preserved. While the incoming position is within the baseline-to-first-key gap, the sampler mixes the outgoing sample into the incoming endpoint over one incoming frame period. In reverse, that endpoint is the incoming range's last frame. The incoming live-pose coefficient is then applied to the mixed target. After that interval, only the incoming motion supplies the target. Later loop seams use that motion's end/start samples as documented in [Native pose sampling](#native-pose-sampling).

This uses the two-source helper structure dispatched by native `0x1B84A0` and the math checked at `0x1B1B00`, `0x1B3370`, `0x1B4450`, and `0x1B63A0`. The preview owns the switch and outgoing-time capture policy. Native `0x1B8FB0` and `0x1D7120` also involve motion lists, callbacks, flags, and recursive carry processing; those functions have not been replaced by this explicit scheduler.

An event between output ticks splits that tick's delta: the old clock advances to the event, the switch occurs, and the new clock receives the remainder. That extra pose evaluation is part of this offline preview's contract. It is not a claim about the game's own tick ordering. A completed non-looping clip holds until the next scheduled switch. Repeating or interrupting a clip uses another schedule entry. No automatic common-table advance is inferred.

Component masks and fallback rules apply across both sources. Packages must have identical named component masks; contextual rig rebinding is rejected. An incoming scale-enabled motion with an outgoing motion lacking scale channels is also rejected when a bridge is evaluated. Special scale-helper inheritance across native action startup is still unported. Bone translation is local; root-motion accumulation and IK remain outside the preview.

HandAni uses discrete incoming clamped-time sampling and retains negative hand requests across switches. It does not blend special-node callbacks. Facial programs and gameplay callbacks are not scheduled by this tool.

### Verification

The package has 104 passing unit tests. Ten transition tests cover live-pose retention, mixing before the live coefficient, direct entry mixing, reverse entry, off-tick delta splitting, stopped outgoing clips, hand retention, schedule validation, unsupported component-mask rebinding, and future-event rejection.

`tests/validation/transition_preview_validation.json` records a 601-sample Goku integration check with two switches, two entry-bridge samples, finite local pose values, and glTF buffer/accessor and animation-count checks. It is an export integrity check, not validation of native gameplay orchestration. `tests/validation/native_pose_validation.json` separately records 3,200 one-source and 25,600 two-source helper cases matched under the documented host float32/trig model. PS2 hardware and original libm bit equivalence remain unverified.

```sh
python -m unittest discover -s tests
python -m tests.validation.validate_native_pose SLES_541.61 tests/validation/native_pose_validation.json --gltf examples/goku_explicit_transitions.gltf
```

## Native segment clock research

`arika-rs/arika_rules/src/clock.rs`, which `arika/motion/clock.py` traces, ports the scalar MOT2 player clock from the European beta's `0x001B9690` setup and `0x001B84A0` update paths. It exposes the timing state, unused delta carry, loop-gap interpolation factor and scalar blend countdown coefficient. This is a separate trace tool; existing action glTF previews retain their documented authored-frame timing model.

### Trace a mapped motion

```sh
python -m arika.motion.clock extracted/ply/p01/p01act.cht clock.json --id 232 --variant 0 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 2 --rate 60 --blend 0.17
```

CHT selection uses the existing exact ID/variant/bank mapping. The trace records the motion/package hashes, FPS, frame count, setup parameters and one snapshot per tick. Tick zero is the state immediately after fresh segment setup, including its special initialization update if applicable. It is not a snapshot of the native action handler's full startup sequence.

Options include `--start-frame`, `--end-frame`, `--speed`, `--blend`, `--stop-after`, `--reverse`, and `--loop`. `--duration` is required and bounded to `(0, 600]`; rates are 25, 30, 50, 60, 100 or 120. Input files are protected from output-path aliases.

### Recovered scalar behavior

- Intermediate arithmetic is rounded to float32. FPS is stored as float32 before computing its reciprocal. Speed has the native float32 floor of 0.01.
- Start is clamped to the authored range; a negative end chooses `frame_count - 1`. Reversed ranges are rejected.
- The forward setup baseline is one frame period before start. Reverse setup is one frame period after end. A normal first tick moves from this baseline; the full action handler may perform additional startup updates outside this isolated clock.
- Non-looping forward motion stops when its time reaches or exceeds end; reverse stops at or below start. It clamps the position and returns excess time divided by speed, in the caller's delta-time units. Once inactive, it returns the input delta unchanged.
- Active paused/nonpositive-delta updates do not advance and return zero carry. Inactive handling takes precedence over pause.
- Looping uses the stored baseline to include the boundary frame interval. The native subtraction/addition loop is reproduced with a guard against unrepresentable or excessive iteration. Time can lie in the short gap before start or after end; `wrap_fraction` records the native end/start interpolation coefficient. `sample_time` alone is clamped and does not reconstruct that blended pose.
- `--stop-after` controls the native field at player offset `+0x14`: positive values are a countdown in scaled motion time. Expiry truncates that update's motion delta and returns the unused time. Negative values disable this countdown. A value of zero triggers the initializer's immediate frame-period update, rather than acting as an immediate stop.
- A positive blend countdown at `+0x1C` decreases by scaled motion time. Its coefficient is float32 `1 - remaining / total`, becoming 1 when the remaining time is nonpositive. The native code can retain a negative countdown after expiry; the trace preserves it. If playback stops during a blend, the stored counter/coefficient can remain incomplete while the clock is inactive.
- The initializer also performs an immediate frame-period update when end equals start. The trace includes this as `initialization_tick`. Fresh setup is supported; reusing an existing player with preserved blend history is outside this tool's model.

The trace's flags belong to the low-level MOT2 player. In particular, MOT2 clock `0x10000` means loop and `0x20000` means reverse. These are distinct from identically numbered flags in the outer action-sequence records.

### Blend scope

The scalar coefficient at `0x001B8C34..0x001B8C44` is verified. Per-bone helper structure is now available separately in `arika/motion/pose.py`; see [Native pose sampling](#native-pose-sampling). A scalar coefficient trace alone is not a complete native skeletal blend.

Callback motion lists, root-motion accumulation, IK and hardware FPU quirks remain outside this isolated clock. `arika/motion/action_clock.py` now connects the supported common-action control/startup subset to scalar carry and blend inheritance; see [Common-action startup and clock chaining](#common-action-startup-and-clock-chaining). Full action pose/callback orchestration and the existing action exporter remain separate.

### Verification

All 78 tests pass. Eight added tests cover baseline/first tick, carry units, reverse, loop-gap fractions, scaled blend countdown, timed stop, pause/inactive precedence, special initialization updates and invalid setup.

`validate_native_clock.py` interprets the original ELF timing instructions with IEEE float32 operations and MIPS delay slots. It stops before the pose backend and compares position, stop timer, blend remaining, flags, unused carry and wrap coefficient bit-for-bit. The blend coefficient arithmetic is separately executed from the original divide/subtract instructions. Terminal/dirty flag cleanup is modeled from the subsequent code with callbacks absent.

The audit covers 4,444 steps across 456 setup combinations plus repeated-loop and early-exit checks. All compared fields match. Random cases use a fixed seed and include fractional frame ranges and noninteger FPS/speeds. This is an instruction-interpreter comparison, not a PS2 hardware capture or complete R5900 FPU emulator. The initializer translation is inspected and unit tested separately; this prefix oracle does not execute the full initializer.

```sh
python -m tests.validation.validate_native_clock SLES_541.61 tests/validation/native_clock_validation.json
```

See `tests/validation/native_clock_validation.json` and the reference traces `examples/goku_motion_232_native_clock.json` and `examples/goku_motion_232_reverse_clock.json`.

## Native pose sampling

`arika/motion/pose.py` connects the isolated native segment clock to local bone poses. This is a research port of the supplied SLES_541.61 binary's one-source and two-source blend structures, not the full native action player. The initial pose is the model rest pose; subsequent updates blend the current live pose toward the newly sampled motion.

### Commands

Use extracted assets and run these commands from this tools directory. Change the asset paths as needed:

```sh
python -m arika.motion.pose animate extracted/ply/p01/p01act.cht goku_pose.gltf --model extracted/ply/p01/p01a.mdl --id 232 --variant 0 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 2 --rate 60 --blend 0.17
python -m arika.motion.pose sample extracted/ply/p01/p01act.cht goku_pose.json --model extracted/ply/p01/p01a.mdl --id 232 --variant 0 --bank 0=extracted/ply/p01/p01act.pmt --bank 1=extracted/ply/p00/p00x.pmt --duration 0.2 --rate 60 --blend 0.17
```

`animate` exports body pose and automatic HandAni selections with a neutral facial program. Textures are found beside the model when possible; `--textures` overrides that path. `sample` writes raw local TRS values, clock state, and hand selections at each tick. The output begins at setup time zero and ends on the first sample at or after the requested duration. Supported rates are 25, 30, 50, 60, 100, and 120 Hz; duration is limited to 60 seconds. `--speed`, `--reverse`, and `--loop` control the segment clock. The blend duration is in the clock's scaled-time units.

For looping previews, add `--loop` and choose a duration long enough to cross the last frame. Add `--reverse` to run backward. The included `examples/goku_native_pose_loop.gltf` and `examples/goku_native_pose_reverse_loop.gltf` demonstrate both directions.

The example `examples/goku_native_pose_blend.gltf` contains a two-second ID 232 variant 0 preview at 60 Hz. It demonstrates an isolated segment starting from model rest, not the complete in-game action transition. Binding identity and precision limits are embedded in the export's `native_pose` extras. Raw pose traces are decoded game animation, so none is included in the repository; use `sample` to write your own.

### Reconstructed behavior

| Native source | Ported behavior |
| --- | --- |
| `0x1B2E20` | One-source live-pose blending without scale channels |
| `0x1B5C60` | One-source live-pose blending with scale channels |
| `0x1B1B00`, `0x1B4450` | Two-source target mixing followed by live-pose blending, without/with scale |
| `0x1B3370`, `0x1B63A0` | Two-source target mixing with direct pose assignment, without/with scale |
| `0x1B41C0`, `0x1B7910`, `0x1B2C80` | Track key selection structure and quaternion interpolation |
| `0x1B84A0`, `0x1B9690` | Clock update and setup; see [Native segment clock research](#native-segment-clock-research) |

The shared RFSM bone flags gate translation (bit 0), rotation (bit 1), and scale (bit 2). Components with cleared bits remain unchanged. Scale also requires a motion with scale channels. MOT2 descriptor flags are not a substitute for these shared component masks.

Translations and scales use `current + weight * (target - current)`. Each update reads the current live pose: a translation from 0 toward 10 at weight 0.5 becomes 5, then 7.5 on a second update. A missing motion bone uses the explicit rest translation and rotation, and unit XYZ scale. The standalone sampler supplies model rest as that explicit buffer.

Quaternion blending computes the dot product in Y, X, Z, W order, flips the target for a negative dot, and uses shortest-path spherical interpolation when `1 - dot > float32(0.001)`. The near-parallel branch uses a weighted linear combination without normalization. The raw JSON trace preserves that result; the existing glTF exporter normalizes exported rotations to satisfy its rotation representation.

Track sampling uses float32 time, snaps to a key when its difference is below float32 `1e-5`, holds endpoints, linearly interpolates vectors, and uses the same quaternion blend structure for rotations. The clock's final update is applied before holding the completed pose. Hand selections carry across ticks, including the special initialization tick.

### Loop boundary

The native period includes a one-frame interval between the last and first keys. After the first wrap, that interval samples the end and start poses separately, then mixes end toward start using the clock's `wrap_fraction`. Reverse playback traverses the same mix in the opposite direction. Setup before the first wrap retains the native clamped endpoint behavior. Large time steps can skip this short interval entirely.

The two-source target is computed before applying the live-pose coefficient. Missing bones use the same explicit rest TR and unit-scale fallback. When only the first source is missing, the native helper reverses the source operands and uses `1 - fraction`; the port retains that order for float32 rounding and quaternion signs. When both sources are missing, it directly applies the fallback rather than interpolating identical fallback values. `apply_bone_pair` exposes the helper structure separately for research; the looping CLI supplies two times from the same motion.

HandAni remains a discrete clamped-time preview selection; it is not interpolated through the skeletal seam. Full native special-node callback behavior remains outside this port.

### Validation and limits

`validate_native_pose.py` interprets the original ELF's constant-track and missing-node instruction paths. It checks 3,200 one-source cases and 25,600 two-source cases. The latter cover all eight component masks, all four source-presence combinations, scale enablement, active/inactive live blending, three live coefficients when active, and five source fractions. Twenty pose sets include identical, antipodal, and near-parallel quaternions. Native memory-copy and trigonometric calls are substituted with host functions. Run:

```sh
python -m tests.validation.validate_native_pose SLES_541.61 tests/validation/native_pose_validation.json --gltf examples/goku_native_pose_blend.gltf
python -m unittest discover -s tests
```

The validator requires the exact reference ELF SHA-256 recorded in its report. Float operations use separately rounded IEEE float32 arithmetic, including emulated accumulator instructions. Matching these checks does not establish PS2 hardware or native-library bit equivalence. Animated key sampling has regression tests and code tracing, but is not covered by the constant-track instruction oracle.

The single-motion sampler does not implement full action startup and callback ordering, contextual bone binding, root motion, or IK. `arika/motion/transitions.py` provides explicit authored switches between clips; see [Explicit clip transitions](#explicit-clip-transitions). `arika/motion/action_player.py` now integrates the supported automatic common-action subset and native helper/direct-channel dispatch; see [Automatic common-action skeletal previews](#automatic-common-action-skeletal-previews). Full gameplay orchestration remains unported. Sequence previews and facial timeline exports retain their existing timing.
