//! The bones of a fighter in the world, and what hangs on them.
//!
//! Blows and bodies meet by it, and the picture is drawn by it.
use std::collections::HashMap;
use std::f64::consts::TAU;

use crate::gaze::{Turn, STILL};
use crate::pose::Pose;
use crate::space::{carried, distance, matrix, product, Matrix, Point};

const HEAD: &str = "HeadB";
/// Turns over with all else (0x3228C0).
const MIDDLE: &str = "Center";
/// Below the middle of a body (0x1CED30).
const FEET: f64 = 5.8;
const ONES: Point = [1.0; 3];

/// Each joint of the tail of Cell, and how it sways (0x496340).
const TAIL: [(&str, f64); 5] = [
    ("TailABone", -0.5),
    ("TailBBone", 1.0),
    ("TailCBone", 0.0),
    ("TailDBone", -1.0),
    ("TailEBone", 0.5),
];
/// The staff of Chi-Chi is two halves, of which one grows.
const STAFF: [&str; 2] = ["MeshWeaponA", "MeshWeaponB"];

/// How a fighter stands in the world.
#[derive(Clone, Copy, Debug)]
pub struct Stand {
    pub place: Point,
    pub angle: f64,
    /// Around its middle, if not only around the upright.
    pub turn: Option<Turn>,
    pub bob: f64,
    pub size: f64,
}

impl Stand {
    /// The matrix of the whole fighter: its place, turn and size.
    pub fn matrix(&self) -> Matrix {
        let ([x, y, z], size) = (self.place, [self.size; 3]);
        match self.turn {
            Some(turn) => product(
                &matrix([x, y, z], turn, size),
                &matrix([0.0, (self.bob - FEET) / self.size, 0.0], STILL, ONES),
            ),
            None => {
                let half = self.angle / 2.0;
                matrix(
                    [x, y - FEET + self.bob, z],
                    [0.0, half.sin(), 0.0, half.cos()],
                    size,
                )
            }
        }
    }
}

/// The tail of Cell: how long it is, how far bent in degrees, how far raised,
/// and how much is left of the way it sways after it moved.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Tail {
    pub long: f64,
    pub bent: f64,
    pub raised: f64,
    pub left: f64,
}

impl Tail {
    /// 0x2EE070: a joint of it, longer and bent.
    fn joint(&self, joint: usize, local: &Matrix) -> Matrix {
        let aside = self.bent.to_radians() / 2.0;
        let mut up = (10.0 * self.left).to_radians() * (TAU * self.left).sin() * TAIL[joint].1;
        up = (up + if joint == 0 { self.raised } else { 0.0 }) / 2.0;
        let (sine, cosine) = aside.sin_cos();
        let turn = [
            -up.sin() * sine,
            up.cos() * sine,
            up.sin() * cosine,
            up.cos() * cosine,
        ];
        matrix(
            [local[0][3] * self.long, local[1][3], local[2][3]],
            turn,
            ONES,
        )
    }
}

/// 0x2D9900: on which bone a half of the staff is, and how it lies there.
///
/// `long` is how much longer the second half is, or `None` on the back.
pub fn staff(half: usize, long: Option<f64>) -> (&'static str, Matrix) {
    // Where it hangs and how it is turned there (0x4934C0, 0x493510).
    let (bone, place, angles, sizes) = match long {
        None => ("Chest", [0.0, -1.0, 0.0], [0.0, -1.0, 0.0], [0.5, 0.3]),
        Some(long) => (
            "RHand",
            [0.823, 0.219, 0.154],
            [-0.2332, 0.0987, -3.1025],
            [1.0, long],
        ),
    };
    // About x, then y, then z.
    let [(x, a), (y, b), (z, c)] = angles.map(|angle: f64| (angle / 2.0).sin_cos());
    let turn = [
        c * x * b - z * a * y,
        z * x * b + c * a * y,
        z * a * b - c * x * y,
        z * x * y + c * a * b,
    ];
    (bone, matrix(place, turn, [1.0, 1.0, sizes[half]]))
}

/// What else changes a bone than the motion does.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Shape {
    /// How long, high and wide bones are, where it is not 1.
    pub limbs: HashMap<String, Point>,
    /// A bone, and how far it is raised (0x1FC900).
    pub arm: Option<(String, f64)>,
    pub tail: Option<Tail>,
    /// Head over heels (0x2D87B8, 0x322C08).
    pub tumble: f64,
    /// Of Chi-Chi: how long the staff is, or that it is on the back.
    pub staff: Option<Option<f64>>,
}

