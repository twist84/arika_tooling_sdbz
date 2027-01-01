//! What a fighter does in its states: from the buttons it chooses the next
//! one (0x1CEED0), which is begun, and then it goes on by a frame.
use std::f64::consts::{FRAC_PI_2, FRAC_PI_4, PI, TAU};

use crate::actor::{Actor, Channel, Face, News, Sword};
use crate::buttons::{AHEAD, BACK, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP};
use crate::gauges::KI_WAIT;
use crate::mover::{wrap, AIR, GROUND, HOVERING};
use crate::space::length;

pub const STAND: i64 = 0;
pub const HOMES: i64 = 26;
pub const HOMES_HARD: i64 = 27;
const BREAKS_OFF: i64 = 28;
const HOVER: i64 = 32;
const DESCEND: i64 = 34;
const FALL: i64 = 35;
const HIT: i64 = 36;
const BLOCK: i64 = 43;
const GUARDED: i64 = 44;
const CATCHES: i64 = 46;
const ENDS: i64 = 48;
const GRABS: i64 = 49;
const THROWS: i64 = 50;
const HELD: i64 = 51;
const TURN: i64 = 52;
const ATTACK: i64 = 53;
const SPECIAL: i64 = 54;
pub const RECOVER: i64 = 55;
const LIE: i64 = 37;
const LIE_FACE: i64 = 60;
pub const THROWN_OFF: i64 = 61;
const EATS: i64 = 76;
/// A dash ahead, back, and around to both sides.
const DASH: i64 = 18;
const DASH_BACK: i64 = 19;
const CIRCLE: i64 = 20;
const CIRCLE_BACK: i64 = 21;
/// The landing of who only fell.
const LANDS: i64 = 17;

/// Ki that a dash and a homing attack take.
pub const DASH_KI: f64 = 20.0;
pub const HOMING_KI: f64 = 20.0;
pub const DASH_SPEED: f64 = 1.93;
pub const BACK_DASH_SPEED: f64 = 1.3;
const DASH_FRAMES: i64 = 18;
const CIRCLE_FRAMES: i64 = 15;
/// In the air before one may hover, and in which nobody grabs one.
const HANG_FRAMES: i64 = 6;
const JUMP_SAFE: i64 = 12;
const CROUCH_FRAMES: i64 = 3;
const LANDING_FRAMES: i64 = 4;
/// In so many frames a swing may still become a homing attack; those after
/// the first one, and one out of a dash at any time, only when they hit.
const HOMES_LATE: i64 = 10;
/// How close one does not walk any nearer.
const NEAR: f64 = 4.0;
/// Seven degrees.
const TURN_STEP: f64 = 0.1221731;
pub const FALL_SPEED: f64 = -1.0;
pub const HOVER_FASTER: f64 = 1.8;
const WALK_FASTER: f64 = 1.15;
/// 0x4F9918: powered up; 0x4F9614: one of the moves of 23.
const MORE_SPEED: f64 = 0.5;
const QUICK: f64 = 3.0;
/// With the larger sword, and how fast its motion is then.
const HEAVIER: f64 = -0.3;
const SLOWER: f64 = 0.5;

fn walks(state: i64) -> bool {
    (1..=8).contains(&state)
}

/// 0x4C12E0: the action of a walk, the turn from the opponent, and which
/// speed it has.
fn walk_of(state: i64) -> (i64, f64, usize) {
    match state {
        1 => (102, 0.0, 0),
        2 => (103, PI, 1),
        3 => (104, FRAC_PI_2, 2),
        4 => (105, -FRAC_PI_2, 2),
        5 => (102, FRAC_PI_4, 3),
        6 => (102, -FRAC_PI_4, 3),
        7 => (103, 3.0 * PI / 4.0, 4),
        _ => (103, -3.0 * PI / 4.0, 4),
    }
}

