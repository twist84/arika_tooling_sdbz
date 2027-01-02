//! Which hit of a motion counts now, and what one does to whom it meets.
use crate::actor::{Actor, Blow, News};
use crate::mover::{wrap, AIR};
use crate::space::{dot, length, Point};
use crate::states::{HOMES, HOMES_HARD, THROWN_OFF};

const HIT: i64 = 36;
const LIE: i64 = 37;
const BLOCK: i64 = 43;
const GUARDED: i64 = 44;
/// Batting blasts back.
const BATS: std::ops::RangeInclusive<i64> = 46..=48;
const GRABS: i64 = 49;
const THROWS: i64 = 50;
const ATTACK: i64 = 53;
const SPECIAL: i64 = 54;

/// Flags of a hit: what it is for, and what it cannot meet.
const FOR_THROWS: i64 = 0xD00;
pub const GRABBING: i64 = 0x100;
const HOLDS_NOTHING: i64 = 0x1000000;
pub const PARRIES: i64 = 0xC00;
const NO_BLOW: i64 = 0x9000D80;
/// Blows of moves, and those of them that a guard weakens less.
const OF_MOVES: i64 = 0x1E;
const OF_SUPERS: i64 = 0xA;
const OF_SHOTS: i64 = 0x80;
const NO_SLAM: i64 = 0x10000000;
const SLAMS: i64 = 0x80000;

/// Reactions: small ones, up, up twice, high up, and dazed.
const FLINCHES: [i64; 7] = [0, 1, 2, 3, 4, 5, 14];
const LAUNCHED: i64 = 6;
const BLOWN: i64 = 7;
const LAUNCHED_HIGH: i64 = 12;
const DAZES: [i64; 2] = [10, 11];
/// Out of these every grab takes somebody (0x4F9790): dazed, shut in, or stuck
/// on a wall.
pub const HELPLESS: [i64; 4] = [10, 11, 13, 18];

/// 0x1CFBC0, 0x2ADCE0: the hit of the blow that counts now, by its place.
///
/// A blow meets the opponent only once, but `again` and again blasts.
pub fn strikes(one: &impl Actor, again: bool) -> Option<usize> {
    let state = one.state();
    let may = matches!(state, ATTACK | GRABS | SPECIAL | HOMES | HOMES_HARD)
        || again && BATS.contains(&state);
    if one.is_finished() || !may {
        return None;
    }
    let (hits, old, frame) = (one.hits(), one.hit_now(), one.frame());
    let mut now = old.max(one.level());
    while hits.get(now).is_some_and(|hit| hit.last < frame) {
        now += 1;
    }
    one.set_hit_now(now);
    if now != old {
        one.forget_struck();
    }
    let hit = hits.get(now)?;
    if one.has_struck() && !again || frame < hit.first {
        return None;
    }
    let counts = if state == GRABS || one.has_hand() {
        !again && (hit.flags & NO_BLOW == 0 || hit.flags & GRABBING != 0)
    } else {
        hit.has_balls && (again || hit.flags & (FOR_THROWS | HOLDS_NOTHING) == 0)
    };
    counts.then_some(now)
}

/// The hit that counts now, whomever it met.
fn now(one: &impl Actor) -> Option<(usize, Blow)> {
    let (frame, first) = (one.frame(), one.hit_now().max(one.level()));
    let hits = one.hits().into_iter().enumerate().skip(first);
    let found = hits.into_iter().find(|(_, hit)| hit.last >= frame);
    found.filter(|(_, hit)| hit.first <= frame)
}

/// 0x2AE060: a hit that meets blows and nobody's body.
pub fn waits_for(one: &impl Actor) -> Option<usize> {
    if one.state() != SPECIAL {
        return None;
    }
    let found = now(one).filter(|(_, hit)| hit.flags & PARRIES != 0);
    found.filter(|_| !one.has_struck()).map(|(place, _)| place)
}

/// 0x1CFBC0: its blow of now, which is what a parry looks for.
pub fn swings(one: &impl Actor) -> Option<usize> {
    let found = now(one).filter(|(_, hit)| hit.flags & NO_BLOW == 0 && hit.has_balls);
    found.map(|(place, _)| place)
}

