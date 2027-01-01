//! `arika_rules::blows`, played by a `c_fighter` of Python.
//!
//! What a blow asks of its fighter goes to the Python object, by the name that
//! it has there. That ends as soon as the whole fighter is in Rust.
use std::sync::{Arc, Mutex};

use arika_rules::blows::{self, Actor, Channel, Shout, Sword};
use arika_rules::script::Script;
use arika_rules::space::Point;
use arika_rules::strings;
use pyo3::call::PyCallArgs;
use pyo3::conversion::FromPyObjectOwned;
use pyo3::exceptions::PyReferenceError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySet, PyTuple, PyWeakrefReference};

use crate::convert::{numbers, wrong};

/// A fighter, which does not live longer because of its script, and the first
/// thing that went wrong.
struct Fighter {
    who: Py<PyWeakrefReference>,
    wrong: Arc<Mutex<Option<PyErr>>>,
}

impl Fighter {
    /// Once something went wrong nothing else happens until the frame ends.
    fn with<T: Default>(&self, what: impl FnOnce(&Bound<'_, PyAny>) -> PyResult<T>) -> T {
        let is_wrong = || self.wrong.lock().unwrap_or_else(|held| held.into_inner());
        if is_wrong().is_some() {
            return T::default();
        }
        let done = Python::attach(|py| {
            let who = self.who.bind(py).upgrade();
            what(&who.ok_or_else(|| PyReferenceError::new_err("the fighter is gone"))?)
        });
        done.unwrap_or_else(|error| {
            *is_wrong() = Some(error);
            T::default()
        })
    }

    fn get<T: Default + for<'py> FromPyObjectOwned<'py>>(&self, name: &str) -> T {
        self.with(|who| who.getattr(name)?.extract().map_err(Into::into))
    }

    fn set<T: for<'py> IntoPyObject<'py>>(&self, name: &str, value: T) {
        self.with(|who| who.setattr(name, value));
    }

    fn call<T: Default + for<'py> FromPyObjectOwned<'py>>(
        &self,
        name: &str,
        with: impl for<'py> PyCallArgs<'py>,
    ) -> T {
        self.with(|who| who.call_method1(name, with)?.extract().map_err(Into::into))
    }

    /// For what gives nothing back that counts.
    fn tell(&self, name: &str, with: impl for<'py> PyCallArgs<'py>) {
        self.with(|who| who.call_method1(name, with).map(|_| ()));
    }

    fn action<T: Default + for<'py> FromPyObjectOwned<'py>>(&self, name: &str) -> T {
        self.with(|who| {
            let action = who.getattr("m_action")?;
            action.getattr(name)?.extract().map_err(Into::into)
        })
    }

    fn place(&self, name: &str) -> Point {
        self.with(|who| numbers(&who.getattr(name)?))
    }

    fn set_place(&self, name: &str, place: Point) {
        self.with(|who| who.setattr(name, PyList::new(who.py(), place)?));
    }
}

impl Actor for Fighter {
    fn number(&self) -> i64 {
        self.with(|who| who.getattr("m_moves")?.getattr("m_number")?.extract())
    }

    fn ends(&self, kind: usize) -> i64 {
        self.with(|who| {
            who.getattr("m_moves")?
                .getattr("m_ends")?
                .get_item(kind)?
                .extract()
        })
    }

    fn frame(&self) -> i64 {
        self.action("frame")
    }

    fn part(&self) -> i64 {
        self.action("m_index")
    }

    fn is_finished(&self) -> bool {
        self.action("m_finished")
    }

    fn play(&self, slot: i64, index: usize, blend: f64) {
        self.tell("play", (slot, index, blend));
    }

    fn advance(&self) {
        self.tell("advance", ());
    }

    fn drift(&self) {
        self.tell("drift", ());
    }

    fn halt(&self) {
        self.tell("halt", ());
    }

    fn face(&self) {
        self.tell("face", ());
    }

    fn turn(&self, most: f64) {
        self.tell("turn", (most,));
    }

    fn turn_by(&self, angle: f64) {
        self.tell("turn_by", (angle,));
    }

    fn turn_round(&self) {
        self.tell("turn_round", ());
    }

    fn spin(&self) {
        self.tell("spin", ());
    }

    fn angle(&self) -> f64 {
        self.get("m_angle")
    }

    fn ahead(&self) -> Point {
        self.call::<(f64, f64, f64)>("ahead", ()).into()
    }

    fn aside(&self) -> f64 {
        self.call("aside", ())
    }

    fn toward_opponent(&self, widest: Option<f64>) -> Point {
        self.call("toward_opponent", (widest,))
    }

    fn jump_ahead(&self, far: f64) {
        self.tell("jump_ahead", (far,));
    }

    fn follow_motion(&self, part: f64, angle: f64) {
        self.tell("follow_motion", (part, angle));
    }

    fn lands(&self, hovered: bool) -> bool {
        self.call("lands", (hovered,))
    }

    fn come_to_rest(&self) {
        self.tell("come_to_rest", ());
    }

    fn enter(&self, state: i64) {
        self.tell("enter", (state,));
    }

    fn goes_on_with(&self, kind: i64) -> bool {
        self.call("goes_on_with", (kind,))
    }

    fn stance(&self) -> i64 {
        self.get("m_stance")
    }

    fn set_stance(&self, stance: i64) {
        self.set("m_stance", stance);
    }

    fn is_grounded(&self) -> bool {
        self.get("m_grounded")
    }

    fn speed(&self) -> Point {
        self.place("m_speed")
    }

