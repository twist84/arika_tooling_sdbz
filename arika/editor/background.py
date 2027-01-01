"""Reading in another thread while a picture moves."""
import gc
import sys
import threading

TURN = 0.0005                           # seconds


class c_unswept:
    """No garbage collection while something loads, and short turns.

    It would look through everything that was just read again and again, which
    takes longer than reading, and stops the picture meanwhile. And whenever
    the picture waits for its turn, the other thread would go on for 5 ms.
    """

    s_lock, s_count, s_was_on = threading.Lock(), 0, False
    s_turn = 0.005

    def __enter__(self):
        kind = type(self)
        with kind.s_lock:
            if not kind.s_count:
                kind.s_was_on = gc.isenabled()
                gc.disable()
                kind.s_turn = sys.getswitchinterval()
                sys.setswitchinterval(TURN)
            kind.s_count += 1

    def __exit__(self, *_error):
        kind = type(self)
        with kind.s_lock:
            kind.s_count -= 1
            if not kind.s_count:
                sys.setswitchinterval(kind.s_turn)
                if kind.s_was_on:
                    gc.enable()
