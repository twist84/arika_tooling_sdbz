# The screens after a match

What follows a match is one of the "result" apps of the EU beta. App 28
(`0x40BAC0`) loads `dis/result.pix`, darkens the picture of the match to a
half in 30 frames and leads on by the mode (`0x40BC88`):

| Mode | App | Here |
| --- | --- | --- |
| Original, one player | 29 (`0x40A160`) | `c_card_results` |
| Original, two players | 30 (`0x40AAA0`) | `c_duel_results` |
| Z Survivor | 34 (`0x40E7A0`) | `c_after_a_match_of_it`, see `NATIVE_Z_SURVIVOR.md` |
| Versus | 38 (`0x40FF50`) | `c_versus_results` |

`tests/results_oracle.py` runs the original beside `arika/screens/native_results.py` and
compares both covers, the sounds, every sprite and text of each frame, and
the answer. The darker picture is a cover of its own (`0x2C08A0`, kinds 3 and
4) that lies under what is written; the usual one lies over it all.

## Versus

* The sign of who won falls from above and the other rises 10 frames later,
  each within 10 frames, and both sway for 10 more (`0x34B9F0`).
* In frame 40 the wins of both and the number of draws are there, and from
  frame 72 a window asks: Retry, Character Select or Main Menu. Either player
  answers; Cancel means nothing (`0x35A220`).
* Wins and draws count up to 99 (`0x3EC730`, `0x3EC7C0`). They stay when other
  fighters are chosen and are gone once somebody has been in the main menu
  (`0x3F71E0`).
* Retry begins with the first round, without the scenes before a match
  (`0x3E79F0`).
* After a drawn match there are no results; the next one begins (`0x3E7814`).

The page goes up before down when both are pressed, and only lists of three
rows and more go round (`0x339C40`). The question of the pause menu shares
that code; ours went round until now.

With cards the rounds of the screen wait for each other (`0x410670`): first
the signs, the wins and the battle points of both, then the experience of
both, then up to 120 frames to read. A button hurries one's own side; who has
no card always hurries, so that two of those see the window in frame 72. The
loser's experience starts 25 frames later. `c_versus_power` (`0x38AD40`) and
`c_versus_experience` (`0x38B920`) are in `arika/screens/native_gains.py`, and
`tests/gains_oracle.py --both` compares them. The gain shows six digits at most.

## What a card gains

`arika/fight/rewards.py` follows `0x3E9B10`; `tests/rewards_oracle.py` runs it beside the
original with random cards and dice. Both cards learn, whoever wins.

* Experience: 150 for the match, more for wins in a row (alone) or wins
  against the other player, 12 each for a round won unhurt, for the first hit,
  for a round won with next to no health and for a combo of 126 hits, and a
  bit of luck. All of it counts 0.4 alone and 0.6 with two players. The
  original reads a fifth reason for which no code was found that sets it.
* Battle points: by the level of the card, more against a higher level and
  against somebody who won more or fought more. A level has a least number
  that is never fallen below.
* Dragon Balls: every opponent of the original game brings one, and the winner
  takes it. Two players keep theirs.
* Lots are drawn after a win over a *strong* third or sixth opponent. That
  gives 1.5 to 3 times the experience, 2 to 4 times the points on top, or
  1 to 3 balls.

## Original, one player

Without a card there is nothing to see: app 29 ends in its first frame. With
one, `c_card_results` shows them after a victory and also before the question
that follows a defeat, which calls it the final result.

* The battle points slide in, then the experience; the points count up in 60
  frames, and what the lot adds follows in a line of its own.
* The bar fills in 30 frames for each reason: the match, wins in a row, how
  one fought, and the lot. It goes on from nought with each rank.
* The Dragon Balls come last, those of the lot after the others. Without
  one from the opponent those of the lot are not shown (`0x3593F0`). Each also
  comes into the ring around the clock, which can still be seen (see below).
* A button hurries each step. After 180 frames the screen leaves by itself.

`tests/gains_oracle.py` plays a random match with a random card and compares each
frame. The chosen card itself changes; it is written to a memory card only
where the menus save. What two players
of the original game get is that of Versus.

No wheel turns in the original game. Only app 37 of Z Survivor makes one
(`0x354D10`).

## Original, two players

App 30 (`0x40AAA0`) comes after a fight against somebody who joined. What both got is that of
Versus, but nobody is asked anything: the winner goes on.

* The signs fall, that of who lost 10 frames later. Then the points of both slide in, and
  then a bar for each (`0x34EC60`, `0x34DAB0`). Points count first, experience after them.
* Each side says what it got below its own bar (`0x34BEC0`).
* A button hurries one's own side. It ends after 300 frames, after 30 when both press, or
  after 240 when who lost does (`0x40B800`).
* When neither has a card, the picture only gets black.

`tests/duel_results_oracle.py` runs the original beside it.

## Behind the results

The gauges of the match stay while the winner is shown and behind the results.
Only the end of the match, the question after a defeat and the last scene against Cell
take them away (`0x3E7FE0`, flag 1 at `+0x36`). The cover that makes the picture
darker lies at depth 40, the gauges lie at 12 and below, and what is written at 50.
