//! `arika_rules::buttons`, added to what moves.
use arika_rules::buttons::{Buttons, Presses, Seen};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

use crate::commands::PyPad;
use crate::mover::PyMover;

/// Something that moves and that somebody has buttons for.
#[pyclass(name = "c_steered", extends = PyMover, subclass, module = "arika.rules")]
pub struct PySteered(Buttons);

impl PySteered {
    /// Without any button held.
    pub fn idle(moves: PyMover) -> PyClassInitializer<Self> {
        PyClassInitializer::from(moves).add_subclass(Self(Buttons::default()))
    }
}

#[pymethods]
impl PySteered {
    #[new]
    #[pyo3(signature = (*_args, **_names))]
    fn new(
        py: Python<'_>,
        _args: &Bound<'_, PyTuple>,
        _names: Option<&Bound<'_, PyDict>>,
    ) -> PyResult<PyClassInitializer<Self>> {
        Ok(Self::idle(PyMover::still(py)?))
    }

    /// Keep what the camera makes of the buttons, for near and far.
    fn read(&mut self, buttons: u32, mirrored: bool, away: bool, mut pad: PyRefMut<'_, PyPad>) {
        self.0.read(buttons, mirrored, away);
        let (near, far) = self.0.seen[0];
        pad.0.step(buttons, [near, self.0.near, far, self.0.far]);
    }

    /// Newest first: those seen from near and from far.
    #[getter]
    fn m_seen(&self) -> Vec<Seen> {
        self.0.seen.to_vec()
    }

    #[setter]
    fn set_m_seen(&mut self, seen: [Seen; 3]) {
        self.0.seen = seen;
    }

    /// By where the opponent is, seen from near and from far.
    #[getter]
    fn m_buttons(&self) -> u32 {
        self.0.near
    }

    #[getter]
    fn m_turned(&self) -> u32 {
        self.0.far
    }

    /// For how many frames only ahead was held.
    #[getter]
    fn m_forward(&self) -> u32 {
        self.0.forward
    }

    #[getter]
    fn m_mashed(&self) -> i64 {
        self.0.mashed
    }

    #[setter]
    fn set_m_mashed(&mut self, mashed: i64) {
        self.0.mashed = mashed;
    }

    /// Newly pressed of these, as far as left and right go.
    fn pressed(&self, buttons: u32) -> u32 {
        self.0.pressed(buttons)
    }

    /// 0x1D8310: both pressed, at most a frame apart.
    fn both(&self, buttons: u32) -> bool {
        self.0.both(buttons)
    }

    fn holds(&self, button: u32) -> bool {
        self.0.seen[0].0 & button != 0
    }

    /// 0x1D8F40: back, then ahead, with guard held by then.
    fn asks_to_catch(&self) -> bool {
        self.0.catches()
    }

    fn forget_taps(&mut self) {
        self.0.forget_taps();
    }

    /// 0x1DC530: the state of the dash that the buttons ask for.
    fn asked_dash(&self) -> Option<i64> {
        self.0.dash()
    }

    /// 0x1E2810: the state before a jump of who stands on the ground.
    fn asked_jump(&self) -> Option<i64> {
        self.0.jump()
    }

    /// 0x1E3D00: the state of a walk, to an opponent who is far or not.
    fn asked_walk(&self, far: bool) -> Option<i64> {
        self.0.walk(far)
    }
}

/// 0x2D3730: how many buttons of a list were pressed, in their order.
#[pyclass(name = "c_presses", module = "arika.rules")]
struct PyPresses(Presses);

#[pymethods]
impl PyPresses {
    /// Directions count as seen from near, or from far.
    #[new]
    #[pyo3(signature = (*buttons, far = false))]
    fn new(buttons: Vec<u32>, far: bool) -> Self {
        Self(Presses {
            buttons,
            far,
            count: 0,
        })
    }

    fn step(&mut self, seen: [Seen; 3]) {
        self.0.step(&seen);
    }

    #[getter]
    fn m_count(&self) -> usize {
        self.0.count
    }

    #[setter]
    fn set_m_count(&mut self, count: usize) {
        self.0.count = count;
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PySteered>()?;
    module.add_class::<PyPresses>()
}
