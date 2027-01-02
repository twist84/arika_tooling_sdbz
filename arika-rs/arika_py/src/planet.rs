//! `c_planet_rules`: how the planet of stage 12 rolls is in
//! `arika_rules::planet`; the `c_planet` of Python moves its parts. And which
//! things stand in the training room, `arika_rules::crates`.
use arika_rules::planet::{self, Planet};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

#[pyclass(module = "arika.rules", name = "c_planet_rules", subclass)]
pub struct PyPlanet {
    planet: Planet,
}

#[pymethods]
impl PyPlanet {
    #[new]
    #[pyo3(signature = (*_args, **_kwargs))]
    fn new(_args: &Bound<'_, PyTuple>, _kwargs: Option<&Bound<'_, PyDict>>) -> Self {
        PyPlanet {
            planet: Planet::new([0.0; 3]),
        }
    }

    /// 0x29F0D0: as in the file; `target` is what the camera looks at.
    fn reset(&mut self, target: [f64; 3]) {
        self.planet = Planet::new(target);
    }

    /// 0x29F350: the camera looks at `target` now.
    fn step(&mut self, target: [f64; 3]) {
        self.planet.step(target);
    }

    #[getter]
    fn m_target(&self) -> (f64, f64, f64) {
        let [x, y, z] = self.planet.target;
        (x, y, z)
    }

    /// How far the ground went aside, along x and z.
    #[getter]
    fn m_place(&self) -> [f64; 2] {
        self.planet.place
    }

    /// How the ball is turned.
    #[getter]
    fn m_turn(&self) -> planet::Turn {
        self.planet.turn
    }
}

/// 0x297030: the nodes of the training room that stand there, as the pause
/// menu asks.
#[pyfunction]
fn crates(spread: i64, shape: usize, strength: usize) -> std::collections::BTreeSet<String> {
    arika_rules::crates::crates(spread, shape, strength)
        .into_iter()
        .collect()
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(crates, module)?)?;
    module.add_class::<PyPlanet>()
}
