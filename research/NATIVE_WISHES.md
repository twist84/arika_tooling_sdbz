# Shenron's wishes

App 43 (`CAppShenronMain`, `0x402550`) follows Dragon Summoning. The menu in
which a wish is chosen is reproduced, with the rules and effects of all wishes,
and so is the 3D scene around it.

## The menu (`0x36E080`)

1. Two buttons: the wishes of the card, "Your wish is granted", and those of the
   save, "Your wish has been enhanced". The second comes with the third wish of
   a save (`0x381D40`). NEW marks one with new wishes.
2. New wishes are told one by one. Each takes 200 frames before Confirm counts.
3. Three lists, changed with left and right, and what the chosen wish does. The
   text in red is a warning. Cancel goes back to the buttons.

A wish is green when it is on offer, yellow and pulsing when it is new, white
when it was granted before and grey when it is out of reach. Secrets are shown
as question marks. Grey ones and secrets are refused.

## The rules (`0x3864A0`)

Each wish keeps a state: in the card at `+0x50`, or in the save at `0x5E8474`.
`0x381C40` changes it when the menu opens. The save also counts granted wishes
(`0x5E8481`, at most 20).

| Wish | On offer |
| --- | --- |
| move faster; more energy | after 50 and 100 fights of the card |
| Yamcha's move | the card has inherited |
| Nappa's move; be popular (Krillin) | bits 5 and 6 of the card's `+0x4C` |
| a new colour | one of the first eight is missing |
| a better outfit (8 fighters) | three colours, and a special one is missing |
| new scouter; final scouter | power over 1,000,000; over 5,000,000 and the first scouter |
| ultimate move (6 fighters) | bit 4 of `+0x4C`, not learned yet |
| use a fighter | not free yet; Videl after 8 wishes, Cyborg Frieza after 10 |
| a narrator | not free yet; Buu and Videl need a bit of the save |
| wallpaper; King Kai's planet | a bit of the save; five of `0x5E8480` |

- What sets those bits happens in matches and was not looked into.
- A rival's move and a new name are drawn by lot. Names come from four for each
  fighter; the last two need a power of 200,000 and 1,000,000.
- Granting a wish takes the Dragon Balls (`0x386F20`).

In the editor, freed fighters appear in the character select and Customize, and
narrators and the wallpaper in the options.

## What Shenron says (`0x36FF50`)

"Select one, and only one, of the following", "Very well" and "Farewell" are
pictures over a cloud that breathes; two coloured shadows tremble by lot. The
window with the answer (`0x387950`) stays at least three seconds. Then the game
saves, if Auto-Save is on.

## The 3D scene (`0x41E2B0`)

| Part | Code | Camera | What happens |
| --- | --- | --- | --- |
| arrival | `0x401430` | 0 | the stage from far away |
| call | `0x3FE350` | 1, 2 or 3 | the balls lie there; night falls from frame 205, they fly from 466, light at 573, he bursts out at 686 |
| rise | `0x3FFE20`, `0x4003B0` | 4, 5 | the fighter looks up |
| "Select one", "Very well" | `0x4007B0`, `0x4153F0` | 6 | the menu lies over the last picture |
| farewell | `0x4018A0`, `0x4021D0` | 12 | he turns black from frame 240, is gone in a white flash at 321, the balls scatter, and it gets light again |

Krillin's wish to be popular with the ladies (13 of the card) has a scene in
place of the answer window. Oolong runs up (camera 7), shouts his own wish
(8), both look up (9), Shenron says "Very well" (10), and a pair of underpants
floats down to Oolong, who runs off with them (11). After the farewell Krillin
sinks to his knees (13). The code is at `0x414760` and `0x4152A0`; Oolong is
`stg/sgmk40/sgmk40`, at 0.4 of the model's size.

- `stg/s11/shen.pas` has the paths: 59 records of 32 bytes from `0x10`, each a
  length and up to four lists of keys. For a camera they are eye, target, roll
  and angle from top to bottom; for an object position, rotation and scale.
  Keys are joined by straight lines. The camera has one for nearly every frame
  and bends through the gaps (`0x1C1030`).
