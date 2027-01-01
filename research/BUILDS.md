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

## Different, and not here yet

- **The picture rate.** The final versions divide times by the rate, so that a game at
  50 Hz is as fast as one at 60. Here it always runs at 60, where nothing changes.
- **Texts.** Many were written anew: "Super Gauge" became "Ultimate Gauge", and those
  of the memory card follow other rules. The one for Japan is in Japanese.
- **The credits** name other speakers in the USA.
- **The folder of a save** is called `BESLES-54161SDBZ`, `BASLUS-21442SDBZ` and
  `BISLPS-25642SDBZ`; the beta has `BISLES-54161SDBZ`.
- The functions for card screens, the end of a match and the memory card differ in many
  places that were not read.

## The arcade disc

It has no program that can be read. Its archive opens like the others: 1113 files, with
12 fighters. Music is in `bgm/`, and effects are in `.eb3` files, whose format was not
looked at.
