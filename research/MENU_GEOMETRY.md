# The main menu: where its parts are

Sprites, overlays and layers, and what they begin with.

- [Main-menu composite geometry](#main-menu-composite-geometry)
- [Main-menu item overlays and shared layers](#main-menu-item-overlays-and-shared-layers)
- [First menu-component group: sprites and effects](#first-menu-component-group-sprites-and-effects)
- [Plain-sprite geometry](#plain-sprite-geometry)
- [Menu startup defaults and constructor correction](#menu-startup-defaults-and-constructor-correction)

## Main-menu composite geometry

Supported build: the same SHA-256-guarded `SLES_541.61` used by `arika/menu/menus.py`. This extends the static menu research; it does not implement an animated menu renderer.

### Run

```sh
python -m arika.menu.menu_layout SLES_541.61 menu_layout.svg --json menu_layout.json
python -m unittest discover -s tests -p "test_menu*.py"
```

The SVG contains seven **separate** auto-fitted diagrams. Each rectangle is a native sprite quad at zero explicit animation offsets, labeled with its part number and resource texture entry. The diagrams do not assume a native viewport size and do not assemble the seven composites into one screen. `previews/menu_composite_layout.svg` is the supplied build's example.

The JSON stores native coordinates, UV orientation, depth values, anchor modes and evidence addresses. `arika/menu/menus.py` also embeds this data in `composite_layout` in its version 3 report. Twelve menu tests pass, including the existing navigation/text tests and four geometry/diagram tests. The source ELF was used to regenerate the report and diagram. These are host-side checks, not an in-game rendering comparison.

### Recovered composites

The native item constructor assigns a three-part component group to each item. This pass covers the middle composite component: 38 sprite records across all seven items. Other components, shared UI and backgrounds remain outside this extraction.

| Item | Composite vtable | Setup | Draw | Sprite table | Parts | Resource entries | Base X,Y |
|---:|---|---|---|---|---:|---|---|
| 0 | `0x004F2250` | `0x00380210` | `0x00380100` | `0x004AA450` | 7 | 5 | 288, 144 |
| 1 | `0x004F22D0` | `0x00380BD0` | `0x00380AC0` | `0x004AA620` | 4 | 5 | 72, 250 |
| 2 | `0x004F2350` | `0x00381530` | `0x00381380` | `0x004AA740` | 9 | 6 | 256, 224 |
| 3 | `0x004F2290` | `0x003807A0` | `0x00380690` | `0x004AA520` | 8 | 6 and 7 | 512, 0 |
| 4 | `0x004F2310` | `0x00380FD0` | `0x00380EC0` | `0x004AA6A0` | 5 | 5 and 6 | 312, 304 |
| 5 | `0x004F21D0` | `0x0037FAB0` | `0x0037F9A0` | `0x004AA370` | 3 | 7 | 516, 148 |
| 6 | `0x004F2210` | `0x0037FE40` | `0x0037FD30` | `0x004AA420` | 2 | 8 | 204, 204 |

Item 3 parts 1, 2 and 6 use entry 7; its remaining parts use 6. Item 4 part 1 uses entry 6; its remaining parts use 5. These assignments come from the setup switches. Resource entries are indices within the loaded `dis/main_menu` resource, not indices in GAME.DAT.

Each record is 24 bytes: four signed 16-bit UV fields, three float32 placement/depth offsets, and one u32 anchor mode. Item 0 records 5 and 6 contain direct UV endpoints; all other records contain X/Y/width/height. The endpoint distinction preserves the reversed U direction in item 0 record 6. The size setter adds width/height to the UV origin before dispatching to the endpoint setter.

The old report field `draw_flags` was a provisional name for the anchor mode. Its consumer is `0x002FD4A0`, which selects a four-vertex unit rectangle through pointer table `0x0049A8E0`, then scales it by the absolute UV extent. The mode changes the geometry's origin; it does not change the UV direction.

| Mode | Horizontal anchor | Vertical anchor |
|---:|---|---|
| 0 | Center | Center |
| 1 | Left | Top |
| 2 | Center | Top |
| 3 | Right | Top |
| 4 | Left | Center |
| 5 | Right | Center |
| 6 | Left | Bottom |
| 7 | Center | Bottom |
| 8 | Right | Bottom |

The extractor reads all nine four-vertex layouts directly from the ELF instead of deriving them from the table above.

### Animation inputs and placement

For items other than 2, the draw routine adds the component's X/Y animation offset to its base position, then adds the table placement and per-part animation offset. Item 2 subtracts the component offset, then adds the table and per-part offsets. Depth is component depth + 15 + record depth. `pose_part()` accepts these offsets explicitly and rounds its scalar operations to float32. It supports unrotated, unit-scale sprite geometry only.

Each composite has a separate per-part X/Y animation array. Its component-relative starting offsets are 1040, 608, 1328, 1184, 752, 464 and 320 for items 0 through 6. Each pair occupies eight bytes. The zero-offset diagram does not claim that every part is visible at that pose or that every gameplay state settles there.

The old decompilation marks item 2's draw routine as an infinite loop. The ELF has a nine-iteration bound: `slti v1,s3,9` at `0x003814EC`, followed by the backward conditional branch at `0x003814F4`. The extractor uses nine records.

### Shared-layer update

The diagnostic SVG now includes the seven third-group item overlay sprites: 45 quads in total, retaining the original 38-part count separately. Version 4 of the main report also records shared setup rectangles, seven small components and draw-call structure. Seventeen menu tests pass. See [Main-menu item overlays and shared layers](#main-menu-item-overlays-and-shared-layers) for addresses, the unresolved runtime position, and the distinction between shared plain sprites and component sprites. The earlier twelve-test count above describes the preceding geometry pass.

### Remaining work

First-group setup data is in [First menu-component group: sprites and effects](#first-menu-component-group-sprites-and-effects); resolvable plain-sprite geometry is now ported in [Plain-sprite geometry](#plain-sprite-geometry). The latest SVG has 63 item quads plus nine shared-layer quads. Finish strip/tiled-element playback, then trace runtime positions, animation curves, visibility gates, depth ordering, clipping, and texture sampling. A textured, animated reconstruction needs those pieces and a comparison with a native capture. The SVG is a geometry diagnostic only.

## Main-menu item overlays and shared layers

This pass extends the supported-build ELF report to version 4. `arika/menu/menu_layout.py` still produces diagnostic diagrams, now including the third component group's seven item overlays in addition to the middle group's 38 sprite parts. See [Main-menu composite geometry](#main-menu-composite-geometry) for commands and the earlier geometry research.

`arika/menu/menu_layers.py` recovers literal resource and rectangle arguments from native setup instructions. It follows direct local jumps, processes call delay slots, and invalidates caller-saved registers after calls. It does not emulate called functions. Conditional branches, unknown arguments, unsupported instructions and loops are rejected. This is a bounded setup extractor for the supported build, not a general R5900 interpreter.

Seventeen menu tests pass. Added cases check call delay slots, caller-saved register invalidation, direct jumps, loop rejection, and preservation of an unresolved runtime position. No native runtime/rendering comparison is claimed.

### Item overlay sprites

All seven use resource entry 2, centered anchor mode 0, zero rotation, and a depth bias of 25. Each draw routine adds its component's animation X/Y offset to the base below. The diagrams use zero animation offsets. These sprites' exact visible labels still require matching against the native textures.

| Item | Setup | Draw | UV X,Y,W,H | Base X,Y |
|---:|---|---|---|---|
| 0 | `0x0037E960` | `0x0037E8C0` | 0, 0, 256, 64 | 156, 204 |
| 1 | `0x0037EC80` | `0x0037EBE0` | 0, 64, 280, 64 | 248, 256 |
| 2 | `0x0037EFA0` | `0x0037EF00` | 280, 64, 200, 63 | 390, 64 |
| 3 | `0x0037EAF0` | `0x0037EA50` | 296, 128, 216, 72 | 388, 240 |
| 4 | `0x0037EE10` | `0x0037ED70` | 0, 128, 280, 64 | 156, 140 |
| 5 | `0x0037E640` | `0x0037E5A0` | 0, 192, 288, 63 | 336, 90 |
| 6 | `0x0037E7D0` | `0x0037E730` | 256, 0, 240, 64 | 372, 240 |

The report keeps the literal-argument callsite address for every rectangle and resource lookup. `composite_layout.layers.item_overlays` contains the source metadata; each diagram composite's `item_overlay.zero_offset_pose` contains its diagnostic quad.

### Shared setup and draw structure

Shared initialization `0x00377A10` calls the base setup, shared banner setup, tiled-element setup, and seven-small-component constructor. The latter is another function incorrectly decompiled as an infinite allocation loop; the report records the seven items used by the caller but does not emulate their lifecycle.

| Role | Setup | Resource entry | UV X,Y,W,H |
|---|---|---:|---|
| Base background | `0x00377A70` | 1 | 0, 0, 512, 448 |
| Conditional overlay | `0x00377A70` | 8 | 60, 120, 1, 1 |
| Shared banner | `0x003783C0` | 2 | 0, 256, 264, 48 |
| Tiled element | `0x00375FE0` | 2 | 0, 384, 512, 128 |

The conditional overlay scales its one-pixel source to 512 by 448. Its draw is gated by shared-object byte +224 being zero. Its initial alpha and subsequent fade are controlled elsewhere; the tool does not turn it into an always-visible opaque rectangle.

The shared draw routine `0x00378170` calls the background sprite, banner, tiled element (two draws), seven small components (each state-gated), then the conditional overlay. The outer menu draw `0x00379E60` calls shared drawing, the previous item if its index is valid, the current item if valid, and the embedded menu component at +64. **These are call sequences, not a recovered final depth/compositing order.**

The shared sprites are constructed as the plain sprite type, whose draw path differs from the 38-part and seven-overlay component sprite type. This update records their UV setups and draw structure without exporting guessed shared-screen quads.

### Seven small shared components

Each uses resource entry 3. Six base positions are file-backed constants. Component 2 reads `0x004FDC50`, outside file bytes but inside verified startup zero-fill. It now exports initial position (0, 0) with `base_source: startup_zero_fill`. See [Menu startup defaults and constructor correction](#menu-startup-defaults-and-constructor-correction); subsequent runtime writes are not captured.

The small components have state and animation offsets, so their setup rectangles alone do not establish which are visible in any one frame. Together with the four shared setup rectangles and seven item overlays, this pass records 18 new rectangle calls. Only the seven item-overlay quads are added to the geometry diagrams.

### Remaining work

First-group setup data is now extracted in [First menu-component group: sprites and effects](#first-menu-component-group-sprites-and-effects): literal sprites, scaled decorations, scrolling strips and particle templates. Its geometry/effect playback remains incomplete. Native animation curves, runtime position initialization, visibility gates, texture sampling and final compositing order also remain. The diagrams therefore show 45 diagnostic quads, not a complete menu reconstruction.

## First menu-component group: sprites and effects

This is a static setup extraction for the SHA-256-guarded `SLES_541.61`. The version 5 main-menu report includes `first_components`; the standalone command writes just that section:

```sh
python -m arika.menu.menu_first SLES_541.61 first_components.json
python -m unittest discover -s tests -p "test_menu*.py"
```

All seven first-group components are now represented. This pass recovers nine literal sprite rectangles, twelve decoration records, four scrolling-strip descriptors and four particle templates used by a six-slot system. These are setup records, not a recovered frame or an integrated effects player. The existing geometry SVG remains at 45 quads from the other two component groups.

Twenty-one menu tests pass. New checks cover the decoration scale format, explicitly partial setup scans, float arguments in call delay slots, and known report counts/runtime gaps. The report was regenerated from the supplied ELF. This is not a native runtime/rendering comparison.

### Component map

| Item | Vtable | Setup | Draw | Resource | Literal rectangles | Decorations | Strip |
|---:|---|---|---|---:|---:|---:|---|
| 0 | `0x004F17B0` | `0x00374530` | `0x00374430` | 9 | 1 | 0 | Yes |
| 1 | `0x004F1800` | `0x00374800` | `0x00374760` | 9 | 1 | 0 | No |
| 2 | `0x004F1D30` | `0x0037A700` | `0x0037A600` | 11 | 1 | 0 | Yes |
| 3 | `0x004F1D80` | `0x0037AA90` | `0x0037A910` | 11 | 2 | 6 | No; particle system |
| 4 | `0x004F1840` | `0x00374B60` | `0x00374980` | 10 | 2 | 2 | Yes |
| 5 | `0x004F1E10` | `0x0037B740` | `0x0037B620` | 10 | 1 | 4 | No |
| 6 | `0x004F1EF0` | `0x0037BDE0` | `0x0037BCE0` | 12 | 1 | 0 | Yes |

The literal rectangles are extracted from scalar setup arguments, including call delay slots. For items 3, 4 and 5, constant propagation stops before the decoration loop's conditional branch. The corresponding fixed tables are decoded separately. Item 4's strip initializer is extracted from the straight-line suffix after its loop. This does not imply the extractor executed the loop or recovered arbitrary branch behavior.

### Decoration records are scaled sprites

The first group's 24-byte decoration records differ from the middle group's records:

| Offset | Type | First-group meaning |
|---:|---|---|
| +0 | s16[4] | UV X/Y/width/height |
| +8 | f32[2] | X/Y placement |
| +16 | f32[2] | X/Y scale |

Tables are `0x004A9FD0` (six records, item 3), `0x004A9E30` (two, item 4), and `0x004AA0D0` (four, item 5). Native setup writes the last two fields into sprite +32/+36, establishing the scale interpretation. Item 4's first decoration has X scale **21.5**, demonstrating why treating these fields as depth/anchor data would produce incorrect geometry.

The report includes each decoration's component-relative offset and texture entry. These are plain sprites with a different native draw path from the component sprites already diagrammed; this pass does not generate guessed quads for them.

### Scrolling-strip helper

`0x00373FF0` stores a four-s16 UV descriptor, an orientation byte, start/end coordinates, a period and a zero phase counter. Orientation 1 selects anchor mode 3 and a rotation of approximately pi/2; orientation 0 selects anchor mode 1 and zero rotation. Float parameters below come from the setup instructions' FPR arguments.

| Item | UV X,Y,W,H | Orientation | Start | End | Period |
|---:|---|---:|---:|---:|---:|
| 0 | 442, 0, 70, 450 | 1 | 0 | 400 | 3150 |
| 2 | 412, 0, 100, 280 | 1 | 132 | 395 | 2520 |
| 4 | 442, 31, 70, 330 | 1 | 0 | 320 | 2970 |
| 6 | 0, 0, 350, 94 | 0 | 214 | 512 | 2450 |

The update helper `0x003740D0` adds 1 to the float phase counter, then subtracts the period once if the new counter is at least the period. The draw helper `0x00374110` clips two consecutive strip pieces against the start/end range and adjusts the source rectangle. This update records the inputs and function addresses; it does not port that clipping/draw loop or establish a wall-clock tick rate.

### Particle system

Item 3 allocates six 176-byte slots through `0x0037AC10`. Initialization `0x0037ADB0` initializes all six, activates the first five, and applies five seed X/Y positions from `0x004AA0A0`. The template selector uses a random value shifted right by 5 and masked with 3, selecting four records at `0x004AA060` with a 16-byte stride. Each record contains a four-s16 UV rectangle followed by float speed-base and random-span values.

| Template | UV X,Y,W,H | Speed base | Random span |
|---:|---|---:|---:|
| 0 | 0, 320, 256, 112 | 0.1 | 0.2 |
| 1 | 256, 320, 160, 87 | 0.1 | 0.2 |
| 2 | 0, 432, 136, 72 | 0.1 | 0.2 |
| 3 | 136, 432, 112, 56 | 0.2 | 0.2 |

These decimal values summarize the float32 values preserved in JSON. Sprite initialization is `0x0037B0A0`; particle update `0x0037B210` decreases X by its speed, clips its UV range against a runtime boundary, and clears exhausted slots. Drawing `0x0037AEE0` visits the six slots through `0x0037B370`, which draws active ones. RNG state/call ordering and respawning are not simulated.

### Runtime gaps

Startup recovery now establishes item 0's initial base as (0, 0), item 3's extra Y offsets as 0 and 204, and its particle clip boundary as 239. Its first sprite has fixed Y scale 204. See [Menu startup defaults and constructor correction](#menu-startup-defaults-and-constructor-correction); later writes and the allocated particle-array pointer at `0x004FDC64` still depend on runtime state.

The diagrams now contain 66 item and ten shared startup-baseline quads. Strip clipping and rotated geometry are ported; native owner animation, textures and compositing remain pending.

## Plain-sprite geometry

Version 6 introduced `plain_sprite_geometry`; the version 12 startup model expands the SVG to 66 item quads plus ten shared-layer quads. These remain startup-baseline diagrams at zero explicit animation offsets, not a complete or visibility-correct menu frame. See [Menu startup defaults and constructor correction](#menu-startup-defaults-and-constructor-correction) for the correction from raw file data.

```sh
python -m arika.menu.menu_plain SLES_541.61 plain_sprites.json
python -m arika.menu.menu_layout SLES_541.61 menu_layout.svg --json menu_layout.json
python -m unittest discover -s tests -p "test_menu*.py"
```

### Recovered calculation

The plain sprite type uses draw helper `0x002FDDB0`, unlike the centered/anchored component sprite helper `0x002FD4A0`. Its first emitted point is the sprite's X/Y position. Its second point is:

```
right  = x + scale_x * abs(u1 - u0)
bottom = y + scale_y * abs(v1 - v0)
```

Thus the plain sprite has a top-left origin at positive scale. Negative scale reverses geometry; reversed UV endpoints reverse sampling without changing the absolute source extent. The native size setter `0x002FD970` stores 16-bit endpoint sums, so `plain_sprite()` preserves signed-16-bit wrapping when converting X/Y/width/height to endpoints. Pixel UV endpoints remain in the report; normalized texture coordinates and sampling are outside this port.

The scalar endpoint block at `0x002FE138` through `0x002FE1AC` is included as 30 extracted instruction words. The test interprets its integer, conversion, ADDA.S and MADD.S operations using host float32 accumulator arithmetic and compares float bits against the port. It now covers 31 recovered geometries and 128 deterministic synthetic cases. All 159 comparisons match. This does not establish PS2 hardware accumulator/FPU bit accuracy or validate texture sampling/command rendering.

Fifty-seven menu tests pass. The geometry SVG is also rendered for visual inspection.

### First-group results

All 21 first-group static sprites now have startup-baseline positions. The three formerly omitted sprites are resolved as follows:

| Item | Sprite | Initial value |
|---:|---|---|
| 0 | Literal 0 | Base (0, 0), from verified zero-fill |
| 3 | Literal 0 | Additional Y offset 0; fixed Y scale 204 |
| 3 | Literal 1 | Additional Y offset 204, from constructor |

Item 4's second literal sprite adds the constant X/Y offset (164, 9). Decoration scale is applied independently, including X scale 21.5 in item 4. The report preserves UV orientation and vertex/bounds data. Zero-valued positions come from verified startup initialization, not a guess about captured runtime state.

These 21 quads join 38 middle-group parts and seven third-group overlays, making 66 item quads. Each diagram is fitted independently; the seven items are not asserted to be simultaneously visible.

In the SVG, `F:L0` denotes first-group literal sprite 0 and `F:D0` denotes first-group decoration 0. Short labels keep the denser diagrams readable.

### Shared results

Ten shared plain-sprite geometries are recovered: the background, conditional overlay, banner, and all seven small components. The banner uses its base with zero animation offsets, not its initial animated position. The conditional overlay scales to 512 by 448, but its draw gate and state-driven alpha are not applied.

Small component 2 now uses its verified zero-fill base (0, 0). The tiled element remains a separate phase-dependent pass in `arika/menu/menu_tiles.py`. Static shared geometry has its own panel with visibility gates unapplied. Native call order in [Main-menu item overlays and shared layers](#main-menu-item-overlays-and-shared-layers) is not a recovered final compositing order.

### Remaining work

Isolated strip clock/clipping traces are in `research/NATIVE_MENU_PARTS.md`, rotated geometry previews in `research/NATIVE_MENU_PARTS.md`, and tile scroll traces in `research/NATIVE_MENU_PARTS.md`. Next: textured rendering, runtime position initialization, then owner animation/visibility/compositing. Companion/particle playback remains separate. No textures or full menu renderer are added by this update.

## Menu startup defaults and constructor correction

The version 12 report adds a `startup` model: the ELF's loaded zero-fill region plus two verified menu constructors. Positions and companion templates are now read from that model instead of file bytes alone. This recovers initial values; it does not capture a running game or execute every global constructor.

**Correction:** earlier companion examples used the templates' raw, pre-constructor Y bases of zero. Startup changes them to **320, 324 and 352**. The current Python/native RNG examples and SVGs have been regenerated with those values. Their random streams are unchanged; their geometry and startup/reset-state metadata are corrected.

### Startup evidence

The entry code beginning at `0x0010011C` clears `[0x004FC900, 0x0063C380)` before entering main. This matches the first PT_LOAD segment's file-to-memory tail. `0x00420160` calls `0x001718C0`, which supplies constructor table `[0x004E3150, 0x004E32A8)` to walker `0x00171D20`. The walker invokes its 86 entries in increasing address order.

Entries 73 and 74, at `0x004E3274`/`0x004E3278`, reference:

| Constructor | Verified effect |
|---|---|
| `0x004E2370` | Writes companion Y bases 320, 324 and 352 into the three template records |
| `0x004E23B0` | Writes item-3's second Y offset as 204 and particle clipping boundary as 239 |

The constructor evaluator reads and executes the actual scalar initializer words, including their JR delay slots. It supports only the required straight-line operations and fails on unsupported instructions. The report records function words, input constants, every write's old/new bits and affected positions.

### Recovered initial values

| Address | Initial value | Source |
|---|---|---|
| `0x004FDC30` / `0x004FDC34` | 0, 0 | Zero-fill; item-0 base |
| `0x004FDC38` / `0x004FDC3C` | 0, 0 | Zero-fill; item-0 strip offsets |
| `0x004FDC40` / `0x004FDC44` | 0, 0 | Zero-fill; item-4 strip offsets |
| `0x004FDC50` / `0x004FDC54` | 0, 0 | Zero-fill; small shared component 2 base |
| `0x004FDC58` | 0 | Zero-fill; first item-3 sprite Y offset |
| `0x004FDC5C` | 204 | Constructor; second item-3 sprite Y offset |
| `0x004FDC60` | 239 | Constructor; item-3 particle clipping boundary |
| `0x004FC990` / `0x004FC994` | 0, 0 | Zero-fill; initial inactive-slot reset position |

The loaded image distinguishes `file_backed`, `startup_zero_fill` and `startup_constructor` provenance. Reads outside declared loaded segments still fail. The raw `c_elf_image` reader continues to reject addresses outside file-backed segments; only the explicit startup-memory model supplies mapped zero-fill bytes.

### Preview/export changes

The static geometry diagrams now contain **66 item quads and 10 shared quads**. All 21 first-group literal/decoration sprites have initial positions. Item 3's first one-pixel-high sprite uses its fixed scale of 204; the second begins at the constructor-derived Y offset 204. The previously omitted small shared component is included at its initial base.

All four scrolling strips can now use recovered startup origins without authored overrides:

| Item | Initial strip origin |
|---:|---|
| 0 | 0, 0 |
| 2 | 128, 86 |
| 4 | 0, 134 |
| 6 | 208, 230 |

`--origin` remains available for an explicit runtime/diagnostic override. New full-cycle item-0/item-4 traces and SVGs are included. Their final two samples verify phase wrap to 0 and 1. The companion exporters use the startup template heights and reset positions, and record `startup_model` in their version 3 traces.

Both companion RNG modes were regenerated and replayed from their recorded integer arrays; every frame and final companion state matched. This supersedes the earlier pre-constructor geometry, not the underlying RNG algorithm or random-value streams.

### Validation and scope

Fifty-seven menu tests pass. New cases check file/BSS boundary reads, loaded-range bounds, constructor return-delay writes, comparison against the independently interpreted native initializer words, and corrected preview values. The expanded geometry set also passes 159 plain-sprite endpoint comparisons.

Only zero-fill and the two listed menu constructors are modeled. Other global constructors, menu entry callbacks and subsequent runtime writes are not simulated. The values are a reproducible **startup baseline**, not proof that these globals never change during gameplay. Native context RNG state, textures, owner animation/visibility and full compositing still require separate work.
