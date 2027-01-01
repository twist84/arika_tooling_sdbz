# INFO.DAT, GAME.DAT and what is in them

`INFO.DAT` lists the files and `GAME.DAT` has them one after the other. `arika/formats/dat.py` reads, extracts
and rebuilds both. The numbers are those of the European beta, SLES_541.61, unless it says otherwise.

## Commands

Keep original backups. Run these commands where INFO.DAT and GAME.DAT are located, using the path to arika/formats/dat.py as appropriate:

```sh
python -m arika.formats.dat list INFO.DAT --game GAME.DAT
python -m arika.formats.dat extract INFO.DAT GAME.DAT extracted
python -m arika.formats.dat decode-info INFO.DAT INFO.decoded.bin
python -m arika.formats.dat encode-info INFO.decoded.bin INFO.encoded.bin
python -m arika.formats.dat repack INFO.DAT GAME.DAT rebuilt
python -m arika.formats.dat repack INFO.DAT GAME.DAT modified --replacements extracted
python -m arika.formats.dat create extracted new --version eu
```

`repack` writes a new INFO.DAT/GAME.DAT pair in the output folder. It never overwrites either input. Replacement files are matched by relative asset name; missing replacement files retain original content. Sizes and sector offsets are recalculated. The rebuilt GAME.DAT retains the original total size, so larger replacements must fit in the available space. Preserve the pair together. Do not place the decoded index in the game: the game expects the encoded form.

`create` needs no original archive: it writes every file of a folder, by name, into a new pair. `--version` is `eu-beta`, `eu`, `usa`, `jpn` or `db1`, which decides the first byte of the codec key; `--key` gives all 16 bytes. INFO.DAT of `usa` gets the length of the original, with room for more files. Such a pair has not been tried in the game.

An unmodified full extraction/repack of the supplied files was verified byte-for-byte against both originals. Modified resources still need testing in the game. The extracted disc backend also has file-size metadata; this tool retains the outer archive sizes so that metadata does not need changing.

Texture and motion inspection:

```sh
python -m arika.formats.dat split-container extracted/dis/main_menu.pix menu_chunks
python -m arika.formats.dat tim2-png menu_chunks/0000.tm2 menu.png
python -m arika.formats.dat split-container extracted/path/to/model.mdl model_chunks
python -m arika.formats.dat split-rfsm extracted/path/to/motion.pmt motion_chunks
python -m unittest discover -s tests -v
```

Use actual paths from files.csv for models and motions. `extract --pattern "*.pix"` selects assets using a glob. Output conflicts are rejected unless `--overwrite` is supplied to extraction/splitting. TIM2 previews support the sample's single-picture, single-mipmap RGBA32, indexed4 and indexed8 formats. Alpha is expanded from PS2's 0–128 range; `--linear-clut` disables the default indexed8 palette permutation. PNG previews are not a texture import pipeline.

## INFO.DAT

The hybrid Rust backend now exposes `Archive.capacity` as a dictionary with
`active_entries`, `record_capacity`, `spare_record_slots`,
`trailing_bytes`, and `info_size`. The `arika/formats/dat.py list` summary
shows active entries and spare INFO slots. Rebuild the hybrid native library
after updating; older compiled libraries do not export
`arika_archive_capacity`.

For the US SLUS_214.42 disc, 98,304 bytes allow 2,047 complete 48-byte
records after the 48-byte header; 1,930 are active and 117 are spare.
The US game ELF explicitly passes `file=2047` to `ARKD_DVD.IRX`,
which prints `File Len : 2047`; the value is **not derived from the INFO
file size**. The IRX rejects `entry_count >= 2047`, and its initial
table-sector read suggests a potentially earlier boundary around 2,004
records (not yet runtime-verified). Its filename search uses 26 initial-letter
buckets, so new records must remain grouped and sorted by filename.
See `../arika-rs/research/ARKD_DVD_LOOKUP.md` for instruction addresses,
inferences, and a PCSX2 validation plan. This API reports *physical capacity*,
not a verified maximum number of loadable assets.


All integers are little-endian. The file is 98,304 bytes, containing a 0x30-byte header, 1,934 records of 0x30 bytes, then padding. The first 16 bytes are the signature and codec key: `7F 77 77 77 2E 61 72 69 6B 61 2E 63 6F 2E 6A 70` (`\x7fwww.arika.co.jp`).

For every byte at offset i >= 16, including trailing padding:

```text
swap_nibbles(x) = ((x & 15) << 4) | (x >> 4)
decoded[i] = (~swap_nibbles(encoded[i]) - key[i & 15]) & 255
encoded[i] = swap_nibbles(~(decoded[i] + key[i & 15]) & 255)
```

The first 16 bytes remain unchanged. Byte zero varies between releases (EU beta: `7F`, EU: `11`, USA: `C2`, JPN: `60`, arcade (DB1 Ver. B): `BB`); validation checks only bytes 1–15, `www.arika.co.jp`. All 16 bytes, including byte zero, remain part of the codec key. The sizes and record counts above describe the EU beta sample. The codec is reversible obfuscation. headers/arika_info.h supplies equivalent C/C++ code and structure definitions; callers must handle little-endian conversion on other architectures.

`repack` requires a seed INFO.DAT, and `create` the version by name: the 16-byte codec key, including region-specific byte 0, exists only in INFO.DAT and is not stored in GAME.DAT, so GAME.DAT alone cannot be re-encoded. Keep an original INFO.DAT of the matching region as the seed; encode-info/repack derive the key from it.

