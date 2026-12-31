# What a card changes in a fight

`arika_skills.py` does this for a fighter, `arika_native_preset_data.py` has the cards
of the opponents. `test_arika_skills.py` compares the numbers with the original.

A card has six sets of skills (`arika_native_skill_data.py`). Raised stats
(`0x1EDFB0`), its own system skills (`0x1EDE90`) and inherited ones (`0x1EDF20`) are
here, and so are the moves for everybody (`0x1EDE00`). Moves of its own (`0x1EDD70`)
and swords (`0x1EE040`) are not yet.

## Raised stats (`0x1CE368`)

| Stat | What it adds |
| --- | --- |
| Attack, defence | 15 percent, 10 percent |
| Recovery of the action gauge | 10 percent |
| Action gauge | one block |
| Super gauge | one level (80) before the first round |
| Super gauge by attacks | 25 percent more |
| Super gauge by being hit | 40 percent of the reward, beside the usual 25 |
| Speed on the ground, in the air | 10 percent |
| Weight, impact | one more for oneself, one less for the opponent (`0x30DFC0`) |

Attack is at most 1.75 times the damage; defence never makes it more than 1.3 times.

## System skills (`0x1F1640`)

| Skill | What it does |
| --- | --- |
| Wall smash | every blow that hits may throw into walls (`0x1CC9E8`) |
| Super cancel | once a special move touches, another super may follow; each one hurts less: 95, 85, 75 percent (`0x1F1160`) |
| Guard cancel | a special move within 5 frames after a guarded blow, for 80 of the super gauge (`0x1F1220`) |
| Senzu bean | one time in a match: gets up again, then 1 of the super gauge heals 2 (`0x1F3DA0`) |
| Shield sprint | blasts do not stop a homing attack (`0x1E0550`) |
| Switch guard | bats a blast back right out of a guard (`0x1E4A60`) |
| Armor strike | nothing stops an attack out of a dash (`0x3127E0`) |
| Energy drain | 7, 6, 5 … of the super gauge for each blast in a row (`0x4C13B0`) |
| Dragon heart, frenzy, rage, vitality, soul | as the stats of recovery, both kinds of super gauge, the block and the level |

Four skills wait for less than 35 percent of the health, and begin when the fighter
stands, falls or recovers (`0x1F0580`). They last until the end of the round:

| Skill | Attack | Defence | Recovery | Super gauge |
| --- | --- | --- | --- | --- |
| Omega charge, without a guard | 40 | 30 | 50 | |
| Assault style | 25 | -20 | | |
| Infinite rage | | | | 50 and 50 |
| Enhanced force | 10 | 10 | 10 | |

## Own moves (`0x1EDD70`)

Each fighter can learn two to six more, with commands like those that it has. Many
are the same for two or three fighters. The supers among them take the whole super
gauge when their rank is 460 or 470, and 80 when it is 260 or 270.

There are the six that others have without a card, and all of Goku:

- Blast Flurry Fist (`0x229040`).
- Instant Transmission (`0x21AA90`, also Cell): to a place above, below, near or far
  before the opponent, by the command.
- Kiai Blast (`0x20FD70`): a gust that is there at once, in four balls (`0x3A89F0`).
- Guided Kamehameha (`0x210270`): light and heavy are the left and the right hand,
  each with one wave. It waits where it is while the button is held, at least 45
  frames, and then goes straight to where the opponent is (`0x3C0680`).
- Spirit Bomb (`0x221350`, its ball `0x3CBD90`): from 15 to 100 while the button is
  held, 0.225 a frame, twice that in the super form and 1.05 times that in the air.
  It then flies at the opponent (`0x3CC3A0`), and up and down steer it until the
  move ends. One hit for each 3 of it. A fighter who is hit, or dashes away, leaves
  the ball where it is (`0x3CC470`): it shrinks by 0.15 a frame, and starts with less
  than all of it after a hit. The computer holds it for 180 frames.

And those of Vegeta:

- Final Flash (`0x228330`): a ray every 8 frames, sooner by one for each press; up and
  down turn the fighter.
- Endive (`0x222220`, also Cell and 29): three dashes, each 30 frames, where the pad
  says. With a button held the directions are on the ground, else also up and down.
  In the last one more presses make more blows.
- Big Bang Attack (`0x2108E0`): bursts wherever it ends (`0x3C0C60`).
- Stalk Energy (`0x210F20`): a light one gets up to three times as fast, a heavy one
  half as fast (`0x3C1170`). Krillin has one with other numbers, the Homing Blast.

And those of Piccolo:

- The ball that is called back (kind 69, `0x213180`, also King Piccolo): it follows
  the opponent all the time and gets slower. The same move again turns it to where
  the opponent is then, 14 degrees a frame and for 20 frames at most, and gives it
  its speed and life again (`0x3C1FB0`); that of King Piccolo gets 1.4 times as
  fast. There is one at a time, and it cannot be called while it still turns.
