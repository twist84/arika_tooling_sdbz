# The main menu: how its items move

A chosen item comes, shakes and goes, and its character moves while it stays.

- [Selected-character common entry and exit](#selected-character-common-entry-and-exit)
- [Selected-item label entry and exit](#selected-item-label-entry-and-exit)
- [Common selected-item emphasis/shake](#common-selected-item-emphasisshake)
- [Per-part character idle: first verified callbacks](#per-part-character-idle-first-verified-callbacks)
- [CUSTOMIZE coupled per-part idle](#customize-coupled-per-part-idle)
- [VERSUS per-part idle](#versus-per-part-idle)
- [OPTIONS circular idle](#options-circular-idle)
- [DRAGON SUMMONING combined idle](#dragon-summoning-combined-idle)

## Selected-character common entry and exit

Report version 19 adds `item_character_animation`. `arika/menu/menu_characters.py` recovers the common whole-character entry/exit displacement used by all seven middle component groups. The textured viewer now animates this displacement with a **Recovered character entry/exit** toggle. Per-part idle and emphasis callbacks are not included.

### Evidence and curves

The concrete component tables reuse the seven `composite_layout.composites` vtables. Their initialization callbacks supply signed direction bytes at +24/+25. All seven use entry-update callback `0x0037F350` and exit-update callback `0x0037F3F0`. These callbacks increment age themselves; generic dispatcher `0x0037F100` does not increment age globally. The common entry math is `0x0037F500`, and exit math is `0x0037F6D0`. The report records these helper words and curve addresses.

| Item | Direction X/Y |
|---:|---|
| 0 | 1, 1 |
| 1 | 0, 1 |
| 2 | -1, 0 |
| 3 | 0, 1 |
| 4 | 1, 0 |
| 5 | 1, 1 |
| 6 | 0, -1 |

Entry uses times (0,10) at `0x004FA810` and values (512,0) at `0x004FA818`. After age 10 it adds the twelve-update bounce at `0x004AA2D0` / `0x004AA310`, with values 0,3,6,3,0,2,4,2,0,1,2,1,0. Entry completes at age 22. Exit uses times (0,10) at `0x004FA830` and values (0,512) at `0x004FA838`, completing at age 10. Samples are multiplied by the signed X/Y directions.

Geometry uses the existing `pose_part` function, which preserves each component's native addition/subtraction convention, anchor mode, per-part placement, UV endpoints and depth offset. Item 2 subtracts its component offset; this convention is retained rather than applying a generic translation to every character. Individual part offsets remain zero in this pass.

The preview uses entry component depth 45 and exit depth 15; character part depth adds 15 and its record's depth offset. The existing shared/selected depth queue is preserved. Settled geometry at sample 70 remains pixel-identical to the reference-corrected preview, including selected sky strips and arrows.

### Trace and scheduling

`examples/menu_character_trace.json` contains all seven independent character timelines. `trace_characters(report)` regenerates the trace. It starts the groups before sample zero, requests exit at sample 120, and removes character geometry at sample 130. Entry reaches the settled pose at sample 22. This is an authored visualization schedule, not recovered native selection/input timing.

The textured viewer embeds the trace. The new toggle compares recovered whole-character entry/exit with the earlier static pose. Label motion remains independently controlled. Scenery and effects retain their existing startup offsets and scrolling strips.

### Validation and limits

All 78 menu tests pass. New tests compare 560 common curve-helper calls against the actual native instructions, across all seven directions, entry and exit, endpoint/fractional ages and completion returns. Trace checks verify every settled quad against the previous geometry and every part's depth; exit visibility is checked at samples 129 and 130. The actual HTML JavaScript renderer also checks settled-character visibility and suppression after exit. The settled ORIGINAL PNG matches the preceding corrected preview pixel-for-pixel.

These tests validate the common displacement helpers, not the complete concrete character lifecycle. Concrete active callbacks can animate individual part offsets; phase-3 emphasis uses another helper. Those callbacks are deliberately not simulated. Likewise, outer selection timing, inter-component activation offsets, active idle motion, interruption behavior and native blending remain unresolved. Host float32 arithmetic is not PS2 hardware FPU/accumulator emulation; full-browser playback remains untested.

Next: individual character-part idle/emphasis motion and the actual selected-item activation schedule.

## Selected-item label entry and exit

Report version 17 adds `item_label_animation`. `arika/menu/menu_labels.py` reconstructs the entry, steady active and exit subset for all seven textured item labels. The textured viewer now enables this motion by default, with a **Recovered label motion** checkbox to compare against the previous startup pose.

### Evidence

| Role | Address |
|---|---|
| Label lifecycle update | `0x0037DF90` |
| Start entry / start exit | `0x0037E120` / `0x0037E140` |
| Entry-start callback | `0x0037E1C0` |
| Exit-start callback | `0x0037E290` |
| Entry curve callback | `0x0037E2D0` |
| Exit curve callback | `0x0037E3D0` |
| Emphasis callback (not ported) | `0x0037E460` |

Concrete label vtables and source rectangles reuse `composite_layout.layers.item_overlays`. The extractor verifies shared entry/exit callbacks, the active-start age reset and concrete active callbacks returning zero. Signed direction bytes are read from the concrete setup callbacks, including packed halfword stores.

| Item | Label | Direction X/Y |
|---:|---|---|
| 0 | ORIGINAL | 1, 0 |
| 1 | Z SURVIVOR | 1, 0 |
| 2 | VERSUS | 0, -1 |
| 3 | DRAGON SUMMONING | -1, 0 |
| 4 | TRAINING | 0, -1 |
| 5 | CUSTOMIZE | -1, 0 |
| 6 | OPTIONS | 0, 1 |

### Curves and lifecycle

Entry approach times (10, 20) are at `0x004FA7A8`; values (512, 0) at `0x004FA7B0`. The interpolation helper returns the first sample before age 10, so the label holds at its initial displacement for ten updates. It then approaches its base through age 20. From age 20, an additional curve at `0x004AA230` / `0x004AA270` adds the familiar twelve-update bounce: times 0–12, values 0,3,6,3,0,2,4,2,0,1,2,1,0. The scalar displacement is multiplied by each signed direction.

Entry start sets phase 1, age zero, component depth 45 and the initial directional offsets. At age 32, entry sets offsets to the verified reset position (0,0), selects active phase 2, and invokes its active-start callback, which resets age to zero. Active returns zero and keeps the component active.

Exit start sets phase 4, age zero, component depth 15 and offsets (0,0). Thus an interrupted entry snaps to its base before exiting; the port preserves that behavior. Exit uses times (0,10) at `0x004FA7C8` and values (0,512) at `0x004FA7D0`. At age 10, phase becomes zero while age and final offsets remain. Inactive labels neither update nor draw.

The draw path adds component offsets to the recovered base position and centers the label quad. Draw depth is component depth plus 25: 70 for entry/active and 40 during exit. These values are exported but do not establish final GPU depth composition. All nonzero phases increment float age, subtracting 99999 once only when the result is strictly greater than 99999.

**Phase 3 is excluded.** Its callback combines a repeating shake with a separate amplitude curve. `step_label` raises a clear error for that phase, rather than silently approximating it. This pass does not recover actual selection/input timing or the other item component groups.

### Trace and viewer

`examples/menu_label_trace.json` contains independent 140-sample timelines for all seven labels. They start before sample zero, request exit at sample 120, and become inactive at sample 130. The schedule is diagnostic, not a captured selection change. `trace_labels(report)` regenerates it from the report.

`arika/menu/menu_textured.py` embeds these recovered coordinates into the offline viewer. Scrubbing or playing now moves the selected label while shared banner/tile/panel motion continues. Toggling label motion off shows its earlier static base pose. Character parts and selected scenery remain static. The existing seven-item/atlas/layer controls remain available.

### Validation and remaining work

All 75 menu tests pass. New tests compare 875 updates across seven directions, inactive/entry/active/exit/unknown phases, curve boundaries and age wrapping against actual lifecycle/callback/interpolation instructions. Complete native start, 32-update entry and ten-update exit sequences also match offsets, ages, phases and component depth. Geometry checks cover base placement, draw depth and inactive suppression; unreconstructed phase 3 is explicitly rejected.

The delivered HTML's JavaScript also passes real Canvas checks for settled-label visibility and exited-label suppression, in addition to its atlas, item, layer and flipped-UV tests. Full-browser playback remains untested. Arithmetic uses host float32 rather than PS2 hardware FPU/accumulator emulation.

Next: phase-3 emphasis, middle-group character-part motion, first-group scenery/effect motion, native selection scheduling, blend/depth behavior and final compositing.

## Common selected-item emphasis/shake

Report version 25 adds `item_emphasis`. `arika/menu/menu_emphasis.py` reconstructs the common directional displacement used by label and character emphasis callbacks. The textured viewer has an optional sample-80 demo and a **Play shake** control. The default animation remains unchanged until the demo is enabled.

### Native helpers and curves

| Layer | Displacement helper | Pulse times / values | Amplitude times / values |
|---|---|---|---|
| Labels | `0x0037E460` | `0x004AA2B0` / `0x004AA2C0` | GP-19384 / GP-19376 |
| Characters | `0x0037F5F0` | `0x004AA350` / `0x004AA360` | GP-19280 / GP-19272 |

Both layers use pulse times (0,1,2,3), values (0,1,2,1), and period 3+1=4. Amplitude falls linearly from 6 to 0 over ages 0 through 15. The native helper calls float remainder `0x00185E50` for the pulse phase, multiplies the sampled pulse by amplitude, then multiplies by the component's signed X/Y direction. Label and character directions remain independent, so a given item can shake them along different axes.

The label callback resets its X/Y offsets to startup reset values at age 15 and beyond. The character displacement helper returns completion without clearing offsets itself; its caller `0x0037F460` performs the reset. The standalone math function supports both forms so the actual native helper can be compared accurately, including signed-zero results before caller cleanup.

### Activation and state persistence

Label emphasis request `0x0037E160` selects phase 3; start callback `0x0037E2B0` resets age and X/Y offsets without changing depth. Character request `0x0037F280` likewise selects phase 3; start callback `0x0037F330` clears age/offsets while preserving depth and the per-part idle arrays.

The label generic dispatcher increments age, whereas the character emphasis-update callback increments it. Their generic phase-3 dispatch branches ignore the completion return. Therefore displacement ends after 15 updates, but the component does **not** automatically return to phase 2. Part idle stops advancing when emphasis starts, and its last values remain through emphasis and exit. The preview preserves this instead of inventing automatic idle resumption.

### Viewer and trace

Enable **Emphasis demo at sample 80**, or click **Play shake**. The latter seeks to sample 80, enables the demo and starts playback. The demo triggers the selected label and whole-character emphasis together at an authored time; other controls still allow inspecting labels, character motion, per-part idle and scenery independently. Native input/selection timing is not inferred from this trigger.

`examples/menu_emphasis_trace.json` contains both label and character diagnostic traces. They retain the sample-120 authored exit request. Version 2 trace metadata identifies the emphasis trigger and persistent phase-3 behavior. Default traces remain compatible with earlier examples. The existing selected sky, global depth ordering, arrows and all seven idle patterns are retained.

### Validation and limits

All 89 menu tests pass. Added comparisons execute 1,120 actual native displacement helpers: seven label directions and seven character directions, with 80 integral/fractional/boundary ages each. The actual interpolation and multiplier instructions execute; the remainder call is stubbed with float32 host `fmod`, and its age/period arguments are checked. These tests validate the helpers surrounding the remainder call, not the entire native libm implementation or hardware floating-point behavior.

Other tests check that label phase 3 persists after age 15, offsets settle to zero, traces shake at the authored trigger, idle is interrupted and later exit still hides the geometry. The actual HTML Canvas validator checks the Play shake control and pixel differences between enabled and disabled emphasis, alongside earlier idle, UV, sky, depth and visibility checks. Full-browser playback remains untested.

Native selection/activation timing, interruption rules across real input changes, native math fidelity and final GPU blend behavior remain pending. OPTIONS/DRAGON SUMMONING idle retain their explicit host-trig approximation, and CUSTOMIZE retains its authored secondary-clock starting phase.

## Per-part character idle: first verified callbacks

CUSTOMIZE coupled idle is now covered by [CUSTOMIZE coupled per-part idle](#customize-coupled-per-part-idle); this document records the first three callbacks.

Report version 20 adds `character_idle`. `arika/menu/menu_idle.py` reconstructs concrete idle callbacks for ORIGINAL (Cell), Z SURVIVOR (Gohan) and TRAINING (Goku). The textured viewer enables these by default with a separate comparison toggle. Other character idle callbacks and emphasis remain pending.

### Native callbacks

| Item | Callback | Values | Times | Part offset array |
|---:|---|---|---|---:|
| 0 | `0x0037FFE0` | 0, 4, 0 | 0, 60, 120 | +1040 |
| 1 | `0x003809A0` | 0, -2, 0 | 0, 60, 120 | +608 |
| 4 | `0x00380D50` | 0, 3, 0 | 0, 40, 80 | +752 |

Each callback increments its own float age by one, subtracting the period once when age is greater than or equal to the final time. It then uses the existing scalar interpolation helper. This differs from the generic 99999-age wrapping in other menu components. The report records the original function words, curve addresses and sample-count bytes.

The interpolated value is multiplied by these per-part X/Y weights, in source record order:

| Item | Per-part weights |
|---:|---|
| 0 | (0,2), (0,3), (0,3), (0,3), (0,1), (0,2), (0,2) |
| 1 | (0,2), (0,1), (0,3), (0,3) |
| 4 | (0,2), (0,1.5), (0,1), (-0.5,2), (0.5,2) |

Cell's decompiled callback incorrectly appears to loop forever and apply one weight. Native jump table `0x004CC920` selects seven finite cases. Its targets and instructions are included in the comparison; different parts actually use factors 1, 2 or 3. Native explicit zero stores are preserved as positive zero, including when the interpolated value is negative.

### Viewer integration

`trace_characters(report, idle=True)` adds verified per-part offsets through the existing `pose_part` geometry builder. The authored timeline finishes whole-character entry at sample 22; idle callbacks begin on sample 23. Exit is requested at sample 120. Last idle offsets are retained during whole-character exit because exit-start does not clear the part arrays. Character geometry becomes inactive at sample 130.

`examples/menu_character_idle_trace.json` contains the integrated trace. Items 2, 3, 5 and 6 retain zero part offsets; their trigonometric/multiple-curve callbacks are not approximated. The original `menu_character_trace.json` and default `trace_characters` behavior retain zero idle offsets for comparison.

The textured viewer's **Part idle: ORIGINAL / Z SURVIVOR / TRAINING** toggle switches the enabled items between animated and zero-offset parts. Whole-character motion must also be enabled. Existing scenery strips, shared layers, labels and depth ordering remain intact. The static reference-layout PNG remains the zero-idle baseline; an arbitrary idle sample can move parts relative to that baseline.

### Validation

All 80 menu tests pass. Added tests execute 630 native idle updates with the real interpolation helper, across the three callbacks, fractional ages, wrap boundaries and out-of-normal-range ages. Every stored part offset and updated timer matches float32 bits. Cell's native jump table executes in the interpreter; its loop is bounded. The scalar interpreter gained SLTIU support for that switch dispatch.

Trace tests verify idle begins after entry, only supported items change, and exit still removes character geometry. The actual HTML JavaScript Canvas checks also verify that toggling idle changes the rendered character while retaining all previous layer, sky coverage, UV and exit checks. The new default render was visually inspected. Full-browser playback remains untested; host float32 is not PS2 hardware FPU/accumulator emulation.

Next: remaining concrete idle callbacks, emphasis/shake, and native activation/selection timing. No complete per-part animation coverage is claimed by this subset.

## CUSTOMIZE coupled per-part idle

Report version 21 extends `character_idle` with item 5's concrete callback at `0x0037F7F0`. `step_coupled_idle(primary_age, secondary_age, component)` reconstructs both clocks and the three part-offset pairs. The textured viewer now enables idle motion for four items: ORIGINAL, Z SURVIVOR, TRAINING and CUSTOMIZE.

### Curves and clocks

| Role | Value address | Time address | Values | Times |
|---|---|---|---|---|
| Base motion | `0x004AA3B8` | `0x004AA3C8` | 0, -4, 0 | 0, 80, 160 |
| Secondary sway | `0x004AA3E0` | `0x004AA400` | 0, 0.4, 0, 0.4, 0, 0 | 0, 10, 20, 30, 40, 640 |

The native sample counts are three at GP-19240 and six at GP-19236. Both clocks increment by one on each idle callback and subtract their own period once when greater than or equal to that period. The primary clock is at component +8. The secondary clock is at +488, immediately following the three X/Y part offsets at +464 through +484.

Let the interpolated primary value be B and secondary value be S. The three offsets are (B,B), (B+S,B+2S), and (B-S,B-2S). The Y factor 2 comes from GP-19232. The implementation preserves float32 operation boundaries, including native accumulator multiply/add and multiply/subtract behavior in the two opposed parts. The scalar comparison interpreter gained MSUB.S for the actual callback.

### Initialization and re-entry update (15 November 2026)

The concrete entry-start callback `0x0037F7A0` clears the six part-offset words, but does **not** clear the secondary age at +488. This historical observation remains valid; the *constructor's initial value* has not been established.

The later **phase-2 active callback at `0x0037F7E0` is now verified**. The entry-phase dispatcher calls this vtable +0x14 method on completion of character entry; the function consists of:

```mips
0x0037F7E0  sw   $zero, 0x8($a0)
0x0037F7E4  jr   $ra
0x0037F7E8  sw   $zero, 0x1E8($a0)  # return delay slot
```

Therefore **every normal entry/re-entry into active idle resets both the primary and secondary age to zero**, regardless of any stale secondary value left by the constructor or previous selection. `arika_menu_children.step_character` already models this; `tests/test_menu_runtime.py` checks the 22-step entry and re-entry, and `tests/test_menu_coupled_idle.py` now executes the three literal ELF instruction words to verify both stores and neighboring-field preservation.

The independent authored diagnostic trace can still choose its own initial secondary clock. That trace is not evidence about the object's pre-entry constructor bytes. Do not conflate these distinct timelines or assume that the constructor itself resets +488.

The existing authored viewer timeline begins idle after whole-character entry at sample 22, stops updating idle at the sample-120 exit request, and retains the last offsets during whole-character exit. Changing selection in the viewer selects an independent diagnostic timeline, rather than reconstructing global native state across selection changes.

### Integration and validation

`examples/menu_character_idle_trace.json` now includes the recovered fourth idle callback. The three earlier idle implementations remain unchanged. The viewer's part-idle toggle switches CUSTOMIZE between the coupled motion and zero per-part offsets; whole-character entry/exit remains independently available.

All 81 menu tests pass. New tests compare 400 native CUSTOMIZE callback executions against both updated clocks and every part-offset float bit. Cases cover fractional clocks, both wrap boundaries, secondary pulses, its long quiet interval and out-of-normal-range clocks. The actual native interpolation and accumulator instructions execute in the scalar interpreter. The HTML Canvas test checks that toggling CUSTOMIZE idle changes its rendered parts; prior atlas, UV, depth, sky, visibility and three-item idle checks still pass.

These are host-float32 comparisons, not PS2 hardware FPU/accumulator emulation. Full-browser playback remains untested. VERSUS, DRAGON SUMMONING and OPTIONS idle callbacks, emphasis motion and actual selection scheduling remain pending.

## VERSUS per-part idle

Report version 22 adds item 2 to `character_idle`, bringing verified idle support to five items. Its callback `0x00381210` updates nine independent part-offset pairs at component +1328 onward. The existing textured viewer idle toggle now includes VERSUS.

### Curve and native switch

The curve values (0,4,0) begin at `0x004AA818`, and times (0,60,120) at `0x004AA828`. The sample-count byte at GP-19088 is three. Each callback increments float age, subtracting 120 once when age is at least 120, then samples the native scalar interpolation helper.

The decompiler presents another false infinite loop. Native jump table `0x004CC9A0` contains nine finite cases. These apply the following X/Y weights to the curve value, in sprite-record order:

| Part | X weight | Y weight |
|---:|---:|---:|
| 0 | -0.3 | 0.75 |
| 1 | 0 | 0.5 |
| 2 | 0 | 0.75 |
| 3 | 0 | 0.5 |
| 4 | 0.25 | 0.5 |
| 5 | 0 | 0.5 |
| 6 | -0.2 | 0.5 |
| 7 | 0 | 0.5 |
| 8 | 0 | 0.5 |

The -0.3 and -0.2 literals use their actual float32 values, and native explicit zero stores remain positive zero. The report includes the callback words, count/curve locations and all jump-table targets. These offsets flow through the existing `pose_part` part-offset fields. Item 2's separate component-offset subtraction convention is preserved for whole-character entry/exit.

### Integration and validation

`examples/menu_character_idle_trace.json` and the offline textured viewer now include VERSUS motion. As before, the diagnostic timeline starts idle after whole-character entry at sample 22 and retains the last part offsets during its authored exit. DRAGON SUMMONING and OPTIONS remain at zero per-part idle offsets; emphasis and native selection scheduling remain unresolved.

All 82 menu tests pass. The linear idle test now executes 840 actual native updates across items 0,1,2,4, including VERSUS's nine-case switch, fractional phases, wrap boundaries and out-of-normal-range ages. CUSTOMIZE's 400 independent coupled-clock comparisons remain passing. A new VERSUS test checks relative part weights at the curve peak and phase wrap. The actual HTML JavaScript Canvas validator also checks that the VERSUS idle toggle changes the rendered parts while all previous layer/depth/sky/visibility checks still pass.

Comparisons use host float32, not PS2 hardware FPU/accumulator emulation. Full-browser playback remains untested. Next are the circular/trigonometric idle paths for OPTIONS and DRAGON SUMMONING, followed by emphasis and native activation timing.

## OPTIONS circular idle

Report version 23 adds item 6 to `character_idle`. `step_circular_idle` implements its clock, angle curve and circular offset for both character parts. The textured viewer now offers idle motion for six items; DRAGON SUMMONING remains pending.

### Native evidence

The callback is `0x0037FC00`, with its two X/Y offset pairs at component +320 through +332. It increments float age by one and subtracts 240 once when age is at least 240. Two angle values at `0x004FA868` are (0, float32(2*pi)); times at `0x004FA870` are (0,240). The sample-count byte at GP-19192 is two. The radius at `0x004FA860` is 5.

The interpolated angle is passed to `0x001859D8` (cosine) and `0x00185C78` (sine). Their small-angle kernels confirm the identities: cosine kernel `0x00183DE0` returns 1 near zero; sine kernel `0x00184798` returns its input near zero. Both part pairs receive X = 5 - 5*cos(angle), Y = 5*sin(angle). These offsets add to the existing base/placement coordinates; the part geometry and depth ordering are otherwise unchanged.

### Trigonometry scope

The callback's clocks, curve sampling, trig-call arguments and coordinate arithmetic are reconstructed from the native instructions. The preview evaluates sine/cosine using host math rounded to float32. It does **not** claim native libm bit equivalence, PS2 FPU accuracy or emulation of the game's complete argument-reduction kernels. This distinction is recorded in the report component's `trig_model` field and trace limits.

The API accepts injected cosine/sine functions so the surrounding native arithmetic can be tested independently. This is important because comparing two uses of host math would not validate the native library implementation.

### Integration and validation

`examples/menu_character_idle_trace.json` includes OPTIONS motion, and the viewer's idle toggle compares it with zero per-part offsets. The existing authored activation and exit schedule remains unchanged: idle starts after entry at sample 22; its last offsets are retained during exit. The 240-update period is an update count, not a measured wall-clock duration.

All 84 menu tests pass. New cases execute 400 actual native callbacks and the native interpolation helper with controlled trig returns, checking the updated clock, both trig arguments and all four part-offset float bits. This validates the callback around the math calls, not the native sine/cosine internals. Separate host-trig checks verify the four quadrants, identical offsets for both parts and full-cycle wrap. Prior linear/coupled idle and geometry tests continue passing.

The actual HTML JavaScript Canvas validator also checks that the OPTIONS idle toggle changes the rendered parts. Full-browser playback remains untested. Next: DRAGON SUMMONING's combined trigonometric idle, native trig fidelity if required, emphasis and actual selection scheduling.

## DRAGON SUMMONING combined idle

Report version 24 adds item 3 to `character_idle`. The textured viewer now has idle motion for all seven items. DRAGON SUMMONING combines two circular paths with an extra sway curve; both this item and OPTIONS use explicitly documented host-trigonometry approximations.

### Native evidence

The callback is `0x00380450`. Float age increments by one and subtracts 480 once when it reaches or exceeds 480. Angle values (0, float32(-2*pi)) start at `0x004FA8A0`, with times (0,480) at `0x004FA8A8`. Radii 15 and 10 are stored at `0x004FA898` and `0x004FA89C`. The negative angle produces clockwise motion in the underlying offset calculation.

The five-sample sway curve has values (0,-2,0,2,0) at `0x004AA5E0` and times (0,120,240,360,480) at `0x004AA600`. The sample-count bytes at GP-19136 and GP-19132 are two and five. Both circular paths use the same interpolated angle and native cosine/sine calls at `0x001859D8` / `0x00185C78`.

For radius R, the circular offset is X=R-R*cos(angle), Y=R*sin(angle). Let L be the radius-15 pair, S the radius-10 pair, and W the sway value. Native jump table `0x004CC960` routes the eight part offsets at component +1184 onward:

| Part | Offset |
|---:|---|
| 0 | L.x, L.y-W |
| 1 | L.x, L.y |
| 2 | S.x, -S.y |
| 3 | L.x, L.y+W |
| 4 | L.x+W, L.y+W |
| 5 | L.x, L.y-W |
| 6 | L.x, L.y-W |
| 7 | L.x+W, L.y+W |

The decompiler's apparent infinite loop is another bounded native switch. The report includes the original words, curve/radius/count locations and all eight jump-table targets. The port preserves signed float zero and native operation boundaries around the multiply/subtract and sway additions.

### Integration and accuracy

`step_dragon_idle` supplies the offsets to the existing per-part geometry builder. The integrated trace and viewer keep the existing authored entry/idle/exit schedule and hold the last idle offsets during exit. The idle toggle switches all seven items back to zero per-part offsets for comparison.

The preview evaluates sine/cosine with host math, rounded to float32. It does not emulate native libm argument reduction or claim native trig last-bit equivalence. That limitation is stored in `trig_model` and trace metadata. CUSTOMIZE's independent secondary clock still uses an explicit authored zero starting phase. Actual selection timing and emphasis remain unresolved.

### Validation

All 86 menu tests pass. Added cases execute 600 actual native DRAGON SUMMONING callbacks with the real interpolation helper and controlled trig returns. They verify the updated clock, all four trig-call angle arguments, the native eight-case jump table and all sixteen stored offset float bits. Cases span the full 480-update cycle, fractional and out-of-range ages, and wrap boundaries. Separate host-trig tests check both radii, sway routing and full-cycle closure.

These comparisons validate the callback surrounding its trig calls; they do not validate native sine/cosine internals. Prior native linear/coupled/circular callback tests still pass. The actual HTML Canvas validator checks that enabling DRAGON SUMMONING idle changes its rendered parts while retaining the earlier atlas, layer, depth, sky and exit checks. Full-browser playback remains untested.

Next: selected-item emphasis/shake callbacks, native activation/selection timing, and native trig/blend fidelity where required.
