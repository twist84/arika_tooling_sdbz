//! `c_bystander_rules`: what those who watch a match do is in
//! `arika_rules::bystanders`; the classes of Python tell their files and how
//! large they are.
use std::cell::Cell;

use arika_rules::bystanders::{
    Announcer, Body, Bubbles, Chance, Chiaotzu, Flight, Hopping, Matrix, Namekian, Oolong, Popo,
    Satan, Suppaman, Upa, Upas, Walk,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyRange, PyTuple};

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

    fn choose(&mut self, count: usize) -> usize {
        self.done(|| {
            let range = PyRange::new(self.it.py(), 0, count as isize)?;
            self.it.call_method1("choice", (range,))?.extract()
        })
    }
}

enum Kind {
    Popo(Popo),
    Announcer(Announcer),
    Upa(Upa),
    Namekian(Namekian),
    Chiaotzu(Chiaotzu),
    Satan(Satan),
    Suppaman(Suppaman),
    Oolong(Oolong),
    Bubbles(Bubbles),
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
    fn rules(&mut self, py: Python<'_>, kind: &str, chooser: Py<PyAny>) -> PyResult<()> {
        let mut chance = Chooser {
            it: chooser.bind(py).clone(),
            error: Cell::new(None),
        };
        let (kind, body) = match kind {
            "upa" => {
                let (it, body) = Upa::new(&mut chance);
                (Kind::Upa(it), body)
            }
            "suppaman" => {
                let (it, body) = Suppaman::new();
                (Kind::Suppaman(it), body)
            }
            "oolong" => {
                let (it, body) = Oolong::new();
                (Kind::Oolong(it), body)
            }
            "bubbles" => {
                let (it, body) = Bubbles::new();
                (Kind::Bubbles(it), body)
            }
            "satan" => {
                let (it, body) = Satan::new();
                (Kind::Satan(it), body)
            }
            "chiaotzu" => {
                let (it, body) = Chiaotzu::new(&mut chance);
                (Kind::Chiaotzu(it), body)
            }
            "namekian" => {
                let (it, body) = Namekian::new();
                (Kind::Namekian(it), body)
            }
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
        if let Some(error) = chance.error.take() {
            return Err(error);
        }
        (self.kind, self.body, self.chooser) = (Some(kind), body, Some(chooser));
        Ok(())
    }

    /// A thing of the stage broke: the name of its whole half.
    fn broke(&mut self, py: Python<'_>, name: &str) -> PyResult<()> {
        match &mut self.kind {
            Some(Kind::Satan(it)) => it.broke(&mut self.body, name),
            Some(Kind::Suppaman(it)) => it.broke(&mut self.body, name),
            Some(Kind::Oolong(it)) => {
                let Some(chooser) = &self.chooser else {
                    return Ok(());
                };
                let mut chance = Chooser {
                    it: chooser.bind(py).clone(),
                    error: Cell::new(None),
                };
                it.broke(&mut self.body, name, &mut chance);
                return chance.error.take().map_or(Ok(()), Err);
            }
            _ => {}
        }
        Ok(())
    }

    /// Where Mr. Satan still runs to.
    #[getter]
    fn m_flees(&self) -> Vec<(f64, f64, f64)> {
        match &self.kind {
            Some(Kind::Satan(it)) => it.flees.iter().map(|&[x, y, z]| (x, y, z)).collect(),
            _ => Vec::new(),
        }
    }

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
            Some(Kind::Upa(it)) => it.step(&mut self.body, &places, &mut chance),
            Some(Kind::Namekian(it)) => it.step(&mut self.body, &places, &mut chance),
            Some(Kind::Chiaotzu(it)) => it.step(&mut self.body, &places, &mut chance),
            Some(Kind::Satan(it)) => it.step(&mut self.body, &places, &mut chance),
            Some(Kind::Suppaman(it)) => it.step(&mut self.body),
            Some(Kind::Bubbles(it)) => it.step(&mut self.body, &places, &mut chance),
            Some(Kind::Oolong(it)) => it.step(&mut self.body, &places, &mut chance),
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

    /// What carries Bubbles: the planet, in rows; nothing for the others.
    fn within(&self) -> Option<Matrix> {
        match &self.kind {
            Some(Kind::Bubbles(it)) => Some(it.within),
            _ => None,
        }
    }

    /// `ball`: how far the planet of Bubbles is from where the file puts it.
    fn carry_rows(&mut self, ball: Matrix) {
        if let Some(Kind::Bubbles(it)) = &mut self.kind {
            it.carry(ball);
        }
    }

    /// Where Bubbles is in the world.
    fn place_of(&self) -> Option<[f64; 3]> {
        match &self.kind {
            Some(Kind::Bubbles(it)) => Some(it.place(&self.body)),
            _ => None,
        }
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
            Some(Kind::Suppaman(it)) => Some(match it.state {
                Flight::Away => "away",
                Flight::Jumps => "jumps",
                Flight::Poses => "poses",
                Flight::Starts => "starts",
                Flight::Flies => "flies",
            }),
            Some(Kind::Bubbles(it)) => Some(match it.state {
                Hopping::Sits => "sits",
                Hopping::Hops => "hops",
                Hopping::Leaves => "leaves",
                Hopping::Runs => "runs",
            }),
            Some(Kind::Upa(it)) => Some(match it.state {
                Upas::Watches => "watches",
                Upas::Jumps => "jumps",
                Upas::Runs => "runs",
            }),
            _ => None,
        }
    }

