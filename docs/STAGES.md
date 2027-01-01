# Stages

Their files, the tools for them, and the small editor in Tk.

- [Stage scene and collision tools](#stage-scene-and-collision-tools)
- [Stage GUI editor](#stage-gui-editor)
- [Native stage loader findings](#native-stage-loader-findings)

## Stage scene and collision tools

`arika/formats/stages.py` inspects STG scene records and HIT collision resources, exports collision polygons to OBJ, and assembles static stage glTF previews from their sibling MDL/PIX assets. Python 3.9+, standard library only. `headers/arika_stages.h` provides the checked disk structure sizes for C/C++.

The exporter preserves authored mesh instances and separates template roots from the live scene. Runtime visibility, spawning, destruction and stage scripts are not executed. In particular, opaque control records are retained in JSON and represented as identity groups in previews. This is a stage-research tool, not a complete recreation of the stage runtime.

### Commands

First extract the stage assets:

```sh
python -m arika.formats.dat extract INFO.DAT GAME.DAT extracted --pattern "stg/*"
python -m arika.formats.stages list extracted stage_inventory.json
python -m arika.formats.stages scene-gltf extracted/stg/s01/s01a.stg stage.gltf
```

The final command finds the matching `.mdl`, `.pix`, and `.hit`. `--model`, `--textures`, and `--hit` override them. Explicit missing overrides are errors. Without a sibling HIT or PIX, the exporter can still write model geometry. A sibling model is required.

The self-contained glTF has these scenes:

| Scene | Contents |
| --- | --- |
| Stage | The authored STAGE root and its mesh instances; default scene |
| Effects | The separate EFFECT root, without runtime effect simulation |
| Templates | Prototype roots, when present; kept out of the default scene |
| Collision | Placed collision polygon edges, when HIT is present |
| Stage + collision | Geometry and collision edges together |

Some importers combine glTF scenes or import only the default scene. Select the desired scene in a viewer that supports multiple scenes. Collision is wireframe line geometry, preserving n-gon boundaries without guessed triangulation. There is no collision solver. Base meshes not referenced by the authored scene are reported and are not automatically placed at the origin.

Inspect full records or export resource-local collision:

```sh
python -m arika.formats.stages stg-json extracted/stg/s01/s01a.stg scene.json
python -m arika.formats.stages hit-json extracted/stg/s01/s01a.hit collision.json
python -m arika.formats.stages hit-obj extracted/stg/s01/s01a.hit collision.obj
```

`hit-obj` retains polygon winding and n-gons, one named object per HIT object range. Its coordinates are resource-local; no STG placement is applied. Overlapping/grouped HIT object ranges can produce repeated polygons intentionally. Use `scene-gltf` for placed collision diagnostics. Existing `arika/formats/models.py model-gltf` remains available for raw stage model inspection.

Stage `.ase` files are audio banks, handled by the existing audio tools. They are not assumed to be stage behavior scripts. Folders s08/s09 contain model/texture assets without matching STG/HIT files in this archive; this tool does not invent a scene for them. The example inventory records all indexed files in numbered stage folders. Archive folder IDs are retained without guessed stage display names.

### STG structure: inferred authored layout

The header contains version `0x00000100`, `STG ` at +4, a name count at +8, and a template-root count at +12. Fixed 16-byte CP932 names follow at +16. Variable node records follow the names.

| Node field | Offset / size |
| --- | --- |
| Kind, inline-reference count, links, flags | Four bytes at +0 |
| Name index | u32 at +4 |
| Kinds 1/2/3 translation, rotation, scale | Nine floats at +8; base record size 44 |
| Kind 3 inline name-index / raw flags pairs | Eight bytes each after the base record |
| Kinds 4/6 | Fixed 60 bytes; payload remains opaque |
| Kind 5 | Fixed 96 bytes; payload remains opaque |

The authored forest parses with link bit 0 meaning child and bit 1 meaning sibling. There are `template_count + 2` roots: the prototype roots, then EFFECT and STAGE. All source extents, names, link obligations and root names are validated. Kinds 2 bind model meshes by exact name; kind 3 references HIT objects by exact name. These mappings resolve throughout the supplied stage corpus.

TRS values are interpreted as local translation, Euler radians and scale, using the existing XYZ quaternion composition equivalent to `T * Rz * Ry * Rx * S`. Radian values and the child/sibling interpretation are inferred from authored data, including repeated pi rotations and coherent simple-stage placement. The native STG reader/transform construction has not yet been independently instruction-validated. Raw flags and opaque payload words are preserved rather than assigned invented behavior names. Preview visibility includes authored mesh records under the selected root; alternate runtime states can still overlap.

### HIT structure: native resource binding confirmed

The version is `0x00020000`, followed by `HIT `. The 32-byte header stores object count at +8 and object/polygon/vertex offsets at +12/+16/+20. Names are fixed 16-byte entries after the header. Objects are 64 bytes, polygon descriptors 32 bytes, and vertices float4 (16 bytes).

An object contains raw flags, polygon count, first polygon, a radius, and three float4 vectors. Polygon descriptors contain vertex count, first vertex, two unknown words and a float4 normal. The parser verifies polygon and vertex ranges, complete vertex coverage, and all finite float fields. Object ranges may overlap. It retains all vectors/flags without treating their unknown fields as editable gameplay properties.

Native `0x1ABAB0` binds header offsets to the resource's names/objects/polygons/vertices. `0x1AB840` searches 16-byte object names, indexes 64-byte object records, and selects the stored polygon count and 32-byte polygon range. This confirms the resource layout and name lookup. It does not validate a full collision solver or all STG placement semantics.

### Validation

All 13 STG/HIT pairs parse, covering 8,059 scene nodes, 3,746 mesh references, 4,799 collision references, 2,886 named HIT objects, 20,206 polygons and 66,301 vertices. Every scene mesh/collision name resolves to the matching sibling resource. All 13 base stage models are rigid and have no skeleton hierarchy. Unresolved names, invalid record kinds, truncated records, malformed ranges and unfulfilled hierarchy links are errors.

The supplied snapshot contains all 89,200 bytes of `s06a.hit` unchanged at EE `0x01784C00`. Its STG name table and 1,279 original node tags match at `0x0179AC00`, masking the extra runtime link-byte flags. Opaque STG payloads are modified at runtime, so whole-file byte equivalence and behavioral equivalence are not asserted.

All 139 package tests pass, including nine stage tests. Two exported examples pass the package's accessor, primitive-index, scene/node graph, finite-transform and binding checks. The Khronos validator was not run on these new assembled exports. `previews/stage_layouts.png` shows an inspected top-down geometry/collision diagnostic for s00 and s01; it is not a textured gameplay comparison.

Included examples: `stage_s00_scene.gltf`, `stage_s01_scene.gltf`, and `stage_inventory.json`. Counts and runtime evidence are in `tests/validation/stage_validation.json`.

```sh
python -m unittest discover -s tests
python -m tests.validation.validate_stages extracted tests/validation/stage_validation.json --snapshot stage_stall.bin --gltf examples/stage_s00_scene.gltf --gltf examples/stage_s01_scene.gltf
```

Next research targets are native STG transform/flag validation, opaque control records and template instantiation, destruction/visibility transitions, and any external stage-runtime scripts or tables.

## Stage GUI editor

Run `python -m arika.editor.stage_editor` or double-click launch_stage_editor.bat on Windows. Python 3.9+ with Tkinter is required; no pip packages. An STG path can be passed as the first argument.

Open an extracted STG; sibling HIT collision is loaded automatically. Select nodes in the hierarchy or click a blue mesh-origin marker. Edit position, rotation in radians, and scale, then click Apply transform. Opaque control records remain read-only. Undo/Redo retain 100 committed edits. Save As patches only known transform bytes and refuses to overwrite the original opened file. Un-applied entry text is not saved or tracked by the unsaved-change prompt.

The orthographic map supports XZ/XY/YZ, wheel zoom, right-drag pan and Fit view. Green outlines are collision polygons; blue dots are mesh origins. This is not a textured 3D renderer. Preview drawing is limited to 5,000 polygons. Templates/effects can be included using the checkbox. Runtime visibility, spawning and destruction are not simulated.

Ctrl+O opens; Ctrl+S saves a copy; Ctrl+Z/Ctrl+Y undo/redo. Saved STG files require the existing archive replacement/repack workflow before use in game. Original bytes, names and opaque records are preserved outside edited transform fields. No collision vertices or model assets are modified.

Document edits, source preservation, saved-file reparsing and undo/redo have automated coverage. Interactive GUI behavior remains unverified because this environment has no display server. See [Stage scene and collision tools](#stage-scene-and-collision-tools) for format and runtime limitations.

### Map editing and search

Drag a blue mesh-origin marker, or the selected node marker, with the left mouse button. A dashed guide shows the proposed move; release commits one undoable transform edit and rebuilds the collision map. World-space map movement is converted through the inverse parent transform, so rotated/scaled parents are handled. Singular parent transforms reject the move. Wheel zoom and right-drag pan remain available.

Use the hierarchy search box and Find next (or Enter) for case-insensitive name matching. Repeated searches cycle through matching nodes, including template/effect nodes. The hierarchy reveals the selected result even if that root is not currently included in the map. Interactive GUI testing remains pending in a graphical environment.

### Export and snapped dragging

Export glTF writes the committed in-memory scene directly, using the opened STG basename's sibling MDL, optional HIT and PIX files. Apply text-field edits first. No intermediate saved STG is required, and the source files remain unchanged. Export includes the separate authored stage/effect/template/collision scenes and retains their documented runtime limitations. Export runs synchronously and can briefly block the window on large stages.

Drag step sets a nonnegative spacing in native map units; zero disables snapping. Each drag displacement is rounded to the nearest step in the selected world/map plane before conversion through the parent transform. This is relative movement snapping, not absolute grid alignment. The dashed guide remains unsnapped; the committed result snaps on release.

### 3D viewport

The view selector now starts in 3D. A sibling MDL is loaded automatically: authored rigid mesh instances appear as shaded triangles, with collision edges overlaid. Left-drag orbits, right-drag pans and the wheel zooms. Click near a mesh origin to select it; selected mesh triangles are highlighted. Fit view reframes the scene. Missing MDL permits collision/origin inspection only.

This dependency-free Tk viewport uses orthographic projection and depth-sorted polygons, not a GPU/depth-buffer renderer. Textures, transparency, exact intersecting-surface occlusion and native visibility/shader effects are not reproduced. Meshes above 12,000 triangles are sampled; the status bar reports drawn/total counts. Collision remains capped at 5,000 polygons. Switch to XZ/XY/YZ for drag-to-move; transform fields and exports work in either mode. Interactive desktop testing remains pending; projection, world transforms and sampling have automated tests.

### 3D renderer correction

Install the image renderer dependency once: `python -m pip install Pillow`. The document editor and 2D maps still work without Pillow; 3D displays installation instructions if it is absent.

The default 3D path now keeps every mesh triangle. Earlier versions skipped faces for responsiveness, which caused visible holes. Rendering now batches the scene into one Pillow image instead of thousands of Tk polygon objects, caches vertex projection and face shading, skips off-screen faces, and coalesces redraw requests. The collision overlay is off initially and can be enabled in the inspector. Old triangle-sampling/default-overlay descriptions above are superseded by this correction.

This remains an untextured orthographic software renderer using painter sorting, not a depth buffer. Intersecting surfaces and transparent materials can still be incorrect. Performance depends on mesh size and viewport resolution; no Windows interactive frame rate has been measured here.

Depth ordering was also corrected: with the elevated orbit camera, larger camera-depth values are nearer and must draw last. A regression test checks overlapping near/far triangles.

### Default launcher changed

The standard stage-editor launcher now opens the Qt/WebGPU editor with World/Material Preview/Texture Browser views. Install requirements_scene_editor.txt. This document describes the older Tk implementation: use `python -m arika.editor.stage_editor --legacy` to run that version. See docs/EDITOR.md for the current UI.

## Native stage loader findings

Reference SLES_541.61. Loader 0x23C8E0 confirms record strides: kinds 1/2 use 44 bytes; kind 3 adds eight bytes per reference; kinds 4/6 use 60; kind 5 uses 96. Child bit 1 and sibling bit 2 are read from the word at +2. Runtime bits 4/8 suppress repeated traversal. Kind 7 is also supported by native code (48 bytes), but absent from the supplied corpus and remains rejected by this parser.

Transform helper 0x23D3D0 copies translation at +8, computes quaternion from half-angle sin/cos of rotation at +20, and copies scale at +32. This confirms radian TRS for kinds 1/2/3. Other kinds do not call this helper; identity preview groups remain appropriate as an initial representation.

Kind 6 reads four signed words at +44: two descendant target names (-1 means absent), a parameter-table index, and a handler index. 0x240290 clears target-one flags 0x300 and sets target-two flags 0x300, then registers distinct callbacks. These are initial primary/secondary states, not a recovered complete destruction simulation. The parser now exposes state_control while preserving raw words. Export visibility is unchanged pending validation of descendant matching and the flag consumers.

0x240320 uses parameter index to read table 0x4858A0 into two runtime fields. 0x2403C0 stores handler index; loader optionally invokes a handler registry entry. The two fields are maximum and current hit points; see [breakable stage objects](../research/NATIVE_STAGE_STATE.md#eu-beta-kind-6-breakable-stage-objects).

These findings come from original-loader pseudocode; a dedicated instruction oracle has not yet been added. Next: validate state target lookup and visibility flag consumption, then export initial-state visibility without guessing destruction events.

### State target resolution

0x1B9F70 checks the starting object name, then searches child subtrees through 0x19E2F0. The latter visits self, then each child subtree in sibling order: first depth-first match wins. The parser now exposes primary_node/secondary_node and all authored matches. Runtime construction creates two objects for kind 3, so an authored node index is not necessarily a unique runtime object pointer.

Use `python -m arika.formats.stages controls-json extracted/stg/s01/s01a.stg controls.json`. Missing named targets are reported as null rather than selected from another root or sibling. Initial visibility export remains unchanged. Callback 0x2409F0 visits a half that is being shown: node type 0x08000000 (a nested control) gets its initial halves back, and node type 0x20 (a hit node) has collision flag 16 changed through 0x1ABD30/0x1ABD70.

### Kind-6 initial flag mask diagnostic

The native original EU-beta ELF now has an exact instruction-word oracle for
kind-6 initial and reversal `0x300` masks on runtime object field `+0x28`.
The 3D scene editor offers an **optional** stage initial-state preview of
secondary-target geometry, separate from authored Show/Hide state. It does
not claim full native GS/collision visibility or persist masked geometry.
Details, 18 verified opcode words and the remaining flag-consumer work:
[research/NATIVE_STAGE_STATE.md](../research/NATIVE_STAGE_STATE.md#eu-beta-stage-kind-6-control--original-state-masks-and-diagnostic-preview).

### Original stage switch and restore callback branches

The kind-6 phase-one callback at `0x240710`, direct restore at `0x240910`
and guarded event callback at `0x2409F0` now have 28 additional exact
EU-beta ELF instruction signatures. The scene editor supports optional
Initial, Switched (hypothetical `+0x54 == 1`) and Restored visual mask
scenarios. Original stage data and authored visibility are unchanged.
See [the state-switch audit](../research/NATIVE_STAGE_STATE.md#eu-beta-kind-6-stage-state-switch--restore-audit) and
[breakable stage objects](../research/NATIVE_STAGE_STATE.md#eu-beta-kind-6-breakable-stage-objects) for
hit points, breaking, drawing and collision.
