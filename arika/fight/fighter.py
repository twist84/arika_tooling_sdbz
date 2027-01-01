"""How a fighter stands, walks and jumps in a match, one frame at a time.

Every fighter is always in one of 76 numbered states. In a frame the state
first chooses the next one from the buttons, then moves the fighter, whose
speed, gravity and floor are applied last. See
`research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math


from arika.fight.fighter_homing import (
    BREAKS_OFF, HOMES, HOMES_HARD, THROWN_OFF, script as home)
from arika.fight.fighter_reactions import (
    EATS, react)
from arika.fight.fighter_throws import (
    GRABS, THROWS)
from arika.fight.fighter_specials import (
    SPECIAL, actions, burning, c_presses_of, c_specials, close_cage,
    fire_beam, forget_gone_shots, free_hands, says, shouts, special,
    throw_globe, throw_shot, wear, wear_cage, wear_fist, wear_wheel)
from arika.formats.hits import (
    FOR_THROWS, GRABBING)
from arika.fight.native_computer_data import DAMAGES, DEFENCES
from arika.fight.native_fight_data import (
    ACTIONS, AGAIN, ATTACK_ENDS, BARS, BRISK, BRISK_SPEED,
    FALL_PULL, FIGHTERS, HEIGHT,
    OWN_ACTIONS, OWN_STAND,
    SAME_SWING, SHORT_JUMP, WIDE, JUMPS as JUMP_TABLE)
from arika.fight.native_hit_data import (
    DAMAGE, DEFENCE, HIT_SHAKES, HIT_SHAKING, STOPS, WEIGHT)
from arika.fight.native_shot_data import RECORDS
from arika.fight.native_sound_data import (
    BEATEN, BLOW_VOICES, COMMON, CRY, CUES, EFFECT, HIT_SOUNDS, OWN,
    OWN_HIT_SOUNDS, SILENT, SPARK, STILL, VOICE, WHISTLE, WHISTLE_BEFORE)
from arika.fight.nimbus import mount
from arika.fight.tint import BLACK, c_tint
from arika import rules
from arika.rules import (
    blow, c_fight_action, c_gauged, c_presses, c_ways, come_to_rest,
    enter, flat_floor, grab, homes_late, push_apart, throw, wrap)
from arika.fight.skills import c_skills
from arika.fight.sword import GRIP, HAND, SWORDS, c_sword

UP, DOWN, BACK, AHEAD = 1, 2, 4, 8                  # while facing right
HEAVY, GUARD, LIGHT, JUMP = 0x40, 0x80, 0x100, 0x200
STAND, RECOVER, FALL, TURN = 0, 55, 35, 52
DESCEND, BLOCK, HOVER, ATTACK = 34, 43, 32, 53
GROUND, AIR, HOVERING, LYING = 0, 1, 2, 3
# Dashes: which way, the action, how the speed ends.
DASHES = {18: (1, 110, 5.0), 19: (-1, 111, 0.1), 20: (-1, 112, 10.0),
          21: (1, 113, 10.0)}
HOMES_IN = {HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF}
MORE_POWER = 0.3                        # 0x4F9918: powered up
NEAR, TURN_STEP = 4.0, 0.1221731        # 7 degrees


# The line around one with armour, against shots or blows or both (0x47C4E0);
# how it lights up when that takes one (0x47C500); a Super Saiyan (0x494950).
BLUE_LINE, RED_LINE = (0.0, 0.0, 0.6, 1.0), (0.6, 0.0, 0.0, 1.0)
BLUE, RED = (0.1, 0.1, 1.0, 1.0), (1.0, 0.3, 0.3, 1.0)
GILDED = 1.0, 1.0, 0.6, 1.0


class c_moves:
    """The numbers of one fighter and the lengths of its motions."""

    def __init__(self, number, lengths, trails=None, hits=None, turns=None):
        """`lengths` has the frames of each (motion, variant).

        `trails` and `turns` are how the bone `Trans` moves and turns in
        them, which the fighter does in its place.
        """
        (self.m_size, self.m_thick, self.m_tall,
         *self.m_speeds) = FIGHTERS[number]
        self.m_number, self.m_lengths = number, lengths
        self.m_ways = c_ways(trails or {}, turns or {})
        self.m_ends = ATTACK_ENDS[number]
        self.m_hits = {} if hits is None else hits  # by motion and variant
        self.m_wide, self.m_height = WIDE, HEIGHT
        self.m_jumps = [
            (up, SHORT_JUMP.get(number, along) if place in (1, 2) else along,
             pull) for place, (up, along, pull) in enumerate(JUMP_TABLE)]
        self.m_fall, self.m_bars = FALL_PULL, BARS.get(number, 4)
        self.m_actions = {
            slot: [self._record(slot, *record) for record in records]
            for slot, records in {
                **ACTIONS, **actions(number),
                **OWN_ACTIONS.get(number, {})}.items()}
        if number in OWN_STAND:
            for slot in (101, 401):
                self.m_actions[slot][0]['variant'] = 0

    def _record(self, slot, motion, variant, start, end, flags, speed=1.0):
        if self.m_number in BRISK and 102 <= slot <= 105:
            speed = BRISK_SPEED
        return dict(motion_id=motion, variant=variant, start_frame=start,
                    end_frame=end, flags=flags & ~AGAIN, speed=speed,
                    again=bool(flags & AGAIN))

    def action(self, slot, index=0, blend=0.0, before=None):
        records = self.m_actions[slot]
        if not any((one['motion_id'], one['variant']) in self.m_lengths
                   for one in records):
            records, index = self.m_actions[101], 0     # stands there instead
        return c_fight_action(records, index, blend, self.m_lengths,
                              self.m_ways, before)


def exchange(fighters, meets, blasts=None, smash=None):
    """0x2ADAF0, 0x1CC220: whose blows meet the other, and what they do."""
    met, points = [], {}
    for one, two in (fighters, fighters[::-1]):
        hit = one.waits_for()
        point = hit is not None and two.swings() and meets(one, two, hit)
        if point:
            # 0x2AE1A0: also what met it in this frame is gone.
            one.m_parried = one.m_struck = two.m_struck = True
            one.m_connected = two.m_connected = True
            met = [entry for entry in met if entry[0] is not one]
            met.append((two, hit, one, one.m_angle))
            points[id(two)] = None if point is True else point
            one.keep_safe()
        hit = one.strikes()
        point = hit is not None and not two.m_safe and not (
            hit.m_flags & GRABBING and two.m_ungrabbed) and (
                meets(one, two, hit))
        if point:
            one.m_struck = one.m_connected = True
            met.append((two, hit, one, one.m_angle))
            points[id(two)] = None if point is True else point
        if smash is not None:
            hit = one.strikes(True)
            if hit is not None:                 # 0x2AE200
                smash(one, hit)
    for fighter in fighters:
        fighter.m_met = any(entry[0] is fighter for entry in met)
    for two, hit, one, angle in sorted(
            met, key=lambda entry: entry[0] is not fighters[0]):
        if hit.m_flags & GRABBING:              # 0x30D180
            one.grabs(two, hit, any(who is one and not (
                blow.m_flags & FOR_THROWS) for who, blow, *_rest in met))
        else:
            two.take(hit, one, angle, point=points[id(two)])
            if one.m_touch is not None:
                one.m_touch()
    if blasts is not None:
        blasts.meet()
    if any(fighter.m_first for fighter in fighters):    # 0x2AD860
        for fighter in fighters:
            fighter.m_first = True
    return met


def step_match(fighters, buttons, camera=None, meets=None, pose=None,
               blasts=None, smash=None):
    """One frame of two fighters, and of the camera that tells left.

    `meets(one, two, hit)` tells whether, or where, a hit of the first reaches
    the second;
    `pose` is called before that, when all have moved. `blasts` are the
    `c_blasts` of a match, and `smash(one, hit)` lets a blow meet the stage.
    """
    for fighter in fighters:                    # one may tell for the other
        fighter.clear_news()
    for fighter, held in zip(fighters, buttons):
        fighter.step(held)
    push_apart(*fighters)
    for fighter in fighters:
        fighter.settle()
    if blasts is not None:
        blasts.step()                       # from where the hands were
    if pose:
        pose()
        if blasts is not None:
            blasts.settle()
    met = exchange(fighters, meets, blasts, smash) if meets else []
    if camera is not None:
        camera.step()
    for fighter in fighters:
        fighter.look()
    return met


class c_fighter(c_gauged):
    """One fighter; `m_other` is the opponent it looks at.

    `floor` and `wall` tell where a ball stops between two points, or None.
    """

    def __init__(self, moves, position=(0.0, 0.0, 0.0), floor=flat_floor,
                 wall=None, skills=None):
        self.m_moves, self.m_other = moves, None
        self.m_skills = skills or c_skills()        # of its card
        self.m_skills.reset()
        self.m_bars = moves.m_bars + self.m_skills.bars()
        self.fill(self.m_bars)
        self.m_floor, self.m_wall = floor, wall
        self.m_position = [float(value) for value in position]
        self.m_position[1] += moves.m_height        # the middle of the body
        self.m_last = list(self.m_position)
        self.m_standing = self.m_position[1]        # not while in the air
        self.m_state, self.m_timer = STAND, 0
        self.m_mirrored = False                     # the camera is behind
        self.m_away = False                         # its back to the opponent
        self.m_caught = False                       # a blast, just now
        self.m_presses = []                         # what a blow waits for
        # For how many frames nobody hits it, or grabs it.
        self.m_safe = self.m_ungrabbed = 0
        self.m_backward = False                     # which throw
        self.m_borrowed = None                      # whose motions it plays
        self.m_shown = 0                            # its frame before
        self.m_fresh = False                        # the first frame of a blow
        self.m_since = 0                            # frames of the swing
        self.m_locked = False                       # until it hits
        self.m_dashed = self.m_jumped = False       # begun in a dash, a jump
        self.m_landed = False                       # it hit, unguarded
        self.m_hidden = False                       # by a scene
        self.m_absent = False                       # not there: `rumble.py`
        self.m_reach = None                         # tells where a bone is
        self.m_heard, self.m_sparks = [], []        # sounds, flashes
        self.m_shakes = []                  # the picture: a row, how much
        self.m_far = []                     # those of what it threw
        self.m_arm = None                   # a bone, and how far it is raised
        self.m_stretch = 1.0                # how long the right arm is
        self.m_tail = None                  # of Cell, while it reaches out
        self.m_staff = None                 # of Chi-Chi: how long it is
        self.m_fan = False                  # of Chi-Chi, in her hand
        self.m_waves, self.m_eye = False, None      # her winds see it
        self.m_clouds = []                  # under her feet
        self.m_worn = None                  # a light that it dashes in
        self.m_house = None                 # what it put up around the other
        self.m_ball = None                  # one that it may call back
        self.m_grown = 1.0                  # how much larger it is now
        self.m_unseen = False               # flag 0x100, in a move
        self.m_keeps_view = False           # 0x3C8: the camera stays there
        self.m_power = self.m_tougher = 0.0     # won in Z Survivor
        self.m_clutch = None                # what its hand does in a move
        self.m_reaches = frozenset()        # whom else that takes
        self.m_reaction, self.m_once = None, False  # done in this round
        self.m_met = False                  # a blow, in this frame
        self.m_hung = ()                    # the hits of its motion
        self.m_glides = self.m_parried = False      # of Frieza, Vegeta
        self.m_boosts = [0, 0]              # frames of more power, and speed
        self.m_quick = self.m_bears = 0     # frames of two moves of 23
        self.m_no_way_out = False           # flag 0x40 of a reaction
        self.m_touch = None                 # what a move does when it hits
        self.m_out = []                     # shots it has to wait for
        self.m_cues, self.m_whistles = [], []       # those of its motion
        self.m_whistling = self.m_played = False
        self.m_sword = c_sword(moves.m_number) if (
            moves.m_number in SWORDS) else None
        self.m_tumble = 0.0                         # turned head over heels
        self.m_drivers = 0                          # what the next of 16 does
        self.m_trails = False                       # light while it homes in
        self.m_first = False       # is the first hit over?
        self.m_held = False                         # its buttons do nothing
        self.m_news = []                            # of a frame, for gauges
        self.m_thrown = []                          # blasts of this frame
        self.m_next = None                          # what follows a reaction
        self.m_after = 0                            # and how long none grabs
        self.m_blown = False                        # up twice in a row
        self.m_dazed = False                        # not again until later
        # 0x1F5440: may a wall, the floor throw it back, and did one?
        self.m_slams, self.m_slammed = [False, False], False
        self.m_carried = False              # flag 0x20: to the other area
        self.m_asks, self.m_sent = None, False      # does a hit do that?
        self.m_stop, self.m_stops = 0, []           # still after a hit
        self.m_later = None                         # what follows that
        self.m_level = self.m_hit = 0               # which of a blow's hits
        self.m_struck = False                       # and whether it did
        self.m_smashed = []                 # and things of the stage it met
        self.m_attack = None                        # a step of it each frame
        self.m_free = False                         # to break off a blow
        self.m_forgets = False                      # to move by motions again
        self.m_target, self.m_left, self.m_way = 0.0, 0.0, 1
        self.m_phase, self.m_bob = 0, 0.0           # up and down in the air
        self.m_specials = c_specials(
            moves.m_number, None, self.m_skills.m_shared, self.m_skills.m_own)
        self.m_computer = None                      # who plays it, if so
        self.m_rating = None                        # of who plays it
        self.m_turn = None                          # any way, in some scenes
        self.m_sees = lambda: (None, ())    # seconds left, shots of the other
        self.m_connected = False                    # its blow met something
        self.m_reversal = False                     # up again, just now
        self.m_super_form = False
        self.m_open = False                         # any special may follow
        self.m_flares = []                          # effects of special moves
        self.m_lean = 0.0                           # of a beam that hit it
        self.m_glow = None                          # of which special move
        self.m_tint, self.m_line = c_tint(), c_tint(BLACK)
        self.m_lined, self.m_gilded = 0, False      # for what the line is
        self.m_flesh = False                        # of 26, in the hand
        self.m_hands_off = set()                    # of 23, as they fly
        self.m_makes = []                           # new faces of this frame
        self.m_gazes = []               # how its head turns from now on
        self.m_slot, self.m_action = None, None
        self.play(101)

    def visible(self):
        return not (self.m_hidden or self.m_unseen or self.m_absent)

    def clear_news(self):
        """What it told in the frame before."""
        self.m_news, self.m_heard, self.m_sparks = [], [], []
        self.m_far, self.m_shakes, self.m_flares = [], [], []
        self.m_arm, self.m_stretch = None, 1.0

    def begin(self):
        """Stand and look at the opponent, before the first frame."""
        self.enter(STAND)

    # -- a frame ------------------------------------------------------------

    def step(self, buttons):
        """0x1CEED0: read the buttons, choose, move."""
        rules.step(self, buttons)

    def count_changes(self):
        """One frame less of more power or speed, and of two moves of 23."""
        self.m_boosts = [max(0, left - 1) for left in self.m_boosts]
        self.m_quick = max(0, self.m_quick - 1)     # 0x2F1340
        if self.m_bears:
            self.m_bears -= 1
            if not self.m_bears:
                self.m_skills.armour(0)

    def look(self):
        """0x1CEBB0, when everybody has moved: is the opponent ahead?"""
        rules.look(self)

    def _read(self, buttons):
        """What the camera makes of them; a computer has no camera."""
        plays = self.m_computer is None             # 0x1D8728
        self.read(buttons, plays and self.m_mirrored, plays and self.m_away,
                  self.m_specials.m_pad)
        for presses in self.m_presses:
            presses.step(self.m_seen)

    def homes_late(self):
        """0x1DA8A0, 0x1CCDF0: may the blow become a homing attack?"""
        return homes_late(self)

    def come_to_rest(self, state=RECOVER):
        """0x1CC030"""
        come_to_rest(self, state)

    def swing_again(self):
        """0x312680: the next one of a string has to hit first."""
        self.m_locked, self.m_landed, self.m_since = True, False, 0

    def presses(self, button):
        """Newly pressed, whatever the direction."""
        return bool(self.pressed(button))

    def enter_later(self, state, argument=None):
        """0x1CC120: once it does not stand still any more after a hit."""
        if self.m_stop > 0:
            self.m_later = state, argument
        else:
            self.enter(state, argument)

    def makes(self, face, rise=0.0, hold=-1.0, fall=0.0):
        """Another face, which comes, stays and goes in so many seconds;
        with less than nought it stays until the next one.

        One is hurt from a hit until one stands (0x1CD3B0, 0x1DD360) or as
        long as one is held, and angry in special moves (0x1E29B0).
        """
        self.m_makes.append((face, rise, hold, fall))

    def enter(self, state, argument=None):
        """0x1CBD10"""
        enter(self, state, argument)

    def mount(self):
        mount(self)

    def begin_script(self, state, argument, escapes):
        """That of a state, up to its first frame."""
        if state == SPECIAL:
            self.m_attack = special(self, argument, escapes)
            return
        if state in (GRABS, THROWS):
            self.m_attack = grab(self) if state == GRABS else throw(self)
        elif state in HOMES_IN:
            self.m_next = None
            self.m_attack = home(self, state, argument)
        else:
            self.m_next, self.m_after = None, 0
            self.m_attack = react(self, state, argument)
        next(self.m_attack)

    def begin_blow(self, dashed, flies):
        """0x1DA710: the other button a frame later still makes a grab."""
        self.m_fresh = not (dashed or flies)
        self.m_dashed, self.m_jumped = dashed, flies and not dashed
        self.m_attack = None                        # plays the first motion
        self.m_whistling = False
        begun = blow(self, dashed)
        next(begun)
        self.m_attack = begun
        self.m_locked, self.m_since = dashed, 0

    # -- hits ---------------------------------------------------------------

    def weight(self):
        """0x30DFC0"""
        other = self.m_other
        return max(0, min(4, WEIGHT.get(self.m_moves.m_number, 1) + (
            self.m_skills.raises('weight')) - (
                other is not None and other.m_skills.raises('impact'))))

    def hits(self):
        """0x1D74A0: of the motion it plays, since that went on once."""
        return self.m_hung

    def motion_hits(self):
        """Those that the motion has, also before it went on."""
        record = self.m_action.m_records[self.m_action.m_index]
        return self.m_moves.m_hits.get(
            (record['motion_id'], record['variant']), ())

    def strikes(self, again=False):
        """0x1CFBC0, 0x2ADCE0: the hit of the blow that counts now.

        A blow meets the opponent only once, but `again` and again blasts.
        """
        return rules.strikes(self, again)

    def waits_for(self):
        """0x2AE060: a hit that meets blows and nobody's body."""
        return rules.waits_for(self)

    def swings(self):
        """0x1CFBC0: its blow of now, which is what a parry looks for."""
        return rules.swings(self)

    def grabs(self, two, hit, struck=False):
        """0x1DB290: what the hand touched, unless a blow came first."""
        rules.grabs(self, hit.m_reward, struck)

    def tell_throw(self):
        """0x31AB30: which film shows its throw."""
        self.m_news.append((
            'film', 2 + 2 * self.m_mirrored + self.m_backward))

    def shouts(self, which=0, other=-1):
        """In a move that everybody has, or `other` in the rest."""
        shouts(self, which, other)

    def says(self, which):
        """One of the shouts that only some have."""
        says(self, which)

    def throw_shot(self, *shot):
        return throw_shot(self, *shot)

    def aim_shot(self, shot, record):
        return shot.aims(RECORDS[record].m_cone)

    def send_shot(self, shot, record, aimed):
        shot.send(RECORDS[record], aimed)

    def steers_by(self, record):
        return RECORDS[record].m_steers

    def throw_globe(self, *globe):
        throw_globe(self, *globe)

    def fire_beam(self, what, start):
        return fire_beam(self, what, start)

    def wear(self, look):
        wear(self, look)

    def wear_fist(self, look):
        wear_fist(self, look)

    def wear_wheel(self, look):
        wear_wheel(self, look)

    def wear_cage(self, look):
        return wear_cage(self, look)

    def close_cage(self, ball):
        close_cage(self, ball)

    def looks_for(self, command):
        c_presses_of(self, command)

    def was_given(self):
        """The command that the move looks for, if it looks for one."""
        return any(presses.done() for presses in self.m_presses)

    def free_hands(self, buttons):
        return free_hands(self, buttons)

    def forget_gone_shots(self):
        forget_gone_shots(self)

    def waits_for_shots(self):
        """Whether anything that it threw before is left."""
        return burning(self)

    def rate(self, points):
        """0x1C9AE0 to 0x1C9B20: it plays well."""
        if self.m_rating is not None:
            self.m_rating.add(points)

    def sound(self, number, channel=COMMON):
        """0x1E57F0, 0x1E5500, 0x1E5780"""
        if number >= 0:
            self.m_heard.append((channel, number))

    def sound_far(self, number, own=False):
        """A sound of something it threw."""
        channel = OWN if own else COMMON
        self.m_far.append((channel, number))
        self.sound(number, channel)

    def struck(self, number, guarded=False):
        """0x1E5860: the sound of a hit."""
        if number != SILENT:
            self.sound(OWN_HIT_SOUNDS.get(self.m_moves.m_number, {}).get(
                number, HIT_SOUNDS[number])[guarded])

    def shake(self, kind, strength):
        """0x2B0380: the picture trembles."""
        self.m_shakes.append((kind, strength))

    def shaken_by(self, hit):
        """0x30E7D0"""
        found = HIT_SHAKES.get(hit.m_flags & HIT_SHAKING)
        if found:
            self.shake(*found)

    def spark(self, kind, place, size=1.0):
        """0x2B8A80"""
        self.m_sparks.append((SPARK, kind, 0, tuple(place), size, 0.0))

    def effect(self, kind, bone='Ground', size=1.0, group=0, turn=0.0):
        """0x389B10: on a bone, turned like the fighter and by some more."""
        self.m_sparks.append((
            EFFECT, kind, group, tuple(self.reach(self, bone, (0, 0, 0))),
            size, wrap(self.m_angle + turn)))

    def hover_flash(self):
        self.sound(13)
        self.effect(18, 'HipBone')

    def shout(self, blow):
        """0x1E56F0"""
        self.sound(BLOW_VOICES[self.m_moves.m_number][blow], VOICE)

    def cry(self, kind):
        """0x314D50: who is beaten is silent."""
        if self.m_health:
            self.sound(kind, CRY)

    def _cue(self):
        """The sounds that a motion has at some frames."""
        frame = self.m_action.frame
        while self.m_cues and frame >= self.m_cues[0][0]:
            _frame, channel, number = self.m_cues.pop(0)
            self.sound(number, channel)
        if self.m_whistles and not self.m_played and (
                frame >= self.m_whistles[0]):
            self.m_whistles.pop(0)
            self.sound(WHISTLE)

    def stop(self, number):
        """0x1D0180: stand still for some frames, or in between move."""
        self.m_stop, *self.m_stops = STOPS.get(number, (0,))

    def take(self, hit, one, angle, flew=False, point=None, pitch=0.0):
        """0x1CC220: `one` hits this fighter while turned by `angle`.

        Who only threw what `flew` does not stand still for it.
        """
        rules.take(self, hit, one, angle, flew, point, pitch)

    def keep_safe(self, frames=1):
        """0x1D2C50: from blows, blasts and hands."""
        self.m_safe = self.m_ungrabbed = frames

    def _as_a_player(self):
        """0x30DD40: also one that stands there in training."""
        return self.m_computer is None or self.m_computer.m_skill is None

    def lose(self, damage, flags=0):
        """0x1D0260: health, whatever the reason."""
        if self.m_counts and damage > 0:
            self.m_news.append(('hurt', self.m_health, flags))
            self._suffer(damage)

    def _suffer(self, damage):
        if self.suffer(damage):
            self.sound(BEATEN, CRY)

    def revives(self):
        """0x1F0480: beaten, but with a senzu bean."""
        return self.m_health <= 0 and self.m_skills.revives()

    def beaten(self):
        """0x1D0750: without health, and not about to eat such a bean."""
        return self.m_health <= 0 and self.m_state != EATS and (
            not self.m_skills.revives())

    def more_power(self):
        """0x323A30: after the power-up of Gohan."""
        return MORE_POWER if self.m_boosts[0] else 0.0

    def hurts(self, hit):
        """0x30DD40: how much a hit of it takes away."""
        return DAMAGE[hit.m_damage] if self._as_a_player() else (
            DAMAGES[hit.m_damage][self.m_computer.m_skill])

    def _tough(self):
        """0x30DE50"""
        number = self.m_moves.m_number
        return DEFENCE.get(number, 0.15) if self._as_a_player() else (
            DEFENCES[number][self.m_computer.m_skill])

    def thrown_damage(self, hit):
        """0x30E120: here a tough one gets as much as any other."""
        other = self.m_other
        return self.thrown_by(
            other.hurts(hit), other.more_power(),
            other.m_skills.part('attack'), other.m_skills.hurts())

    def gain_by(self, reward, hurt=False):
        """0x1CC220: more super gauge by a hit, also for whom it hurts."""
        rules.gains(self, reward, hurt)

    def shoot(self, kind):
        """A blast that belongs to a throw."""
        self.m_thrown.append((kind, self.hits()))

    def reach(self, other, bone, offset):
        """Where a bone of another one is; else about where it stands."""
        if self.m_reach:
            return self.m_reach(other, bone, offset)
        (x, y, z), s, c = offset, math.sin(other.m_last_angle), math.cos(
            other.m_last_angle)
        return [a + b for a, b in zip(other.m_last, (
            x * c + z * s, y, z * c - x * s))]

    def stop_time(self, bone):
        """0x2D4C30: all stand still for a super."""
        self.m_news.append(('still',))
        self.rate(3)                                # 0x1C9AF0
        self.m_specials.reset()
        # 0x4C98F8: redder for each super that it came out of.
        self.effect(3, bone, group=max(0, min(
            2, self.m_skills.m_cancelled - 1)))
        self.sound(6)

    def _damage(self, hit, guarded=False, stronger=False, more=0.0,
                one=None):
        """0x1CCAD0: what a hit takes."""
        return rules.damage(self, hit, one or self.m_other, guarded, stronger,
                            more)

    # -- movement -----------------------------------------------------------

    def sword(self, what, frame=0):
        """Draw it, throw it up and so on, once the motion is that far."""
        if self.m_sword is not None:
            self.m_sword.ask(what, self._hand_place(),
                             self.m_action.frame >= frame if frame else True)

    def color(self):
        """0x1F1B70: once a frame, when it does not stand still."""
        armour = self.m_skills.m_armour
        if armour != self.m_lined:                  # 0x1F0B70
            self.m_lined = armour
            for slot in (2, 3):
                self.m_line.end(slot)
            if armour:
                self.m_line.begin(*(2, RED_LINE) if armour == 3 else (
                    3, BLUE_LINE))
        if self.m_super_form != self.m_gilded:      # 0x2DE7D0
            self.m_gilded = self.m_super_form
            for tint in (self.m_tint, self.m_line):
                tint.end(6)
                if self.m_gilded:
                    tint.begin(6, GILDED)
        if self.m_stop <= 0:
            self.m_tint.step()
            self.m_line.step()

    def bears(self):
        """0x1F0D80: a blow that does not move it is seen all over it."""
        kinds = self.m_skills.m_armour
        slot, color = {1: (3, BLUE), 3: (2, RED)}.get(kinds, (0, BLUE))
        self.m_tint.begin(slot, color, 3.0, 7.0, 3.0)
        self.shake(2, 0.5)

    def carry_sword(self):
        if self.m_sword is not None and self.m_stop <= 0:
            self.m_sword.step(self._hand_place())
            self.m_sword.trail(
                [self._hand_place(part) for part in (
                    GRIP, self.m_sword.m_tip)],
                self.m_angle, self.m_moves.m_size)

    def _hand_place(self, offset=(0.0, 0.0, 0.0)):
        return self.m_position if self.m_reach is None else self.m_reach(
            self, HAND, offset)

    def expect(self, *lists, far=()):
        """Count these buttons in their order from the next frame on."""
        self.m_presses = [c_presses(*buttons, far=index in far)
                          for index, buttons in enumerate(lists)]
        return self.m_presses

    def goes_on_with(self, kind):
        """0x1EBB70: into a special move; does it have that one?"""
        specials = self.m_specials
        for place, (own, commands) in enumerate(specials.m_moves):
            if own == kind:
                specials.m_used, specials.m_place = commands[0], place
                self.enter(SPECIAL, place)
                return True
        return False

    def lands(self, hovered):
        """0x31A780: on the floor, or back at the height where one hovered."""
        if hovered and not self.m_grounded and (
                self.m_position[1] <= self.m_standing):
            self.m_position[1] = self.m_standing
            self.m_stance = HOVERING
        elif not self.m_grounded:
            return False
        self.m_careful = self.m_still = False
        self.halt()
        self.play(736, 3, 0.0)
        self.sound(12)
        self.advance()
        return True

    def _rise(self, rising):
        self.m_rising = self.m_careful = rising     # flags 0x28

    def floor_below(self, place, far=60.0):
        """0x3002D0: how high the floor is there, if any."""
        x, y, z = place
        stop = self.m_floor([x, y + 0.5, z], [x, y - far, z])
        return None if stop is None else stop[1]

    # -- actions ------------------------------------------------------------

    def play(self, slot, index=0, blend=0.0):
        self._begin(self.m_moves, slot, index, blend)
        self.m_borrowed, self.m_still = None, False
        if self.m_state == ATTACK:
            if (self.m_moves.m_number, slot % 300, index) not in SAME_SWING:
                self.swing_again()
            self.m_cues = list(CUES.get(self.m_moves.m_number, {}).get(
                (slot - 300 if slot >= 500 and slot < 600 else slot, index),
                ()))
            self.m_whistles = [hit.m_first - WHISTLE_BEFORE for hit in (
                self.motion_hits() if self.m_whistling and (
                    self.m_moves.m_number, slot % 300, index) not in STILL
                else ())]
            self.m_played = self.m_attack is not None
            self._cue()

    def follow(self, other, slot, index=0, blend=0.0):
        """0x1CD8F0: play a motion that belongs to another fighter."""
        self._begin(other.m_moves, slot, index, blend)
        self.m_borrowed, self.m_still = other.m_moves, False

    def _begin(self, moves, slot, index, blend):
        self.m_slot = slot
        self.m_action = moves.action(slot, index, blend, self.m_action)
        self.m_level = self.m_hit = 0
        self.m_struck = self.m_connected = False
        self.m_smashed = []
        self.m_heading = self.m_angle

    def advance(self, speed=1.0):
        self.m_action.step(speed / 60)
        self.m_hung = self.motion_hits()
        if self.m_state == ATTACK:
            self._cue()
