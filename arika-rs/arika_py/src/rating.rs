//! `c_rating`: how well somebody plays the original game; the rules are in
//! `arika_rules::rating`, the chance comes from a chooser of Python.
use arika_rules::rating::{self, Rating};
use pyo3::prelude::*;
use pyo3::types::PyTuple;

/// How well somebody has played, for the skill of who fights it.
#[pyclass(module = "arika.rules", name = "c_rating")]
pub struct PyRating {
    rating: Rating,
    chooser: Py<PyAny>,
}

/// One of `values`, as the chooser picks it.
fn pick(chooser: &Bound<'_, PyAny>, values: &[i64]) -> PyResult<i64> {
    chooser
        .call_method1("choice", (values.to_vec(),))?
        .extract()
}

#[pymethods]
impl PyRating {
    /// 0x1C9790
    #[new]
    #[pyo3(signature = (level = rating::LEVELS[1], chooser = None))]
    fn new(py: Python<'_>, level: i64, chooser: Option<Py<PyAny>>) -> PyResult<Self> {
        let chooser = match chooser {
            Some(chooser) => chooser,
            None => py.import("random")?.into_any().unbind(),
        };
        Ok(PyRating {
            rating: Rating::new(level),
            chooser,
        })
    }

    /// 0x1C9830
    #[pyo3(signature = (stronger = false))]
    fn begin_match(&mut self, stronger: bool) {
        self.rating.begin_match(stronger);
    }

    /// 0x1C9930: the first one after a defeat is easier.
    fn begin_round(&mut self) {
        self.rating.begin_round();
    }

    /// 0x1C9960
    fn step(&mut self) {
        self.rating.step();
    }

    fn add(&mut self, points: i64) {
        self.rating.add(points);
    }

    /// 0x1C9B30
    fn lost_round(&mut self, py: Python<'_>) -> PyResult<()> {
        let chooser = self.chooser.bind(py);
        let mut error = None;
        self.rating.lost_round(|values| {
            pick(chooser, values).unwrap_or_else(|e| {
                error = Some(e);
                0
            })
        });
        error.map_or(Ok(()), Err)
    }

    /// 0x1C9C20, 0x1C9820
    fn won(&mut self, py: Python<'_>) -> PyResult<()> {
        let chooser = self.chooser.bind(py);
        let chance = chooser.call_method0("random")?.extract::<f64>()?;
        let mut error = None;
        self.rating.won(
            || chance,
            |values| {
                pick(chooser, values).unwrap_or_else(|e| {
                    error = Some(e);
                    0
                })
            },
        );
        error.map_or(Ok(()), Err)
    }

    /// 0x1C9B90: easier each time that somebody continues.
    fn goes_on(&mut self, times: i64) {
        self.rating.goes_on(times);
    }

    #[getter]
    fn m_chooser(&self, py: Python<'_>) -> Py<PyAny> {
        self.chooser.clone_ref(py)
    }

    #[getter]
    fn m_least(&self) -> i64 {
        self.rating.least
    }

    #[getter]
    fn m_most(&self) -> i64 {
        self.rating.most
    }

    #[getter]
    fn m_base(&self) -> i64 {
        self.rating.base
    }

    #[getter]
    fn m_now(&self) -> i64 {
        self.rating.now
    }

    #[getter]
    fn m_less(&self) -> i64 {
        self.rating.less
    }

    #[getter]
    fn m_more(&self) -> i64 {
        self.rating.more
    }

    #[getter]
    fn m_skill(&self) -> i64 {
        self.rating.skill
    }

    #[getter]
    fn m_frames(&self) -> i64 {
        self.rating.frames
    }

    #[getter]
    fn m_eased(&self) -> bool {
        self.rating.eased
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();
    for (name, values) in [
        ("LEVELS", &rating::LEVELS[..]),
        ("LEAST", &rating::LEAST),
        ("MOST", &rating::MOST),
        ("CONTINUED", &rating::CONTINUED),
        ("LOST_ROUND", &rating::LOST_ROUND),
        ("WON_MATCH", &rating::WON_MATCH),
    ] {
        module.add(name, PyTuple::new(py, values)?)?;
    }
    module.add_class::<PyRating>()
}
