# Royal rumble

Not in the original game, which knows two fighters. `arika/fight/rumble.py` puts
more of them on a stage, made of the parts of a match.

- Up to four fight at once. In a royal rumble others wait, and the next one comes
  from above when somebody is out. The last one who stands wins; there is no clock.
- Each goes for who is near, and not for whom all others go for already. Who hits
  another one is its opponent from then on. Select (Backspace) turns a player to
  the next one.
- A blow or shot meets whoever is in its way. Who holds somebody, or is held, can
  only be hit by the other of the two, so that a throw always ends.
- The bars are those of a player and of its opponent, or of who is watched once the
  player is out. The camera turns with these two and goes back for the rest.
- All stay in the first area of a stage, and nobody arrives or cheers in a scene.
  Cameras of moves are left out while more than two are there.
- While others wait, damage counts 2.5 times, or the last ones would take very long.
  Every five seconds a computer fighter looks for somebody else, so that not two pairs
  remain. One that is too far from who is watched comes back.
- The camera is as far away as all need to be seen, up to a distance of 200. If that
  is not enough, it keeps to the two of the bars.