/// A jump: its states on the ground, in the air and as it lands, its action,
/// which of the numbers of the fighter it has, and which way it goes.
struct Jump {
    ground: i64,
    air: i64,
    lands: i64,
    action: i64,
    number: usize,
    way: f64,
    /// A high one raises dust.
    leaps: bool,
}

const fn jump(ground: i64, action: i64, number: usize, way: f64, leaps: bool) -> Jump {
    Jump {
        ground,
        air: ground + 1,
        lands: ground + 2,
        action,
        number,
        way,
        leaps,
    }
}

const JUMPS: [Jump; 6] = [
    jump(9, 735, 1, 1.0, false),
    jump(12, 737, 2, -1.0, false),
    jump(15, 736, 0, 1.0, false),
    jump(67, 735, 4, 1.0, true),
    jump(70, 737, 5, -1.0, true),
    jump(73, 736, 3, 1.0, true),
];
/// Straight up: one may still move to the side.
const STEERED: i64 = 74;

fn from_ground(state: i64) -> Option<&'static Jump> {
    JUMPS.iter().find(|jump| jump.ground == state)
}

fn in_air(state: i64) -> Option<&'static Jump> {
    JUMPS.iter().find(|jump| jump.air == state)
}

fn landing(state: i64) -> Option<&'static Jump> {
    JUMPS.iter().find(|jump| jump.lands == state)
}

pub fn dashes(state: i64) -> bool {
    (DASH..=CIRCLE_BACK).contains(&state)
}

pub fn falls(state: i64) -> bool {
    in_air(state).is_some() || matches!(state, FALL | DESCEND)
}

/// Those that `reactions` has.
pub fn reacts(state: i64) -> bool {
    matches!(state, HIT..=42 | GUARDED | EATS | 79..=82 | CATCHES..=ENDS | HELD | LIE_FACE)
}

pub fn homes_in(state: i64) -> bool {
    matches!(state, HOMES | HOMES_HARD | BREAKS_OFF | THROWN_OFF)
}

// What the buttons ask for.

/// 0x4A0C60: from where one may grab.
pub fn may_grab(state: i64) -> bool {
    matches!(state, 0..=8 | 43 | 45 | 52 | 53 | 55 | 76..=78)
}

/// 0x1DB2F0
fn grab(one: &impl Actor) -> Option<i64> {
    (may_grab(one.state()) && one.stance() != AIR && one.both(LIGHT | HEAVY)).then_some(GRABS)
}

/// 0x1E0B10: a homing attack, by guard and a blow together.
pub fn homes(one: &impl Actor, state: i64) -> bool {
    let not_from = matches!(
        one.state(),
        9 | 11 | 12 | 14 | 15 | 17 | 36..=42 | 44 | 46 | 49..=51
    );
    let button = if state == HOMES_HARD { HEAVY } else { LIGHT };
    !not_from && one.ki() >= HOMING_KI && one.both(GUARD | button)
}

fn homing(one: &impl Actor) -> Option<i64> {
    [HOMES, HOMES_HARD]
        .into_iter()
        .find(|&state| homes(one, state))
}

/// 0x1DA8A0, 0x1CCDF0: may the blow become a homing attack?
pub fn homes_late(one: &impl Actor) -> bool {
    one.state() == ATTACK && !one.is_bound() && one.since() <= HOMES_LATE
}

/// 0x1DA870
fn attack(one: &impl Actor) -> Option<i64> {
    (one.pressed(LIGHT | HEAVY) != 0).then_some(ATTACK)
}

pub fn dash(one: &impl Actor) -> Option<i64> {
    if one.ki() < DASH_KI {
        None
    } else {
        one.asked_dash()
    }
}

/// 0x1DAE60
fn descend(one: &impl Actor) -> Option<i64> {
    (one.stance() == HOVERING && one.pressed(JUMP) != 0).then_some(DESCEND)
}

/// 0x1DF9D0
fn block(one: &impl Actor) -> Option<i64> {
    (one.guards() && one.may_guard()).then_some(BLOCK)
}

