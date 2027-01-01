"""A match from the files of an opened archive: who fights, and where.

`c_fight` puts two fighters on a stage and plays them with the original camera
(`fight_camera.py`), 60 frames a second. Others may look at it with a
camera of their own: `c_free_camera` goes anywhere, `c_eyes` looks out of a
fighter's head. The match does not notice.
"""
from functools import partial
import math

import numpy as np

from arika.fight.ball_ring import c_ball_ring
from arika.fight.blasts import THROWERS, c_blasts, look
from arika.fight.bystanders import bystanders
from arika.stage.breaks import (
    MOST_THINGS, NEITHER, NO_STAGE, c_stage_things, puff_files)
from arika.fight.computer import c_computer
from arika.formats import builds
from arika.formats.cht import parse_cht
from arika.fight.fight_body import c_skeleton
from arika.fight.fight_camera import c_fight_camera, turn
from arika.fight.fighter import (
    DOWN, HEAVY, JUMP, LIGHT, UP, c_fighter, c_moves, step_match)
from arika.fight.gaze import LOOKS_AT, c_gaze
from arika.fight.fight_screen import (
    STRONG_NAME, WHITE, c_challenger_words, in_a_row, name_letters)
from arika.screens.native_card_data import FIGHTERS
from arika.fight.game import OTHER, RETRY, c_continue, c_run
from arika.formats.hits import PARRIES, c_hits
from arika.rules import touch
from arika.fight.last_fight import CELL, RING, c_cell_arrives, c_finale
from arika.formats.models import parse_motions
from arika.fight.native_fight_data import (
    CHEERS, HEIGHT, SECOND_CHEERS, SECOND_STARTS, START_APART, STARTS)
from arika.fight.native_hit_data import PUSHES
from arika.fight.native_sound_data import SPARK
from arika.fight.nimbus import ride
from arika.fight.rewards import brought_card
from arika.fight.rounds import (
    CHEER, FIGHT, LEAVE, SECONDS, WINS, c_rounds)
from arika.fight.scene_script import scripts as scene_scripts
from arika.fight.scenes import (
    LOSER, c_after_a_match, c_before_a_match, c_film, entrance_script,
    film_script, stage_script, winner_script)
from arika.stage.planet import BALL, STAGE as PLANET, c_planet
from arika.fight.scouter import READS_FOR, c_scouter
from arika.fight.shade import color_of
from arika.fight.shots import c_house, flares, model, models
from arika.fight.skills import c_skills
from arika.fight.speech import (
    ARRIVES, HAS_LOST, HAS_WON, SCENE, c_face, face_programs, line_file, pick)
from arika.stage.stage_walls import house, read_walls
from arika.stage.ruin import ALWAYS, STAGE as RUIN, c_ruin, layouts
from arika.stage.stage_areas import (
    AREAS, SCENES, may_follow, sends_away)
from arika.stage.stage_flows import copies
from arika.formats.stages import parse_hit, parse_stg
from arika.fight.training import c_partner, c_training_rounds
from arika.fight.tremble import KNOCKED_OUT, c_trembles

COMMON = 'ply/p00/p00x.pmt'                 # motions that all may use
HOUSE = 'ply/exthit.hit'                    # the floor and walls of Buu's
SAME_GROUND = {8: 1, 9: 2}                  # the night stages
STAGES = tuple(STARTS)
START = 0x10                            # leaves a scene; not for fighters
CHOOSES = {'up': UP, 'down': DOWN, 'confirm': HEAVY | JUMP | LIGHT,
           'start': START}
STANDING = 101                              # a motion
# How a match of a game for one player ends.
NEXT, SAME, CHANGE, GIVE_UP = 'next', 'same', 'change', 'give up'
JOINED = 'joined'                       # by somebody else


def stage_files(stage, area='a'):
    """Names of the layout and walls, and of the models and pictures."""
    ground = SAME_GROUND.get(stage, stage)
    return ('stg/s%02d/s%02d%s' % (ground, ground, area),
            'stg/s%02d/s%02d%s' % (stage, stage, area))


def fighter_file(number):
    return 'ply/p%02d/p%02d' % (number, number)


def needed(stage, numbers, skills=None):
    """The files without which the match cannot be shown."""
    names = [COMMON]
    for area in AREAS.get(stage, 'a'):
        ground, looks = stage_files(stage, area)
        names += [ground + '.stg', ground + '.hit', looks + '.mdl',
                  looks + '.pix']
    for index, number in enumerate(numbers):
        taught = (skills[index].m_shared, skills[index].m_own) if (
            skills) else ()
        name = fighter_file(number)
        names += [name + 'act.cht', name + 'act.pmt', name + 'a.mdl',
                  name + 'a.pix', look(number) + '.mdl',
                  look(number) + '.pix']
        if number in THROWERS:
            ball = look(number, THROWERS[number])
            names += [ball + '.mdl', ball + '.pix']
        if 'e26388' in models(number, *taught):
            names.append(HOUSE)
        for shot in models(number, *taught):
            names += [model(shot) + '.mdl', model(shot) + '.pix']
        for flare in flares(number, *taught):
            names += [flare + '.ebz', flare + 'z.mdl', flare + 'z.pix']
    return names + puff_files(stage)


def lacking(files, stage, numbers, skills=None):
    """Those of them that are not there.

    An effect of the arcade disc has its shapes in itself, and not all of the
    later ones were there.
    """
    effects = ('.ebz', 'z.mdl', 'z.pix') if (
        builds.current() == builds.ARCADE) else ()
    return [name for name in needed(stage, numbers, skills)
            if name not in files and not name.endswith(effects)]


# How many frames all stand still when a super begins.
STILL, DARK = 50, 0.35                  # and how bright the stage is then


_PARSED = {}                            # motion files, by the last ones used


