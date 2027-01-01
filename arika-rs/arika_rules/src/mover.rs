//! Where a fighter is, where it goes, and what stops it.
use std::f64::consts::{PI, TAU};

use crate::space::{length, Point};

/// How a fighter stands: on the ground, in the air, hovering or lying.
pub const GROUND: i64 = 0;
pub const AIR: i64 = 1;
pub const HOVERING: i64 = 2;
pub const LYING: i64 = 3;

/// How far opponents may be apart, and how high one gets.
pub const FAR: f64 = 100.0;
const CEILING: f64 = 250.0;
/// How close to the floor one comes down to it: while walking, and in flight.
const CATCH: f64 = 3.5;
const CATCH_FALL: f64 = 0.1;
/// A ball looks for the floor; there is nothing below the lowest.
pub const BALL: f64 = 1.5;
const LOWEST: f64 = -10.0;
/// An opponent is behind one from there on, unless it is near: 100 degrees.
const BEHIND: f64 = 1.745329;
const TURN_NEAR: f64 = 5.0;
/// How one turns while it goes around somebody: 8 degrees.
const CIRCLE_TURN: f64 = 0.1396263;
/// Of a wall: it may lift or lower one.
pub const LIFTS: i64 = 0x80;
/// What those who lie there add to their thickness.
const LIES: f64 = 1.5;

/// The measures of a fighter.
#[derive(Clone, Copy, Debug)]
pub struct Build {
    pub size: f64,
    pub thick: f64,
    pub tall: f64,
}

/// A fighter as something that moves.
#[derive(Clone, Debug, Default)]
pub struct Mover {
    /// The middle of its body, and where that was in the last frame.
    pub position: Point,
    pub last: Point,
    /// A frame adds the speed to the place; drag and pull to the speed. What
    /// is dragged stops, what is pulled turns around.
    pub speed: Point,
    pub drag: Point,
    pub pull: Point,
    pub angle: f64,
    pub last_angle: f64,
    /// Where the bone `Trans` of its motion is ahead.
    pub heading: f64,
    pub stance: i64,
    pub grounded: bool,
    /// It leaves the floor, and does not look for one (flag 0x20).
    pub rising: bool,
    /// It comes down only to what is close (flag 8).
    pub careful: bool,
    /// Its motion does not move it (flag 4).
    pub still: bool,
    /// How far it may be from the opponent, and whether that stopped it.
    pub tether: f64,
    pub farthest: bool,
    /// For how many frames nobody pushes it away.
    pub unpushed: i64,
}

pub fn wrap(angle: f64) -> f64 {
    (angle + PI).rem_euclid(TAU) - PI
}

/// Where the middle of a ball rests on a level floor at 0.
pub fn flat_floor(start: Point, end: Point) -> Option<Point> {
    if start[1] < 0.0 || end[1] > BALL {
        return None;
    }
    if end[1] >= 0.0 {
        return Some([end[0], BALL, end[2]]);
    }
    let part = start[1] / (start[1] - end[1]);
    Some([
        start[0] + (end[0] - start[0]) * part,
        BALL,
        start[2] + (end[2] - start[2]) * part,
    ])
}

fn between(from: Point, to: Point) -> Point {
    std::array::from_fn(|axis| to[axis] - from[axis])
}

impl Mover {
    /// The way to where somebody is now.
    pub fn to(&self, other: Point) -> Point {
        between(self.position, other)
    }

    pub fn ahead(&self) -> Point {
        [self.angle.sin(), 0.0, self.angle.cos()]
    }

    /// 0x301CC0: turn to the opponent at once.
    pub fn face(&mut self, other: Point) {
        let [x, _, z] = self.to(other);
        self.angle = x.atan2(z);
    }

    /// 0x302750: the angle to where the opponent was a frame ago.
    pub fn bearing(&self, other_last: Point) -> f64 {
        let [x, _, z] = between(self.last, other_last);
        x.atan2(z)
    }

    /// 0x302750: how steep it was up to the opponent, down is more.
    pub fn above(&self, other_last: Point) -> f64 {
        let [x, y, z] = between(self.last, other_last);
        -y.atan2(length(&[x, z]))
    }

