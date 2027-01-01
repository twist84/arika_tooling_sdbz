"""Reading beside a moving picture, and the first fighter of the select."""
import gc
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

from arika.screens import stands_view as stands
from arika.editor.background import TURN, c_unswept


class c_tests(unittest.TestCase):
    def test_all_is_as_before_once_the_last_is_done(self):
        before = gc.isenabled(), sys.getswitchinterval()
        with c_unswept():
            with c_unswept():
                pass
            self.assertFalse(gc.isenabled())
            self.assertAlmostEqual(sys.getswitchinterval(), TURN)
        self.assertEqual((gc.isenabled(), sys.getswitchinterval()), before)

    def test_the_first_picture_is_drawn_before_anybody_sees_it(self):
        told = []

        class c_figure:
            def __init__(self, _renderer, _files, number, _color):
                self.m_number = number

            def begin(self, _player):
                told.append(('begins', self.m_number))

            def draw(self, _renderer, _matrix):
                told.append(('drawn', self.m_number))

        def renderer(_scale):
            told.append('renderer')
            return SimpleNamespace(finish=lambda _behind: told.append('done'))
        files = dict.fromkeys(stands.needed(1, 0) + stands.needed(2, 0))
        with mock.patch.multiple(stands, c_renderer=renderer,
                                 _c_figure=c_figure):
            view = stands.c_stands_view(files)
            self.addCleanup(view.close)
            view.m_worker.submit(int).result(20)
            self.assertEqual(told, ['renderer'])    # before anybody is wanted
            view.m_worker.submit(view._read, 1, 0).result(20)
            view.m_worker.submit(view._read, 2, 0).result(20)
        self.assertEqual(told, [
            'renderer', ('begins', 1), ('drawn', 1), 'done'])


if __name__ == '__main__':
    unittest.main()
