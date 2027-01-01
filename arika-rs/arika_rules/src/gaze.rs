//! The head of a fighter turns to the opponent (0x1E6550).
//!
//! It turns the bone `HeadB`, which carries the face and the hair and which no
//! motion moves. How far it may go is measured from `HeadRoot`. Nothing here
//! moves the eyes.
use std::f64::consts::{PI, TAU};

use crate::space::{length, sub, total, Point};

pub type Turn = [f64; 4];

pub const STILL: Turn = [0.0, 0.0, 0.0, 1.0];
const FRAME: f64 = 1.0 / 60.0;

fn wrap(angle: f64) -> f64 {
    if angle >= 0.0 {
        (angle + PI) % TAU - PI
    } else {
        PI + (angle - PI) % TAU
    }
}

/// Up or down, and around, of a direction.
fn angles([x, y, z]: Point) -> (f64, f64) {
    (-y.atan2(length(&[x, z])), x.atan2(z))
}

fn turn(pitch: f64, yaw: f64) -> Turn {
    let (a, b) = (pitch / 2.0, yaw / 2.0);
    [
        a.sin() * b.cos(),
        a.cos() * b.sin(),
        -a.sin() * b.sin(),
        a.cos() * b.cos(),
    ]
}

/// Part of the way from one rotation to another.
fn between(one: Turn, mut two: Turn, part: f64) -> Turn {
    let mut same = total((0..4).map(|axis| one[axis] * two[axis]));
    if same < 0.0 {
        same = -same;
        two = two.map(|value| -value);
    }
    let (mut first, mut second) = (1.0 - part, part);
    if 1.0 - same > 0.001 {
        let angle = same.min(1.0).acos();
        first = (angle * first).sin() / angle.sin();
        second = (angle * second).sin() / angle.sin();
    }
    std::array::from_fn(|axis| one[axis] * first + two[axis] * second)
}

/// Where the head of one fighter is turned.
#[derive(Clone, Debug)]
pub struct Gaze {
    pub turn: Turn,
    /// In radians: most up, down, to the left and to the right.
    limits: [f64; 4],
    /// How much of the way to the opponent in a frame; 0 if not at all.
    pub rate: f64,
    lasts: f64,
    age: f64,
}

impl Gaze {
    pub fn new(limits: [f64; 4]) -> Self {
        Self {
            turn: STILL,
            limits,
            rate: 0.0,
            lasts: 0.0,
            age: 0.0,
        }
    }

    pub fn reset(&mut self) {
        *self = Self::new(self.limits);
    }

    /// 0x1E6440: at the other one from now on, so much of the way in a frame.
    pub fn looks(&mut self, rate: f64) {
        (self.rate, self.lasts) = (rate, 0.0);
    }

    /// 0x1E62E0: back to straight ahead.
    pub fn rests(&mut self, seconds: f64) {
        (self.rate, self.lasts, self.age) = (0.0, seconds, 0.0);
    }

    /// One frame. `root` and `neck` are where `HeadRoot` and what the head
    /// sits on look, and `place` is where the head is.
    pub fn step(&mut self, root: Point, neck: Point, place: Point, target: Point) {
        if self.lasts != 0.0 {
            // 0x1D6570
            self.age = self.lasts.min(self.age + FRAME);
            self.turn = between(self.turn, STILL, self.age / self.lasts);
            if self.age >= self.lasts {
                self.lasts = 0.0;
            }
        }
        if self.rate != 0.0 {
            let there = self.toward(root, neck, place, target);
            self.turn = between(self.turn, there, self.rate);
        }
    }

    /// 0x1D5C40
    fn toward(&self, root: Point, neck: Point, place: Point, target: Point) -> Turn {
        let [up, down, left, right] = self.limits;
        let (pitch, yaw) = angles(sub(target, place));
        let (over, around) = angles(root);
        let pitch = wrap(wrap(pitch - over).min(down).max(up) + over);
        let yaw = wrap(wrap(yaw - around).min(left).max(right) + around);
        let (over, around) = angles(neck);
        turn(wrap(pitch - over), wrap(yaw - around))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const AHEAD: Point = [0.0, 0.0, 1.0];
    const HERE: Point = [0.0, 10.0, 0.0];

    fn around(gaze: &Gaze) -> f64 {
        (2.0 * gaze.turn[1].atan2(gaze.turn[3])).to_degrees()
    }

    #[test]
    fn it_looks_at_the_other_as_far_as_it_can() {
        let mut gaze = Gaze::new([-1.0, 0.3, 1.0, -1.0]);
        gaze.looks(1.0);
        gaze.step(AHEAD, AHEAD, HERE, [10.0, 10.0, 10.0]);
        assert!((around(&gaze) - 45.0).abs() < 1e-4);
        gaze.step(AHEAD, AHEAD, HERE, [99.0, 10.0, -1.0]);
        assert!((around(&gaze) - 1.0_f64.to_degrees()).abs() < 1e-4);
    }

    #[test]
    fn it_goes_back_in_time() {
        let mut gaze = Gaze::new([-1.0, 0.3, 1.0, -1.0]);
        gaze.looks(1.0);
        gaze.step(AHEAD, AHEAD, HERE, [10.0, 10.0, 10.0]);
        gaze.rests(0.3);
        for _ in 0..18 {
            assert_ne!(gaze.turn, STILL);
            gaze.step(AHEAD, AHEAD, HERE, [10.0, 10.0, 10.0]);
        }
        assert!((around(&gaze)).abs() < 1e-4);
    }
}
