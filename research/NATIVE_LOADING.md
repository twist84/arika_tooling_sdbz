# Loading screens and fades

`arika/boot/native_loading.py` is the screen, `arika/boot/loading_preview.py` runs it in
the editor while another thread reads the files. `tests/loading_oracle.py` runs the
code of the EU-beta ELF, and `tests/test_loading.py` compares the pictures,
their places and every frame of the letters.

## Before a match

The load function of app 14 (`0x3E68B0`) reads two pictures from `dis/d03`,
uncovers them in 15 frames, loads everything else, and covers them again in 15.

| Part | File | At | Taken from |
| --- | --- | --- | --- |
| stage | `d03t04NN`, NN the stage (`0x4B37E0`) | 0, 0 | the upper 448 lines |
| fighter | `d03t05NN`, NN the fighter (`0x4B3760`) | 0, 0 | the upper 448 lines |
| "Next Stage" | the stage's | 31, 56 | below them, 276 x 59 |
| name | the fighter's | 160, 374 | below them from 164, 348 x 40 |

In modes 1 and 3 (Original, Versus) it shows the opponent. In 2 and 4 (Z
Survivor, Training) it shows the first player and leaves "Next Stage" out
(`0x3FA580` with 1).

`0x41CE70` writes NOW LOADING: letters 12 apart from 30, at 395, that swing by 5
in 60 frames, each 10 frames ahead of the one before. Every letter is written in
grey and again in white 2 further right and down. Like other texts they are not
covered by the fade.

## Elsewhere

- App 43, the wish scene, shows stage 11 and picture 0, Shenron, without "Next
  Stage" (`0x402760`).
- Apps 16 (before a boss) and 24 (Z Survivor, the next one) show only the
  letters. The same function with 1 writes SKIP over scenes.
- `0x4B3820` has eight pictures with the game's logo (`d03t1101` and on). They
  are used when `0x3FA120` gets a 1, which no caller found here passes.

## Fades

All apps use `0x2C08A0(1|2, frames, from)`, to uncover or cover, and `0x2C0C90`
for black or white; see `NATIVE_BOOT.md`.

## In the editor

It is there for at least a second, as it may be loaded sooner than one can read
the name; a button goes on once everything is loaded. Garbage collection rests
meanwhile, as it took most of the time and stopped the letters.

## Not played yet

After it the game shows the stage (app 19, `spt/stg/stgNN00.spt`) and how both
fighters arrive (app 18, `spt/fgt/defNN.spt`).
