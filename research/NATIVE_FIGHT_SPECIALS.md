# Special moves

`arika-rs/arika_rules/src/commands.rs` reads the commands, `arika/fight/fighter_specials.py` runs the
moves, `arika/fight/native_special_data.py` has the numbers. From the EU-beta ELF.

## Which moves a fighter has

The class of a fighter fills a list (`0x1EBA30`) from rows of 44 bytes: the
number of the move, what runs it, its rank, up to four commands and which
variant it is. In the game the number is 137 higher; the slots of the motions
are that number plus 100 on the ground and plus 400 in the air. The list is
sorted by rank (`0x1EBAE0`), highest first.

| Where from | How many |
| --- | --- |
| the fighter itself | 4 to 6 |
| its card (`0x1EDD70`) | up to 6 more |
| skills for everybody (`0x49F720`, `0x1EDE00`) | 20, with light and heavy together |

Start-up code writes some of the rows (`0x4DE470` and 16 others).

## Commands

A command is a kind, how to read it, a row of directions and the buttons that
end it (`0x2D22E0`).

| Kind | Meaning |
| --- | --- |
| 0 | directions, then a button in the frame of the last one or later |
| 1 | the same, but the button may come before the last direction |
| 3 | a circle, either way round, from any side |

- Each direction has to be exactly the one that is held. There are 9 frames
  for each, 15 when read slowly (2), and 5 more for one with `0x20`.
- The game never says that a command went wrong. The time runs out, and it
  starts over; 255 more frames may pass until it notices again.
- Also letting go of the button counts, unless `16` asks for a new press.
- `1` wants all the buttons together, `4` counts directions from the opponent
  and not from the camera, `8` also turns up and down.
- Light or heavy is kept with the command that did it (`0x2D22B0`).

Each frame the moves are asked in order (`0x1CBAA0`). The first command that is
complete and may begin wins, and the ones behind it do not see that frame.

## When one may begin

`0x22B0D0`: on the ground, or with ki left in the air; from standing, moving,
dashing, jumping, landing and hovering; after letting go of guard; and out of
a blow or a homing attack up to 10 frames after it began, once it hit
(`0x1CCDF0`). A super costs 80 of the super gauge, an ultimate 240.

Then the fighter is in state 54 (`0x1E29B0`). In the air it hovers from there
on. One that begins just when the fighter is up again, or has stopped
guarding, adds 10 to the super gauge.

## Hits of special moves

- They hurt through a guard, but 70 or 75 percent less (`0x1CCAD0`).
- With `0x8000` they throw everybody as far as the lightest.

## The moves that are there

