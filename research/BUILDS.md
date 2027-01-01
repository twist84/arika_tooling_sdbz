# The versions of the game

Compared: the EU beta that all other notes are about (`SLES_541.61`, built 2 May 2006),
the final versions for Japan (`SLPS_256.42`, 5 May), the USA (`SLUS_214.42`, 5 June) and
Europe (`SLES_541.61`, 10 June), and the disc of the arcade version "DB1 Ver. B" (7
November 2005). `arika/formats/builds.py` tells the first four apart by their files.

The functions of the programs were paired by their instructions without addresses, and
the tables by what stands around them.

## The same

- All numbers of the fights that were compared: blows, damage, ways of moving, the
  scripts of the computer. Of 1934 files in the beta, 1876 are the same in the version
  for Europe, 1863 in that for Japan and 1587 in that for the USA, which has other voices.

## Different, and followed here

- **Display mode (Europe).** App 5 has windows, advice and a test picture of its own
  (`0x421B80`, `0x4220B0`, `0x422720` of that version). The beta asks with four plain
  lines. The versions for the USA and Japan have no app 5.
- **No guard.** With a skill that takes the guard away, the computer does not try to
  guard any more (`0x1CA5E0`).
- **The hop** of move `0x1F7F80` may land one frame later (`0x1F850C`).
- **Music.** Two special matches (18 and 20) play `ren_lp` in Europe and the USA.
- **The map.** Some names of stages stand elsewhere in Europe and Japan.
- **Texts** (`arika/formats/final_texts.py`). All messages stand in one table (the block
  numbers of `0x3A3750`), 337 in the beta. Up to 204 the numbers are the same everywhere;
  those of the memory card after that were matched by what they say. "Super Gauge" became
  "Ultimate Gauge", "Key Config" became "Controls". Those of Japan have the numbers of the
  beta. Message 94 of the beta says it has three lines and has four; the last one is never
  shown there.
- **Saves.** The folder is called `BESLES-54161SDBZ`, `BASLUS-21442SDBZ` or
  `BISLPS-25642SDBZ`; the beta has `BISLES-54161SDBZ`. The title in `icon.sys` and where its
  second line begins differ, too. Settings and cards are packed alike. Compared with one
  real save of each final version: `icon.sys` is the same in every byte.

## Different, and not here yet

- **The picture rate.** The final versions divide times by the rate, so that a game at
  50 Hz is as fast as one at 60. Here it always runs at 60, where nothing changes.
- **The credits** name other speakers in the USA.
- Messages that the final versions use in another way, such as "Load Failed", which
  offers more information there. They read as in the beta.
- Names of fighters in Japanese, where the game does not take them from a picture.
- The functions for card screens, the end of a match and the memory card differ in many
  places that were not read.

## The arcade disc

It has no program that can be read, and its archive opens like the others: 1113 files, with
fighters 1 to 5, 9, 10, 12 and 22 to 25, and stages 0 to 9. Of 11 there are only sounds.
`arika/formats/arcade.py` gives its files the later names. **Fight** in the Game tab plays
with them; there are no menus.

- **The rules are those of the later game**, as the program is missing. Only what the files
  say is from the arcade: models, pictures, motions with their blows, stages and effects.
- **Motions.** About 70 for each fighter are not there, most of them of moves that cards
  teach. A move of the later game with more parts goes on with the last one that is there.
- **Effects** are `.eb3` files: named parts (`EMITTER`, `OBJECT`, `TEXTURE`, `LMOVE`, ...)
  instead of the packed `.ebz`. All 53 have a later one of the same name. Of the 205
  emitters in both, the life, blend and size keys are alike in at least 204, and no other
  field but the picture frames differs in more than 10. That tells what each field means.
  Each key has everything, and colors stand as alpha, red, green, blue. What is copied is
  always one square with a picture of its own.
- **The font** has 3918 letters, 96 for each of 42 rows. Row 1 has narrow kana, the rows
  after it are JIS rows 1 to 5, and the kanji begin in row 10. 1150 of the 1154 letters of
  the later font are in it, which shows the order.
- **Not here:** the scenes before and after a match were only run, not compared with
  anything; the screens of the arcade game; the second font, `acsystem.fon`.
