//! The camera of the scenes around a match (0x2B0E20): eye, target, roll and
//! angle, each gliding on its own (0x2B0EC0) or along a curve (0x30B3D0), and
//! the black veil (0x2C08A0). Its trembling is of `arika/fight/tremble.py`.

/// 0x2C08A0 with any number of frames; scenes only use black.
#[derive(Clone, Debug, PartialEq)]
pub struct Veil {
    pub value: f64,
    pub goal: f64,
    pub step: f64,
}

impl Default for Veil {
    fn default() -> Self {
        Veil {
            value: 1.0,
            goal: 1.0,
            step: 0.0,
        }
    }
}

impl Veil {
    /// `frames` as the script gives them; only their whole part counts.
    pub fn start(&mut self, covers: bool, frames: f64) {
        self.goal = if covers { 1.0 } else { 0.0 };
        let gap = self.goal - self.value;
        if frames <= 0.0 || gap.abs() < 1e-5 {
            (self.value, self.step) = (self.goal, 0.0);
        } else {
            self.step = gap / frames.trunc();
        }
    }

    pub fn busy(&self) -> bool {
        self.step != 0.0
    }

    pub fn advance(&mut self) {
        self.value += self.step;
        if (self.value - self.goal) * self.step >= -1e-9 {
            (self.value, self.step) = (self.goal, 0.0);
        }
    }
}

/// Values that go to others in equal steps (0x2B0EC0).
#[derive(Clone, Debug, PartialEq)]
pub struct Glide {
    pub values: Vec<f64>,
    steps: Option<Vec<f64>>,
    goal: Option<Vec<f64>>,
    left: i64,
    /// Roll and angle begin a frame later.
    waits: bool,
}

impl Glide {
    pub fn new(values: Vec<f64>, waits: bool) -> Self {
        Glide {
            values,
            steps: None,
            goal: None,
            left: 0,
            waits,
        }
    }

    pub fn go(&mut self, goal: Vec<f64>, frames: f64) {
        let frames = frames as i64;
        if frames <= 0 {
            (self.values, self.goal, self.steps) = (goal, None, None);
        } else {
            (self.goal, self.left, self.steps) = (Some(goal), frames, None);
        }
    }

    pub fn advance(&mut self) {
        if let Some(goal) = self.goal.take() {
            let left = self.left as f64;
            self.steps = Some(
                goal.iter()
                    .zip(&self.values)
                    .map(|(goal, value)| (goal - value) / left)
                    .collect(),
            );
            if self.waits {
                return;
            }
        }
        if let Some(steps) = &self.steps {
            self.left -= 1;
            if self.left < 0 {
                self.steps = None;
            } else {
                for (value, step) in self.values.iter_mut().zip(steps) {
                    *value += step;
                }
            }
        }
    }
}

/// 0x30B3D0, 0x30B790: Bezier pieces through points at some times.
#[derive(Clone, Debug, PartialEq)]
pub struct Curve {
    pieces: Vec<[Vec<f64>; 4]>,
    pub times: Vec<f64>,
}

impl Curve {
    /// At least three points; their neighbours make the handles.
    pub fn new(points: &[Vec<f64>], times: Vec<f64>) -> Option<Self> {
        if points.len() < 3 {
            return None;
        }
        let mut pieces: Vec<[Vec<f64>; 4]> = Vec::new();
        for index in 0..points.len() - 1 {
            let (one, two) = (&points[index], &points[index + 1]);
            let (first, second): (Vec<f64>, Vec<f64>) = if index == 0 {
                let first: Vec<f64> = (0..one.len())
                    .map(|at| (7.0 * points[0][at] + 6.0 * points[1][at] - points[2][at]) / 12.0)
                    .collect();
                let second = first.iter().zip(one).map(|(a, b)| 2.0 * a - b).collect();
                (first, second)
            } else {
                let before = &pieces[index - 1][2];
                let first = one.iter().zip(before).map(|(a, b)| 2.0 * a - b).collect();
                let second = (0..one.len())
                    .map(|at| (6.0 * one[at] - points[index - 1][at] + 7.0 * two[at]) / 12.0)
                    .collect();
                (first, second)
            };
            pieces.push([one.clone(), first, second, two.clone()]);
        }
        Some(Curve { pieces, times })
    }

