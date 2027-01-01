# Rounds and what is written over a match

`arika/fight/rounds.py` judges the rounds, `arika/fight/fight_screen.py` lists the sprites
over the picture and `arika/fight/fight_overlay.py` paints them. `tests/rounds_oracle.py`
runs the code of the EU-beta ELF; `tests/test_rounds.py` compares every sprite
of the gauges and words, and when the parts of a round begin.

## A round

The task at `0x3E8A80` (begin) and `0x3E8BC0` (each frame) goes through these
steps; `0x3F5580` tells the others which part of a match it is. Health, ki and
the super gauge only change while that is 2.

| Step | What | Frames |
| --- | --- | --- |
| 3, 4 | fades in, large words; no buttons | 132 |
| 5 | the fight, until the clock or one's health is at 0 | |
| 7 | words; the marks of the winner light up after 60 | 270 |
| 8 | nothing more | 90 |
| 9 | fades out | 15 |

- `0x3E96A0` picks the words: K.O., then PERFECT if the winner lost nothing;
  DRAW if both have as much health; else TIME UP.
- Who knocked the other out may move until the last step; after TIME UP and
  DRAW nobody may.
- A knockout runs at half speed for 150 frames, for 240 after a hit with a flag
  of `0x14` (`0x1D0260`, `0x2D5220`).
- Nothing else is shown at a knockout: no explosion and no flash of its own. `0x1D0260` has the
  cry, half speed and the shake, and keeps what kind of hit it was (`0x2D5320`), but nothing
  was found that reads that.
- A draw is a won round for both (`0x3EBE80`). The round is called FINAL when
  both need one more, or when no more can follow (`0x3EC050`).
- Health and ki are full again in the next round (`0x1CB260`), the super gauge
  is kept.
- At first the options say 60 seconds and three rounds, so two to win.

## The super gauge

Up to 240, in thirds. Both get the number at `+0xE` of a hit: who hits all of
it, who is hit a quarter, who hits a guard half, at least 1 (`0x1CC220`,
`0x1D0600`). The first hit of a round adds 30 (`0x30DEE0`). Nothing uses it yet.

## On the screen

512 by 448, from three pictures and one with the face. The left half mirrors
the right one. `0x3082B0` draws, `0x308990` moves.

- Lost health stays red. It falls by 1/200 of the bar a frame when the fighter
  is in no state of being hit or guarding any more.
- Ki has three to six parts; below one a red light blinks behind the first.
- Full thirds of the super gauge pulse between once and half as visible.
- Below ten seconds the clock is red, with two more digits, cut off.
- Large digits count the hits in a row; the sum slides in afterwards, like
  the first attack.
- So does REVERSAL +10 after a special move at the last moment (`0x1E2B58`), and, when a
  skill wakes with little health, what it does: a sword and a shield with percent, blue for
  more and red for less, and GUARD with a cross for who cannot guard any more (`0x1F0600`,
  `0x306940`). Infinite Rage and three such skills together tell nothing.
- Seven Dragon Balls lie around the clock (`arika/fight/ball_ring.py`, `0x302E10`,
  `0x3E80C0`). Alone they are those of one's card, and all seven glow, in and out within
  a second. In other modes, and with two players, they are of stone. New ones come
  while the results are shown, half as large again at first, with a chime and up to ten
  stars (`0x3038B0`). `tests/ball_ring_oracle.py` runs the original beside it.
- The names stand below the gauges (`0x3E6564`, `0x308680`): that of the card, or of the
  fighter without one. That of a strong opponent is red. Each letter is 9.1 wide, or 13
  for those of two bytes, and the right name ends as far from the edge as the left one begins.
- The words are tables of places and times (`0x2CFCB0`); some shake by the
  remainder of the frame and 3.

## Somebody joins

While one plays the original game, Start of the other controller ends whatever fight there is
(`0x3EB470`, `0x3E7A20`): the words ENCOUNTED!! come in for 130 frames (`0x2D1178`) with music 27. Both
choose, and who joined picks the stage (app 10). Two players then fight a match like in Versus.
Who wins goes on: the first one where the game was (`0x3EB700`), or the other in a new game
(`0x3EB550`).

The medal below the face counts who was beaten like that in a row, up to 199 (`0x307070`). A new
game begins with 1 after such a fight, and a defeat by the computer takes it back to none
(`0x3EC490`). Two people are needed for it: `0x3EB700` counts only with a second one.

## Different here

- Who joined and won stands on the left afterwards, with the own controller. In the original
  the sides belong to the controllers.

- Half speed is every second frame, where the game moves by half as much.
- Without the scenes of `NATIVE_SCENES.md` WINNER shows over the last picture.
- When both win the last round nobody wins the match; how the game goes on
  was not traced.
- After GUARD with a cross the original forgets to make its letters smaller again, and the
  clock and the next lines stay a tenth larger until the next large number. Not here.
- MAKE A WISH IF YOU WIN! is in the picture, but the beta never shows it: all who set up the
  ring of Dragon Balls leave it out (the last value of `0x309200`).