fn jumps(one: &impl Actor) -> Option<i64> {
    if one.is_grounded() && one.stance() == GROUND {
        one.asked_jump()
    } else {
        None
    }
}

/// How far the opponent is over the ground.
fn apart(one: &impl Actor) -> f64 {
    if !one.has_opponent() {
        return 0.0;
    }
    let [x, _, z] = one.mover().to(one.opponent().0.position);
    length(&[x, z])
}

fn is_far(one: &impl Actor) -> bool {
    apart(one) > NEAR
}

fn walk(one: &impl Actor) -> Option<i64> {
    one.asked_walk(is_far(one))
}

/// What one may do who stands: the first answer wins.
fn anything(one: &impl Actor) -> Option<i64> {
    grab(one)
        .or_else(|| homing(one))
        .or_else(|| attack(one))
        .or_else(|| dash(one))
        .or_else(|| jumps(one))
        .or_else(|| descend(one))
        .or_else(|| block(one))
        .or_else(|| walk(one))
}

/// 0x1F3CE0: what one may do instead of healing any further.
pub fn goes_on(one: &impl Actor) -> Option<i64> {
    anything(one)
}

/// What one may go on with after batting a blast: a dash, a jump, or down.
pub fn leaves_catching(one: &impl Actor, jumping: bool) -> Option<i64> {
    let first = if jumping { None } else { homing(one) };
    first
        .or_else(|| dash(one))
        .or_else(|| if jumping { jumps(one) } else { None })
        .or_else(|| descend(one))
}

/// 0x21A7D0: into a dash, a jump or a walk.
pub fn feints(one: &impl Actor) -> Option<i64> {
    dash(one).or_else(|| jumps(one)).or_else(|| walk(one))
}

/// 0x203720: what one may do out of an afterimage.
pub fn leaves_image(one: &impl Actor) -> Option<i64> {
    descend(one)
        .or_else(|| dash(one))
        .or_else(|| homing(one))
        .or_else(|| jumps(one))
}

/// How to get up: at once, forward, back, to the sides (0x4C11B0).
pub fn how_to_rise(one: &impl Actor) -> i64 {
    if one.is_computer() {
        return one.computer_rises();
    }
    const RISES: [(u32, i64); 5] = [(GUARD, 38), (AHEAD, 39), (BACK, 40), (UP, 41), (DOWN, 42)];
    let held = one.held_from_far();
    let found = RISES.iter().find(|(button, _)| held & button != 0);
    found.map_or(38, |&(_, state)| state)
}

/// 0x1F4760: with any of these held one does not stay down.
pub fn how_to_escape(one: &impl Actor) -> Option<i64> {
    const ANY: u32 = 0x28F;
    const ESCAPES: [(u32, i64); 4] = [(AHEAD, 79), (BACK, 80), (UP, 81), (DOWN, 82)];
    if one.health() == 0 {
        return None;
    }
    if one.is_computer() {
        return one.computer_escapes();
    }
    if one.held_from_near() & ANY == 0 {
        return None;
    }
    let held = one.held_from_far();
    let found = ESCAPES.iter().find(|(way, _)| held & way != 0);
    Some(found.map_or(80, |&(_, state)| state))
}

/// Each state asks for others in turn.
pub fn choose(one: &impl Actor) {
    let state = one.state();
    if matches!(state, STAND | RECOVER | TURN) || walks(state) {
        from_standing(one, state);
        return;
    }
    let hovers = || (one.ki() > 0.0 && one.pressed(GUARD | JUMP) != 0).then_some(HOVER);
    let wanted = match state {
        BLOCK => from_guard(one),
        _ if from_ground(state).is_some() => dash(one),
        // 0x1E21C0
        _ if falls(state) => homing(one)
            .or_else(|| attack(one))
            .or_else(|| dash(one))
            .or_else(|| if one.timer() <= 0 { hovers() } else { None }),
        _ if dashes(state) => homing(one).or_else(|| attack(one)),
        ATTACK if one.takes_fresh() => {
            // 0x1DA8A0
            let late = || if homes_late(one) { homing(one) } else { None };
            grab(one).or_else(late)
        }
        ATTACK => {
            let late = if homes_late(one) { homing(one) } else { None };
            // 0x35CEE0
            late.or_else(|| {
                if !one.is_free() {
                    return None;
                }
                homing(one)
                    .or_else(|| attack(one))
                    .or_else(|| dash(one))
                    .or_else(hovers)
            })
        }
        _ if reacts(state) || homes_in(state) || state == SPECIAL => {
            return answers(one);
        }
        _ => None,
    };
    match wanted {
        Some(wanted @ (HOMES | HOMES_HARD)) => one.enter_later(wanted),
        Some(wanted) => one.enter(wanted),
        None => {}
    }
}