- Kind 70 (`0x2139B0`): a straight shot from the head, which dazes (hit kind 11).
- Kind 137 (`0x223560`, also King Piccolo): flies at the opponent for up to 60
  frames (`0x223BF0`). A blow that is not blocked takes hold (`0x223920`). Then he
  punches for 85 frames (`0x223EA0`); each press makes the punches faster by 0.15,
  up to 4.2 times. Below 3 he grows to twice his size and throws (`0x224390`),
  below 4.2 to 2.5 times and breathes once (`0x2248B0`), and else to 3 times and
  breathes three times (`0x224E20`). The computer presses by how well its opponent
  has played.

And two of Krillin, besides the Homing Blast:

- Solar Flare (kind 141, `0x226C70`, also Cell): a blow of the light, by the spheres
  of the motion, which dazes (hit kind 10). The light that it throws on the stage (`0x2F2F50`) is not there.
- Kind 78 (`0x215960`): waits for a blow for 39 frames, like a parry. After one he is
  not to be seen for 9 frames, and then falls on the opponent from 35 above, at 7 a
  frame. If that hits, he jumps off again. With real motions it was never seen to
  hit: the two are pushed apart (`0x2AC440`, closer than 15 in height) one frame
  before his knees are low enough. The places agree with the original in each frame,
  so either that is how it is, or something keeps them from being pushed there.

And two of Gohan:

- Kind 19 (`0x1FFFE0`, also 27): a ball that is charged while the button is held; for
  each 105 frames it is once more as fast (`0x3BB180`). It goes off where it ends,
  or when light or heavy is pressed (`0x3BB4A0`), and that hurts as well. Which
  model the game shows then was not found; it looks like another explosion.
- Kind 72 (`0x214870`): six balls, eight in the super form, from both sides in turn.
  Each flies in a bow (`0x3C3F90`) to where the opponent was when the move began.
  Ahead or back held makes the next one 1.4 or 0.6 times as fast.

Three take the opponent with their hands and have cameras of their own, scripts 6 to 9
of `spt/ply/plNN.spt`:

- Kind 68 of 9 (`0x211A20`, `0x212D30`): the opponent is caught in a ball and goes up
  with him; up and down held turn both, 3 degrees in a frame (`0x2125E0`). Then it is
  thrown down in the ball, reaction 21 (`0x3155D0`), until the floor.
  Not here: out of another move (flag `0x4000000`, `0x1FA440`) he keeps his speed.
- Kind 143 of 12 (`0x227190`, `0x227BC0`): throws the opponent up, and a column
  (`0x3AEB30`) goes off 70 above his feet. It hits from there with a radius of 30.
- Kind 83 of 22 (`0x217A80`, `0x218B00`): up, after it, and down. Who enters up, down
  and both buttons (`0x481B10`) until the last blow hits harder. Then a third of the
  speed for 30 frames (`0x2D5220`).

Two winds of 10, which her own move 23 sees while it flies:

- Kind 73 (`0x215150`, shot `0x3C4450`): one that comes to stand, 0.07 slower in each
  frame. The one of move 23 waits 10 frames and flies into it (`0x3BCAF0`); then the
  standing one is 0.2 larger and hits once more, up to three times (`0x3C4B40`).
- Kind 74 (`0x215590`): she waves, and four frames later (`0x3BC950`) that of move 23 is
  a tall one, 85 high (`0x3C6890`).

Two of 11:

- Kind 79 (`0x22B2A0`, shot `0x3D4480`): after 30 or 42 frames, or when light or heavy
  is pressed, it splits into four (`0x3D53E0`). They begin 45 degrees up, down, left
  and right, and are straight again after 30 frames (`0x3D6550`).
- Kind 80 (`0x22B6B0`, shot `0x3D4230`): bursts wherever it ends, like the bomb.

Three supers for 80 of the gauge:

- Kind 142 of 11 (`0x22C030`, shot `0x3D47A0`): five mines, 25 degrees apart. They
  fall, lie for 240 frames, blink for 40 and go off (`0x3D5D10`), or at a touch. The
  burst hurts for 35 frames, 5, 15 and 25 above the mine in turn (`0x3D77D0`).
- Kind 146 of 24, 25 and 28 (`0x228C60`): blows out of the motion alone. Not here: out
  of another move (flag `0x800000`, `0x1FA450`) the speed is kept.
- Kind 152 of 29 (`0x232310`, shot `0x3DD910`): grows for ten frames to 50 long.

Two of 23 for 80 of the gauge; the one ends the other, and none begins again before
it is over:

- Kind 148 (`0x2294C0`): 1 + 3 times as fast on foot for 600 frames (`0x2F00E0`).
- Kind 149 (`0x2298B0`): for 480 frames blows hurt but do not move him (`0x2F0260`).

More of them:

- Kind 144 of 22 (`0x227ED0`): takes all of the gauge and begins only while he is hit
  (`0x2281F0`), but not when flag `0x40` is set (`0x1F5440`), as when thrown or dazed.
