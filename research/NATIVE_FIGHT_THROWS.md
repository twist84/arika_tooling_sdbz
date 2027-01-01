# Grabs and throws

`arika-rs/arika_rules/src/throws.rs` has the scripts, `arika/fight/native_fight_data.py` the
motions. `tests/fighter_oracle.py` runs the throws of the EU-beta ELF beside them,
and `tests/test_throws.py` compares both for all 18 fighters.

## Grabbing

Light and heavy together, at most a frame apart, make a grab (state 49,
`0x1DB2F0`): from standing, walking, turning, recovering, a guard, and also out
of a blow in its first frame. Not in the air, but hovering. It plays motion 225
(525 when hovering) and, if nothing is touched, ends with it.

Its hit has the flag `0x100` and reaches out in frames 9 to 13 (9 to 11 for
2, 5, 23, 24, 25, 28 and 29). It throws (state 50, `0x1DB290`) unless a blow met the grabbing one in
the same frame, or the other is in a state outside `0x4A0C80`: whoever
flinches, flies, lies, gets up or is thrown cannot be grabbed, whoever guards
or attacks can. There is no way out of a throw.

Four reactions to a hit are different (`0x4F9790`, `0x30D180`): who is dazed (10, 11),
shut in (13) or stuck on a wall (18) can be grabbed. The long arm also takes hold in 6,
12, 15 and 19 (`0x1FCA74`), and the ride of `0x20A070` in 6, 12 and 19 (`0x20A030`).

Four timers of a fighter (`+0x1844`) count frames down, but not while it stands
still after a hit: without blasts, without grabs, without being pushed apart,
without blows. Nobody can be grabbed in a crouch or a dash back or aside, 12 frames after
a jump, after getting up and after a guard, and 11 after a flinch.

Back held at the start of the grab (class virtual 224) makes it a throw to the
other side.

## Throwing

The class of a fighter has its throw (virtuals 212, 208, 216). The other one is
in state 51 and plays motions from the table of the thrower (`0x1CD8F0`), which
also scale its way by the size of the thrower. Motion 226 is on the ground, 526
above it. What a wall or the floor takes off the way of one is taken off the
other too (`0x30D650`). Nobody hits them, and the floor stops only the thrower.

In the throws of 1, 3, 10, 22, 24, 25, 26, 28 and 30 both also turn by as much
as the bone `Trans` of their motion did (`0x1D1370`). That is how 1 whirls the
other one round by its legs. The other throws leave the angle alone, even where
the motion has such turns, as that of 4.

| Fighter | Script | Damage |
| --- | --- | --- |
| 1 | swings it round, leaps back and drops it | 14, 28 on the floor |
| 2, 29 | throws it up, a blast after 43 frames | 40, by the blast |
| 3, 30 | whirls it with a long arm, a blast after 41 frames | 50, the blast |
| 4 | a kick, a somersault onto its head, a hop off | 12, 28 |
| 5, 27 | kicks it up, overtakes it, strikes it down | 4, 32 |
| 9, 11 | four strikes, each from another side, and one down | 4 x 6, 18 |
| 10 | six slaps and a last one | 6 x 4, 18 |
| 12 | three blows while the sword is in the air, then a cut | 3 x 8, 18 |
| 22 | lifts it and fires through it | 42 |
| 23 | swings it down | 49 |
| 24, 25, 28 | over the shoulder | 42, 45, 40 |
| 26 | holds it up and throws it far | 42 |

The numbers are those of the hits of motion 226, less after hits in a row (up
to 0.8), but not less for a tough fighter as with blows (`0x30E400`). The blasts
hit like others. Only 4, 5 and 27 fill their super gauge by the hits.

Whoever is let go is in one of these reactions of state 36:

| Kind | Meaning |
| --- | --- |
| 16 | flies in the motion it has, then the kind that was asked for (`0x3157F0`) |
| 27 | thrown up by the floor, by one of the rows at `0x4A0D90` (`0x315A90`) |
| 24, 22 | down with a pull of 0.5, and onto its face (`0x317810`, `0x317B70`) |

