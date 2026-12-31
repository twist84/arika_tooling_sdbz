"""Draws the fighters behind the grid of the character select in 3D.

The game has models and motions of its own for this screen: `pNNasel.mdl` to
`pNNjsel.mdl` for the costumes, and `pNNsel.pmt`. `c_stands_view` reads them
beside the running screen and shows whom `c_stands` lets stand there.
"""
from concurrent.futures import ThreadPoolExecutor
import math
import traceback

from arika_background import c_unswept
from arika_fight import c_motions, fighter_file
from arika_fight_body import c_skeleton
from arika_fight_view import c_body
from arika_fighter import c_fight_action, c_moves
from arika_wish_view import c_renderer, camera_matrix

CAMERA = (0.0, 8.0, 60.0), (0.0, 10.0, 0.0), 0.0, 30.0      # 0x2B0780
LEANS, SIDES = 0.07, (1.0, -1.0)                            # 0x1DB4C0
# How far each turns to the middle (0x47BC50), and where the chest is
# (0x47BCD0); the second player stands on the other side.
TURNS = {1: 0.75, 2: 0.75, 12: 0.5, 23: 0.75, 26: 0.79, 27: 0.402, 28: 0.016,
         29: 0.662, 30: -0.234}
PLACES = {
    1: (-5.0, 6.0, 39.0), 2: (-5.0, 6.0, 39.0), 3: (-5.0, 6.0, 39.0),
    4: (-5.6, 6.55, 37.1), 5: (-5.0, 6.4, 39.0), 9: (-5.0, 6.4, 39.0),
    10: (-5.0, 6.4, 39.0), 11: (-5.0, 6.4, 39.0), 12: (-5.0, 6.0, 39.0),
    22: (-5.0, 6.4, 39.0), 23: (-5.5, 6.0, 39.0), 24: (-5.0, 6.4, 39.0),
    25: (-5.0, 6.4, 39.0), 26: (-6.65, 6.0, 33.65), 27: (-4.6, 5.7, 39.75),
    28: (-4.1, 6.4, 40.7), 29: (-6.3, 6.85, 37.35),
    30: (-5.35, 5.65, 35.65)}
TURN = 0.3                              # of all the others
KEPT = 6                                # models that stay read


def model_name(number, color):
    return '%s%ssel' % (fighter_file(number), chr(ord('a') + color))


def needed(number, color):
    name = fighter_file(number) + 'sel'
    return [name + '.cht', name + '.pmt', model_name(number, color) + '.mdl',
            model_name(number, color) + '.pix']


class _c_plain:
    """A colour that never changes."""

    def __init__(self, color):
        self.m_now = color


class c_poser:
    """Just enough of a fighter for its skeleton: it stands there."""

    m_tumble, m_grown, m_bob, m_stretch, m_state = 0.0, 1.0, 0.0, 1.0, 0
    m_arm = m_tail = m_borrowed = m_sword = m_staff = None
    m_super_form = m_flesh = m_fan = False
    m_tint, m_line = _c_plain((1.0,) * 4), _c_plain((0.0, 0.0, 0.0, 1.0))

    def __init__(self, player, number, motions):
        self.m_moves = c_moves(number, {})
        # Slot 1 of the common actions: one motion a player, again and again.
        self.m_action = c_fight_action([dict(
            motion_id=1, variant=variant, start_frame=0.0, end_frame=-1.0,
            flags=0x20000, speed=1.0, again=False) for variant in range(3)],
            player, 0.0, motions.lengths())
        self.m_angle = TURNS.get(number, TURN) * SIDES[player]
        x, self.m_chest, z = PLACES[number]
        self.m_position = [x * SIDES[player], 0.0, z]
        a, b = LEANS / 2, self.m_angle / 2
        self.m_turn = (math.sin(a) * math.cos(b), math.cos(a) * math.sin(b),
                       -math.sin(a) * math.sin(b), math.cos(a) * math.cos(b))

    def rest(self, skeleton):
        """The chest stays at one height, however the motion goes."""
        self.m_position[1] = 0.0
        chest = skeleton.world(self) @ skeleton.bone('Chest', {})
        self.m_position[1] = self.m_chest - float(chest[1, 3])