/// What a script asked for, before anything else.
fn answers(one: &impl Actor) {
    match one.answer() {
        Some((wanted @ (HOMES | HOMES_HARD), _)) => one.enter_later(wanted),
        Some((wanted, with)) => one.enter_with(wanted, with),
        None => {}
    }
}

fn from_standing(one: &impl Actor, state: i64) {
    let mut wanted = anything(one);
    if wanted.is_none() && matches!(state, STAND | RECOVER) && one.is_behind() {
        wanted = Some(TURN);
    }
    match wanted {
        Some(wanted) if wanted == state => stride(one),
        Some(wanted) => one.enter(wanted),
        None if walks(state) && one.held_from_far() & 15 == 0 => one.enter(STAND),
        None if state == RECOVER && one.is_finished() => one.enter(STAND),
        None => {}
    }
}

/// 0x1DFA30
fn from_guard(one: &impl Actor) -> Option<i64> {
    let soon = if one.timer() < 2 {
        homing(one).or_else(|| dash(one))
    } else {
        None
    };
    if soon.is_some() || block(one).is_some() {
        return soon;
    }
    let other = grab(one)
        .or_else(|| attack(one))
        .or_else(|| dash(one))
        .or_else(|| jumps(one))
        .or_else(|| descend(one))
        .or_else(|| walk(one));
    other.or(Some(if one.is_behind() { TURN } else { STAND }))
}

// How one state is left for another.

/// What of a card only holds in a state.
pub fn card_turns(one: &impl Actor, state: i64, before: i64) {
    /// Against shots, and against all.
    const SHOTS: i64 = 1;
    const ALL: i64 = 3;
    /// Frames in which one may escape out of a guard (0x1DEEA8).
    const ESCAPES_FOR: i64 = 5;
    // 0x1E0550, 0x312780, 0x1F0580
    if one.bears_blows() {
        one.set_armour_for(ALL, 0);
    } else if homes_in(state) && one.card_knows("shield sprint") {
        one.set_armour_for(SHOTS, 1);
    } else if state == ATTACK && dashes(before) && one.card_knows("armor strike") {
        one.set_armour_for(ALL, 1);
    } else {
        one.set_armour_for(0, 1);
    }
    if state != SPECIAL {
        one.forget_cancels();
    }
    one.set_escapes(if state == GUARDED { ESCAPES_FOR } else { 0 });
    if matches!(state, STAND | FALL | DESCEND | RECOVER) && one.card_wakes() {
        one.effect_turned(19, one.size(), 0.0);
        one.sound(0x4C, Channel::Common);
        one.tell_waking();
    }
}

/// The row of hits on it is over.
fn combo_over(one: &impl Actor) {
    /// For how long a computer is careful then (0x1CBEEC).
    const CAREFUL_FOR: i64 = 30;
    let combo = one.combo();
    if combo > 1 {
        one.tell(News::Combo(combo));
        one.other().rate(1); // 0x1C9A70
    }
    if combo != 0 && one.health() > 0 && one.is_computer() {
        one.make_careful(CAREFUL_FOR);
    }
    one.set_combo(0);
}

