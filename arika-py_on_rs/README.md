# The editor and the tools

Opens the archive of Super Dragon Ball Z, shows its stages, models, textures, sounds and fonts, plays
its menus and matches, and changes some of it.

## The editor

```bat
python -m pip install -r requirements_scene_editor.txt
python build.py
python arika_editor.py
```

`launch_editor.bat` builds and starts it in one go. It begins with what one can open; a file or a folder
may also be dropped on the window. Opening the folder of `INFO.DAT` and `GAME.DAT` gives everything.
[docs/EDITOR.md](docs/EDITOR.md) tells the rest.

## Tools for the command line

Each explains itself with `--help`.

| Tool | For |
| --- | --- |
| `arika_dat.py` | list, extract and rebuild the archive ([format](docs/ARCHIVE_FORMAT.md)) |
| `arika_models.py`, `arika_import.py` | models and motions to glTF or OBJ, and edits back ([models](docs/MODEL_FORMAT.md), [importing](docs/FACES.md#importing-edits-and-working-with-expressions)) |
| `arika_faces.py` | expressions and how they move ([faces](docs/FACES.md)) |
| `arika_cht.py`, `arika_actions.py`, `arika_sequence.py`, `arika_action_clock.py`, `arika_action_player.py`, `arika_transitions.py`, `arika_clock.py`, `arika_pose.py` | which motion an action plays, when, and how poses blend ([actions](docs/ACTIONS.md)) |
| `arika_stages.py`, `arika_stage_editor.py --legacy` | stages and their collision ([stages](docs/STAGES.md)) |
| `arika_audio.py`, `arika_audio_import.py` | sounds and music to WAV, and back ([audio](docs/AUDIO.md)) |
| `arika_scripts.py` | the scripts of scenes and faces ([scripts](docs/SCRIPT_CONTROL.md)) |
| `arika_pix.py`, `arika_ffon.py`, `arika_ani.py`, `arika_pas.py`, `arika_ebz.py` | textures, fonts, facial timelines, poses and effects |
| `arika_menus.py`, `arika_menu_*.py` | the parts of the main menu, from the game's program ([research](research/README.md#the-main-menu)) |

Keep a copy of the original files. No tool writes over what it reads.

## Tests

```bat
python -m unittest discover -s . -v
```

This needs no files of the game. Two variables add the tests that compare with the original:
`SDBZ_EU_BETA_ELF`, the path of `SLES_541.61`, and `SDBZ_EU_BETA_DATA`, the folder of `INFO.DAT` and
`GAME.DAT`. What Rust does, and how it is tested, is in [docs/NATIVE_BACKEND.md](docs/NATIVE_BACKEND.md).

## More

- `docs/`: how to use the tools, and the formats they read.
- [`research/`](research/README.md): how the game works, with the addresses where it was read.
- `arika_info.h`, `arika_models.h`, `arika_stages.h`, `arika_menu_logic.h`, `arika_menu_rng.h`: the formats
  and some logic in C++.
