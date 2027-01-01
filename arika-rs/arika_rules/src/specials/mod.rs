//! Special moves: a command, and then a script of its own (state 54).
use std::f64::consts::{PI, TAU};
use std::sync::{Mutex, MutexGuard, PoisonError};

use crate::actor::{Actor, Channel};
use crate::buttons::{DOWN, HEAVY, LIGHT, UP};
use crate::mover::GROUND;

mod energy;
mod grabs;
mod held;
mod shooting;
mod spins;
mod struck;
mod tricks;

/// A turn to the opponent in a frame: half a degree.
const AIM: f64 = 0.5 * DEGREE;
/// As exact as `to_radians` has it.
const DEGREE: f64 = PI / 180.0;
const STEEPEST: f64 = PI / 4.0;
/// How much steeper one flies in a frame, and how much it levels out.
const STEEPER: f64 = 9.0 * DEGREE;
const LEVELS: f64 = 6.0 * DEGREE;
/// Of the super gauge.
const FOR_SUPERS: i64 = 80;

/// What shots start at: bones, by their number.
const AT_FEET: i64 = 4;
const MIDDLE: i64 = 5;
const HEAD: i64 = 7;
const CHEST: i64 = 8;
const LEFT_ARM: i64 = 11;
const LEFT_HAND: i64 = 12;
const RIGHT_ARM: i64 = 14;
const RIGHT_HAND: i64 = 15;
/// How long a record of a shot is.
const RECORD: i64 = 72;
/// Whether the move of that number is here.
pub fn has(kind: i64) -> bool {
    struck::has(kind)
        || shooting::has(kind)
        || held::has(kind)
        || energy::has(kind)
        || tricks::has(kind)
        || grabs::has(kind)
        || spins::has(kind)
}

/// Play a move; those without a script stand there.
pub async fn special<A: Actor>(one: A, kind: i64, heavy: bool) {
    if shooting::has(kind) {
        shooting::play(&one, kind, heavy).await;
    } else if held::has(kind) {
        held::play(&one, kind, heavy).await;
    } else if energy::has(kind) {
        energy::play(&one, kind, heavy).await;
    } else if tricks::has(kind) {
        tricks::play(&one, kind, heavy).await;
    } else if grabs::has(kind) {
        grabs::play(&one, kind, heavy).await;
    } else if spins::has(kind) {
        spins::play(&one, kind, heavy).await;
    } else {
        struck::play(&one, kind, heavy).await;
    }
}

/// What a move shares with what happens when it hits.
fn shared<T>(state: &Mutex<T>) -> MutexGuard<'_, T> {
    state.lock().unwrap_or_else(PoisonError::into_inner)
}

/// What a move adds to the slots on the ground, or in the air.
fn slot_of(one: &impl Actor, kind: i64) -> i64 {
    kind + if one.is_grounded() { 237 } else { 537 }
}

/// Which of four by stance and strength.
fn by_stance(one: &impl Actor, heavy: bool) -> usize {
    usize::from(heavy) + if one.stance() == GROUND { 0 } else { 2 }
}

/// Up and down turn who fires.
fn turns(one: &impl Actor, angle: f64) {
    let held = one.held_from_far();
    if held & (UP | DOWN) != 0 {
        let side = if held & UP != 0 { 1.0 } else { -1.0 };
        one.set_angle(remainder(one.angle() + angle * side));
    }
}

/// What all supers do at first.
fn begins_super(one: &impl Actor) {
    one.stop_time("Head");
    one.spend(FOR_SUPERS);
}

/// 0x300E40, 0x300FD0: that way, slower by so much each frame.
fn along(one: &impl Actor, pitch: f64, speed: f64, brake: f64) {
    let (flat, angle) = (pitch.cos(), one.angle());
    let way = [flat * angle.sin(), -pitch.sin(), flat * angle.cos()];
    one.set_speed(way.map(|part| speed * part));
    one.set_drag(way.map(|part| -brake * part));
}

fn set_rise(one: &impl Actor, up: f64) {
    let [x, _, z] = one.speed();
    one.set_speed([x, up, z]);
}

/// An angle within half a turn to both sides, as `math.remainder` has it.
pub(crate) fn remainder(angle: f64) -> f64 {
    let rest = angle.abs() % TAU;
    let other = TAU - rest;
    let out = if rest < other {
        rest
    } else if rest > other {
        -other
    } else {
        rest - 2.0 * (0.5 * (angle.abs() - rest) % TAU)
    };
    1.0_f64.copysign(angle) * out
}

/// 0x2099A0: an angle nearer to another one, but never too steep.
fn nears(angle: f64, goal: f64, step: f64) -> f64 {
    let angle = if angle < goal {
        goal.min(angle + step)
    } else {
        goal.max(angle - step)
    };
    angle.clamp(-STEEPEST, STEEPEST)
}

/// Less of an angle, whichever way it goes.
fn level(one: &impl Actor, step: f64) -> f64 {
    let angle = one.tumble();
    let left = angle.abs() - step;
    one.set_tumble(left.max(0.0).copysign(angle));
    left
}

/// Did one press on? The computer always does.
fn goes_on(one: &impl Actor) -> bool {
    one.count(0) != 0 || one.is_computer()
}

/// 0x30CFC0, 0x30D020: a sound two frames before each hit.
struct Whistle {
    firsts: std::collections::VecDeque<i64>,
    number: i64,
}

impl Whistle {
    fn new(one: &impl Actor) -> Self {
        Self::of(one, 14)
    }

    fn of(one: &impl Actor, number: i64) -> Self {
        Self {
            firsts: one.hits().iter().map(|hit| hit.first - 2).collect(),
            number,
        }
    }

    fn step(&mut self, one: &impl Actor) {
        if self.firsts.front().is_some_and(|&at| one.frame() >= at) {
            self.firsts.pop_front();
            one.sound(self.number, Channel::Common);
        }
    }
}

/// 0x2D3860: light and heavy as often as one likes, also when time stops.
struct Mash {
    taken: usize,
}

impl Mash {
    fn new(one: &impl Actor) -> Self {
        one.expect(&[&[BLOWS; 255]], &[]);
        Self { taken: 0 }
    }

    /// One of them, if there is any left.
    fn takes(&mut self, one: &impl Actor) -> bool {
        let is_left = self.taken < one.count(0);
        self.taken += usize::from(is_left);
        is_left
    }
}

/// Both of the buttons that strike.
const BLOWS: u32 = LIGHT | HEAVY;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_angle_is_within_half_a_turn() {
        assert_eq!(remainder(0.5), 0.5);
        assert!((remainder(4.0) - (4.0 - TAU)).abs() < 1e-15);
        assert!((remainder(-4.0) - (TAU - 4.0)).abs() < 1e-15);
        assert_eq!(remainder(TAU), 0.0);
        assert_eq!(remainder(PI), PI);
    }

    #[test]
    fn an_angle_gets_nearer_by_steps() {
        assert_eq!(nears(0.0, 1.0, 0.25), 0.25);
        assert_eq!(nears(0.0, -0.125, 0.25), -0.125);
        assert_eq!(nears(0.75, 2.0, 0.5), STEEPEST);
    }
}
