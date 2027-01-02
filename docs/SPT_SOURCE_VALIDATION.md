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
