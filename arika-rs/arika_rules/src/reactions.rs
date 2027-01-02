//! What happens to a fighter who is hit. What follows a reaction begins once
//! all hits of the frame were dealt.
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};
use std::sync::Arc;

use crate::actor::{Actor, Channel, Glow, Next, Out, Shout};
use crate::buttons::GUARD;
use crate::mover::{AIR, GROUND, HOVERING, LYING};
use crate::script::frame;
use crate::space::length;
use crate::states;

/// States.
const STAND: i64 = 0;
const HOVER: i64 = 32;
const FALL: i64 = 35;
const LIE: i64 = 37;
const CATCHES: i64 = 46;
const KEEPS: i64 = 47;
const ENDS: i64 = 48;
const RECOVER: i64 = 55;
const LIE_FACE: i64 = 60;
const EATS: i64 = 76;

/// Kinds of reactions; below 6 one only flinches.
const BLOWN: i64 = 7;
const DIZZY: i64 = 10;
const SHOCKED: i64 = 11;
const SHUT_IN: i64 = 13;
const SHORT: i64 = 14;
const THROWN: i64 = 16;
const LANDED: i64 = 17;
const ON_WALL: i64 = 18;
const OFF_FLOOR: i64 = 19;
/// In a ball, until the floor.
const CAGED: i64 = 21;
const FLOORED: i64 = 22;
const SENT_DOWN: i64 = 24;
const SKIPS: i64 = 25;
const BOUNCES: i64 = 27;
/// Like that, with a ring.
const SLAMMED: i64 = 28;

/// Of a blow: it came from a shot.
const SHOT: i64 = 0x80;
/// Special moves throw everybody as far.
const AS_FAR: i64 = 0x8000;
/// A beam lifts one as it is turned.
const LEANS: i64 = 0x800000;
/// Of a wall: one does not stick to it.
const SOFT: i64 = 0x20;

/// How fast a hit pushes, and what is lost of it in a frame (0x4A0690), and
/// the same against a guard (0x4A0710).
pub const PUSHES: [(f64, f64); 16] = [
    (1.6, 0.45),
    (1.8, 0.45),
    (2.0, 0.45),
    (2.2, 0.45),
    (2.5, 0.45),
    (2.7, 0.45),
    (2.9, 0.45),
    (3.2, 0.45),
    (3.4, 0.45),
    (3.6, 0.45),
    (5.2, 0.45),
    (5.6, 0.45),
    (6.0, 0.45),
    (6.4, 0.45),
    (0.8, 0.45),
    (3.6, 0.45),
];
pub const GUARD_PUSHES: [(f64, f64); 16] = [
    (0.8, 0.1),
    (1.2, 0.1),
    (1.5, 0.065),
    (2.2, 0.1),
    (2.5, 0.1),
    (2.7, 0.1),
    (2.9, 0.1),
    (3.2, 0.1),
    (3.4, 0.1),
    (3.6, 0.1),
    (5.2, 0.1),
    (5.6, 0.1),
    (6.0, 0.1),
    (6.4, 0.1),
    (0.8, 0.1),
    (1.08, 0.0432),
];
/// Frames until the push begins: 0x4A0960, and 0x4A09A0 behind a guard.
pub const STUNS: [i64; 16] = [4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 5, 7, 0, 1, 2, 3];
pub const GUARD_STUNS: [i64; 16] = [12, 16, 12, 10, 12, 14, 16, 18, 20, 22, 24, 26, 0, 1, 2, 3];
/// Speeds and pulls of those who fly off, for a weight of 0; each weight more
/// takes a tenth (0x4A0170), but not of the fourth and from the 17th on.
pub const LAUNCHES: [(f64, f64); 16] = [
    (0.9, -0.11),
    (3.0, -0.1),
    (1.2, -0.04),
    (4.0, -0.225),
    (1.8, -0.085),
    (2.7, -0.11),
    (0.0, -0.11),
    (0.3, -0.11),
    (0.6, -0.11),
    (1.2, -0.11),
    (1.5, -0.11),
    (1.8, -0.11),
    (2.1, -0.11),
    (2.4, -0.11),
    (2.7, -0.11),
    (3.0, -0.11),
];
const LATE_LAUNCHES: [(f64, f64); 2] = [(4.5, -0.11), (3.6, -0.11)];
/// 0x4A0D90: how a slam on the floor throws one up again: along, up, the pull.
pub const BOUNCING: [(f64, f64, f64); 4] = [
    (0.12, 4.0, -0.11),
    (0.15, 3.5, -0.11),
    (0.5, 3.0, -0.11),
    (0.15, 2.2, -0.11),
];