/// What ends with a state.
fn leave(one: &impl Actor, now: i64, state: i64) {
    match now {
        STAND => one.set_still(false),
        TURN => one.set_angle(one.turning().0), // 0x1E3740
        ATTACK => {
            one.set_careful(false);
            one.set_free(false);
            one.forget_landing();
            one.set_locked(false);
            // The game forgets this one after some blows (0x31F720).
            one.set_still(one.is_still() && one.forgets());
            one.set_forgets(false);
            one.drop_presses();
        }
        SPECIAL => {
            one.set_careful(false); // 0x1E2D70
            one.forget_landing();
            one.drop_presses();
            one.set_glow(None);
            one.forget_question();
            one.wear(None);
            one.set_grown(1.0);
            one.set_flesh(false);
            one.look_plain();
            one.set_unseen(false);
            one.set_keeps_view(false);
            one.unsteer_ball(); // 0x2133C0
            one.forget_open();
        }
        THROWS => {
            one.tell(News::Cut); // its camera
            let two = one.other();
            if two.state() == HELD && state != RECOVER {
                two.enter(FALL); // as nobody holds it now
            }
        }
        _ if falls(now) => rise(one, false), // 0x1E20C0
        _ if homes_in(now) => {
            one.set_trails(false); // 0x1E0A30
            one.set_careful(false);
            one.forget_landing();
            one.set_locked(false);
        }
        _ => {}
    }
}

/// Where its head turns from now on.
fn looks_at(one: &impl Actor, now: i64, state: i64) {
    const WATCHES: f64 = 0.15;
    const FINDS: f64 = 1.0;
    const LETS_GO: f64 = 0.3;
    const AT_ONCE: f64 = 1.0 / 30.0;
    if matches!(now, STAND | TURN) || walks(now) {
        one.gaze(false, LETS_GO); // 0x1DD9F0, 0x1E3740
    }
    if state == SPECIAL {
        one.gaze(false, AT_ONCE); // 0x1E29B0
    } else if state == TURN {
        one.gaze(true, FINDS); // 0x1E3370
    } else if one.number() == 26 && matches!(state, 3 | 4) {
        one.gaze(false, LETS_GO); // 0x373920, 0x35BF18
    } else if state == STAND || walks(state) {
        one.gaze(true, WATCHES); // 0x1DD710, 0x1E3A50
    }
}

/// 0x1CBD10
pub fn enter<A: Actor>(one: &A, state: i64, with: Option<A::Held>) {
    const ESCAPES: std::ops::RangeInclusive<i64> = 79..=82;
    let before = one.state();
    one.forget_later();
    leave(one, before, state);
    // 0x1DE190, 0x1DE560, 0x1DF6C0, 0x1F4720: up again, just now.
    if before == 40
        || ESCAPES.contains(&before)
        || matches!(before, HIT | 39 | GUARDED) && matches!(state, STAND | HOVER | FALL | RECOVER)
    {
        one.set_reversal(true);
    }
    one.sword(Sword::Sheathed, 0); // 0x2EA380, 0x2EBAD0
    looks_at(one, before, state);
    one.set_state(state);
    one.set_timer(0);
    one.set_hands_off(""); // 0x20A6B8, 0x2F1DD8
    let face = match state {
        HIT | LIE | LIE_FACE | HELD => Face::Hurts,
        SPECIAL => Face::Angry,
        _ => Face::Rests,
    };
    one.looks(face, 0.0, -1.0, 0.0);
    one.set_bob(0.0, 0);
    card_turns(one, state, before);
    if state == RECOVER && !reacts(before) {
        combo_over(one); // of one who bore it
        return;
    }
    if state == HOVER {
        one.halt(); // 0x1DAAD0
        if one.stance() != HOVERING {
            one.hover_flash();
        }
        one.set_stance(HOVERING);
        one.enter(STAND);
        one.mount(); // 0x327630
        return;
    }
    gets_up(one, before);
    if !matches!(state, HIT | HELD) {
        combo_over(one); // 0x47B940
    }
    if !matches!(state, HIT | GUARDED | HELD) {
        one.tell(News::Free); // 0x47B950
    }
    one.go_on_moving();
    one.set_tumble(0.0);
    one.forget_hand();
    one.forget_touch();
    one.forget_tail();
    one.set_staff(None);
    one.forget_fan();
    one.forget_parry();
    if matches!(state, RECOVER | LIE) || ESCAPES.contains(&state) {
        one.recovers();
    }
    if before == HIT {
        one.set_slams(false); // 0x1CD410
        one.set_glow(None);
    }
    if matches!(state, GRABS | THROWS | SPECIAL) || reacts(state) || homes_in(state) {
        one.begin_script(state, with, before == GUARDED);
    } else if state == ATTACK {
        // 0x1DA710: the other button a frame later still makes a grab of it.
        let (dashed, flies) = (dashes(before), one.stance() == AIR);
        one.begin_blow(dashed, flies);
    } else {
        begin(one, state);
    }
}

