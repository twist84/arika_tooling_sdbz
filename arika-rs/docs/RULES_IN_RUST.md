# The rules of a fight in Rust

The logic of the fights moves from Python to `arika_rules`, one layer after the other and
from the bottom up. Windows stay in Python. What has moved is deleted in Python, so that
each rule is in one place.

| Layer | Python before | Now |
| --- | --- | --- |
| Floors, walls, what shots and blows meet | `arika/stage/stage_walls.py` | `walls.rs` |
| Poses: tracks, blending, two sources | `arika/motion/pose.py` | `pose.rs` |
| Bones in the world, the head that turns, balls that hit | `arika/fight/fight_body.py`, `gaze.py`, `limbs.py` | `bones.rs`, `gaze.rs` |
| Clocks of actions, commands, limbs that grow | `arika/motion`, `arika/fight/commands.py`, `limbs.py` | `clock.rs`, `action.rs`, `commands.rs`, `limbs.rs` |
| How a fighter moves, turns and is stopped | `arika/fight/fighter.py` | `mover.rs` |
| What the buttons ask for: dashes, jumps, walks, lists of presses | `arika/fight/fighter.py` | `buttons.rs` |
| Health, ki, the super gauge, damage, what the skills of a card do | `arika/fight/fighter.py`, `skills.py` | `gauges.rs`, `skills.rs` |
| Blows and their strings | `arika/fight/fighter_attacks.py`, `fighter_strings.py` | `blows.rs`, `strings.rs`, `script.rs` |
| Reactions to hits, the homing attack | `arika/fight/fighter_reactions.py`, `fighter_homing.py` | `reactions.rs`, `homing.rs` |
| Grabs and throws | `arika/fight/fighter_throws.py` | `throws.rs`, `grip.rs` |
| All 114 kinds of special moves | `arika/fight/fighter_specials.py` | `specials/` |
| How the shots of special moves fly, hit and end | `arika/fight/shots.py`, which keeps what they look like | `shots/` |
| How beams and ki blasts fly | `arika/fight/beams.py`, `blasts.py`, which keep what they look like | `beams.rs`, `blasts.rs` |
| What shots meet, and whom in a rumble | `arika/fight/blasts.py`, `rumble.py` | `meeting.rs` |
| What each state asks for, how it begins, and a frame of it | `arika/fight/fighter.py` | `states.rs` |
| How a state is left for another | `arika/fight/fighter.py` | `states.rs` |
| What a hit does, and the frame of a fighter | `arika/fight/fighter.py` | `hits.rs`, `frame.rs` |
| The camera of a match and of a rumble | `arika/fight/fight_camera.py`, `rumble.py` | `camera.rs` |
| The computer player; its scripts stay data in Python | `arika/fight/computer.py` | `computer.rs` |
| A frame of a match, whose blows meet whom | `arika/fight/fighter.py` | `matches.rs` |
| The rounds; words and gauges stay in Python | `arika/fight/rounds.py` | `rounds.rs` |
| The rumble: who fights whom, who enters and who is out | `arika/fight/rumble.py` | `crowd.rs` |
| Training: how health comes back, what the partner answers | `arika/fight/training.py` | `training.rs` |
| Where the two begin, whose Start leaves a scene, pausing, what follows a match of a game, what a blow breaks or meets | `arika/fight/fight.py` | `bout.rs` |
| The order of a frame of a match: scenes first, all stands still during a super, then the fighters, the stage and the rounds | `arika/fight/fight.py` | `turn.rs` |
| How well somebody plays the game for one player, by which the computer fights | `arika/fight/game.py` | `rating.rs` |
| What a match gives to a card: experience, ranks, power, Dragon Balls, bonuses, the wheel of Z Survivor | `arika/fight/rewards.py` | `rewards.rs` |
| Z Survivor: points and ranks, who meets the last opponent, what the wheel offers and gives | `arika/fight/survivor.py` | `survivor.rs` |
| Stage 5: what breaks ruins it, and how its ground rises in the ruins | `arika/stage/ruin.py` | `ruin.rs` |
| Stages 3 and 4: the blow that sends both to the other area, and who may follow | `arika/stage/stage_areas.py`, which keeps the scenes | `areas.rs` |
| Stage 12: how the planet rolls below the fighters | `arika/stage/planet.py`, which moves its parts | `planet.rs` |
| What breaks on a stage: hit points, breaking spreads inside, the halves switch, reset | `arika/stage/native_stage_state_runtime.py`, which reads the stage and reports | `stage_state.rs` |
| Which things stand in the training room | `arika/stage/crates.py` | `crates.rs` |
| Those who watch: Mr. Popo, the announcer, Upa, the Namekian, Chiaotzu, Mr. Satan, Suppaman, Oolong, Bubbles | `arika/fight/bystanders.py`, which tells their files | `bystanders.rs` |
| The camera and veil of the scenes: glides, curves, where points are measured from | `arika/fight/scenes.py`, which adds the trembling | `scene_camera.rs` |
| The scripts of the scenes: reading their tokens and statements, and running them | `arika/fight/scene_script.py`, which splits a file into its scripts | `scene_script.rs` |
| Menus, screens, boot, files, the scene editor | `arika/menu`, `arika/screens`, `arika/boot`, `arika/formats`, `arika/editor` | stay in Python |

How a layer moves:

1. `arika_rules` gets it, with tests of its own. It knows nothing of Python, files or windows.
2. `arika_py` gives it the names that the Python code uses, and decides nothing.
3. Python's version is asked the same as the new one, and whole fights are compared frame by
   frame: places, turns, states, health and the camera have to be the same bits.

A move is a script that stops once in a frame: in Python a generator, in Rust an `async`
function that waits for `script::frame()`. It asks things of its fighter by the trait
`actor::Actor`, which `arika_py` answers from the Python object while that is there.

Floats are rounded in the same order as before. Two things to know:

- `sum` of Python 3.12 and later adds floats more precisely than `+` does.
- The matrix library of numpy rounds as the processor likes. Where Python used it, for bones
  and for the houses on the planet of stage 12, the last bits were not the same on each
  computer. Now they are. To compare, Python's version has to multiply in the plain order.
