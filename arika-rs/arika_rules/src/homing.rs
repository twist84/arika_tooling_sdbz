//! The homing attack: guard with light or heavy.
//!
//! A short wind-up, then one flies at the opponent for up to two seconds and
//! strikes when close (0x1DFDC0). It costs 20 ki. Guard breaks it off, and
//! once it hit, the other kind may follow. Who guards it throws the attacker
//! off.
use std::f64::consts::PI;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use crate::actor::{Actor, Channel, Next, Sword};
use crate::buttons::GUARD;
use crate::gauges::KI_WAIT;
use crate::mover::{Mover, AIR, GROUND, HOVERING};
use crate::script::frame;
use crate::space::{distance, length, total, Point};
use crate::states;

pub const HOMES: i64 = 26;
pub const HOMES_HARD: i64 = 27;
pub const BREAKS_OFF: i64 = 28;
pub const THROWN_OFF: i64 = 61;
const STAND: i64 = 0;
const HOVER: i64 = 32;
const FALL: i64 = 35;
/// These shake it off: 0x47C120.
const DASHES: std::ops::Range<i64> = 18..26;
const KI: f64 = 20.0;
const SPEED: f64 = 3.0;
/// Light and heavy: how close it strikes, frames of the wind-up at least, and
/// the brake of the blow (0x4F8088 on).
pub const CLOSE: [f64; 2] = [20.0, 30.0];
pub const WIND_UP: [i64; 2] = [11, 3];
const BRAKES: [f64; 2] = [0.13, 0.1];
/// Off a guard: up by, how fast, and how long (0x49FBF0, 0x4F8100).
const BOUNCE_UP: [f64; 2] = [38.0, 45.0];
const BOUNCE: [f64; 2] = [1.65, 1.75];
const BOUNCE_FRAMES: [i64; 2] = [25, 30];
const BOUNCE_PULL: f64 = -0.105;
pub const NEAREST: f64 = 3.5; // 0x4F809C
pub const LEAP: f64 = 10.0; // 0x4F80A0
pub const LOST: f64 = 3.0; // 0x4F80A8
pub const SHAKEN_OFF: f64 = 60.0; // 0x4F80B4
/// Up or down from 25 degrees on it has other motions.
const STEEP: f64 = 0.4363323;
pub const LONGEST: i64 = 120;
const ON_WALLS: i64 = 4;
/// When broken off.
const BRAKE: f64 = 0.2143;
const OFF_FRAMES: i64 = 15;

/// 0x1CB7C0: where one points who is turned head over heels by `tumble`.
pub fn nose(angle: f64, tumble: f64) -> Point {
    let flat = tumble.cos();
    [flat * angle.sin(), -tumble.sin(), flat * angle.cos()]
}

/// How one goes after the opponent: a turn up or down, the speed and the drag.
type Steered = (f64, Option<(Point, Point)>);

/// What it goes for, and whether it still follows the opponent.
#[derive(Clone, Debug)]
struct Chase {
    goal: Point,
    follows: bool,
    /// The state of the opponent at the start.
    before: i64,
}

fn dot(one: Point, two: Point) -> f64 {
    total((0..3).map(|axis| one[axis] * two[axis]))
}

impl Chase {
    fn new(me: &Mover, (other, before): (Mover, i64)) -> Self {
        let mut goal = other.position;
        let follows = distance(goal, me.position) > NEAREST;
        if !follows {
            goal[1] = me.position[1];
        }
        Self {
            goal,
            follows,
            before,
        }
    }

    /// 0x1E1500: a dash gets away, if it was not one at the start.
    fn lose(&mut self, me: &Mover, (other, state): &(Mover, i64)) {
        let [x, _, z] = me.to(other.position);
        let is_close = x * x + z * z < SHAKEN_OFF * SHAKEN_OFF;
        if is_close && !DASHES.contains(&self.before) && DASHES.contains(state) {
            self.follows = false;
        }
    }

    /// 0x1E0CA0
    fn is_close(&self, me: &Mover, radius: f64) -> bool {
        distance(self.goal, me.position) < radius
    }

    /// 0x1E0D50: the goal goes after the opponent, 10 a frame. Nothing if it
    /// does not follow any more.
    fn steer(&mut self, me: &Mover, other: &Mover) -> Option<Steered> {
        if !self.follows {
            return None;
        }
        let tumble = me.above(other.last);
        let mut leap: Point = std::array::from_fn(|axis| other.position[axis] - self.goal[axis]);
        let far = length(&[leap[0], leap[2]]);
        if far >= LEAP {
            (leap[0], leap[2]) = (leap[0] / far * LEAP, leap[2] / far * LEAP);
        }
        leap[1] = leap[1].clamp(-LEAP, LEAP);
        let goal: Point = std::array::from_fn(|axis| self.goal[axis] + leap[axis]);
        let way = me.to(goal);
        let far = length(&way);
        let is_past = dot(me.speed, way) < 0.0;
        if is_past || dot(me.speed, nose(me.angle, tumble)) < 0.0 || far <= LOST {
            self.follows = false;
            return Some((tumble, None));
        }
        self.goal = goal;
        let (fast, drag) = (length(&me.speed), length(&me.drag));
        let moves = (
            way.map(|part| part / far * fast),
            way.map(|part| -part / far * drag),
        );
        Some((tumble, Some(moves)))
    }
}

