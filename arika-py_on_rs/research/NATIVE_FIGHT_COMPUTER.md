# How the computer plays

Of the EU-beta ELF. `arika_computer.py` does it, `computer_oracle.py` runs the
original beside it, and `arika_native_computer_data.py` has the scripts.

A fighter with flag `0x20000` is played by the computer. In each frame in which
it does not stand still after a hit, `0x1CEED0` asks its brain (`+0x185C`,
`0x1CA080`) for buttons, which then count like those of a pad, but are never
turned by the camera. A special move is ordered by its number instead
(`+0xAC` of the brain, `0x1DA544`).

## Five kinds of scripts

| kind | begins | chosen by |
| --- | --- | --- |
| what to do | when no other one runs | danger, and luck |
| how to go on | steps `3` and `4` | the opponent of ten, danger, luck |
| how to get up | after state 38, by luck (`0x1C8CE0`) | luck |
| what it sees | a blow of the opponent, or a shot that is near (`0x1C8F50`) | luck |
| called | steps `9`, `10` and `11` | what calls it |

One that ends gives back to the first kind, which goes on where it was. The
kind that sees something forgets it at its end (`0x1C9340`), so it may see the
same blow again.

Danger is 0 to 3 (`0x1CA230`): less than 200, 150 or 100 of 250 health, or less
of the time than the numbers at `0x474D80` for the length of a round.

## Steps

A script is a row of 16-bit numbers: a step and what belongs to it. Whether a
step may go on depends on the state of the fighter (`0x4753A0`).

| step | what it does |
| --- | --- |
| `1` way, distance | walks so far (in tenths), or until something is in the way |
| `2` | from the beginning, with another script |
| `3`, `4` | goes on with the second kind; `4` only by luck and skill |
| `5`, `12` | the end of it; the end of a called one |
| `6` buttons | presses them as soon as it may |
| `7` move, which, buttons | orders a special move: the number is 237 more than ours |
| `8` buttons | presses them at any time |
| `9` script | calls it |
| `10` 4 distances, 4 scripts | calls the first one that is far enough |
| `11` 4 scripts | calls one of them |
| `13`, `14` | does not look at how it got up; does so again |
| `15`, `16` frames | waits; `16` by skill (`0x4634C0`) and luck |
| `17` frames | guards |
| `18` to `19` | only while a blow goes on, else it is left out |
| `20` to `21` | only when the blow met something, else it is left out |
| `24` skill, `22`, `23` | if it is as skilled, else, end |

## Skill

0 to 29. In Z Survivor it is 0, 0, 9, 5, 11, 19, 14, 24, 29 and 29 against its ten
opponents (`0x474D50`). In the original game it follows how well the player does
(`0x1C9790` to `0x1C9C20`, `c_rating`; ten points are one of skill):

| When | Points |
|---|---|
| at first, and never less or more | by difficulty (`0x474D10`, `0x474D20`) |
| each ten seconds, a combo, a special move, one as a way out | 1 |
| a grab after flying there | 2 |
| the first hit of a round, a super | 3 |
| a round is lost | -10, -20, -15 or -30 |
| a match is won | mostly 5, else 15, 10, -10 or -20 |
| each time it continues | less and less, to -40 (`0x474D30`) |

A stronger opponent has 50 more. The first round after a defeat has 20 less.

- How often it guards something that meets it (`0x1CA310`), and how often it
  gets up in another way (`0x1DD254`, `0x1F485C`). After more than one hit in a
  row it guards everything for 30 frames.
- What its hits do (`0x30DD40`) and how much less it suffers (`0x30DE50`). The
  numbers of a player are those of skill 4.

## In special moves

Where a player presses or holds on, some moves have an answer of their own for
the computer: it goes on with `5`, `21`, `49` and `50`, mostly with `55`; holds
`51` and `52` for as long as luck tells; never holds `31`; rides to one side and
shoots now and then with `11`; and strikes at the end of the arc of `84`.

## Not there yet

- What it does with moves and skills from cards; its scripts order them, but
  nothing comes of it, like for a fighter without the card.
- The opponent of the training mode, which does what its menu tells.
