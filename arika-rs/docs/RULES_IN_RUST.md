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
| Special moves that strike with the body, shoot, or are held: 64 kinds of 114 | `arika/fight/fighter_specials.py` | `specials/struck.rs`, `shooting.rs`, `held.rs` |
| The other special moves, shots, the states of a fighter | `arika/fight` | next |
| The match, rounds, the computer, the camera | `arika/fight` | |
| Menus, screens, boot, files, the scene editor | `arika/menu`, `arika/screens`, `arika/boot`, `arika/formats`, `arika/editor` | stay in Python |

How a layer moves:

1. `arika_rules` gets it, with tests of its own. It knows nothing of Python, files or windows.
2. `arika_py` gives it the names that the Python code uses, and decides nothing.
3. Python's version is asked the same as the new one, and whole fights are compared frame by
   frame: places, turns, states, health and the camera have to be the same bits.

A move is a script that stops once in a frame: in Python a generator, in Rust an `async`
function that waits for `script::frame()`. It asks things of its fighter by the trait
`actor::Actor`, which `arika_py` answers from the Python object while that is there. Until
the special moves are in Rust, `arika/fight/grip.py` keeps a second version of `grip.rs` for
those that hold the opponent.

Floats are rounded in the same order as before. Two things to know:

- `sum` of Python 3.12 and later adds floats more precisely than `+` does.
- The matrix library of numpy rounds as the processor likes. Where Python used it, for bones
  and for the houses on the planet of stage 12, the last bits were not the same on each
  computer. Now they are. To compare, Python's version has to multiply in the plain order.