/// A ball that hangs on a bone: its place there, its radius and the bone.
pub struct Ball<'a> {
    pub place: Point,
    pub radius: f64,
    pub bone: &'a str,
}

#[derive(Clone, Debug)]
pub struct Bones {
    pub pose: Pose,
    parents: Vec<Option<usize>>,
    index: HashMap<String, usize>,
    shape: Shape,
    gaze: Turn,
    /// Each in the model, as far as somebody asked for it.
    known: Vec<Option<Matrix>>,
}

impl Bones {
    /// `pose` has the bones in the order of `parents`.
    pub fn new(pose: Pose, parents: Vec<Option<usize>>) -> Self {
        let index = pose
            .names
            .iter()
            .enumerate()
            .map(|(index, name)| (name.clone(), index))
            .collect();
        Self {
            known: vec![None; parents.len()],
            shape: Shape::default(),
            gaze: STILL,
            pose,
            parents,
            index,
        }
    }

    /// To be called once the pose has changed.
    pub fn forget(&mut self) {
        self.known.fill(None);
    }

    pub fn shape(&mut self, shape: Shape) {
        if shape != self.shape {
            self.shape = shape;
            self.forget();
        }
    }

    pub fn gaze(&mut self, turn: Turn) {
        if turn != self.gaze {
            self.gaze = turn;
            self.forget();
        }
    }

    pub fn has(&self, name: &str) -> bool {
        self.index.contains_key(name)
    }

    pub fn parent(&self, name: &str) -> Option<&str> {
        let parent = self.parents[*self.index.get(name)?]?;
        Some(&self.pose.names[parent])
    }

    /// A bone on the one that carries it.
    pub fn local(&self, index: usize) -> Matrix {
        let (name, bone) = (self.pose.names[index].as_str(), &self.pose.bones[index]);
        let mut local = matrix(bone.place, bone.turn, bone.size);
        if let Some((arm, angle)) = &self.shape.arm {
            if arm == name {
                let half = angle / 2.0;
                let turn = [0.0, half.sin(), 0.0, half.cos()];
                local = product(&local, &matrix([0.0; 3], turn, ONES));
            }
        }
        if name == HEAD && self.gaze != STILL {
            return product(&local, &matrix([0.0; 3], self.gaze, ONES));
        }
        if let Some(tail) = &self.shape.tail {
            if let Some(joint) = TAIL.iter().position(|(other, _)| *other == name) {
                return tail.joint(joint, &local);
            }
        }
        if let Some(&[x, y, z]) = self.shape.limbs.get(name) {
            let mut size = [[0.0; 4]; 4];
            (size[0][0], size[1][1], size[2][2], size[3][3]) = (x, y, z, 1.0);
            return product(&local, &size);
        }
        if name != MIDDLE || self.shape.tumble == 0.0 {
            return local;
        }
        let half = self.shape.tumble / 2.0;
        product(
            &local,
            &matrix([0.0; 3], [half.sin(), 0.0, 0.0, half.cos()], ONES),
        )
    }

    /// A bone in the model.
    pub fn bone(&mut self, name: &str) -> Option<Matrix> {
        if let Some(long) = self.shape.staff {
            if let Some(half) = STAFF.iter().position(|other| *other == name) {
                let (bone, place) = staff(half, long);
                return Some(product(&self.bone(bone)?, &place));
            }
        }
        let index = *self.index.get(name)?;
        if let Some(known) = self.known[index] {
            return Some(known);
        }
        let local = self.local(index);
        let out = match self.parents[index] {
            None => local,
            Some(parent) => {
                let parent = self.pose.names[parent].clone();
                product(&self.bone(&parent)?, &local)
            }
        };
        self.known[index] = Some(out);
        Some(out)
    }

    /// A place on a bone in the world.
    pub fn point(&mut self, world: &Matrix, name: &str, offset: Point) -> Option<Point> {
        Some(carried(&product(world, &self.bone(name)?), offset))
    }