def motions_of(data):
    """`parse_motions`; the file that all share is read again and again."""
    found = _PARSED.pop(id(data), None) or (data, parse_motions(data))
    _PARSED[id(data)] = found                   # held, so its id stays taken
    while len(_PARSED) > 6:
        del _PARSED[next(iter(_PARSED))]
    return found[1]


class c_motions:
    """The motions of one fighter by their number and variant."""

    def __init__(self, files, number, kind='act'):
        """`kind` is `sel` for the character select, which has its own."""
        name = fighter_file(number) + kind
        common = COMMON if kind == 'act' else name + '.pmt'
        banks = [{motion['name'].removesuffix('.mot'): motion for motion in
                  motions_of(files[source])['motions']}
                 for source in (name + '.pmt', common)]
        self.m_bones = {bone['name']: bone['flags'] for bone in
                        motions_of(files[common])['bones']}
        self.m_motions = {}
        for action in parse_cht(files[name + '.cht'])['actions']:
            for variant in action['variants']:
                if variant['resource_bank'] in (0, 1):
                    motion = banks[variant['resource_bank']].get(
                        variant['motion_name'])
                    if motion is not None:
                        self.m_motions[action['motion_id'],
                                       variant['variant']] = motion

    def lengths(self):
        return {key: motion['frame_count']
                for key, motion in self.m_motions.items()}

    def trails(self):
        """The way of the bone `Trans`, by which a motion moves a fighter."""
        return self._tracks('translation', (0.0, 0.0, 0.0))

    def turns(self):
        """How that bone turns, which some throws add to a fighter's angle."""
        return self._tracks('rotation', (0.0, 0.0, 0.0, 1.0))

    def _tracks(self, kind, still):
        out = {}
        for key, motion in self.m_motions.items():
            for node in motion['nodes']:
                if node.get('name') == 'Trans':
                    track = node['tracks'][kind]
                    if any(tuple(value) != still for value in track['values']):
                        out[key] = track['times'], track['values']
        return out