    /// 0x1E37B0: has one turned one's back to the opponent?
    pub fn is_behind(&self, other: &Self) -> bool {
        let [x, _, z] = self.to(other.position);
        length(&[x, z]) >= TURN_NEAR && wrap(self.bearing(other.last) - self.angle).abs() >= BEHIND
    }

    /// How far the opponent is from ahead, by the last frame.
    pub fn aside(&self, other: Point) -> f64 {
        let [x, _, z] = between(self.last, other);
        wrap(x.atan2(z) - self.last_angle)
    }

    /// 0x302670: to where the opponent was a frame ago.
    ///
    /// With a widest angle (0x2EA480) an opponent further aside, above or
    /// below gets a blow straight ahead, up or down by that angle.
    pub fn toward(&self, other: &Self, widest: Option<f64>) -> Point {
        if let Some(widest) = widest {
            let [x, y, z] = self.to(other.position);
            let (s, c) = (self.last_angle.sin(), self.last_angle.cos());
            let ahead = x * s + z * c;
            let most = y.atan2(ahead).abs().max((x * c - z * s).atan2(ahead).abs());
            if most > widest {
                let rise = if y == 0.0 { 0.0 } else { widest.copysign(y) };
                return [s * rise.cos(), rise.sin(), c * rise.cos()];
            }
        }
        let way = between(self.last, other.last);
        let far = match length(&way) {
            0.0 => 1.0,
            far => far,
        };
        way.map(|part| part / far)
    }

    pub fn turn_by(&mut self, angle: f64) {
        self.angle = wrap(self.angle + angle);
    }

    /// 0x1D14B0: toward the opponent, unless it is at one's back.
    pub fn turn(&mut self, other_last: Point, most: f64) {
        let turn = wrap(self.bearing(other_last) - self.angle);
        if turn.abs() < PI / 2.0 {
            self.turn_by(turn.min(most).max(-most));
        }
        self.heading = self.angle;
    }

    /// 0x1D1370: turn as the bone `Trans` did; some throws ask for it.
    pub fn spin(&mut self, [x, y, z, w]: [f64; 4]) {
        let sine: f64 = 2.0 * (w * y - x * z);
        self.turn_by(sine.clamp(-1.0, 1.0).asin());
    }

    pub fn halt(&mut self) {
        (self.speed, self.pull, self.drag) = ([0.0; 3], [0.0; 3], [0.0; 3]);
    }

    /// Ahead of where the last frame left it.
    pub fn jump_ahead(&mut self, far: f64) {
        let [x, y, z] = self.last;
        self.position = [
            x + far * self.last_angle.sin(),
            y,
            z + far * self.last_angle.cos(),
        ];
    }

    /// Move by what the bone `Trans` did, turned like the fighter.
    pub fn follow_motion(&mut self, moved: Point, size: f64, part: f64, angle: f64) {
        let [x, y, z] = moved.map(|value| value * part * size);
        let (s, c) = (angle.sin(), angle.cos());
        self.position[0] += x * c + z * s;
        self.position[1] += y;
        self.position[2] += z * c - x * s;
    }

    /// 0x1CB6E0: move, pull, and stay near the opponent.
    pub fn drift(&mut self, moved: Point, size: f64, other: Option<Point>) {
        for axis in 0..3 {
            self.position[axis] += self.speed[axis];
            self.speed[axis] += self.drag[axis];
            if self.speed[axis] * self.drag[axis] > 0.0 {
                (self.speed[axis], self.drag[axis]) = (0.0, 0.0);
            }
            self.speed[axis] += self.pull[axis];
        }
        if !self.still {
            self.follow_motion(moved, size, 1.0, self.heading); // 0x1D0FA0
        }
        self.position[1] = self.position[1].min(CEILING);
        let Some(other) = other else {
            return;
        };
        let [x, _, z] = self.to(other);
        let far = length(&[x, z]);
        if far > self.tether {
            self.farthest = true;
            self.position[0] += x / far * (far - self.tether);
            self.position[2] += z / far * (far - self.tether);
        }
    }

