## Local source validation — 2027-01-02

Uploaded PR branch snapshot tested using Python 3.13. The native backend could not be built because Cargo was unavailable. Empty import placeholders for `arika.backend` and `arika.rules.c_hands` were supplied in the local harness; SPT implementation and tests were not modified. This is isolated Python scripting validation, not native integration or gameplay validation.

- `tests/test_scripts.py`: 55 tests passed.
- `tools.validate_spt_source`: PS2 `spt.zip` 77/77, arcade `SDBZ-FGCM-Extracted(2).zip` 59/59, zero failures.
- Each file passed raw, readable, symbolic entry, and experimental symbolic branch source modes, both direct and guarded compilation: 1,088 exact byte comparisons.
- Full independently sourced four-PS2-build validation remains outstanding. No game assets are included in this report.

## Actual literal modification validation

Local uploaded branch snapshot, isolated Python harness with import placeholders for `arika.backend`, `arika.rules` and `arika.rules.c_hands`. Across 77 PS2 and 59 arcade SPT files, sampled the first eligible literal per program (skipping empty or unchanged replacement strings). Float replacements were 1.25 or 2.5; strings used equal-length ASCII X bytes. Exported the binary literal editor result in readable source with symbolic entries and branches, then guarded-compiled against the original. Required exact equality with the literal editor output and inequality with the original.

- PS2: 188 float and 2 string edits passed.
- Arcade: 132 float and 2 string edits passed.
- Total: 324 successful edits, zero errors.

This is sampled same-size literal validation, not exhaustive operand coverage, structural relocation or runtime execution. All assets and edited binaries remained local/in memory.

## Variable-length string relocation corpus audit

Executed the uploaded branch's Python scripting implementation against the same 77 PS2 and 59 arcade files, with unrelated native imports stubbed as above. For each string token, independently attempted expansion to ASCII X bytes (original length + 3) and contraction to empty (skipping unchanged length), with experimental forward references enabled. Successful binary relocations were exported as readable symbolic source and guarded-compiled against the original; checked exact equality to binary relocation output, expected bytecode and bundle size deltas, and all four entry offsets.

| Corpus | Attempts | Expansion | Contraction | Safety rejection | Unexpected failure |
|---|---:|---:|---:|---:|---:|
| PS2 | 1960 | 2 | 2 | 1956 | 0 |
| Arcade | 1308 | 2 | 2 | 1304 | 0 |

All 3260 rejections reported `relocation blocked by unresolved command extra data`. No successful edit exercised a command-extra-bearing program. These are expected conservative rejections, not successful relocation tests. Next investigate unresolved command payloads (especially command 15) before relaxing restrictions. No runtime behavior was tested; all assets and modified binaries remained local.

## Command 15 payload audit

Direct local binary scan of 77 PS2 and 59 arcade SPT files, decoding program directories and token extents with little-endian struct. All 617 PS2 and 421 arcade command 15 occurrences have eight extra bytes. Exactly two payload pairs occur: `(0x08000f02, 0x0012fb00)` in 615 PS2 and 419 arcade occurrences, and `(0xcccccccc, 0xcccccccc)` in two occurrences per corpus. Both words exceed their program bytecode length in every occurrence; neither equals the following token offset. Repeated values span differing instruction positions and program lengths. This supports a fixed/opaque payload hypothesis, not ordinary program-relative offsets. The 0xCC pattern may be filler but native handler consumption has not been established. Preserve bytes and retain relocation restriction until native evidence is available. No game assets committed.
