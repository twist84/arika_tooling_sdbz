//! `arika_rules::actor`, as a `c_fighter` of Python answers it.
//!
//! What a script asks of its fighter goes to the Python object, by the name
//! that it has there. That ends as soon as the whole fighter is in Rust.
use std::sync::{Arc, Mutex, PoisonError};

use arika_rules::actor::{
    Actor, Beam, Blow, Channel, Face, Glow, Happens, News, Next, Out, Question, Shot, Shout, Sword,
    With,
};
use arika_rules::buttons::GUARD;
use arika_rules::hits;
use arika_rules::mover::Mover;
use arika_rules::space::Point;
use pyo3::call::PyCallArgs;
use pyo3::conversion::FromPyObjectOwned;
use pyo3::exceptions::PyReferenceError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFrozenSet, PyList, PySet, PyTuple, PyWeakrefReference};

use crate::convert::{numbers, tuple};
use crate::mover::PyMover;

/// What went wrong first in a script.
#[derive(Clone, Default)]
pub struct Trouble(Arc<Mutex<Option<PyErr>>>);

impl Trouble {
    pub fn is_there(&self) -> bool {
        self.0.lock().is_ok_and(|error| error.is_some())
    }

    pub fn set(&self, error: PyErr) {
        *self.0.lock().unwrap_or_else(PoisonError::into_inner) = Some(error);
    }

    /// Raise it, once.
    pub fn check(&self) -> PyResult<()> {
        let error = self.0.lock().ok().and_then(|mut error| error.take());
        error.map_or(Ok(()), Err)
    }
}

const HIT: i64 = 36;
const GUARDED: i64 = 44;
/// What `m_sparks` has: a flash of a hit, or an effect.
const EFFECT: &str = "effect";
/// What everybody has at first.
const HEALTH: f64 = 250.0;
/// The place of that among the colours of a fighter.
const CHARGED: i64 = 4;

/// A fighter, which does not live longer because of its script.
pub struct Fighter {
    who: Py<PyWeakrefReference>,
    trouble: Trouble,
}

fn next_state(py: Python<'_>, next: Next) -> PyResult<Py<PyAny>> {
    Ok(match next {
        Next::State(state) => state.into_pyobject(py)?.into_any().unbind(),
        Next::With(state, what) => (state, what).into_pyobject(py)?.into_any().unbind(),
        Next::Hit(kind, then, damage) => {
            let reaction = (HIT, (kind, then, damage));
            reaction.into_pyobject(py)?.into_any().unbind()
        }
    })
}

/// What of a hit counts for the fighters of Python.
#[pyclass(name = "c_blow", frozen, module = "arika.rules")]
struct PyBlow(Blow);

#[pymethods]
impl PyBlow {
    #[getter]
    fn m_damage(&self) -> i64 {
        self.0.damage
    }

    #[getter]
    fn m_flags(&self) -> i64 {
        self.0.flags
    }
}

/// What is not there counts as 0.
pub fn blow(hit: &Bound<'_, PyAny>) -> PyResult<Blow> {
    let of = |name: &str| -> PyResult<i64> {
        hit.getattr_opt(name)?
            .map_or(Ok(0), |value| value.extract())
    };
    let balls = hit.getattr_opt("m_spheres")?;
    Ok(Blow {
        id: hit.as_ptr() as usize,
        first: of("m_first")?,
        last: of("m_last")?,
        damage: of("m_damage")?,
        flags: of("m_flags")?,
        spark: of("m_spark")?,
        reward: of("m_reward")?,
        kind: of("m_kind")?,
        sound: of("m_sound")?,
        breaks: of("m_breaks")?,
        stop: of("m_stop")?,
        has_balls: balls.map_or(Ok(false), |balls| balls.is_truthy())?,
    })
}

fn blows(hits: &Bound<'_, PyAny>) -> PyResult<Vec<Blow>> {
    hits.try_iter()?.map(|hit| blow(&hit?)).collect()
}

/// Of a stop: which way that side faces, and its flags.
pub fn stopped(on: &Bound<'_, PyAny>) -> PyResult<Option<(Point, i64)>> {
    if on.is_none() {
        return Ok(None);
    }
    let normal = on.getattr_opt("m_normal")?;
    let flags = on.getattr_opt("m_flags")?;
    Ok(Some((
        normal.map_or(Ok([0.0, 1.0, 0.0]), |normal| numbers(&normal))?,
        flags.map_or(Ok(0), |flags| flags.extract())?,
    )))
}

/// A state, or that and what it is begun with.
fn as_state(wanted: &Bound<'_, PyAny>) -> PyResult<(i64, Option<Held>)> {
    match wanted.cast::<PyTuple>() {
        Ok(both) => {
            let with = both.get_item(1).ok().map(Held::of);
            Ok((both.get_item(0)?.extract()?, with))
        }
        Err(_) => Ok((wanted.extract()?, None)),
    }
}

/// What happens when a hand or a blow of a fighter reaches the opponent.
#[pyclass(name = "c_happening", frozen, module = "arika.rules")]
struct PyHappening {
    happens: Happens<Fighter>,
    who: Fighter,
}

#[pymethods]
impl PyHappening {
    /// Called with whom it reached, or with nothing.
    #[pyo3(signature = (*_who))]
    fn __call__(&self, _who: &Bound<'_, PyTuple>) -> PyResult<()> {
        (self.happens)(&self.who);
        self.who.trouble.check()
    }
}

/// What a fighter asks before it chooses what to do.
#[pyclass(name = "c_question", frozen, module = "arika.rules")]
struct PyQuestion {
    question: Question<Fighter>,
    who: Fighter,
}

#[pymethods]
impl PyQuestion {
    fn __call__(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        let next = (self.question)(&self.who);
        self.who.trouble.check()?;
        next.map(|next| next_state(py, next)).transpose()
    }
}

impl Clone for Fighter {
    fn clone(&self) -> Self {
        Python::attach(|py| Self {
            who: self.who.clone_ref(py),
            trouble: self.trouble.clone(),
        })
    }
}

impl Fighter {
    pub fn new(who: &Bound<'_, PyAny>, trouble: Trouble) -> PyResult<Self> {
        Ok(Self {
            who: PyWeakrefReference::new(who)?.unbind(),
            trouble,
        })
    }

