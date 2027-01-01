#!/usr/bin/env python3
"""Build what the editor has in Rust, and put it into `arika/`.

`arika_backend` is a library for `arika/backend.py`, and `rules` a module of
Python, for the Python that runs this.
"""
import filecmp
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# What cargo calls a library, and what Python calls a module, by the system.
LIBRARY = {'win32': '%s.dll', 'darwin': 'lib%s.dylib'}.get(
    sys.platform, 'lib%s.so')
MODULE = '%s.pyd' if sys.platform == 'win32' else '%s.abi3.so'


def build(folder, name, target, *options):
    """Cargo builds again only what has changed."""
    subprocess.run(['cargo', 'build', '--release', *options], cwd=folder,
                   env=dict(os.environ, PYO3_PYTHON=sys.executable),
                   check=True)
    made = folder / 'target' / 'release' / (LIBRARY % name)
    if not made.exists():
        sys.exit('error: cargo made no %s' % made)
    if target.exists() and filecmp.cmp(made, target, shallow=False):
        print('already current: %s' % target)
        return
    shutil.copy2(made, target)
    print('copied %s' % target)


def main():
    build(ROOT / 'native', 'arika_backend',
          ROOT / 'arika' / (LIBRARY % 'arika_backend'))
    build(ROOT / 'arika-rs', 'arika_py', ROOT / 'arika' / (MODULE % 'rules'),
          '-p', 'arika_py')


if __name__ == '__main__':
    main()
