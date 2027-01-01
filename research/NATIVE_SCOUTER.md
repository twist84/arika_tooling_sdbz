# The scouter at the start of a match

`0x3E8BC0` (the task of a match) starts it in its first state when no round was played yet, and
waits 70 frames before "Round 1" (`0x3E8E18`). Only a fighter with a card has one.

- Set up in `0x2CBF10`, moved on in `0x2CCAB0`, drawn in `0x2CCD60`. It slides in by 25.6 for 10
  frames, stays for 180 and slides out.
- The battle power has twelve digits. One more begins to roll after every 8 frames, and when all
  do, one settles in 3, from the largest down (`0x2CD460`).
- There are three: bits 2 and 3 of `+0x4C` of a card, which wishes set, bring the blue and the
  red one (`d02t1003`, `d02t1006`, `d02t1009`).
- `CBreakScouter` (`0x2CE470`): from 900,000 the green one cracks after 0.65 seconds, and from
  1,000,000 it bursts after 1.05; the blue one from 4,500,000 and 5,000,000 (`0x491460`).
  The pieces fall at 980 a second squared until 3 seconds have passed.

- The signs of the skills are those of the card screens (`0x2C7A50`), from `d02t1400` and
  `d02t1401`, in two rows of four.
- Who has one: a player with a card, and in Original and Z Survivor always the opponent, with
  the card that it brings (`0x2CC410`, `0x1CAB50`). That one is green whatever its power is, so
  that of a strong opponent bursts.

`arika/fight/scouter.py` does this. Not here: a card of the player in Z Survivor, which `c_survivor`
does not know of.

How the pieces turn and where the smoke begins was read from the code; no footage was at hand.