fn steer(one: &impl Actor, chase: &mut Chase) {
    if let Some((tumble, moves)) = chase.steer(&one.mover(), &one.opponent().0) {
        one.set_tumble(tumble);
        if let Some((speed, drag)) = moves {
            one.set_speed(speed);
            one.set_drag(drag);
        }
    }
}

/// How far an attack is, for the buttons to ask.
#[derive(Default)]
struct Course {
    /// It winds up, flies, begins to strike, and strikes.
    phase: i64,
    /// Until it cannot be broken off any more.
    waits: i64,
    /// Guard was pressed during the wind-up.
    stops: bool,
}

fn held<T>(shared: &Mutex<T>) -> MutexGuard<'_, T> {
    shared.lock().unwrap_or_else(PoisonError::into_inner)
}

/// What the buttons make of it.
fn asks(one: &impl Actor, course: &mut Course, heavy: bool) -> Option<Next> {
    if course.phase >= 2 && one.has_landed() {
        one.set_careful(false);
        let other = if heavy { HOMES } else { HOMES_HARD };
        if states::homes(one, other) {
            return Some(Next::State(other));
        }
    }
    if one.pressed(GUARD) != 0 {
        if course.phase == 0 {
            course.stops = true;
        } else if course.phase == 1 || course.waits > 0 {
            return Some(Next::State(BREAKS_OFF));
        }
    }
    None
}

fn brake(one: &impl Actor, by: f64) {
    let speed = one.speed();
    let fast = match length(&speed) {
        0.0 => 1.0,
        fast => fast,
    };
    one.set_drag(speed.map(|part| -part / fast * by));
}

/// 0x1E1640
fn strike(one: &impl Actor, slot: i64, heavy: bool) {
    one.set_trails(false);
    one.play(slot, 0, 0.02);
    if heavy && one.number() == 1 {
        one.sound(15, Channel::Voice);
    }
    brake(one, BRAKES[usize::from(heavy)]);
}

/// 0x1E0550, 0x1DFDC0, 0x1E0330
pub async fn home<A: Actor>(one: A, heavy: bool) {
    let which = usize::from(heavy);
    let mut chase = Chase::new(&one.mover(), one.opponent());
    let (me, (other, _)) = (one.mover(), one.opponent());
    let pitch = me.above(other.last);
    one.set_angle(me.bearing(other.last));
    if chase.follows {
        one.set_tumble(pitch);
    }
    let base = match one.stance() {
        HOVERING => 400,
        AIR => 700,
        _ => 100,
    };
    let steep = if pitch < -STEEP {
        20
    } else if pitch <= STEEP {
        21
    } else {
        22
    };
    let (slot, blow) = (base + steep, base + if heavy { 123 } else { 122 });
    one.play(slot, 0, 0.17);
    one.halt();
    one.set_speed(nose(one.angle(), one.tumble()).map(|part| SPEED * part));
    one.pay(KI, KI_WAIT);
    one.lock();
    one.forget_landing(); // also after a throw
    one.set_careful(true); // 0x1E1230
    one.set_trails(true);
    if heavy {
        one.sword(Sword::Drawn, 0); // 0x2E80C0, 0x2E8130
    }
    let course = Arc::new(Mutex::new(Course::default()));
    let asked = course.clone();
    one.on_choose(Box::new(move |one| asks(one, &mut held(&asked), heavy)));
    // With light as soon as the light one hit: a leap with a kick (0x32AC90).
    let mut leaps = match (one.number(), heavy) {
        (24, false) => Some(49),
        (25, false) => Some(44),
        _ => None,
    };
    let (mut frames, mut walls, mut silent) = (0, 0, true);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if let Some(kind) = leaps.filter(|_| one.has_landed()) {
            // While both stand still, and in the first frame after that.
            if one.count(0) != 0 && one.goes_on_with(kind) {
                continue;
            }
            leaps = None;
        }
        chase.lose(&one.mover(), &one.opponent());
        if silent {
            silent = false;
            one.sound(8, Channel::Common);
        }
        let phase = held(&course).phase;
        if phase == 0 {
            steer(&one, &mut chase);
            frames += 1;
            let arrives = !chase.follows || chase.is_close(&one.mover(), CLOSE[which]);
            if frames > WIND_UP[which] && arrives {
                if held(&course).stops {
                    one.enter(BREAKS_OFF);
                    continue;
                }
                strike(&one, blow, heavy);
                held(&course).phase = 2;
                frames = 0;
            }
            if one.is_finished() {
                if held(&course).stops {
                    one.enter(BREAKS_OFF);
                    continue;
                }
                held(&course).phase = 1;
                frames = 0;
                one.play(slot, 1, 0.17);
            }
        } else if phase == 1 {
            steer(&one, &mut chase);
            if chase.is_close(&one.mover(), CLOSE[which]) {
                strike(&one, blow, heavy);
                held(&course).phase = 2;
            }
            walls = if one.is_walled() { walls + 1 } else { 0 };
            frames += 1;
            if walls > ON_WALLS || frames > LONGEST {
                one.enter(BREAKS_OFF);
            }
        } else {
            let hit = one.next_hit();
            {
                let mut course = held(&course);
                if phase == 2 {
                    course.phase = 3;
                    if let Some(first) = hit.filter(|_| !heavy) {
                        course.waits = first - 1;
                    }
                }
                course.waits -= 1;
            }
            if heavy {
                one.sword(Sword::Glows, 4);
                one.sword(Sword::Fades, 18);
                one.sword(Sword::Sheathed, 33);
            }
            if hit.is_some_and(|first| one.frame() < first) {
                steer(&one, &mut chase);
            }
            if one.is_finished() || one.frame() >= one.ends(2 + which) {
                one.come_to_rest();
            }
        }
    }
}

