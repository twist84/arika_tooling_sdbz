# arika-rs

Rust rewrite of the **Super Dragon Ball Z** (SLES-541.61 / Arika) INFO.DAT / GAME.DAT toolkit.

## Crates

| Crate          | Purpose |
|----------------|---------|
| `arika_core`   | Formats + glTF export with embedded PNG textures |
| `arika_cli`    | `arika` CLI |
| `arika_rules`  | How things move and meet in a fight: poses, floors and walls. No files, no window, no Python |
| `arika_py`     | Makes `arika_rules` the Python module `arika.rules`; `native/build.py` builds it |
| `arika_editor` | Bevy viewport + egui; **load FMDL/PIX into the 3D scene** |

## Build

```bash
cargo build -p arika_core -p arika_cli
cargo build -p arika_editor   # needs GPU deps / larger download
```

## CLI

```bash
arika list|extract|info|rebuild …
arika model-json|model-obj|model-gltf path.mdl out […]
arika motion-json|stg-json|hit-json|hit-obj|texture-ppm|face-json …
```

`model-gltf` now embeds TIM2/XPIX textures as PNG data-URIs and wires `baseColorTexture` on materials.

## Editor

```bash
cargo run -p arika_editor
```

1. Enter FMDL (+ optional PIX) → **Load model**  
2. Or enter STG (+ MDL/PIX) → **Load stage** (places kind-2 mesh instances)  
3. Select in outliner → edit T/R/S in Properties → **Apply transform**  
4. Axis helpers draw on the selection; camera frames bounds  
5. MMB orbit · Shift+MMB pan · +/- zoom · Home reset  

`arika stage-gltf s01a.stg out.gltf` exports MDL geometry with instance list in extras.


## INFO.DAT record capacity and US disc layout

The original US SLUS_214.42 archive contains 1,930 active entries in a
98,304-byte (0x18000) INFO.DAT. Both the header and each record are 48 bytes:

```text
INFO.DAT = 48-byte header + 2,047 x 48-byte record slots
         = 98,304 bytes
active   = 1,930 entries (header count at 0x2C)
spare    = 117 record slots (5,616 bytes of encoded 0x40 padding)
```

The original US EE executable (`SLUS_214.42`) passes `file=2047` to
`ARKD_DVD.IRX` at startup (EE address `0x422354–0x422360`). The IRX
parses `file=` at module-relative `0xA810–0xA878`, saves the configured
limit, and prints `File Len : 2047`. **This value is an EE-supplied driver
configuration, not a count calculated from the INFO.DAT file length.**

At IRX `0x0410–0x043C`, the decoded header's `entry_count` is accepted
only when `entry_count < configured_file_limit`. Thus with the stock US
`file=2047`, **2,047 active entries fail** this check; 2,046 pass this
one check, but may fail elsewhere.

The driver appears to read `(file_limit * 48) >> 11` sectors
(module-relative `0x1914–0x1950`), yielding 47 sectors with `file=2047`.
Only 2,004 *complete* 48-byte records plus the header fit within those
96,256 bytes. Whether another read populates the remainder of the table
is **not yet verified**; 2,004 is a suspected earlier ceiling, not a proven
functional maximum. See `research/ARKD_DVD_LOOKUP.md` for evidence and
test strategy.

The 2,047 **physical** slots and the configured limit have distinct meanings;
neither guarantees all records are accessible. This toolkit deliberately
does **not** enforce an unverified global 2,004/2,046/2,047 cap.

The CLI `arika info INFO.DAT` now reports active entries, the number of
complete record slots, unused slots, and any non-record trailing bytes.
This is a layout calculation, **not** a loader compatibility check.

### Seedless rebuild policy

For `--version usa`, seedless CLI builds now default to a 98,304-byte
INFO.DAT with encoded `0x40` padding. This preserves the observed US
table extent even if fewer than 2,047 records are active:

```bash
arika rebuild --assets extracted --version usa \
  --out-info rebuilt/INFO.DAT --out-game rebuilt/GAME.DAT \
  --game-size 732073984
```