- `stg/s11/shen.ani` moves the jaws of Shenron and Oolong (`0x29B840`), one list for each
  line.
- He is `stg/sgmk36/sgmk36`; the balls, their glow and the rings of light are in
  `sgmk36eff`; the night sky is `stg/sgmk43/sgmk43`. The fighter's poses are in
  `ply/snr`, the same for all.
- Some fighters call him longer (`0x4B38A0`): all after frame 44 waits one or
  two seconds.
- Start skips the arrival, "Very well", Oolong's scene and the farewell.
- Night falls on the stage and the sky only (`0x23A2D0`); who stands there stays
  bright.
- Surfaces of the stage are not drawn from behind: one of the cameras is a bit
  below the ground.
- When Oolong has his wish, the game means to play one of four sounds of Krillin
  but masks the random number with 4 instead of 3 (`0x414090`): it gets the
  first, or whatever lies behind the list. The model always plays the first.

`arika/screens/wish_stage.py` says where everything is and `arika/screens/wish_view.py` draws
it. Without the `wgpu` package or a graphics driver the menu runs on black.

### Light, water, faces and sounds

- The river's picture slides by 1/1536 of its height in each frame, the sea goes
  through eight pictures and back, ten frames each, and the sky turns by 0.0024
  a second (`0x29AB60`).
- `0x2FC320` starts a sound on a channel and repeats it when its fifth argument
  is 1; `0x2FCB30` fades it out. Shenron's breath is on channel `0x21`, his roar
  on `0x22`, the wind on `0x23`, the underpants on `0x24`.
- The fighter's face follows track 0 of `shen.ani` for the call, one line for
  each fighter, and track 2 for Krillin's lines (`0x1E60A0`).
- `sgmk36eff.ebz` is the burst around the balls at frame 466. The rushing lines
  at 710 and in Oolong's second shot are number 27 of the common effects,
  `eff/e00/e00099.ebz`, always 200 ahead of the camera.
- Effects and the rings are drawn over everything: their field `+0x1CE` is 0,
  while ordinary models have 3. That 0 means "always" was concluded from
  Oolong's shot, where the lines would be under the ground otherwise.

### Effect files (`.ebz`, `0x38A200`)

A file is a schedule: tracks of 144 bytes from `0x20` with the number of an
emitter, a mask, a start frame and a matrix. An emitter names a model, how long
a copy lives, how many come how often, a shape that gives each a direction, and
seven curves: path, second path, turn, second turn, size, picture and tint.
A key sets speeds, steps and values, which then add up in every frame
(`0x38EEA0`). `arika/fight/effects.py` plays the kinds that this scene uses and
refuses others; `tests/effect_oracle.py` compares the life of each particle.

## Not reproduced

- The black outline around Shenron, Oolong and probably the fighters
  (`0x2F4010`, `0x2F4030`). Its thickness follows the distance to the camera
  (`0x2F4070`).
- 26 small flapping creatures that wander around fixed places in the sky (`gm12`
  of the stage; `0x289D80`, `0x28A0E0`).
- Capes and skirts are stiff. What moves them was not found.
- What the granted skills and items do in a match.

## How it was checked

`tests/wish_menu_oracle.py` runs the original menu and wishes beside the model with
random cards, saves and buttons, or led to one wish. Sprites, texts and sounds
of every frame agree, and so do the answer, the card and the save after each
granted wish.

    python tests/wish_menu_oracle.py path/to/SLES_541.61 --runs 20

`tests/wish_stage_oracle.py` runs the cutscenes the same way, with the original camera
player. For a fighter of each speech length the camera, the dragon, the balls,
the rings, the fighter, the light and the sounds agree in every frame, 7,334 in
all, and so does Oolong's scene, 1,935 frames, with several random draws. The drawing itself was only looked at.

    python tests/wish_stage_oracle.py path/to/SLES_541.61 path/to/shen.pas

The captions and the answer window were compared by eye with single frames of
the original code.