    /// Where the Namekian was last.
    #[getter]
    fn m_at(&self) -> Option<usize> {
        match &self.kind {
            Some(Kind::Namekian(it)) => Some(it.at),
            Some(Kind::Chiaotzu(it)) => Some(it.at),
            _ => None,
        }
    }
}

/// What the tests and the ELF tell of them.
fn table<'py>(py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    let one = |pairs: &[(&str, Py<PyAny>)]| -> PyResult<Bound<'py, PyDict>> {
        let it = PyDict::new(py);
        for (key, value) in pairs {
            it.set_item(key, value)?;
        }
        Ok(it)
    };
    let any = |value: Bound<'py, PyAny>| value.unbind();
    out.set_item(
        "popo",
        one(&[
            ("FAR", any(Popo::FAR.into_pyobject(py)?.into_any())),
            ("HIGH", any(Popo::HIGH.into_pyobject(py)?.into_any())),
        ])?,
    )?;
    out.set_item(
        "announcer",
        one(&[
            ("FAR", any(Announcer::FAR.into_pyobject(py)?.into_any())),
            ("AWAY", any(Announcer::AWAY.into_pyobject(py)?.into_any())),
            (
                "STROLLS",
                any(Announcer::STROLLS.into_pyobject(py)?.into_any()),
            ),
        ])?,
    )?;
    out.set_item(
        "upa",
        one(&[
            ("MIDDLE", any(PyTuple::new(py, Upa::MIDDLE)?.into_any())),
            ("FAR", any(Upa::FAR.into_pyobject(py)?.into_any())),
        ])?,
    )?;
    let choices: Vec<&str> = Namekian::CHOICES
        .iter()
        .flat_map(|(motion, count)| std::iter::repeat_n(*motion, *count))
        .collect();
    let way: Vec<Bound<'py, PyTuple>> = Namekian::WAY
        .iter()
        .map(|one| PyTuple::new(py, one))
        .collect::<PyResult<_>>()?;
    out.set_item(
        "namekian",
        one(&[
            ("WAY", any(PyTuple::new(py, way)?.into_any())),
            (
                "STANDS",
                any(Namekian::STANDS.into_pyobject(py)?.into_any()),
            ),
            (
                "LOOKS_ON",
                any(Namekian::LOOKS_ON.into_pyobject(py)?.into_any()),
            ),
            ("WALKS", any(Namekian::WALKS.into_pyobject(py)?.into_any())),
            (
                "STARTLED",
                any(Namekian::STARTLED.into_pyobject(py)?.into_any()),
            ),
            ("CHOICES", any(PyTuple::new(py, choices)?.into_any())),
        ])?,
    )?;
    let way: Vec<Bound<'py, PyTuple>> = Chiaotzu::WAY
        .iter()
        .map(|one| PyTuple::new(py, one))
        .collect::<PyResult<_>>()?;
    out.set_item(
        "chiaotzu",
        one(&[
            ("WAY", any(PyTuple::new(py, way)?.into_any())),
            (
                "CHEERS",
                any(PyTuple::new(py, Chiaotzu::CHEERS)?.into_any()),
            ),
        ])?,
    )?;
    let deeds: Vec<Bound<'py, PyTuple>> = Satan::DEEDS
        .iter()
        .map(|one| {
            PyTuple::new(
                py,
                [
                    one.0.into_pyobject(py)?.into_any(),
                    one.1.into_pyobject(py)?.into_any(),
                    one.2.into_pyobject(py)?.into_any(),
                ],
            )
        })
        .collect::<PyResult<_>>()?;
    let choices: Vec<Bound<'py, PyTuple>> = Satan::CHOICES
        .iter()
        .enumerate()
        .flat_map(|(at, count)| std::iter::repeat_n(deeds[at].clone(), *count))
        .collect();
    let havens: Vec<Bound<'py, PyTuple>> = Satan::HAVENS
        .iter()
        .map(|one| PyTuple::new(py, one))
        .collect::<PyResult<_>>()?;
    out.set_item(
        "satan",
        one(&[
            ("PLACE", any(PyTuple::new(py, Satan::PLACE)?.into_any())),
            ("PLANE", any(Satan::PLANE.into_pyobject(py)?.into_any())),
            ("HAVENS", any(PyTuple::new(py, havens)?.into_any())),
            ("LAUGHS", any(deeds[0].clone().into_any())),
            ("BOASTS", any(deeds[1].clone().into_any())),
            ("OTHER", any(deeds[2].clone().into_any())),
            ("CHOICES", any(PyTuple::new(py, choices)?.into_any())),
        ])?,
    )?;
    out.set_item(
        "suppaman",
        one(&[
            ("PLACE", any(PyTuple::new(py, Suppaman::PLACE)?.into_any())),
            ("BOX", any(Suppaman::BOX.into_pyobject(py)?.into_any())),
        ])?,
    )?;
    let does: Vec<Bound<'py, PyTuple>> = Oolong::DOES
        .iter()
        .map(|one| {
            PyTuple::new(
                py,
                [
                    one.0.into_pyobject(py)?.into_any(),
                    one.1.into_pyobject(py)?.into_any(),
                    one.2.into_pyobject(py)?.into_any(),
                ],
            )
        })
        .collect::<PyResult<_>>()?;
    out.set_item(
        "oolong",
        one(&[
            ("PLACE", any(PyTuple::new(py, Oolong::PLACE)?.into_any())),
            ("DOES", any(PyTuple::new(py, does)?.into_any())),
        ])?,
    )?;
    Ok(out)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("BYSTANDERS", table(module.py())?)?;
    module.add_class::<PyBystander>()
}
