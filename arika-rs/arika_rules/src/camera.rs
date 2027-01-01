//! The camera of a match, which keeps both fighters in the picture.
//!
//! It looks from the side, further away the further they are apart, and goes
//! around them only once they have turned by more than 30 degrees (0x2B2EC0,
//! 0x2B4620). In a rumble it turns with two of them, and goes back until all
//! are seen.
use std::f64::consts::FRAC_PI_2;

use crate::mover::wrap;
use crate::space::{dot, length, sub, sum, Point};

/// Below and above the middle of a body.
const FEET: f64 = 5.8;
const HEAD: f64 = 8.0;
const PITCH: f64 = 0.2399828;
const VIEW: f64 = 30.0;
/// The picture, and what stays free of it.
const TALL: f64 = 448.0;
const MARGIN: f64 = 124.0;
/// So close to each other neither is further to the left.
const TIE: f64 = 0.01;
const AWAY: f64 = 30000.0;
/// Of the picture, for all to be in, and how far it goes back for that.
const EDGE: f64 = 0.8;
const WIDEST: f64 = 200.0;

/// What the camera sees of a fighter.
#[derive(Clone, Copy, Debug)]
pub struct Seen {
    pub position: Point,
    /// How high it stood last.
    pub standing: f64,
    /// A move keeps the camera where it is.
    pub keeps_view: bool,
}

/// Where a camera is, where it looks, how it leans in degrees, and how wide
/// its picture is.
pub type View = (Point, Point, f64, f64);

/// Where it wants to be: what it looks at, how it is turned, how wide and how
/// far away it is.
#[derive(Clone, Copy, Debug)]
struct Goal {
    target: Point,
    pitch: f64,
    yaw: f64,
    roll: f64,
    view: f64,
    distance: f64,
}

#[derive(Clone, Debug)]
pub struct Camera {
    /// The second of the two is the left one in the picture.
    pub swapped: bool,
    /// From the left one to the right one, over the ground.
    pub way: Point,
    swing: f64,
    pub pitch: f64,
    pub yaw: f64,
    roll: f64,
    view: f64,
    pub target: Point,
    pub distance: f64,
    eye: Point,
    /// A point far to the left.
    far: Point,
    angle: f64,
    goal: Goal,
}

/// 0x2B04E0: a share of the way, but never more than `most`.
pub fn approach(value: f64, target: f64, share: f64, most: f64) -> f64 {
    let gap = target - value;
    if gap.abs() <= 1e-6 {
        return target;
    }
    value + (gap / share).clamp(-most, most)
}

/// 0x2B05B0: the same on the shorter way around.
pub fn turn(angle: f64, target: f64, share: f64, most: f64) -> f64 {
    let gap = wrap(target - angle);
    if gap.abs() < 1.745329e-4 {
        return target;
    }
    wrap(angle + (gap / share).clamp(-most, most))
}

fn flat([x, _, z]: Point) -> f64 {
    length(&[x, z])
}

fn norm(way: Point) -> f64 {
    dot(way, way).sqrt()
}

