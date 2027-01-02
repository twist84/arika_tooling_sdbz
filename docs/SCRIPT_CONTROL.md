# Script commands, facial groups, and native event bindings

`arika/formats/scripts.py` decodes the SPT bundle directory and token payloads, retains the original byte representation, and can rebuild an unchanged bundle byte-for-byte. Example:

```sh
python -m arika.formats.scripts json ../dat_research/assets/spt/fgt/win04.spt examples/win04.json
python -m arika.formats.scripts registry ../upload/SLES_541.61 examples/script_commands.json
python -m arika.formats.scripts import-json original.spt edited.json rebuilt.spt
```

Ordinary rebuilding preserves program sizes and entry points. Experimental literal relocation is a separate validated operation described below; neither operation validates runtime command semantics. The 77 supplied SPT files contain 200 programs and 41,886 tokens; all were parsed and rebuilt byte-for-byte. No script calls the confirmed face/form commands 68 or 69, so gameplay action timing is not encoded in these SPT files.


## Cross-build format validation

The existing CrossBuild-20 asset manifest was reused to read script extents
from the five already-extracted GAME.DAT archives. All 367 entries matched
their manifest SHA-256 and passed parse/rebuild byte equality. No script
binaries or decoded script bodies are committed.

| Build | SPT files | Programs | Tokens | Observed command IDs |
| --- | ---: | ---: | ---: | ---: |
| Arcade DB1 Ver. B | 59 | 141 | 24,836 | 48 |
| European beta | 77 | 200 | 41,886 | 52 |
| European retail | 77 | 200 | 41,886 | 52 |
| Japanese retail | 77 | 200 | 41,886 | 52 |
| US retail | 77 | 200 | 41,886 | 52 |

There are 118 distinct script hashes across 77 paths. The three PS2 retail
script sets are byte-identical. Beta differs from retail in one file, with
two changed float tokens. Arcade shares 59 paths with PS2; five are identical,
54 differ (including two differing only in the unparsed trailer), and 18
PS2 paths are absent from Arcade. There are 53 observed numeric command IDs
across the corpus; IDs 68 and 69 do not occur. Only IDs 12–15 have nonempty
command extras (eight bytes each); variable types 0–2 are observed. Compound
symbol values 0x213D, 0x3C3D, 0x3D3D and 0x3E3D now display their ASCII
spellings, without asserting operator precedence or execution semantics.

The heuristic pseudo-C++ display uses `real_<index>` for variable tag 0,
`string_<index>` for tag 1, and `type2_<index>` for tag 2 (its native type is
unresolved). These spellings reflect observed declaration-token pairs.
Unknown tags retain `var_<tag>_<index>`. Variables promoted to fields in a
reconstructed lifecycle struct gain an additional `m_` prefix; flat views
do not claim member scope. This does not change bytecode, editable SPT1,
or offset mappings.

The old provisional 111-registration name table used file offsets where
virtual addresses were required. The packaged inspector registry now matches
the existing 77-entry example generated from the SHA-256-gated beta ELF;
the legacy ELF constructor tool also delegates registration discovery to that
scan. Constructor addresses and the two confirmed behavior descriptions are
reference-ELF evidence only, not proof of meanings in Arcade or retail.
Unknown names stay unknown; pseudocode uses numeric IDs by default.
Execution semantics and general control-flow relocation remain unresolved. Supported build registries and restricted literal relocation are described below.


### Executable selection and argument evidence

The existing cross-build executable hashes and registration scan now support
the four PS2 builds (EU beta, EU retail, Japan, US) via the same registry CLI.
The complete 3,984-byte registration range matches after masking only JAL
targets; each build has 77 distinct constructor calls in the same order.
Two EU retail constructor addresses differ from the otherwise uniform
registration relocation, so each registry is read from its own ELF.

In the editor, **Load matching ELF or arcade ROM ZIP** selects a supported
executable by SHA-256. The inspector records which registry was used, but
does not infer a script's originating build from its bytes. Arcade native
registry support is described below. The two beta behavior labels are not transferred as verified retail behavior.
Reference names may appear as explicitly provisional numeric-ID hints.

Argument evidence now records per-command syntactic spans and token kinds,
including nested expressions, variable type tags, literal kinds, bare
commands and malformed groups. All 367 scripts preserve the previous
argument-count results. Across 53 observed IDs, 12 occur only as bare
commands and 41 have parenthesized arguments. All 32,547 command occurrences
were classified without unclosed or mismatched argument lists. One observed
ID has two distinct syntactic arities. These are token-level observations,
not proof of native parameter types, runtime behavior or control flow.


### Native method table evidence

```sh
python -m arika.formats.scripts handlers path/to/executable handlers.json
```

For the four hash-verified PS2 executables, the registered constructors
all initialize a method-table pointer with the same instruction pattern.
Each build has 77 distinct tables. Four populated pointer slots show the
same sharing pattern across builds: 3, 15, 77 and 77 distinct targets.
The third populated slot (+0x10) agrees with both previously confirmed
beta handlers. Other entries are exposed as candidate handlers, not
confirmed behavior names.