From its back it gets up out of state 60, with motion 188 instead of 183.

The blasts are records like those of other ones (`0x4A1C20` for 2, `0x4AE030`
for 3). The first aims anew in each frame; the second leaves 50 degrees upward
and does not turn. That of 22 (`0x4963A0`) stays at the arm for 20 frames and
hits nothing, as the throw already did. Blasts start where the hand was in the
last picture, which matters when 22 turns round in the same frame.

4 leaps to where the head of the other one was at frame 44, and turns over three
times on the way, like 9 before its last strike.

## The swords of 12 and 27

`arika/fight/sword.py` has it. `0x2E7710` asks for a state once the motion is at a
frame, unless it is in that state already; the state is a byte at `+0x64` of
what virtual 296 returns.

| State | Meaning |
| ---: | --- |
| 1 | on the back, below the bone `WeaponNull` |
| 2 | in the hand, below `RHand` |
| 4 | leaves the hand and rises 4.5 a frame, for 16 frames |
| 8 | waits up there |
| 16 | called: follows the hand from above for 16 frames |
| 32 | falls 4.5 a frame for 16 frames |
| 0 | caught: in the hand, until something else is asked for |

In the air it points up, turned like the fighter (`0x2E6FB0`). The throw draws it at frame 9,
throws it at 27, calls it at 53, has it by 78 and puts it back at 136; to the
other side at 9 and 27, then at 2, 32 and 44 of the next motions. The third
light blow (`0x2E9C90`) has it in the hand up to frame 47. Leaving the state
puts it back (`0x2EBAD0`, `0x2EA380`). 12 may own three swords (`0x2E6510`);
only the first is shown.

### Its streak

States `0x40` and `0x80` let a streak come and go, by a tenth a frame: in the
throw from 78 to 110, to the other side from 32 to 50 of the next motion, and in
the third light blow from 5 to 30. The game has only this one kind of trail
(`0x2EC280`); 27 has two, the second for special moves.

It keeps the last seven places of grip (1.25, 0, 1) and tip, 9 further along the
blade, and draws 21 edges of a B-spline of order 3 through them, 2/7 apart
(`0x2EC7A0`, `0x30BB70`). The picture `e12274t02` is clear at the old end; `t01`
is that of the laser sword.

### Other blows with it

Both draw it for the heavy string (`0x2E8B10`), the blows out of a dash
(`0x2EA920`, `0x2EABB0`) and the heavy one of a jump (`0x2E9750`):

| | Streak from | to | Put back |
| --- | --- | --- | --- |
| heavy string, first | 7 | 15 | 44 |
| second | 5 | 20 | 44 |
| third | 5 | 20 | 47 |
| round the opponent | | | 11 |
| out of a dash, light | at once | 15 | at the end |
| out of a dash, heavy | 1 | 15 | 44 |
| out of a jump, heavy | 2 | 15 | at the end |

27 has the first sword of his model (`MeshWeaponB`) and a streak of the color
(1, 0.5, 0.5) from `0x4A95A0`. He also strikes with it at the end of his throw
(`0x391390`), from the leap after the opponent until he falls.

## Also found

25 has the light string and the ki blast of 24. 29 has the light string of 2 and
the heavy one of 22, with motion 217.

## The camera

Each throw has a camera script in `spt/ply/plNN.spt`, started where the throw begins
and stopped where it is left (`0x1D9730`, `0x1D9800`): 2, or 4 for who is on the
right of the picture (`+0x520` flag 2), and one more for the throw to the other
side. Then the camera of the match goes on from there. The place `C` in that of
Goku is beside the camera itself, in its own axes (`0x2E0BD0`), and function `4C`
ends the trembling. The giant of Piccolo (move 137) has 6 to 12 of the same file.
Those for the special moves of 23 (6 to 11) and for a parry of move 78 of 4 (6 and 7)
are empty.

The sounds and sparks of throws are in `NATIVE_FIGHT_SOUND.md`.
