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


def tool(name):
    """The start of a command that runs a module, like `arika.formats.dat`."""
    return sys.executable, '-m', name