The existing cross-build address map identifies a parser helper whose
reference code checks symbol-token type and requested value. Static
inspection reports direct transfers to that helper with a literal symbol
in the delay slot, only in the initial linear region of the candidate
handler. Each PS2 build has the same sequence of 170 such checks across
56 registered IDs (34 of the 52 IDs observed in PS2 scripts).
This is partial syntax evidence: the scan stops at conditional branches,
indirect transfers and returns, and does not infer native argument types,
complete grammar, runtime behavior or execution order.

Loading a matching PS2 ELF in the editor now includes this method and
symbol-check evidence. No ELF bytes or executable instruction listings are
exported by this analysis. The packaged beta fallback has no method-table
data until an ELF is supplied. Arcade helper anchors are independently checked below.


### Native operand-reader evidence

Five operand helper anchors from the existing cross-build address map were
checked against the four PS2 ELFs. Their selected instruction windows match
after masking only relocated direct jump/call targets. The evidence labels
describe the output path, not a recovered source-level parameter declaration:

| Helper evidence | Direct transfers per build |
| --- | ---: |
| Float expression output | 79 |
| Alternate float output (acceptance rules unresolved) | 3 |
| String or reference output | 29 |
| Command or variable reference | 6 |
| Byte comparison expression output | 10 |

The same ordered sequence of 127 direct operand-helper transfers occurs
across 52 registered IDs in each build, including 31 of the 52 PS2 script IDs.
The initial-linear-region scan deliberately excludes branches and indirect
calls, so an empty result does not mean a command has no arguments.
The inspector includes these helper references when a supported ELF is
loaded, separately from the argument token spans. The reader output kind
does not alone establish the accepted operand types or the native command
signature, and no command behavior names have been inferred from the calls.


### Arcade executable discovery and registry support

CrossBuild-24 independently revalidated the source disc and asset inventory
but still recorded Arcade as data-only. A subsequently supplied arcade ROM
ZIP contains a structurally valid MIPS ELF with exact null-terminated
path references for 54 of the 59 indexed Arcade scripts.
The exact ROM member and embedded ELF are independently SHA-256 gated.
The source can be read locally without extracting any files to disk:

```sh
python -m arika.formats.scripts registry path/to/superdbz.zip arcade_registry.json
python -m arika.formats.scripts handlers path/to/superdbz.zip arcade_handlers.json
```

The Arcade registration block has six separately initialized members
followed by 75 distinct indexed command constructors. The 75 command
method tables share the validated pointer layout, and all 48 IDs observed
in the 59 Arcade scripts have a candidate in this registry. The registry
does not assign PS2 behavior names to Arcade by numeric ID; the separately
verified Arcade helper anchors are described below. The editor accepts a supported standalone ELF
or the local arcade ROM ZIP. Only tooling and derived metadata are included
in this repository; no ROM or executable bytes are committed.


### Arcade and PS2 helper comparison

CrossBuild-25 independently identifies the same bounded Arcade ELF
candidate. Its asset inventory and PS2 address map are unchanged from
R24. Separate inspection of the Arcade executable located the symbol
check and five operand-reader helper anchors. Selected instruction
windows for those six helpers match the beta windows when relocated
direct call/jump targets are masked, as do two supporting expression
helper windows. This validates the local helper labels, not gameplay
behavior or runtime boot identity.

```sh
python -m arika.formats.scripts compare-handlers path/to/superdbz.zip path/to/ps2-elf comparison.json
```

The same comparison result holds against each of the four PS2 builds:

| Numeric ID comparison | Count |
| --- | ---: |
| Matching nonempty ordered direct helper sequences | 57 |
| No observations in either bounded entry scan | 18 |
| PS2-only numeric IDs (75, 76) | 2 |
| Differing observed sequences | 0 |

Arcade has 166 detected literal symbol checks and 125 direct operand
transfers; PS2 has 170 and 127 respectively. Across the supplied scripts,
47 command IDs are observed in both platforms, one only in Arcade and
five only in PS2. An ID absent from a script corpus is not necessarily
absent from the registry. All comparisons are by numeric ID, output kind,
symbol value and direct transfer order; absent evidence is not a match
and identical evidence is not proof of command or behavior equivalence.
The Arcade boot path and full native types remain unresolved.

## Native facial slots

The player asset loader at `0x1E8B98` resolves three indexed program pointers from the character ANI resource and stores them at loader offsets `0x5C`, `0x60`, and `0x64`. The player binding function at `0x1EB150` copies these to `player+0x7E4`, `player+0x7F0`, and `player+0x7FC`. Native voice event handlers pair them with voice handles as follows:

| ANI group slot | Player facial handle | Voice handle | Native action slot selected |
| --- | --- | --- | --- |
| 0 | `player+0x7E4` | `player+0x7E0` | action slot 55 |
| 1 | `player+0x7F0` | `player+0x7EC` | action slots 232 or 233, based on player state |
| 2 | `player+0x7FC` | `player+0x7F8` | action slot 235 |