const SHORT_FOR: i64 = 43; // 0x4FA8E4
/// 0x316F20: how long, and what every three presses add to that.
const DAZED_FOR: i64 = 120;
const SHAKES_OFF: i64 = 2;
/// 0x371D70: how long, a press, and what sets one free.
const SHUT_FOR: i64 = 180;
const FREES: i64 = 4;
const FREE_AT: i64 = 102;
const SHUTS: &str = "eff/e26/e26325";
const ASIDE_FASTER: f64 = 1.8;
const ESCAPE_TURN: f64 = 0.02181661;
/// A senzu bean: when it is eaten, when it heals, how long (0x1F3DA0).
const CHEWS: i64 = 25;
const EATEN: i64 = 45;
const HEALS_AFTER: i64 = 60;
const SWALLOWED: i64 = 90;
const LONGEST_MEAL: i64 = 3600;
const HEALTH: i64 = crate::gauges::HEALTH;
const KEEPS_WAIT: i64 = 45;
/// From here repeated hits lift less.
const STEEP: f64 = 65.0;
/// How loud it is out of the arms of 16.
const RINGS: [i64; 2] = [45, 79];
/// On a wall: frames on it, what three presses add, and how fast it goes then
/// (0x4F9850); then down: the speed and the pull.
const STUCK: i64 = 120;
const PRESSES: usize = 3;
const HURRY: i64 = 4;
const DROP: (f64, f64) = (-0.5, -0.135);
const DUST: f64 = 2.0; // 0x4F97D4 on
const DUST_LESS: f64 = 0.4;
const DUST_WAIT: i64 = 5;
/// What flies and lands loudly.
const FAST: f64 = 4.0;
const HARD: f64 = 3.8;
const BOUNCE_FRAMES: i64 = 30; // 0x4F97F4
const STEEP_UP: f64 = 1.48353; // 85 degrees
/// When blown away, 0x4F9810.
const EXPOSED: i64 = 12;
/// Then nobody grabs one for a while.
const RISE_SAFE: i64 = 12;
const FLINCH_SAFE: i64 = 11;
/// How often it comes up again (0x4F981C): along, up, and until when it does
/// not look for the floor; the last time it slows down.
const SKIPPING: [(f64, f64, i64); 3] = [(1.3, 1.4, 17), (0.6, 0.8, 35), (0.3, 0.6, 0)];
const SKIP_PULL: f64 = -0.11;
const SKIP_STOPS: f64 = 20.0;
/// Cries.
const HURT: i64 = 0;
const HURT_MORE: i64 = 1;
const UPWARDS: i64 = 2;
const BLOWN_UP: i64 = 3;
const LIES: i64 = 6;

/// What of a hit counts for who is hit.
#[derive(Clone, Copy, Debug, Default)]
pub struct Hit {
    pub push: usize,
    pub stun: usize,
    pub block: usize,
    pub launch: usize,
    /// In degrees: how steep it throws one up, and how far aside.
    pub rise: i64,
    pub turn: i64,
    pub flags: i64,
}

/// What a reaction is begun with.
#[derive(Clone, Copy, Debug)]
pub enum Cause {
    /// A hit, and from which angle.
    Hit(Hit, f64),
    /// What follows or how hard it is, and the damage.
    Then(Option<i64>, f64),
}

impl Cause {
    fn hit(self) -> (Hit, f64) {
        match self {
            Self::Hit(hit, angle) => (hit, angle),
            Self::Then(..) => (Hit::default(), 0.0),
        }
    }

    fn then(self) -> (Option<i64>, f64) {
        match self {
            Self::Hit(..) => (None, 0.0),
            Self::Then(what, damage) => (what, damage),
        }
    }
}

/// Out of which one may not break: flag 0x40 of 0x1F5440.
fn no_way_out(kind: i64) -> bool {
    matches!(kind, THROWN | BOUNCES | CAGED | FLOORED | DIZZY | SHOCKED)
}

/// The reaction to a hit: state 36.
pub async fn hit<A: Actor>(one: A, kind: i64, cause: Cause) {
    one.set_reaction(kind);
    if no_way_out(kind) {
        one.set_no_way_out(true); // 0x1F5440
    } else if !matches!(kind, SLAMMED | SENT_DOWN) {
        one.set_no_way_out(false); // as before
    }
    let (one, (hit, angle), (then, damage)) = (&one, cause.hit(), cause.then());
    match kind {
        SKIPS => skip(one, then.unwrap_or_default(), damage).await,
        LANDED => land(one).await,
        ON_WALL => on_wall(one).await,
        OFF_FLOOR => off_floor(one).await,
        THROWN => thrown(one, then.unwrap_or_default(), damage).await,
        CAGED => caged(one).await,
        BOUNCES | SLAMMED => bounce(one, then, damage, kind == SLAMMED).await,
        SENT_DOWN => sent_down(one, then.unwrap_or_default()).await,
        FLOORED => floored(one).await,
        SHUT_IN => shut_in(one, hit, angle).await,
        DIZZY | SHOCKED => dazed(one, kind, hit, angle).await,
        0..6 | SHORT => flinch(one, kind, hit, angle).await,
        _ => fly(one, kind, hit, angle).await,
    }
}

/// The other states in which one only reacts. `slot` is the motion in which
/// one lay there.
pub async fn react<A: Actor>(one: A, state: i64, slot: i64) {
    let one = &one;
    match state {
        LIE => lie(one, 181).await,
        LIE_FACE => lie(one, 180).await,
        EATS => eat(one, slot).await,
        79..=82 => escape(one, state).await,
        CATCHES => catch(one).await,
        KEEPS => keep(one).await,
        ENDS => end(one).await,
        39 => roll(one, lying(slot, 184), 1.05, false).await,
        40 => roll(one, lying(slot, 185), -1.4, true).await,
        41 => roll_aside(one, lying(slot, 187)).await,
        42 => roll_aside(one, lying(slot, 186)).await,
        _ => get_up(one, slot).await,
    }
}

