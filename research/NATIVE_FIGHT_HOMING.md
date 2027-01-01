# The homing attack

Guard with light (state 26) or heavy (27), pressed at most a frame apart: one
flies at the opponent and strikes. `arika-rs/arika_rules/src/homing.rs` plays it;
`tests/fighter_oracle.py` compares it with the EU-beta ELF frame by frame.

## Asking for it

`0x1E0B10` wants 20 ki, which it costs, and refuses in the states 9, 11, 12, 14,
15, 17, 36 to 42, 44, 46, 49, 50 and 51. It comes after a grab and before a blow,
but first in the air, in a dash and after batting a blast back.

A blow may turn into it (`0x1DA8A0`, `0x1CCDF0`), not one out of a jump
(`0x47BC20`), in the first 10 frames of a swing (`+0x698`, which stands still
after a hit). The later swings of a string and the blows out of a dash have to
hit without a guard first (`0x312680` sets the flag `0x400`, `0x312630` and
`0x3127F0` clear it); one out of a dash then may at any time.

## Flying

| | Light | Heavy |
| --- | --- | --- |
| Wind-up, at least | 11 frames | 3 frames |
| Strikes when closer than | 20 | 30 |
| Brake of the blow | 0.13 | 0.1 |

The speed is 3 from the start and the wind-up has the action 120, 121 or 122 when
the opponent is more than 25 degrees above, level, or below; the blow is 222 or
223. Those of hovering and jumping are 300 and 600 further on.

It steers for a goal that follows the opponent by at most 10 a frame
(`0x1E0D50`), and flies on straight once past it, at most 3 away, or when the
opponent begins a dash closer than 60 (`0x1E1500`). 120 frames of flight or more
than 4 on a wall break it off.

## Breaking off, and after it

- Guard breaks it off (28): in the wind-up at its end, in the flight at once, and
  in the light blow until the frame before it hits. One brakes for 15 frames.
- After a hit without a guard the other kind may follow (`0x1E0330`), as soon as
  both move again (`0x1CC120`).
- A guard throws the attacker back and up (61, `0x1EBC60`): 38 or 45 degrees,
  speed 1.65 or 1.75, for 25 or 30 frames. With guard held one hovers then.

## Own versions

24 and 25 go on from the light one into their leap with a kick (moves 49 and 44;
`0x32AC90`): it has to hit unguarded (`0x32AEA0`), and light has to be pressed
while both stand still after it. The computer's chance of one half to do so
(`0x32AE04`) is not here. 12 and 27 draw their swords for the heavy one (`0x2E80C0`): the
streak comes at frame 4 of the blow, goes at 18, and the sword at 33.