    pub fn at(&self, time: i64) -> Vec<f64> {
        let times: Vec<i64> = self.times.iter().map(|one| *one as i64).collect();
        if time <= times[0] {
            return self.pieces[0][0].clone();
        }
        if time >= times[times.len() - 1] {
            return self.pieces[self.pieces.len() - 1][3].clone();
        }
        let index = (0..self.pieces.len())
            .filter(|place| times[*place] <= time)
            .max()
            .unwrap_or(0);
        let (start, end) = (times[index], times[index + 1]);
        let t = (time - start) as f64 / (end - start) as f64;
        let s = 1.0 - t;
        let [a, b, c, d] = &self.pieces[index];
        (0..a.len())
            .map(|at| {
                s * s * s * a[at]
                    + 3.0 * s * s * t * b[at]
                    + 3.0 * s * t * t * c[at]
                    + t * t * t * d[at]
            })
            .collect()
    }
}

/// What turns a point beside somebody into the world (0x2E0BD0), as it was
/// when it was asked for.
#[derive(Clone, Debug, PartialEq)]
pub enum Place {
    World,
    /// From the eye, along the axes of the camera.
    Axes {
        eye: [f64; 3],
        axes: [[f64; 3]; 3],
    },
    /// Beside a fighter, or its head, turned as it is.
    Beside {
        at: [f64; 3],
        angle: f64,
    },
}