/// What a motion on the ground adds to play in this stance.
fn in_stance(one: &impl Actor, slot: i64) -> i64 {
    slot + match one.stance() {
        GROUND => 0,
        AIR => 600,
        _ => 300,
    }
}

fn pushed(one: &impl Actor, angle: f64, (speed, brake): (f64, f64)) {
    one.halt();
    let (x, z) = (angle.sin(), angle.cos());
    one.set_speed([speed * x, 0.0, speed * z]);
    one.set_drag([-brake * x, 0.0, -brake * z]);
}

/// 0x318470, 0x1DF110: who has a wall behind pushes the other away.
fn yield_to(one: &impl Actor, hit: Hit, walled: bool) {
    if !walled || hit.flags & SHOT != 0 || !one.has_opponent() {
        one.drift();
    } else {
        one.drift_against();
    }
}

/// 0x318890, 0x318470: still for a while, then a push.
async fn flinch(one: &impl Actor, kind: i64, hit: Hit, angle: f64) {
    pushed(one, angle, PUSHES[hit.push & 15]);
    let mut still = STUNS[hit.stun & 15];
    let slot = if one.stance() == GROUND { 150 } else { 450 };
    one.play(slot + if kind == SHORT { 6 } else { kind }, 0, 0.02);
    one.cry(if kind < 3 { HURT } else { HURT_MORE });
    let mut walled = false;
    loop {
        frame().await;
        walled = walled || one.is_walled();
        one.advance();
        if still <= 0 {
            yield_to(one, hit, walled);
        }
        if one.is_finished() || kind == SHORT && one.frame() >= SHORT_FOR {
            one.set_next(Next::State(RECOVER));
            one.set_after(FLINCH_SAFE);
        } else if still > 0 {
            still -= 1;
        }
    }
}

/// 0x371940, 0x371D70: by a move of Buu, until it frees itself; each press
/// helps.
async fn shut_in(one: &impl Actor, hit: Hit, angle: f64) {
    const ANY_BUTTON: [u32; 9] = [0x3CF; 9]; // 0x4FA540
    let glow = |group| {
        Some(Glow {
            effect: SHUTS,
            bone: "Ground",
            out: Out::At([0.0, 12.5, 0.0]),
            group,
        })
    };
    let slot = if one.stance() == GROUND { 171 } else { 471 };
    pushed(one, angle, PUSHES[hit.push & 15]);
    let (mut still, mut phase, mut time, mut frees) = (STUNS[hit.stun & 15], 0, 0, 0);
    let mut waits = one.struggles();
    one.play(slot, 0, 0.02);
    one.set_glow(glow(0));
    let mut closes = true;
    one.expect(&[&ANY_BUTTON], &[]);
    one.cry(4);
    one.sound(1, Channel::Common);
    loop {
        frame().await;
        time += 1;
        if time >= SHUT_FOR {
            one.play(101, 0, 0.17);
            one.set_glow(None);
            one.set_next(Next::State(RECOVER));
            one.set_after(RISE_SAFE);
            continue;
        }
        let mut speed = 1.0;
        let count = one.count(0);
        if phase == 1 && count > 0 {
            one.set_count(0, count - 1);
            (frees, speed) = (frees + FREES, FREES as f64);
        }
        one.advance_by(speed);
        if still > 0 {
            still -= 1;
        } else {
            one.drift();
        }
        if phase == 0 {
            if one.frame() >= 30 && closes {
                closes = false;
                one.set_glow(glow(1));
                one.sound(2, Channel::Common);
            }
            if let Some(waits) = &mut waits {
                *waits -= 1;
                if *waits <= 0 {
                    one.set_count(0, 1);
                }
            }
            if one.count(0) > 0 {
                phase = 1;
                one.expect(&[&ANY_BUTTON], &[]);
                one.play(slot, 1, 0.02);
                one.set_glow(glow(2));
            }
        } else if phase == 1 {
            frees += 1;
            if frees >= FREE_AT {
                phase = 2;
                one.play(slot, 3, 0.02);
                one.set_glow(None);
                one.flare(SHUTS, "Ground", [0.0, 12.5, 0.0], 3);
                one.sound(3, Channel::Common);
            }
        } else if one.is_finished() {
            one.set_next(Next::State(RECOVER));
            one.set_after(RISE_SAFE);
        }
    }
}

/// 0x316F20, 0x317360: stays there until it comes to, or is hit.
async fn dazed(one: &impl Actor, kind: i64, hit: Hit, angle: f64) {
    let (slot, effect, bone, above, cry) = if kind == DIZZY {
        (170, "eff/e00/e00018", "Ground", 12.0, 4)
    } else {
        (169, "eff/e00/e00016", "Chest", 0.0, 5)
    };
    let slot = in_stance(one, slot);
    pushed(one, angle, PUSHES[hit.push & 15]);
    let (mut still, mut wakes, mut time) = (STUNS[hit.stun & 15], false, 0);
    one.play(slot, 0, 0.02);
    one.set_glow(Some(Glow {
        effect,
        bone,
        out: Out::At([0.0, above, 0.0]),
        group: 0,
    }));
    one.tell_dazed(19 - kind);
    one.expect(&[&[0x3C0; 9]], &[]); // 0x4F9838
    one.cry(cry);
    loop {
        frame().await;
        let (mut speed, count) = (1.0, one.count(0));
        if !wakes && count >= PRESSES {
            one.set_count(0, count - PRESSES);
            (time, speed) = (time + SHAKES_OFF, 2.0);
        }
        one.advance_by(speed);
        if still <= 0 {
            one.drift();
        }
        if !wakes {
            time += 1;
            if time >= DAZED_FOR {
                wakes = true;
                one.play(slot, if one.is_grounded() { 2 } else { 3 }, 0.17);
                one.set_glow(None);
            }
        } else if one.is_finished() {
            one.set_next(Next::State(RECOVER));
            one.set_after(RISE_SAFE);
        }
        if still > 0 {
            still -= 1;
        }
    }
}