- Kind 88 of 26 (`0x22FAA0`, shot `0x3DB590`): whom it hits is shut in, reaction 13
  (`0x371940`), for 180 frames; each press takes 4 off the 102 that set him free.
- Kind 87 of 26 (`0x22F320`): is gone for two frames, and falls from 30 above.
- Kind 85 of 24, 25 and 28 (`0x219E20`): in frames 8 to 17 of its motion a dash, a
  jump or a walk breaks it off (`0x21A7D0`).
- Kind 150 of 23 (`0x229D00`, `0x229F50`): up with the other one, 45 degrees round in
  each frame and down. That slam makes no sound of its own.
- Kind 81 of 12 (`0x216420`, shot `0x3C82E0`): charged for up to 64 frames, which makes
  the burst larger (`0x3A98C0`); up or down held turn it by 30 degrees.
- Kind 153 of 27 (`0x2371F0`, `0x237310`): spins for 116 frames with a blow in each 9;
  the held direction, seen from the way to the opponent, leads him (`0x237930`).
- Kind 139 of 10 (`0x225C70`, `0x225F10`): turns the staff for 30 frames, and up to
  five times more. No press in one ends it, up to 3 let it sink and 4 to 6 keep it as it
  is; with more she rises, and is led from then on (`0x226960`).
- Kind 136 of 9 (`0x222CC0`, shot `0x3CEA70`): a whip of five pieces on the right hand,
  as wide and long as it was charged, for up to 60 frames. The outer three pieces have
  another hit than the inner two (`0x4FC778`). At the hand a glow beats until then (`0x32AF70`).
- Kind 38 of 12 and 27 (`0x204A10`, `0x204C70`): a cut that leaps; a button around frame
  24 (heavy 30) makes it a dive, 60 degrees steep with light and 35 with heavy, rolling
  for 44 frames with up to two more hits. Flag `0x100000` ends it too; what sets that is
  not known. (`0x3CE740` runs the streak of the sword.)
- Kind 151 of 26 (`0x2302D0`, shot `0x3D8B40`): six walls around the opponent and a floor
  (`ply/exthit.hit`), from 35 frames on until 600. Their marks let the owner through
  (`0x3D94D0`, `0x2FFBB0`) and all shots. A hit or throw of the owner ends it (`0x3D9220`),
  and there is one at a time, also with two of 26 (`0x230680`).
  Its light has three parts: it comes, goes on until the end (`0x3D8F60`), and goes.

What bears blows is a list of six (`0x1F0B70`): kinds of hits, 1 for shots and 2 for
the rest, and how many, or -1. Each one shakes the picture (`0x1F0D80`) and is counted
(`0x1F0E30`); that of cards is over after one. Move 56 of 30 has it until its hit ends.
The line around the fighter shows it: blue against one kind, red against both
(`0x47C4E0`), and the body lights up in blue or red when it takes one (`0x47C500`).

Body and line have seven slots each for their colours (`0x1F1970`, `0x1F19A0`): how many
frames a colour comes, stays and goes. The first slot in use counts (`0x1F1DE0`).
Slot 4 is for moves: charged discs, the drill and the lunge of 85 turn red, whoever is
in the ball of 68 purple. Slot 6 gilds body and line of a Super Saiyan (`0x2DE7D0`).
The line is black else, and 0.025 to 0.2 wide by the distance to the camera (`0x2F4070`).
How the microcode makes it was not read; `arika_outline.py` draws the model once more, a
little larger and from inside.

While 143 and 83 go on, the camera of the match keeps its direction (`0x3C8` flag 1,
`0x2B3B00`). A hit with the flag `0x1000000` that comes before the hands is no blow.

## Moves for everybody (`0x49F720`)

A card can teach 20 moves to any fighter. 17 of them are special moves that another
fighter has without a card, and run the same code. They need light and heavy
together and are always heavy. By their rank (105 to 130) they are asked before the
own special moves and after the supers. The three others:

- Counter Break is the parry of Vegeta with motions for everybody (328).
- Wolf's Fang Fist (`0x233CA0`): five blows. The next button, three times light and
  then heavy, has to come between two frames; pressed too early nothing follows.
- Flame Pillar (`0x233860`): fire 50 or 80 ahead, by the direction. It hits at three
  heights in turn for 35 frames (`0x3DF620`). Its model is that of a move of the
  cyborg (`e11379`).

Each fighter has its own shouts for them (`0x47CBC0`). The command list of the pause
menu shows them before the supers (`0x33C6D0`).

## The opponents (`0x3E8300`)

In the original game and in Z Survivor each opponent has a card, one of 13 for every
fighter (`0x475450`), by its place on the way (`0x4B2470`). A stronger one draws the
card from four others.

## Open

- The other own moves of cards.
- What the computer does to make use of a skill.
- The words beside the gauge when a skill begins.
- The place in the hand of the senzu bean, and the sounds of Krillin with it.
