//! `arika_rules::commands` and `limbs`.
use arika_rules::commands::{self, Command, Pad};
use arika_rules::limbs::{self, Frames, Key};
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::convert::{tuple, wrong};

/// What a fighter's buttons were in the last three frames.
#[pyclass(name = "c_pad", module = "arika.rules")]
#[derive(Default)]
pub struct PyPad(pub Pad);

#[pymethods]
impl PyPad {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    /// The buttons as they are, by where one faces, by where up is, by both.
    fn step(&mut self, buttons: u32, plain: u32, facing: u32, upright: u32, both: u32) {
        self.0.step(buttons, [plain, facing, upright, both]);
    }
}

/// `row` is the kind, how to read it, the directions and the buttons.
#[pyclass(name = "c_command", module = "arika.rules")]
struct PyCommand(Command);

#[pymethods]
impl PyCommand {
    #[new]
    fn new(row: Vec<u32>) -> PyResult<Self> {
        Command::new(&row)
            .map(Self)
            .ok_or_else(|| wrong("a command needs a step"))
    }

    fn reset(&mut self) {
        self.0.reset();
    }

    /// The buttons in the frame in which it is complete, else 0.
    fn step(&mut self, pad: PyRef<'_, PyPad>) -> u32 {
        self.0.step(&pad.0)
    }

    #[getter]
    fn m_left(&self) -> usize {
        self.0.left()
    }

    #[getter]
    fn m_time(&self) -> u32 {
        self.0.time
    }

    #[getter]
    fn m_strength(&self) -> u32 {
        self.0.strength
    }

    #[setter]
    fn set_m_strength(&mut self, strength: u32) {
        self.0.strength = strength;
    }

    #[getter]
    fn m_buttons(&self) -> u32 {
        self.0.buttons
    }

    #[setter]
    fn set_m_buttons(&mut self, buttons: u32) {
        self.0.buttons = buttons;
    }
}

#[pyfunction]
fn strength(buttons: u32) -> u32 {
    commands::strength(buttons)
}

#[pyfunction]
fn grown(frames: Frames, much: f64, frame: f64) -> f64 {
    limbs::grown(frames, much, frame)
}

/// How long, high and wide bones are, where it is not 1.
#[pyfunction(name = "limbs")]
fn longer<'py>(
    py: Python<'py>,
    number: i64,
    motion: Key,
    frame: f64,
) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    for (bone, size) in limbs::limbs(number, motion, frame) {
        out.set_item(bone, tuple(size))?;
    }
    Ok(out)
}

/// The motions of a fighter in which limbs grow.
#[pyfunction]
fn limb_motions(number: i64) -> Vec<Key> {
    limbs::motions(number)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyPad>()?;
    module.add_class::<PyCommand>()?;
    module.add_function(wrap_pyfunction!(strength, module)?)?;
    module.add_function(wrap_pyfunction!(grown, module)?)?;
    module.add_function(wrap_pyfunction!(longer, module)?)?;
    module.add_function(wrap_pyfunction!(limb_motions, module)?)
}