    /// Balls in the world; those on a bone that is not there are left out.
    pub fn balls<'a>(
        &mut self,
        world: &Matrix,
        size: f64,
        grown: f64,
        wanted: impl IntoIterator<Item = Ball<'a>>,
    ) -> Vec<(Point, f64)> {
        wanted
            .into_iter()
            .filter_map(|ball| {
                self.index.get(ball.bone)?;
                let place = self.point(world, ball.bone, ball.place)?;
                Some((place, ball.radius * size * grown))
            })
            .collect()
    }
}

/// 0x2AE460: where balls of a blow meet balls of a body.
///
/// The place is on the skin of the body, towards the blow.
pub fn touch(one: &[(Point, f64)], two: &[(Point, f64)]) -> Option<Point> {
    for &(middle, radius) in one {
        for &(other, wide) in two {
            let far = distance(middle, other);
            if far <= radius + wide {
                let part = if far == 0.0 {
                    1.0
                } else {
                    (wide / far).min(1.0)
                };
                return Some(std::array::from_fn(|axis| {
                    other[axis] + (middle[axis] - other[axis]) * part
                }));
            }
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pose::Bone;

    const HERE: Stand = Stand {
        place: [0.0, FEET, 0.0],
        angle: 0.0,
        turn: None,
        bob: 0.0,
        size: 1.0,
    };

    fn row(bones: &[(&str, Option<usize>, Point)]) -> Bones {
        Bones::new(
            Pose::new(bones.iter().map(|&(name, _, place)| {
                let bone = Bone {
                    place,
                    turn: STILL,
                    size: ONES,
                };
                (name.to_string(), bone, 0)
            })),
            bones.iter().map(|&(_, parent, _)| parent).collect(),
        )
    }

    fn arm() -> Bones {
        row(&[
            ("RBicep", None, [1.0, 0.0, 0.0]),
            ("RForearm", Some(0), [3.0, 0.0, 0.0]),
            ("RHand", Some(1), [2.0, 0.0, 0.0]),
        ])
    }

    #[test]
    fn bones_behind_a_longer_one_move_away() {
        let (mut bones, world) = (arm(), HERE.matrix());
        assert_eq!(
            bones.point(&world, "RHand", [0.0; 3]),
            Some([6.0, 0.0, 0.0])
        );
        bones.shape(Shape {
            limbs: HashMap::from([("RBicep".to_string(), [5.0, 1.0, 1.0])]),
            ..Shape::default()
        });
        assert_eq!(
            bones.point(&world, "RHand", [0.0; 3]),
            Some([26.0, 0.0, 0.0])
        );
        assert_eq!(bones.point(&world, "Tail", [0.0; 3]), None);
    }

    #[test]
    fn a_fighter_stands_on_its_feet() {
        let stand = Stand {
            place: [5.0, 10.0, 0.0],
            size: 2.0,
            ..HERE
        };
        assert_eq!(
            carried(&stand.matrix(), [1.0, 0.0, 0.0]),
            [7.0, 10.0 - FEET, 0.0]
        );
    }

    #[test]
    fn the_staff_reaches_as_far_as_it_is_long() {
        let mut bones = row(&[
            ("Chest", None, [0.0; 3]),
            ("RHand", Some(0), [5.0, 0.0, 0.0]),
            ("MeshWeaponB", Some(0), [0.0; 3]),
            ("AtkB", Some(2), [0.0, 0.0, 7.0]),
        ]);
        let grip = [5.823, 0.219, 0.154];
        for long in [1.0, 2.5, 6.0] {
            bones.shape(Shape {
                staff: Some(Some(long)),
                ..Shape::default()
            });
            let end = carried(&bones.bone("AtkB").unwrap(), [0.0; 3]);
            assert!((distance(end, grip) - 7.0 * long).abs() < 1e-4);
        }
    }

    #[test]
    fn balls_touch_on_the_skin() {
        let (ball, near, far) = (
            [([0.0; 3], 2.0)],
            [([0.0, 3.0, 0.0], 2.0)],
            [([0.0, 4.1, 0.0], 2.0)],
        );
        assert_eq!(touch(&ball, &near), Some([0.0, 1.0, 0.0]));
        assert_eq!(touch(&ball, &far), None);
    }

    #[test]
    fn python_adds_more_precisely() {
        assert_eq!(crate::space::total([0.1; 10]), 1.0);
        assert_eq!([0.1; 10].iter().sum::<f64>(), 0.9999999999999999);
    }
}
