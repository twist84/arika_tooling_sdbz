//! `arika_rules::computer` for a `c_fighter`, with the numbers that
//! `arika/fight/native_computer_data.py` has.
use std::cell::Cell;
use std::sync::Arc;

use arika_rules::computer::{self, swings, Computer, Danger, Plays, Tables};
use arika_rules::space::Point;
use pyo3::exceptions::PyReferenceError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

use crate::convert::{numbers, wrong};
use crate::shots::Link;

/// A hit of Python, which is the same one or not.
#[derive(Clone)]
struct Same(Arc<Py<PyAny>>);

impl PartialEq for Same {
    fn eq(&self, other: &Self) -> bool {
        self.0.is(&*other.0)
    }
}

type Seen = Danger<Same>;

fn danger(hit: &Bound<'_, PyAny>, with_near: bool) -> PyResult<Seen> {
    let near = if with_near {
        hit.getattr("m_near")?.extract()?
    } else {
        0.0
    };
    Ok(Danger {
        flags: hit.getattr("m_flags")?.extract()?,
        height: hit.getattr("m_height")?.extract()?,
        near,
        hit: Same(Arc::new(hit.clone().unbind())),
    })
}

/// The fighter that is played, how skilled who plays it is, and its luck. What
/// went wrong first is raised at the end.
struct Played<'py> {
    who: Bound<'py, PyAny>,
    chance: Option<Bound<'py, PyAny>>,
    skill: i64,
    error: Cell<Option<PyErr>>,
}

impl<'py> Played<'py> {
    fn done<T: Default>(&self, what: impl FnOnce(&Bound<'py, PyAny>) -> PyResult<T>) -> T {
        let before = self.error.take();
        if before.is_some() {
            self.error.set(before);
            return T::default();
        }
        what(&self.who).unwrap_or_else(|error| {
            self.error.set(Some(error));
            T::default()
        })
    }

    fn whole(&self, name: &str) -> i64 {
        self.done(|who| who.getattr(name)?.extract())
    }

    fn is(&self, name: &str) -> bool {
        self.done(|who| who.getattr(name)?.is_truthy())
    }

    fn check(&self) -> PyResult<()> {
        self.error.take().map_or(Ok(()), Err)
    }
}

impl Plays for Played<'_> {
    type Hit = Same;

    fn state(&self) -> i64 {
        self.whole("m_state")
    }

    fn health(&self) -> i64 {
        self.whole("m_health")
    }

    fn position(&self) -> Point {
        self.done(|who| numbers(&who.getattr("m_position")?))
    }

    fn opponent_position(&self) -> Point {
        self.done(|who| numbers(&who.getattr("m_other")?.getattr("m_position")?))
    }

    fn is_stopped(&self) -> bool {
        self.whole("m_stop") > 0
    }

    fn is_held(&self) -> bool {
        self.is("m_held")
    }

    fn has_connected(&self) -> bool {
        self.is("m_connected")
    }

    fn is_walled(&self) -> bool {
        self.done(|who| Ok(!who.getattr("m_side")?.is_none()))
    }

    fn has_touched(&self) -> bool {
        self.is("m_touched")
    }

    fn is_farthest(&self) -> bool {
        self.is("m_farthest")
    }

    fn stands(&self) {
        self.done(|who| who.call_method1("enter", (0,)).map(|_| ()));
    }

    fn blow(&self) -> Option<Seen> {
        /// It looks at no more than these.
        const MOST: usize = 16;
        self.done(|who| {
            let other = who.getattr("m_other")?;
            if !swings(other.getattr("m_state")?.extract()?) {
                return Ok(None);
            }
            let hits = other.call_method0("hits")?;
            let now: usize = other.getattr("m_hit")?.extract()?;
            let which = now.max(other.getattr("m_level")?.extract()?);
            if which >= hits.len()?.min(MOST) {
                return Ok(None);
            }
            danger(&hits.get_item(which)?, false).map(Some)
        })
    }

    fn skill(&self) -> i64 {
        self.skill
    }

    fn chance(&self) -> i64 {
        self.done(|who| match &self.chance {
            Some(chance) => chance.call0()?.extract(),
            None => {
                let random = who.py().import("random")?;
                random.call_method1("randrange", (1 << 15,))?.extract()
            }
        })
    }
}

