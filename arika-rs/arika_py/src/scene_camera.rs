//! `c_veil` and `c_scene_camera_rules`: how the camera of a scene and its
//! veil move is in `arika_rules::scene_camera`; Python adds the trembling.
use arika_rules::scene_camera::{Curve, Glide, Place, SceneCamera, Veil, What};
use pyo3::exceptions::{PyValueError, PyZeroDivisionError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

#[pyclass(module = "arika.rules", name = "c_veil")]
#[derive(Default)]
pub struct PyVeil {
    veil: Veil,
}

#[pymethods]
impl PyVeil {
    #[new]
    fn new() -> Self {
        PyVeil::default()
    }

    fn start(&mut self, covers: bool, frames: f64) -> PyResult<()> {
        if frames > 0.0 && frames.trunc() == 0.0 {
            return Err(PyZeroDivisionError::new_err("float division by zero"));
        }
        self.veil.start(covers, frames);
        Ok(())
    }

    fn busy(&self) -> bool {
        self.veil.busy()
    }

    fn step(&mut self) {
        self.veil.advance();
    }

    #[getter]
    fn m_value(&self) -> f64 {
        self.veil.value
    }

    /// Covered or not at once, as some scenes and the areas of a stage do.
    #[setter]
    fn set_m_value(&mut self, value: f64) {
        self.veil.value = value;
    }

    #[getter]
    fn m_goal(&self) -> f64 {
        self.veil.goal
    }

    #[setter]
    fn set_m_goal(&mut self, goal: f64) {
        self.veil.goal = goal;
    }
}

fn what(name: &str) -> PyResult<What> {
    Ok(match name {
        "eye" => What::Eye,
        "target" => What::Target,
        "roll" => What::Roll,
        "view" => What::View,
        "lens" => What::Lens,
        _ => return Err(PyValueError::new_err(format!("the camera has no {name}"))),
    })
}

/// `('W',)`, `('C', eye, axes)` or `('F', (x, y, z), angle)`.
fn place(spec: &Bound<'_, PyAny>) -> PyResult<Place> {
    let kind: String = spec.get_item(0)?.extract()?;
    Ok(match kind.as_str() {
        "W" => Place::World,
        "C" => Place::Axes {
            eye: spec.get_item(1)?.extract()?,
            axes: spec.get_item(2)?.extract()?,
        },
        "F" => Place::Beside {
            at: spec.get_item(1)?.extract()?,
            angle: spec.get_item(2)?.extract()?,
        },
        _ => return Err(PyValueError::new_err(format!("no place {kind}"))),
    })
}

type Steady = ((f64, f64, f64), (f64, f64, f64), f64, f64);

/// A value that goes to another one in equal steps (0x2B0EC0).
#[pyclass(module = "arika.rules", name = "c_glide")]
pub struct PyGlide {
    glide: Glide,
}

#[pymethods]
impl PyGlide {
    #[new]
    #[pyo3(signature = (values, waits=false))]
    fn new(values: Vec<f64>, waits: bool) -> Self {
        PyGlide {
            glide: Glide::new(values, waits),
        }
    }

    fn go(&mut self, goal: Vec<f64>, frames: f64) {
        self.glide.go(goal, frames);
    }

    fn step(&mut self) {
        self.glide.advance();
    }

    #[getter]
    fn m_values(&self) -> Vec<f64> {
        self.glide.values.clone()
    }
}

/// 0x30B3D0, 0x30B790: Bezier pieces through points at some times.
#[pyclass(module = "arika.rules", name = "c_curve")]
pub struct PyCurve {
    curve: Curve,
}

#[pymethods]
impl PyCurve {
    #[new]
    fn new(points: Vec<Vec<f64>>, times: Vec<f64>) -> PyResult<Self> {
        let curve = Curve::new(&points, times)
            .ok_or_else(|| PyValueError::new_err("a curve needs three points"))?;
        Ok(PyCurve { curve })
    }

    fn at(&self, time: i64) -> Vec<f64> {
        self.curve.at(time)
    }
}

#[pyclass(module = "arika.rules", name = "c_scene_camera_rules", subclass)]
pub struct PySceneCamera {
    camera: SceneCamera,
}

#[pymethods]
impl PySceneCamera {
    #[new]
    #[pyo3(signature = (*_args, **_kwargs))]
    fn new(_args: &Bound<'_, PyTuple>, _kwargs: Option<&Bound<'_, PyDict>>) -> Self {
        PySceneCamera {
            camera: SceneCamera::new([0.0; 3], [0.0; 3], 0.0, 1.0),
        }
    }

    /// Eye, target, roll in degrees, and angle of view.
    fn rules(&mut self, camera: ([f64; 3], [f64; 3], f64, f64)) {
        let (eye, target, roll, view) = camera;
        self.camera = SceneCamera::new(eye, target, roll, view);
    }

    /// A new goal; one that is reached at once also ends a curve.
    fn go(&mut self, name: &str, goal: Vec<f64>, frames: f64) -> PyResult<()> {
        self.camera.go(what(name)?, goal, frames);
        Ok(())
    }

    /// `name` is eye, target or lens: roll and angle.
    #[pyo3(signature = (name, points, times, spec=None))]
    fn follow(
        &mut self,
        name: &str,
        points: Vec<Vec<f64>>,
        times: Vec<f64>,
        spec: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<()> {
        let place = spec.map(place).transpose()?;
        if !self.camera.follow(what(name)?, &points, times, place) {
            return Err(PyValueError::new_err("a curve needs three points"));
        }
        Ok(())
    }

    /// 0x2E0BD0 along the camera as it is now: `('C', eye, axes)`.
    fn axes(&self) -> (&'static str, [f64; 3], [[f64; 3]; 3]) {
        match self.camera.axes() {
            Place::Axes { eye, axes } => ("C", eye, axes),
            _ => unreachable!(),
        }
    }

    /// Where a point beside something is in the world.
    fn place(&self, spec: &Bound<'_, PyAny>, point: Vec<f64>) -> PyResult<Vec<f64>> {
        Ok(place(spec)?.world(&point))
    }

    fn step(&mut self) {
        self.camera.advance();
    }

    /// Without the trembling: eye, target, roll in degrees, and angle.
    fn steady(&self) -> Steady {
        let ([a, b, c], [d, e, f], roll, view) = self.camera.steady();
        ((a, b, c), (d, e, f), roll, view)
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyVeil>()?;
    module.add_class::<PyGlide>()?;
    module.add_class::<PyCurve>()?;
    module.add_class::<PySceneCamera>()
}