| Number | Whose | What |
| --- | --- | --- |
| 3, 33 | Goku, Krillin | the Kamehameha; held for longer it gets longer |
| 4 | Goku | a kick on the way up; heavy goes higher and hits five times |
| 5 | Goku | ahead; light dives at the opponent, heavy hops |
| 6 | Goku | 40 health for 64 of the super gauge; never the last of it |
| 7 | Vegeta, Majin Vegeta | a shot for each press of light or heavy |
| 8, 95 | Vegeta, Majin Vegeta | five shots from one side to the other |
| 9 | Vegeta, Majin Vegeta | a row of blows; Vegeta's ends unless the first hit |
| 10, 91 | Vegeta, Majin Vegeta | a parry: stops a blow and strikes back |
| 11 | Frieza | glides around the opponent and shoots, until the ki is used up |
| 12 | Frieza, Cyborg Frieza | to one of four places around the opponent |
| 13 | Frieza, Cyborg Frieza | a disc; beside the opponent it turns a corner |
| 14 | Frieza | five from below that wait, and go where the other was |
| 15 | Piccolo, King Piccolo | a long arm that takes a foot; hurls back, or swings and spits |
| 16 | Piccolo | a burst in front of the hand |
| 17 | Piccolo | a field around him; held back it lasts longer |
| 18 | Gohan, Ultimate Gohan | the Masenko; up and down turn him before it leaves |
| 20 | Gohan | a kick, and when it hits many more |
| 21 | Chi-Chi | a blow with the staff, longer while held; pressing goes on twice |
| 22 | Chi-Chi | throws a blade that comes back |
| 23 | Chi-Chi | a whirlwind out of the fan |
| 31 | Krillin | a disc that cuts through everybody; held up long it cuts deeper |
| 32 | Krillin | a ball that comes apart in the air; five fires where it lands |
| 34 | Krillin | an afterimage; dash, jump, home in or go on from it |
| 35 | Cyborg Frieza | a bomb that sticks; the command once more sets it off |
| 36 | Trunks | a wave out of the sword; both buttons make two that cross |
| 37 | Trunks, Ultimate Gohan | three cuts, and heavy adds two |
| 39 | Cell | up to three shots, heavy ones in pairs |
| 40 | Cell | around where the opponent was, with four shots |
| 41 | Cell | the tail takes hold: light drinks ki, heavy the super gauge |
| 42 | Android 17, 18 | a shot out of one hand |
| 43 | Android 17, 18 | a kick |
| 44 | Android 18 | flies at the opponent, takes hold and comes down on top |
| 45 | Android 16 | his right fist flies out of the arm |
| 46 | Android 16 | with the shoulder |
| 47 | Android 16 | out of the air, straight down; both buttons |
| 48 | Android 16 | a grab with one, two or three throws |
| 49 | Android 17 | a leap with a kick; pressing goes on with more |
| 50 | Videl | flies at the opponent and kicks; pressing goes on twice |
| 51 | Buu | a ball that grows while the button is held |
| 52 | Buu | five lumps, larger the longer the button is held |
| 53 | Buu | runs, up and down steer, and it bursts where he was |
| 54 | Majin Vegeta | a ball that waits, flies and bursts |
| 55 | King Piccolo | a shot, and another when one presses again |
| 56 | King Piccolo | a kick through the air, heavy goes on with one more |
| 57 | Ultimate Gohan | suddenly he is there, and strikes |
| 58 | Ultimate Gohan | changes his sword |
| 67, 93 | Frieza, Cyborg Frieza | three shots, or one, that turn under the opponent |
| 71 | Gohan | flies at the opponent; light or heavy once more goes on |
| 82 | Trunks | a dash through the opponent; heavy goes further and hits more |
| 84 | Videl | in an arc to either side, and a blow on the way |
| 94 | Videl | the same grab as `44` |
| 103 | Vegeta, Majin Vegeta | Final Flash; pressing on makes it denser |
| 104 | Goku | a great Kamehameha; pressing on makes it longer |
| 105 | Frieza, Cyborg Frieza | a ball that grows while the button is held |
| 106 | Piccolo | a drill through everybody; held for longer it is larger |
| 107 | Gohan, Ultimate Gohan | ten shots, fifteen as a Super Saiyan |
| 108 | Gohan | for 900 frames light hits 30 percent harder, heavy walks 50 percent faster |
| 109 | Chi-Chi | comes back; up and down steer it |
| 111 | Krillin | ten discs around him, then all at the opponent |
| 112 | Trunks | five cuts, and when one hit a great one |
| 114 | Cell | shots for 70 frames; pressing on hurries them |
| 115 | Android 17, 18 | a row of shots; pressing on hurries them |
| 116 | Android 16 | out of both arms into the floor, which bursts |
| 117 | Android 17 | a ball around him, for all of the super gauge |
| 118 | Videl | a shout that hits in front again and again |
| 119 | Buu | a super that hits all around, again and again |
| 120 | King Piccolo | the breath of `16`, again and again |
| 134 | Goku, Vegeta, Gohan, Trunks | a Super Saiyan for the rest of the round |

All `88` moves that fighters have without a card are there. The effect
of a move is `eff/eNN/eNNmmm.ebz`, named after its slot on the ground.

## Beams

`arika/fight/beams.py`, after the class at `0x4F3A20`. A beam is a row of points
that starts at the hands. The first flies on (`0x3B3F60`), every eighth frame
another stays behind, and once all pieces are out the last one follows. When
it meets a body, the stage or another shot it stands still and loses a piece
(`0x3B3620`); after the first time the later hits count. Up and down turn its
way by 1.5 degrees a frame, for as long as the move goes on.

## Other shots

`arika/fight/shots.py`, after the class at `0x4F5160` and those built on it. The
record of a shot has 72 bytes (`arika/fight/native_shot_data.py`): speed, how thick
it is for bodies, other shots and the stage, how steeply it may aim, how it
turns after the opponent, how often it hits and how long it lasts.

- One that hits more often stops for some frames after each hit; the last
  hit, or all after the first, is another one of the motion.
- It brings the hits of the motion that went on last when it leaves. A motion
  only begun has not given its own yet (`0x1D7870`), and some moves keep
  those of an earlier one.
- With `0x400` up and down steer it, with `0x800` it follows the opponent.
- The shots of the Final Flash turn along with the fighter, a frame late.
- A shot may leave another one where it ends (`0x3DE6F0`).
- With `0x1000` it stays when it hits: it takes other shots along, and hurts
  the same fighter again only as often as its record tells.
- Parts of standing fields grow, turn and fade by key frames
  (`arika/fight/native_shot_curves.py`). How clear a part is goes around at 2.
- Its model is `eff/eNN/eNNmmm.mdl`, named like the effects. Parts called
  `Fi..` stay at the hand, and parts called `Bl..` face the camera.

## The long arm

