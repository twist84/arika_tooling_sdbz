# Z Survivor

`arika/fight/survivor.py` does this, with the numbers of
`arika/fight/native_survivor_data.py`. `tests/test_survivor.py` runs the original points,
ranks and prizes beside it. `tests/gains_oracle.py` compares the screens between two
matches in every frame, and `tests/rewards_oracle.py` what a card gets in whole runs.

## The opponents (`0x3EC9E0`)

- Nine, drawn without repeats from 1, 2, 3, 4, 5, 9, 10, 12, 22, 23, 24 and 25
  (`0x4B24E8`), never the player's own fighter. The third, sixth and ninth are
  marked as stronger (`0x4B24C0`).
- The tenth is one of 11, 26, 27, 28, 29 and 30 (`0x4FC7D8`). Only who had the best
  rank when the ninth match began, and plays with a card, meets it (`0x22D2D0`); for
  others it is over after nine. With No it is over as well.
- All matches are in stage 6. How skilled the computer is only depends on the place
  (`NATIVE_FIGHT_COMPUTER.md`), not on how one plays (`0x1C9960`).

## A match

One round. The player begins with the health and super gauge of the last one
(`0x1CB260`), and with what was won for attack and defence (`0x1CE584`). Who loses
has no other try.

## Points and rank

The game keeps a record for each player (`0x5B12D0`, 0x6C bytes). A victory adds
(`0x22D450`): 15, and 50 less the seconds that it took, less 3 for each hit, 3 and 2
for each move of two kinds. The sum stays within 0 and 499. Each hundred is a rank,
of five (`0x483D50`).

## Between two matches (app 34, `0x40E7A0`)

The last picture of the match stays and gets half as bright. Without a card that is all:
it turns black in 15 frames, and the next match comes, without a wheel. With a card
there are up to three screens over the picture:

1. After the ninth, for who may meet the last one: the question (app 35, `0x40ED40`,
   `0x35A360`). A banner flies in, shakes and goes up, a window opens below it, and the
   shadow, the heading and the words of message `0x125` follow. Only the confirm button
   answers; cancel does nothing. The heading loses its last letter in the beta, which
   shows 152 of 172 pixels of it.
2. What the card gained (app 36, `0x40F1A0`), as in the original game, and at the end of
   the run the faces of all who were beaten, with a question mark for the others.
3. The wheel (app 37), unless the run is over.

What a card gains is that of the original game (`RESULTS.md`), but an opponent brings no
dragon ball. A victory over the tenth doubles the experience and the battle points of the
whole run. A defeat by it takes them back, with the dragon balls: the card is then as it
was before the run.

## The wheel (app 37)

Each of its seven balls draws one of two or three prizes, with better chances by rank
(`0x22CC10`); before a stronger opponent as if the rank were one higher
(`0x354E30`; the place has moved on by then). It moves on every 5 to 2 frames, faster after each victory
(`0x4CBEB0`), until a button stops it or 1800 frames are over.

| Ball | Prize |
| --- | --- |
| 1 | one, two or three dragon balls for the card |
| 2, 5 | 10, 15 or 20 percent more attack, or defence, for the rest of the run |
| 3 | 25 or 60 experience for the card |
| 7 | 2000 or 10000 battle points for the card |
| 4 | a third, two thirds or all of the super gauge |
| 6 | 20, 50 or 100 percent of the health |

## At the end

Who has beaten the last one, and who does not meet it, sees the picture "Congratulations!!"
(`d03t1001`, app 40 `0x3E33F0`, which app 39 runs) with music 36 (`0x3E35CC`). Start or eight
seconds end it (`0x3E3600`), and GAME OVER follows. `c_congratulations` does this;
`tests/boot_oracle.py` runs the original beside it. Before, the credits rolled here by mistake;
those are only for the original game (app 17).

## Open

- Which moves count 3 and which 2 is a guess: here the supers count 3.
- The third line of the question in the pause menu, if there is one.
