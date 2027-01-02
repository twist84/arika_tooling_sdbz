//! Stages with two areas: the rules are in `arika_rules::areas`; here the
//! fighters and hits of Python are read.
use std::cell::Cell;

use arika_rules::areas::{self, Follows, Struck, Throw};
use pyo3::prelude::*;

/// 0x252BC0: does the stage let `one` throw `two` out with this hit?
/// `floor(fighter)` has the flags of the ground below somebody.
#[pyfunction]
fn sends_away(
    stage: i64,
    area: i64,
    hit: &Bound<'_, PyAny>,
    one: &Bound<'_, PyAny>,
    two: &Bound<'_, PyAny>,
    floor: &Bound<'_, PyAny>,
) -> PyResult<bool> {
    if !areas::SENDS.contains(&stage) {
        return Ok(false);
    }
    let struck = Struck {
        carried: two.getattr("m_carried")?.is_truthy()?,
        slammed: two.getattr("m_slammed")?.is_truthy()?,
        combo: two.getattr("m_combo")?.extract()?,
        position: two.getattr("m_position")?.extract()?,
    };
    let throw = Throw {
        kind: hit.getattr("m_kind")?.extract()?,
        rise: hit.getattr("m_rise")?.extract()?,
        turn: hit.getattr("m_turn")?.extract()?,
    };
    let error = Cell::new(None);
    let open = |is_struck: bool| {
        let who = if is_struck { two } else { one };
        match floor.call1((who,)).and_then(|flags| flags.extract::<i64>()) {
            Ok(flags) => flags & areas::OPEN != 0,
            Err(e) => {
                error.set(Some(e));
                false
            }
        }
    };
    let sent = areas::sends_away(
        stage,
        area,
        throw,
        struck,
        one.getattr("m_angle")?.extract()?,
        open,
    );
    error.take().map_or(Ok(sent), Err)
}

/// At the edge of stage 3, and the blow goes further out.
#[pyfunction]
fn over_the_edge(place: [f64; 3], angle: f64) -> bool {
    areas::over_the_edge(place, angle)
}

/// 0x2AD780: only after a blow out of a dash, or the heavy homing one.
#[pyfunction]
fn may_follow(one: &Bound<'_, PyAny>, two: &Bound<'_, PyAny>) -> PyResult<bool> {
    let beaten =
        |who: &Bound<'_, PyAny>| -> PyResult<bool> { who.call_method0("beaten")?.is_truthy() };
    let it = Follows {
        beaten: [beaten(one)?, beaten(two)?],
        armour: two.getattr("m_skills")?.getattr("m_armour")?.extract()?,
        revives: two.call_method0("revives")?.is_truthy()?,
        state: one.getattr("m_state")?.extract()?,
        dashed: one.getattr("m_dashed")?.is_truthy()?,
    };
    Ok(areas::may_follow(it))
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(sends_away, module)?)?;
    module.add_function(wrap_pyfunction!(over_the_edge, module)?)?;
    module.add_function(wrap_pyfunction!(may_follow, module)?)
}
