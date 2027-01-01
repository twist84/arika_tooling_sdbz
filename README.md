# Tools for Super Dragon Ball Z

An editor for the files of Super Dragon Ball Z (PlayStation 2), and what was found out about how
the game works. The work follows the European beta, `SLES_541.61`.

The repository has no files of the game. To see stages, models and matches you need your own copy:
`INFO.DAT` and `GAME.DAT` from the disc. The game's program, the ELF, is only needed for some
research tools and for the tests that compare with the original.

## Start

```bat
python -m pip install -r requirements_scene_editor.txt
launch_editor.bat
```

The launcher builds the Rust part first, so [Rust](https://rustup.rs) has to be there. Elsewhere, run
`python native/build.py` and then `python -m arika`.

The editor begins with what one can open; a file or a folder may also be dropped on the window. Opening
the folder of `INFO.DAT` and `GAME.DAT` gives everything. [The guide](docs/EDITOR.md) tells the rest, and
[the documents](docs/README.md) list the tools for the command line.

## What is where

| Folder | |
| --- | --- |
| `arika` | **The editor and the tools**, in Python. |
| `arika/formats` | the archive, and the files in it: models, stages, textures, sounds, fonts, scripts |
| `arika/motion` | which motion an action plays, and when |
| `arika/editor` | the window of the editor, and its stages and models |
| `arika/boot` | from power-on to the main menu, and the applications of the game |
| `arika/menu` | the main menu |
| `arika/screens` | options, cards, selection, wishes and results |
| `arika/fight` | a match |
| `arika/stage` | what a stage does in a match, and what breaks on it |
| `native` | the Rust part of the tools, for what has to be fast |
| `tests` | the tests, and the scripts (`*_oracle.py`) that run the original beside the tools |
| [`docs`](docs/README.md) | how to use the tools, and the formats |
| [`research`](research/README.md) | how the game works, with the addresses where it was read |
| `headers` | the formats and some logic in C++ |
| `examples`, `previews` | small inputs for the tools, and pictures that they made |
| [`elf_tooling`](elf_tooling) | tools that take the game's program apart, and [notes on the American release](elf_tooling/research) |
| [`arika-rs`](arika-rs/README.md) | an earlier version of the tools all in Rust; `native` uses its core |
| [`arika-py`](arika-py/README.md) | the first version, all in Python |

## Tests

```bat
python -m unittest discover -s tests
```

This needs no files of the game. Two variables add the tests that compare with the original:
`SDBZ_EU_BETA_ELF`, the path of `SLES_541.61`, and `SDBZ_EU_BETA_DATA`, the folder of `INFO.DAT` and
`GAME.DAT`.

Keep a copy of the original files. No tool writes over what it reads.
