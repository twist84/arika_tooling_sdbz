# SPT motion research

This is a snapshot of local CrossBuild research, not a confirmed gameplay specification. Executables and the SQLite database remain local. The database passed SQLite quick_check; that check does not establish semantic correctness.

## Candidate commands

- 26: is_motion_active_candidate (T/L state queries; other selectors unresolved).
- 27: start_t_motion_candidate (string plus four numeric expressions).
- 30: start_l_motion_candidate (string plus four numeric expressions).
- 28, 29, 31, 32: native wrappers identified, semantics unresolved.

## Native wrapper and first direct call

The following values were checked against the stored instruction words in spt_neighbor_target_words. The first call is not necessarily the final operation (notably command 31).

| Build | 28 wrapper → call | 29 wrapper → call | 31 wrapper → call | 32 wrapper → call |
|---|---|---|---|---|
| EU beta | 2E08D0 → 2B2210 | 2E0900 → 2B22E0 | 2E0990 → 2E0BD0 | 2E09E0 → 2B2530 |
| EU retail | 2E1C50 → 2B34D0 | 2E1C80 → 2B35A0 | 2E1D10 → 2E1F50 | 2E1D60 → 2B37F0 |
| Japan retail | 2E24D0 → 2B2DC0 | 2E2500 → 2B2E90 | 2E2590 → 2E27D0 | 2E25E0 → 2B30E0 |
| US retail | 2E1890 → 2B3190 | 2E18C0 → 2B3260 | 2E1950 → 2E1B90 | 2E19A0 → 2B34B0 |
| Arcade DB1 Ver. B | 2A2820 → 268810 | 2A2850 → 2688E0 | 2A28E0 → 2A2B20 | 2A2930 → 268B30 |

## Corpus evidence

Local spt_motion_selector_context contains 354 records for command 27, 353 for 30, and 18 for 31. These are token-proximity associations, not fully parsed arguments. Do not infer selector meanings or camera ownership solely from these counts.

## Remaining verification

Re-read secondary routines from hash-gated ELF inputs; resolve object identity and field writes, indirect transfers, argument ordering and duration units. Confirm semantics before promoting candidate labels to verified names. Relevant local tables include spt_motion_operand_scan, spt_motion_argument_words, spt_motion_selector_helper, spt_neighbor_target_words and spt_motion_selector_context.

## Independent executable recheck

All 20 stored wrapper instruction arrays matched the original hash-matched ELF bytes. PS2 wrappers load the object pointer at 0x8C; Arcade uses 0x88. The local database records 25 direct call destinations before the first return (including two for command 31 per build), with 32 instruction words per destination. SQLite quick_check returned ok.

EU retail secondary routine observations (not yet semantic names):

- 28 (0x2B34D0): stores a1 at object+0x420, f12 at +0x41C, byte 16 at +0x418; subsequent floating-point operations include constants 1.0 and 180.0.
- 29 (0x2B35A0): stores a1 at +0x438, f12 at +0x434, byte 9 at +0x430; subsequent floating-point operations include 1.0 and 180.0.
- 31 (0x2B36D0): loop of four iterations, stores returned pointers starting at +0x2E0, and stores a value at +0x2F0.
- 32 (0x2B37F0): writes f12–f15 into four indexed arrays whose pointers are at +0x2E0, +0x2E4, +0x2E8, +0x2EC; increments index +0x2F4 subject to a comparison with +0x2F0.

These are direct instruction observations, not proof of angle units, camera ownership, or full cross-build semantic equivalence. Local evidence tables: spt_neighbor_wrapper_recheck and spt_neighbor_secondary_words.

## Sequence array consumer search

A hash-matched executable PT_LOAD scan for byte, halfword, word and float loads/stores at offsets 0x2E0, 0x2E4, 0x2E8, 0x2EC, 0x2F0 and 0x2F4 recovered 517 EU retail, 515 EU beta, 579 Japan, 515 US and 935 arcade candidate instructions. These are offset matches, not proven object references. Local table: spt_sequence_field_access.

A particularly strong consumer candidate occurs at command 32's secondary target +0x98 in every build: five consecutive LW instructions using s0 as base, loading offsets 0x2EC, 0x2E0, 0x2E4, 0x2E8, 0x2F0 in that order. Start addresses: EU retail 0x2B3888, EU beta 0x2B25C8, Japan 0x2B3178, US 0x2B3548, arcade 0x268BC8. This is a reproducible structural match; the enclosing function, downstream use and camera ownership remain to be established. SQLite quick_check returned ok.

## Sequence consumer downstream trace

Re-read 128 bytes at each consumer address from the five SHA-256-matched ELF inputs. Direct JAL before return: EU beta 0x30B3D0, EU retail 0x30C830, Japan 0x30CF20, US 0x30C3C0, arcade 0x2CDF80. EU retail loads a1/a2/a3/t0/t1 from s0+0x2EC/0x2E0/0x2E4/0x2E8/0x2F0 respectively; the JAL delay slot sets a0=s0+0x2D4. After the call it stores byte 3 at s0+0x2A4, connecting this sequence consumer to the T-channel state field. This is not yet proof of camera ownership or XYZ/time ordering. Local table spt_sequence_consumer_trace retains raw words, ELF hashes and call addresses; SQLite quick_check returned ok.

## Sequence builder native layout

Read 64 words at each of the five downstream targets using SHA-256 matched ELF PT_LOAD mappings. All 58 non-address words match exactly across the five builds; the remaining six word positions contain relocated calls or global address materialization (indices 17,18,19,21,23,28, zero-based).

EU retail 0x30C830: SLTI checks t1 < 3; the normal path computes (count-1)*80 bytes for an allocation call and stores count-1 at destination+4. Input arrays a2, a3, t0 supply three float components at offsets 0/4/8 of the first vector and 0x30/34/38 of the next vector; fourth components are 1.0. Array a1 supplies floats converted with CVT.W.S and MFC1 to integer words at record offsets 0x40 and 0x44. This supports a timed vector sequence candidate, but time units and interpolation algorithm are not established. Raw 256-byte windows and hashes retained locally in spt_sequence_native_words; SQLite quick_check returned ok.

## Cubic sequence evaluator

Independent local ELF PT_LOAD reads verified the previous 256-byte builder windows and extracted 0x3BC bytes of each builder plus 0x1DC bytes of the adjacent evaluator (builder+0x3C0). Evaluator addresses: EU retail 0x30CBF0, EU beta 0x30B790, Japan 0x30D2E0, US 0x30C780, arcade 0x2CE340. All five evaluator windows have SHA-256 b60ae56209a63cab94872ec94926f16fa5dddd40de123edf1cfd64c7b890e0c6.

EU retail disassembly: 0x30CC10–0x30CC50 selects a segment using integer start/end times at +0x40/+0x44. At 0x30CCD4–0x30CD90 it computes t=(time-start)/(end-start), then weights (1-t)^3, 3(1-t)^2*t, 3(1-t)*t^2, t^3 and combines four XYZ vectors at +0x00/+0x10/+0x20/+0x30 using EE COP1 accumulator instructions. Endpoint paths at 0x30CC94 and 0x30CD94 return first/last positions. Record stride 0x50. Builder calculates interior control points using constants 2, 6, 7, 12; full control-point recurrence and time units still require verification. LLVM objdump does not decode all R5900-specific instructions; the cubic interpretation uses raw COP1 function codes as well as decoded instructions. Camera ownership and script operand order remain provisional.

Local table spt_sequence_evaluator_words retains both windows and source hashes for five builds; SQLite quick_check returned ok. No executable bytes are committed here.
