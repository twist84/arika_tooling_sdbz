# The main menu: how its shared parts move

The scheduler, and what it moves.

- [Shared-menu scheduler](#shared-menu-scheduler)
- [Shared banner motion](#shared-banner-motion)
- [Shared small-component animation](#shared-small-component-animation)
- [Shared tiled-element scroll](#shared-tiled-element-scroll)
- [Shared ten-slot companion effects](#shared-ten-slot-companion-effects)
- [Tile/companion owner lifecycle](#tilecompanion-owner-lifecycle)
- [Native menu strip clock and clipping](#native-menu-strip-clock-and-clipping)
- [Rotated strip quads and animated geometry previews](#rotated-strip-quads-and-animated-geometry-previews)

## Shared-menu scheduler

Banner callbacks can now use the recovered implementation in [Shared banner motion](#shared-banner-motion). The `--banner` example mode enables that motion; the original no-op-child example remains available for comparison.

Report version 14 adds `shared_scheduler`; `arika/menu/menu_shared.py` implements the shared controller's update, entry wait, staggered starts, overlay fade and exit wait. Banner and small-component animations are caller callbacks. The inner tile/companion owner can run through those callbacks using `arika/menu/menu_owner.py`.

### Recovered order

Native update `0x00377DE0` returns immediately when shared phase +208 is zero. Otherwise it performs these actions in order:

1. Update banner (+256), then tile/companion owner (+384).
2. Update the seven small components in index order.
3. Run overlay fade `0x00377F40`.
4. Increment shared age +216, subtracting 99999 once only if the result is strictly greater than 99999.
5. Dispatch the shared phase callback from table `0x004F1C10`: entry `0x00377FB0`, active `0x003780E0`, exit `0x003780F0`.

All three phase fields are distinct: phase +208, subphase +212 and float age +216. The started count at +220 is initialized to zero, but is not cleared by phase transitions or the exit request. Overlay-hidden byte +224 starts at 1; setup `0x00377A70` writes overlay alpha +172 to zero. The scheduler initialization helper models these fields and zero small phases, without allocating or configuring GPU sprites.

### Entry sequence

Entry subphase 0 starts the banner then inner owner and advances to subphase 1. The children have already received their update for that pass, so the newly started owner performs its entry callback on the following shared update. Its first timer/spawn callback follows one pass later. Under the example's explicit shared start at sample zero, the first event RNG input occurs at sample 2.

Subphase 1 checks each small component after its update. A component starts only when its phase is zero and shared age meets its threshold. Starting sets its phase to 1, invokes the caller's start callback, and increments the shared count. Thresholds from `0x004A9F80` are:

| Component | Shared age threshold | Example sample |
|---:|---:|---:|
| 0 | 10 | 9 |
| 1 | 30 | 29 |
| 2 | 40 | 39 |
| 3 | 20 | 19 |
| 4 | 25 | 24 |
| 5 | 35 | 34 |
| 6 | 15 | 14 |

The count is a count of starts, not an independent set of seven completion flags. If a caller makes an already-started component inactive again, the native scheduler can start/count it again. The implementation preserves that rule instead of inventing a deduplication guard.

After count reaches seven, entry subphase becomes 2 and age resets to zero. After a further 15 updates (GP-19712), the overlay-hidden byte clears, alpha resets to zero, and shared phase becomes 2 with subphase/age zero. The active callback returns zero, so it does not automatically trigger exit.

### Fade and exit

Fade runs before phase dispatch. When the overlay is enabled and alpha is below the target 0.5 (GP-19708), it adds float32(0.1 * 0.5), clamping an overshoot to 0.5. Entry therefore enables the overlay at alpha zero; its first fade increment occurs on the next pass. Alpha already at or above the target is left unchanged, as is alpha while the overlay is hidden.

Exit request `0x003782C0` writes phase 3, subphase 0 and age zero. The first exit callback starts banner exit and advances subphase. Once age reaches 10, shared phase/subphase/age become zero. Child updates and fade still run on that final pass. The request neither resets the count nor calls inner-owner exit; when shared updates stop, the inner owner's phase can remain 2 while its updates are frozen. No separate inner exit trigger is inferred.

This update gate does not determine whether an independent draw call occurs. Existing shared draw order and overlay draw gating are documented in `research/MENU_GEOMETRY.md`; final visibility/depth compositing remains unresolved.

### API and reproducible example

`step_shared(state, kernel, child)` invokes `child(role, index)` for updates/starts and returns the ordered call list. Child update callbacks can mutate `state['small_phases']` before entry readiness checks. The caller owns banner/small animation data and the actual outer activation moment. `request_exit(state)` models the verified exit request. Initialization leaves phase zero; choosing phase 1 is an explicit diagnostic activation, not a newly recovered outer-menu call.

```sh
python examples/menu_shared_schedule.py examples/menu_shared_schedule_trace.json
```

This example starts shared phase 1 before sample zero, uses native RNG seed 1, runs the recovered inner owner, and requests shared exit at sample 120. Banner/small animation callbacks are explicitly no-ops; scheduler writes to their phase flags remain. These choices are recorded in the JSON's limits. The trace runs 140 samples. The shared controller stops at sample 129; later samples confirm that the inner owner remains active but frozen. `previews/menu_shared_schedule.svg` visualizes phase transitions, small starts and overlay alpha. Its horizontal axis is diagnostic update samples, not native elapsed time.

### Validation and scope

All 65 menu tests pass. New checks compare 600 controlled shared updates against the extracted native instructions, including callback order, child readiness changes, phases/subphases, counter changes, age wrap and fade boundaries. The native shared update, fade and phase callbacks execute directly in the scalar interpreter. Banner/owner/small operations and small readiness queries are controlled stubs in these comparisons; this does not validate unresolved child animation curves.

A 70-update entry/fade sequence verifies every staggered start and the additional wait. Other cases cover busy children, readiness changing during child updates, exit-request writes, the ten-update exit and the inactive freeze. The example separately integrates the previously verified inner owner. The interpreter gained byte stores and direct calls into loaded function words; the entire existing menu suite still passes.

The timeline was rendered for visual inspection. Outer menu activation timing, banner/small animation curves, textures, viewport clipping, full compositing and captured global RNG ordering remain pending. Arithmetic uses host float32 and does not establish PS2 hardware bit accuracy.

## Shared banner motion

Small-component motion is now available in [Shared small-component animation](#shared-small-component-animation); add `--small` to the integrated example. Earlier examples retain their original behavior by default.

Report version 15 adds `shared_banner`. `arika/menu/menu_banner.py` ports the shared banner's entry and exit curves, phase dispatch and plain-sprite geometry. The integrated shared-scheduler example can now run real banner updates alongside the recovered tile/companion owner. Small-component animation callbacks remain unresolved.

### Native evidence

| Role | Address |
|---|---|
| Initial phase/age/offset writes | `0x003783C0` |
| Banner update | `0x00378480` |
| Entry curve callback | `0x00378590` |
| Active callback (returns zero) | `0x00378610` |
| Exit curve callback | `0x00378620` |
| Draw placement | `0x003786A0` |
| Start entry / start exit | `0x003786F0` / `0x00378700` |
| Scalar interpolation helper | `0x002C2C10` |

Table `0x004F1C30` contains entry/active/exit callbacks at offsets 8/12/16. The extractor verifies these and the six initialization words. Initialization writes phase +112 and float age +116 to zero, X offset +120 to -512, and Y offset +124 to zero. Source setup uses resource entry 2, UV X/Y/W/H (0, 256, 264, 48) and depth 99.

### Curves and transitions

| Curve | Value address | Time address | Sample count | Values | Times |
|---|---|---|---:|---|---|
| Entry | `0x004FA680` | `0x004FA688` | 2 | -256, 0 | 0, 10 |
| Exit | `0x004FA698` | `0x004FA6A0` | 2 | 0, -256 | 0, 5 |

For these verified finite, increasing two-sample curves, the native helper linearly interpolates inside the interval and returns endpoint values outside it. The port rounds subtraction, division, multiplication and addition to host float32. The supported API rejects non-finite values, mismatched arrays and non-increasing times; it does not claim to reproduce malformed/native out-of-bounds curve behavior. The native helper reads a trailing time word on its fallback path; test memory includes the actual adjacent sample-count word.

Start entry writes phase 1 and age zero without changing offsets. Consequently the banner remains at initial X=-512 on the start pass. The following update increments age to 1 and samples entry, producing X approximately -230.4. This jump is preserved rather than smoothing from -512. At age 10, entry snaps to its last sample, sets phase 2 and resets age. Active returns zero, so the banner remains active.

Start exit writes phase 3 and age zero, also preserving offsets. Exit reaches -256 at age 5, then sets phase/age to zero. Inactive updates leave all fields unchanged. Every nonzero phase increments age and subtracts 99999 once only when the result is strictly greater than 99999; unsupported nonzero phase values increment age without invoking a curve callback.

Drawing adds base (0, 16) to the offsets. The native shared draw calls banner drawing independently of its update phase, so an inactive banner still has a geometry position. The port does not invent phase-based hiding. Texture sampling, viewport clipping, alpha and final scene depth ordering are outside this diagnostic geometry.

### Integrated example

```sh
python examples/menu_shared_schedule.py examples/menu_shared_banner_trace.json --banner
```

`--banner` enables recovered banner start/update/exit callbacks in the shared-scheduler example. Its default behavior and older trace are preserved. The version 2 trace records banner phase, age, offsets and geometry each sample. Shared activation at sample zero, native RNG seed 1, and shared exit request at sample 120 remain authored choices. Small-component animation callbacks remain explicit no-ops; their scheduler phase writes are retained.

The entry completes at sample 10. Shared exit starts banner exit at sample 120 after that pass's banner update; the banner completes exit at sample 125. The parent continues updating through sample 129. `previews/menu_shared_banner.svg` contains the resulting banner-only geometry animation, sampled every update. Its 60 ticks/s is an authored display rate, not a native timing measurement. The SVG renderer now supports the single-piece banner preview without changing previous strip/tile/companion behavior.

### Validation

All 69 menu tests pass. New tests compare 520 curve samples against the actual interpolation instructions, including before/after endpoints and fractional ages. Another 180 lifecycle cases compare banner phase, age and both offsets against actual update/callback/interpolation instructions, including real nested native calls, inactive/unknown phases and age wrapping. Start/exit helpers are checked for offset preservation and return-delay writes. Tests also verify endpoint geometry and invalid input rejection.

The original shared-scheduler example regenerates identically with banner motion disabled. The integrated banner example checks entry/exit endpoint samples. A mid-entry SVG sample was rendered for static inspection; interactive playback remains untested. These comparisons use host float32 and do not establish PS2 hardware FPU/accumulator bit accuracy or native rendered pixels.

Remaining work: small-component curves and lifecycle, actual outer activation/exit timing, captured global RNG synchronization, texture selection/sampling, clipping and full compositing.

## Shared small-component animation

Report version 16 adds `shared_small_animation`; `arika/menu/menu_small.py` implements entry displacement, lifecycle dispatch and state-gated geometry for all seven shared small components. The shared-scheduler example can now update these components alongside the recovered banner and companion owner.

### Native evidence

| Role | Address |
|---|---|
| Initialize small component | `0x00376A00` |
| Update dispatch | `0x00376AC0` |
| State-gated draw | `0x00376C20` |
| Start entry | `0x00376C70` |
| Request stop | `0x00376C90` |
| Entry-start callback | `0x00376D10` |
| Entry-update callback | `0x00376DF0` |
| Shared interpolation helper | `0x002C2C10` |

The seven concrete tables at `0x004F1A50 + 64 * index` override the base active callback with a function returning zero. This matters: the base table's active callback returns one, but these concrete components remain active after entry. The extractor verifies entry callbacks, the concrete active return, the no-op active-start callback, and completion callbacks. Setup direction bytes are read from native instructions, including stores in call delay slots.

| Component | Direction X/Y | Setup |
|---:|---|---|
| 0 | 1, 0 | `0x00376F90` |
| 1 | 1, 1 | `0x00377110` |
| 2 | -1, -1 | `0x00377290` |
| 3 | 1, -1 | `0x00377410` |
| 4 | -1, 0 | `0x00377590` |
| 5 | -1, 1 | `0x00377710` |
| 6 | 0, 1 | `0x00377890` |

Resource entry 3, UV rectangles, base positions and setup evidence reuse the existing shared-layer extraction. Depth is 5. Component 2's base remains the verified startup zero-fill position; subsequent runtime writes are not inferred.

### Entry curves

The approach curve uses times (0, 5) at `0x004FA630` and values (256, 0) at `0x004FA638`. At ages at least 5, a second curve is added using age minus 5:

| Bounce times | Bounce values |
|---|---|
| 0 through 12, inclusive | 0, 3, 6, 3, 0, 2, 4, 2, 0, 1, 2, 1, 0 |

These arrays begin at `0x004A9F00` and `0x004A9F40`. Interpolation is the same host-float32 reconstruction verified for the banner. The resulting scalar displacement is multiplied independently by signed direction X and Y.

Starting entry sets phase 1, resets age to zero, and immediately computes offsets at age zero: 256 times each direction. Unlike banner start, small-component start does write offsets on the start pass. Entry completes at age 5 + 12 = 17, sets phase 2, and resets offsets to the startup reset position (0, 0). Age is preserved at 17, not reset by this transition.

### Lifecycle and visibility

Phase is at +4, float age at +8, offsets at +112/+116 and signed direction bytes at +120/+121. Inactive phase zero skips updates and drawing. Nonzero phases increment age, subtracting 99999 once only when the result is strictly greater than 99999.

| Phase | Behavior for these seven concrete components |
|---:|---|
| 1 | Entry curve; completion selects phase 2 without clearing age |
| 2 | Active callback returns zero; remain active |
| 3 | Completion callback returns one; select phase 2 without clearing age/offsets |
| 4 | Completion callback returns one; become inactive without clearing age/offsets |
| Other nonzero | Increment age without invoking a phase callback |

The stop helper sets phase 4 and calls a no-op callback; the next update becomes inactive. The shared exit scheduler does not itself issue these stop requests, so the example does not invent them. Geometry exports include every nonzero phase, matching the native state-gated draw. Positions are base plus current offsets; textures, clipping and scene compositing remain outside the preview.

### Integrated example

```sh
python examples/menu_shared_schedule.py examples/menu_shared_children_trace.json --banner --small
```

`--small` enables recovered small starts/updates and feeds their phases back into the shared scheduler before readiness checks. It can be used independently of `--banner`. Both options default off, preserving previous examples. Version 3 integrated traces add each component's phase, age, offset and optional geometry. Initialization at sample zero, seed 1 and shared exit at sample 120 remain authored diagnostic choices.

The shared stagger starts the last component at sample 39; all seven have completed entry by sample 56. The shared phase becomes active at sample 54, so the last component can still be finishing its bounce after that transition. The parent stops updating at sample 129; active children then freeze without invented stop calls.

`previews/menu_shared_small.svg` animates the seven components with a distinct color per component, every-update sampling and an authored 60 ticks/s. Static viewers show the first sample, which has no active components. A later sample was rendered for inspection. The preview represents recovered geometry motion, not textured native output or a measured game tick frequency.

### Validation and scope

All 72 menu tests pass. New tests compare 1,050 updates against actual native dispatch and curve instructions across all seven concrete components, six phase values, entry boundaries and age-wrap cases. Complete start, 17-update entry, active and stop sequences also execute against the native instructions. Tests check direction bytes, bounce values, signed float offset bits, age preservation, base geometry and inactive draw suppression.

The interpreter executes nested interpolation calls; only known no-op/constant concrete callbacks are supplied from verified instruction patterns. The earlier scheduler and banner examples regenerate identically with small motion disabled. The integrated example checks settling and shared-phase timing. Host float32 comparisons do not establish PS2 hardware FPU/accumulator accuracy. Interactive SVG playback remains untested.

Next work: actual outer menu activation/input/exit timing, item-specific animation curves, captured RNG synchronization, textures, viewport clipping and final compositing.

## Shared tiled-element scroll

`arika/menu/menu_tiles.py` ports the isolated shared-menu tile phase and two-copy placement calculation. The version 9 main report includes the relevant native words and constants in `tile_scroll_kernel`.

```sh
python -m arika.menu.menu_tiles SLES_541.61 tiles.json --svg tiles.svg
python -m arika.menu.menu_tiles SLES_541.61 tiles_offset.json --phase 1024 --offset 20 -10 --steps 120
python -m unittest discover -s tests -p 'test_menu*.py'
```

The tool uses the supported ELF's recovered base position (0, 320), resource entry 2, source rectangle (0, 384, 512, 128), and initial sprite depth 85. X/Y animation offsets default to explicit zero and can be supplied using `--offset`. This is not an integrated owner animation/state simulation.

### Native placement

Draw helper `0x00376290` computes the horizontal span as signed source U1 minus signed source U0. For the researched asset, that is 512 pixels. It divides this span by 2048 and computes:

```
x = base_x + offset_x - phase * (span / 2048)
y = base_y + offset_y
```

It draws at (x, y), increments X by one span, draws again, then increments X by one more span even though there is no third draw. The port preserves this final embedded-sprite position as well as the two emitted quads. Signed endpoint spacing is kept separate from the absolute source extent used by plain-sprite geometry.

The update helper `0x003761B0` advances the float phase by one and subtracts 2048 once when it reaches or exceeds that value. The isolated tool reuses the already-ported float32 single-subtraction clock. It does not replace this with general modulo.

At phase 2047 with zero offsets, the two X positions are -511.75 and 0.25, and the final stored X is 512.25. The next ordinary phase is zero. The source dimensions and positions remain float32 inputs to the diagnostic geometry; there is no texture sampling or native scissor/compositing pass.

### Companion behavior remains separate

The same native update routine decrements a separate random-event timer and may call a companion spawn path before advancing phase. That behavior is not ported. The native draw helper also calls `0x003763B0` and `0x00376600` after drawing both tiles; the latter visits ten 112-byte companion slots. These calls are recorded, not executed by the exporter.

The scalar test interpreter stubs those two direct calls and captures the two tile sprite draws. Clock comparisons initialize the event timer to a positive value so the event does not fire. Accordingly, the validation covers the no-event phase path, not the random-event branch or companion rendering. This shared companion system is distinct from the six-slot item-3 particle system documented in `research/MENU_GEOMETRY.md`.

### Validation

Forty menu tests pass:

- 264 tile draw cases match interpreted native positions, depths, final stored position and companion-call sequence.
- 264 phase updates match the native no-event path, with the event timer's decrement also checked.
- Additional tests cover seam/wrap boundaries, signed endpoint spacing and invalid inputs.

The interpreter and port use host float32 arithmetic. The comparisons do not establish PS2 FPU/accumulator hardware bit accuracy, texture sampling or native pixel output.

### Included example

`examples/menu_tile_trace.json` contains 2,050 samples and 4,100 quads, including phases 2047, 0 and 1 across the wrap. `previews/menu_tile_scroll.svg` is its animated geometry preview. It uses the existing discrete SVG renderer with an authored display rate of 60 ticks/s and sample stride 15; those values do not establish the game's tick frequency.

The SVG's initial sample was rendered for static visual inspection. Interactive browser playback remains untested here. Open it in a browser supporting SVG animation; static viewers may show just the first sample. Viewport clipping, textures, visibility and depth ordering are not rendered.

The tile pass remains separate from the static menu diagrams because its positions depend on phase. `plain_sprite_geometry.separate_passes` now identifies that export path rather than calling the calculation unresolved.

### Next work

Shared companion lifecycle rules are now ported in [Shared ten-slot companion effects](#shared-ten-slot-companion-effects) with explicit diagnostic random inputs. Next: runtime positions/global RNG synchronization, textures and owner animation/visibility/compositing. The exporter still does not reproduce a full native menu frame.

## Shared ten-slot companion effects

`arika/menu/menu_companions.py` ports the isolated shared companion pool's spawn, movement, retirement and event-timer rules. The version 10 report adds `shared_companions`: three native templates, slot layout, relevant instruction words and unresolved reset-position addresses. This system is distinct from the six-slot item-3 particles.

```sh
python -m arika.menu.menu_companions SLES_541.61 companions.json --svg companions.svg --rng native --seed 1
python -m arika.menu.menu_companions SLES_541.61 replay.json --random-values examples/menu_companion_random_values.json
python -m unittest discover -s tests -p 'test_menu*.py'
```

Native RNG algorithm mode is now the default; see `NATIVE_MENU_RNG.md`. Its seed is an explicit context-state input, with default 1 as a diagnostic choice rather than a recovered game seed. Use `--rng python` for the earlier stream. `--random-values` accepts an array of nonnegative 31-bit integers. Every consumed value and role is recorded. Runtime context state and calls made by other game systems are not inferred.

### Slot and template rules

The pool contains ten 112-byte slots. Spawn scans in index order and uses the first inactive slot. A full pool consumes no spawn random inputs. A successful spawn consumes three inputs: template selection, height, then speed. Template selection is `(value >> 5) % 3`. Height/speed normalization is float32 `(value & 0x7FFF) * float32(1 / 32767)`.

All templates use resource entry 2 and start at X=576:

| Template | UV X,Y,W,H | Base depth | Y base/span | Speed base/span |
|---:|---|---:|---|---|
| 0 | 296, 200, 72, 40 | 86 | 320 / 20 | 0.5 / 0.2 |
| 1 | 368, 200, 144, 80 | 87 | 324 / 28 | 0.7 / 0.3 |
| 2 | 344, 280, 168, 104 | 88 | 352 / 32 | 0.9 / 0.2 |

The table at `0x004A9EA0` uses 28-byte records: four s16 UV fields followed by five floats. Y is base + span times its random fraction. Speed uses a separate random fraction. Final depth is base depth + float32(0.1) times the chosen speed. Decimal values in this table summarize the float32 values preserved in JSON.

Active slots subtract speed from X once per update. They retire only when the result is **strictly below -240**. Inactive slots are skipped. Retirement clears the active flag/speed and resets the sprite. Reset X/Y values at `0x004FC990`/`0x004FC994` have now been verified as zero-fill startup defaults; the CLI uses (0, 0). The standalone slot helper can still represent unknown reset values when no baseline is supplied. See `research/MENU_GEOMETRY.md` for the constructor correction and scope.

### Event timer and isolated schedule

The event timer subtracts one. When it reaches zero or below, the code attempts a spawn and resets the timer to 90 + 120 times a further random fraction. The timer input is consumed even when the pool is full; therefore a successful event consumes four inputs, and a full-pool event consumes one.

The default preview starts with empty slots, timer zero and tile phase zero. Each isolated active pass moves/retires slots, processes the timer/spawn event, advances tile phase, then exports active-slot geometry. `--schedule owner` now adds the verified inner owner's entry/active/exit dispatch; see [Tile/companion owner lifecycle](#tilecompanion-owner-lifecycle). Outer menu scheduling and native wall-clock frequency remain unresolved.

### Native helpers and validation

| Role | Address |
|---|---|
| First-free pool scan | `0x003766C0` |
| Slot spawn | `0x00376790` |
| Slot movement/retirement | `0x003768D0` |
| Slot draw | `0x00376950` |
| Pool update loop | `0x003765A0` |
| Pool draw loop | `0x00376600` |
| Owner event timer/phase | `0x003761B0` |

Fifty-two menu tests pass, including the added native RNG checks. The scalar interpreter executes the extracted companion helpers under controlled inputs:

- 192 spawn cases compare X, Y, speed, depth, active flag and UV setup.
- 134 slot updates compare movement, strict retirement and reset writes.
- 128 full-pool event-timer cases compare timer/phase values and RNG consumption. The spawn callback is stubbed to represent a full pool in these cases.

Other tests cover first-free selection, no spawn RNG consumption on a full pool, unknown reset positions, input validation and ten-slot SVG visibility timelines. GPU/resource callbacks are stubbed, not fully emulated. Both the port and interpreter use host float32 arithmetic; these checks do not establish PS2 hardware FPU/accumulator bit accuracy or native pixel output.

### Included example

`examples/menu_companion_trace.json` is the retained `--rng python --seed 1` example: 1,800 samples, 9,026 active-slot quads and 52 diagnostic inputs. `examples/menu_companion_random_values.json` contains those inputs alone. Replaying that array reproduced every frame, random-input role and final state. Native-mode examples are documented in `NATIVE_MENU_RNG.md`.

`previews/menu_companions.svg` animates the geometry. Colors identify slots; inactive slots are hidden. New sprites begin offscreen at X=576, so the first static sample may be empty. A later sample was rendered for visual inspection. Interactive browser playback remains untested here. The displayed 60 ticks/s and sample stride 15 are authored preview settings, not recovered game timing.

Textures, alpha, viewport clipping, depth compositing, global RNG synchronization and complete menu-state integration remain outside this preview.

## Tile/companion owner lifecycle

The parent shared scheduler is now ported in [Shared-menu scheduler](#shared-menu-scheduler), including child update/start ordering and entry/exit waits. It still delegates banner/small animations to callers.

Report version 13 adds `tile_companion_owner`. `arika/menu/menu_owner.py` reconstructs the inner owner holding the shared tiled sprite and companion event timer. It closes the gap between isolated active updates and the owner's entry/active/exit dispatch. The outer menu lifecycle remains separate.

### Native evidence and fields

| Role | Address |
|---|---|
| Initialize owner and pool | `0x00375F90` |
| Update owner | `0x00376080` |
| Entry callback: returns 1 | `0x003761A0` |
| Active timer/tile callback: returns 0 | `0x003761B0` |
| Exit callback: returns 1 | `0x00376280` |
| Start/restart | `0x00376390` |

Table `0x004F19F0` contains the entry/active/exit callbacks at offsets 8/12/16. The extractor checks those entries and the entry/exit return instructions. The report includes function words and the field map.

| Offset | Meaning | Initialize | Start/restart |
|---:|---|---|---|
| +112 | Owner phase | 0: inactive | 1: entry |
| +116 | Owner age (float) | 0 | 0 |
| +120 | Tile phase (float) | 0 | 0 |
| +124/+128 | Tile offsets | Startup reset X/Y: 0, 0 | Preserved |
| +132 | Event timer (float) | 0 | Preserved |
| Separate pool | Ten slots | Reset | Preserved |

Initialization also configures the tiled sprite; resource/GPU setup is not emulated here. Outer shared entry routine `0x00377FB0` calls start. Its occurrence relative to shared updates is outside this isolated schedule.

### Update order

Phase zero returns immediately: no age increment, movement, timer change or random input. Every nonzero phase increments age, subtracting 99999 once only when the result is strictly greater than 99999, then updates all companion slots. This precedes dispatch, including entry and exit.

| Phase before update | Callback/result |
|---:|---|
| 1: entry | Returns 1; set phase 2 and age 0; no event RNG or tile advance |
| 2: active | Run timer/spawn/tile clock; return 0 and remain phase 2 |
| 3: exit | Returns 1; set phase 0 and age 0 after a final movement/retirement pass |
| Other nonzero | No callback; retain phase after age increment and slot update |

The active callback does not move slots. The port factors `advance_event` from the previous `step_state` so owner updates move slots once before processing the event. Existing isolated `step_state` behavior is preserved.

The first update after explicit start performs entry. The following update processes timer zero, attempts the first spawn and advances tile phase to 1. Restart resets tile phase while preserving the timer and slots. The fixed active callback never naturally enters exit; tests inject phase 3 to check that branch without claiming an exit trigger.

Owner phase is an **update gate**, not a proven visibility gate. Shared draw `0x00378170` calls tile drawing independently of this phase; tile drawing then draws active companions. Exported companion geometry continues to follow active slots, without invented phase-based hiding.

### Export

```sh
python -m arika.menu.menu_companions SLES_541.61 owner_trace.json --schedule owner --rng native --seed 1 --steps 1801 --svg owner.svg
```

`--schedule active` remains the default. `--schedule owner` initializes the owner and explicitly starts it before sample zero. Version 4 traces add per-frame `owner_phase`, `owner_age` and dispatch metadata. Seed and start moment are diagnostic choices, not a captured game run.

`examples/menu_companion_owner_trace.json` contains one entry pass followed by 1800 active passes, 8559 quads and 48 random draws. `previews/menu_companions_owner.svg` shows isolated geometry. Removing the entry sample leaves matching positions, timers, tile phases and random draws against the existing native-seed-1 active trace. The SVG uses an authored 60 ticks/s, not measured native timing.

### Validation and limits

All 61 menu tests pass. Added checks cover:

- 580 owner updates across inactive, entry, active, exit and unexpected phases, age-wrap boundaries and event-timer boundaries. Dispatch and actual entry/active/exit instructions execute in the scalar interpreter. The pool callback delegates each slot to the independently interpreted native slot-update helper. Full-pool spawn attempts are stubbed and timer RNG consumption is checked.
- Initialization/start fields and timer/slot preservation on restart. Resource setup and pool initialization are stubs in the initialization comparison.
- Exit retirement followed by an inactive freeze.
- 1800 active steps after entry matching the older isolated schedule and final RNG state.

The default active CLI trace remains identical to the bundled earlier native trace. The owner SVG was rendered for static inspection; interactive SVG playback remains untested. Arithmetic uses host float32, not PS2 hardware FPU/accumulator emulation. Outer menu timing, exit requests, captured RNG synchronization, animation curves, textures and final compositing remain unresolved.

## Native menu strip clock and clipping

`arika/menu/menu_strips.py` ports the isolated strip clock (`0x003740D0`) and clipping/draw-command helper (`0x00374110`) for the supported `SLES_541.61`. It exports timed sprite command traces, not textured images or a complete menu player. The main research report is version 7 and includes the extracted instruction words under `strip_kernels`.

### Use

```sh
python -m arika.menu.menu_strips SLES_541.61 strip2.json --item 2 --steps 2522
python -m arika.menu.menu_strips SLES_541.61 strip6.json --item 6 --steps 2452
python -m arika.menu.menu_strips SLES_541.61 strip0.json --item 0 --origin 0 0 --steps 120
python -m unittest discover -s tests -p 'test_menu*.py'
```

All four strip origins can now be derived from the verified startup baseline: items 0/2/4/6 use (0, 0), (128, 86), (0, 134) and (208, 230), with zero component animation offsets. `--origin X Y` remains an explicit override. See `research/MENU_GEOMETRY.md`; startup defaults are not captured runtime positions.

`--phase`, `--motion-offset` and `--depth` default to zero and can be supplied explicitly. The trace draws at the current local phase, then steps the strip clock once. This is an explicit isolated schedule; native owner callback ordering and wall-clock tick frequency are not established. There is no inferred FPS or gameplay timing.

### Recovered behavior

The clock rounds to float32, adds one, and subtracts the period once when the new phase reaches or exceeds it. It does not use general modulo: phase 7 and period 3 become 5, matching the helper even though that input is outside an ordinary in-range cycle.

The drawing helper selects a source extent from width for orientation 0 or height for nonzero orientation. It subtracts one from that extent, divides by the period, and offsets the initial X position by negative phase times that rate. It then visits exactly two strip pieces:

1. Copy the original UV rectangle for the piece.
2. Clip the left edge against start + motion offset, adjusting source U or V and the remaining extent.
3. Clip the right edge against end + motion offset, truncating the clipped amount to an integer.
4. Emit a sprite command only if the remaining extent is positive, using remaining extent + 1 as the source width/height.
5. Advance the X position by the remaining extent and increase depth by one, including when no command was emitted.

Signed-16-bit source-coordinate/extent updates and float32 scalar steps are preserved. The port supports the positive signed-16-bit source dimensions used by the recovered descriptors. It rejects invalid periods, non-finite parameters and inverted clip ranges.

Each emitted command contains the clipped UV X/Y/width/height, sprite X/Y position, depth, rotation and anchor mode. Orientation 1 selects float32 pi/2 rotation and anchor mode 3; orientation 0 uses zero rotation and anchor mode 1. The rotation is recorded as a command input; rotated quad rasterization is not implemented here. The phase is unchanged by drawing; the depth increases belong to the embedded sprite's per-draw state, not the strip clock.

### Validation

Thirty menu tests pass. A separate scalar interpreter executes the extracted native clock and complete clipping helper. It handles the helpers' branch delay slots, signed integer shifts/conversions, float comparisons and accumulator operations. The UV-setter and sprite-draw calls are intercepted to capture the emitted commands; their downstream rendering is not emulated.

- 280 clipping cases compare command count, exact UV rectangles, float-bit X/Y and depth, and final embedded-sprite X/depth.
- 280 clock cases compare the resulting phase bits.
- Cases include all four researched strip descriptors at six phase boundaries, plus 256 deterministic synthetic cases covering both orientations, zero-length output, clip edges and fractional/negative offsets.

Both implementations use host float32 arithmetic with a host-modeled accumulator. The checks validate the instruction/control-flow port under those arithmetic semantics. They do **not** establish PS2 hardware FPU/accumulator bit accuracy or native pixel output.

### Included traces

`examples/menu_strip_item2_trace.json` has 2,522 samples and 4,897 clipped sprite commands. `examples/menu_strip_item6_trace.json` has 2,452 samples and 4,544 commands. Both use ELF-derived origins with explicit zero animation/depth inputs; both include the phase wrap back to 0 and then 1. They do not claim to reproduce an actual captured game frame sequence.

### Remaining work

Restricted rotated geometry previews are in [Rotated strip quads and animated geometry previews](#rotated-strip-quads-and-animated-geometry-previews); the shared tiled element's scroll calculation is now in [Shared tiled-element scroll](#shared-tiled-element-scroll). Next: texture sampling, runtime positions and owner animation/visibility/compositing. Companion/particle playback is separate. These previews still do not reconstruct a native menu frame.

## Rotated strip quads and animated geometry previews

`arika/menu/menu_strip_preview.py` converts isolated strip command traces into rotated vertex data and animated SVG diagrams. It supports the two recovered strip rotations only: zero and float32 pi/2. No textures, alpha/state playback or native compositing are rendered.

### Run

```sh
python -m arika.menu.menu_strip_preview SLES_541.61 examples/menu_strip_item2_trace.json strip2.svg --json strip2_quads.json
python -m arika.menu.menu_strip_preview SLES_541.61 examples/menu_strip_item6_trace.json strip6.svg --stride 1 --ticks-per-second 120
python -m unittest discover -s tests -p 'test_menu*.py'
```

The trace must match the supported ELF's SHA-256. Generate the command trace with `arika/menu/menu_strips.py` first; see [Native menu strip clock and clipping](#native-menu-strip-clock-and-clipping). Input/output paths must differ, and the exporter rejects unsupported rotations, invalid piece IDs and non-finite command positions/depths.

The examples `previews/menu_strip_item2.svg` and `previews/menu_strip_item6.svg` are included, along with full quad traces in `examples/menu_strip_item2_quads.json` and `examples/menu_strip_item6_quads.json`. Open the SVGs in a browser that supports SVG animation. Static image viewers may show only the initial sample.

### Rotation and anchors

The component-sprite geometry helper `0x002FD4A0` passes **negative sprite rotation** to matrix builder `0x001074E0`. The native matrix construction uses a polynomial and square-root sequence, then builds its two-dimensional basis. The version 8 report stores the polynomial constants from `0x00439520` and the relevant VU arithmetic words under `strip_rotation_kernels`.

The port evaluates that polynomial/basis with host float32 arithmetic for the two supported inputs. Under those semantics, the recovered bases are:

| Command rotation | Local X axis in screen coordinates | Local Y axis in screen coordinates |
|---|---|---|
| 0 | (1, 0) | (0, 1) |
| float32 pi/2 | (0, -1) | (1, 0) |

Vertices begin with the native anchor table scaled by absolute source UV extents. The basis is applied before adding the sprite position. The rotated strip uses anchor mode 3, whose local rectangle runs from -width to zero in X and from zero to height in Y. Thus a rotated source of width 100 and height 20 becomes a screen rectangle 20 wide and 100 high, extending right/down from its sprite position. Pixel UV endpoints preserve their source order; depth is retained as metadata.

This is a restricted geometry port, not a general arbitrary-angle VU trigonometry implementation.

### Animation semantics

The SVG uses discrete sample changes, not interpolated geometry. `--stride` defaults to 15 trace ticks between retained samples; the last sample is always included. `--ticks-per-second` defaults to 60 as an **authored diagnostic display rate**, not a recovered game tick frequency. Change it to speed up or slow down the preview. Per-sample timing uses the trace's tick positions, including a shorter final interval.

Each of the two strip pieces has its own polygon and visibility animation. A piece is hidden when that sample emitted no command. Cyan denotes piece 0 and orange piece 1. The 512 by 448 outline is a reference region; geometry is not raster-clipped or depth-sorted to reproduce the game.

### Validation and limits

Thirty-five menu tests pass. A separate masked-vector interpreter executes the extracted VU polynomial and basis-building words using host float32 arithmetic. Both supported bases match. All 9,441 commands from the two included full-cycle traces also match a separate transform using the interpreted matrices, including every emitted corner. Tests cover rotation direction, anchors, discrete SVG key times, missing-piece visibility and invalid input.

Both SVGs were rendered for static visual inspection. Interactive browser playback has not been checked here. The interpreter does not emulate VU flags, pipeline timing or hardware accumulator precision; these comparisons do **not** establish PS2 hardware bit accuracy. They also do not validate native texture sampling or pixel output.

The shared tiled element's scroll-position arithmetic is now ported in [Shared tiled-element scroll](#shared-tiled-element-scroll). Next: runtime position initialization, textures, and menu animation/visibility/compositing integration. Companion/particle playback remains separate.