/// 0x30DEE0: the first attack of a round.
pub fn lands_first(one: &impl Actor) {
    const FIRST: i64 = 30; // 0x4F97A4
    if !one.had_first() {
        one.set_had_first();
        one.rate(3); // 0x1C9B20
        one.tell(News::First(FIRST));
        one.gain(FIRST as f64);
    }
}

/// 0x4A0C80: whom one may grab; 31 is there, but its sign spoils it.
pub fn may_be_grabbed(state: i64) -> bool {
    matches!(state, 0..=30 | 32..=35 | 43 | 45..=49 | 52..=55 | 61 | 67..=82)
}

/// 0x1DB290: what the hand touched, unless a blow came first.
pub fn grabs(one: &impl Actor, reward: f64, struck: bool) {
    let two = one.other();
    let (state, reaction) = (two.state(), two.reaction());
    let helpless = HELPLESS.contains(&reaction) || one.reaches_out(reaction);
    let free = may_be_grabbed(state) || state == HIT && helpless; // 0x30D180
    let free = free && !struck;
    if one.has_hand() {
        if free {
            one.rate(2); // 0x1C9B00, 0x1FCA10
            lands_first(one);
            one.holds_other();
        }
    } else if one.state() == GRABS && free {
        one.enter(THROWS);
        lands_first(one);
    }
    one.gain(reward);
    two.gain(reward * 0.25);
}

/// 0x1CCAD0: what a hit takes, less of a tough one, and after three in a row.
/// Special moves also hurt a little through a guard.
pub fn damage<A: Actor>(me: &A, by: &A, hit: &Blow, guarded: bool, golden: bool, more: f64) -> i64 {
    if guarded && !(hit.flags & 1 != 0 && hit.flags & OF_MOVES != 0) {
        return 0;
    }
    if guarded && by.cancels() != 0 {
        return 0; // 0x1CCC48
    }
    let attack = (
        more,
        if golden { 0.05 } else { 0.0 },
        by.won_power(),
        by.card_part("attack"),
        by.card_hurts(),
    );
    let guard = match (guarded, hit.flags & OF_SUPERS != 0) {
        (false, _) => 0.0,
        (true, true) => 0.7,
        (true, false) => 0.75,
    };
    let tough = me.toughness() + me.card_part("defence");
    me.hit_by(by.hurts(hit), attack, tough, guard)
}

/// 0x1CC220: more super gauge by a hit, also for whom it hurts.
pub fn gains(one: &impl Actor, reward: f64, hurt: bool) {
    let (share, part) = if hurt {
        (0.25, "super by being hit")
    } else {
        (1.0, "super by attacks")
    };
    one.gain(reward * (share + one.card_part(part)));
}

fn guards(me: &impl Actor, hit: &Blow) -> bool {
    /// Nothing stops it.
    const UNSTOPPED: i64 = 3;
    let widest = 120.0_f64.to_radians();
    hit.breaks != UNSTOPPED
        && me.may_guard()
        && match me.state() {
            GUARDED => true,
            BLOCK => wrap(me.bearing() - me.angle()).abs() <= widest,
            _ => me.is_computer() && me.computer_guards(),
        }
}

/// How a hit comes.
#[derive(Clone, Copy, Debug)]
pub struct Comes {
    /// How whoever struck is turned.
    pub angle: f64,
    /// It is a shot: who threw it does not stand still for it.
    pub flew: bool,
    pub place: Option<Point>,
    /// How steep a beam was.
    pub pitch: f64,
}