    /// Once something went wrong nothing else happens until the frame ends.
    fn with<T: Default>(&self, what: impl FnOnce(&Bound<'_, PyAny>) -> PyResult<T>) -> T {
        if self.trouble.is_there() {
            return T::default();
        }
        let done = Python::attach(|py| {
            let who = self.who.bind(py).upgrade();
            what(&who.ok_or_else(|| PyReferenceError::new_err("the fighter is gone"))?)
        });
        done.unwrap_or_else(|error| {
            self.trouble.set(error);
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
    fn calls(&self, name: &str, with: impl for<'py> PyCallArgs<'py>) {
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

/// Something of Python that a script keeps, or nothing if that went wrong.
#[derive(Clone, Default)]
pub struct Held(Option<Arc<Py<PyAny>>>);

impl Held {
    pub fn of(what: Bound<'_, PyAny>) -> Self {
        Self(Some(Arc::new(what.unbind())))
    }
}

/// As Python has it; a record by where it is.
fn plain(py: Python<'_>, what: With) -> PyResult<Py<PyAny>> {
    Ok(match what {
        With::Whole(value) | With::Record(value) => value.into_pyobject(py)?.into_any().unbind(),
        With::Part(value) => value.into_pyobject(py)?.into_any().unbind(),
        With::Is(value) => value.into_pyobject(py)?.to_owned().into_any().unbind(),
        With::Turns([x, y, z]) => (x, y, z).into_pyobject(py)?.into_any().unbind(),
        With::Records([one, two]) => (one, two).into_pyobject(py)?.into_any().unbind(),
        With::Name(name) => name.into_pyobject(py)?.into_any().unbind(),
    })
}

impl Fighter {
    /// Which way something that stopped it faces, and its flags.
    fn side(&self, name: &str) -> Option<(Point, i64)> {
        self.with(|who| stopped(&who.getattr(name)?))
    }

    fn keep_as(&self, name: &str, what: &Held) {
        if let Some(what) = &what.0 {
            self.with(|who| who.setattr(name, what.bind(who.py())));
        }
    }

    fn held<T: Default>(
        &self,
        what: &Held,
        then: impl FnOnce(&Bound<'_, PyAny>) -> PyResult<T>,
    ) -> T {
        self.with(|who| match &what.0 {
            Some(what) => then(what.bind(who.py())),
            None => Ok(T::default()),
        })
    }
}

impl Actor for Fighter {
    type Held = Held;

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
        self.calls("play", (slot, index, blend));
    }

    fn advance_by(&self, speed: f64) {
        self.calls("advance", (speed,));
    }

    fn drift(&self) {
        self.calls("drift", ());
    }

    fn halt(&self) {
        self.calls("halt", ());
    }

    fn face(&self) {
        self.calls("face", ());
    }

    fn turn(&self, most: f64) {
        self.calls("turn", (most,));
    }

    fn turn_by(&self, angle: f64) {
        self.calls("turn_by", (angle,));
    }

    fn turn_round(&self) {
        self.calls("turn_round", ());
    }

    fn spin(&self) {
        self.calls("spin", ());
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
        self.calls("jump_ahead", (far,));
    }

    fn follow_motion(&self, part: f64, angle: f64) {
        self.calls("follow_motion", (part, angle));
    }

    fn lands(&self, hovered: bool) -> bool {
        self.call("lands", (hovered,))
    }

    fn come_to_rest(&self) {
        self.calls("come_to_rest", ());
    }

    fn enter(&self, state: i64) {
        self.calls("enter", (state,));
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
            Channel::Cry => "cry",
        };
        self.calls("sound", (number, channel));
    }

    fn shout(&self, what: Shout) {
        self.calls("shout", (what as i64,));
    }

    fn has_sword(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_sword")?.is_none()))
    }

    fn sword(&self, what: Sword, frame: i64) {
        self.calls("sword", (what as i64, frame));
    }

    fn set_fan(&self, open: bool) {
        self.set("m_fan", open);
    }

    fn set_hands_off(&self, which: &str) {
        self.with(|who| {
            let hands = (!which.is_empty()).then_some(which);
            who.setattr("m_hands_off", PySet::new(who.py(), hands)?)
        });
    }

    fn shoot(&self, heavy: bool) {
        self.calls("shoot", (i64::from(heavy),));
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

    fn state(&self) -> i64 {
        self.get("m_state")
    }

    fn has_opponent(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_other")?.is_none()))
    }

    fn opponent(&self) -> (Mover, i64) {
        self.with(|who| {
            let other = who.getattr("m_other")?;
            let mover = other.cast::<PyMover>()?.borrow().mover(who.py())?;
            Ok((mover, other.getattr("m_state")?.extract()?))
        })
    }

    fn mover(&self) -> Mover {
        self.with(|who| who.cast::<PyMover>()?.borrow().mover(who.py()))
    }

    fn follow(&self, slot: i64, index: usize, blend: f64) {
        self.with(|who| {
            let other = who.getattr("m_other")?;
            who.call_method1("follow", (other, slot, index, blend))
                .map(|_| ())
        });
    }

    fn drift_against(&self) {
        self.calls("drift_against", ());
    }

    fn set_angle(&self, angle: f64) {
        self.set("m_angle", angle);
    }

    fn is_walled(&self) -> bool {
        self.get("m_walled")
    }

    fn wall(&self) -> Option<(Point, i64)> {
        self.side("m_side")
    }

    fn slams_on_wall(&self) -> bool {
        hits::slams(self, 0, self.side("m_side"))
    }

    fn slams_on_floor(&self) -> bool {
        hits::slams(self, 1, self.side("m_ground"))
    }

    fn forget_wall_slam(&self) {
        self.with(|who| who.getattr("m_slams")?.set_item(0, false));
    }

    fn set_next(&self, next: Next) {
        self.with(|who| who.setattr("m_next", next_state(who.py(), next)?));
    }

    fn set_after(&self, frames: i64) {
        self.set("m_after", frames);
    }

    fn on_choose(&self, question: Question<Self>) {
        self.with(|who| {
            let asked = Self::new(who, self.trouble.clone())?;
            let question = PyQuestion {
                question,
                who: asked,
            };
            who.setattr("m_next", Py::new(who.py(), question)?)
        });
    }

    fn lock(&self) {
        self.set("m_locked", true);
        self.set("m_since", 0);
    }

    fn has_landed(&self) -> bool {
        self.get("m_landed")
    }

    fn forget_landing(&self) {
        self.set("m_landed", false);
    }

    fn next_hit(&self) -> Option<i64> {
        self.with(|who| {
            let (hits, at) = (who.call_method0("hits")?, who.getattr("m_hit")?);
            let at: usize = at.extract()?;
            if at >= hits.len()? {
                return Ok(None);
            }
            hits.get_item(at)?.getattr("m_first")?.extract().map(Some)
        })
    }

    fn set_count(&self, list: usize, count: usize) {
        self.with(|who| {
            who.getattr("m_presses")?
                .get_item(list)?
                .setattr("m_count", count)
        });
    }

    fn mashed(&self) -> i64 {
        self.get("m_mashed")
    }

    fn set_mashed(&self, mashed: i64) {
        self.set("m_mashed", mashed);
    }

    fn struggles(&self) -> Option<i64> {
        self.with(|who| {
            if who.getattr("m_computer")?.is_none() {
                return Ok(None);
            }
            let rating = who.getattr("m_rating")?;
            let skill: i64 = if rating.is_none() {
                0
            } else {
                rating.getattr("m_skill")?.extract()?
            };
            Ok(Some(2 * (29 - skill)))
        })
    }

    fn health(&self) -> i64 {
        self.get("m_health")
    }

    fn set_health(&self, health: i64) {
        self.set("m_health", health);
    }

    fn lose(&self, damage: f64) {
        self.calls("lose", (damage,));
    }

    fn ki(&self) -> f64 {
        self.get("m_ki")
    }

    fn pay(&self, ki: f64, wait: i64) {
        self.calls("pay", (ki, wait));
    }

    fn super_gauge(&self) -> i64 {
        self.get("m_super")
    }

    fn gain(&self, amount: f64) {
        self.calls("gain", (amount,));
    }

    fn spend(&self, amount: i64) {
        self.calls("spend", (amount,));
    }

    fn combo(&self) -> i64 {
        self.get("m_combo")
    }

    fn weight(&self) -> i64 {
        self.call("weight", ())
    }

    fn lean(&self) -> f64 {
        self.get("m_lean")
    }

    fn drains(&self, count: usize) -> i64 {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            skills.call_method1("drains", (count,))?.extract()
        })
    }

    fn revives(&self) -> bool {
        self.call("revives", ())
    }

    fn eat_bean(&self) {
        self.with(|who| who.getattr("m_skills")?.setattr("m_eaten", true));
    }

    fn keep_safe_for(&self, frames: i64) {
        self.calls("keep_safe", (frames,));
    }

    fn set_unpushed(&self) {
        self.set("m_unpushed", 1);
    }

    fn size(&self) -> f64 {
        self.with(|who| who.getattr("m_moves")?.getattr("m_size")?.extract())
    }

    fn fall(&self) -> f64 {
        self.with(|who| who.getattr("m_moves")?.getattr("m_fall")?.extract())
    }

    /// Of nobody if there is none: then the first thing asked of it fails.
    fn other(&self) -> Self {
        let other =
            self.with(|who| Self::new(&who.getattr("m_other")?, self.trouble.clone()).map(Some));
        other.unwrap_or_else(|| self.clone())
    }

    fn follow_of(&self, who: &Self, slot: i64, index: usize, blend: f64) {
        let other = who.with(|who| Ok(Some(who.clone().unbind())));
        self.with(|me| {
            me.call_method1("follow", (other, slot, index, blend))
                .map(|_| ())
        });
    }

    fn moved(&self) -> Point {
        self.with(|who| numbers(&who.getattr("m_action")?.getattr("m_moved")?))
    }

    fn drift_over(&self) {
        self.calls("drift", (false,));
    }

    fn settle(&self) -> bool {
        self.call("settle", ())
    }

    fn set_position(&self, position: Point) {
        self.set_place("m_position", position);
    }

    fn pull(&self) -> Point {
        self.place("m_pull")
    }

    fn set_rising(&self, rising: bool) {
        self.set("m_rising", rising);
    }

    fn enter_hit(&self, kind: i64, then: Option<i64>, damage: f64) {
        self.calls("enter", (HIT, (kind, then, damage)));
    }

    fn shoot_own(&self, kind: &str) {
        self.with(|who| who.call_method1("shoot", (kind,)).map(|_| ()));
    }

    fn motion_hits(&self) -> Vec<Blow> {
        self.with(|who| blows(&who.call_method0("motion_hits")?))
    }

    fn hits(&self) -> Vec<Blow> {
        self.with(|who| blows(&who.call_method0("hits")?))
    }

    fn seen_frame(&self) -> i64 {
        self.get("m_shown")
    }

    fn set_seen_frame(&self, frame: i64) {
        self.set("m_shown", frame);
    }

    fn is_backward(&self) -> bool {
        self.get("m_backward")
    }

    fn set_backward(&self, backward: bool) {
        self.set("m_backward", backward);
    }

    fn tell_throw(&self) {
        self.calls("tell_throw", ());
    }

    fn thrown_damage(&self, blow: &Blow) -> f64 {
        self.call("thrown_damage", (PyBlow(*blow),))
    }

    fn struck(&self, number: i64) {
        self.calls("struck", (number,));
    }

    fn shaken_by(&self, blow: &Blow) {
        self.calls("shaken_by", (PyBlow(*blow),));
    }

    fn spark(&self, kind: i64, [x, y, z]: Point) {
        self.calls("spark", (kind, (x, y, z)));
    }

    fn reach(&self, of: &Self, bone: &str, [x, y, z]: Point) -> Point {
        let of = of.with(|who| Ok(Some(who.clone().unbind())));
        self.with(|who| numbers(&who.call_method1("reach", (of, bone, (x, y, z)))?))
    }

    fn set_ungrabbed(&self, frames: i64) {
        self.set("m_ungrabbed", frames);
    }

    fn set_slammed(&self) {
        self.set("m_slammed", true);
    }

    fn has_caught(&self) -> bool {
        self.get("m_caught")
    }

    fn forget_catch(&self) {
        self.set("m_caught", false);
    }

    fn set_reaction(&self, kind: i64) {
        self.set("m_reaction", kind);
    }

    fn set_no_way_out(&self, none: bool) {
        self.set("m_no_way_out", none);
    }

    fn sound_of_opponent(&self, number: i64) {
        self.with(|who| {
            let other = who.getattr("m_other")?;
            other.call_method1("sound", (number,)).map(|_| ())
        });
    }

    fn cry(&self, kind: i64) {
        self.calls("cry", (kind,));
    }

    fn shake(&self, kind: i64, strength: f64) {
        self.calls("shake", (kind, strength));
    }

    fn effect(&self, kind: i64, bone: &str, size: f64, group: i64) {
        self.with(|who| {
            who.call_method1("effect", (kind, bone, size, group))
                .map(|_| ())
        });
    }

    fn set_glow(&self, glow: Option<Glow>) {
        self.with(|who| {
            let Some(Glow {
                effect,
                bone,
                out,
                group,
            }) = glow
            else {
                return who.setattr("m_glow", who.py().None());
            };
            match out {
                Out::Far(far) => who.setattr("m_glow", (effect, bone, far, group)),
                Out::At([x, y, z]) => who.setattr("m_glow", (effect, bone, (x, y, z), group)),
            }
        });
    }

    fn flare(&self, effect: &str, bone: &str, [x, y, z]: Point, motion: i64) {
        self.with(|who| {
            let place = who.call_method1("reach", (who, bone, (x, y, z)))?;
            let flare = (effect, (place, who.getattr("m_angle")?, 0.0, 1.0), motion);
            who.getattr("m_flares")?
                .call_method1("append", (flare,))
                .map(|_| ())
        });
    }

    fn tell_dazed(&self, effect: i64) {
        self.with(|who| {
            let news = who.getattr("m_news")?;
            news.call_method1("append", (("dazed", effect),))
                .map(|_| ())
        });
    }

    fn set_trails(&self, trails: bool) {
        self.set("m_trails", trails);
    }

    /// One row of numbers for all: that of Python.
    fn random(&self) -> f64 {
        self.with(|who| who.py().import("random")?.call_method0("random")?.extract())
    }

    fn is_beta(&self) -> bool {
        self.with(|who| {
            let builds = who.py().import("arika.formats.builds")?;
            builds.call_method0("current")?.eq(builds.getattr("BETA")?)
        })
    }

    fn is_computer(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_computer")?.is_none()))
    }

    fn has_changed(&self) -> bool {
        self.action("m_changed")
    }

    fn above(&self) -> f64 {
        self.call("above", ())
    }

    fn aim(&self) -> (f64, f64) {
        self.call("aim", ())
    }

    fn come_to_rest_in(&self, state: i64) {
        self.calls("come_to_rest", (state,));
    }

    fn set_open(&self) {
        self.set("m_open", true);
    }

    fn on_catch(&self, reactions: &[i64], happens: Happens<Self>) {
        self.with(|who| {
            let who_asks = Self::new(who, self.trouble.clone())?;
            let happening = PyHappening {
                happens,
                who: who_asks,
            };
            who.setattr("m_clutch", Py::new(who.py(), happening)?)?;
            who.setattr("m_reaches", PyFrozenSet::new(who.py(), reactions)?)
        });
    }

    fn forget_hand(&self) {
        self.with(|who| who.setattr("m_clutch", who.py().None()));
    }

    fn on_touch(&self, happens: Happens<Self>) {
        self.with(|who| {
            let who_asks = Self::new(who, self.trouble.clone())?;
            let happening = PyHappening {
                happens,
                who: who_asks,
            };
            who.setattr("m_touch", Py::new(who.py(), happening)?)
        });
    }

    fn which_command(&self) -> usize {
        self.with(|who| who.getattr("m_specials")?.call_method0("which")?.extract())
    }

    fn reset_commands(&self) {
        self.with(|who| {
            let specials = who.getattr("m_specials")?;
            specials.call_method0("reset").map(|_| ())
        });
    }

    fn guards(&self) -> bool {
        self.get::<u32>("m_buttons") & GUARD != 0
    }

    fn expects(&self) -> bool {
        self.with(|who| who.getattr("m_presses")?.is_truthy())
    }

    fn give_health(&self, amount: i64) {
        self.with(|who| {
            let why = who.py().None();
            who.call_method1("lose", (amount, why)).map(|_| ())
        });
    }

    fn shouts(&self, which: usize, other: Option<i64>) {
        self.calls("shouts", (which, other.unwrap_or(-1)));
    }

    fn says(&self, which: usize) {
        self.calls("says", (which,));
    }

    fn stop_time(&self, bone: &str) {
        self.with(|who| who.call_method1("stop_time", (bone,)).map(|_| ()));
    }

    fn turn_golden(&self) {
        self.set("m_super_form", true);
    }

    fn flash(&self, effect: &str) {
        self.with(|who| {
            let place = PyList::new(who.py(), self.mover().position)?;
            let flares = who.getattr("m_flares")?;
            flares
                .call_method1("append", ((effect, place),))
                .map(|_| ())
        });
    }

    fn has_other_sword(&self) -> bool {
        self.with(|who| {
            let sword = who.getattr("m_sword")?;
            Ok(!sword.is_none() && sword.getattr("m_other")?.is_truthy()?)
        })
    }

    fn length(&self) -> i64 {
        self.action("length")
    }

    fn opponent_height(&self) -> f64 {
        self.with(|who| {
            let moves = who.getattr("m_other")?.getattr("m_moves")?;
            moves.getattr("m_height")?.extract()
        })
    }

    fn held_hits(&self) -> Held {
        self.with(|who| Ok(Held::of(who.call_method0("hits")?)))
    }

    /// `c_fighter.throw_shot` has the classes and the records.
    fn throw(&self, shot: Shot<Held>) -> Held {
        self.with(|who| {
            let (more, records) = (PyDict::new(who.py()), PyDict::new(who.py()));
            if !shot.look.is_empty() {
                more.set_item("look", shot.look)?;
            }
            for (name, what) in shot.with {
                let to = if matches!(what, With::Record(_) | With::Records(_)) {
                    &records
                } else {
                    &more
                };
                to.set_item(name, plain(who.py(), what)?)?;
            }
            let hits = match shot.hits.and_then(|hits| hits.0) {
                Some(hits) => hits.clone_ref(who.py()),
                None => who.py().None(),
            };
            let ([x, y, z], of) = (shot.offset, (shot.kind, shot.record));
            let from = (shot.bone, (x, y, z), shot.level);
            let thrown = who.call_method1("throw_shot", (of, from, hits, records, more))?;
            Ok(Held::of(thrown))
        })
    }

    fn no_hits(&self) -> Held {
        self.with(|who| Ok(Held::of(PyTuple::empty(who.py()).into_any())))
    }

    fn set_shot(&self, shot: &Held, name: &str, value: With) {
        self.held(shot, |shot| shot.setattr(name, plain(shot.py(), value)?));
    }

    fn shot_is(&self, shot: &Held, name: &str) -> bool {
        self.held(shot, |shot| shot.getattr(name)?.is_truthy())
    }

    fn tell_shot(&self, shot: &Held, what: &str) {
        self.held(shot, |shot| shot.call_method0(what).map(|_| ()));
    }

    fn aim_shot(&self, shot: &Held, record: i64) -> (f64, f64) {
        self.with(|who| match &shot.0 {
            Some(shot) => {
                let shot = shot.bind(who.py());
                who.call_method1("aim_shot", (shot, record))?.extract()
            }
            None => Ok((0.0, 0.0)),
        })
    }

    fn send_shot(&self, shot: &Held, record: i64, aimed: (f64, f64)) {
        if let Some(shot) = &shot.0 {
            self.with(|who| {
                let shot = shot.bind(who.py());
                who.call_method1("send_shot", (shot, record, aimed))
                    .map(|_| ())
            });
        }
    }

    fn let_fly(&self, shot: &Held) {
        self.held(shot, |shot| shot.call_method0("let_fly").map(|_| ()));
    }

    fn carry_fist(&self, shot: &Held) {
        self.held(shot, |shot| shot.call_method0("carry_fist").map(|_| ()));
    }

    fn has_shots(&self) -> bool {
        self.call("waits_for_shots", ())
    }

    fn wait_for(&self, shot: &Held) {
        self.with(|who| {
            let Some(shot) = &shot.0 else {
                return Ok(());
            };
            let out = who.getattr("m_out")?;
            out.call_method1("append", (shot.bind(who.py()),))
                .map(|_| ())
        });
    }

    fn forget_shots(&self) {
        self.with(|who| who.setattr("m_out", PyList::empty(who.py())));
    }

    fn tell_shots(&self) {
        self.with(|who| {
            for shot in who.getattr("m_out")?.try_iter()? {
                shot?.setattr("m_told", true)?;
            }
            Ok(())
        });
    }

    fn held_from_far(&self) -> u32 {
        self.with(|who| who.getattr("m_seen")?.get_item(0)?.get_item(1)?.extract())
    }

    fn is_golden(&self) -> bool {
        self.get("m_super_form")
    }

    fn looks(&self, face: Face, comes: f64, stays: f64, goes: f64) {
        self.calls("makes", (face as i64, comes, stays, goes));
    }

    fn round_ki(&self) {
        self.set("m_ki", f64::from(self.ki() as f32));
    }

    fn boost(&self, which: usize, frames: i64) {
        self.with(|who| who.getattr("m_boosts")?.set_item(which, frames));
    }

    fn has_parried(&self) -> bool {
        self.get("m_parried")
    }

    fn set_armour(&self, kinds: i64) {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            skills.call_method1("armour", (kinds,)).map(|_| ())
        });
    }

    fn held_near(&self) -> u32 {
        self.get("m_buttons")
    }

    fn used_buttons(&self) -> u32 {
        self.with(|who| {
            let used = who.getattr("m_specials")?.getattr("m_used")?;
            used.getattr("m_buttons")?.extract()
        })
    }

    fn change_sword(&self) {
        self.with(|who| who.getattr("m_sword")?.call_method0("change").map(|_| ()));
    }

    fn set_staff(&self, long: Option<f64>) {
        self.set("m_staff", long);
    }

    fn set_arm(&self, bone: &str, angle: f64) {
        self.with(|who| who.setattr("m_arm", (bone, angle)));
    }

    fn set_stretch(&self, long: f64) {
        self.set("m_stretch", long);
    }

    fn has_bones(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_reach")?.is_none()))
    }

    fn look_charged(&self, comes: f64, stays: f64, goes: f64) {
        self.with(|who| {
            let (tint, color) = (who.getattr("m_tint")?, (1.0, 0.5, 0.5, 1.0));
            tint.call_method1("begin", (CHARGED, color, comes, stays, goes))
                .map(|_| ())
        });
    }

    fn look_plain(&self) {
        self.with(|who| {
            let tint = who.getattr("m_tint")?;
            tint.call_method1("end", (CHARGED,)).map(|_| ())
        });
    }

    fn was_once(&self) -> bool {
        self.get("m_once")
    }

    fn set_once(&self) {
        self.set("m_once", true);
    }

    fn set_gliding(&self, glides: bool) {
        self.set("m_glides", glides);
        self.set("m_open", glides);
    }

    fn flare_at(&self, effect: &str, place: Point, motion: Option<i64>) {
        self.with(|who| {
            let (flares, place) = (who.getattr("m_flares")?, PyList::new(who.py(), place)?);
            match motion {
                Some(motion) => flares.call_method1("append", ((effect, place, motion),)),
                None => flares.call_method1("append", ((effect, place),)),
            }
            .map(|_| ())
        });
    }

    fn random_below(&self, end: usize) -> usize {
        self.with(|who| {
            let random = who.py().import("random")?;
            random.call_method1("randrange", (end,))?.extract()
        })
    }

    fn fire(&self, beam: Beam) -> Held {
        self.with(|who| {
            let [x, y, z] = beam.offset;
            let what = (beam.move_kind, beam.heavy, beam.golden);
            let from = (beam.pieces, beam.bone, (x, y, z), beam.level);
            Ok(Held::of(who.call_method1("fire_beam", (what, from))?))
        })
    }

    fn is_gone(&self, shot: &Held) -> bool {
        self.held(shot, |shot| shot.getattr("m_state")?.eq("gone"))
    }

    fn shot_number(&self, shot: &Held, name: &str) -> f64 {
        self.held(shot, |shot| shot.getattr(name)?.extract())
    }

    fn shot_does(&self, shot: &Held, what: &str) -> bool {
        self.held(shot, |shot| shot.call_method0(what)?.is_truthy())
    }

    fn shot_goes(&self, shot: &Held) -> Option<(Point, Point)> {
        self.held(shot, |shot| {
            let place = shot.getattr("m_place")?;
            if place.is_none() {
                return Ok(None);
            }
            let goal = shot.call_method0("goal")?;
            Ok(Some((numbers(&place)?, numbers(&goal)?)))
        })
    }

    fn throw_globe(&self, shot: &Held, record: i64, pitch: f64, power: f64) {
        if let Some(shot) = &shot.0 {
            self.with(|who| {
                let shot = shot.bind(who.py());
                who.call_method1("throw_globe", (shot, record, pitch, power))
                    .map(|_| ())
            });
        }
    }

    fn aim_spirit(&self, shot: &Held) -> Option<f64> {
        if self.is_gone(shot) {
            return None;
        }
        self.held(shot, |shot| {
            if shot.getattr("m_place")?.is_none() {
                return Ok(None);
            }
            shot.call_method0("aim")?.extract().map(Some)
        })
    }

    fn steers_by(&self, record: i64) -> f64 {
        self.call("steers_by", (record,))
    }

    fn ball(&self) -> Option<Held> {
        self.with(|who| {
            let ball = who.getattr("m_ball")?;
            Ok((!ball.is_none()).then(|| Held::of(ball)))
        })
    }

    fn set_ball(&self, ball: &Held) {
        self.keep_as("m_ball", ball);
    }

    fn free_hands(&self) -> Vec<u32> {
        self.call("free_hands", (self.used_buttons(),))
    }

    fn forget_gone_shots(&self) {
        self.calls("forget_gone_shots", ());
    }

    fn forget_question(&self) {
        self.with(|who| who.setattr("m_next", who.py().None()));
    }

    fn strike_again(&self) {
        self.set("m_hit", 0);
        self.set("m_struck", false);
    }

    fn held_from_near(&self) -> u32 {
        self.with(|who| who.getattr("m_seen")?.get_item(0)?.get_item(0)?.extract())
    }

    fn held_from_behind(&self) -> u32 {
        self.get("m_turned")
    }

    fn wear(&self, light: Option<&str>) {
        self.with(|who| who.call_method1("wear", (light,)).map(|_| ()));
    }

    fn step_worn(&self) {
        self.with(|who| who.getattr("m_worn")?.call_method0("step").map(|_| ()));
    }

    fn set_unseen(&self, unseen: bool) {
        self.set("m_unseen", unseen);
    }

    fn set_flesh(&self, shown: bool) {
        self.set("m_flesh", shown);
    }

    fn forget_parry(&self) {
        self.set("m_parried", false);
    }

    fn was_met(&self) -> bool {
        self.get("m_met")
    }

    fn set_changed(&self, quick: i64, bears: i64) {
        self.set("m_quick", quick);
        self.set("m_bears", bears);
    }

    fn set_eye(&self, shot: Shot<Held>) {
        self.with(|who| {
            let eye = who.getattr("m_eye")?;
            if !eye.is_none() {
                eye.call_method0("ends")?;
            }
            Ok(())
        });
        self.keep_as("m_eye", &self.throw(shot));
    }

    fn wave_to_wind(&self) {
        self.set("m_waves", true);
    }

    fn set_house(&self, shot: Shot<Held>) {
        self.keep_as("m_house", &self.throw(shot));
    }

    fn wear_fist(&self, light: &str) {
        self.with(|who| who.call_method1("wear_fist", (light,)).map(|_| ()));
    }

    fn look_still_charged(&self, part: f64) {
        let [red, green, blue, clear] = [1.0, 0.5, 0.5, 1.0].map(|a| a + (1.0 - a) * part);
        self.with(|who| {
            let tint = who.getattr("m_tint")?;
            tint.call_method1("begin", (CHARGED, (red, green, blue, clear)))
                .map(|_| ())
        });
    }

    fn set_tail(&self, [long, bent, raised, left]: [f64; 4]) {
        self.with(|who| who.setattr("m_tail", (long, bent, raised, left)));
    }

    fn add_ki(&self, ki: f64) {
        self.with(|who| {
            let most: f64 = who.getattr("m_most_ki")?.extract()?;
            let now: f64 = who.getattr("m_ki")?.extract()?;
            who.setattr("m_ki", most.min(now + ki))
        });
    }

    fn flare_upright(&self, effect: &str, bone: &str, [x, y, z]: Point, size: f64) {
        self.with(|who| {
            let place = who.call_method1("reach", (who, bone, (x, y, z)))?;
            let flare = (effect, (place, 0.0, 0.0, size), 0);
            who.getattr("m_flares")?
                .call_method1("append", (flare,))
                .map(|_| ())
        });
    }

    fn forget_touch(&self) {
        self.with(|who| who.setattr("m_touch", who.py().None()));
    }

    fn tell(&self, news: News) {
        self.with(|who| {
            let all = who.getattr("m_news")?;
            match news {
                News::Film(number) => all.call_method1("append", (("film", number),)),
                News::Combo(hits) => all.call_method1("append", (("combo", hits),)),
                News::First(gives) => all.call_method1("append", (("first", gives),)),
                News::Hits(hits) => all.call_method1("append", (("hits", hits),)),
                News::Hurt(health, flags) => all.call_method1("append", (("hurt", health, flags),)),
                News::Free => all.call_method1("append", (("free",),)),
                News::Cut => all.call_method1("append", (("cut",),)),
                News::Slow(frames) => all.call_method1("append", (("slow", frames),)),
            }
            .map(|_| ())
        });
    }

    fn is_mirrored(&self) -> bool {
        self.get("m_mirrored")
    }

    fn set_keeps_view(&self, keeps: bool) {
        self.set("m_keeps_view", keeps);
    }

    fn looks_for(&self, command: &[u32]) {
        self.with(|who| who.call_method1("looks_for", (command,)).map(|_| ()));
    }

    fn was_given(&self) -> bool {
        self.call("was_given", ())
    }

    fn skill(&self) -> Option<i64> {
        self.with(|who| {
            let computer = who.getattr("m_computer")?;
            if computer.is_none() {
                return Ok(None);
            }
            computer.getattr("m_skill")?.extract().map(Some)
        })
    }

    fn rated(&self) -> i64 {
        self.with(|who| {
            let rating = who.getattr("m_rating")?;
            if rating.is_none() {
                return Ok(0);
            }
            rating.getattr("m_skill")?.extract()
        })
    }

    fn set_unwalled(&self, unwalled: bool) {
        self.set("m_unwalled", unwalled);
    }

    fn drivers(&self) -> i64 {
        self.get("m_drivers")
    }

    fn set_drivers(&self, drivers: i64) {
        self.set("m_drivers", drivers);
    }

    fn grown(&self) -> f64 {
        self.get("m_grown")
    }

    fn set_grown(&self, grown: f64) {
        self.set("m_grown", grown);
    }

    fn wear_wheel(&self, light: &str) {
        self.with(|who| who.call_method1("wear_wheel", (light,)).map(|_| ()));
    }

    fn turn_wheel(&self, size: f64) {
        self.with(|who| {
            let wheel = who.getattr("m_worn")?;
            if wheel.is_none() {
                return Ok(());
            }
            wheel.call_method0("step")?;
            wheel.setattr("m_size", (1.0, 1.0, size))
        });
    }

    fn wear_cage(&self, look: &str) -> Held {
        self.with(|who| Ok(Held::of(who.call_method1("wear_cage", (look,))?)))
    }

    fn close_cage(&self, ball: &Held) {
        if let Some(ball) = &ball.0 {
            self.with(|who| {
                let ball = ball.bind(who.py());
                who.call_method1("close_cage", (ball,)).map(|_| ())
            });
        }
    }

    fn look_caged(&self, comes: f64) {
        self.with(|who| {
            let (tint, color) = (who.getattr("m_tint")?, (0.973, 0.235, 0.863, 1.0));
            tint.call_method1("begin", (CHARGED, color, comes))
                .map(|_| ())
        });
    }

    fn take_both_swords(&self) {
        self.with(|who| who.getattr("m_sword")?.setattr("m_both", true));
    }

    fn let_go_whip(&self, whip: &Held, long: f64) {
        self.held(whip, |whip| {
            whip.call_method1("let_go", (long,)).map(|_| ())
        });
    }

    fn timer(&self) -> i64 {
        self.get("m_timer")
    }

    fn set_timer(&self, frames: i64) {
        self.set("m_timer", frames);
    }

    fn enter_later(&self, state: i64) {
        self.calls("enter_later", (state,));
    }

    fn answer(&self) -> Option<(i64, Option<Held>)> {
        self.with(|who| {
            let question = who.getattr("m_next")?;
            if !question.is_callable() {
                return Ok(None);
            }
            let answer = question.call0()?;
            if answer.is_none() {
                return Ok(None);
            }
            as_state(&answer).map(Some)
        })
    }

    fn enter_with(&self, state: i64, with: Option<Held>) {
        self.with(|who| {
            let with = with.and_then(|with| with.0);
            let with = with.as_ref().map(|with| with.bind(who.py()));
            who.call_method1("enter", (state, with)).map(|_| ())
        });
    }

    fn go_on(&self) {
        self.with(|who| {
            who.getattr("m_attack")?
                .call_method0("__next__")
                .map(|_| ())
        });
    }

    fn is_stopped(&self) -> bool {
        self.get::<i64>("m_stop") > 0
    }

    fn takes_fresh(&self) -> bool {
        let fresh = self.get("m_fresh");
        if fresh {
            self.set("m_fresh", false);
        }
        fresh
    }

    fn is_free(&self) -> bool {
        self.get("m_free")
    }

    fn is_bound(&self) -> bool {
        self.get("m_jumped") || self.get("m_locked")
    }

    fn began_in_dash(&self) -> bool {
        self.get("m_dashed")
    }

    fn since(&self) -> i64 {
        self.get("m_since")
    }

    fn set_since(&self, frames: i64) {
        self.set("m_since", frames);
    }

    fn is_behind(&self) -> bool {
        self.call("is_behind", ())
    }

    fn bearing(&self) -> f64 {
        self.call("bearing", ())
    }

    fn turning(&self) -> (f64, f64, f64) {
        (self.get("m_target"), self.get("m_left"), self.get("m_way"))
    }

    fn set_turning(&self, target: f64, left: f64, way: f64) {
        self.set("m_target", target);
        self.set("m_left", left);
        self.set("m_way", way);
    }

    fn phase(&self) -> i64 {
        self.get("m_phase")
    }

    fn set_bob(&self, height: f64, phase: i64) {
        self.set("m_bob", height);
        self.set("m_phase", phase);
    }

    fn begin_circle(&self, step: f64) {
        self.calls("begin_circle", (step,));
    }

    fn circle(&self) {
        self.calls("circle", ());
    }

    fn walk_speed(&self, which: usize) -> f64 {
        self.with(|who| {
            let speeds = who.getattr("m_moves")?.getattr("m_speeds")?;
            speeds.get_item(which)?.extract()
        })
    }

    fn jump(&self, which: usize) -> (f64, f64, f64) {
        self.with(|who| {
            let jumps = who.getattr("m_moves")?.getattr("m_jumps")?;
            jumps.get_item(which)?.extract()
        })
    }

    fn is_quick(&self) -> bool {
        self.get::<i64>("m_quick") != 0
    }

    fn is_boosted(&self, which: usize) -> bool {
        self.with(|who| who.getattr("m_boosts")?.get_item(which)?.is_truthy())
    }

    fn walks_faster(&self, hovers: bool) -> f64 {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            skills.call_method1("faster", (hovers,))?.extract()
        })
    }

