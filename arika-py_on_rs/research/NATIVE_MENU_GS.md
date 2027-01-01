# The main menu: how the GS draws it

Commands, textures and filters, and how captures are matched with them.

- [EU-beta main-menu draw commands and sprite render-state boundary](#eu-beta-main-menu-draw-commands-and-sprite-render-state-boundary)
- [EU-beta GS texture registration: native writer and replay](#eu-beta-gs-texture-registration-native-writer-and-replay)
- [EU-beta texture filtering: engine opcode-1 binding and GS TEX1](#eu-beta-texture-filtering-engine-opcode-1-binding-and-gs-tex1)
- [Native sprite/resource/GS correlation — EU beta](#native-spriteresourcegs-correlation--eu-beta)
- [GS per-draw register trace inspection (EU-beta SDBZ)](#gs-per-draw-register-trace-inspection-eu-beta-sdbz)

## EU-beta main-menu draw commands and sprite render-state boundary

ELF: `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
All addresses are PS2 EE virtual addresses. This report uses verified
instruction bytes, not a captured PCSX2 GS trace. **The engine's
intermediate draw-command opcodes are not automatically GS register
values.** Do not infer a QPainter composition mode from an untraced
opcode.

### First correction: QPainter depth sorting is not native call order

The already recovered shared function `0x378170` issues draw calls for:

1. Background sprite (shared +0x10, texture entry 1).
2. Banner (callback `0x3786A0`, texture entry 2).
3. Tile owner (callback `0x376290`, two tile sprites and ten active
   companion slots, texture entry 2).
4. Seven small sprite owners (callback `0x376C20`, texture entry 3).
5. Conditional overlay (shared +0x70, texture entry 8, only when
   shared +0xE0 is zero).

At `0x379E60`, the parent calls shared draw, then **pending old
item**, **current item**, and finally the arrow-owner vtable +0x4C
at parent +0x40. In its item-3 first-layer draw `0x37A910`, the
original callback draws two literal sprites, six decorations, then
calls `0x37AEE0` for the six-slot particles. The scalar depth values
used by these sprites do **not** provide proof that the engine sorts
the callbacks or that the GS depth-test is disabled.

The Qt editor originally sorted commands by `geometry.depth`,
then briefly changed to painting in strict EE submission order. That
recovered call order but introduced a **visible regression**: the
`MAIN MENU` title disappeared. In the user-provided PCSX2/Qt
comparison from 15 November 2026, the PCSX2 capture (958×719) shows
the title, while the corresponding Qt capture (706×529) lacks it;
the two images share an approximately 4:3 presentation ratio.

The recovered geometry explains why: banner `0x3786A0` is
`[0,16]–[264,64]` at Z **99**, while shared small sprite #2
covers `[0,0]–[320,152]` at Z **5**. The small sprite
is submitted **after** the banner in `0x378170`, and opaque
QPainter source-over would cover the entire title. The PCSX2 image
demonstrates that *native draw submission order is not equivalent
to the game's final compositing/occlusion order*.

The fix separates these two concepts: `render()` builds its
`draw_queue` in native EE submission order (shared, pending, current,
arrows; first-layer decorations before particle submission). The
pure `software_painter_order()` then returns a **stable, ascending
depth** order for the Qt-only rasterization fallback, without
mutating the source command queue. Equal depths preserve native
submission order. This brings the banner in front of small sprite #2
in the editor without hardcoding a title overlay, offset, texture
or animation timing. It is a **software approximation** rather
than a reconstruction of GS `TEST`, `ZBUF`, `ALPHA` or its
per-pixel depth writing rules; blending and semitransparent
overlaps may still require further recovery.

Offscreen Qt regressions record the unchanged ELF call order,
verify the stable painter-depth order and test the banner/small
overlap using synthetic blue/red atlases at the native coordinates.
No game artwork or supplied screenshots are committed. The
independent 140-frame diagnostic timeline remains functional.

### Generic sprite reset: `0x2FDA00`

This method writes the raw sprite instance state below. Its 35
file-backed R5900 words are interpreted by
`test_arika_menu_gs_state.py`, including the `JR $ra` delay-slot
write at `0x2FDA88`.

| Sprite-relative fields | Reset value | Evidence and scope |
| --- | --- | --- |
| +0x10/+0x14/+0x18 | f32 zero | Presentation XYZ |
| +0x1C/+0x20/+0x24 | f32 one | Three presentation scale values |
| +0x28/+0x2A/+0x2C/+0x2E | s16 zero | Endpoint UVs: left/right/top/bottom |
| +0x30/+0x34/+0x38/+0x3C | f32 one | Four vertex modulation fields; +0x3C is used for the overlay fade |
| +0x40 | byte zero | Selects native sprite vtable draw branch |
| +0x44 | null pointer | Texture resource attachment |
| +0x48..+0x4B | bytes 0, 1, 0, 0 | Resource/sampler flags; decoding incomplete |
| +0x4C | byte 2 | Unnamed engine mode A, emitted as packet opcode 3 |
| +0x4D | byte 1 | Unnamed engine mode B, emitted as packet opcode 2 |
| +0x4E/+0x50/+0x52/+0x54 | s16 0, 512, 0, 448 | Default raster bounds (not a GS display-register capture) |
| +0x58 | u32 3 | Unnamed primitive-type/mode field, emitted as opcode 4 |
| +0x5C | byte 1 | Unnamed engine mode field, emitted as opcode 5 |

The `0x2FD8F0` texture-attachment method stores the resource handle
at +0x44 and **four independent bytes** at +0x48..+0x4B. The fourth
byte is a return delay-slot store, not a missing field. A native-word
oracle checks all five writes over several non-default combinations.
An attached texture's dimensions are subsequently obtained via vtable
+0x40/+0x44 and used to normalize the UVs by `0x2FCE20`, as tested
in `test_arika_menu_particle_uv.py`.

### Draw dispatch and intermediate engine packets

The common sprite vtable at `0x4EDCF0` has +0x10 =
`0x2FD8A0`, +0x28 = `0x2FDA90` and +0x30 = `0x2FDDB0`.
The menu particle subclass at `0x4EDCB0` has +0x10 =
`0x2FD8A0`, +0x28 = `0x2FCF60` and +0x30 =
`0x2FD150`. The `0x2FD8A0` branch is:

```text
if (sprite[0x40] == 0)
    call sprite.vtable[0x28];
else
    call sprite.vtable[0x30];
```

This dispatch is verified through all 18 native instruction words
for both zero and nonzero byte values. The subclass +0x28
(`0x2FCF60`) allocates/copies a 0x90-byte sprite and passes it
through `0x2FE8E0`; the +0x30 (`0x2FD150`) constructs a
command stream using the sprite's current vertex fields.
Neither method is an independently verified immediate *GS* drawing
mode. The host Qt renderer is not switched between arbitrary
blend modes based on this byte.

The intermediate packet writers expose the following *observed
command encoding*, not a decoded GS state:

| Intermediate command | Producer | Payload |
| --- | --- | --- |
| 1 | `0x2FE920` | Texture resource, four sampler/mode bytes |
| 2 | `0x2FEA70` | Raw sprite +0x4D byte |
| 3 | `0x2FEAD0` | Raw sprite +0x4C byte |
| 4 | `0x2FD150` / `0x2FDDB0` | Sprite +0x58 field |
| 5 | `0x2FD150` / `0x2FDDB0` | Sprite +0x5C field |
| 6 | `0x2FEB30` | Raw bounds from +0x4E/+0x52/+0x50/+0x54 |

The generic/textured command builders also pass the sprite
+0x30..+0x3C color to `0x2FEBF0`, and geometry/UV vertices
to `0x19B0A0`. The shared overlay fade function
`0x377F40` stores its recovered float in
`shared+0xAC = overlay_sprite+0x3C`, linking the previously
recovered fade directly to the fourth vertex modulation field.
This supports the Qt model's evolving tint alpha **as a
presentation approximation**, but does not establish the
underlying GS ALPHA blending equation.

### Recovered command consumer: `0x19B5C0`

The next consumer is **now identified**. `0x19B5C0` obtains the
graphics context through `0x199C60`, copies the 10-byte current
render state from context +0x5C through `0x199500`, then reads the
sprite command-buffer header. The header's **u32 at +0x04 is the
record count**, with records starting at +0x08. At `0x19B614`, a
`SLTIU` range check accepts only opcodes 0..8, and
`0x19B620..0x19B634` jumps through the nine-entry
little-endian table at `0x004C02C0`.

| Opcode | ELF jump target | Verified consumer effect / length |
| --- | --- | --- |
| 0 | `0x19B658` | Calls context vtable +0x34 with the local state, processes its opaque data, and advances 8 + payload byte length from record +0x04 |
| 1 | `0x19B688` | Uses selector u16 at +0x04 and byte at +0x06 to index two GP-relative resource tables, calls `0x104820` and `0x10DA20` on the resource pointer at +0x08; advances 12 |
| 2 | `0x19B6E8` | Copies signed halfword at +0x02 into local state halfword +0x00; advances 4 |
| 3 | `0x19B6F8` | Copies the low byte from +0x02 into local state byte +0x02; advances 4 |
| 4 | `0x19B6C8` | Copies signed halfword at +0x02 into local state halfword +0x06; advances 4 |
| 5 | `0x19B6D8` | Copies signed halfword at +0x02 into local state halfword +0x08; advances 4 |
| 6 | `0x19B708` | Advances 12 bytes in this dispatcher; no direct local-state update here |
| 7 | `0x19B710` | Advances 12 bytes in this dispatcher; no direct local-state update here |
| 8 | `0x19B640` | Refreshes local state from the graphics context via `0x199500`; advances 4 |

This confirms the earlier producer-side opcode numbering, and
**narrows the next research target** from generic sprite drawing
to the graphics context vtable +0x34 callback, the resource
operations `0x104820`/`0x10DA20`, and the actual GS packet
emission downstream. It still does *not* identify GS blending, Z
testing, texture filtering, or active framebuffer/display settings.

The new standard-library
`arika-py_on_rs/arika_menu_gs_packet.py` can decode captured
**intermediate command-buffer bytes**, retaining all unknown payloads
and exposing only proven local-state mutations. It takes an explicit
optional initial state from a real context; absent values stay
`null`, rather than silently initializing them to guessed modes.

```sh
cd arika-py_on_rs
python arika_menu_gs_packet.py path/to/captured_sprite_packet.bin
python arika_menu_gs_packet.py path/to/captured_sprite_packet.bin --initial-state '{"word0":1}'
```

`test_arika_menu_gs_packet.py` validates the extracted nine
switch targets, each opcode's record length, mixed command/state
sequences, opcode-8 reset, and truncation/unknown-input rejection.
No game files or command-buffer captures are included.

### Renderer context translation: `0x199500` and `0x199340`

`0x199C60` constructs a renderer singleton at `0x00566500`
with vtable `0x004E3300`. The opcode-0 consumer invokes its
vtable +0x34, which resolves to **`0x00199340`**. That method
takes an optional six-field local state, translates several fields
through file-backed tables, and invokes backend setters
`0x00104920` (three integer arguments) and
`0x00104840` (four integer arguments). The latter return
paths cache their **engine setter inputs**, not GS register
contents. The dispatcher also copies the chosen state to
renderer +0x66..+0x6E.

The state copier `0x00199500` consists of 13 MIPS words,
including a return-delay-slot short store. It copies these
ten-byte context fields:

| Source renderer | Destination local state | Type |
| --- | --- | --- |
| +0x5C | +0x00 | signed 16-bit |
| +0x5E | +0x02 | signed 8-bit |
| +0x5F | +0x03 | signed 8-bit |
| +0x60 | +0x04 | signed 8-bit |
| +0x62 | +0x06 | signed 16-bit |
| +0x64 | +0x08 | signed 16-bit |

The **constructor's direct** stores in `0x199CDC..0x199D14`
initialize +0x5C=1, +0x5E=2, +0x5F=0, +0x62=3,
+0x64=1. A direct initialized write to +0x60 was **not**
observed in that function; it is treated as unknown rather
than presumed zero, and runtime writes to any fields remain
possible. These defaults correspond to raw backend setter
inputs `0x104920(2,3,0)` and `0x104840(7,1,3,0)`
when translation is invoked on a matching state.

The first call resolves state word0 through three separate
eight-element u32 tables at `0x4630F0`, `0x463110`,
`0x463130`. The second call resolves word6 through
`0x463150` (four verified values), word8 through the
table at `GP-0x7FC0` (only the first two entries are
treated as a verified array), and byte2 through
`0x463160` (eight values) and `0x463180` (six verified
values). The last two u32s after `0x463180` may be
neighboring data, so their mere presence does not
authorize extending the table. Invalid/unobserved indices
are rejected, not masked into a guessed enumeration.

The pure decoder `arika_menu_gs_context.py` exposes
`decode_render_context(bytes)` for ten bytes copied by
`0x199500` and
`resolve_backend_arguments({word0,byte2,byte3,byte4,word6,word8})`
for the *raw* values used at the two backend call sites.
Its validation suite interprets all 13 copier instructions
over several signed fields, tests the table ranges and
verifies that missing values remain unresolved. The
tables and result arguments are **not** identified as PS2
GS mode enums or final command-register values.

Backend calls now have clear targets for further analysis:
`0x104920` caches and sends three values via `0x104210`;
`0x104840` caches and sends four via `0x103F20`.
The latter routines and their IOP/DMAC/GS effects still
require tracing before any change to alpha, depth or filtering
is justified.

### GS register emission recovered: `0x103F20` / `0x104210`

**This crosses the earlier research boundary.** The `0x104920`
three-parameter caching wrapper calls `0x104210` with context
selector `a7=2`; the `0x104840` four-parameter caching
wrapper calls `0x103F20` with context selector `a8=2`.
Both writers request aligned packet memory through `0x103B00`,
construct DMA/GIF headers, and submit via `0x102C90`.

The emitted 16-byte packet header is
`(u64 0xF0000000 | (N+1), u32 0x13000000, u32
0x50000000 | (N+1))`. At offset +0x10 the actual
GIF tag is `0x1000000000008000 | N`, at +0x18
the register descriptor is `0x0E` (**GIF A+D**),
and from +0x20 onward there are N pairs
`(u64 register_value, u64 GS_register_address)`.
Context mode 0 emits context 1 only; 1 emits context 2;
2 emits both. These address definitions are independently
documented in the
[PCSX2 GSRegs.h](https://github.com/PCSX2/pcsx2/blob/master/pcsx2/GS/GSRegs.h)
and [PS2SDK libgs.h](https://github.com/ps2dev/ps2sdk/blob/master/ee/libgs/include/libgs.h).

| Emitter | GS A+D destination(s) | Source and conversion |
| --- | --- | --- |
| `0x103F20` | `ZBUF_1=0x4E`, `TEST_1=0x47`, `ZBUF_2=0x4F`, `TEST_2=0x48` | `ZBUF` depends on runtime BSS `0x4FF3BC` and `0x4FF3B0`, plus incoming z-write selector. `TEST` uses two native jump tables at `0x4B4B90` and `0x4B4BB0`, and normalized AREF. |
| `0x104210` | `ALPHA_1=0x42`, `ALPHA_2=0x43` | `A,B,C,D,FIX` come from one of three five-byte lookup tables at `0x439290`, `0x439350`, `0x439410`. First byte `0xFF` skips emission. |

`0x103F20` maps native Z-test selector 0..7 to GS
`ZTST = [0,1,1,1,1,1,3,2]` and alpha comparator
selector 0..7 to `ATST=[0,1,4,7,2,3,5,6]`.
It sets `ATE=1`, `ZTE=1`, `AFAIL=0` and
`ZMSK=0` only if incoming z-write selector is exactly 1.
For alpha reference `a7`, 0 stays 0, 255 becomes 128,
and nonzero other values are shifted right one with a
lower bound of 1. The game startup-derived selector tuple
`(z_test=7,z_write=1,alpha_compare=3,alpha_reference=0)`
produces **GS TEST = `0x0005000F`**, decoded as
`ATE=1, ATST=7 (NOTEQUAL), AREF=0, ZTE=1,
ZTST=2 (GEQUAL)`. This is a **verified ELF selector
translation**, not proof that the live game retains it
without later state changes.

The startup-derived ALPHA selector tuple
`(a4=2,a5=3,a6=0)` indexes file-backed bytes
`(0,1,0,1,0)` at `0x4392DB`, yielding
**GS ALPHA = `0x44`** in both contexts:
`A=Cs, B=Cd, C=As, D=Cd, FIX=0`. The GS
equation is `(Cs-Cd)*As+Cd` (source-alpha blending).
The game's TIM2 RGBA decoder doubles 0..128 PS2 alpha
to 0..255 for Qt; that remains an approximation to the
actual PS2 blend/texture process.

`arika-py_on_rs/arika_menu_gs_registers.py` implements
a pure source-to-GS translator and strict GIF A+D
packet serializer/decoder, with native selector tables
and an opt-in, SHA-256-verified `extract_alpha_preset()`
that reads the user's *own* EU-beta ELF; no ROM data
or full lookup table bytes are committed. It leaves
ZBUF values **`null`** until actual BSS words from the
running graphics context are provided. It rejects
unknown table indices rather than silently inventing
GS modes. A six-test regression module covers 64
native TEST selector combinations, the AREF special
case, two-context GIF/DMA layout, ALPHA pack/unpack,
invalid inputs and banner occlusion consistency.

To inspect the recovered startup selector path with an
exact user-owned executable:

```sh
cd arika-py_on_rs
python arika_menu_gs_registers.py --elf path/to/SLES_541.61
```

The latest PCSX2 screenshot shows the banner Z=99
visible over the later-submitted small sprite Z=5.
An active GS `GEQUAL` depth test is consistent with
that result. It is not proof that all menu draws use
these exact mode settings, or that the Qt stable-Z
fallback correctly simulates semitransparent pixel
writes in all cases.

#### Native texture-register construction recovered, runtime values pending

`0x104820` caches the resource-selection words at
`0x4FF470/0x4FF474`. The next callback `0x10DA20`
resolves the texture via `0x10D7C0`, passes a resource
ID to `0x10C3E0`, which indexes the **one-based 48-byte
runtime descriptor array at `0x4FF8F0`**. Its six
outputs target the fixed A+D template at `0x439E70`:

| Register | GS address | Native source |
| --- | --- | --- |
| TEXA | `0x3B` | `0x10C3E0` sets TA1=0x80 and conditional TA0=0x80 |
| TEX1_1 | `0x14` | filter-selection BSS word `0x4FF470` gives 0 or 0x60 |
| TEX0_1 | `0x06` | descriptor TBP0/TBW/PSM/TW/TH and CLUT CBP/CPSM/CLD |
| CLAMP_1 | `0x08` | clamp-selection BSS word `0x4FF474` gives zero or `5 \\| (width<<14) \\| (height<<34)` |
| MIPTBP1_1 | `0x34` | optional `0x10C7C0` mip allocation |
| MIPTBP2_1 | `0x36` | optional `0x10C7C0` mip allocation |

`0x103E70` submits the template through the hardware
DMA queue after changing its copied header to
`0xF0000007 / 0x13000000 / 0x51000007`; unlike
the TEST/ALPHA emitter, this is a fixed six-register
128-byte texture packet.

New **`arika_menu_gs_texture.py`** reconstructs the raw
TEXA/TEX1/TEX0/CLAMP/mipmap values, has typed field
decoders, and can output the fixed GIF packet from a
captured 48-byte record and two BSS selection words.
`arika_menu_gs_texture_elf_oracle.py` is an optional
scalar R5900 interpreter over exact SHA256-verified
user-owned ELF bytes. The optional differential
test matched **240 deterministic synthetic texture
descriptors bit-for-bit** across direct, CLUT, mip
and failure paths. CI runs synthetic fixtures without
including copyrighted binary bytes.

**Important:** These GS register *formulas* are recovered.
The specific texture handles, BSS record contents,
active frame-to-frame selection flags, and later
sprite overrides remain **uncaptured**. Do not assign
Qt filtering/blending from a synthetic descriptor or
claim the actual menu has a known TEX0 without
runtime evidence. Full offset maps, mipmap corner cases,
instructions and CLI are in
[research/NATIVE_MENU_GS.md](NATIVE_MENU_GS.md#eu-beta-gs-texture-registration-native-writer-and-replay).

#### Remaining hardware evidence

- Obtain runtime values for `0x4FF3BC` and
  `0x4FF3B0` and confirm the actual allocated
  ZBUF base and pixel format. They are BSS and
  **cannot be read from file-backed ELF bytes**.
- Record the active `TEST/ALPHA/ZBUF` and
  texture/resource setup across a complete menu frame
  with PCSX2 GS dump or emulator instrumentation;
  call-site defaults are not a whole-frame trace.
- The native TEXA/TEX1_1/TEX0_1/CLAMP_1/MIPTBP1_1/MIPTBP2_1
  writer has been recovered and instruction-differential-tested.
  Capture **actual runtime texture descriptors**, framebuffer
  and alpha-write state, and any per-sprite overrides before
  changing Qt sampling or blending.

### Still unresolved before native GS parity

- The GS `TEST/ALPHA/ZBUF` emitters are now identified
  (`0x103F20`, `0x104210`). Follow the texture-resource
  calls and remaining backend functions into `TEX0`,
  `TEX1`, `CLAMP`, `ALPHA`, `TEST`, `ZBUF`, `PRIM`,
  `RGBAQ`, `XYZ`, and `UV/ST` setup. Avoid assigning names
  to the engine's mode bytes until those consumers are traced.
- Confirm texture sampling (nearest/linear), vertex modulation,
  texture alpha expansion and opacity treatment against a real
  game capture and/or a PCSX2 GS dump. Opening the source ELF does
  **not** constitute a live GS capture.
- Check scene/viewport GS display registers separately: the default
  sprite bounds 512×448 are not proof of the active output mode.
- Retain native command submission order while implementing the
  verified depth test and blend equation, if the game uses them.
  A QPainter source-over call alone is not a GS emulator.
- Preserve the game texture/font loading, 4:3 presentation settings,
  diagnostic timeline and Qt editor functionality.

The companion, particle, banner, small-sprite and parent update clocks
remain deterministic, isolated from repaint, and seeded only with an
explicit diagnostic RNG state. No animation timing was guessed.

## EU-beta GS texture registration: native writer and replay

**Game:** SLES_541.61, EU beta, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
Addresses below are EE virtual addresses from the user-owned ELF.
The repository contains only derived formulas, scalar replay tools and
asset-free tests: **not** the ELF, PIX art, or a live GS capture.

### End-to-end call path

```text
0x19B5C0 engine sprite command opcode 1
  -> 0x104820: cache two renderer-selection words
     GP/BSS 0x4FF470 and 0x4FF474
  -> 0x10DA20: resolve texture-resource handle via 0x10D7C0
     -> 0x10C3E0: validate resource ID and read 48-byte descriptor
        at 0x4FF8F0 + (id-1)*0x30
        -> write six 64-bit register words into template at
           0x439E90, 0x439EA0, 0x439EB0, 0x439EC0,
           0x439ED0, 0x439EE0
           -> optionally call 0x10C7C0 for mipmap block allocation
     -> 0x103E70: send fixed source template at 0x439E70
        -> 0x103B00 DMA allocator
        -> 0x1002B0 packet copy
        -> 0x102C90 hardware queue submission
```

The `0x10C3E0` function rejects resource IDs 0 and >=256, a
descriptor with `+0x02` equal to zero, or one with a nonzero
`+0x14` while `+0x04` is zero. It returns one on valid
completion and zero on these paths. A native instruction replay
confirms these predicates, rather than assuming every TIM2 decoded
by the editor has an active GS resource allocation.

### Descriptor fields read by native instructions

**Input is exactly 48 bytes from running EE memory**, not the
on-disc XPIX/TIM2 header. The scalar writer does not read all fields
of the record, and the record's complete object schema remains
partially unknown.

| Offset | Native access | Writer interpretation |
| --- | --- | --- |
| +0x02 | signed halfword | GS TEX0 TBP0 / initial mip base |
| +0x04 | signed halfword | CLUT base address CBP (required when +0x14 nonzero) |
| +0x06 | signed halfword | GS TEX0 TW (log₂ width) |
| +0x08 | signed halfword | GS TEX0 TH (log₂ height) |
| +0x0E | unsigned halfword | GS TEX0 PSM and mip-format selector |
| +0x10 | unsigned halfword | GS TEX0 CPSM for CLUT textures |
| +0x12 | signed halfword | Mipmap-level count |
| +0x14 | signed halfword | Branch selecting CLUT-backed versus direct texture |
| +0x16 | signed halfword | Texture width / texture-buffer-width calculation |
| +0x18 | signed halfword | Texture height / clamp endpoint calculation |

The descriptor table base is `0x4FF8F0`, and indexing is **one-based**:
`entry_address = 0x4FF8F0 + (resource_id - 1)*48`.
Its values live in runtime memory; a file-backed ELF provides the
instruction formula but **not those descriptors**.

### Actual GS GIF A+D template

At ELF `0x439E70`, the file-backed template contains:

| Entry | Destination register | GS meaning |
| --- | --- | --- |
| 1 | `0x3B` | TEXA |
| 2 | `0x14` | TEX1_1 |
| 3 | `0x06` | TEX0_1 |
| 4 | `0x08` | CLAMP_1 |
| 5 | `0x34` | MIPTBP1_1 |
| 6 | `0x36` | MIPTBP2_1 |

The original memory template begins with 64-bit `0x70000007`,
a 16-byte GIF tag `0x1000000000008006, 0xE`,
and six 16-byte value/address pairs. `0x103E70`
updates the copied DMA header to
`(u64 0xF0000007, u32 0x13000000, u32 0x51000007)`
before submission. It is a **128-byte** packet, with one
six-register GIF A+D sequence. This differs from the
`0x500000xx` header branch used in TEST/ALPHA emission;
the two paths must not share an assumed packet header.

#### Recovered register packing

`TEXA` always sets `TA1=0x80`, `AEM=0`. It sets
`TA0=0x80` when `CPSM==1` on the nonzero-CLUT branch,
or when `PSM==1` on the direct branch; otherwise `TA0=0`.

`TEX1_1` is `0x60` (MMAG=1, MMIN=1) if renderer
BSS word `0x4FF470` is nonzero; otherwise it is zero.
This identifies the **filter selector's register effect**,
not which value the game holds throughout a live menu frame.

`TEX0_1` contains descriptor TBP0 at bits 0+, buffer width
`TBW=trunc(width/64)` with a minimum of 1 at bits 14+,
`PSM` at 20+, `TW` at 26+, `TH` at 30+, and
`TCC=1` at bit 34. For CLUT-backed textures, the
writer additionally packs `CBP` at bit 37, `CPSM`
at bit 51, and `CLD=2` at bits 61+. The native code
uses 64-bit shifts/ORs on its signed and unsigned
halfword loads; the decoder preserves that behavior
for tested, nonoverflowing descriptors.

`CLAMP_1` is zero when renderer BSS word `0x4FF474`
is zero. Otherwise it is
`5 | (width << 14) | (height << 34)`,
giving `WMS=WMT=1`, `MINU=MINV=0`,
`MAXU=width` and `MAXV=height` (subject to
the GS field widths). Both flags are *external*
to the 48-byte texture descriptor.

For mip counts below 2, `MIPTBP1_1/MIPTBP2_1` are zero.
For 2..7, the writer calls `0x10C7C0` with pixel format,
TBP0, successively halved dimensions and an incrementing
`count`, packing up to six mip TBP/TBW pairs (three per register).
The calculation is **not** the obvious monotonically increasing
mip allocator: for one synthetic RGBA descriptor at
TBP0=0x100, width=512, height=256, levels=4,
the native mip base outputs are `0x300, 0x1A0, 0x12A`.
It restarts from TBP0 for each call while passing already
halved width/height. Both recovered outputs and the Python
implementation agree instruction-for-instruction.
More than six mip entries would exceed the observed native
stack scratch; the decoder rejects such unverified inputs.

### Reproducible testing and optional capture decoding

`arika_menu_gs_texture.py` converts an explicitly captured
descriptor and the two renderer flags into six raw GS register
values, with TEX0/TEX1/TEXA/CLAMP field decoders and exact GIF
A+D packet serialization. For a **user-owned runtime memory dump**:

```sh
cd arika-py_on_rs
python arika_menu_gs_texture.py texture_record_48.bin \
  --slot 1 --filter-flag 0x1 --clamp-flag 0x1 \
  --gif-output reconstructed_texture_packet.bin
```

Those flags and slot are **examples**, not a claim about actual
game state. To get a real output the values must be read from the
same PCSX2 game frame as the 48-byte descriptor.

The asset-free CI tests use synthetic descriptors for direct
and CLUT branches, early returns, filtering/clamping, TEXA
alpha constants, mipmap calculations, and exact 128-byte GIF/DMA
layout. Two optional tests run with:

```sh
SDBZ_EU_BETA_ELF=/path/to/SLES_541.61 \
  python -m unittest test_arika_menu_gs_texture -v
```

One checks the original six-register template against its
SHA-256-verified ELF bytes. The other uses
`arika_menu_gs_texture_elf_oracle.py`, a tiny scoped
R5900 scalar interpreter that dynamically reads actual
`0x10C3E0/0x10C7C0` instruction words. This test compared
**240 deterministic synthetic resource descriptors** covering
valid and invalid allocations, mipmapping, indexed/direct
formats and both renderer flags. The resulting six 64-bit
register values were **bit-for-bit identical** for all
successful native returns; invalid native paths matched
the decoder's explicit `None`. The replay handles the
R5900 *three-operand MULT writing RD*, rather than using
ordinary two-operand MIPS assumptions. The scalar interpreter
does not model DMA, VU, PS2 FPU or the full GS.

### Still unresolved before changing the Qt sampling mode

- Capture live records and resource selector indices from the
  menu, including the renderer BSS words `0x4FF470`
  and `0x4FF474`, and confirm when each is changed.
- Validate real GS `TEX0/TEX1/CLAMP/TEXA` during a
  frame, the texture data/CLUT upload and the timing of
  any later per-sprite overrides.
- Recover `TEX2` and alpha-write/texture sampling details
  if other render paths require them.
- Compare final output with PCSX2 GS captures. The screenshot
  verifies an occlusion result but not per-pixel alpha,
  filtering, texel rounding or active resource values.
- Do **not** silently replace the functioning Qt editor's
  depth/texture renderer with values inferred from a
  synthetic descriptor. The user-provided PIX/FFON,
  4:3 framing and 140-frame diagnostic timeline remain intact.

## EU-beta texture filtering: engine opcode-1 binding and GS TEX1

Project: `twist84/arika_tooling_sdbz`, PR #14. Binary:
`SLES_541.61` with SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
All addresses below are MIPS EE virtual addresses; these findings were
checked against the original ELF words. No executable, screenshots or
texture assets have been committed.

### Confirmed path from the intermediate command buffer

The engine command dispatcher at `0x19B5C0` reads a packed opcode
from each command. Opcode **1** jumps to `0x19B688`. Its 12-byte
command layout includes:

| Command offset | Instruction | Meaning established by the trace |
| --- | --- | --- |
| +0 | `lhu` at `0x19B614` | opcode = 1 |
| +2 | — | separate selector, **not** used for filtering here |
| +4 | `lhu a1,4(s4)` at `0x19B688` | index into filtering flag table |
| +6 | `lbu v1,6(s4)` at `0x19B68C` | index into clamping flag table |
| +7 | — | another option, meaning unverified |
| +8 | `lw v0,8(s4)` at `0x19B6B4` | resource pointer; `lw a0,0x38(v0)` is passed to texture binder |

The two table bases are created using `gp - 0x7FA8` at
`0x19B690` and `gp - 0x7FA0` at `0x19B694`.
Their **file-backed** words are:

| Address | Table | Selector 0 | Selector 1 |
| --- | --- | ---: | ---: |
| `0x4F73C8` | Texture filtering | 0 | 1 |
| `0x4F73D0` | Texture clamping | 1 | 0 |

**There are only two verified entries per table.** An index
outside 0..1 is not interpreted in the Python recovery.
The two index fields may have different values; do not
treat the two tables as the same index or infer one from
the other.

At `0x19B6AC`, the interpreter calls `0x104820` with
the table results as a0/a1. That setter writes
`0x4FF470 = a0` and `0x4FF474 = a1`
via `sw` at `0x104824` and `0x10482C`. The locations are
runtime BSS, **not** recoverable final values from the ELF.
The interpreter calls `0x10DA20` immediately afterward at
`0x19B6B8`, using the resource handle extracted from +8.

`0x10DA20` (at `0x10DA80–0x10DA88`) supplies the current
`0x4FF470` and `0x4FF474` globals to `0x10C3E0`.
The latter tests the filter flag at `0x10C47C`, and emits
`GS TEX1_1 = 0x60` if nonzero, otherwise `0x00`
(at `0x10C484–0x10C48C`). The existing
`arika_menu_gs_texture.decode_tex1` therefore yields:

| Filter flag | TEX1, if submitted | MMAG | MMIN |
| ---: | ---: | ---: | ---: |
| 0 | `0x0` | 0 (nearest) | 0 (nearest) |
| 1 | `0x60` | 1 (linear) | 1 (linear) |

This reconstructed TEX1 is **conditional** on the
separate texture record being accepted by `0x10C3E0`.
The resource might be invalid or the state might be
overridden by a later command. These table lookups
identify exactly how the **engine chooses filtering
at a texture-binding command**, not the final active
hardware state in a saved screenshot.

### Implementation and reproducibility

- `arika_menu_gs_sampling.py` resolves the verified
  tables for captured native opcode-1 commands.
- `annotate_packet_sampling` propagates a known texture
  binding only up to an indirect opcode-0 callback.
  This conservative boundary matters because the callback
  at `0x19B658` dispatches a vtable function and may
  itself change GS state. Subsequent callbacks are
  unknown until a new binding appears.
- Opcode-8 resets the interpreter's *local* ten-byte
  context via `0x199500`; it does **not** itself call
  `0x104820`, so the last verified binding flags
  remain until an unexamined indirect callback.
- `test_arika_menu_gs_sampling.py` includes all four
  independent selector combinations, out-of-bounds
  cases, sequential binding/reset/callback tests,
  and an optional exact-ELF table/instruction oracle.
- The existing native packet inspector adds the
  `--resolve-sampling` flag:

```sh
cd arika-py_on_rs
python arika_menu_gs_packet.py captured-engine-commands.bin --resolve-sampling
```

The input is the **engine's intermediate command
buffer**, not `GAME.DAT`, `main_menu.pix`, or a
raw GIF/DMA packet. Unsupported or unobserved
selector values are emitted as **null**, not assigned
Qt filtering modes by default.

### Status and next capture dependency

What is now proven: selector field offsets, two
2-word lookup tables, the global flag setter, the
texture-binding call and the conditional `TEX1`
bit pattern.

**Not yet proven:** the actual binding commands
issued for each main-menu sprite, the 12-byte
resource selection's relationship to `dis/main_menu.pix`
atlas IDs, successfully bound runtime texture
descriptors, other GS state writes between draws,
and the active PCSX2 `TEX1` state. In particular, do
not assign every PIX atlas a nearest/linear mode
based on its atlas number or name.

The current Qt **Bilinear (PS2)** screenshot-comparison
preset remains a global *approximation*, not per-draw
GS state emulation. Apply a native per-sprite
filter only when a native command-buffer capture
and verified sprite/resource association support
that change. Screenshot edge differences do not
supply that association.

**Periodic review checklist:** confirm ELF
byte identity, inspect exact selector table bytes,
run both packet decoder and editor suites, inspect
new CI failures and review the PR diff before
treating each milestone as complete.

### Source sprite initializers to opcode-1 binding (next static milestone)

The first direct sprite-to-binding link is **now proven**, with two
separate generic sprite paths. The sprite setter `0x2FD8F0` writes a
resource pointer at `sprite+0x44`, and four independent bytes at
`sprite+0x48/+0x49/+0x4A/+0x4B` (the last store is in its
`JR $ra` delay slot at `0x2FD904`). The draw-command producers
`0x2FD084–0x2FD094` and `0x2FDB68–0x2FDB78` load those four
bytes into `a2/a3/a4/a5` and call `0x2FE920` when the attached
resource is non-null. At `0x2FE974–0x2FE990`, that producer emits
a 12-byte opcode-1 intermediate command with the same four fields:

| Sprite byte | Engine opcode-1 offset | Interpretation in `0x19B688` |
| --- | --- | --- |
| +0x48 | +2 | separate native selector (not filter) |
| +0x49 | +4 | halfword filter selector: 0 nearest / 1 linear |
| +0x4A | +6 | byte clamp selector: 0 enables / 1 disables |
| +0x4B | +7 | additional option, unverified |

`0x2FE920` also caches the most recent resource/flags and can
elide a redundant binding. This means the constructor's four
literal arguments establish the sprite's **initial fields**, not
that every frame executes the opcode-1 packet or leaves GS state
unchanged.

#### Four named constructor sites, each verified instruction-by-instruction

Each of the four direct JAL sites below sets
`a2=0, a3=1, a4=0` in the preceding three instructions and
`a5=0` in the JAL delay slot, i.e. **(0, 1, 0, 0)**.
The resource selectors are independently passed to `0x3725E0`
earlier in their constructors:

| JAL `0x2FD8F0` | Owner | Resource selector | Initial filter/clamp |
| --- | --- | ---: | --- |
| `0x376034` | shared tile owner sprite | 2 | linear / clamp enabled |
| `0x378434` | shared MAIN MENU banner sprite | 2 | linear / clamp enabled |
| `0x37A754` | DRAGON SUMMONING embedded sprite | 11 | linear / clamp enabled |
| `0x37BF0C` | main-menu help-panel sprite | 4 | linear / clamp enabled |

This is actual **constructor-site provenance**, not an assignment
from a texture's filename, alpha bounds or screenshot colours. It
does not prove the resource selector's runtime pointer is non-null,
that other draws reuse this object, or that a later setter/callback
has not changed the GS state.

#### Broader code-region scan and audited argument reaching definitions

**Scope correction:** The previous report called all 77 direct attachment
calls "menu" sites. This was too broad. The function at `0x370A00` is
called at `0x417EF8`, and `0x37C470` at `0x408338`, outside the
bounded `[0x370000,0x3B0000)` scan region. This is a
**menu-adjacent shared-code region**, not a list of 77 proven
main-menu-owned sprites. The four separately identified menu
constructor sites above remain verified.

The exact-SHA-gated scanner starts with the strict four-instruction
literal argument pattern. Eleven direct calls depart from that layout
because their argument moves occur earlier, their JAL delay slot
contains an unrelated store, or the caller takes a branch. All
eleven have now been **individually reviewed** at the original
R5900 instruction words; the patched scanner records each argument
definition address rather than relying on a generic speculative
interprocedural register trace.

| Proof category | Initial linear | Initial nearest | Unknown |
| --- | ---: | ---: | ---: |
| Four-instruction adjacent literal pattern | 59 | 7 | 0 |
| Individually audited reaching definitions | 7 | 4 | 0 |
| **Total direct sites in scanned code range** | **66** | **11** | **0** |

The newly classified eleven call sites are:

| Setter JAL | a2/a3/a4/a5 definition VAs | Initial filter |
| --- | --- | --- |
| `0x37086C` | `0x37085C/0x37082C/0x370834/0x37083C` | linear |
| `0x370930` | `0x370908/0x37090C/0x370914/0x37091C` | linear |
| `0x37098C` | `0x370968/0x37096C/0x370970/0x370974` | nearest |
| `0x3709AC` | `0x37099C/0x3709A0/0x3709A4/0x3709A8` | linear |
| `0x3727B4` | `0x3727B8/0x372794/0x37279C/0x3727A4` | nearest |
| `0x37C53C` | `0x37C528/0x37C52C/0x37C530/0x37C534` | linear |
| `0x37C5BC` | `0x37C5A8/0x37C5AC/0x37C5B0/0x37C5B4` | nearest |
| `0x37C624` | `0x37C604/0x37C60C/0x37C610/0x37C614` | nearest |
| `0x37C754` | `0x37C73C/0x37C740/0x37C744/0x37C748` | linear |
| `0x37D864` | `0x37D83C/0x37D844/0x37D84C/0x37D868` | linear |
| `0x3810D8` | `0x3810D0/0x38103C/0x3810D4/0x3810DC` | linear |

At `0x3727B4`, the a2 assignment happens **in the JAL delay
slot** at `0x3727B8`. At `0x3810D8`, a3=1 is established by
`0x38103C` before the branch at `0x381040` to
`0x3810C8`. The delay slot and the taken-branch path
preserve that value. Both paths were inspected explicitly;
simple "the nearest preceding opcode" analysis would miss
them.

#### Nearest-initializer routine ownership, without inventing menu sprites

The eleven verified nearest-initializer calls are grouped into five
**containing functions**, not assigned PIX indices:

| Containing function | Nearest setter JALs | Direct callsites outside scanner |
| --- | --- | --- |
| `0x3707F0` | `0x37098C` | `0x41665C` |
| `0x370A00` | `0x370A6C/0x370B7C/0x370BE4/0x370C08` | `0x417EF8` |
| `0x372790` | `0x3727B4` | `0x34266C/0x344864` |
| `0x37C470` | `0x37C56C/0x37C5BC/0x37C624/0x37C67C` | `0x408338` |
| `0x37C7C0` | `0x37D8D0` | `0x408B28` (also `0x37C4AC` inside range) |

Each direct caller's `JAL` instruction was verified against the exact
original ELF. External calls establish that these functions are
**not exclusive to the menu range**; they do not prove their
absence from a particular menu display or rule out indirect calls.

The original initializers are **not** active-GS proofs. The recovered
logic still does not identify resource success, lifetime of attached
texture pointers, intervening setters or a specific screenshot
draw's final GS state.

The parser `arika_menu_gs_attachment.py` accepts a captured
sprite memory image through offset `+0x4B`. It reports the
native sampler fields and whether a non-null resource makes
opcode-1 submission **possible**, without fabricating a TEX1
write from an explicitly null pointer. The separate
`arika_menu_gs_attachment_elf.py` inventories the verified
literal direct-call sites using the user's **own** exact ELF:

```sh
cd arika-py_on_rs
python arika_menu_gs_attachment.py --static-menu
python arika_menu_gs_attachment.py captured_sprite.bin
python arika_menu_gs_attachment_elf.py path/to/SLES_541.61 --only-nearest
```

The first command lists only four named source-to-attachment
constructors, and the last scans the bounded shared-code region. Neither
accepts archive filenames as a substitute for captured resource
pointers.

**Validation boundary:** The test modules include synthetic
snapshots, null-resource handling, standalone JSON CLI paths and
optional exact-ELF opcode/constructor checks. Native editor
filtering is **unchanged**: the data above is not a complete
per-draw/screenshot GS capture, and substituting inferred
per-atlas switches would erase that distinction. The next
step is to correlate a captured menu sprite instance and
opcode-1 resource pointer with its runtime texture descriptor
and active GS registers.


### Runtime resource-pointer indirection and producer cache

Further exact-ELF tracing establishes that sprite `+0x44` is passed as the **resource object** into `0x2FE920`; the resource vtable `+0x4C` callback supplies opcode-1 **`+0x08`** (`0x2FE990–0x2FE9A4`). At `0x19B6B4–0x19B6BC`, the consumer dereferences that returned object's **`+0x38` texture ID** and passes it to `0x10DA20`. Therefore sprite `+0x44` cannot be matched by direct pointer equality to the opcode-1 field.

The producer's BSS cache at `0x4FD40C` (resource pointer) and `0x4FD410..0x4FD413` (four sampler bytes) suppresses redundant opcode-1 records on an exact cache hit. It is not a proof of the absence of a texture draw. `arika_menu_gs_correlation.py` now correlates **captured** command +0x08 pointers, 48-byte runtime descriptors and conditional GS register words, with sprite ownership only when the vtable callback return has been **observed**. See [Native sprite/resource/GS correlation — EU beta](#native-spriteresourcegs-correlation--eu-beta) for the evidence table, optional ELF oracle, and precise PCSX2 capture procedure. The Qt filtering preset and editor lifecycle have not been changed.

## Native sprite/resource/GS correlation — EU beta

Target: EU-beta `SLES_541.61`, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
The instruction observations below were independently checked in the
original **4,180,784-byte EU-beta** executable, not the retail EU/US ELF.

### Newly verified pointer provenance

The previous static attachment inventory established how a sprite's
`+0x44` resource pointer and `+0x48..+0x4B` sampler bytes reach the
generic producer. The important intermediate indirection is now verified:

| Native instruction(s) | Meaning |
| --- | --- |
| `0x2FD078/0x2FD07C` | Read sprite `+0x44`, skip binding when null |
| `0x2FD084..0x2FD094` | Load four individual sampler bytes and invoke `0x2FE920` |
| `0x2FE930/0x2FE934` | Save producer (`a0`) and resource object (`a1`) |
| `0x2FE990..0x2FE99C` | Call **resource-object vtable +0x4C** |
| `0x2FE9A4` | Store the callback's `v0` into opcode-1 command **+0x08** (branch-delay slot) |
| `0x19B6B4/0x19B6BC` | Load command `+0x08`, then **+0x38 of that returned object** into `a0` |
| `0x19B6B8` | Call `0x10DA20` with that texture identifier |
| `0x10DA30/0x10DA60/0x10DA84` | Preserve the original identifier through the resource check and forward it to `0x10C3E0` |
| `0x10C3E0` | Resolve the one-based 48-byte descriptor at `0x4FF8F0+(id-1)*0x30` |

**There are two different pointers.** Sprite `+0x44` contains the
resource object passed as `a1` to `0x2FE920`, while the opcode-1
command `+0x08` contains the result of **that object's vtable +0x4C
callback**. The latter is dereferenced at `+0x38` for the texture ID.
It is incorrect to compare sprite `+0x44` directly to command
`+0x08` or to use the sprite pointer as a texture-descriptor ID.

The callback's target depends on the live resource object's vtable.
Neither the callback result nor the object's lifetime can be
reconstructed from the four known initializers alone.

### Producer binding cache — exact path and addresses

`0x2FE920` checks the resource-object pointer for null at
`0x2FE938`. On a non-null pointer it reads the most recently bound
pointer at `gp-0x1F64` (`0x4FD40C`) at `0x2FE940`, then:

- If the pointer differs, emit a binding, caching new pointer and bytes.
- If the pointer matches, compare **all four** cached bytes at
  `0x4FD410..0x4FD413` against the new `a2..a5`. Mismatching
  any one byte emits another binding.
- If pointer **and all four bytes** match, branch past command creation
  to the epilogue (`0x2FEA38`). This is an **elided opcode-1**, not
  evidence that the sprite was untextured.

For emitted bindings, `0x2FE974..0x2FE98C` writes the 12-byte
opcode-1 record to the producer cursor `+0x24`, with opcode 1 at +0,
the sampler fields at +2/+4/+6/+7, and the callback return at +8.
The producer then advances its cursor by 12 and increments the
packet header's command count through the header pointer at producer
`+0x00` (`0x2FE9D8..0x2FE9F4`).

The initial cached pointer and sampler values are **runtime memory**.
Absent a capture, it is not correct to assume the first draw emits a
binding. `binding_cache_decision` therefore returns an unknown result
when a necessary cache input has not been observed. Different known
resource pointers force emission independently of the cached byte values.

### Capture-driven inspector (no proprietary data committed)

`arika_menu_gs_correlation.py` joins the existing native command
decoder and texture-register replay **only when the caller supplies
actual runtime memory**. It takes a native **intermediate command
buffer** and a contiguous low-address EE RAM snapshot covering the
resource-return object and descriptor table. Both should correspond
to the **same frame and resource-binding moment**.

Example (replace the addresses and files with actual PCSX2 observations):

```sh
cd arika-py_on_rs
python arika_menu_gs_correlation.py native_commands.bin ee_ram.bin \
  --sprite 0x00123400 \
  --observed-return 0x00123400:0x00234500
```

The `--observed-return` option is **not** a static prediction. It
must be a measured vtable +0x4C return for the listed sprite, from
the same execution. Without it, the inspector can still resolve an
opcode-1 returned pointer's `+0x38` ID to a runtime descriptor and
conditional GS register words, but **cannot name its owning sprite**.
If several sprites match, it preserves all candidates rather than
asserting unique ownership. The parser never invents such a return.

For a proposed PCSX2 trace, capture these separately:

1. At sprite draw's `0x2FD094` call (or the second established
   sprite path at `0x2FDB78`), record the sprite EE address, its
   `+0x44..+0x4B` bytes, and the current pointer/flag cache at
   `0x4FD40C..0x4FD413`. A cache hit may suppress a binding.
2. At `0x2FE998`, record the resource-object argument and the
   return from its vtable +0x4C callback. The return goes to
   opcode-1 `+0x08` via `0x2FE9A4`.
3. At `0x19B5C0` entry, record `a0`: the **intermediate command
   packet** begins there with 8-byte header, then a counted list of
   variable-size commands. This is **not** a GIF packet or PIX data.
4. At the corresponding `0x10C3E0` entry (after
   `0x10DA20` calls resource checker `0x10D7C0`), capture the
   descriptor at `0x4FF8F0+(id-1)*0x30` and globals
   `0x4FF470/0x4FF474`. A RAM snapshot taken **before** resource
   residency checks may not reflect the record used by the writer.
5. Capture actual emitted GIF/DMA packets and GS register states near
   the affected draws to validate the conditional replay. The
   inspector cannot prove successful submission, override-free GS
   state, or the final screenshot from the descriptor alone.

The inspector supports a **direct low EE address-space** RAM image;
it does not guess mappings for aliased, mirrored, or compressed RAM
representations. Invalid or absent pointers/slots/descriptors
produce explicit unresolved or rejected results, not fake TEX1
values. Unverified filter selectors likewise never emit predicted
GS words. These are **preflight/replay** values, not a measured GS
command stream.

### Validation

`test_arika_menu_gs_correlation.py` covers:

- Synthetic matching sprite, resource-callback return, descriptor slot
  and exact reconstructed `TEX0/TEX1/CLAMP` values.
- Source resource pointer distinct from opcode-1 returned pointer.
- No ownership without observed callback returns; mismatched
  sampler values and callbacks never assert a match.
- Out-of-capture pointers, invalid descriptor IDs, native writer
  rejection, and unverified filtering indices.
- All four cache byte comparisons, resource pointer changes and
  unknown prior cache.
- JSON CLI round-trip with an asset-free synthetic EE RAM image.
- Optional full-hash-verified **original ELF** opcode checks for the
  binding/cache path and consumer's `+0x38` load.

No game executable, textures, fonts, screenshots or runtime asset
captures are checked into the repository.

### Remaining evidence boundary

The resource's concrete vtable +0x4C implementation, dynamically
allocated slot lifetime, active `TEX0/TEX1/CLAMP/TEXA/TEST/ALPHA/ZBUF`
per primitive and a live GIF capture remain unknown without additional
static callsite proof and/or PCSX2 observation. Static initializer
flags remain **initial flags**, not per-atlas sampling policies.
The Qt native and diagnostic renderers are intentionally unchanged.


### Further static recovery: the 13-entry menu resource selector owner

A second instruction-backed path now precedes the sprite's initial
resource-object pointer. The known help, tile, banner and Dragon
constructors call `0x374DE0` and `0x3725E0` to select a resource.

- `0x374DE0` returns the resident manager pointer from
  `gp-0x1728 = 0x4FDC48` (return-delay `LW` at `0x374DE4`).
  `0x374DF0` lazily allocates/initializes a 12-byte manager when
  needed; the derived vtable `0x4F1880` is stored at `0x374E3C`.
- The manager's vtable `+0x0C = 0x374F10` returns **13**
  (`addiu v0,zero,0xD` in the return-delay slot `0x374F14`).
  Its `+0x10 = 0x354870` fallback returns **zero**, so the
  known concrete manager has **13 valid unsigned selector indices**
  0..12. At `0x372604`, the selector comparison is `SLTU`,
  not a signed comparison.
- In-range `0x3725E0` calls `0x2FB990` on manager `+0x04`.
  The wrapper returns its `+0x08` stored record only when bit 0
  of wrapper `+0x04` is set (`0x2FB990..0x2FB9A4`).
- The selector reader then loads that record's `+0x34` pointer
  (`0x372634`), adds `selector * 4` (`0x372638`) and returns
  the indexed 32-bit entry (`0x372640`). This is the **resource
  object pointer** subsequently stored into sprite `+0x44`.
  It is not yet the vtable `+0x4C` callback return used by opcode-1.
- An in-range table entry may be null; a wrapper may not yet be
  marked ready, so **none** of the 13 record contents can be
  reconstructed from static file bytes. The original routine
  assumes a valid initialized wrapper for the in-range dereference.

The four already-proven constructor resource selectors:
`2` (tiles/banner), `11` (Dragon item), and `4` (help panel),
all lie in this verified manager range, but this **does not
identify corresponding PIX archive indices**. The manager
records and actual pointer table live in runtime EE memory.

`resolve_resource_selector_from_ram` now resolves a caller-supplied
same-frame EE RAM snapshot through this exact chain. It checks the
verified manager vtable, wrapper-ready flag, all pointer boundaries,
the count/fallback, and the indexed resource pointer. The report
adds `selector_entries` with optional direct matches to captured
sprite `+0x44` object pointers. It **does not** automatically
match those entries to opcode-1 `+0x08` because the resource's
virtual callback still intervenes.

Example:

```sh
python arika_menu_gs_correlation.py native_commands.bin ee_ram.bin \
  --resource-selector 2 --resource-selector 4 \
  --resource-selector 11 --sprite 0x00123400
```

The new tests use synthetic resident/nonresident manager,
wrapper and 13-entry table structures; an opt-in test additionally
checks the actual original-EU-beta ELF vtable words, 13-count
immediate and 18 manager-related instructions. Neither static
evidence nor synthetic tests prove any captured real resource
allocation or active GS state.

## GS per-draw register trace inspection (EU-beta SDBZ)

The repository already reconstructs native engine opcode-1 sprite
bindings and **conditional** TEX0/TEX1/CLAMP writes. Those are not a
measured GS submission, and cannot prove what PCSX2 rendered for a
specific menu sprite. The next useful artifact is an **actual ordered**
list of GS register writes and draw boundaries.

`arika_menu_gs_draw_trace.py` consumes that externally observed trace.
It does **not** capture PCSX2, read `GAME.DAT`, infer GS state from
screenshots, select a Qt per-atlas filter, or reconstruct missing writes.

### Input contract

Pass one JSON object with `format="ARIKA_GS_AD_DRAW_TRACE"`,
`version=1`, and an ordered `events` array. Events are:

- `{"kind":"write","address":"0x14","value":"0x60"}`: one
  **observed** GIF A+D register write. Both fields accept unsigned
  integers or base-prefixed numeric strings.
- `{"kind":"draw","context":1,"label":"optional note"}`: an observed
  draw boundary, with the actual GS context (1 or 2). Do **not** infer
  this from the menu item, an ELF initializer, or a texture attachment.
  The label is for human correlation only, **not** proven ownership.

All events must be in actual submission order. Record writes after
resource binding and before the relevant draw. Feed one uninterrupted
capture; the tool carries observed registers forward between draws.
A trace that starts mid-frame can omit already-live state. Such fields
remain unknown, **not** zero or hardware reset defaults. The tool
does not derive the GS context from PRIM/PRMODE; the capture must
supply it.

Asset-free synthetic example (not a real SDBZ measurement):

```json
{
  "format": "ARIKA_GS_AD_DRAW_TRACE",
  "version": 1,
  "events": [
    {"kind": "write", "address": "0x14", "value": "0x60"},
    {"kind": "write", "address": "0x3b", "value": "0x8000000000"},
    {"kind": "draw", "context": 1, "label": "synthetic draw A"},
    {"kind": "draw", "context": 2, "label": "synthetic draw B"},
    {"kind": "write", "address": "0x15", "value": "0"},
    {"kind": "draw", "context": 2, "label": "synthetic draw C"}
  ]
}
```

```sh
cd arika-py_on_rs
python arika_menu_gs_draw_trace.py trace.json > draw-states.json
python -m unittest test_arika_menu_gs_draw_trace -v
```

Draw A has observed linear TEX1_1 (`0x60`), draw B has
**unknown** TEX1_2, and draw C has observed nearest TEX1_2
(`0x00`). TEXA is a shared global register. Known per-context
registers include TEX0, TEX1, CLAMP, TEST, ALPHA and ZBUF. Their
raw values are retained and existing project decoders annotate known
fields. TEX1 minification codes 2..5 are explicitly mipmap modes and
6..7 stay reserved; a generic “bilinear” label is not assigned.

### How it relates to the other inspectors

1. Capture matching-frame EE RAM and intermediate command buffers for
   `arika_menu_gs_correlation.py`. That gives candidate opcode-1
   bindings, texture descriptors and conditional writer output.
2. Independently capture **the actual GS A+D register writes**, in
   submission order, plus reliable draw boundaries and GS context.
   Decode those observations into the format above.
3. Compare the two reports by recorded event/frame identity. A
   conditional native writer result matching a draw's TEX1/TEX0
   strengthens the case, but is **not** proof of sprite ownership.
   The link still needs a measured sprite/command callback return
   and a tracked draw submission without intervening overrides.
4. Only after such a link is validated should the Qt preview consider
   per-sprite sampling. Active TEST/ALPHA/ZBUF alone does not reproduce
   PCSX2's GS rasterization.

This milestone intentionally does **not** add a PCSX2 hook or an
automatic GIF/GS dump parser. A normal PCSX2 screenshot cannot supply
this trace. A debugger/instrumented GS event stream is needed.
**No proprietary assets, binary captures or ROM data are committed.**

See [research/NATIVE_MENU_GS.md](NATIVE_MENU_GS.md#eu-beta-texture-filtering-engine-opcode-1-binding-and-gs-tex1),
[research/NATIVE_MENU_GS.md](NATIVE_MENU_GS.md#native-spriteresourcegs-correlation--eu-beta)
and [PCSX2_COMPARISON_RENDERING.md](PCSX2_COMPARISON_RENDERING.md).