/// By how many degrees less the hits of a long combo lift.
fn lifts_less(combo: i64) -> f64 {
    (match combo.min(65) {
        ..5 => 0,
        5..11 => 5,
        11..14 => 7,
        14 => 10,
        15 => 13,
        16 => 15,
        17 => 17,
        18 => 20,
        19 => 25,
        20 => 30,
        combo => combo + 10,
    }) as f64
}

/// Of a hit: how fast one flies, and the pull; the heavy ones less.
fn launch(one: &impl Actor, launch: usize, same: bool) -> (f64, f64) {
    let (speed, pull) = match launch & 31 {
        early @ 0..=15 => LAUNCHES[early],
        17 => LATE_LAUNCHES[1],
        _ => LATE_LAUNCHES[0],
    };
    if same {
        return (speed, pull);
    }
    (speed * (1.0 - 0.1 * one.weight() as f64), pull)
}

/// As `round` of Python does it, for how fast one still spins.
fn rounded(value: f64) -> f64 {
    format!("{value:.5}").parse().unwrap_or(value)
}

/// 0x314530, 0x3141E0, 0x3161F0: off the ground and down again.
async fn fly(one: &impl Actor, kind: i64, hit: Hit, angle: f64) {
    let (blown, mut rise) = (kind == BLOWN, hit.rise as f64);
    if hit.flags & LEANS != 0 {
        rise = (rise - one.lean().to_degrees()) / 2.0;
    } else if rise >= STEEP {
        rise = STEEP.max(rise - lifts_less(one.combo()));
    }
    let (rise, angle) = (rise.to_radians(), angle - (hit.turn as f64).to_radians());
    let same = hit.launch == 3 || hit.launch >= 16 || hit.flags & AS_FAR != 0;
    let (speed, pull) = launch(one, hit.launch, same);
    one.halt();
    one.set_speed([
        speed * rise.cos() * angle.sin(),
        speed * rise.sin(),
        speed * rise.cos() * angle.cos(),
    ]);
    one.set_pull([0.0, pull, 0.0]);
    one.set_stance(AIR);
    one.set_careful(true);
    let mut still = STUNS[hit.stun & 15];
    one.play(if blown { 460 } else { 458 }, 0, 0.02);
    if blown || one.combo() < 2 {
        one.cry(UPWARDS);
    }
    let (mut spin, mut bounces, mut exposed) = (1.0_f64, BOUNCE_FRAMES, EXPOSED);
    if blown {
        spin = 3.0;
    }
    loop {
        frame().await;
        one.advance_by(spin);
        if blown && exposed <= 0 {
            one.keep_safe();
        }
        if still <= 0 {
            one.drift();
            if blown {
                spin = rounded(spin - 0.1).max(0.5);
            }
            let walled = one.is_walled();
            if walled && one.wall().is_some_and(|(_, flags)| flags & SOFT != 0) {
                one.forget_wall_slam();
            }
            if walled && one.slams_on_wall() {
                one.set_next(Next::Hit(ON_WALL, None, 0.0));
            } else if one.speed()[1] <= 0.0 && one.is_grounded() {
                if !blown && bounces > 0 && one.slams_on_floor() {
                    one.set_next(Next::Hit(OFF_FLOOR, None, 0.0));
                } else {
                    let escape = states::how_to_escape(one).map(Next::State);
                    one.set_next(escape.unwrap_or(Next::Hit(LANDED, None, 0.0)));
                }
            }
        }
        bounces -= 1;
        exposed -= 1;
        if still > 0 {
            still -= 1;
            if still == 0 && speed >= FAST && !blown {
                one.sound(44, Channel::Common);
            }
        }
    }
}