    fn may_guard(&self) -> bool {
        self.with(|who| who.getattr("m_skills")?.call_method0("guards")?.is_truthy())
    }

    fn both(&self, buttons: u32) -> bool {
        self.call("both", (buttons,))
    }

    fn forget_taps(&self) {
        self.calls("forget_taps", ());
    }

    fn asked_dash(&self) -> Option<i64> {
        self.call("asked_dash", ())
    }

    fn asked_jump(&self) -> Option<i64> {
        self.call("asked_jump", ())
    }

    fn asked_walk(&self, far: bool) -> Option<i64> {
        self.call("asked_walk", (far,))
    }

    fn computer_rises(&self) -> i64 {
        self.with(|who| who.getattr("m_computer")?.call_method0("rises")?.extract())
    }

    fn computer_escapes(&self) -> Option<i64> {
        self.with(|who| {
            who.getattr("m_computer")?
                .call_method0("escapes")?
                .extract()
        })
    }

    fn effect_turned(&self, kind: i64, size: f64, turn: f64) {
        self.calls("effect", (kind, "Ground", size, 0, turn));
    }

    fn hover_flash(&self) {
        self.calls("hover_flash", ());
    }

    fn bears_blows(&self) -> bool {
        self.get::<i64>("m_bears") != 0
    }