    fn set_speed(&self, speed: Point) {
        self.set_place("m_speed", speed);
    }

    fn drag(&self) -> Point {
        self.place("m_drag")
    }

    fn set_drag(&self, drag: Point) {
        self.set_place("m_drag", drag);
    }

    fn set_pull(&self, pull: Point) {
        self.set_place("m_pull", pull);
    }

    fn set_still(&self, still: bool) {
        self.set("m_still", still);
    }

    fn set_careful(&self, careful: bool) {
        self.set("m_careful", careful);
    }

    fn set_forgets(&self, forgets: bool) {
        self.set("m_forgets", forgets);
    }

    fn set_whistling(&self, whistling: bool) {
        self.set("m_whistling", whistling);
    }

    fn set_free(&self, free: bool) {
        self.set("m_free", free);
    }

    fn set_level(&self, level: i64) {
        self.set("m_level", level);
    }

    fn tumble(&self) -> f64 {
        self.get("m_tumble")
    }

    fn set_tumble(&self, angle: f64) {
        self.set("m_tumble", angle);
    }

    fn holds(&self, button: u32) -> bool {
        self.call("holds", (button,))
    }

    fn pressed(&self, buttons: u32) -> u32 {
        self.call("pressed", (buttons,))
    }

    fn forward(&self) -> i64 {
        self.get("m_forward")
    }

    fn expect(&self, lists: &[&[u32]], far: &[usize]) {
        self.with(|who| {
            let lists = lists.iter().map(|list| PyTuple::new(who.py(), *list));
            let lists = lists.collect::<PyResult<Vec<_>>>()?;
            let how = PyDict::new(who.py());
            how.set_item("far", far.to_vec())?;
            let lists = PyTuple::new(who.py(), lists)?;
            who.call_method("expect", lists, Some(&how)).map(|_| ())
        });
    }

    /// None are left to count once the blow is over.
    fn count(&self, list: usize) -> usize {
        self.with(|who| {
            let lists = who.getattr("m_presses")?;
            if list >= lists.len()? {
                return Ok(0);
            }
            lists.get_item(list)?.getattr("m_count")?.extract()
        })
    }

    fn forget_presses(&self) {
        self.with(|who| {
            for list in who.getattr("m_presses")?.try_iter()? {
                list?.setattr("m_count", 0)?;
            }
            Ok(())
        });
    }

    fn sound(&self, number: i64, channel: Channel) {
        let channel = match channel {
            Channel::Common => "common",
            Channel::Own => "own",
            Channel::Voice => "voice",
        };
        self.tell("sound", (number, channel));
    }

    fn shout(&self, what: Shout) {
        self.tell("shout", (what as i64,));
    }

    fn has_sword(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_sword")?.is_none()))
    }

    fn sword(&self, what: Sword, frame: i64) {
        self.tell("sword", (what as i64, frame));
    }

    fn set_fan(&self, open: bool) {
        self.set("m_fan", open);
    }

    fn set_left_hand_off(&self, off: bool) {
        self.with(|who| who.setattr("m_hands_off", PySet::new(who.py(), off.then_some("L"))?));
    }

    fn shoot(&self, heavy: bool) {
        self.tell("shoot", (i64::from(heavy),));
    }

    fn first_hit(&self) -> Option<i64> {
        self.with(|who| {
            let hits = who.call_method0("hits")?;
            if hits.len()? == 0 {
                return Ok(None);
            }
            hits.get_item(0)?.getattr("m_first")?.extract().map(Some)
        })
    }
}

/// A move that goes on by one frame with each `next`.
#[pyclass(name = "c_script", frozen, weakref, module = "arika.rules")]
struct PyScript {
    script: Mutex<Script>,
    wrong: Arc<Mutex<Option<PyErr>>>,
}

#[pymethods]
impl PyScript {
    fn __iter__(me: PyRef<'_, Self>) -> PyRef<'_, Self> {
        me
    }

    /// None at the end, which stops an iteration.
    fn __next__(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        let mut script = self
            .script
            .try_lock()
            .map_err(|_| wrong("a script cannot go on within itself"))?;
        let is_over = script.step();
        let error = self.wrong.lock().ok().and_then(|mut error| error.take());
        match error {
            Some(error) => Err(error),
            None => Ok((!is_over).then(|| py.None())),
        }
    }
}

/// 0x1CD1B0: the blow that a fighter begins now. What comes before its first
/// frame happens with the first `next`.
#[pyfunction]
fn blow(fighter: &Bound<'_, PyAny>, was_dashing: bool) -> PyResult<PyScript> {
    let wrong = Arc::new(Mutex::new(None));
    let who = Fighter {
        who: PyWeakrefReference::new(fighter)?.unbind(),
        wrong: wrong.clone(),
    };
    Ok(PyScript {
        script: Mutex::new(Script::new(blows::blow(who, was_dashing))),
        wrong,
    })
}

/// The lists of buttons of the string that a light or heavy blow begins, and
/// what its other blows play; or None.
#[pyfunction]
#[allow(clippy::type_complexity)]
fn string(number: i64, heavy: bool) -> Option<(Vec<Vec<u32>>, Vec<(i64, usize)>)> {
    let row = strings::string(number, heavy)?;
    let lists = row.lists.iter().map(|list| list.to_vec()).collect();
    let plays = row.blows.iter().filter_map(|blow| blow.0);
    Some((lists, plays.map(|(add, index, _)| (add, index)).collect()))
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyScript>()?;
    module.add_function(wrap_pyfunction!(blow, module)?)?;
    module.add_function(wrap_pyfunction!(string, module)?)
}
