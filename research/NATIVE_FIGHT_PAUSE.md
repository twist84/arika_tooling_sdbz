# The pause menu of a match

`arika/fight/pause.py` runs it, `arika/fight/native_commands_data.py` has the command lists.

Start opens it (`0x3E84D0`) while a round goes on, but not during a scene or after
the match. The picture gets half dark in five frames and nothing moves until it is
closed. The rows (`0x338CD0`, `0x339020`):

- **Command List** (`0x33CAB0`): both fighters, four moves at a time. Who the
  computer plays has an empty list; if both are, which the game does not have, we
  show both. `0x33BE30` has six lists for each fighter. The
  fourth and the sixth are moves that a character card has to know, and `0x33C6D0`
  adds those that it got from others. They are left out here, as cards do not count
  in a match yet.
- **Key Config** (`0x334D10`): the page of the options, without its title.
- **Character Select**, **Main Menu**: a question first, which begins at No
  (`0x3598C0`). Z Survivor says that the progress will be lost.
- **Return to Game**, as do Start and cancel.

Either player can pause, unless a computer plays it. The menu is in their color
then, and only they choose; in the command list each scrolls their own. In the
editor Enter is the Start button of the first player and M that of the second.
