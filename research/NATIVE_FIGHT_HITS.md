# Hits of a match

What happens when a blow meets the opponent, in the EU-beta ELF. The blows
themselves are in `NATIVE_FIGHT_MOVEMENT.md`. `arika/formats/hits.py` reads the records,
`arika/fight/fight_body.py` places the spheres, `arika-rs/arika_rules/src/reactions.rs` plays the
reactions; `tests/fighter_oracle.py` runs the original beside them.

## Records

The `act.cht` of a fighter has for each motion and variant up to 16 hits (68
bytes, with up to 8 spheres), up to 8 sets of more spheres to be hit on (36
bytes), and up to 8 times in which some of the usual ones rest (12 bytes: which
of nine as bits, a word, first and last frame).

| Byte | Of a hit |
| --- | --- |
| 0 | kind of reaction |
| 1 | 3 breaks a guard |
| 2 | how long a guard holds still (`0x4A09A0`); 2 plays a longer action |
| 3 | damage (`0x49B834`) |
| 5 | speed and pull when flying off (`0x4A0170`) |
| 7 | push along the floor (`0x4A0690`), against a guard (`0x4A0710`) |
| 11 | how steep one flies off, in degrees |
| 12 | how the attacker stands still (`0x4A0910`), such as 6 frames, a step, 3 |
| 13 | how long the other stands still (`0x4A0960`) |
| 24 | degrees aside when flying off (16 bits) |
| 28 | flags; `0xD00` are other kinds of hits, not played yet |
| 32, 34 | first and last frame |

A sphere is a middle, a radius and a bone. Numbers 0 to 18 are the bones from
`Head` to `TailDBone`, 19 is `Ground`. The header of the file has 18 spheres in
nine groups for the body: head, chest, hips, forearms, shins, tail.

## Meeting

After both have moved (`0x2AD160`), the hit whose frames are now is tried
(`0x2ADCE0`): it meets when one of its spheres overlaps one of the opponent's
(`0x2AE460`). Radii grow with the size of the fighter. Each hit strikes once; a
later one of the same motion may strike again. That the bones are those of the
same frame is an assumption.

## Reactions

`0x1CC220` goes through the hits. A guard (state 43 while turned within 120
degrees to the attacker, or 44) keeps all damage off. Else the damage is taken
off 250, less a part for the fighter (`0x49FD70`), and from the third hit in a
row on less by 5 % for each, up to 65 %, later 80 %.

| Kind | Reaction |
| --- | --- |
| 0-5 | a flinch and a push; in the air, or without health, 6 instead |
| 6 | flies off; may be hit again |
| 7 | is blown away, spinning; cannot be hit after 12 frames |
| 10, 11 | is dazed (`0x316F20`): stays there for 120 frames, 2 less for every three presses; 6 instead when it was dazed before in the same combo, or without health |
| 12 | like 6, but like 7 the second time before one is down |
| 13 | shut in by move 88 of Buu, until it frees itself (motion 171, `0x371940`) |
| 14 | a flinch of 43 frames (`0x381600`, motion 156) |
| 17 | lands, once more up with half the speed, and slides |
| 18 | is stuck on a wall, then falls down |
| 19 | is thrown up by the floor, then 17 |
| 21 | in a ball until the floor, then 27 (`0x3155D0`) |

Then one lies (37) for at least 30 frames of floor. Guard or nothing gets up at
once (38), a direction rolls ahead, back or aside (39 to 42). With a direction,
guard or jump held while coming down, one escapes with a hop for 20 ki (79 to
82). Others hit in the meantime have no effect, except in 6, 12 and while
rolling ahead.

While the attacker stands still only its action stops; it can be hit.

A few blows (light of 5, 27 and 28, light and heavy of Goku and 12) count for
more when the last button comes just in time (`+0x1814` picks another hit), and
the held heavy blow of 22 grows with the time.

## Walls and floors

A hit with the flag `0x80000` can slam (`0x1CC9F8`), such as the blow down out of
the air (motions 206 and 506), 223 and 283. While one flies off, `0x30D8C0` asks
for a wall and `0x30DAF0`, in the first 30 frames of kinds 6 and 12, for the floor:

| | Speed | Straight on within | Then |
| --- | --- | --- | --- |
| wall | 1.3 | 60 degrees | 18 |
| floor | 4.5 | 30 degrees | 19 |

Not without health, and only once until one is down or up again. The `.stg` file
gives every wall and floor a word of flags; those with `0x20` never slam.

On a wall (`0x317D80`) one faces away from it for 120 frames after the first
motion, and can be hit. Three presses take 4 frames off and make the motion 4
times as fast for a frame. Then one drops and lies on the face. The floor
(`0x3151C0`) throws up at 85 degrees with speed and pull of launch 2.

Who flinches or guards with a wall behind stays, and the attacker is pushed away
instead (`0x318470`, `0x1DF110`), unless the hit has the flag `0x80`.

## Faces

A fighter looks hurt from a hit until it stands again (`0x1CD3B0`, `0x1DD360`) and while
somebody holds it, and angry in each special move (`0x1E29B0`, until `0x1E2D70`). Both stay
without an end. Some moves make one for a moment: the five shots to all sides and the five
lumps of Buu begin with a shout, a giant breathes in, and Krillin sticks out his
tongue while he waits to vanish (`0x1E6230`). At other times it blinks. A Super Saiyan has a head of its own (`ShapeHeadSAD`), which does not
blink and has only one other face (`0x1E62B0`, `0x1D5A50`).

`tests/face_oracle.py` runs the original beside it. Open: the faces that a few scenes ask
for.

## Where the head looks

`arika/fight/gaze.py`. The bone `HeadB` turns to the opponent, to where its `Center` is
but as high as its head (`0x1E6550`, `0x1D5C40`). No motion moves that bone.

| When | How |
| --- | --- |
| standing or walking (`0x1DD710`, `0x1E3A50`) | 0.15 of what is left in each frame |
| turning around (`0x1E3370`) | at once |
| after each of these (`0x1DD9F0`, `0x1E3740`, `0x1E3CE0`) | back to straight ahead in 0.3 seconds |
| a special move begins (`0x1E29B0`) | back in two frames |

Fighter 26 looks ahead while going around the opponent (`0x373920`). How far up, down and
aside a head goes is measured from `HeadRoot` and differs by fighter (`0x4A00F0`): 27
turns it 75 degrees aside, 12 only 40. `tests/gaze_oracle.py` runs the original beside it.

Commands of scenes could turn heads as well (`0x2E1840`), but no script in the game has
one. Here heads look straight ahead during scenes; what the original leaves of an earlier
turn when a scene begins was not looked at. Nothing was found that moves the eyes alone.

## Not played yet

What skills change. Special moves are in
`NATIVE_FIGHT_SPECIALS.md`. Sounds and sparks are in
`NATIVE_FIGHT_SOUND.md`, the homing attack is in
`NATIVE_FIGHT_HOMING.md`, ki blasts in `NATIVE_FIGHT_BLASTS.md`, grabs in
`NATIVE_FIGHT_THROWS.md`. What a match is around the hits stands in
`NATIVE_FIGHT_ROUNDS.md`.
