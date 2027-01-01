# The programs of the vector unit

`0x439760` has 12 pointers, one for each family of programs, and `0x439790` how many each has: 37
in all. They fill `0x427F80` to `0x439180` without a gap. An entry has 32 bytes: where the
program is (+0), its length (+0xC), its number (+0x10), and a list of what is sent to it (+0x14).

The first two numbers of a mesh (+0x20, +0x24 of `XMOD`) are the family and the program.
`0x10C170` looks them up when a model is loaded (`0x19F620`), and nothing changes them later.

## Which are used

All 14,764 meshes of the `.mdl` and `.stg` files have one of these 15:

| Family, program | Meshes | What it draws |
| --- | --- | --- |
| 0, 0 | 559 | no light, one color; most effects |
| 0, 1 | 2 | the same, from one side only (`e03252`, `e04315`) |
| 0, 2 | 3 | the same, with a texture that moves (`e00z`, `e02303z`) |
| 0, 4 | 309 | the same, cut at the edges of the picture |
| 1, 2 | 3997 | light in flat tones, and a line around it |
| 2, 0 | 4 | skin without light (`e01240b`, `e09373`, `sgmk36`) |
| 3, 2 | 5383 | skin with light in flat tones, and a line: the fighters |
| 4, 5 | 4 | a color for each corner, cut at the edges, one side (`e26288z`) |
| 4, 6 | 470 | the same times the color of the stage, both sides |
| 4, 7 | 2405 | the same from one side: most of the stages |
| 4, 8 | 13 | as 4, 6 with a texture that moves |
| 4, 9 | 54 | as 4, 7 with a texture that moves |
| 6, 1 | 1 | skin with a color for each corner, both sides (`sgmk13`) |
| 6, 2 | 14 | the same from one side: bystanders |
| 11, 2 | 1546 | 1, 2 between two shapes: the faces |

No mesh has one of the other 22. Two inputs are sent to those alone: 14, a far and a near end as
for a fog, and 10, lights of another kind. So nothing in the game is drawn with a fog of its own.

## What is sent (`0x10B380`, sizes at `0x4397D0`)

0 and 1 begin and end it; 2, 3, 6 and 7 are the camera with and without the model; 4 and 5 the
edges of the picture; 8 the bones; 9 to 12 lights; 13 how the texture moves; 15 color and width
of the line (`0x4FF4C8`, `0x4FF4C4`); 16 the color of the stage (`0x4FF4D0`); 17 how far between
the two shapes (`0x4FF4E0`).

## Textures that move

Parts with `UV` in their name. A node keeps the offset at +0x214 and +0x218, and bit 31 of +0x1C8
says that it has one. `0x1A0CA0` puts it into the matrix at `0x463220`. These write it:

| Stage | Parts | Set up | In each frame |
| --- | --- | --- | --- |
| 1, 8, 11 | `_4UVsgmk0500`, `_8UVsgmk0501` | `0x287540`, `0x288870`, `0x29A9D0` | `0x287740`, `0x288A80`, `0x29AB60` |
| 2, 9 | `_5UVsgmk0801`, `_8AFUVsgmk0800`, `_8AFUVsgmk09` | `0x241960`, `0x259940`, `0x247C70` | `0x241BC0`, `0x259BA0`, `0x248090` |
| 3 | `_1AFUVsgmk1100` | `0x279520` | `0x2796C0` |
| 4 | `_1UVsgmk15` | `0x252850` | `0x252A80` |
| 5 | `_1UVsgmk17`, `_1AFUVsgmk18` to `21`, `_1UVansgmk19`, `_1UVbnsgmk19` | `0x26E130`, `0x270150`, `0x2A40D0` | `0x26F490`, `0x26F830`, `0x273E70`, `0x2744C0`, `0x274AF0`, `0x2750E0`, `0x2A4650` |
| 7 | `_8UVsgmk28` | table at `0x48B5C8` | `0x290950` |

Most step through a table of places; those of stages 1, 8 and 11 also flow without a stop.
Which set-up belongs to which stage was taken from the names of the parts.

## Here

- The parts that are seen from both sides (4, 6 and 4, 8) are just those with `AF` in their name,
  like leaves, grass and flags. `arika_wish_view.py` goes by that.
- Of the textures that move, the water of stage 5 (`_1UVansgmk19`, `_1UVbnsgmk19`) and, in the
  scene of the wishes, the river and the sea do. The others stand still in matches.