    fn set_armour_for(&self, kinds: i64, blows: i64) {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            skills.call_method1("armour", (kinds, blows)).map(|_| ())
        });
    }

    fn card_knows(&self, skill: &str) -> bool {
        self.with(|who| {
            who.getattr("m_skills")?
                .call_method1("knows", (skill,))?
                .is_truthy()
        })
    }

    fn forget_cancels(&self) {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            skills.setattr("m_opens", false)?;
            skills.setattr("m_cancelled", 0)
        });
    }

    fn set_escapes(&self, frames: i64) {
        self.with(|who| who.getattr("m_skills")?.setattr("m_escapes", frames));
    }

    fn card_wakes(&self) -> bool {
        self.with(|who| {
            let health: f64 = who.getattr("m_health")?.extract()?;
            let skills = who.getattr("m_skills")?;
            skills
                .call_method1("wakes", (health / HEALTH,))?
                .is_truthy()
        })
    }

    fn tell_waking(&self) {
        self.with(|who| {
            let tells = who.getattr("m_skills")?.call_method0("tells")?;
            if tells.is_none() {
                return Ok(());
            }
            let news = who.getattr("m_news")?;
            news.call_method1("append", (("wakes", tells),)).map(|_| ())
        });
    }

    fn rate(&self, points: i64) {
        self.calls("rate", (points,));
    }

    fn make_careful(&self, frames: i64) {
        self.with(|who| who.getattr("m_computer")?.setattr("m_careful", frames));
    }

    fn set_combo(&self, hits: i64) {
        self.set("m_combo", hits);
    }

    fn set_locked(&self, locked: bool) {
        self.set("m_locked", locked);
    }

    fn is_still(&self) -> bool {
        self.get("m_still")
    }

    fn forgets(&self) -> bool {
        self.get("m_forgets")
    }

    fn drop_presses(&self) {
        self.with(|who| who.setattr("m_presses", PyList::empty(who.py())));
    }

    fn unsteer_ball(&self) {
        self.with(|who| {
            let ball = who.getattr("m_ball")?;
            if ball.is_none() {
                return Ok(());
            }
            ball.setattr("m_steered", false)
        });
    }

    fn forget_open(&self) {
        self.set("m_open", false);
    }

    fn gaze(&self, at_opponent: bool, seconds: f64) {
        self.with(|who| {
            let what = if at_opponent { "looks" } else { "rests" };
            let gazes = who.getattr("m_gazes")?;
            gazes.call_method1("append", ((what, seconds),)).map(|_| ())
        });
    }

    fn forget_later(&self) {
        self.with(|who| who.setattr("m_later", who.py().None()));
    }

    fn set_state(&self, state: i64) {
        self.set("m_state", state);
    }

    fn set_reversal(&self, reversal: bool) {
        self.set("m_reversal", reversal);
    }

    fn mount(&self) {
        self.calls("mount", ());
    }

    fn go_on_moving(&self) {
        self.with(|who| {
            who.setattr("m_stop", 0)?;
            who.setattr("m_stops", PyList::empty(who.py()))
        });
    }

    fn forget_tail(&self) {
        self.with(|who| who.setattr("m_tail", who.py().None()));
    }

    fn forget_fan(&self) {
        self.set("m_fan", false);
        self.set("m_waves", false);
    }

    fn recovers(&self) {
        for name in ["m_blown", "m_slammed", "m_dazed", "m_carried"] {
            self.set(name, false);
        }
    }

    fn set_slams(&self, may: bool) {
        self.with(|who| who.setattr("m_slams", PyList::new(who.py(), [may, may])?));
    }

    fn begin_script(&self, state: i64, with: Option<Held>, escapes: bool) {
        self.with(|who| {
            let with = with.and_then(|with| with.0);
            let with = with.as_ref().map(|with| with.bind(who.py()));
            who.call_method1("begin_script", (state, with, escapes))
                .map(|_| ())
        });
    }

    fn begin_blow(&self, dashed: bool, flies: bool) {
        self.calls("begin_blow", (dashed, flies));
    }

    fn hit_now(&self) -> usize {
        self.get("m_hit")
    }

    fn set_hit_now(&self, hit: usize) {
        self.set("m_hit", hit);
    }

    fn level(&self) -> usize {
        self.get("m_level")
    }

    fn has_struck(&self) -> bool {
        self.get("m_struck")
    }

    fn forget_struck(&self) {
        self.with(|who| {
            who.setattr("m_struck", false)?;
            who.setattr("m_smashed", PyList::empty(who.py()))
        });
    }

    fn has_hand(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_clutch")?.is_none()))
    }

    fn reaches_out(&self, reaction: i64) -> bool {
        self.with(|who| who.getattr("m_reaches")?.contains(reaction))
    }

    fn reaction(&self) -> i64 {
        self.get::<Option<i64>>("m_reaction").unwrap_or(-1)
    }

    fn holds_other(&self) {
        self.with(|who| {
            let hand = who.getattr("m_clutch")?;
            hand.call1((who.getattr("m_other")?,)).map(|_| ())
        });
    }

    fn had_first(&self) -> bool {
        self.get("m_first")
    }

    fn set_had_first(&self) {
        self.set("m_first", true);
    }

    fn is_safe(&self) -> bool {
        self.get::<i64>("m_safe") != 0
    }

    fn counts(&self) -> bool {
        self.get("m_counts")
    }

    fn cancels(&self) -> i64 {
        self.with(|who| who.getattr("m_skills")?.getattr("m_cancelled")?.extract())
    }

    fn won_power(&self) -> f64 {
        self.get("m_power")
    }

    fn toughness(&self) -> f64 {
        self.with(|who| {
            let tough: f64 = who.call_method0("_tough")?.extract()?;
            Ok(tough + who.getattr("m_tougher")?.extract::<f64>()?)
        })
    }

    fn card_part(&self, name: &str) -> f64 {
        self.with(|who| {
            who.getattr("m_skills")?
                .call_method1("part", (name,))?
                .extract()
        })
    }

    fn card_hurts(&self) -> f64 {
        self.with(|who| who.getattr("m_skills")?.call_method0("hurts")?.extract())
    }

    fn card_stands(&self, kind: i64, shot: bool) -> bool {
        self.with(|who| {
            who.getattr("m_skills")?
                .call_method1("stands", (kind, shot))?
                .is_truthy()
        })
    }

    fn open_card(&self, open: bool) {
        self.with(|who| who.getattr("m_skills")?.setattr("m_opens", open));
    }

    fn hurts(&self, blow: &Blow) -> i64 {
        self.call("hurts", (PyBlow(*blow),))
    }

    fn hit_by(&self, hurts: i64, attack: (f64, f64, f64, f64, f64), tough: f64, guard: f64) -> i64 {
        self.call("hit_by", (hurts, attack, tough, guard))
    }

    fn suffers(&self, damage: i64) {
        self.calls("_suffer", (damage,));
    }

    fn computer_guards(&self) -> bool {
        self.with(|who| {
            who.getattr("m_computer")?
                .call_method0("guards")?
                .is_truthy()
        })
    }

    fn stand_still(&self, number: i64) {
        self.calls("stop", (number,));
    }

    fn flash_of(&self, kind: i64, place: Point, size: f64) {
        self.with(|who| {
            let flash = (EFFECT, kind, 0, tuple(place), size, 0.0);
            who.getattr("m_sparks")?
                .call_method1("append", (flash,))
                .map(|_| ())
        });
    }

    fn spark_of(&self, kind: i64, place: Point, size: f64) {
        self.calls("spark", (kind, tuple(place), size));
    }

    fn set_lean(&self, pitch: f64) {
        self.set("m_lean", pitch);
    }

    fn enter_guarded(&self, hit: &Held, angle: f64) {
        self.with(|who| {
            let hit = hit.0.as_ref().map(|hit| hit.bind(who.py()));
            who.call_method1("enter", (GUARDED, (hit, angle)))
                .map(|_| ())
        });
    }

    fn enter_struck(&self, kind: i64, hit: &Held, angle: f64) {
        self.with(|who| {
            let hit = hit.0.as_ref().map(|hit| hit.bind(who.py()));
            who.call_method1("enter", (HIT, (kind, hit, angle)))
                .map(|_| ())
        });
    }

    fn struck_by(&self, sound: i64, guarded: bool) {
        self.calls("struck", (sound, guarded));
    }

    fn set_landed(&self, landed: bool) {
        self.set("m_landed", landed);
    }

    fn is_locked(&self) -> bool {
        self.get("m_locked")
    }

    fn enter_later_with(&self, state: i64, with: i64) {
        self.calls("enter_later", (state, with));
    }

    fn was_dazed(&self) -> bool {
        self.get("m_dazed")
    }

    fn set_dazed(&self) {
        self.set("m_dazed", true);
    }

    fn was_blown(&self) -> bool {
        self.get("m_blown")
    }

    fn set_blown(&self) {
        self.set("m_blown", true);
    }

    fn bears_it(&self) {
        self.with(|who| {
            who.call_method0("bears")?;
            who.getattr("m_skills")?.call_method0("absorbs").map(|_| ())
        });
    }

    fn goes_away(&self, hit: &Held, by: &Self) -> bool {
        let by = by.with(|by| Ok(Some(by.clone().unbind())));
        self.with(|who| {
            let asks = who.getattr("m_asks")?;
            if asks.is_none() {
                return Ok(false);
            }
            let hit = hit.0.as_ref().map(|hit| hit.bind(who.py()));
            asks.call1((hit, by))?.is_truthy()
        })
    }

    fn set_sent(&self, sent: bool) {
        self.set("m_sent", sent);
    }

    fn may_slam(&self, side: usize) -> bool {
        self.with(|who| who.getattr("m_slams")?.get_item(side)?.is_truthy())
    }

    fn was_slammed(&self) -> bool {
        self.get("m_slammed")
    }

    fn begins_frame(&self) {
        self.with(|who| {
            who.setattr("m_played", false)?;
            who.setattr("m_thrown", PyList::empty(who.py()))
        });
    }

    fn stop(&self) -> i64 {
        self.get("m_stop")
    }

    fn set_stop(&self, frames: i64) {
        self.set("m_stop", frames);
    }

    fn stops_again(&self) {
        self.with(|who| {
            let stops = who.getattr("m_stops")?;
            if stops.is_truthy()? {
                who.setattr("m_stop", stops.call_method1("pop", (0,))?)?;
            }
            Ok(())
        });
    }

    fn has_later(&self) -> bool {
        self.with(|who| Ok(!who.getattr("m_later")?.is_none()))
    }

    fn enter_kept(&self) {
        self.with(|who| {
            let (state, with): (i64, Py<PyAny>) = who.getattr("m_later")?.extract()?;
            who.call_method1("enter", (state, with)).map(|_| ())
        });
    }

    fn is_held(&self) -> bool {
        self.get("m_held")
    }

    fn read(&self, buttons: u32) {
        self.calls("_read", (buttons,));
    }

    fn commanded(&self) -> Option<i64> {
        self.with(|who| {
            who.getattr("m_specials")?
                .call_method1("step", (who,))?
                .extract()
        })
    }

    fn computer_rests(&self) {
        self.with(|who| who.getattr("m_computer")?.call_method0("rest").map(|_| ()));
    }

    fn computer_holds(&self) -> u32 {
        self.with(|who| {
            let sees = who.call_method0("m_sees")?;
            let sees = sees.cast::<PyTuple>().map_err(PyErr::from)?;
            who.getattr("m_computer")?
                .call_method1("step", sees)?
                .extract()
        })
    }

    fn computer_orders(&self) -> Option<i64> {
        self.with(|who| {
            let computer = who.getattr("m_computer")?;
            let order = computer.getattr("m_order")?;
            computer.setattr("m_order", who.py().None())?;
            if order.is_none() {
                return Ok(None);
            }
            let specials = who.getattr("m_specials")?;
            specials.call_method1("ordered", (who, order))?.extract()
        })
    }

    fn count_escapes(&self) {
        self.with(|who| {
            let skills = who.getattr("m_skills")?;
            let left: i64 = skills.getattr("m_escapes")?.extract()?;
            if left != 0 {
                skills.setattr("m_escapes", left - 1)?;
            }
            Ok(())
        });
    }

    fn forget_touched(&self) {
        self.set("m_touched", false);
        self.set("m_farthest", false);
    }

    fn asks_to_catch(&self) -> bool {
        self.call("asks_to_catch", ())
    }

    fn count_changes(&self) {
        self.with(|who| who.call_method0("count_changes").map(|_| ()));
    }

    fn recover(&self, more: f64) {
        self.calls("recover", (more,));
    }

    fn stands_here(&self) {
        self.with(|who| {
            let place = who.getattr("m_position")?;
            who.setattr("m_standing", place.get_item(1)?)
        });
    }

    fn wanted(&self) -> Option<(i64, Option<Held>)> {
        self.with(|who| {
            let wanted = who.getattr("m_next")?;
            if wanted.is_none() || wanted.is_callable() {
                return Ok(None);
            }
            who.setattr("m_next", who.py().None())?;
            as_state(&wanted).map(Some)
        })
    }

    fn take_after(&self) -> i64 {
        let after = self.get("m_after");
        self.set("m_after", 0);
        after
    }

    fn count_safe(&self) {
        self.with(|who| {
            for name in ["m_safe", "m_ungrabbed", "m_unpushed"] {
                let left: i64 = who.getattr(name)?.extract()?;
                who.setattr(name, (left - 1).max(0))?;
            }
            Ok(())
        });
    }

    fn remembers_place(&self) {
        self.with(|who| {
            let place: Point = numbers(&who.getattr("m_position")?)?;
            who.setattr("m_last", PyList::new(who.py(), place)?)?;
            who.setattr("m_last_angle", who.getattr("m_angle")?)
        });
    }

    fn set_away(&self, away: bool) {
        self.set("m_away", away);
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyBlow>()?;
    module.add_class::<PyHappening>()?;
    module.add_class::<PyQuestion>()
}