/// Of a fighter, and of a round with so many seconds.
fn tables(py: Python<'_>, number: Option<i64>, seconds: Option<f64>) -> PyResult<Tables> {
    let data = py.import("arika.fight.native_computer_data")?;
    let all = |name: &str| data.getattr(name);
    let limits: Vec<Vec<i64>> = all("SECONDS_LEFT")?.extract()?;
    let found = limits
        .iter()
        .find(|row| seconds.is_some_and(|seconds| seconds <= row[0] as f64));
    let mut tables = Tables {
        states: all("STATES")?.extract()?,
        waits: all("WAITS")?.extract()?,
        sooner: all("SOONER")?.extract()?,
        ways: all("WAYS")?.extract()?,
        health_left: all("HEALTH_LEFT")?.extract()?,
        rises: all("RISES")?.extract()?,
        escapes: all("ESCAPES")?.extract()?,
        seconds_left: found.or(limits.last()).cloned().unwrap_or_default(),
        ..Tables::default()
    };
    let Some(number) = number else {
        return Ok(tables);
    };
    let own = |name: &str| all(name)?.get_item(number);
    let kinds = ["SCRIPTS", "FOLLOWS", "RISING", "SEEN", "CALLED"];
    for (scripts, name) in tables.scripts.iter_mut().zip(kinds) {
        let rows: Vec<Vec<i64>> = own(name)?.extract()?;
        *scripts = rows.into_iter().map(Arc::from).collect();
    }
    tables.choices = own("CHOICES")?.extract()?;
    tables.follow_choices = own("FOLLOW_CHOICES")?.extract()?;
    tables.rise_choices = own("RISE_CHOICES")?.extract()?;
    tables.seen_choices = own("SEEN_CHOICES")?.extract()?;
    tables.rise_chances = own("RISE_CHANCES")?.extract()?;
    tables.seen_chances = own("SEEN_CHANCES")?.extract()?;
    tables.follow_chances = own("FOLLOW_CHANCES")?.extract()?;
    tables.guard_chances = own("GUARD_CHANCES")?.extract()?;
    Ok(tables)
}

/// Who plays a fighter. The class that comes from it tells by `m_skill` how
/// well, and begins with `plays`.
#[pyclass(name = "c_brain", subclass, module = "arika.rules")]
#[derive(Default)]
struct PyBrain {
    /// Not there while it thinks: then others may still tell it something.
    computer: Option<Computer<Same>>,
    fighter: Option<Link>,
    chance: Option<Py<PyAny>>,
    /// For so many frames it guards whatever comes.
    #[pyo3(get, set)]
    m_careful: i64,
    /// The special move that it wants now: its number, which of its commands,
    /// and the buttons.
    #[pyo3(get, set)]
    m_order: Option<(i64, i64, i64)>,
}

fn played<'py>(me: &Bound<'py, PyBrain>) -> PyResult<Played<'py>> {
    let py = me.py();
    let skill: Option<i64> = me.getattr("m_skill")?.extract()?;
    let brain = me.try_borrow()?;
    let who = brain.fighter.as_ref().and_then(|link| link.get(py));
    Ok(Played {
        who: who.ok_or_else(|| PyReferenceError::new_err("the fighter is gone"))?,
        chance: brain.chance.as_ref().map(|chance| chance.bind(py).clone()),
        skill: skill.unwrap_or(0),
        error: Cell::new(None),
    })
}

