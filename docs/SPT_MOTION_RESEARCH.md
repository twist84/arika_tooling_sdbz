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