class _c_figure:
    """One model with its motions."""

    def __init__(self, renderer, files, number, color):
        self.m_number = number
        self.m_motions = c_motions(files, number, 'sel')
        name = model_name(number, color)
        self.m_skeleton = c_skeleton.of(files[name + '.mdl'], self.m_motions)
        self.m_body = c_body(renderer, files, number, self.m_skeleton,
                             chr(ord('a') + color) + 'sel')

    def begin(self, player):
        self.m_poser = c_poser(player, self.m_number, self.m_motions)
        self.m_skeleton.restart()
        self.m_body.restart()
        self.step()

    def step(self):
        self.m_poser.m_action.step(1 / 60)
        self.m_skeleton.step(self.m_poser)
        self.m_body.step(self.m_poser)
        self.m_poser.rest(self.m_skeleton)

    def draw(self, renderer, matrix):
        body, poser = self.m_body, self.m_poser
        body.place(poser)
        body.express(None)
        shown = body.parts()
        body.m_actor.bend(shown)
        for batch in body.m_actor.m_batches:
            if batch['name'] in shown:
                place = matrix @ body.m_world
                if 'bones' not in batch:
                    place = place @ body.m_actor.m_worlds[batch['node']]
                renderer.draw(batch, place, body.m_tint, limit=0.5)
        body.m_outline.draw(shown, matrix, body.m_world, CAMERA[0],
                            poser.m_position, poser.m_moves.m_size,
                            body.m_line)


class c_stands_view:
    """`follow` a `c_stands`, then `step` and `picture` once a frame."""

    def __init__(self, files, scale=1):
        self.m_files, self.m_scale = files, scale
        self.m_renderer, self.m_drawn = None, False     # by the worker
        self.m_worker = ThreadPoolExecutor(1)
        self.m_worker.submit(self._prepare)     # it takes a while, too
        self.m_figures = {}             # by player, number and costume
        self.m_there = [None, None]
        self.m_stands, self.m_failed = None, set()

    def close(self):
        self.m_worker.shutdown(wait=False, cancel_futures=True)

    def follow(self, stands):
        self.m_stands, self.m_there = stands, [None, None]
        stands.m_ready = self.ready

    def _wanted(self, number, color):
        # Two players may choose the same one, each with a pose of its own.
        return [(player, number, color)
                for player, place in enumerate(self.m_stands.m_places)
                if (place.m_number, place.m_color) == (number, color)]

    def ready(self, number, color):
        """Begin to read what is wanted; true once it is there."""
        keys = self._wanted(number, color)
        for key in keys:
            if key not in self.m_figures:
                self._forget()
                self.m_figures[key] = self.m_worker.submit(
                    self._read, number, color)
        return all(self.m_figures[key].done() for key in keys)

    def _forget(self):
        """Only the last few models stay."""
        for key in list(self.m_figures):
            if len(self.m_figures) < KEPT:
                break
            if key not in self.m_there and self.m_figures[key].done():
                del self.m_figures[key]
                if self.m_renderer is not None:
                    self.m_renderer.forget()

    def _read(self, number, color):
        if any(name not in self.m_files for name in needed(number, color)):
            return None                 # an archive without this costume
        with c_unswept():
            self._prepare()
            figure = _c_figure(self.m_renderer, self.m_files, number, color)
            if not self.m_drawn:
                # The first picture of all takes long. Nobody else draws yet.
                self.m_drawn = True
                figure.begin(0)
                figure.draw(self.m_renderer, camera_matrix(*CAMERA))
                self.m_renderer.finish((0.0, 0.0, 0.0, 0.0))
            return figure

    def _prepare(self):
        if self.m_renderer is None:
            with c_unswept():
                self.m_renderer = c_renderer(self.m_scale)

    def _figure(self, key):
        """The model, or None where it cannot be read; that is told once.

        Without a graphics card there is none at all, which is an error.
        """
        future = self.m_figures.get(key)
        if future is None or not future.done() or key in self.m_failed:
            return None
        try:
            return future.result()
        except Exception:
            if self.m_renderer is None:
                raise
            self.m_failed.add(key)
            traceback.print_exc()
            return None

    def step(self):
        """One frame; who has just come begins to move."""
        for player, place in enumerate(self.m_stands.m_places):
            key = place.m_who and (player, *place.m_who)
            figure = self._figure(key) if key else None
            if figure is None:
                self.m_there[player] = None
            elif self.m_there[player] != key:
                self.m_there[player] = key
                figure.begin(player)
            else:
                figure.step()

    def picture(self):
        """RGBA bytes on nothing, or None while nobody can be seen."""
        seen = [self._figure(key) for key, place in zip(
            self.m_there, self.m_stands.m_places) if key and (
                not place.m_hidden)]
        if not seen:
            return None
        matrix = camera_matrix(*CAMERA)
        for figure in seen:
            figure.draw(self.m_renderer, matrix)
        return self.m_renderer.finish((0.0, 0.0, 0.0, 0.0))

    def size(self):
        return self.m_renderer.m_size[:2]