/// Ask the computer something while it does not think.
fn asks<T>(
    me: &Bound<'_, PyBrain>,
    what: impl FnOnce(&Computer<Same>, &Played<'_>) -> T,
) -> PyResult<T> {
    let played = played(me)?;
    let brain = me.try_borrow()?;
    let computer = brain.computer.as_ref();
    let out = what(
        computer.ok_or_else(|| wrong("it plays nobody, or thinks"))?,
        &played,
    );
    played.check()?;
    Ok(out)
}

impl PyBrain {
    fn of(&self) -> PyResult<&Computer<Same>> {
        let computer = self.computer.as_ref();
        computer.ok_or_else(|| wrong("it plays nobody, or thinks"))
    }
}

#[pymethods]
impl PyBrain {
    #[new]
    #[pyo3(signature = (*_args, **_names))]
    fn new(_args: &Bound<'_, PyTuple>, _names: Option<&Bound<'_, PyDict>>) -> Self {
        Self::default()
    }

    /// Whom it plays, as which of the ten opponents, and how many seconds a
    /// round has; `chance` gives numbers below 0x8000.
    #[pyo3(signature = (fighter, rank, seconds, chance = None))]
    fn plays(
        &mut self,
        fighter: &Bound<'_, PyAny>,
        rank: usize,
        seconds: Option<f64>,
        chance: Option<Py<PyAny>>,
    ) -> PyResult<()> {
        let moves = fighter.getattr_opt("m_moves")?;
        let number = moves.map(|moves| moves.getattr("m_number")?.extract());
        let tables = tables(fighter.py(), number.transpose()?, seconds)?;
        self.computer = Some(Computer::new(Arc::new(tables), rank));
        self.fighter = Some(Link::weak(fighter));
        self.chance = chance;
        Ok(())
    }

    /// Each frame, also those in which it stands still after a hit.
    fn rest(&mut self) {
        self.m_careful = (self.m_careful - 1).max(0);
    }

    /// 0x1CA080: the buttons it holds now. `shots` are hits of the opponent
    /// and where they are.
    #[pyo3(signature = (seconds = None, shots = None))]
    fn step(
        me: &Bound<'_, Self>,
        seconds: Option<f64>,
        shots: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<u32> {
        let played = played(me)?;
        let mut near = Vec::new();
        for shot in shots
            .into_iter()
            .flat_map(|shots| shots.try_iter())
            .flatten()
        {
            let shot = shot?;
            let hit = shot.get_item(0)?;
            if !hit.is_none() {
                near.push((danger(&hit, true)?, numbers(&shot.get_item(1)?)?));
            }
        }
        let computer = me.try_borrow_mut()?.computer.take();
        let mut computer = computer.ok_or_else(|| wrong("it plays nobody"))?;
        let buttons = computer.step(&played, seconds, &near);
        let mut brain = me.try_borrow_mut()?;
        brain.m_order = computer.order;
        brain.computer = Some(computer);
        drop(brain);
        played.check()?;
        Ok(buttons)
    }

    /// 0x1CA310: does it guard what comes now, if it has a guard?
    fn tries_to_guard(me: &Bound<'_, Self>) -> PyResult<bool> {
        let careful = me.try_borrow()?.m_careful > 0;
        asks(me, |computer, one| computer.guards(one, careful))
    }

    fn is_lucky(me: &Bound<'_, Self>) -> PyResult<bool> {
        asks(me, |computer, one| computer.is_lucky(one))
    }

    /// 0x1DD254: the state in which it gets up.
    fn rises(me: &Bound<'_, Self>) -> PyResult<i64> {
        asks(me, |computer, one| computer.rises(one))
    }

    /// 0x1F485C: the state in which it is on its feet at once.
    fn escapes(me: &Bound<'_, Self>) -> PyResult<i64> {
        asks(me, |computer, one| computer.escapes(one))
    }

    /// Of its scripts: which kind, how far, the step, what it keeps in mind,
    /// the danger, and which kind called another one.
    #[getter]
    fn m_kind(&self) -> PyResult<usize> {
        Ok(self.of()?.kind)
    }

    #[getter]
    fn m_phase(&self) -> PyResult<i64> {
        Ok(self.of()?.phase as i64)
    }

    #[getter]
    fn m_step(&self) -> PyResult<i64> {
        Ok(self.of()?.step)
    }

    #[getter]
    fn m_flags(&self) -> PyResult<i64> {
        Ok(self.of()?.flags)
    }

    #[getter]
    fn m_danger(&self) -> PyResult<usize> {
        Ok(self.of()?.danger)
    }

    #[getter]
    fn m_caller(&self) -> PyResult<usize> {
        Ok(self.of()?.caller)
    }
}

/// How many numbers a step of a script has, with its own.
#[pyfunction]
fn step_length(step: i64) -> usize {
    computer::length_of(step)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyBrain>()?;
    module.add_function(wrap_pyfunction!(step_length, module)?)
}
