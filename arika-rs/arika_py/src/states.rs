//! `arika_rules::states`, `hits` and `frame` for a `c_fighter`.
use arika_rules::hits::{self, Comes};
use arika_rules::{frame, states};
use pyo3::prelude::*;
use pyo3::types::PyFrozenSet;

use crate::actor::{blow, stopped, Fighter, Held, Trouble};
use crate::convert::Place;

/// Ask or move the fighter; whatever went wrong in that is raised.
fn with<T>(fighter: &Bound<'_, PyAny>, what: impl FnOnce(&Fighter) -> T) -> PyResult<T> {
    let trouble = Trouble::default();
    let one = Fighter::new(fighter, trouble.clone())?;
    let out = what(&one);
    trouble.check()?;
    Ok(out)
}

/// The next state, by the buttons.
#[pyfunction]
fn choose(fighter: &Bound<'_, PyAny>) -> PyResult<()> {
    with(fighter, states::choose)
}

/// 0x1CBD10: from its state into another one.
#[pyfunction]
fn enter(
    fighter: &Bound<'_, PyAny>,
    state: i64,
    argument: Option<Bound<'_, PyAny>>,
) -> PyResult<()> {
    with(fighter, |one| {
        states::enter(one, state, argument.map(Held::of));
    })
}

/// What of its card only holds in that state.
#[pyfunction]
fn card_turns(fighter: &Bound<'_, PyAny>, state: i64, before: i64) -> PyResult<()> {
    with(fighter, |one| states::card_turns(one, state, before))
}

/// One frame of its state.
#[pyfunction]
fn update(fighter: &Bound<'_, PyAny>) -> PyResult<()> {
    with(fighter, states::update)
}

/// 0x1CC030: what follows a move, on the floor or in the air.
#[pyfunction]
fn come_to_rest(fighter: &Bound<'_, PyAny>, state: i64) -> PyResult<()> {
    with(fighter, |one| states::come_to_rest(one, state))
}

/// May the blow become a homing attack?
#[pyfunction]
fn homes_late(fighter: &Bound<'_, PyAny>) -> PyResult<bool> {
    with(fighter, states::homes_late)
}

/// 0x1CEED0: a frame, with these buttons held.
#[pyfunction]
fn step(fighter: &Bound<'_, PyAny>, buttons: u32) -> PyResult<()> {
    with(fighter, |one| frame::step(one, buttons))
}

/// 0x1CEBB0: what is left of it when everybody has moved.
#[pyfunction]
fn look(fighter: &Bound<'_, PyAny>) -> PyResult<()> {
    with(fighter, frame::look)
}

/// One of the hits of its motion.
fn hit_of<'py>(
    fighter: &Bound<'py, PyAny>,
    which: impl FnOnce(&Fighter) -> Option<usize>,
) -> PyResult<Option<Bound<'py, PyAny>>> {
    let place = with(fighter, which)?;
    let hit = place.map(|place| fighter.call_method0("hits")?.get_item(place));
    hit.transpose()
}

/// The hit of the blow that counts now; `again` also if it met somebody.
#[pyfunction]
#[pyo3(signature = (fighter, again = false))]
fn strikes<'py>(fighter: &Bound<'py, PyAny>, again: bool) -> PyResult<Option<Bound<'py, PyAny>>> {
    hit_of(fighter, |one| hits::strikes(one, again))
}

/// A hit that meets blows and nobody's body.
#[pyfunction]
fn waits_for<'py>(fighter: &Bound<'py, PyAny>) -> PyResult<Option<Bound<'py, PyAny>>> {
    hit_of(fighter, hits::waits_for)
}

/// Its blow of now, which is what a parry looks for.
#[pyfunction]
fn swings<'py>(fighter: &Bound<'py, PyAny>) -> PyResult<Option<Bound<'py, PyAny>>> {
    hit_of(fighter, hits::swings)
}

/// What the hand touched, unless a blow came first.
#[pyfunction]
fn grabs(fighter: &Bound<'_, PyAny>, reward: f64, struck: bool) -> PyResult<()> {
    with(fighter, |one| hits::grabs(one, reward, struck))
}

