//! `arika_rules::states` for a `c_fighter`.
use arika_rules::states;
use pyo3::prelude::*;

use crate::actor::{Fighter, Held, Trouble};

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

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(choose, module)?)?;
    module.add_function(wrap_pyfunction!(enter, module)?)?;
    module.add_function(wrap_pyfunction!(card_turns, module)?)?;
    module.add_function(wrap_pyfunction!(update, module)?)?;
    module.add_function(wrap_pyfunction!(come_to_rest, module)?)?;
    module.add_function(wrap_pyfunction!(homes_late, module)?)?;
    // For the comparison with the ELF.
    module.add("DASH_KI", states::DASH_KI)?;
    module.add("HOMING_KI", states::HOMING_KI)?;
    module.add("DASH_SPEED", states::DASH_SPEED)?;
    module.add("BACK_DASH_SPEED", states::BACK_DASH_SPEED)?;
    module.add("FALL_SPEED", states::FALL_SPEED)?;
    module.add("HOVER_FASTER", states::HOVER_FASTER)
}