impl Place {
    pub fn world(&self, point: &[f64]) -> Vec<f64> {
        match self {
            Place::World => point.to_vec(),
            Place::Axes { eye, axes } => (0..3)
                .map(|column| {
                    eye[column] + (0..3).fold(0.0, |sum, row| sum + point[row] * axes[row][column])
                })
                .collect(),
            Place::Beside {
                at: [x, y, z],
                angle,
            } => {
                let (s, c) = angle.sin_cos();
                vec![
                    x + point[0] * c + point[2] * s,
                    y + point[1],
                    z + point[2] * c - point[0] * s,
                ]
            }
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum What {
    Eye,
    Target,
    Roll,
    View,
    /// Roll and angle together, along a curve.
    Lens,
}

/// As `max(1.0, min(180.0, view))` of Python, even for NaN.
#[allow(clippy::manual_clamp)]
fn clamp_view(view: f64) -> f64 {
    view.min(180.0).max(1.0)
}

fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn unit(a: [f64; 3]) -> [f64; 3] {
    let long = (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).sqrt();
    a.map(|part| part / long)
}

/// 0x2B0E20
#[derive(Clone, Debug, PartialEq)]
pub struct SceneCamera {
    pub eye: Glide,
    pub target: Glide,
    pub roll: Glide,
    pub view: Glide,
    /// The curve of each, how far along it is, and where it is measured from.
    curves: Vec<(What, Curve, i64, Option<Place>)>,
}

impl SceneCamera {
    /// `roll` in degrees.
    pub fn new(eye: [f64; 3], target: [f64; 3], roll: f64, view: f64) -> Self {
        SceneCamera {
            eye: Glide::new(eye.to_vec(), false),
            target: Glide::new(target.to_vec(), false),
            roll: Glide::new(vec![roll.to_radians()], true),
            view: Glide::new(vec![view], true),
            curves: Vec::new(),
        }
    }

    fn glide(&mut self, what: What) -> &mut Glide {
        match what {
            What::Eye => &mut self.eye,
            What::Target => &mut self.target,
            What::Roll | What::Lens => &mut self.roll,
            What::View => &mut self.view,
        }
    }

    /// A new goal; one that is reached at once also ends a curve.
    pub fn go(&mut self, what: What, goal: Vec<f64>, frames: f64) {
        let goal = if what == What::View {
            vec![clamp_view(goal[0])]
        } else {
            goal
        };
        self.glide(what).go(goal, frames);
        if matches!(what, What::Eye | What::Target) {
            self.curves.retain(|one| one.0 != what);
        }
    }

    /// Along a curve; false if it has fewer than three points.
    pub fn follow(
        &mut self,
        what: What,
        points: &[Vec<f64>],
        times: Vec<f64>,
        place: Option<Place>,
    ) -> bool {
        let Some(curve) = Curve::new(points, times) else {
            return false;
        };
        let entry = (what, curve, 0, place);
        match self.curves.iter_mut().find(|one| one.0 == what) {
            Some(one) => *one = entry,
            None => self.curves.push(entry),
        }
        true
    }

    /// From the eye, along the axes of the camera as it is now.
    pub fn axes(&self) -> Place {
        let eye = [self.eye.values[0], self.eye.values[1], self.eye.values[2]];
        let target = [
            self.target.values[0],
            self.target.values[1],
            self.target.values[2],
        ];
        let back = unit(std::array::from_fn(|at| eye[at] - target[at]));
        let right = unit(cross([0.0, 1.0, 0.0], back));
        let (up, roll) = (cross(back, right), self.roll.values[0]);
        let (c, s) = (roll.cos(), roll.sin());
        let axes = [
            std::array::from_fn(|at| c * right[at] + s * up[at]),
            std::array::from_fn(|at| c * up[at] - s * right[at]),
            back,
        ];
        Place::Axes { eye, axes }
    }

    pub fn advance(&mut self) {
        for what in [What::Eye, What::Target] {
            if !self.along(what) {
                self.glide(what).advance();
            }
        }
        self.roll.advance();
        self.view.advance();
        self.along(What::Lens);
    }

    fn along(&mut self, what: What) -> bool {
        let Some(at) = self.curves.iter().position(|one| one.0 == what) else {
            return false;
        };
        let entry = &mut self.curves[at];
        entry.2 += 1;
        if entry.1.times[entry.1.times.len() - 1] <= entry.2 as f64 {
            self.curves.remove(at);
            return true;
        }
        let point = entry.1.at(entry.2);
        if what == What::Lens {
            self.roll.values = vec![point[0]];
            self.view.values = vec![clamp_view(point[1])];
        } else {
            let values = match &entry.3 {
                Some(place) => place.world(&point),
                None => point,
            };
            self.glide(what).values = values;
        }
        true
    }

    /// Eye, target, roll in degrees, and angle of view.
    pub fn steady(&self) -> ([f64; 3], [f64; 3], f64, f64) {
        let (eye, target) = (&self.eye.values, &self.target.values);
        (
            [eye[0], eye[1], eye[2]],
            [target[0], target[1], target[2]],
            self.roll.values[0].to_degrees(),
            self.view.values[0],
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_veil_lifts_in_steps() {
        let mut veil = Veil::default();
        veil.start(false, 4.0);
        for _ in 0..3 {
            veil.advance();
        }
        assert!(veil.busy());
        veil.advance();
        assert_eq!((veil.value, veil.busy()), (0.0, false));
    }

    #[test]
    fn roll_begins_a_frame_later() {
        let mut camera = SceneCamera::new([0.0, 0.0, 10.0], [0.0; 3], 0.0, 45.0);
        camera.go(What::Eye, vec![10.0, 0.0, 10.0], 10.0);
        camera.go(What::View, vec![500.0], 2.0);
        camera.advance();
        assert_eq!((camera.eye.values[0], camera.view.values[0]), (1.0, 45.0));
        camera.advance();
        camera.advance();
        assert_eq!(camera.view.values[0], 180.0);
    }

    #[test]
    fn a_curve_goes_through_its_points() {
        let curve = Curve::new(&[vec![0.0], vec![1.0], vec![4.0]], vec![0.0, 10.0, 20.0]).unwrap();
        assert_eq!((curve.at(10), curve.at(25)), (vec![1.0], vec![4.0]));
        assert!(Curve::new(&[vec![0.0], vec![1.0]], vec![0.0, 1.0]).is_none());
    }
}