/// 0x317D80, 0x317FA0: stuck on it for a while, then it slides down.
async fn on_wall(one: &impl Actor) {
    let slot = in_stance(one, 163);
    one.halt();
    one.play(slot, 0, 0.02);
    // Who has not moved since touches none (0x2FFD78).
    if let Some(([x, _, z], _)) = one.wall() {
        one.set_angle(x.atan2(z));
    }
    one.set_slammed();
    one.set_mashed(0);
    one.cry(BLOWN_UP);
    let (mut phase, mut frames, mut fresh) = (0, 0, true);
    loop {
        frame().await;
        if fresh {
            fresh = false;
            one.sound(45, Channel::Common);
            one.effect(1, "HipBone", 1.0, 0);
            one.shake(1, 1.0); // 0x318304
        }
        let (mut speed, mashed) = (1.0, one.mashed());
        if phase == 1 && mashed >= PRESSES as i64 {
            one.set_mashed(mashed - PRESSES as i64);
            (frames, speed) = (frames + HURRY, HURRY as f64);
        }
        one.advance_by(speed);
        one.drift();
        if phase == 0 && one.is_finished() {
            phase = 1;
            one.play(slot + 2, 0, 0.17);
        } else if phase == 1 {
            frames += 1;
            if frames >= STUCK {
                phase = 2;
                one.play(slot + 1, 0, 0.17);
            }
        } else if phase == 2 && one.frame() >= 10 {
            phase = 3;
            one.set_speed([0.0, DROP.0, 0.0]);
            one.set_pull([0.0, DROP.1, 0.0]);
        } else if phase == 3 && one.is_finished() && one.is_grounded() {
            one.halt();
            one.set_next(Next::Hit(FLOORED, None, 0.0));
        }
    }
}

/// 0x3151C0, 0x3153C0: the floor throws it nearly straight up.
async fn off_floor(one: &impl Actor) {
    let [x, _, z] = one.speed();
    let (angle, (speed, pull)) = (x.atan2(z), launch(one, 2, false));
    one.halt();
    let flat = speed * STEEP_UP.cos();
    one.set_speed([
        flat * angle.sin(),
        speed * STEEP_UP.sin(),
        flat * angle.cos(),
    ]);
    one.set_pull([0.0, pull, 0.0]);
    one.play(in_stance(one, 167), 0, 0.02);
    one.set_careful(true);
    one.set_slammed();
    let mut fresh = true;
    loop {
        frame().await;
        if fresh {
            fresh = false;
            one.sound(45, Channel::Common);
            one.effect(2, "Ground", 1.0, 0);
            one.shake(0, 1.0); // 0x3154DC
        }
        one.advance();
        one.drift();
        if one.is_grounded() {
            one.set_next(Next::Hit(LANDED, None, 0.0));
        }
    }
}

/// 0x3137F0, 0x313C60: once up again, then along the floor.
async fn land(one: &impl Actor) {
    let [x, y, z] = one.speed();
    let hard = length(&[x, y, z]) >= HARD;
    let thud = if hard { 45 } else { 9 };
    let speed = [x, (-0.5 * y).min(1.4), z];
    let far = match length(&speed) {
        0.0 => 1.0,
        far => far,
    };
    one.halt();
    one.set_speed(speed);
    one.set_drag(speed.map(|part| -0.18 * part / far));
    one.set_pull([0.0, -0.11, 0.0]);
    one.play(176, 0, 0.02);
    one.sound(thud, Channel::Common);
    if hard {
        one.effect(25, "Ground", 2.0, 0);
    } else {
        one.effect(24, "Ground", 1.0, 0);
    }
    one.set_stance(GROUND);
    one.set_careful(true);
    let (mut down, mut fresh) = (false, true);
    let (mut wait, mut dust) = (DUST_WAIT, DUST);
    loop {
        frame().await;
        if fresh {
            fresh = false;
            one.shake(0, 1.0); // 0x313CF8
        }
        if hard {
            wait -= 1; // dust while it slides
            if wait <= 0 {
                one.effect(25, "Ground", dust + one.random(), 1);
                (wait, dust) = (DUST_WAIT, (dust - DUST_LESS).max(0.0));
            }
        }
        one.advance();
        one.drift();
        one.keep_safe();
        if !down {
            if one.is_grounded() {
                down = true;
                one.set_careful(false);
                one.sound(thud, Channel::Common);
                if hard {
                    one.effect(25, "Ground", 1.0, 0);
                }
            }
        } else if one.is_finished() {
            one.enter(LIE);
        }
    }
}

/// 0x3157F0, 0x315910, 0x3159D0: let go, it flies until it lands.
async fn thrown(one: &impl Actor, then: i64, damage: f64) {
    one.set_stance(AIR);
    one.set_careful(true);
    one.set_still(true);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if one.is_grounded() {
            one.lose(damage);
            one.set_next(Next::Hit(then, (then == BOUNCES).then_some(3), 0.0));
        }
    }
}

/// 0x3155D0, 0x315640, 0x315780: in a ball that bursts on the floor.
async fn caged(one: &impl Actor) {
    one.set_stance(AIR);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if one.is_grounded() {
            one.sound(39, Channel::Common);
            one.set_next(Next::Hit(BOUNCES, Some(3), 0.0));
        }
    }
}

/// 0x315A90, 0x315BD0: hits the floor and is thrown up by it. Without a
/// number it is that of a pile driver, which is quiet.
async fn bounce(one: &impl Actor, which: Option<i64>, damage: f64, slammed: bool) {
    let index = match which {
        None => 0,
        Some(_) if slammed => 1,
        Some(which) => which as usize & 3,
    };
    let (along, up, pull) = BOUNCING[index];
    one.set_careful(true);
    one.keep_safe();
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        one.keep_safe();
        if phase == 0 && one.is_grounded() {
            phase = 1;
            let [x, _, z] = one.ahead();
            one.halt();
            one.set_speed([-along * x, up, -along * z]);
            one.set_pull([0.0, pull, 0.0]);
            one.play(177, 0, 0.02);
            match which {
                None => {}
                Some(which) if slammed => {
                    one.sound_of_opponent(RINGS[which as usize & 1]); // 0x313560
                    one.shake(1, 1.0); // 0x2F03F0
                }
                Some(_) => {
                    one.sound(45, Channel::Common); // 0x315F30
                    one.effect(2, "Ground", 1.0, 0);
                    one.shake(0, 1.0);
                }
            }
            one.lose(damage);
        } else if phase == 1 && one.speed()[1] <= 1.1 + 1e-5 {
            phase = 2;
            one.play(177, 1, 0.0);
        } else if phase == 2 && one.is_grounded() {
            one.set_next(Next::Hit(LANDED, None, 0.0));
        }
    }
}