fn cross(a: Point, b: Point) -> Point {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn middle(a: Point, b: Point) -> Point {
    sum(a, b).map(|part| part / 2.0)
}

/// 0x1C42A0: how far down the picture a point is.
pub fn row((eye, target, roll, view): View, point: Point) -> f64 {
    let back = sub(eye, target);
    let far = norm(back);
    let back = back.map(|part| part / far);
    let right = cross([0.0, 1.0, 0.0], back);
    let wide = norm(right);
    let wide = if wide != 0.0 { wide } else { 1.0 };
    let right = right.map(|part| part / wide);
    let (sine, cosine) = roll.to_radians().sin_cos();
    let over = cross(back, right);
    let up: Point = std::array::from_fn(|axis| cosine * over[axis] - sine * right[axis]);
    let gap = sub(point, eye);
    let depth = -dot(gap, back) * (view.to_radians() / 2.0).tan();
    TALL / 2.0 * (1.0 - dot(gap, up) / depth)
}

impl Camera {
    /// From the side, before the first frame (0x2B3330). `all` are the places
    /// of everybody, if more than the two have to be seen.
    pub fn new(two: [Seen; 2], all: Option<&[Point]>) -> Self {
        let goal = Goal {
            target: [0.0; 3],
            pitch: 0.0,
            yaw: 0.0,
            roll: 0.0,
            view: VIEW,
            distance: 0.0,
        };
        let mut camera = Self {
            swapped: false,
            way: [1.0, 0.0, 0.0],
            swing: 0.0,
            pitch: 0.0,
            yaw: 0.0,
            roll: 0.0,
            view: VIEW,
            target: [0.0; 3],
            distance: 100.0,
            eye: [0.0; 3],
            far: [0.0; 3],
            angle: 0.0,
            goal,
        };
        camera.find_way(two);
        let [left, right] = two.map(|one| one.position);
        let [x, y, z] = sub(right, left);
        let around = [z, y, -x];
        let long = norm(around).max(1e-6);
        let off = around.map(|part| part / long * 100.0);
        camera.target = middle(left, right);
        camera.eye = sub(camera.target, off);
        camera.angle = camera.way[0].atan2(camera.way[2]);
        camera.aim(two, all);
        let goal = camera.goal;
        (camera.target, camera.view) = (goal.target, goal.view);
        (camera.pitch, camera.yaw, camera.roll) = (goal.pitch, goal.yaw, goal.roll);
        camera.distance = goal.distance;
        camera.place();
        camera
    }

    pub fn seen(&self) -> View {
        (self.eye, self.target, self.roll.to_degrees(), self.view)
    }

    pub fn step(&mut self, two: [Seen; 2], all: Option<&[Point]>) {
        self.find_sides(two);
        self.find_way(two);
        self.aim(two, all);
        let goal = self.goal;
        self.target =
            std::array::from_fn(|axis| approach(self.target[axis], goal.target[axis], 6.0, 10.0));
        self.pitch = turn(self.pitch, goal.pitch, 16.0, 1.0_f64.to_radians());
        self.yaw = turn(self.yaw, goal.yaw, 8.0, 16.0_f64.to_radians());
        self.roll = turn(self.roll, goal.roll, 10.0, 1.5_f64.to_radians());
        self.view = approach(self.view, goal.view, 8.0, 0.5);
        let (share, most) = if self.distance < goal.distance {
            (4.0, 6.0)
        } else {
            (12.0, 3.0)
        };
        self.distance = approach(self.distance, goal.distance, share, most);
        self.place();
        self.angle = self.way[0].atan2(self.way[2]);
    }

    /// 0x2B3130: go on from where another camera is.
    pub fn take_over(&mut self, (eye, target, roll, _): View) {
        let way = sub(eye, target);
        self.target = target;
        self.distance = norm(way).max(1e-3);
        self.pitch = -(way[1] / self.distance).clamp(-1.0, 1.0).asin();
        self.yaw = way[0].atan2(way[2]);
        self.roll = roll.to_radians();
        self.place();
    }

    /// 0x2B3990: left is who is closer to a point far to the left.
    pub fn find_sides(&mut self, two: [Seen; 2]) {
        let [mut one, other] = two.map(|seen| flat(sub(seen.position, self.far)));
        if (one - other).abs() < TIE {
            one -= 1.0;
        }
        self.swapped = one >= other;
    }

    fn sides(&self, [one, two]: [Seen; 2]) -> (Seen, Seen) {
        if self.swapped {
            (two, one)
        } else {
            (one, two)
        }
    }

    /// 0x2B3B00 and 0x2B3750
    fn find_way(&mut self, two: [Seen; 2]) {
        let (left, right) = self.sides(two);
        let [x, _, z] = sub(right.position, left.position);
        let long = flat([x, 0.0, z]);
        if long >= 4.8 && !two.iter().any(|one| one.keeps_view) {
            self.way = [x / long, 0.0, z / long];
        }
        let [x, _, z] = middle(left.position, right.position);
        self.far = [
            x - self.way[0] * AWAY,
            0.0 - self.way[1] * AWAY,
            z - self.way[2] * AWAY,
        ];
    }

    /// 0x2B4620: where the camera wants to be.
    fn aim(&mut self, two: [Seen; 2], all: Option<&[Point]>) {
        let slack = 30.0_f64.to_radians();
        let (left, right) = self.sides(two);
        let (climb, left, right) = (
            right.standing - left.standing, // of the ground under them
            left.position,
            right.position,
        );
        let mut gap = sub(right, left);
        let apart = flat(gap);
        let way = self.way[0].atan2(self.way[2]);
        let goal = &mut self.goal;
        goal.distance = 1.52 * apart.max(40.0);
        if apart * apart >= 25.0 {
            self.swing = (self.swing + wrap(way - self.angle)).clamp(-slack, slack);
            goal.yaw = wrap(way - FRAC_PI_2 - self.swing);
        }
        let mut pitch = PITCH;
        (goal.roll, goal.view) = (0.0, VIEW);
        if climb.abs() >= 40.0 {
            let slope = climb.atan2(apart);
            let steep = (slope.abs() - 25.0_f64.to_radians()).max(0.0);
            pitch = (PITCH + steep).min(60.0_f64.to_radians());
            goal.roll = 12.0_f64.to_radians() * (2.0 * slope).sin();
            goal.view = (VIEW + 0.15 * climb.abs().min(100.0)).min(45.0);
        }
        goal.pitch = -pitch;
        let mut target = middle(left, right);
        target[1] += (apart * 0.2667).max(12.0) - FEET;
        let swing = self.swing.abs() / slack;
        if swing > 0.0 {
            // Closer to who is closer to the eye.
            if flat(sub(left, self.eye)) > flat(sub(right, self.eye)) {
                gap = gap.map(|part| -part);
            }
            let near = (apart / 10.0).min(1.0);
            target = std::array::from_fn(|axis| target[axis] - gap[axis] * swing * near / 8.0);
        }
        goal.target = target;
        let view = self.seen();
        let rows = two.map(|one| row(view, sum(one.position, [0.0, HEAD, 0.0])));
        let (top, bottom) = (rows[0].min(rows[1]), rows[0].max(rows[1]));
        for outside in [MARGIN - top, bottom - (TALL - MARGIN)] {
            if outside > 0.0 {
                self.goal.distance += 1.5 * outside;
            }
        }
        if let Some(all) = all.filter(|all| all.len() >= 3) {
            self.goes_back(two, all);
        }
    }

    /// Until all of a rumble are seen, or else at least those two.
    fn goes_back(&mut self, two: [Seen; 2], all: &[Point]) {
        let ends = |axis: usize| {
            let places = all.iter().map(|place| place[axis]);
            let most = places.clone().fold(f64::NEG_INFINITY, f64::max);
            (places.fold(f64::INFINITY, f64::min) + most) / 2.0
        };
        let goal = [ends(0), self.goal.target[1], ends(2)];
        let needed = self.needs(goal, all);
        if needed <= WIDEST {
            self.goal.target = goal;
            self.goal.distance = self.goal.distance.max(needed);
            return;
        }
        let goal = self.goal.target;
        let all = self.needs(goal, all).min(WIDEST);
        let needed = self.needs(goal, &two.map(|one| one.position)).max(all);
        self.goal.distance = self.goal.distance.max(needed);
    }

    /// How far away the camera has to be for all of them to be seen.
    fn needs(&self, goal: Point, places: &[Point]) -> f64 {
        let (pitch, yaw) = (self.goal.pitch, self.goal.yaw);
        let back = [
            pitch.cos() * yaw.sin(),
            -pitch.sin(),
            pitch.cos() * yaw.cos(),
        ];
        let right = [yaw.cos(), 0.0, -yaw.sin()];
        let up = cross(back, right);
        let high = EDGE * (self.goal.view.to_radians() / 2.0).tan();
        let needs = places.iter().map(|&place| {
            let gap = sub(place, goal);
            let far = dot(gap, back);
            let aside = far + dot(gap, right).abs() / (high * 4.0 / 3.0);
            aside.max(far + dot(gap, up).abs() / high)
        });
        needs.fold(f64::NEG_INFINITY, f64::max)
    }

    /// 0x2B3C40
    fn place(&mut self) {
        let way = [
            self.pitch.cos() * self.yaw.sin(),
            -self.pitch.sin(),
            self.pitch.cos() * self.yaw.cos(),
        ];
        self.eye = std::array::from_fn(|axis| self.target[axis] + self.distance * way[axis]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn stands(x: f64, z: f64) -> Seen {
        Seen {
            position: [x, 6.0, z],
            standing: 6.0,
            keeps_view: false,
        }
    }

    #[test]
    fn it_looks_at_the_middle_of_both() {
        let camera = Camera::new([stands(-20.0, 0.0), stands(20.0, 0.0)], None);
        let (eye, target, roll, view) = camera.seen();
        assert!(target[0].abs() < 1e-9 && eye[0].abs() < 1e-6);
        assert_eq!((roll, view, camera.swapped), (0.0, VIEW, false));
    }

    #[test]
    fn it_turns_only_after_thirty_degrees() {
        for (degrees, turns) in [(20.0_f64, false), (45.0, true)] {
            let mut camera = Camera::new([stands(-20.0, 0.0), stands(20.0, 0.0)], None);
            let (sine, cosine) = degrees.to_radians().sin_cos();
            let two = [-20.0, 20.0].map(|far| stands(far * cosine, far * sine));
            for _ in 0..300 {
                camera.step(two, None);
            }
            assert_eq!(camera.yaw.abs() > 0.01, turns, "{degrees}");
        }
    }

    #[test]
    fn in_a_rumble_it_goes_back_for_all() {
        let two = [stands(-10.0, 0.0), stands(10.0, 0.0)];
        let near = Camera::new(two, None).distance;
        let all = [
            [-10.0, 6.0, 0.0],
            [10.0, 6.0, 0.0],
            [0.0, 6.0, 70.0],
            [60.0, 6.0, -40.0],
        ];
        assert!(Camera::new(two, Some(&all)).distance > near + 20.0);
        assert!(turn(3.0, -3.0, 1.0, 3.0) < -2.9);
    }
}