class c_fight:
    """Two fighters on a stage; `step` plays one frame."""

    m_demo = None                       # what was drawn for a demo fight

    def __init__(self, files, stage, numbers, start=0, seconds=SECONDS,
                 wins=WINS, scenes=False, versus=None, computers=(None, None),
                 run=None, training=None, skills=None,
                 cards=(None, None), duel=None):
        """With `scenes` those are shown that the archive has.

        `computers` tells for each whether the computer plays it: as which of
        the ten opponents of Z Survivor, from 0, or None. `versus` tells that
        both are played by somebody, or by nobody.

        With a `c_run` the first one plays a match of the original game. It
        ends once, and `m_result` tells how. A `c_training` tells how both
        train, without rounds or scenes. `skills` has a `c_skills` for each,
        which its card gives it, and `cards` those of both players in Versus.
        A `c_duel` is a fight against somebody who joined a game.
        """
        self.m_skills = skills or (run.skills() if run is not None else [
            c_skills() for _number in numbers])
        missing = lacking(files, stage, numbers, self.m_skills)
        if missing:
            raise ValueError('not in the archive: ' + ', '.join(missing))
        self.m_stage, self.m_numbers = stage, tuple(numbers)
        self.m_run, self.m_training, self.m_duel = run, training, duel
        if training is not None:
            scenes, computers, versus = False, (None, None), True
        if run is not None:
            computers, versus, wins = (None, run.m_place), False, run.m_wins
        self.m_computers = tuple(computers)
        if versus is None:
            versus = computers[0] is not None or computers[1] is None
        self.m_grounds, self.m_ruin = [], None  # walls and things by area
        for area in AREAS.get(stage, 'a')[:1 if stage == RUIN else 2]:
            ground = stage_files(stage, area)[0]
            scene, hits = parse_stg(files[ground + '.stg']), parse_hit(
                files[ground + '.hit'])
            looks, things = layouts(scene) if stage == RUIN else (
                scene,), c_stage_things(scene, stage)
            self.m_grounds += [(read_walls(look, hits), things)
                               for look in looks]
            if stage == RUIN:
                self.m_ruin = c_ruin(looks[1])
        self.m_area, self.m_leaves, self.m_dawn = 0, None, None
        self.m_walls, self.m_things = self.m_grounds[0]
        self.m_built = parse_hit(files[HOUSE]) if HOUSE in files else None
        self.m_planet = c_planet() if stage == PLANET else None
        self.m_bystanders = bystanders(stage)
        self.m_copies = copies(stage)           # lightning, water and smoke
        self.m_motions = {number: c_motions(files, number)
                          for number in set(numbers)}
        self.m_hits = {number: c_hits(files[fighter_file(number) + 'act.cht'])
                       for number in set(numbers)}
        self.m_skeletons = [c_skeleton.of(
            files[fighter_file(number) + 'a.mdl'], self.m_motions[number],
            self.m_motions)
            for number in numbers]
        for skeleton, number in zip(self.m_skeletons, numbers):
            skeleton.m_gaze = c_gaze(number)
        if training is not None:
            self.m_walls.m_crates = training.crates()
        self.m_which = start
        self.m_places = self._places(self._start())
        scripts = [stage_script(stage)] + [
            entrance_script(number) for number in numbers]
        ends = [LOSER] + [winner_script(number) for number in numbers]
        self.m_scenes = {name: files[name] for name in scripts + ends
                         if name in files} if scenes else {}
        if scenes:                              # and what is said in them
            self.m_scenes.update({
                name: data for name, data in files.items()
                if name.startswith(tuple(
                    line_file(number, '') for number in numbers))})
        self.m_films = [scene_scripts(files[film_script(number)]) if (
            film_script(number) in files) else [] for number in numbers]
        self.m_talks = [face_programs(files[name]) if name in files else None
                        for name in (fighter_file(number) + '.ani'
                                     for number in numbers)]
        self.m_age, self.m_rules = 0, (seconds, wins, all(
            name in self.m_scenes for name in ends), versus)
        self.m_pressed = (~0, ~0)       # what is held does not count
        self.m_choices = []             # buttons of a menu, by their names
        self.m_tally = None                     # with one, results follow
        self.m_records = None, None             # what cards learn from
        self.m_cards = tuple(cards)
        self.restart()

    def _cards(self):
        """0x2CBF10: of both; each opponent of a game brings one."""
        if self.m_run is None:
            return self.m_cards
        return (getattr(self.m_run, 'm_card', None),
                brought_card(self.m_numbers[1], self.m_skills[1]))

    def restart(self):
        """The match from its first round, and what comes before it."""
        self.m_rounds = self._make_rounds()
        self.m_rounds.m_tally = self.m_tally
        self.m_gains = None             # what the card of the first one got
        if getattr(self.m_run, 'm_card', None) is not None:
            self.m_rounds.m_waits = True
            self.m_records = self.m_run.m_record, None
        if self.m_run is not None and not self.m_run.m_rated:
            self.m_rounds.m_waits = True        # app 34 comes in any case
        self._begin_records()
        self.m_rounds.m_starts = [one.begins() for one in self.m_skills]
        self.m_rounds.m_supers = list(self.m_rounds.m_starts)
        for one in self.m_skills:
            one.m_eaten = False
        self.m_scouters = [
            c_scouter(card, side) for side, card in enumerate(self._cards())
            if card is not None]
        self.m_rounds.m_holds = READS_FOR * bool(self.m_scouters)
        card = self._cards()[0]                     # 0x3E80C0
        self.m_ring = c_ball_ring(None if self.m_run is None else (
            0 if card is None else card.balls))
        self.m_result = self.m_asks = self.m_finale = None
        self.m_joins = None             # the words when somebody does
        for self.m_walls, self.m_things in reversed(self.m_grounds):
            self._repair()
        if self.m_ruin is not None:
            self.m_ruin.restart()
        if self.m_area:
            self.m_area = 0
            self.m_places = self._places(self._start())
        self.m_clicks = []                      # what a menu sounds like
        if self.m_run is not None:
            self.m_run.m_rating.begin_match(self.m_run.stronger())
        self._choose_lines()
        self.m_before = None
        self._begin()
        if self.m_scenes and self.m_run is not None and self.m_run.last() and (
                self.m_stage == RING and self.m_numbers[1] == CELL):
            self.m_before = c_cell_arrives(
                self.m_scenes, self.m_fighters, self._pose,
                bone=self._hand, strike=self.m_walls.strike)    # 0x3E6D90
        elif self.m_scenes:
            self.m_before = c_before_a_match(
                self.m_scenes, self.m_stage, self.m_fighters,
                self.m_camera.camera(), self._pose, self._head,
                [self._line(index, ARRIVES) for index in range(2)])

    def _joined(self, new):
        """0x3E7A20: Start of whom no fighter belongs to, in the original game.

        The fight is over then, whatever it was.
        """
        if self.m_joins is None:
            if not (isinstance(self.m_run, c_run) and new & START) or (
                    self.m_asks is not None or self.m_finale is not None or (
                        self.m_rounds.m_phase in (CHEER, LEAVE))):
                return False
            self.m_joins, self.m_clicks = c_challenger_words(), [
                c_challenger_words.SOUND]
        self.m_joins.step()
        if self.m_joins.done():
            self.m_result = JOINED
        return True

    def _make_rounds(self):
        return c_rounds(*self.m_rules) if (
            self.m_training is None) else c_training_rounds(self.m_training)

    def _choose_lines(self):
        """0x1E8AB0: once for a match."""
        one, two = self.m_numbers
        self.m_lines = pick(one, two), pick(two, one)

    def _line(self, index, when):
        return line_file(
            self.m_numbers[index], self.m_lines[index][0][when][0])

    def _faces(self):
        """Lips begin with the voice."""
        speech, last = self.speech(), self.last_scene()
        if last is not None and last.m_lips is not None:
            self.m_faces[1].talk(SCENE, last.m_lips)
        elif last is None and speech is not None and (
                speech.m_begins is not None):
            index, when = (self.m_before.m_who, ARRIVES) if (
                self.m_before is not None) else self.m_says
            self.m_faces[index].talk(
                when, self.m_lines[index][0][when][1])
        for face, fighter in zip(self.m_faces, self.m_fighters):
            face.make(fighter.m_makes, fighter.m_super_form)
            fighter.m_makes = []
            face.step()

    def speech(self):
        """The `c_speech` of the scene that is shown, or None."""
        scene = self.m_before or self.m_finale or self.m_after
        return scene.m_speech if scene is not None else None

    def landed(self):
        """What the stage sounds like in this frame: which, how far, where."""
        last = self.last_scene()
        return [*self.m_blasts.m_landed, *self.m_things.m_sounds] if (
            last is None) else last.m_landed

    @property
    def m_broken(self):
        """The nodes of the stage that broke."""
        return self.m_things.m_broken

    def struck(self):
        """What breaks in this frame: which, where, which way, how hard."""
        last = self.last_scene()
        return self.m_things.m_struck if last is None else last.m_struck

    def scene(self):
        """The scene that is shown instead of the match, or None."""
        return self.m_before or self.m_after or self.m_finale

    def shaken(self):
        """What was struck, but stands."""
        return self.m_things.m_shaken if self.last_scene() is None else ()

    def last_scene(self):
        """One of `last_fight.py`, when that is shown."""
        if isinstance(self.m_before, c_cell_arrives):
            return self.m_before
        return self.m_finale

    def _begin(self, rated=True):
        """A round: both back to where they began."""
        self.m_after, self.m_still, self.m_film = None, 0, None
        self.m_leaves = self.m_dawn = None
        falls = self.m_ruin is not None and not self.m_area and (
            self.m_ruin.ruined())
        if falls:                               # 0x26E470: where both are
            self.m_area = 1                     # was told before that
            self.m_walls = self.m_grounds[1][0]
            self.m_walls.m_broken = self.m_things.m_broken
            self.m_places = [self._ground(x, z)
                             for x, _y, z in self.m_places]
        self._set_up(self.m_places)
        if falls:
            self.m_places = self._places(self._start())
        self.m_camera, self.m_trembles = (
            self._make_camera(), c_trembles())
        if self.m_ruin is not None and self.m_area:
            self.m_trembles.start(*ALWAYS)
        if self.m_planet is not None:
            self.m_planet.reset(self.m_camera.m_target)
        self.m_rounds.begin(self.m_fighters)
        if self.m_run is not None:
            if rated:
                self.m_run.m_rating.begin_round()
            self.m_fighters[0].m_rating = self.m_run.m_rating
            if hasattr(self.m_run, 'enters'):
                self.m_run.enters(self.m_fighters[0])

    def lifts(self):
        """Pieces of the ground that are not where the file has them."""
        return self.m_ruin.parts() if self.m_area and (
            self.m_ruin is not None) else {}

    def _set_up(self, places):
        self.m_walls.move(self.lifts())
        self.m_fighters = [c_fighter(
            c_moves(number, self.m_motions[number].lengths(),
                    self.m_motions[number].trails(),
                    self.m_hits[number].m_hits,
                    self.m_motions[number].turns()), place,
            self.m_walls.floor, partial(self.m_walls.wall, side=side), skills)
            for side, (number, place, skills) in enumerate(zip(
                self.m_numbers, places, self.m_skills))]
        for tint in self._colour():
            tint.m_now = tint.m_plain
        self.m_walls.m_houses = []
        self._face_off()
        self.m_faces = [c_face(programs) for programs in self.m_talks]
        for fighter in self.m_fighters:
            fighter.m_reach = self._hand
            fighter.m_asks = partial(self._sends_away, fighter)
        self._computers()
        for fighter in self.m_fighters:
            fighter.begin()
        for skeleton in self.m_skeletons:
            skeleton.restart()
        self._pose()
        self._begin_blasts()

    def eyes(self, who):
        """Which fighter it is through whose eyes one looks."""
        return who

    def pair(self):
        """Who is looked at."""
        return self.m_fighters

    def _face_off(self):
        one, two = self.m_fighters
        one.m_other, two.m_other = two, one

    def _make_camera(self):
        return c_fight_camera(self.m_fighters)

    def _colour(self):
        """0x1F1EB8: nobody is plain white at night."""
        tints = [fighter.m_tint for fighter in self.m_fighters]
        for tint in tints:
            tint.m_plain = color_of(self.m_stage, self.m_area)
        return tints

    def _begin_blasts(self):
        self.m_blasts = c_blasts(
            self.m_fighters, self._hand, self._body, self._blow,
            self.m_walls.strike, self._hurt)
        self.m_houses = []

    def _start(self):
        """Where a round begins: a line of the area."""
        lines = (SECOND_STARTS if self.m_area else STARTS)[self.m_stage]
        return lines[self.m_which % len(lines)]

    def _sends_away(self, two, hit, one):
        """0x1CC954: does this blow end in the other area?"""
        return len(self.m_grounds) > 1 and sends_away(
            self.m_stage, self.m_area, hit, one, two, self._ground_below)

    def _ground_below(self, fighter):
        """0x3002D0: the flags of what is below."""
        x, y, z = fighter.m_position
        stop = self.m_walls.floor((x, y + 0.5, z), (x, y - 1000.0, z), 0.1)
        return 0 if stop is None else stop.m_flags

    def _crumbles(self):
        """Stage 5: what broke counts, and in the ruins the ground moves."""
        for node, *_rest in self.m_things.m_struck:
            self.m_ruin.broke(self.m_things.m_nodes[node]['state_control'][
                'handler_index'])
        if self.m_area:
            for quake in self.m_ruin.step(self.m_rounds.m_phase == FIGHT):
                self.m_trembles.start(*quake)
            self.m_walls.move(self.lifts())

    def _leave_area(self):
        """0x2AD780: the scene in which both go to the other area."""
        for two in self.m_fighters:
            sent, two.m_sent = two.m_sent, False
            if sent and self.m_leaves is None and may_follow(
                    two.m_other, two) and (
                        self.m_training is not None or (
                            self.m_rounds.m_left != 0)):
                self._cut()
                self.m_leaves = SCENES[self.m_stage](
                    two.m_other, two, self.m_area, self.m_camera, self._pose)

    def _go_over(self):
        """0x23B140: walls, floors and things are now those of the other."""
        self.m_area = self.m_leaves.m_area
        self._colour()
        self.m_walls, self.m_things = self.m_grounds[self.m_area]
        self.m_walls.m_houses = []
        self.m_places = self._places(self._start())
        for side, fighter in enumerate(self.m_fighters):
            fighter.m_floor = self.m_walls.floor
            fighter.m_wall = partial(self.m_walls.wall, side=side)
        self._begin_blasts()

    def train(self, what=None):
        """The pause menu changed something, or resets the numbers."""
        if what == 'reset':
            self.m_rounds.reset()
        elif what == 'crates':
            self.furnish()
        elif what == 'opponent':
            self._computers()
        elif what in ('super', 'ki'):
            self.m_rounds.tell()
            if what == 'super':
                self.m_rounds.fill_super()

    def furnish(self):
        """0x407920: what stands in the room, and both to their places."""
        asked = self.m_training.crates()
        if asked == self.m_walls.m_crates:
            return
        self.m_walls.m_crates = asked
        self._repair()
        self.m_places = self._places(self._start())
        rounds = self.m_rounds
        counts, history = rounds.m_counts, rounds.m_history
        self._begin()
        rounds.m_counts, rounds.m_history = counts, history

    def _repair(self):
        """0x23F850"""
        self.m_things.repair()
        self.m_walls.m_broken = self.m_things.m_broken

    def _hurt(self, one, hit, node, spot, way):
        self.m_things.hurt(node, one.hurts(hit), spot, way,
                           PUSHES[hit.m_data[6] & 15][0])

    def _smash(self, one, hit):
        """0x2AE200: a blow meets things that break, each once.

        Each of its balls is swept to the left hand.
        """
        if hit.m_flags & (NO_STAGE | NEITHER):
            return
        hand = None
        for middle, radius in self._blow(one, hit):
            hand = hand or tuple(self._hand(one, 'LHand', (0, 0, 0)))
            middle = tuple(float(value) for value in middle)
            for thing, spot in self.m_walls.smash(middle, hand, radius):
                if len(one.m_smashed) >= MOST_THINGS:
                    return
                if thing.m_control in one.m_smashed or (
                        thing.m_control is None):
                    continue
                one.m_smashed.append(thing.m_control)
                self._hurt(one, hit, thing.m_control, spot, (
                    math.sin(one.m_angle), 0.0, math.cos(one.m_angle)))
                one.m_sparks.append((SPARK, hit.m_spark, 0, spot, 1.0, 0.0))
                one.stop(hit.m_stop)

    def back(self):
        """0x407150: both stand still at once, where they are."""
        for fighter in self.m_fighters:
            fighter.enter(0)
        self._repair()

    def _computers(self):
        if self.m_training is not None:
            other = self.m_fighters[1]
            other.m_computer = c_partner(other, self.m_training) if (
                self.m_training.partner()) else None
            other.m_sees = lambda: ()
            return
        for fighter, rank in zip(self.m_fighters, self.m_computers):
            if rank is not None:
                fighter.m_computer = c_computer(
                    fighter, rank, self.m_rules[0], rating=(
                        self.m_run.m_rating if self.m_run is not None and (
                            self.m_run.m_rated) else None))
                fighter.m_sees = lambda other=fighter.m_other: (
                    self.m_rounds.m_left, self.m_blasts.of(other))

    def _end(self):
        """0x3E5160: the winner's scene has a place of its own."""
        shown = self.m_rounds.shown()
        cheers = SECOND_CHEERS if self.m_area else CHEERS
        self.m_walls.move(self.lifts())
        if self.m_planet is not None:
            self.m_planet.reset((0.0, 0.0, 0.0))
        self._set_up([self._ground(*cheers[self.m_stage][index != shown])
                      for index in range(2)])
        won = shown == self.m_rounds.won()
        self.m_says = shown, HAS_WON if won else HAS_LOST
        self.m_after = c_after_a_match(
            self.m_scenes, self.m_fighters, shown, won,
            self.m_camera.camera(), self._pose, self._head,
            self.m_lines[shown][1],
            self._line(*self.m_says))

    def _houses(self):
        """0x3D94D0: they stand from the frame on when they are as large."""
        standing = [shot for shot in self.m_blasts.m_beams if (
            isinstance(shot, c_house) and shot.m_stands)]
        if [one for one, _objects in self.m_houses] != standing:
            self.m_houses = [(shot, house(
                self.m_built, shot.m_place, shot.m_faced))
                for shot in standing] if self.m_built else []
            self.m_walls.m_houses = [
                (self.m_fighters.index(shot.m_owner), objects)
                for shot, objects in self.m_houses]

    def _places(self, line):
        """0x23AC90: to both sides of the middle of a line.

        The ground is searched from 100 like in the game, so as not to land on
        a roof; the hill of stage 12 is higher.
        """
        x, z = (line[0] + line[2]) / 2, (line[1] + line[3]) / 2
        dx, dz = line[2] - line[0], line[3] - line[1]
        length = math.hypot(dx, dz) or 1.0
        out = []
        for way in (-START_APART, START_APART):
            a, b = x + dx / length * way, z + dz / length * way
            out.append(self._ground(a, b))
        return out

    def _ground(self, x, z):
        stop = next(filter(None, (self.m_walls.floor(
            (x, top, z), (x, -100.0, z)) for top in (100.0, 1000.0))), None)
        return x, stop[1] - 1.5 if stop else 0.0, z

    def step(self, buttons=(0, 0)):
        """One frame; false when the fighters stood still, or began again."""
        moved = self._play(buttons)
        if moved:
            self._faces()
            self._step_bystanders()
        return moved

    def _step_bystanders(self):
        """Those beside the fight; some wait for a thing that breaks."""
        broke = [self.m_things.m_nodes[node]['state_control'][
            'primary_name'] for node, *_rest in self.m_things.m_struck] if (
                self.m_bystanders) else ()
        for other in self.m_copies:
            other.step()
        for other in self.m_bystanders:
            if self.m_planet is not None:
                other.carry(self.m_planet.parts()[BALL])
            if other.AREA == self.m_area:
                for name in broke:
                    other.broke(name or '')
            other.step([one.m_position for one in self.pair()])

    def _play(self, buttons):
        new = [now & ~old for now, old in zip(buttons, self.m_pressed)]
        self.m_pressed = tuple(buttons)
        self.m_clicks = list(self.m_ring.step())
        buttons = tuple(held & ~START for held in buttons)
        if self.m_result is not None:
            return False
        if self._joined(new[1]):
            return False
        if self.m_finale is not None:
            if self.m_finale.step(bool(new[0] & START)):
                self.m_result = NEXT
            self.m_clicks = self.m_finale.m_sounds
            return True
        if self.m_before is not None:
            if self.last_scene() is not None:
                self.m_clicks = self.m_before.m_sounds
                self.m_things.broke(self.m_before.m_broken)
            if self.m_before.step(self._skips(new)):
                self.skip()
                return False
            return True
        if self.m_after is not None:
            self.m_after.step()
            if self.m_asks is not None:
                self._ask(new[0])
                return True
            speech = self.m_after.m_speech
            self.m_rounds.m_speaks = speech is not None and speech.speaks()
            self.m_rounds.step(False)
            if self._leaves():
                return True
            if self.m_rounds.m_next:
                self._choose_lines()
                self._begin()
            return True
        if self.m_leaves is not None:
            self.m_things.rest()
            self.m_trembles.step()
            over = self.m_leaves.step()
            if self.m_leaves.m_area != self.m_area:
                self._go_over()
            self.m_clicks = self.m_leaves.m_sounds
            if over:
                self.m_leaves, self.m_dawn = None, self.m_leaves.m_veil
            return True
        if self.m_dawn is not None:             # it is still getting light
            self.m_dawn.step()
            self.m_dawn = self.m_dawn if self.m_dawn.busy() else None
        if self.m_still:                        # 0x2D54B0: during a super
            self.m_still -= 1
            self._roll_film()
            for fighter in self.m_fighters:
                fighter.m_sparks, fighter.m_heard, fighter.m_news = [], [], []
            self.m_blasts.quiet()
            self.m_things.rest()
            self.m_trembles.rest()
            return True
        if self.m_scouters:
            for scouter in self.m_scouters:
                scouter.step()
            self.m_clicks = [sound for scouter in self.m_scouters
                             for sound in scouter.m_sounds]
            self.m_scouters = [
                one for one in self.m_scouters if not one.done()]
        moved = self.m_rounds.moves()
        if self.m_training is not None:
            self.m_rounds.m_history.step(buttons[0])
        self.m_things.rest()
        if moved:
            self._match(buttons)
            self._leave_area()
            self.m_things.turn()
            if self.m_ruin is not None:
                self._crumbles()
            self._houses()
            for fighter in self.m_fighters:
                ride(fighter)
                for shake in fighter.m_shakes:
                    self.m_trembles.start(*shake)
            self._roll_film()
            for index, fighter in enumerate(self.m_fighters):
                for what, *rest in fighter.m_news:
                    if what == 'still' and self._stands_still(index):
                        self.m_still = STILL                    # 0x2D51A8
                        self.film(index, int(fighter.m_mirrored))
                    elif what == 'film':
                        self.film(index, *rest)
                    elif what == 'cut':
                        self._cut(index)
                    elif what == 'slow':
                        self.m_rounds.slows(*rest, 3)
            if self.m_planet is not None:
                self.m_planet.step(self.m_camera.m_target)
                self.m_walls.move(self.m_planet.parts())
        if self.m_asks is not None:             # no scenes to show
            self._ask(new[0])
            return moved
        slow, fights = self.m_rounds.m_slow, self.m_rounds.m_phase == FIGHT
        self.m_rounds.step(moved)
        if any(self.m_records):
            self._record(moved, fights and self.m_rounds.m_phase != FIGHT)
        if self.m_rounds.m_slow > slow:         # 0x2D5220
            self.m_trembles.start(*KNOCKED_OUT)
        self.m_trembles.step()
        self.m_age += 1
        if self.m_run is not None:
            if moved and not self.m_rounds.elsewhere():
                self.m_run.m_rating.step()
                if hasattr(self.m_run, 'watch'):
                    self.m_run.watch(self.m_fighters[0])
            if self._leaves():
                return moved
        if self.m_rounds.m_next:
            if self.m_run is not None and self.m_rounds.m_winner != 0:
                self.m_run.m_rating.lost_round()
            self._begin()
            return False
        if self.m_rounds.m_phase == CHEER and self.m_rounds.elsewhere():
            self._end()
        return moved

    def _match(self, buttons):
        step_match(self.m_fighters, buttons, self.m_camera, self._meets,
                   self._pose, self.m_blasts, self._smash)

    def _stands_still(self, _index):
        """Does all wait while this one begins a super?"""
        return True

    def _leaves(self):
        """0x3E75D0: what follows a match of a game, if anything."""
        if self.m_run is None or self.m_rounds.m_phase != LEAVE:
            return False
        won = self.m_rounds.m_ended
        if self.m_rounds.stays():                   # 0x3EA0C0, app 28
            if self.m_gains is None:
                if won == 0 and hasattr(self.m_run, 'leaves'):
                    self.m_run.leaves(
                        self.m_fighters[0], self.m_rounds.m_left,
                        self.m_rules[0])
                self.m_gains = self.m_run.gains(won == 0)
            return True
        if won == 1 and not self.m_run.m_rated:     # 0x3E7774
            self.m_result = GIVE_UP
        elif won == 1:
            self.m_asks = c_continue()
        elif won == 0 and self.m_rounds.m_next:
            self.m_run.won()
            if self.m_run.over() and self.m_scenes and (
                    self.m_stage == RING and self.m_numbers[1] == CELL):
                self._set_up(self.m_places)
                self.m_after = None
                self.m_finale = c_finale(
                    self.m_scenes, self.m_fighters, self._pose,
                    self.m_run.m_known)
            else:
                self.m_result = NEXT
        return won in (0, 1)

    def _begin_records(self):
        for record in self.m_records:
            if record is not None:
                record.begin()

    def _record(self, moved, over):
        """What counts for the cards of the two."""
        for index, record in enumerate(self.m_records):
            if record is None:
                continue
            one, two = self.m_fighters[index], self.m_fighters[1 - index]
            if moved:
                record.watch(one.m_news, two.m_news)
            if over and self.m_rounds.m_winner == index:
                record.won_round(one.m_health)

    def gains_seen(self):
        """The results of the card are over; what follows the match?"""
        self.m_gains, self.m_rounds.m_waits = None, False

    def _ask(self, new):
        """Does it go on after a defeat?"""
        asks = self.m_asks
        pressed = {name for name, buttons in CHOOSES.items() if new & buttons}
        pressed.update(self.m_choices)
        self.m_choices.clear()
        self.m_clicks = asks.step(pressed)
        if asks.m_rises and self.m_after is not None:
            self.m_fighters[0].play(STANDING)
        if asks.m_result is not None:
            self.m_result = {RETRY: SAME, OTHER: CHANGE}.get(
                asks.m_result, GIVE_UP)
            if self.m_result != GIVE_UP:
                self.m_run.goes_on()

    def tell(self, tally, records=(None, None)):
        """Count who wins, and keep the last picture for the results.

        `records` has a `c_record` for each player with a card.
        """
        self.m_tally = self.m_rounds.m_tally = tally
        self.m_records = records
        self._begin_records()

    def winner(self):
        """Whose results are to be shown now; None before that."""
        return self.m_rounds.m_ended if self.m_rounds.stays() else None

    def go_on(self):
        """0x3E79F0: another match, without the scenes before it."""
        self.m_rounds.m_goes_on = True
        self._begin_records()

    def pauses(self):
        """May it be paused? Not in a scene, nor once it is won."""
        busy = (self.m_before, self.m_after, self.m_finale, self.m_leaves,
                self.m_asks, self.m_result)
        return all(one is None for one in busy) and (
            self.m_rounds.m_phase not in (CHEER, LEAVE))

    def _skips(self, new):
        """0x3E42D0, 0x3F8D00: whose Start leaves the scene that plays.

        Both players leave the look at the stage, and each the own entrance;
        who plays alone leaves them all.
        """
        both = self.m_run is None and self.m_computers == (None, None)
        who = self.m_before.m_who
        if not both:
            return any(one & START for one in new)
        return any(one & START for index, one in enumerate(new)
                   if who in (None, index))

    def skip(self):
        """On to the match itself."""
        if self.m_before is not None:
            self.m_before = None
            self._begin(False)

    def camera(self):
        """The game's, whichever is on."""
        scene = self.m_before or self.m_finale or self.m_after
        return scene.camera() if scene is not None else (
            self.m_trembles.shaken((
                self.m_leaves or self.m_film or self.m_camera).camera()))

    def film(self, index, which):
        """0x1D9730: a camera of one's own, from where it is now."""
        if which < len(self.m_films[index]):
            self.m_film = c_film(
                self.m_films[index][which],
                (self.m_film or self.m_camera).camera(), self.m_fighters,
                index, self._head)

    def _roll_film(self):
        if self.m_film is not None and self.m_film.step():
            self._cut()

    def _cut(self, index=None):
        """0x1D9800: the match goes on from there; only one's own."""
        if self.m_film is None or index not in (None, self.m_film.m_mine):
            return
        self.m_film.stop()
        self.m_camera.take_over(self.m_film.m_camera.steady())
        self.m_film = None

    def light(self):
        """0x23A6C0: how bright the stage is."""
        return DARK if self.m_still and self.scene() is None else 1.0

    def sprites(self, bars=True):
        """What is written over the picture: nothing over a scene."""
        if self.m_before is not None or self.m_finale is not None:
            return []
        over = [one for scouter in self.m_scouters
                for one in scouter.sprites()]
        if not bars or not self._gauges_shown():
            return over + self.m_rounds.m_words.sprites()
        game = self.m_run or self.m_duel and self.m_duel.m_run
        return over + sorted([
            *self.m_rounds.sprites(), *self.m_ring.sprites(), *in_a_row(
                getattr(game, 'm_row', 0), 0)],
                             key=lambda one: one.z)

    def _gauges_shown(self):
        """0x3E7FE0: also while the winner is shown, and behind the results."""
        return self.m_before is None and self.m_finale is None and (
            self.m_asks is None)

    def names(self):
        """0x3E6564: below the gauges; a strong opponent's is red."""
        if not self._gauges_shown():
            return []
        out = []
        for side, (card, number) in enumerate(zip(
                self._cards(), self.m_numbers)):
            strong = side and self.m_run is not None and (
                self.m_run.stronger())
            out += name_letters(
                side, FIGHTERS[number] if card is None else card.name,
                STRONG_NAME if strong else WHITE)
        return out

    def letters(self):
        if self.m_training is not None:
            return self.m_rounds.letters()
        if self.m_before is not None:
            return self.m_before.letters()
        names = [one.name() for one in self.m_scouters if one.name()]
        if names:
            return names
        asks = self.m_asks or self.m_finale
        return asks.letters() if asks is not None else []

    def dark(self):
        if self.m_asks is not None:
            return self.m_asks.m_shade
        if self.m_dawn is not None:
            return self.m_dawn.m_value
        return (self.m_before or self.m_finale or self.m_leaves or
                self.m_rounds).dark()

    def white(self):
        """Is that veil white?"""
        last = self.last_scene()
        if self.m_leaves is not None or self.m_dawn is not None:
            return True                         # to the other area
        return last.white() if last is not None else (
            self.m_asks is not None and self.m_asks.m_white)

    def _head(self, fighter):
        return self._hand(fighter, 'Head', (0.0, 0.0, 0.0))

    def _pose(self):
        for skeleton, fighter in zip(self.m_skeletons, self.m_fighters):
            skeleton.step(fighter)
        if self.scene() is None:                    # no script turns a head
            self._look()
        else:
            for skeleton in self.m_skeletons:
                skeleton.look_ahead()
        for fighter in self.m_fighters:
            fighter.carry_sword()
            fighter.color()

    def _look(self):
        """Each at the other: where its middle is, as high as its head."""
        where = [self._face_at(fighter) for fighter in self.m_fighters]
        for skeleton, fighter, target in zip(
                self.m_skeletons, self.m_fighters, where[::-1]):
            skeleton.look(fighter, target)

    def _face_at(self, fighter):
        (x, _y, z), (_x, y, _z) = (self._hand(
            fighter, bone, (0.0, 0.0, 0.0)) for bone in LOOKS_AT)
        return x, y, z

    def _meets(self, one, two, hit):
        """0x2ADCE0, 0x2AE460: spheres of a blow on spheres of a body."""
        if hit.m_flags & PARRIES:
            return touch(self._blow(one, hit), self._blow(
                two, two.swings()))
        return touch(self._blow(one, hit), self._body(two))

    def _skeleton(self, fighter):
        return self.m_skeletons[self.m_fighters.index(fighter)]

    def _blow(self, fighter, hit):
        return self._skeleton(fighter).blow(fighter, hit)

    def _body(self, fighter):
        return self._skeleton(fighter).body(
            fighter, self.m_hits[fighter.m_moves.m_number], self.m_hits[
                (fighter.m_borrowed or fighter.m_moves).m_number].m_rests)

    def _hand(self, fighter, bone, offset):
        return self._skeleton(fighter).point(fighter, bone, offset)