/// What ends with a reaction.
fn gets_up(one: &impl Actor, before: i64) {
    if matches!(before, LIE | LIE_FACE) {
        one.set_stance(GROUND);
    } else if reacts(before) {
        one.set_careful(false);
        one.set_still(false);
        if before == HIT {
            one.wear(None); // 0x3156C0
            one.look_plain();
        } else if matches!(before, CATCHES | 47) {
            one.forget_catch();
        }
    }
}

// How states begin.

/// 0x1E4020: the speed of a walk.
fn stride(one: &impl Actor) {
    let (_, turn, which) = walk_of(one.state());
    let (angle, hovers) = (one.angle() + turn, one.stance() == HOVERING);
    let mut speed = one.walk_speed(which) * if hovers { HOVER_FASTER } else { WALK_FASTER };
    speed *= 1.0
        + if one.is_quick() {
            QUICK
        } else if one.is_boosted(1) {
            MORE_SPEED
        } else {
            one.walks_faster(hovers)
        };
    if one.has_other_sword() {
        speed *= 1.0 + HEAVIER;
    }
    one.halt();
    one.set_speed([speed * angle.sin(), 0.0, speed * angle.cos()]);
}

fn rise(one: &impl Actor, rising: bool) {
    one.set_rising(rising); // flags 0x28
    one.set_careful(rising);
}

/// The motion and the speed that a state begins with; those of scripts have
/// their own.
pub fn begin(one: &impl Actor, state: i64) {
    let low = one.stance() == GROUND;
    let high = if low { 0 } else { 300 }; // what the actions add
    if walks(state) {
        one.play(walk_of(state).0 + high, 0, 0.17);
        one.face();
        stride(one);
        return;
    }
    if state != FALL {
        one.halt(); // which keeps its speed
    }
    match state {
        STAND => {
            one.play(101 + high, 0, if low { 0.17 } else { 1.0 });
            one.face();
        }
        TURN => {
            let target = one.bearing();
            let mut turn = wrap(target - one.angle());
            if turn > PI - 0.01 {
                turn = -PI;
            }
            one.set_turning(target, turn.abs(), 1.0_f64.copysign(turn));
            one.play(108 + high, 0, 0.17);
        }
        BLOCK => {
            one.play(141 + high, 0, 1.0 / 12.0);
            one.face();
        }
        DASH..=CIRCLE_BACK => begin_dash(one, state, high),
        FALL | DESCEND => {
            one.play(431, 0, 0.17);
            one.set_pull([0.0, one.fall(), 0.0]);
            one.set_stance(AIR);
            one.face();
            if state == FALL {
                one.set_careful(true);
            } else {
                let [x, _, z] = one.speed();
                one.set_speed([x, FALL_SPEED, z]);
            }
        }
        _ => {
            if let Some(jump) = from_ground(state) {
                one.face();
                one.play(jump.action, 0, 0.02);
            } else if let Some(jump) = in_air(state) {
                flies(one, jump);
            } else if let Some(jump) = landing(state) {
                one.set_stance(GROUND);
                one.play(jump.action, 3, 0.0);
            }
        }
    }
}