/// 0x1E3190, 0x1E3270
pub async fn break_off<A: Actor>(one: A) {
    brake(&one, BRAKE);
    one.set_pull([0.0; 3]);
    one.play(121, 2, 0.17);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if one.frame() >= OFF_FRAMES {
            one.come_to_rest();
        }
    }
}

/// 0x1EBC60, 0x1EBE20: back and up, off a guard.
pub async fn thrown_off<A: Actor>(one: A, heavy: bool) {
    let which = usize::from(heavy);
    let (angle, up) = (one.angle() + PI, BOUNCE_UP[which].to_radians());
    let flat = BOUNCE[which] * up.cos();
    one.halt();
    one.set_speed([
        flat * angle.sin(),
        BOUNCE[which] * up.sin(),
        flat * angle.cos(),
    ]);
    one.set_pull([0.0, BOUNCE_PULL, 0.0]);
    one.play(737, 0, 1.0 / 12.0);
    one.set_careful(true);
    one.set_stance(AIR);
    let mut frames = BOUNCE_FRAMES[which];
    loop {
        frame().await;
        one.advance();
        one.drift();
        frames -= 1;
        if one.is_grounded() {
            one.set_stance(GROUND);
            one.enter(STAND);
            one.sound(12, Channel::Common);
        } else if frames <= 0 {
            one.enter(if one.holds(GUARD) { HOVER } else { FALL });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mover::tests::mover;

    #[test]
    fn a_dash_shakes_it_off() {
        let (me, other) = (mover(-20.0, 0.0), mover(20.0, 0.0));
        let mut chase = Chase::new(&me, (other.clone(), 0));
        chase.lose(&me, &(other.clone(), 0));
        assert!(chase.follows);
        let mut from_a_dash = Chase::new(&me, (other.clone(), 18));
        chase.lose(&me, &(other.clone(), 18));
        from_a_dash.lose(&me, &(other, 18));
        assert!(!chase.follows && from_a_dash.follows);
    }

    #[test]
    fn the_goal_moves_ten_a_frame() {
        let (mut me, mut other) = (mover(-30.0, 0.0), mover(30.0, 0.0));
        (me.angle, me.speed) = (PI / 2.0, [SPEED, 0.0, 0.0]);
        let mut chase = Chase::new(&me, (other.clone(), 0));
        other.position = [30.0, 46.0, 30.0];
        let (_, moves) = chase.steer(&me, &other).unwrap();
        assert_eq!(chase.goal, [30.0, 16.0, 10.0]);
        assert!((length(&moves.unwrap().0) - SPEED).abs() < 1e-12);
    }

    #[test]
    fn it_does_not_follow_who_is_past() {
        let (mut me, other) = (mover(-30.0, 0.0), mover(30.0, 0.0));
        (me.angle, me.speed) = (-PI / 2.0, [-SPEED, 0.0, 0.0]);
        let mut chase = Chase::new(&me, (other.clone(), 0));
        assert_eq!(chase.steer(&me, &other).unwrap().1, None);
        assert!(!chase.follows && chase.steer(&me, &other).is_none());
    }
}