    /// 0x1DC8E0: one step around a middle; `step` is the angle of it.
    pub fn circle(&mut self, [x, z]: [f64; 2], step: f64, other_last: Option<Point>) {
        if let Some(other) = other_last {
            let turn = wrap(self.bearing(other) - self.angle);
            self.turn_by(turn.clamp(-CIRCLE_TURN, CIRCLE_TURN));
        }
        let (x, z) = (self.position[0] - x, self.position[2] - z);
        let (s, c) = (step.sin(), step.cos());
        self.speed = [x * c + z * s - x, 0.0, z * c - x * s - z];
    }

    /// How close a floor has to be to come down to it.
    pub fn reach(&self) -> f64 {
        if self.careful || self.stance == HOVERING {
            CATCH_FALL
        } else {
            CATCH
        }
    }

    /// 0x2FFE90: a ball goes from where one was to below one's feet.
    pub fn looks_down(&self, height: f64) -> (Point, Point) {
        let ([x, y, z], reach) = (self.position, self.reach());
        let tall = height.max(reach);
        let further = 1.0 + reach / (2.0 * tall);
        let start = [self.last[0], self.last[1] + tall - 0.5, self.last[2]];
        let end = [
            start[0] + (x - start[0]) * further,
            y - tall - reach,
            start[2] + (z - start[2]) * further,
        ];
        (start, end)
    }

    /// Where the middle of the body is on the floor that the ball found, if
    /// that is close enough.
    pub fn stands_on(&self, mut stop: Point, height: f64) -> Option<Point> {
        stop[1] += height - BALL;
        (self.position[1] - stop[1] <= self.reach()).then_some(stop)
    }

    /// Without a floor nothing falls below the lowest.
    pub fn lowest(&self) -> Option<Point> {
        let [x, y, z] = self.position;
        (y < LOWEST).then_some([x, LOWEST, z])
    }

    /// Whether it went anywhere since the last frame.
    pub fn has_moved(&self) -> bool {
        (0..3).any(|axis| (self.position[axis] - self.last[axis]).abs() > 1e-5)
    }

    /// 0x1D0E60: a wall stops one there; some also lift or lower one.
    pub fn stops_at(&mut self, stop: Point, flags: i64, wide: f64) {
        let mut y = self.position[1];
        let fell = y - self.last[1];
        if fell.abs() > 1e-5 || flags & LIFTS != 0 {
            y = stop[1] + (y - stop[1]).abs().min(wide / 2.0).copysign(fell);
        }
        self.position = [stop[0], y, stop[2]];
    }
}

