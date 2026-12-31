# Z Survivor

Read from the code, but not built yet: here it still ends after one match.

## The opponents (`0x3EC9E0`)

- Ten, drawn without repeats from 1, 2, 3, 4, 5, 9, 10, 12, 22, 23, 24 and 25
  (`0x4B24E8`), never the player's own fighter. The third, sixth and ninth are
  marked as stronger (`0x4B24C0`).
- After them one more from 11, 26, 27, 28, 29 and 30 (`0x4FC7D8`), also not
  one's own. `0x3E7728` decides whether it is met; that was not read further.
- The byte beside each of the ten that `0x3EC330` reads as the stage is 6.
- How skilled the computer is by opponent is in `NATIVE_FIGHT_COMPUTER.md`. The
  rating of the player begins at 0 and may reach 290 (`0x1C97F0`).

## A match

- One round. The seconds are a setting: 45, 60, 80 or 99 (`0x3E81A0`,
  `0x48ECA0`).
- An opponent brings a card made for it, by its place (`0x3E8300`, `0x4B2470`),
  as those of Original do. Skills from cards are not there yet in either.

## Between two of them

- Three results screens: `CAppFightResultSurvNorm`, `SurvBoss` and `SurvRoul`,
  a roulette, all in `0x40E000` to `0x412450`. They were not read.
- `CAppFightSurvivalNext` (app 18, `0x415B20`) loads the next opponent and
  repairs the stage (`0x415F30`).
- The question before leaving by the pause menu has words of its own
  (`0x3390AC`).

## To find out

What the roulette gives, whether health carries over, and what the card earns.
