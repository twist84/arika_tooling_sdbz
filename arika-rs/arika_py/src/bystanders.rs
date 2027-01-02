//! `c_bystander_rules`: what those who watch a match do is in
//! `arika_rules::bystanders`; the classes of Python tell their files and how
//! large they are.
use std::cell::Cell;

use arika_rules::bystanders::{Announcer, Body, Chance, Popo, Walk};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

/// A chooser of Python, like `random`. What went wrong first is raised at the
/// end.
struct Chooser<'py> {
    it: Bound<'py, PyAny>,
    error: Cell<Option<PyErr>>,
}

impl Chooser<'_> {
    fn done<T: Default>(&self, what: impl FnOnce() -> PyResult<T>) -> T {
        let before = self.error.take();
        if before.is_some() {
            self.error.set(before);
            return T::default();
        }
        what().unwrap_or_else(|error| {
            self.error.set(Some(error));
            T::default()
        })
    }
}

impl Chance for Chooser<'_> {
    fn random(&mut self) -> f64 {
        self.done(|| self.it.call_method0("random")?.extract())
    }

    fn below(&mut self, count: i64) -> i64 {
        self.done(|| self.it.call_method1("randrange", (count,))?.extract())
    }
}

enum Kind {
    Popo(Popo),
    Announcer(Announcer),
}

#[pyclass(module = "arika.rules", name = "c_bystander_rules", subclass)]
pub struct PyBystander {
    kind: Option<Kind>,
    body: Body,
    chooser: Option<Py<PyAny>>,
}

#[pymethods]
impl PyBystander {
    #[new]
    #[pyo3(signature = (*_args, **_kwargs))]
    fn new(_args: &Bound<'_, PyTuple>, _kwargs: Option<&Bound<'_, PyDict>>) -> Self {
        PyBystander {
            kind: None,
            body: Body::new([0.0; 3], ""),
            chooser: None,
        }
    }

    /// Which one it is, and what draws for it.
    fn rules(&mut self, kind: &str, chooser: Py<PyAny>) -> PyResult<()> {
        let (kind, body) = match kind {
            "popo" => {
                let (it, body) = Popo::new();
                (Kind::Popo(it), body)
            }
            "announcer" => {
                let (it, body) = Announcer::new();
                (Kind::Announcer(it), body)
            }
            _ => return Err(PyValueError::new_err(format!("no bystander {kind}"))),
        };
        (self.kind, self.body, self.chooser) = (Some(kind), body, Some(chooser));
        Ok(())
    }

    /// A thing of the stage broke: the name of its whole half.
    fn broke(&mut self, _name: &str) {}

    /// One frame; `places` are those of the fighters.
    fn step(&mut self, py: Python<'_>, places: Vec<[f64; 3]>) -> PyResult<()> {
        let Some(chooser) = &self.chooser else {
            return Ok(());
        };
        let mut chance = Chooser {
            it: chooser.bind(py).clone(),
            error: Cell::new(None),
        };
        match &mut self.kind {
            Some(Kind::Popo(it)) => it.step(&mut self.body),
            Some(Kind::Announcer(it)) => it.step(&mut self.body, &places, &mut chance),
            None => {}
        }
        chance.error.take().map_or(Ok(()), Err)
    }

    #[getter]
    fn m_position(&self) -> (f64, f64, f64) {
        let [x, y, z] = self.body.position;
        (x, y, z)
    }

    #[getter]
    fn m_rotation(&self) -> (f64, f64, f64, f64) {
        let [x, y, z, w] = self.body.rotation;
        (x, y, z, w)
    }

    #[getter]
    fn m_motion(&self) -> &'static str {
        self.body.motion
    }

    #[getter]
    fn m_seconds(&self) -> f64 {
        self.body.seconds
    }

    #[getter]
    fn m_shown(&self) -> f64 {
        self.body.shown
    }

    /// What carries it: nothing.
    #[getter]
    fn m_within(&self) -> Option<Py<PyAny>> {
        None
    }

    #[getter]
    fn m_chooser(&self, py: Python<'_>) -> Option<Py<PyAny>> {
        self.chooser.as_ref().map(|one| one.clone_ref(py))
    }

    #[getter]
    fn m_state(&self) -> Option<&'static str> {
        match &self.kind {
            Some(Kind::Announcer(it)) => Some(match it.state {
                Walk::Choose => "choose",
                Walk::Stands => "stands",
                Walk::Strolls => "strolls",
                Walk::Startled => "startled",
                Walk::Flees => "flees",
                Walk::Aside => "aside",
                Walk::Returns => "returns",
            }),
            _ => None,
        }
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyBystander>()
}