/// 0x1CC220: `by` hits this fighter.
pub fn take<A: Actor>(me: &A, by: &A, hit: &Blow, held: &A::Held, how: Comes) {
    if me.is_safe() {
        return;
    }
    let place = how.place.unwrap_or_else(|| me.mover().position);
    let reward = hit.reward as f64;
    if hit.flags & PARRIES != 0 {
        me.stand_still(hit.stop); // 0x1CC464
        by.stand_still(hit.stop);
        by.sound(22, crate::actor::Channel::Common);
        by.flash_of(13, place, 3.0);
        gains(by, reward, false);
        gains(me, reward, true);
        return;
    }
    let mut guarded = guards(me, hit);
    if hit.flags & OF_MOVES != 0 && hit.flags & FOR_THROWS == 0 {
        by.open_card(by.card_knows("super cancel")); // 0x2AD4B8
    }
    let golden = by.is_golden() && !how.flew;
    let damage = damage(me, by, hit, guarded, golden, more_power(by));
    me.set_lean(how.pitch);
    if damage != 0 && me.counts() {
        me.tell(News::Hurt(me.health(), hit.flags));
        me.suffers(damage);
        guarded = guarded && me.health() > 0;
    }
    if guarded {
        me.enter_guarded(held, how.angle);
        gains(by, reward * 0.5, false);
    } else {
        reacts(me, by, hit, held, how);
    }
    me.struck_by(hit.sound, guarded);
    let kind = hit.spark + if guarded { 50 } else { 0 };
    me.spark_of(kind, place, 1.0 + 0.5 * me.random());
    if how.flew {
        return;
    }
    by.set_landed(!guarded);
    let (state, number) = (by.state(), by.number());
    if state == HOMES && !guarded && matches!(number, 24 | 25) {
        by.expect(&[&[crate::buttons::LIGHT]], &[]); // 0x32AEA0
    }
    by.set_locked(by.is_locked() && guarded && state != ATTACK); // 0x312630
    if !matches!(state, HIT | LIE) {
        by.stand_still(hit.stop); // 0x47B960
        if guarded && matches!(state, HOMES | HOMES_HARD) {
            by.enter_later_with(THROWN_OFF, i64::from(state == HOMES_HARD)); // 0x1E0490
        }
    }
}

/// 0x323A30: after the power-up of Gohan.
pub fn more_power(one: &impl Actor) -> f64 {
    const MORE: f64 = 0.3; // 0x4F9918
    if one.is_boosted(0) {
        MORE
    } else {
        0.0
    }
}

/// What a hit does that is not guarded.
fn reacts<A: Actor>(me: &A, by: &A, hit: &Blow, held: &A::Held, how: Comes) {
    let combo = me.combo() + 1;
    me.set_combo(combo);
    if combo > 1 {
        me.tell(News::Hits(combo));
    }
    let beaten = me.health() == 0;
    let mut kind = hit.kind;
    if FLINCHES.contains(&kind) {
        if me.stance() == AIR || beaten {
            kind = LAUNCHED;
        }
    } else if DAZES.contains(&kind) {
        if me.was_dazed() || beaten {
            kind = LAUNCHED; // 0x47B910
        }
    } else if kind == LAUNCHED_HIGH && me.was_blown() {
        kind = BLOWN;
    }
    let shot = hit.flags & OF_SHOTS != 0;
    if !beaten && me.state() != HIT && me.card_stands(hit.kind, shot) {
        me.stand_still(hit.stop); // 0x1CD598
        me.bears_it();
    } else {
        me.set_sent(!how.flew && me.goes_away(held, by)); // 0x1CC954
        me.enter_struck(kind, held, how.angle);
        if kind == LAUNCHED_HIGH {
            me.set_blown();
        }
        if DAZES.contains(&kind) {
            me.set_dazed();
        }
        let slams = hit.flags & SLAMS != 0 || by.card_knows("wall smash");
        if hit.flags & NO_SLAM == 0 && slams {
            me.set_slams(true);
        }
    }
    let reward = hit.reward as f64;
    gains(me, reward, true);
    me.shaken_by(hit);
    lands_first(by);
    gains(by, reward, false);
}

/// 0x30D8C0, 0x30DAF0: does it hit a wall (0) or the floor (1) that hard?
pub fn slams(one: &impl Actor, side: usize, on: Option<(Point, i64)>) -> bool {
    /// Some walls are soft.
    const SOFT: i64 = 0x20;
    // How fast, and how straight (0x4F9794).
    let (fast, widest) = [(1.3, 60.0_f64), (4.5, 30.0)][side & 1];
    let (way, speed) = (one.speed(), length(&one.speed()));
    let Some((normal, flags)) = on else {
        return false;
    };
    let may = one.may_slam(side) && !one.was_slammed() && one.health() != 0;
    if !may || flags & SOFT != 0 || speed < fast {
        return false;
    }
    -dot(way, normal) >= widest.to_radians().cos() * speed
}