class c_free_camera:
    """Goes around a point like the camera of the scene editor."""

    def __init__(self):
        self.m_center, self.m_distance = np.zeros(3), 60.0
        self.m_yaw, self.m_pitch, self.m_view = 0.0, 15.0, 45.0

    def take(self, camera):
        """Begin where another camera is."""
        eye, target, _roll, self.m_view = camera
        back = np.subtract(eye, target)
        self.m_center = np.array(target, float)
        self.m_distance = max(1.0, float(np.linalg.norm(back)))
        back = back / self.m_distance
        self.m_pitch = math.degrees(math.asin(max(-1, min(1, back[1]))))
        self.m_yaw = math.degrees(math.atan2(-back[0], back[2]))

    def axes(self):
        """Right, up and back."""
        yaw, pitch = math.radians(self.m_yaw), math.radians(self.m_pitch)
        cy, sy, cp, sp = (math.cos(yaw), math.sin(yaw), math.cos(pitch),
                          math.sin(pitch))
        return np.array(((cy, 0, sy), (sp * sy, cp, -sp * cy),
                         (-cp * sy, sp, cp * cy)))

    def orbit(self, dx, dy):
        self.m_yaw = (self.m_yaw + dx * 0.4) % 360
        self.m_pitch = max(-89.0, min(89.0, self.m_pitch + dy * 0.4))

    def pan(self, dx, dy, height):
        right, up, _back = self.axes()
        amount = 2 * self.m_distance * math.tan(
            math.radians(self.m_view) / 2) / max(1, height)
        self.m_center = self.m_center + amount * (dy * up - dx * right)

    def zoom(self, amount):
        self.m_distance = max(2.0, min(2000.0, self.m_distance * math.exp(
            max(-20, min(20, amount)))))

    def fly(self, right, up, ahead):
        """Move the camera and what it looks at."""
        axes = self.axes()
        self.m_center = self.m_center + right * axes[0] + (
            0, up, 0) - ahead * axes[2]

    def camera(self):
        back = self.axes()[2]
        return (tuple(self.m_center + self.m_distance * back),
                tuple(self.m_center), 0.0, self.m_view)


