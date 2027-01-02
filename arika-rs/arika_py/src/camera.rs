//! `arika_rules::camera` for the fighters of a match.
use arika_rules::camera::{self, Camera, Seen};
use arika_rules::space::Point;
use pyo3::prelude::*;

use crate::convert::{numbers, tuple, wrong, Place};

type Triple = (f64, f64, f64);

/// The two it watches; `everybody` gives those who have to be seen as well.
#[pyclass(name = "c_camera", subclass, module = "arika.rules")]
struct PyCamera {
    camera: Camera,
    two: [Py<PyAny>; 2],
    everybody: Option<Py<PyAny>>,
}

fn seen(fighter: &Bound<'_, PyAny>) -> PyResult<Seen> {
    let keeps = fighter.getattr_opt("m_keeps_view")?;
    Ok(Seen {
        position: numbers(&fighter.getattr("m_position")?)?,
        standing: fighter.getattr("m_standing")?.extract()?,
        keeps_view: keeps.map_or(Ok(false), |keeps| keeps.is_truthy())?,
    })
}

fn pair(fighters: &Bound<'_, PyAny>) -> PyResult<[Py<PyAny>; 2]> {
    let both: Vec<Py<PyAny>> = fighters
        .try_iter()?
        .map(|one| one.map(Bound::unbind))
        .collect::<PyResult<_>>()?;
    both.try_into()
        .map_err(|_| wrong("a camera watches two fighters"))
}

fn both(py: Python<'_>, two: &[Py<PyAny>; 2]) -> PyResult<[Seen; 2]> {
    Ok([seen(two[0].bind(py))?, seen(two[1].bind(py))?])
}

fn places(py: Python<'_>, everybody: Option<&Py<PyAny>>) -> PyResult<Option<Vec<Point>>> {
    let Some(everybody) = everybody else {
        return Ok(None);
    };
    let place = |one: PyResult<Bound<'_, PyAny>>| numbers(&one?.getattr("m_position")?);
    let all = everybody.bind(py).call0()?;
    all.try_iter()?
        .map(place)
        .collect::<PyResult<_>>()
        .map(Some)
}

#[pymethods]
impl PyCamera {
    #[new]
    #[pyo3(signature = (fighters, everybody = None))]
    fn new(fighters: &Bound<'_, PyAny>, everybody: Option<Py<PyAny>>) -> PyResult<Self> {
        let (py, two) = (fighters.py(), pair(fighters)?);
        let all = places(py, everybody.as_ref())?;
        Ok(Self {
            camera: Camera::new(both(py, &two)?, all.as_deref()),
            two,
            everybody,
        })
    }

    /// Eye, target, roll in degrees, angle of view.
    fn camera(&self) -> (Triple, Triple, f64, f64) {
        let (eye, target, roll, view) = self.camera.seen();
        (tuple(eye), tuple(target), roll, view)
    }

    /// One frame; the one to the right is mirrored.
    fn step(&mut self, py: Python<'_>) -> PyResult<()> {
        let all = places(py, self.everybody.as_ref())?;
        self.camera.step(both(py, &self.two)?, all.as_deref());
        self.m_left(py).setattr(py, "m_mirrored", false)?;
        self.m_right(py).setattr(py, "m_mirrored", true)
    }

    /// Two others, in a rumble.
    fn watch(&mut self, fighters: &Bound<'_, PyAny>) -> PyResult<()> {
        let (py, two) = (fighters.py(), pair(fighters)?);
        let left = self.m_left(py);
        let same = two.iter().all(|one| self.two.iter().any(|old| old.is(one)));
        self.two = two;
        if same {
            self.camera.swapped = !left.is(&self.two[0]);
        } else {
            self.camera.find_sides(both(py, &self.two)?);
        }
        Ok(())
    }

    /// 0x2B3130: go on from where another camera is.
    fn take_over(&mut self, view: (Place, Place, f64, f64)) {
        let (eye, target, roll, wide) = view;
        self.camera.take_over((eye.0, target.0, roll, wide));
    }

    /// The fighters as they are in the picture.
    #[getter]
    fn m_left(&self, py: Python<'_>) -> Py<PyAny> {
        self.two[usize::from(self.camera.swapped)].clone_ref(py)
    }

    #[getter]
    fn m_right(&self, py: Python<'_>) -> Py<PyAny> {
        self.two[usize::from(!self.camera.swapped)].clone_ref(py)
    }

    /// From the left one to the right one.
    #[getter]
    fn m_way(&self) -> Triple {
        tuple(self.camera.way)
    }

    #[getter]
    fn m_target(&self) -> Triple {
        tuple(self.camera.target)
    }

    #[getter]
    fn m_distance(&self) -> f64 {
        self.camera.distance
    }

    #[getter]
    fn m_yaw(&self) -> f64 {
        self.camera.yaw
    }

    #[getter]
    fn m_pitch(&self) -> f64 {
        self.camera.pitch
    }
}

/// 0x2B05B0: a share of the shorter way around, but never more than `most`.
#[pyfunction]
fn turn(angle: f64, target: f64, share: f64, most: f64) -> f64 {
    camera::turn(angle, target, share, most)
}

/// 0x1C42A0: how far down the picture of a camera a point is.
#[pyfunction]
fn row(view: (Place, Place, f64, f64), point: Place) -> f64 {
    let (eye, target, roll, wide) = view;
    camera::row((eye.0, target.0, roll, wide), point.0)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyCamera>()?;
    module.add_function(wrap_pyfunction!(row, module)?)?;
    module.add_function(wrap_pyfunction!(turn, module)?)
}
