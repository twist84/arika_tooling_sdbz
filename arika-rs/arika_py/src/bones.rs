//! `arika_rules::bones` and `gaze`.
use std::collections::HashMap;

use arika_rules::bones::{self, Ball, Bones, Shape, Stand, Tail};
use arika_rules::gaze::Gaze;
use arika_rules::pose::Pose;
use arika_rules::space::{self, Matrix, Point};
use pyo3::exceptions::PyKeyError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};

use crate::convert::{numbers, tuple, wrong, Place};
use crate::pose::{bone, Motions};

type Triple = (f64, f64, f64);

/// Where the head of one fighter is turned; `m_turn` is its rotation.
#[pyclass(name = "c_gaze", subclass, module = "arika.rules")]
struct PyGaze(Gaze);

#[pymethods]
impl PyGaze {
    /// `limits` are in radians: most up, down, to the left and to the right.
    #[new]
    fn new(limits: [f64; 4]) -> Self {
        Self(Gaze::new(limits))
    }

    #[getter]
    fn m_turn(&self) -> (f64, f64, f64, f64) {
        self.0.turn.into()
    }

    #[getter]
    fn m_rate(&self) -> f64 {
        self.0.rate
    }

    fn reset(&mut self) {
        self.0.reset();
    }

    fn looks(&mut self, rate: f64) {
        self.0.looks(rate);
    }

    fn rests(&mut self, seconds: f64) {
        self.0.rests(seconds);
    }

    /// One frame. `root` and `neck` are the rotations of `HeadRoot` and of
    /// what the head sits on, and `place` is where the head is.
    fn step(&mut self, root: [Place; 3], neck: [Place; 3], place: Place, target: Place) {
        let look = |turn: [Place; 3]| turn.map(|row| row.0[2]);
        self.0.step(look(root), look(neck), place.0, target.0);
    }
}

/// How a fighter stands: place, angle, turn or `None`, bob and size.
type Standing<'py> = (Place, f64, Option<Bound<'py, PyAny>>, f64, f64);

fn world((place, angle, turn, bob, size): Standing<'_>) -> PyResult<Matrix> {
    let turn = turn.map(|turn| numbers(&turn)).transpose()?;
    let place = place.0;
    Ok(Stand {
        place,
        angle,
        turn,
        bob,
        size,
    }
    .matrix())
}

fn bytes<'py>(py: Python<'py>, matrices: &[Matrix]) -> Bound<'py, PyBytes> {
    let flat: Vec<u8> = matrices
        .iter()
        .flatten()
        .flatten()
        .flat_map(|value| value.to_ne_bytes())
        .collect();
    PyBytes::new(py, &flat)
}

/// A direction of a matrix that may have a size: where its z looks.
fn ahead(matrix: &Matrix) -> Point {
    let way = [matrix[0][2], matrix[1][2], matrix[2][2]];
    let long = space::dot(way, way).sqrt();
    way.map(|part| part / long)
}

/// The bones of a fighter. Matrices go to Python as bytes, for numpy.
#[pyclass(name = "c_bones", module = "arika.rules")]
struct PyBones {
    bones: Bones,
    motions: Motions,
    /// Whether any motion was there, for the next one to go on from.
    poses: bool,
    /// Where the fighter was in the last step.
    last: Option<Matrix>,
}

#[pymethods]
impl PyBones {
    /// `nodes` have `name`, `parent`, `translation`, `rotation` and `scale`,
    /// and `flags` what each bone takes of a motion.
    #[new]
    fn new(nodes: Vec<Bound<'_, PyAny>>, flags: &Bound<'_, PyDict>) -> PyResult<Self> {
        let (mut rest, mut parents) = (Vec::new(), Vec::new());
        for node in &nodes {
            let name = node.get_item("name")?;
            let mask = flags
                .get_item(&name)?
                .map_or(Ok(0), |mask| mask.extract())?;
            rest.push((name.extract()?, bone(node)?, mask));
            let parent: i64 = node.get_item("parent")?.extract()?;
            let parent = usize::try_from(parent).ok();
            if parent.is_some_and(|parent| parent >= nodes.len()) {
                return Err(wrong("a bone hangs on one that is not there"));
            }
            parents.push(parent);
        }
        Ok(Self {
            bones: Bones::new(Pose::new(rest), parents),
            motions: Motions::default(),
            poses: false,
            last: None,
        })
    }

    #[getter]
    fn names(&self) -> Vec<String> {
        self.bones.pose.names.clone()
    }

    /// Begin again at the rest.
    fn restart(&mut self) {
        self.bones.pose.rest();
        self.bones.forget();
        self.bones.shape(Shape::default());
        (self.poses, self.last) = (false, None);
    }

    /// Go on with a motion; `blends` tells whether from the one before.
    fn play(
        &mut self,
        motion: &Bound<'_, PyAny>,
        time: f64,
        weight: f64,
        blends: bool,
    ) -> PyResult<()> {
        let id = self.motions.learn(motion, &self.bones.pose.names)?;
        let blends = blends && self.poses;
        self.bones
            .pose
            .apply(
                self.motions.of(id),
                time,
                if blends { weight } else { 1.0 },
                blends,
                None,
            )
            .map_err(wrong)?;
        self.poses = true;
        self.bones.forget();
        Ok(())
    }