`--compact-info` explicitly requests a minimal INFO.DAT. `--info-size N`
overrides the default capacity and can be larger than 98,304 if testing
more than 2,047 records; an undersized capacity is rejected. These options
apply only to seedless builds. Other regions and custom codec keys retain
their existing minimal default until their loader behaviour is verified.

The original US GAME.DAT is 732,073,984 bytes. Its indexed extent is
695,373,824 bytes, leaving 35 MiB of zero-filled reserve. This remains
**optional** via `--game-size 732073984`; by default seedless GAME.DAT
uses the minimum required size. A seed-based rebuild already preserves
the seed's INFO and GAME file sizes.

### Archive lookup audit

Use the conservative preflight check before testing a rebuilt archive in PCSX2:

```bash
cargo run -p arika_cli -- audit rebuilt/INFO.DAT --game rebuilt/GAME.DAT
```

`--game` is optional; providing it also checks indexed extents against the
actual GAME.DAT file length. The archive parser rejects malformed counts,
duplicate names, unsafe paths, overlapping extents, and undersized allocations.
The audit additionally flags out-of-order initial-letter lookup buckets as
errors (nonzero exit), while reporting unsorted entries within one bucket and
non-ASCII initial letters as warnings. It does not enforce the speculative
2,004/2,046 entry ceilings or prove compatibility with ARKD_DVD.IRX. Test the
result in PCSX2 with actual asset lookups.

Run focused regression tests:

```bash
cargo test -p arika_cli archive_audit
```

### Lookup compatibility and emulator verification

The driver builds 26 initial-letter buckets from the table, then scans
48-byte entries within the selected bucket (`ARKD_DVD.IRX` module-relative
`0x04B4–0x0610`, `0x0A60–0x0C98`). **Keep filenames grouped by
lowercase a–z initial letter**; retaining the original lexicographic order
is the safest approach. Seedless rebuilding already sorts paths by name.
Appending new records without re-sorting may make them invisible.

1. Boot the original and rebuilt US discs, including `--compact-info`.
   Expect `File Len : 2047` in all cases, because the EE supplies it.
2. Add a 1,931st unique asset in sorted position, increment the header
   count, and confirm the game can perform a real file lookup.
3. Repeat at **2,004** and **2,005** active records, tracing IOP CDVD reads.
   This tests the suspected 47-sector truncation.
4. Test **2,046** and **2,047** only after investigating the read boundary;
   with unmodified `file=2047`, 2,047 should hit the overflow check.
5. Verify ISO 9660 file sizes and GAME.DAT sector extents match the rebuild.

Merely opening a generated archive with `arika info` does not demonstrate
IOP driver compatibility.

Full-size files still require game-side validation. Matching lengths alone
does not guarantee byte-identical record ordering or runtime compatibility.
The GUI/frontend is maintained in [`arika`](../arika); the standalone Rust
editor is legacy.

## Implemented

- INFO/GAME archive (extract + rebuild)
- FMDL geometry, hierarchy, skinning, materials
- FPIX/TIM2 decode + **PNG encode**
- **glTF with embedded textures**, skins, animations
- RFSM/MOT2, STG, HIT, facial ANI
- **Bevy FMDL loader** (meshes + textures + outliner)

## Still open

- Full facial morph/texture endpoints in glTF animations
- Menu reconstruction, audio
- Interactive drag gizmos / undo stack (panel Apply transform is available)
- Hierarchical STG parent transforms (kind-2 instances are placed)


How the tools are used and the formats they read: [`docs`](../docs). Notes on the disc: `research/`.

## Validation

```bash
cargo test -p arika_core --test validate_assets
```

Rebuilds the real EU-beta INFO.DAT (1934 entries) from `files.json`, checked against its original SHA-256, plus synthetic TIM2/XPIX/HIT/STG/MOT2 fixtures.

Verified:
- Full INFO encode↔decode byte-identical roundtrip (98,304 bytes)
- All 1934 entry names/sectors/sizes match `files.json`
- Used region 693,350,400 bytes (matches archive research)
- CLI `arika info` / `list` on re-encoded INFO.DAT

FMDL/PMT/real STG payloads need a GAME.DAT extract (not shipped in the tools package).