`0x1FC2E0`. The hit of the hand has `0x100`, like that of a grab, but it also
takes somebody out of some flights. The opponent hangs by the left foot on
the right hand while the arm shrinks. With back held it is thrown behind and
skips over the ground three times (reaction 25, `0x316890`). Else it is swung
up, and a shot follows it. Both buttons reach farthest, once in a round.

How far an arm is raised toward the opponent is only about right: the
original looks at the chest and the shin, here it is the middle of both.

## The fist of Android 16

`0x20A6F0` copies his part `MeshRWeapon` (`0x2F0550`) and hangs it into the light of the
shot (`0x3C0110`), a little behind its middle and turned to fly ahead. His right forearm,
with the hand, is not there from frame 18 until 46 (`0x2F0660`, `0x2F1104`). `MeshLWeapon` is loaded and never used:
at his ki blast the left forearm is off until frame 35 (`0x2F1B80`), but no fist flies.

## The tail of Cell

`0x207020`. It grows to eleven times its length and bends (`0x2EE070`), and
its hits hang on bones that only he has (20 and 21, `0x2EDCB0`). Whom it hits
without a guard hangs in front of its tip until 80 of ki or 40 of the super
gauge are gone, or none is left. With both buttons he would take over a
command; that needs a card and is left out.

## The grab of Android 16

`0x20BD30` on. Every time it takes hold, the one after it goes a step further
(`+0x18D8`, which counts 0, 1, 2 and begins again): first only `0x20BFB0`, then
that and `0x20C4D0`, then both and `0x20D420`. Each part goes up in the air and
comes down; the blow of a part counts when the next begins, and the last one is
let go. After the first two that is reaction 28, which is the 27 of other
throws with a ring instead of dust. While he holds somebody, walls do not
matter for them (flag `0x10`).

## The staff and the fan of Chi-Chi

Both are meshes of her model that `0x2D92B0` takes off their bone. The staff is
two halves, `MeshWeaponA` and `MeshWeaponB`; it hangs at `Chest`, half as long
and shorter, and `0x2D9900` puts it into the right hand for move `21`. Only the
second half grows: by a fifteenth in each frame the button is held, times a
curve over the blow (`0x47ED00`). The fan, `MeshWeaponC`, stays at
`WeaponNull` until `0x2D9EA0` puts it into the hand, for move `23` and for her
ki blast. The clothes `8` and `9` hide both; the editor does not have those.

## The two swords of Ultimate Gohan

Move `58` (`0x361240`) changes `MeshWeaponB` for `MeshWeaponA` and back; the one
that does not count is not seen. With the other one he walks 0.3 slower
(`0x4FA3A0`), at half the pace of the motion (`0x38A7E0`), and move `37` has
motions of its own (`0x38AB60`). Its streak is blue and 2.5 longer. A new round
begins with the first one.

## Effects of shots

Some shots have no model: what one sees is an effect of the same number, as
`e26288.ebz`, whose shapes are in `e26288z.mdl`. `FLARES` in `arika/fight/shots.py` has
them all. The ball of Buu and the shots of King Piccolo take theirs along.

## Parries

A hit with `0x400` or `0x800` meets the opponent's blow of that moment and
nobody's body (`0x2AE060`): each sphere belongs to a sort, and each sort of hit
leaves some of them out. Then a blow that landed in the same frame is
forgotten, both stand still, and nobody is hurt (`0x1CC464`).

## Supers

They cost 80 of the super gauge. All stand still for 50 frames
(`0x2D4C30`, `0x2D54B0`), and commands begun before are forgotten. A Super
Saiyan does 5 percent more with blows, and beams grow thicker.

While they stand still the stage and the sky are at 0.35 of their light
(`0x23A6C0`); it comes back at once. The camera is a script of
`spt/ply/plNN.spt` (`0x1D9730`), the first for who is on the left of the picture
and the second for who is on the right: 8 frames to beside the fighter, and 46 in
all. Then the camera of the match goes on from there (`0x2B3130`). The names `M`
and `E` in it are the fighter and the enemy (`0x2E1F50`).

## Checked

`tests/test_specials.py` compares with the ELF: the table of moves and
commands, each of the 30 commands frame by frame, random beams, each kind of
shot but the ball of Frieza, what a move fires, when and from where, and the
moves on the ground, in the air and out of a blow. Random fights with the
motions and hits of the game were equal too; those need the game's files. How
the shots look was only judged by eye.

## Not there yet

- The ring that 16 leaves on the floor (`0x3CD0D0`), the light around the leg
  of 17 as he kicks, and that 16 is without hands while they are off.
- The one with a bomb on the back does not flash yet.
- The own moves from cards (`NATIVE_FIGHT_SKILLS.md`), the
  messages for a move just in time, and going on from one move into the next.
- The golden light on a Super Saiyan's body; only the hair changes.
