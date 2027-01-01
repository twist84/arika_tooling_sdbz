# The documents

- [The editor](EDITOR.md)
- [How the game works](../research/README.md): an index of the research notes
- [What Rust does for the Python tools](NATIVE_BACKEND.md)

The others tell of a kind of file each, and go with a tool.

## Tools for the command line

Run one from the top folder, like `python -m arika.formats.dat --help`.

| Tool | For |
| --- | --- |
| `arika.formats.dat` | list, extract, rebuild and make the archive ([format](ARCHIVE_FORMAT.md)) |
| `arika.formats.models`, `arika.formats.importing` | models and motions to glTF or OBJ, and edits back ([models](MODEL_FORMAT.md), [importing](FACES.md#importing-edits-and-working-with-expressions)) |
| `arika.formats.faces` | expressions and how they move ([faces](FACES.md)) |
| `arika.formats.cht`, `arika.motion.actions`, `arika.motion.sequence`, `arika.motion.action_clock`, `arika.motion.action_player`, `arika.motion.transitions`, `arika.motion.clock`, `arika.motion.pose` | which motion an action plays, when, and how poses blend ([actions](ACTIONS.md)) |
| `arika.formats.stages`, `arika.editor.stage_editor --legacy` | stages and their collision ([stages](STAGES.md)) |
| `arika.formats.audio`, `arika.formats.audio_import` | sounds and music to WAV, and back ([audio](AUDIO.md)) |
| `arika.formats.scripts` | the scripts of scenes and faces ([scripts](SCRIPT_CONTROL.md)) |
| `arika.formats.pix`, `arika.formats.ffon`, `arika.formats.ani`, `arika.formats.pas`, `arika.formats.ebz` | textures, fonts, facial timelines, poses and effects |
| `arika.menu.menus`, `arika.menu.menu_*` | the parts of the main menu, from the game's program ([research](../research/README.md#the-main-menu)) |

Keep a copy of the original files. No tool writes over what it reads.
