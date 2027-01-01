//! `arika_rules::script`: the blows, the homing attack and the reactions.
use std::future::Future;
use std::sync::Mutex;

use arika_rules::reactions::{self, Cause, Hit};
use arika_rules::script::Script;
use arika_rules::{blows, homing, specials, strings, throws};
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::actor::{Fighter, Trouble};
use crate::convert::wrong;

/// A move that goes on by one frame with each `next`. What comes before its
/// first frame happens with the first one.
#[pyclass(name = "c_script", frozen, weakref, module = "arika.rules")]
struct PyScript {
    script: Mutex<Script>,
    trouble: Trouble,
}

impl PyScript {
    fn new<F: Future<Output = ()> + Send + 'static>(
        fighter: &Bound<'_, PyAny>,
        steps: impl FnOnce(Fighter) -> F,
    ) -> PyResult<Self> {
        let trouble = Trouble::default();
        let who = Fighter::new(fighter, trouble.clone())?;
        Ok(Self {
            script: Mutex::new(Script::new(steps(who))),
            trouble,
        })
    }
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
        self.trouble.check()?;
        Ok((!is_over).then(|| py.None()))
    }
}

/// 0x1CD1B0: the blow that a fighter begins now.
#[pyfunction]
fn blow(fighter: &Bound<'_, PyAny>, was_dashing: bool) -> PyResult<PyScript> {
    PyScript::new(fighter, |one| blows::blow(one, was_dashing))
}

/// The homing attack, light or heavy.
#[pyfunction]
fn home(fighter: &Bound<'_, PyAny>, heavy: bool) -> PyResult<PyScript> {
    PyScript::new(fighter, |one| homing::home(one, heavy))
}

/// It is broken off, or thrown off a guard if `heavy` tells which one.
#[pyfunction]
fn home_off(fighter: &Bound<'_, PyAny>, heavy: Option<bool>) -> PyResult<PyScript> {
    match heavy {
        Some(heavy) => PyScript::new(fighter, |one| homing::thrown_off(one, heavy)),
        None => PyScript::new(fighter, homing::break_off),
    }
}

/// What is not there counts as 0.
fn hit(from: &Bound<'_, PyAny>) -> PyResult<Hit> {
    let of = |name: &str| -> PyResult<i64> {
        from.getattr_opt(name)?
            .map_or(Ok(0), |value| value.extract())
    };
    Ok(Hit {
        push: of("m_push")? as usize,
        stun: of("m_stun")? as usize,
        block: of("m_block")? as usize,
        launch: of("m_launch")? as usize,
        rise: of("m_rise")?,
        turn: of("m_turn")?,
        flags: of("m_flags")?,
    })
}

/// 0x1CC220: the reaction to a hit from an angle, or to what came before: then
/// `cause` is what follows or how hard it is, and `more` the damage.
#[pyfunction]
fn react_to(
    fighter: &Bound<'_, PyAny>,
    kind: i64,
    cause: &Bound<'_, PyAny>,
    more: f64,
) -> PyResult<PyScript> {
    let cause = if cause.is_none() {
        Cause::Then(None, more)
    } else if let Ok(then) = cause.extract() {
        Cause::Then(Some(then), more)
    } else {
        Cause::Hit(hit(cause)?, more)
    };
    PyScript::new(fighter, |one| reactions::hit(one, kind, cause))
}

/// The push against a guard.
#[pyfunction]
fn guarded(fighter: &Bound<'_, PyAny>, blow: &Bound<'_, PyAny>, angle: f64) -> PyResult<PyScript> {
    let blow = hit(blow)?;
    PyScript::new(fighter, |one| reactions::guarded(one, blow, angle))
}

/// The other states of who was hit, or bats blasts back. `slot` is the motion
/// in which one lay there.
#[pyfunction]
fn react(fighter: &Bound<'_, PyAny>, state: i64, slot: i64) -> PyResult<PyScript> {
    PyScript::new(fighter, |one| reactions::react(one, state, slot))
}

/// Reaching out for the opponent, and one of the two throws of each fighter.
#[pyfunction]
fn grab(fighter: &Bound<'_, PyAny>) -> PyResult<PyScript> {
    PyScript::new(fighter, throws::grab)
}

#[pyfunction]
fn throw(fighter: &Bound<'_, PyAny>) -> PyResult<PyScript> {
    PyScript::new(fighter, throws::throw)
}

/// Whoever holds it moves it.
#[pyfunction]
fn held(fighter: &Bound<'_, PyAny>) -> PyResult<PyScript> {
    PyScript::new(fighter, throws::held)
}

/// A special move, or None if it is not here yet.
#[pyfunction]
fn special(fighter: &Bound<'_, PyAny>, kind: i64, heavy: bool) -> PyResult<Option<PyScript>> {
    specials::has(kind)
        .then(|| PyScript::new(fighter, |one| specials::special(one, kind, heavy)))
        .transpose()
}

/// Whether the special move of that number is here.
#[pyfunction]
fn has_special(kind: i64) -> bool {
    specials::has(kind)
}

/// 0x1CB7C0: where one points who is turned head over heels by `tumble`.
#[pyfunction]
fn nose(angle: f64, tumble: f64) -> (f64, f64, f64) {
    homing::nose(angle, tumble).into()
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
    let homes = PyDict::new(module.py());
    homes.set_item("close", homing::CLOSE)?;
    homes.set_item("wind up", homing::WIND_UP)?;
    homes.set_item("nearest", homing::NEAREST)?;
    homes.set_item("leap", homing::LEAP)?;
    homes.set_item("lost", homing::LOST)?;
    homes.set_item("shaken off", homing::SHAKEN_OFF)?;
    homes.set_item("longest", homing::LONGEST)?;
    module.add("HOMING", homes)?;
    module.add("PUSHES", reactions::PUSHES.to_vec())?;
    module.add("GUARD_PUSHES", reactions::GUARD_PUSHES.to_vec())?;
    module.add("STUNS", reactions::STUNS.to_vec())?;
    module.add("GUARD_STUNS", reactions::GUARD_STUNS.to_vec())?;
    module.add("LAUNCHES", reactions::LAUNCHES.to_vec())?;
    module.add("BOUNCING", reactions::BOUNCING.to_vec())?;
    module.add_function(wrap_pyfunction!(blow, module)?)?;
    module.add_function(wrap_pyfunction!(home, module)?)?;
    module.add_function(wrap_pyfunction!(home_off, module)?)?;
    module.add_function(wrap_pyfunction!(react_to, module)?)?;
    module.add_function(wrap_pyfunction!(react, module)?)?;
    module.add_function(wrap_pyfunction!(guarded, module)?)?;
    module.add_function(wrap_pyfunction!(nose, module)?)?;
    module.add_function(wrap_pyfunction!(grab, module)?)?;
    module.add_function(wrap_pyfunction!(special, module)?)?;
    module.add_function(wrap_pyfunction!(has_special, module)?)?;
    module.add_function(wrap_pyfunction!(throw, module)?)?;
    module.add_function(wrap_pyfunction!(held, module)?)?;
    let strikes = throws::STRIKES.map(|one| {
        let place = (one.along, one.up, one.turn, one.plays, one.frame);
        let sent = (one.rise, one.speed, one.pull, one.turns_round, one.its);
        (place, sent)
    });
    module.add("STRIKES", strikes.to_vec())?;
    module.add_function(wrap_pyfunction!(string, module)?)
}
