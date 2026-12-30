# What breaks in a match

`NATIVE_STAGE_RUNTIME_STATE_MACHINE.md` has the hit points and halves of each
thing, `NATIVE_STAGE_BREAK_EFFECTS.md` its debris. This is what hits them.
`arika_breaks.py` and `c_fight._smash` do it, `test_arika_breaks.py` compares.

## Who hits them

Only two places call `0x2403D0`:

- **Shots** (`0x2AF1C0`): all that lands on a thing takes from its hit points.
- **Blows** (`0x2AE200`): each frame in which a blow counts, after it was tried
  on the opponent. Each ball of it is tried from the left hand on (`0x1AB230`).
  A blow meets each thing once and four at most (`0x1D0090`). The attacker then
  stands still and there is a spark, as after a hit. Hits with a flag of
  `0x5000D00` do nothing to a stage.

Nobody breaks anything by falling on it or being thrown into it. The damage is
that of the hit, without defence or combo (`0x30DD40`). How fast the pieces fly
is the push of the hit (`0x4A0690`).

`0x1AB230` looks at the ball, then at where the way from the hand goes through a
polygon, and then only at the point of its border that is closest to where that
way begins.

## When it is whole again

When the next match is loaded (`0x4126A4`, `0x415F30`). Rounds do not repair
anything. In training Select does, and a change of the obstacles.

## Dust

The number in a break effect goes through two tables of the stage (its methods
`+0x50` and `+0x4C`) to a row of `0x48E8C0`: an effect, `se00028` to `se00068`,
and its model. Most share `se00028z`. **Correction:** the tanks of stage 7 were
shown with `se00028` before; it is `se00030`.

## Sounds

A sound of `NATIVE_STAGE_BREAK_EFFECTS.md` is a bank, a cue and a radius. The cue
is a place in a table of the bank (`0x485F80`): bank 0 has sounds of
`snd/comeff.ase`, the others belong to a stage. Only the hydrant of stage 2 uses
one of those, sample 1 of `stg/s02/s02.ase`.

## Open

- The game does not find out where a blow touches a thing: the place is what
  other code has left on the stack. Here it is the closest point of the thing.
- `0x1C4180` switches the halves; here they switch in the same frame.