/// How far two go out of each other, as ways of the first and the second:
/// 0x2AC440. None if they do not overlap.
pub fn push_apart(movers: [&Mover; 2], builds: [Build; 2]) -> Option<[[f64; 2]; 2]> {
    let [one, two] = movers;
    if one.unpushed != 0 || two.unpushed != 0 {
        return None;
    }
    let gap = between(one.position, two.position);
    if gap[1].abs() > builds[0].tall + builds[1].tall {
        return None;
    }
    let apart = length(&[gap[0], gap[2]]);
    let lies = movers.map(|one| one.stance == LYING);
    let wide = |index: usize| builds[index].thick * if lies[index] { LIES } else { 1.0 };
    let mut overlap = wide(0) + wide(1) - apart;
    if overlap <= 0.0 || apart == 0.0 {
        return None;
    }
    if lies[0] || lies[1] {
        // 0x2AC650
        let high = movers.iter().filter(|one| one.stance == AIR).count();
        let (slack, part) = (0.6 * builds[0].thick, 0.75 * 1.05_f64.powi(high as i32));
        overlap = if overlap * (1.0 - part) < slack {
            overlap * part
        } else {
            overlap - slack
        };
    }
    Some([-0.5, 0.5].map(|way| {
        [
            gap[0] / apart * overlap * way,
            gap[2] / apart * overlap * way,
        ]
    }))
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    pub fn mover(x: f64, z: f64) -> Mover {
        Mover {
            position: [x, 6.0, z],
            last: [x, 6.0, z],
            speed: [0.0; 3],
            drag: [0.0; 3],
            pull: [0.0; 3],
            angle: 0.0,
            last_angle: 0.0,
            heading: 0.0,
            stance: GROUND,
            grounded: true,
            rising: false,
            careful: false,
            still: false,
            tether: FAR,
            farthest: false,
            unpushed: 0,
        }
    }

    const BUILD: Build = Build {
        size: 1.0,
        thick: 4.0,
        tall: 6.0,
    };

    #[test]
    fn angles_stay_within_half_a_turn() {
        assert!((wrap(3.0 * PI / 2.0) + PI / 2.0).abs() < 1e-12);
        assert!((wrap(-3.0 * PI / 2.0) - PI / 2.0).abs() < 1e-12);
        assert_eq!(wrap(0.0), 0.0);
    }

    #[test]
    fn what_is_dragged_stops_and_what_is_pulled_falls() {
        let mut one = mover(0.0, 0.0);
        (one.speed, one.drag) = ([1.0, 2.0, 0.0], [-0.6, 0.0, 0.0]);
        one.pull = [0.0, -1.5, 0.0];
        one.drift([0.0; 3], 1.0, None);
        assert_eq!(one.position, [1.0, 8.0, 0.0]);
        assert_eq!(one.speed, [0.4, 0.5, 0.0]);
        one.drift([0.0; 3], 1.0, None);
        assert_eq!((one.speed, one.drag[0]), ([0.0, -1.0, 0.0], 0.0));
    }

    #[test]
    fn opponents_do_not_get_too_far_apart() {
        let mut one = mover(-60.0, 0.0);
        one.drift([0.0; 3], 1.0, Some([60.0, 6.0, 0.0]));
        assert!(one.farthest);
        assert_eq!(one.position[0], -40.0);
    }

    #[test]
    fn a_motion_moves_it_where_it_heads() {
        let mut one = mover(0.0, 0.0);
        one.heading = PI / 2.0;
        one.drift([0.0, 0.0, 2.0], 1.5, None);
        assert!((one.position[0] - 3.0).abs() < 1e-12);
        one.still = true;
        one.drift([0.0, 0.0, 2.0], 1.5, None);
        assert!((one.position[0] - 3.0).abs() < 1e-12);
    }

    #[test]
    fn one_comes_down_to_the_floor() {
        let mut one = mover(0.0, 0.0);
        one.position[1] = 8.0;
        let spot = |one: &Mover| {
            let (start, end) = one.looks_down(6.0);
            one.stands_on(flat_floor(start, end)?, 6.0)
        };
        assert_eq!(spot(&one), Some([0.0, 6.0, 0.0]));
        one.careful = true;
        assert_eq!(spot(&one), None);
        assert_eq!(one.lowest(), None);
        one.position[1] = -20.0;
        assert_eq!(one.lowest(), Some([0.0, LOWEST, 0.0]));
    }

    #[test]
    fn who_overlap_go_half_of_it_each() {
        let (one, mut two) = (mover(0.0, 0.0), mover(6.0, 0.0));
        let ways = |one: &Mover, two: &Mover| push_apart([one, two], [BUILD; 2]);
        assert_eq!(ways(&one, &two), Some([[-1.0, 0.0], [1.0, 0.0]]));
        two.stance = LYING;
        let [[left, _], [right, _]] = ways(&one, &two).unwrap();
        assert!(left == -right && (right - 4.0 * 0.75 / 2.0).abs() < 1e-12);
        two.unpushed = 1;
        assert_eq!(ways(&one, &two), None);
        (two.unpushed, two.position[0]) = (0, 20.0);
        assert_eq!(ways(&one, &two), None);
    }

    #[test]
    fn a_blow_goes_to_the_opponent_or_straight_ahead() {
        let (one, two) = (mover(0.0, 0.0), mover(0.0, 10.0));
        assert_eq!(one.toward(&two, None), [0.0, 0.0, 1.0]);
        let (behind, wide) = (mover(10.0, 0.0), Some(0.5));
        assert_eq!(one.toward(&two, wide), [0.0, 0.0, 1.0]);
        assert_eq!(one.toward(&behind, wide), [0.0, 0.0, 1.0]);
        assert_eq!(one.toward(&behind, None), [1.0, 0.0, 0.0]);
        assert!(!one.is_behind(&two));
        assert!(one.is_behind(&mover(0.0, -10.0)));
    }
}