/// 0x316890, 0x316940: over the floor like a flat stone.
async fn skip(one: &impl Actor, slot: i64, damage: f64) {
    one.set_careful(true);
    one.set_still(true);
    let (mut phase, mut waits) = (0, false);
    loop {
        frame().await;
        one.advance();
        one.drift();
        one.keep_safe();
        if waits {
            if one.frame() >= SKIPPING[phase - 1].2 {
                waits = false;
                one.set_careful(false);
            }
        } else if phase == 3 {
            if one.is_finished() {
                one.set_careful(false);
                one.set_still(false);
                one.set_next(Next::State(LIE));
            }
        } else if one.is_grounded() && (phase == 0 || one.is_finished()) {
            let (along, up, until) = SKIPPING[phase];
            let [x, _, z] = one.ahead();
            one.halt();
            let speed = [along * x, up, along * z];
            one.set_speed(speed);
            one.set_pull([0.0, SKIP_PULL, 0.0]);
            if phase == 2 {
                one.set_drag(speed.map(|part| -part / SKIP_STOPS));
            }
            one.follow(slot, 13 + phase, if phase == 0 { 0.02 } else { 0.0 });
            one.advance();
            one.set_still(true);
            one.set_careful(true);
            if phase == 0 {
                one.effect(2, "Head", 1.0, 0);
                if damage > 0.0 {
                    one.lose(damage);
                }
                one.sound(45, Channel::Common);
                one.shake(0, 1.0);
            } else {
                one.sound(9, Channel::Common);
            }
            (phase, waits) = (phase + 1, until > 0);
        }
    }
}

/// 0x317810, 0x317960: straight to the floor, out of a throw.
async fn sent_down(one: &impl Actor, then: i64) {
    one.follow(526, 7, 0.02);
    one.halt();
    one.set_pull([0.0, -0.5, 0.0]);
    one.set_stance(AIR);
    one.set_careful(true);
    let mut down = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !down {
            if one.is_grounded() {
                down = true;
                one.follow(526, 8, 0.02);
                one.halt();
            }
        } else if one.is_finished() {
            one.set_next(Next::Hit(then, None, 0.0));
        }
    }
}

/// 0x317B70, 0x313C60: onto its face, and a bit further.
async fn floored(one: &impl Actor) {
    let [x, _, z] = one.speed();
    let far = match length(&[x, z]) {
        0.0 => 1.0,
        far => far,
    };
    one.halt();
    one.set_speed([x, 0.0, z]);
    one.set_drag([-0.18 * x / far, 0.0, -0.18 * z / far]);
    one.play(175, 0, 0.02);
    one.sound(9, Channel::Common);
    one.set_stance(GROUND);
    one.set_careful(false);
    one.keep_safe();
    let (mut down, mut fresh) = (false, true);
    loop {
        frame().await;
        if fresh {
            fresh = false;
            one.shake(0, 1.0); // 0x313CF8
        }
        one.advance();
        one.drift();
        one.keep_safe();
        if !down && one.is_grounded() {
            down = true;
            one.sound(9, Channel::Common);
        }
        if one.is_finished() {
            one.enter(LIE_FACE);
        }
    }
}

/// Out of a fall: which way, how fast up, the pull, how fast along, the brake.
fn hop(state: i64) -> (f64, f64, f64, f64, f64) {
    match state {
        79 => (0.0, 1.55, -0.125, 1.0, 0.0),
        80 => (180.0, 1.55, -0.115, 1.0, 0.0),
        81 => (80.0, 1.55, -0.115, 1.0, 0.0),
        _ => (-80.0, 1.55, -0.115, 1.0, 0.0),
    }
}

/// 0x1F4520, 0x1F4CF0: out of a fall with a hop, for a bar of ki.
async fn escape(one: &impl Actor, state: i64) {
    let ahead = state == 79;
    one.set_stance(GROUND);
    one.face();
    one.halt();
    one.play(114 + state, 0, 0.0);
    one.set_careful(true);
    one.shout(Shout::Escapes);
    one.sound(42, Channel::Common);
    one.pay(20.0, KEEPS_WAIT);
    let mut hopping = false;
    loop {
        frame().await;
        let old = one.part();
        one.advance();
        one.drift();
        if !ahead || one.frame() < 18 {
            one.keep_safe();
        }
        if !hopping {
            match state {
                81 => one.turn_by(-ESCAPE_TURN),
                82 => one.turn_by(ESCAPE_TURN),
                _ => {}
            }
            if old != one.part() {
                let (turn, up, pull, along, brake) = hop(state);
                let angle = one.angle() + turn.to_radians();
                let (x, z) = (angle.sin(), angle.cos());
                one.set_speed([along * x, up, along * z]);
                one.set_drag([-brake * x, 0.0, -brake * z]);
                one.set_pull([0.0, pull, 0.0]);
                hopping = true;
                one.set_still(true);
            }
        } else if one.speed()[1] <= 0.0 && one.is_grounded() {
            one.play(114 + state, 3, 0.0);
            one.sound(12, Channel::Common);
            one.advance();
            one.halt();
            one.enter(RECOVER);
        }
    }
}

