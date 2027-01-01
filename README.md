# Tools for Super Dragon Ball Z

An editor for the files of Super Dragon Ball Z (PlayStation 2), and what was found out about how
the game works. The work follows the European beta, `SLES_541.61`.

The repository has no files of the game. To see stages, models and matches you need your own copy:
`INFO.DAT` and `GAME.DAT` from the disc. The game's program, the ELF, is only needed for some
research tools and for the tests that compare with the original.

## Start

```bat
python -m pip install -r arika-py_on_rs\requirements_scene_editor.txt
launch_editor.bat
```

The launcher builds the Rust part first, so [Rust](https://rustup.rs) has to be there. Elsewhere, run
`python arika-py_on_rs/build.py` and then `python arika-py_on_rs/arika_editor.py`.

## What is where

| Folder | |
| --- | --- |
| [`arika-py_on_rs`](arika-py_on_rs/README.md) | **The editor and the tools.** Python, with Rust for what has to be fast. This is where work goes on. |
| [`elf_tooling`](elf_tooling) | Tools that take the game's program apart, and [notes on the American release](elf_tooling/research). |
| [`arika-rs`](arika-rs/README.md) | An earlier version of the tools all in Rust. |
| [`arika-py`](arika-py/README.md) | The first version, all in Python. |
| `examples`, `previews` | Small inputs for the tools, and pictures that they made. |

## Read on

- [The editor](arika-py_on_rs/docs/EDITOR.md)
- [The archive and its containers](arika-py_on_rs/docs/ARCHIVE_FORMAT.md)
- [How the game works](arika-py_on_rs/research/README.md): an index of the research notes