fn begin_dash(one: &impl Actor, state: i64, high: i64) {
    let (way, action) = match state {
        DASH => (1.0, 110),
        DASH_BACK => (-1.0, 111),
        CIRCLE => (-1.0, 112),
        _ => (1.0, 113),
    };
    one.forget_taps();
    one.face();
    if state <= DASH_BACK {
        let [x, _, z] = one.ahead();
        let speed = way
            * if way > 0.0 {
                DASH_SPEED
            } else {
                BACK_DASH_SPEED
            };
        one.set_speed([speed * x, 0.0, speed * z]);
        one.set_timer(DASH_FRAMES);
    } else {
        // 0x1DCD30: around where the opponent is now.
        let far = (apart(one).clamp(10.0, 100.0) - 10.0) / 90.0;
        one.begin_circle(way * (75.0 - 56.25 * far).to_radians() / CIRCLE_FRAMES as f64);
        one.set_timer(CIRCLE_FRAMES);
    }
    one.play(action + high, 0, 0.02);
    one.pay(DASH_KI, KI_WAIT);
    one.sound(7, Channel::Common);
    if one.is_grounded() {
        let turn = match state {
            DASH => 0.0,
            DASH_BACK => PI,
            _ => way * PI / 2.0,
        };
        one.effect_turned(26, one.size(), turn);
    }
}

fn flies(one: &impl Actor, jump: &Jump) {
    let ((up, along, pull), [x, _, z]) = (one.jump(jump.number), one.ahead());
    let [a, _, b] = one.pull();
    one.set_pull([a, pull, b]);
    one.set_speed([jump.way * along * x, up, jump.way * along * z]);
    one.play(jump.action, 1, 0.02);
    one.sound(10, Channel::Common);
    if jump.leaps {
        one.effect_turned(28, one.size(), 0.0); // 0x1E1DE4
    }
    one.set_stance(AIR);
    one.set_timer(HANG_FRAMES);
    one.set_ungrabbed(JUMP_SAFE);
    rise(one, true);
}

// A frame of a state.

pub fn update(one: &impl Actor) {
    let state = one.state();
    if walks(state) && is_far(one) {
        one.face();
    }
    if (DASH_BACK..=CIRCLE_BACK).contains(&state) || from_ground(state).is_some() {
        one.set_ungrabbed(1);
    }
    if matches!(state, CIRCLE | CIRCLE_BACK) {
        circles(one);
        return;
    }
    if matches!(state, ATTACK | GRABS | THROWS | SPECIAL) || reacts(state) || homes_in(state) {
        if state == ATTACK && one.began_in_dash() {
            one.set_since(0);
        }
        one.go_on();
        if !one.is_stopped() && matches!(state, ATTACK | SPECIAL) {
            // 0x1CCEA0; out of a dash there is always time (0x312A40).
            one.set_since(one.since() + 1);
        }
        return;
    }
    one.advance_by(if walks(state) && one.has_other_sword() {
        SLOWER
    } else {
        1.0
    });
    if state == STEERED {
        steer(one);
    }
    one.drift();
    after_drift(one, state);
}

fn after_drift(one: &impl Actor, state: i64) {
    match state {
        STAND..=8 => {
            if one.is_grounded() {
                if walks(state) && one.stance() == HOVERING {
                    one.set_stance(GROUND);
                }
            } else if one.stance() != HOVERING {
                one.enter(FALL);
            }
            if one.state() == STAND && one.stance() == HOVERING {
                let phase = one.phase();
                one.set_bob(breathes(phase), (phase + 1) % 100);
            }
        }
        TURN => {
            let (target, left, way) = one.turning();
            if left <= TURN_STEP || one.is_finished() {
                one.enter(STAND);
            } else {
                one.set_angle(wrap(one.angle() + TURN_STEP * way));
                one.set_turning(target, left - TURN_STEP, way);
            }
        }
        BLOCK => {
            if one.stance() == GROUND && !one.is_grounded() {
                one.set_stance(HOVERING);
                one.hover_flash(); // 0x1DF890
            }
            one.set_timer(one.timer() + 1);
        }
        DASH..=CIRCLE_BACK => {
            touch_down(one);
            one.set_timer(one.timer() - 1);
            if one.timer() <= 0 {
                brake(one, state);
                come_to_rest(one, RECOVER);
            }
        }
        RECOVER => {
            if one.is_finished() {
                one.enter(STAND);
            }
        }
        _ => jumping(one, state),
    }
}