/// One frame of the motions that bat blasts back; is a part over?
fn swing(one: &impl Actor) -> bool {
    let old = one.part();
    one.advance();
    one.drift();
    one.is_finished() || one.part() != old
}

/// What it costs to bat back that many: 0x4C1300.
fn keeping(count: usize) -> f64 {
    [6.0, 5.0, 4.0].get(count).copied().unwrap_or(3.0)
}

fn bats(one: &impl Actor) -> i64 {
    if one.is_grounded() {
        145
    } else {
        445
    }
}

/// 0x1E4810, 0x1E48E0: a swing; whoever caught a blast may go on.
async fn catch(one: &impl Actor) {
    one.face();
    let slot = bats(one);
    one.play(slot, 0, 0.02);
    one.halt();
    one.on_choose(Box::new(|one| {
        (one.has_caught() && one.ki() >= keeping(0)).then_some(Next::State(KEEPS))
    }));
    let (mut started, mut turned) = (false, false);
    loop {
        frame().await;
        let over = swing(one);
        one.pay(0.0, 1);
        if !started {
            started = one.frame() >= 8;
            if started {
                one.shout(Shout::Bats);
            }
        } else if over && !turned {
            turned = true;
            one.play(slot, 1, 0.02);
        } else if over {
            one.come_to_rest();
        }
    }
}

/// How many were batted back, and whether another one came.
#[derive(Default)]
struct Keeping {
    count: AtomicUsize,
    again: AtomicBool,
}

fn goes_on_keeping(one: &impl Actor, keeps: &Keeping) -> Option<Next> {
    let cost = keeping(keeps.count.load(Relaxed));
    if !one.holds(GUARD) {
        return Some(Next::State(
            states::leaves_catching(one, true).unwrap_or(ENDS),
        ));
    }
    if one.has_caught() {
        if one.ki() < cost {
            one.pay(cost, KEEPS_WAIT);
            return Some(Next::State(ENDS));
        }
        one.forget_catch();
        keeps.again.store(true, Relaxed);
        return None;
    }
    (one.ki() < cost).then_some(Next::State(ENDS))
}

/// 0x1E4ED0, 0x1E4FB0, 0x1E51E0: again and again while guard is held.
async fn keep(one: &impl Actor) {
    let slot = bats(one);
    one.play(slot, 2, 0.02);
    one.halt();
    one.forget_catch();
    let keeps = Arc::new(Keeping::default());
    keeps.again.store(true, Relaxed);
    let asked = keeps.clone();
    one.on_choose(Box::new(move |one| goes_on_keeping(one, &asked)));
    loop {
        frame().await;
        swing(one);
        if keeps.again.swap(false, Relaxed) {
            one.play(slot, 2, 0.02);
            swing(one);
            let count = keeps.count.load(Relaxed);
            one.pay(keeping(count), KEEPS_WAIT);
            one.gain(one.drains(count) as f64);
            keeps.count.store(count + 1, Relaxed);
        } else {
            one.pay(0.0, 1);
        }
    }
}

/// 0x1E4C00, 0x1E4CF0, 0x1E4DA0
async fn end(one: &impl Actor) {
    one.play(bats(one), 4, 0.02);
    one.halt();
    // Here the game does not mind whether there is enough ki.
    one.on_choose(Box::new(|one| {
        let leaves = states::leaves_catching(one, false);
        let keeps = || one.has_caught().then_some(KEEPS);
        leaves.or_else(keeps).map(Next::State)
    }));
    loop {
        frame().await;
        let over = swing(one);
        one.pay(0.0, 1);
        if over {
            one.come_to_rest();
        }
    }
}

/// 0x1DD360, 0x1DCF90, 0x1DD0E0: on its back, or its face (180).
async fn lie(one: &impl Actor, slot: i64) {
    one.halt();
    one.play(slot, 0, 0.17);
    if one.health() != 0 {
        one.sound(LIES, Channel::Cry); // one time in six
    }
    one.set_stance(LYING);
    let mut frames = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        one.keep_safe();
        if one.is_grounded() {
            frames += 1;
            one.set_pull([0.0; 3]);
        } else {
            one.set_pull([0.0, -0.45, 0.0]);
        }
        if frames >= 30 && one.revives() {
            one.on_choose(Box::new(move |_| Some(Next::With(EATS, slot))));
        } else if frames >= 30 && one.health() > 0 {
            one.on_choose(Box::new(move |one| {
                Some(Next::With(states::how_to_rise(one), slot))
            }));
        }
    }
}

