# Every screen beside the original

The original has 47 apps (`native_app_registry_eu_beta.json`), one for each screen or
step. This list says which of them are here, and which parts of a screen are not. It was
made from the ELF: which app each function belongs to, and which pictures of `dis/` it
loads that no code here names.

## Screens that are not here

| App | What it is | Where |
| --- | --- | --- |
| 8 | the demo of the cards, at the title | `0x3E2160` |
| 9 | the demo fight, at the title | `0x3E0DF0` |
| 28 | leads to one of the results below | `0x40BAC0` |
| 29, 30 | results of a card, for one player and for two | `0x40A160`, `0x40AAA0` |
| 31 to 33 | the dragon balls among the results | `0x3EA680`, `0x3EAA70`, `0x3EA560` |
| 34, 36 | results in Z Survivor | `0x40E7A0`, `0x40F1A0` |
| 38 | results of Versus: here but for cards, see `RESULTS.md` | `0x40FF50` |
| 40 | a picture, "Congratulations!!" (`d03t1001`) | `0x3E33F0` |

## Parts that are not here

| Part | Pictures | Where |
| --- | --- | --- |
| the signs of the skills in the scouter at the start of a match, see `NATIVE_SCOUTER.md` | `d02t1400`, `d02t1401` | `0x2C7A50` |

These pictures are loaded, too, and are named nowhere here. Who draws them is open:

- `d01t0703`, `d01t0705`: a soft disc, and four sparks
- `d02t1209`: the dragon balls, with digits
- `d00t0101`, `d00t0103`: "INSERT COIN(S)", "FREE PLAY", "CHALLENGER" and others, which
  look like the arcade version

## Screens that are compared

Oracles run these beside the original, sprite by sprite in every frame: the boot, the
title, the main menu, options and ranking, the choice of fighter and stage, loading,
customize, summoning and the wishes, the memory card, and the gauges, clock and words of
a match. What each of them leaves out is at the end of its own note.
