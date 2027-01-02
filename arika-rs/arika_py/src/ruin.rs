//! `c_ruin_rules`: the rules of stage 5 are in `arika_rules::ruin`; the
//! `c_ruin` of Python finds the pieces in the file, and moves them.
use arika_rules::ruin::{self, Piece, Ruin};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

/// How much of stage 5 broke, and how its ground rises in the ruins.
#[pyclass(module = "arika.rules", name = "c_ruin_rules", subclass)]
pub struct PyRuin {
    ruin: Ruin,
    chooser: Option<Py<PyAny>>,
}

#[pymethods]
impl PyRuin {
    #[new]
    #[pyo3(signature = (*_args, **_kwargs))]
    fn new(_args: &Bound<'_, PyTuple>, _kwargs: Option<&Bound<'_, PyDict>>) -> Self {
        PyRuin {
            ruin: Ruin::new(Vec::new()),
            chooser: None,
        }
    }

    /// The pieces that rise, in their order: name, how high its place is,
    /// and the piece below it; and what draws when the earth trembles.
    fn rules(&mut self, pieces: Vec<(String, f64, Option<String>)>, chooser: Py<PyAny>) {
        let pieces = pieces
            .into_iter()
            .map(|(name, high, above)| Piece { name, high, above })
            .collect();
        self.ruin = Ruin::new(pieces);
        self.chooser = Some(chooser);
    }

    fn restart(&mut self) {
        self.ruin.restart();
    }

    fn broke(&mut self, handler: i64) {
        self.ruin.broke(handler);
    }

    fn ruined(&self) -> bool {
        self.ruin.is_ruined()
    }

    /// 0x26F830: one frame in the ruins; returns how the earth trembles.
    fn step(&mut self, py: Python<'_>, fights: bool) -> PyResult<Vec<(i64, f64)>> {
        let mut error = None;
        let chooser = self.chooser.as_ref().map(|one| one.bind(py).clone());
        let wait = || {
            let drawn = chooser
                .as_ref()
                .map(|one| one.call_method1("randrange", (60,))?.extract::<i64>());
            drawn.unwrap_or(Ok(0)).unwrap_or_else(|e| {
                error = Some(e);
                0
            })
        };
        let quakes = self.ruin.step(fights, wait);
        error.map_or(Ok(quakes), Err)
    }

    /// By their names, how far below their places those are that are not up
    /// yet.
    fn lows(&self) -> Vec<(String, f64)> {
        self.ruin.lows()
    }

    #[getter]
    fn m_count(&self) -> i64 {
        self.ruin.count
    }

    #[setter]
    fn set_m_count(&mut self, count: i64) {
        self.ruin.count = count;
    }

    #[getter]
    fn m_group(&self) -> i64 {
        self.ruin.group
    }

    #[setter]
    fn set_m_group(&mut self, group: i64) {
        self.ruin.group = group;
    }

    #[getter]
    fn m_wait(&self) -> i64 {
        self.ruin.wait
    }

    #[getter]
    fn m_time(&self) -> f32 {
        self.ruin.time
    }

    #[getter]
    fn m_up(&self) -> f64 {
        self.ruin.up
    }

    /// How high the place of each piece is, by its name.
    #[getter]
    fn m_high<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        for piece in &self.ruin.pieces {
            out.set_item(&piece.name, piece.high)?;
        }
        Ok(out)
    }

    #[getter]
    fn m_chooser(&self, py: Python<'_>) -> Option<Py<PyAny>> {
        self.chooser.as_ref().map(|one| one.clone_ref(py))
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();
    let rises = ruin::RISES
        .iter()
        .map(|(starts, lasts, numbers)| {
            PyTuple::new(
                py,
                [
                    starts.into_pyobject(py)?.into_any(),
                    lasts.into_pyobject(py)?.into_any(),
                    PyTuple::new(py, *numbers)?.into_any(),
                ],
            )
        })
        .collect::<PyResult<Vec<_>>>()?;
    module.add("RISES", PyTuple::new(py, rises)?)?;
    module.add("RUINED", ruin::RUINED)?;
    module.add("ALWAYS", ruin::ALWAYS)?;
    module.add("NOW_AND_THEN", ruin::NOW_AND_THEN)?;
    module.add("RISEN", ruin::RISEN)?;
    let counts = PyDict::new(py);
    for handler in 0..32 {
        let count = ruin::counts(handler);
        if count != 0 {
            counts.set_item(handler, count)?;
        }
    }
    module.add("COUNTS", counts)?;
    module.add_class::<PyRuin>()
}