/// 0x1F3A40, 0x1F3DA0, 0x1F4140: a senzu bean, and then its super gauge.
///
/// It may go on with anything else while the gauge becomes health.
async fn eat(one: &impl Actor, slot: i64) {
    one.halt();
    one.play(80, if slot == 180 { 0 } else { 2 }, 0.01);
    one.set_careful(true);
    let heal = || one.set_health(HEALTH.min(one.health() + 2));
    let (mut age, mut done) = (0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if age < SWALLOWED {
            one.keep_safe();
            if age == CHEWS {
                one.sound(20, Channel::Common);
            } else if age == EATEN {
                one.eat_bean();
                one.effect(20, "Ground", 1.0, 0);
                one.sound(0x4C, Channel::Common);
            }
        }
        if age >= HEALS_AFTER && age % 2 == 0 && done == 0 {
            if age < SWALLOWED {
                heal();
            } else if one.super_gauge() > 0 {
                one.spend(1);
                heal();
            } else {
                done = 1;
                one.play(101, 0, 0.17);
            }
        }
        if age == SWALLOWED {
            one.set_careful(false);
            one.sound(0x4B, Channel::Common);
            one.on_choose(Box::new(|one| states::goes_on(one).map(Next::State)));
        }
        age += 1;
        done += i64::from(done > 0);
        if done > 12 || age > LONGEST_MEAL {
            one.set_next(Next::State(STAND));
        }
    }
}

/// On the feet again, and for a while nobody grabs it.
fn rise(one: &impl Actor, state: i64) {
    one.enter(state);
    one.set_ungrabbed(RISE_SAFE);
}

/// 0x1DDBA0, 0x1DDC60
async fn get_up(one: &impl Actor, slot: i64) {
    one.halt();
    one.play(if slot == 181 { 183 } else { 188 }, 0, 0.17);
    let mut turned = false;
    loop {
        frame().await;
        let old = one.part();
        one.advance();
        one.drift();
        one.keep_safe();
        if !turned {
            turned = old != one.part();
        } else if one.frame() >= 10 {
            one.halt();
            rise(one, RECOVER);
        } else if one.is_finished() {
            rise(one, STAND);
        }
    }
}

/// Who lies on the face, in slot 180, has its own motions.
fn lying(slot: i64, on_back: i64) -> i64 {
    on_back + if slot == 180 { 5 } else { 0 }
}

/// 0x1DE250, 0x1DDE30
async fn roll(one: &impl Actor, slot: i64, way: f64, safe: bool) {
    one.face();
    one.halt();
    one.play(slot, 0, 0.17);
    let [x, _, z] = one.ahead();
    one.set_speed([way * x, 0.0, way * z]);
    one.play(slot, 1, 0.17);
    one.set_still(true);
    let mut up = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if safe {
            one.keep_safe();
        }
        if one.is_finished() {
            if up {
                rise(one, STAND);
            } else {
                up = true;
                one.halt();
                one.play(slot, 2, 0.17);
            }
        }
    }
}

/// 0x1DE640, 0x1DE960: as far as the motion goes.
async fn roll_aside(one: &impl Actor, slot: i64) {
    one.face();
    one.halt();
    one.play(slot, 0, 0.17);
    one.play(slot, 1, 0.17);
    loop {
        frame().await;
        one.advance_by(ASIDE_FASTER);
        one.drift();
        one.keep_safe();
        if one.is_finished() {
            rise(one, STAND);
        }
    }
}

/// 0x1DED80, 0x1DF110: still, and then a push.
pub async fn guarded<A: Actor>(one: A, hit: Hit, angle: f64) {
    let one = &one;
    pushed(one, angle, GUARD_PUSHES[hit.push & 15]);
    let (mut still, mut crushed) = (GUARD_STUNS[hit.block & 15], hit.block == 2);
    let slot = if one.stance() == GROUND { 140 } else { 440 };
    one.play(slot + if crushed { 2 } else { 0 }, 0, 0.02);
    one.face();
    let mut walled = false;
    loop {
        frame().await;
        walled = walled || one.is_walled();
        one.advance();
        if still <= 0 {
            yield_to(one, hit, walled);
        } else {
            still -= 1;
        }
        if crushed && one.frame() >= 30 {
            crushed = false;
        }
        if length(&one.speed()) <= 0.001 && !crushed {
            let falls = !one.is_grounded() && one.stance() != HOVERING;
            one.set_next(Next::State(match falls {
                true if one.ki() > 0.0 => HOVER,
                true => FALL,
                false => STAND,
            }));
            one.set_after(RISE_SAFE);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_long_combo_lifts_less() {
        let less = [0, 5, 11, 14, 18, 20, 21, 65, 200].map(lifts_less);
        assert_eq!(less, [0.0, 5.0, 7.0, 10.0, 20.0, 30.0, 31.0, 75.0, 75.0]);
    }

    #[test]
    fn a_spin_slows_down_in_tenths() {
        let mut spin = 3.0;
        for _ in 0..13 {
            spin = rounded(spin - 0.1);
        }
        assert_eq!(spin, 1.7);
    }

    #[test]
    fn who_lies_on_the_face_gets_up_by_other_motions() {
        assert_eq!((lying(180, 184), lying(181, 184)), (189, 184));
    }

    #[test]
    fn batting_back_gets_cheaper() {
        assert_eq!([0, 2, 3, 30].map(keeping), [6.0, 4.0, 3.0, 3.0]);
    }
}
