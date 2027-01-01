"""Where things are, for the tests, and for the processes that they start."""
import os
from pathlib import Path
import sys

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
RESEARCH = ROOT / 'research'
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# A new process finds the tools and what the tests share.
os.environ['PYTHONPATH'] = os.pathsep.join(
    (str(ROOT), str(TESTS), *filter(None, (os.environ.get('PYTHONPATH'),))))
if sys.platform == 'win32':
    # Without a window Qt does not look for the fonts of Windows, and draws
    # every letter as a wide box.
    os.environ.setdefault('QT_QPA_FONTDIR', str(
        Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'))


def tool(name):
    """The start of a command that runs a module, like `arika.formats.dat`."""
    return sys.executable, '-m', name