| Header offset | Size | Meaning |
| --- | --- | --- |
| 0x00 | 16 | Signature and codec key |
| 0x10 | 28 | Seven reserved u32 values, all zero in this sample |
| 0x2C | 4 | File count, 1934 |

Records begin at 0x30:

| Record offset | Size | Meaning |
| --- | --- | --- |
| 0x00 | 32 | NUL-terminated CP932 filename |
| 0x20 | 4 | Unknown u32, all zero in this sample |
| 0x24 | 4 | Starting sector in GAME.DAT |
| 0x28 | 4 | Allocated sector count |
| 0x2C | 4 | Actual file size in bytes |

One filename contains Japanese text; use CP932 rather than ASCII. The table ends at 0x16AD0. The remaining 5,424 **encoded** bytes are 0x40. Decoding them produces nonzero repeating bytes; preserve them for exact encoding roundtrips.

Independent runtime confirmation: the complete decoded 98,304-byte buffer matches both EE RAM at 0x015CE400 and IOP RAM at 0x000BE300 in the supplied stage_stall.bin snapshot. In that snapshot ARKD_DVD is loaded at IOP 0x67800; the initialization/decoder routine begins at 0x67AC0 (module RVA 0x2C0). Nibble swaps appear at 0x67B88/0x67B8C, inversion at 0x67BBC, and key subtraction at 0x67BF4. The table pointer is stored at 0x72B04. These are revision/snapshot-specific addresses. EE lookup at 0x1C0050 walks 0x30-byte records and reads their byte sizes.

## GAME.DAT

There is no archive-wide header or compression layer. Payloads are stored directly at `sector_offset * 2048`; read `byte_size` bytes. All sample records have `sector_count = ceil(byte_size / 2048)` and contiguous extents.

The indexed region occupies 338,550 sectors / 693,350,400 bytes (0x2953B000). The full archive is 730,050,560 bytes. The final 35 MiB is zero-filled and unindexed. Padding within the final sector of an asset is often nonzero; it must be preserved for a byte-identical no-op rebuild. The repacker preserves that padding for unchanged-size assets and preserves the original tail at its absolute position.

## FPIX and FMDL containers

732 FPIX containers and 476 FMDL containers were found by signature, including backup/versioned filenames.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | char[4] | FPIX or FMDL |
| 0x04 | u32 | Total file size |
| 0x08 | u32 | Chunk count |
| 0x0C | u32 | Format value, 0x100 in sample |
| 0x10 | bytes[16] | Reserved |
| 0x20 | u32[count] | Absolute chunk offsets |

Every chunk begins with a four-byte tag and u32 size, including its header. All chunk extents were checked against the next offset/file end. FPIX contains 3,438 XPIX chunks; each has a 32-byte wrapper followed by TIM2. Of those textures, 3,431 are indexed8, six indexed4, and one RGBA32. All have TIM2 version 4, format 1, one picture and one mipmap. Indexed palettes contain RGBA32 entries. Indexed8 CSM1 palette addressing swaps index bits 3 and 4. The preview uses the conventional PS2 CLUT permutation; see ps2dev/gsKit ee/toolkit/src/gsToolkit.c for a related implementation.

FMDL tags include DMOD, DMAT, XTEX, XMON, XCUD, XMTX, DHIE and XNON. The splitter exports them intact. Geometry, hierarchy, palettes, material assignments and vertex encodings are documented in docs/MODEL_FORMAT.md and handled by arika/formats/models.py.

## RFSM / L3 motion packages

57 .pmt packages contain 1,399 raw MOT2 motions. L3 is a tag here, not evidence of compression.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | char[4] | RFSM |
| 0x04 | char[2] | L3 |
| 0x06 | u16 | Motion count |
| 0x08 | u32 | Shared block offset, 16 + count * 32 |
| 0x0C | u32 | Shared block end |

Each 32-byte directory record contains a 16-byte CP932 name, absolute motion offset, motion size, an unknown u32 (zero in sample), and a format value (0x10006 in sample).

The shared block begins with u16 motion count, u16 bone count, then three u32 absolute offsets: bone names, variable binding data, and bone flags. Bone names occupy fixed 16-byte records. There is one flag byte per bone; these are **not established parent indices**. The first MOT2 starts after the shared block, aligned to 16 bytes. MOT2 begins with its magic and total size. Inner motion tracks and the variable binding data are now decoded by arika/formats/models.py; see docs/MODEL_FORMAT.md. Keep shared.bin and motion_archive.json alongside exported motions; a MOT2 alone omits that context.

Other assets include ASE sound-effect banks, AMS music streams, ANI facial timelines, EBZ, SPT, CHT hit/collision data, HIT, STG, PAS, ICO, FFON and a CP932 text file. ANI facial timelines are documented in docs/FACES.md. docs/ACTIONS.md corrects the earlier ASE/AMS script classification and documents common native action tables and HandAni control. ASE/AMS WAV export is available through arika/formats/audio.py; see docs/AUDIO.md. SPT token decoding and the native facial slot trace are documented in docs/SCRIPT_CONTROL.md. CHT motion bindings and nested block extents are now decoded by arika/formats/cht.py; see docs/ACTIONS.md. Collision payload semantics and the other resource formats listed here remain outside this release. files.csv/files.json enumerate every asset and signature.

## Verification

tests/validation/validation.json records the original SHA-256 values, full extraction checks, container counts, and exact unmodified rebuild result. Six unit tests cover the codec, extraction/repacking including replacements, unsafe paths/extents, FPIX, RFSM and TIM2 fixtures. The C/C++ codec was also checked against the original INFO.DAT. previews/menu_0000.png is a decoded menu atlas from the uploaded game.