/// 0x1CC220: somebody hits it, turned by that angle, or threw what `flew`.
#[allow(clippy::too_many_arguments)]
#[pyfunction]
fn take(
    fighter: &Bound<'_, PyAny>,
    hit: &Bound<'_, PyAny>,
    by: &Bound<'_, PyAny>,
    angle: f64,
    flew: bool,
    place: Option<Place>,
    pitch: f64,
) -> PyResult<()> {
    let (blow, held) = (blow(hit)?, Held::of(hit.clone()));
    let how = Comes {
        angle,
        flew,
        place: place.map(|place| place.0),
        pitch,
    };
    let trouble = Trouble::default();
    let me = Fighter::new(fighter, trouble.clone())?;
    let by = Fighter::new(by, trouble.clone())?;
    hits::take(&me, &by, &blow, &held, how);
    trouble.check()
}

/// 0x1CCAD0: what a hit takes of it.
#[pyfunction]
fn damage(
    fighter: &Bound<'_, PyAny>,
    hit: &Bound<'_, PyAny>,
    by: &Bound<'_, PyAny>,
    guarded: bool,
    golden: bool,
    more: f64,
) -> PyResult<i64> {
    let (blow, trouble) = (blow(hit)?, Trouble::default());
    let me = Fighter::new(fighter, trouble.clone())?;
    let by = Fighter::new(by, trouble.clone())?;
    let damage = hits::damage(&me, &by, &blow, guarded, golden, more);
    trouble.check()?;
    Ok(damage)
}

/// 0x1CC220: more super gauge by a hit, also for whom it hurts.
#[pyfunction]
fn gains(fighter: &Bound<'_, PyAny>, reward: f64, hurt: bool) -> PyResult<()> {
    with(fighter, |one| hits::gains(one, reward, hurt))
}

/// Does it hit a wall (0) or the floor (1) hard enough to be thrown back?
#[pyfunction]
fn slams(fighter: &Bound<'_, PyAny>, side: usize, on: &Bound<'_, PyAny>) -> PyResult<bool> {
    let on = stopped(on)?;
    with(fighter, |one| hits::slams(one, side, on))
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(choose, module)?)?;
    module.add_function(wrap_pyfunction!(enter, module)?)?;
    module.add_function(wrap_pyfunction!(card_turns, module)?)?;
    module.add_function(wrap_pyfunction!(update, module)?)?;
    module.add_function(wrap_pyfunction!(come_to_rest, module)?)?;
    module.add_function(wrap_pyfunction!(homes_late, module)?)?;
    module.add_function(wrap_pyfunction!(step, module)?)?;
    module.add_function(wrap_pyfunction!(look, module)?)?;
    module.add_function(wrap_pyfunction!(strikes, module)?)?;
    module.add_function(wrap_pyfunction!(waits_for, module)?)?;
    module.add_function(wrap_pyfunction!(swings, module)?)?;
    module.add_function(wrap_pyfunction!(grabs, module)?)?;
    module.add_function(wrap_pyfunction!(take, module)?)?;
    module.add_function(wrap_pyfunction!(damage, module)?)?;
    module.add_function(wrap_pyfunction!(gains, module)?)?;
    module.add_function(wrap_pyfunction!(slams, module)?)?;
    // For the comparison with the ELF.
    let all = |may: fn(i64) -> bool| (0..83).filter(|&state| may(state)).collect::<Vec<_>>();
    let set = |states: Vec<i64>| PyFrozenSet::new(module.py(), states);
    module.add("MAY_GRAB", set(all(states::may_grab))?)?;
    module.add("GRABBED", set(all(hits::may_be_grabbed))?)?;
    module.add("HELPLESS", set(hits::HELPLESS.to_vec())?)?;
    module.add("HOVER_KI", frame::HOVER_KI)?;
    module.add("DASH_KI", states::DASH_KI)?;
    module.add("HOMING_KI", states::HOMING_KI)?;
    module.add("DASH_SPEED", states::DASH_SPEED)?;
    module.add("BACK_DASH_SPEED", states::BACK_DASH_SPEED)?;
    module.add("FALL_SPEED", states::FALL_SPEED)?;
    module.add("HOVER_FASTER", states::HOVER_FASTER)
}