class c_eyes:
    """What a fighter sees.

    `steady` looks at the opponent and follows the head softly; otherwise the
    camera is fixed to the head, with all its nodding.
    """

    AHEAD, UP_ABOVE, VIEW = 0.9, 0.9, 70.0

    def __init__(self, steady=True):
        self.m_steady = steady
        self.reset()

    def reset(self):
        self.m_height = self.m_yaw = self.m_pitch = None

    def camera(self, fighter, head):
        """`head` is a matrix with x to the side, y up and z ahead."""
        place = head[:3, 3]
        if not self.m_steady:
            up, ahead = head[:3, 1], head[:3, 2]
            eye = place + up * self.UP_ABOVE + ahead * self.AHEAD
            side = np.cross(ahead, (0.0, 1.0, 0.0))
            level = np.cross(side, ahead)
            roll = math.degrees(math.atan2(-float(up @ side),
                                           float(up @ level)))
            return tuple(eye), tuple(eye + ahead), roll, self.VIEW
        x, y, z = fighter.m_position
        aim = fighter.m_angle, 0.0
        height = place[1] + self.UP_ABOVE - y
        if fighter.m_other is not None:
            dx, dy, dz = (b - a for a, b in zip(
                (x, y + height, z), fighter.m_other.m_position))
            if math.hypot(dx, dz) > 1:
                aim = math.atan2(dx, dz), math.atan2(
                    dy + HEIGHT / 3, math.hypot(dx, dz))
        if self.m_yaw is None:
            self.m_height, (self.m_yaw, self.m_pitch) = height, aim
        self.m_height += (height - self.m_height) / 8
        self.m_yaw = turn(self.m_yaw, aim[0], 6, math.radians(12))
        self.m_pitch = turn(self.m_pitch, aim[1], 6, math.radians(12))
        flat = math.cos(self.m_pitch)
        ahead = np.array((flat * math.sin(self.m_yaw), math.sin(self.m_pitch),
                          flat * math.cos(self.m_yaw)))
        eye = np.array((x, y + self.m_height, z)) + ahead * self.AHEAD
        return tuple(eye), tuple(eye + ahead), 0.0, self.VIEW