fn jumping(one: &impl Actor, state: i64) {
    if let Some(jump) = from_ground(state) {
        one.set_timer(one.timer() + 1);
        if one.timer() > CROUCH_FRAMES {
            one.enter(jump.air);
        }
    } else if falls(state) {
        if one.speed()[1] <= 0.0 {
            rise(one, false);
        }
        if one.is_grounded() {
            one.halt();
            one.enter(in_air(state).map_or(LANDS, |jump| jump.lands));
        } else if one.timer() > 0 {
            one.set_timer(one.timer() - 1);
        }
    } else if landing(state).is_some() {
        if one.timer() == 0 {
            one.sound(12, Channel::Common); // 0x1E1900
        }
        one.set_timer(1);
        if one.frame() >= LANDING_FRAMES {
            one.enter(RECOVER);
        }
    }
}

/// 0x1DC8E0
fn circles(one: &impl Actor) {
    one.circle();
    one.advance();
    one.set_timer(one.timer() - 1);
    let done = one.timer() <= 0;
    if done {
        brake(one, one.state());
    }
    one.drift();
    touch_down(one);
    if done {
        come_to_rest(one, RECOVER);
    }
}

fn touch_down(one: &impl Actor) {
    if one.is_grounded() && one.stance() != GROUND {
        one.set_stance(GROUND);
    }
}

/// How the speed of a dash ends.
fn brake(one: &impl Actor, state: i64) {
    let ends = match state {
        DASH => 5.0,
        DASH_BACK => 0.1,
        _ => 10.0,
    };
    one.set_drag(one.speed().map(|speed| -speed / ends));
}

/// 0x1CC030
pub fn come_to_rest(one: &impl Actor, state: i64) {
    if one.is_grounded() || one.stance() == HOVERING {
        touch_down(one);
        one.enter(state);
    } else {
        one.enter(if one.ki() > 0.0 { HOVER } else { FALL });
    }
}

/// 0x1E22A0: once, on the way down of a jump straight up.
fn steer(one: &impl Actor) {
    let (held, [x, y, z]) = (one.held_from_behind() & 15, one.speed());
    if y >= 0.0 || held == 0 || x != 0.0 || z != 0.0 {
        return;
    }
    let turn = if held & BACK != 0 {
        PI
    } else if held & AHEAD != 0 {
        0.0
    } else if held & UP != 0 {
        FRAC_PI_2
    } else {
        -FRAC_PI_2
    };
    let angle = one.angle() + turn;
    one.set_speed([0.5 * angle.sin(), y, 0.5 * angle.cos()]);
}

/// How high one hovers in its breath, in that frame of it.
fn breathes(phase: i64) -> f64 {
    0.709638 * (TAU * phase as f64 / 100.0).cos()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_jump_has_its_own_states() {
        for jump in &JUMPS {
            assert!(falls(jump.air) && !falls(jump.ground));
            assert!(landing(jump.lands).is_some());
        }
        assert!(in_air(STEERED).is_some_and(|jump| jump.leaps));
        assert!(landing(LANDS).is_some());
    }

    #[test]
    fn no_state_is_of_two_kinds() {
        for state in 0..83 {
            let kinds = [
                walks(state),
                dashes(state),
                falls(state),
                reacts(state),
                homes_in(state),
                from_ground(state).is_some(),
                landing(state).is_some(),
            ];
            assert!(kinds.iter().filter(|kind| **kind).count() < 2, "{state}");
        }
    }
}