    /// What else changes bones than the motion; see `arika_rules::bones`.
    #[pyo3(signature = (limbs, arm = None, tail = None, tumble = 0.0, armed = false, staff = None))]
    fn shape(
        &mut self,
        limbs: HashMap<String, Triple>,
        arm: Option<(String, f64)>,
        tail: Option<(f64, f64, f64, f64)>,
        tumble: f64,
        armed: bool,
        staff: Option<f64>,
    ) {
        self.bones.shape(Shape {
            limbs: limbs
                .into_iter()
                .map(|(name, (x, y, z))| (name, [x, y, z]))
                .collect(),
            arm,
            tail: tail.map(|(long, bent, raised, left)| Tail {
                long,
                bent,
                raised,
                left,
            }),
            tumble,
            staff: armed.then_some(staff),
        });
    }

    /// Turn the head by one frame to where the other one is, or back.
    fn look(
        &mut self,
        gaze: &Bound<'_, PyGaze>,
        stand: Standing<'_>,
        target: Place,
    ) -> PyResult<()> {
        let mut gaze = gaze.borrow_mut();
        self.bones.gaze(gaze.0.turn);
        let Some(neck) = self.bones.parent("HeadB").map(str::to_string) else {
            return Ok(());
        };
        let world = world(stand)?;
        let mut of = |name: &str| {
            self.bones
                .bone(name)
                .map(|bone| space::product(&world, &bone))
        };
        let (Some(root), Some(neck), Some(head)) = (of("HeadRoot"), of(&neck), of("HeadB")) else {
            return Ok(());
        };
        let place = [head[0][3], head[1][3], head[2][3]];
        gaze.0.step(ahead(&root), ahead(&neck), place, target.0);
        self.bones.gaze(gaze.0.turn);
        Ok(())
    }

    /// Turn the head as `gaze` has it, if somebody else changed that.
    fn face(&mut self, gaze: &Bound<'_, PyGaze>) {
        self.bones.gaze(gaze.borrow().0.turn);
    }

    /// Keep where the fighter is now, for `point`.
    fn stay(&mut self, stand: Standing<'_>) -> PyResult<()> {
        self.last = Some(world(stand)?);
        Ok(())
    }

    /// A bone in the model.
    fn bone<'py>(&mut self, py: Python<'py>, name: &str) -> PyResult<Bound<'py, PyBytes>> {
        let bone = self
            .bones
            .bone(name)
            .ok_or_else(|| PyKeyError::new_err(name.to_string()))?;
        Ok(bytes(py, &[bone]))
    }

    /// All of them, each on the one that carries it.
    fn locals<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        let count = self.bones.pose.names.len();
        let all: Vec<_> = (0..count).map(|index| self.bones.local(index)).collect();
        bytes(py, &all)
    }

    /// A place on a bone in the world, as the fighter was in the last step.
    fn point(&mut self, name: &str, offset: Place, stand: Standing<'_>) -> PyResult<Triple> {
        let world = self.last.map_or_else(|| world(stand), Ok)?;
        self.bones
            .point(&world, name, offset.0)
            .map(tuple)
            .ok_or_else(|| PyKeyError::new_err(name.to_string()))
    }

    /// Middle and radius in the world of (x, y, z, radius, bone name).
    fn spheres(
        &mut self,
        stand: Standing<'_>,
        size: f64,
        grown: f64,
        wanted: Vec<(f64, f64, f64, f64, String)>,
    ) -> PyResult<Vec<(Triple, f64)>> {
        let world = world(stand)?;
        let balls = wanted.iter().map(|(x, y, z, radius, bone)| Ball {
            place: [*x, *y, *z],
            radius: *radius,
            bone,
        });
        Ok(self
            .bones
            .balls(&world, size, grown, balls)
            .into_iter()
            .map(|(place, radius)| (tuple(place), radius))
            .collect())
    }
}

/// The matrix of a whole fighter, for numpy.
#[pyfunction]
fn stands<'py>(py: Python<'py>, stand: Standing<'_>) -> PyResult<Bound<'py, PyBytes>> {
    Ok(bytes(py, &[world(stand)?]))
}

/// How a half of the staff of Chi-Chi lies, and on which bone: 0x2D9900.
#[pyfunction]
fn staff(
    py: Python<'_>,
    half: usize,
    long: Option<f64>,
) -> PyResult<(&'static str, Bound<'_, PyBytes>)> {
    if half > 1 {
        return Err(wrong("the staff has two halves"));
    }
    let (bone, place) = bones::staff(half, long);
    Ok((bone, bytes(py, &[place])))
}

/// 0x2AE460: where balls of a blow meet balls of a body.
#[pyfunction]
fn touch(one: Vec<(Place, f64)>, two: Vec<(Place, f64)>) -> Option<Triple> {
    let plain = |balls: Vec<(Place, f64)>| -> Vec<(Point, f64)> {
        balls
            .into_iter()
            .map(|(place, radius)| (place.0, radius))
            .collect()
    };
    bones::touch(&plain(one), &plain(two)).map(tuple)
}

/// How close two lines come to each other.
#[pyfunction]
fn apart(start: Place, end: Place, one: Place, two: Place) -> f64 {
    space::apart(start.0, end.0, one.0, two.0)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyGaze>()?;
    module.add_class::<PyBones>()?;
    module.add_function(wrap_pyfunction!(stands, module)?)?;
    module.add_function(wrap_pyfunction!(staff, module)?)?;
    module.add_function(wrap_pyfunction!(touch, module)?)?;
    module.add_function(wrap_pyfunction!(apart, module)?)
}