The handlers wait for voice readiness before starting the facial program. The wait is state-driven, not a fixed delay recovered from the asset. The wrapper at `0x1F5810` queries audio channel 15 and discards any apparent incoming context argument; it accepts channel states 0/1. Native script commands 68 and 69 call the face/form and character-face-program paths, but neither is used in the supplied SPT files. The form driver calls the form setter at `0x1E62B0`, which switches both face and hair mesh tables. This release indexes the actual character ANI groups and their program events, but does not assign those event programs to every gameplay action or infer elapsed-time delays.

The face starts are at `0x1ECBC0`, `0x1EC2C8`, and `0x1EC6B0`. For slot 1, the action slot is selected between 232 and 233 from the player's state. Slot 0 uses action slot 55; slot 2 uses 235. Those records then resolve through CHT; Goku logical motion 55 selects m01056m0 rather than a name inferred from 055. Each is started only after the channel-15 readiness gate passes. These are confirmed voice-event bindings; a complete map from ordinary gameplay actions to voice-event selection and per-character ANI indices is still needed.

Generate the catalog from extracted assets:

```sh
python -m arika.formats.faces catalog ../dat_research/assets/ply face_catalog.json
```

It records program indices, event timestamps, expressions, behaviors, and counts for every character ANI group. Groups 0 through 2 are labeled by their verified native slots. Further groups remain indexed without an inferred role. The catalog is decoded game data, so it is not included in the repository.

For a coordinated body and face export when the ANI group/program is known, use `arika/formats/faces.py animate` with `--motion`, `--motion-index`, and the corresponding `--group` and `--program`. `--face-start` places the program start after export time zero. `timeline-animate` schedules several program starts while preserving the controller's random and phase state; see docs/FACES.md. Form switching is supported as a static export option (`--super-form`), while an exact gameplay form-switch timeline remains to be recovered from the native gameplay handlers.

## Fixed-size literal editing

In the script preview, choose a program and open **Edit literals...**.
Select a literal by token offset; where available, the enclosing command ID
and one-based syntactic argument position are displayed. Enter the new
value, stage it, and export a separate SPT file. Only staged changes are
exported; closing the dialog does not modify the loaded archive.

Numeric literals accept decimal float32 values or exact eight-digit raw
bit patterns prefixed with 0x. New non-finite values are rejected. Strings
must encode strictly as CP932, preserve their encoded byte length, and
contain no embedded NUL. Original unchanged bytes are retained.

JSON imports now enforce the same default restrictions. Use the serialized
payload or string_bytes_hex fields to edit JSON; display-only fields such
as text and float_bits_hex are not serialized. For expert workflows the CLI
has an explicit --allow-structural-edits flag to permit other same-extent
token changes. Program headers, entry points, offsets, token boundaries and
trailing bytes remain fixed even with that flag.

These are binary-layout safeguards, not proof of in-game validity. Fixed-size
editing performs no relocation, native parameter type inference or pseudocode compilation.

## Current editor workflow

- Select a program and use Disassembly or Command operands to inspect numeric IDs, available names, syntactic argument shapes and byte ranges (end offsets are exclusive).
- Load a supported ELF or arcade ROM ZIP to inspect build-specific native evidence. Reference names carried across numeric IDs remain provisional; native addresses are never borrowed from the reference registry.
- Edit literals lists all supported literals in the program. Edit command arguments restricts that list to the selected command occurrence's parsed argument spans, including nested literals.
- Stage each change before exporting. Export revalidates the staged set and writes a separate file; it does not replace an archive member.
- Import JSON defaults to fixed-size edits. Import relocated JSON is a separate experimental workflow.

## Experimental CP932 relocation

```sh
python -m arika.formats.scripts import-json original.spt edited.json rebuilt.spt --relocate-strings
```

Retain the original source hash, program headers, token offsets and token byte lengths in edited JSON. Modify serialized string_bytes_hex (including the terminating NUL) or float payload bits. String replacements must round-trip through strict CP932. The importer computes new offsets, sizes and entry points itself. Unsupported command extras and type-5 tokens block resizing of the affected program.

The optional --allow-forward-references flag (also an explicit GUI checkbox) permits experimental relocation of eight-byte extras on commands 12–14 only when both original targets are forward command-token boundaries. Command 15 extras are not supported for resizing. This is a structural hypothesis, not verified runtime control flow. Keep original assets and test modified scripts independently.

Command insertion/removal, arbitrary expression rewriting, pseudocode compilation and runtime equivalence are outside the supported editor workflow. Native motion simulation is not required for script editing.

## Regression checklist

Run the script unit tests and full repository CI, then independently verify unchanged corpus round trips and representative fixed-size and relocated edits. Exercise the GUI on a supported Qt installation, including registry switching, command-scoped editing, cancellation, rejected edits and separate-file export. The historical corpus counts above are not a fresh validation of the latest editor changes.
