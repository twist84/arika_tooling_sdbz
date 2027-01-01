# Sounds and flashes of a match

`arika/fight/native_sound_data.py` has the tables, `arika/fight/fight_sound.py` plays them and
`arika/fight/fight_flashes.py` runs the effects. `tests/fighter_oracle.py` compares in every
frame what the fighters of the EU-beta ELF ask for.

## Who makes a sound

A fighter has three channels (`+0x1870`, `0x1E5A10`). A sound goes to the next of
the places of its channel and ends the one there (`0x1E5D10`).

| Asked by | File | Places | Volume |
| --- | --- | --- | --- |
| `0x1E5500` voice | `ply/pNN/pNN.ase` | 1 | 1 |
| `0x1E5780` own | the same | 3 | 0.57 |
| `0x1E57F0` common | `snd/comeff.ase` | 3 | 0.57 |

It moves to the side where the fighter is in the picture, not at all while the
camera is 60 away from what it looks at, and fully from 150 (`0x1E5B00`). Both
sides together are always as loud (`0x1BA990`).

## What is heard

- **Swings** of strings whistle (14) two frames before each of their hits
  (`0x30D020`); single blows and those of a jump when they begin. Blows out of a
  dash make 43 and a shout two frames before the hit (`0x312A40`).
- **Hits:** the number at `+0x1A` of a hit picks a sound, another against a guard
  (`0x1E5860`, `0x4C1420`). 11 has some of its own.
- **Who is hit** cries by how it was hit, one of two by chance (`0x1E5630`,
  `0x47CAA0`); off the ground only at the first hit of a row. One in six moans
  when lying down (`0x1DD360`). Without health there is one last cry.
- **Moves:** dash 7, homing attack 8, light and heavy landing on the floor 9 and 45,
  jump 10, landing 12, beginning to hover 13, grab and escape 42, flying off fast 44.
- **Later blows** of strings and throws have shouts of their own (`CUES`). Some
  fighters look theirs up in a list (`0x2D66D0`, `0x2DC960`).
- A **ki blast** only has the shout. A blow that ends one makes 20, one that sends it
  back 41 (`0x2AECF0`).
- The **referee** (`snd/comvoi`, `0x2CFCB0`) says "Round" or "Final round" at frame
  10 of the words, the number at 40 and "Fight" at 90.

## Music

Each stage names an entry of the table at `0x49A660` (virtual `0x70`; the first for
stages with two). 1 against 2 have `sqm/ren`, 5 against 22 `sqm/shou`
(`0x23A750`). The winner's words bring `sqm/shouri`.

## Flashes and dust

`0x389B10` starts an effect of the list at `0x48F360` (`eff/e00`, with the models of
`e00z`), `0x2B8A80` the one or two that the table at `0x4C85B0` has for the number
at `+0xA` of a hit, 50 further on against a guard. They get 1 to 1.5 times larger by
chance. Words such as "WHUP" are part of them. The place of a hit is where the
two spheres meet on the skin of the body; the original takes it from its library for
collisions, which was not compared.

| Effect | When |
| --- | --- |
| 1, 2 | against a wall, thrown up by the floor |
| 18 | beginning to hover |
| 22 | along with a homing attack (`0x1E12D0`) |
| 24, 25 | landing on the floor, and hard; then dust every five frames |
| 26 | a dash on the ground |
| 28 | high leaps |

## Effect files

A new copy is turned by the shape (`0x4CCB90`) about up to three axes; the last one
draws its lot first. Besides its own way (curve 0) and turn (2), all of it may
drift (1) and swing around a point (3). Curve 5 picks a part of the picture; there
the game divides by the rows where it should by the columns. `+8` is how it is mixed
in, 3 at `+0xC` lets nearer things hide it. The name of the model has the number
of the emitter.

## Not played yet

Effects of single fighters (`eff/e09` and others), auras, stages that sound and
break, the shaking camera, and the console's reverberation.
