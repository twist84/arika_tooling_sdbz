//! The Python module `arika.rules`: what `arika_rules` has, under the names
//! that the Python code uses. Nothing is decided here.
mod action;
mod actor;
mod areas;
mod blasts;
mod bones;
mod buttons;
mod bystanders;
mod camera;
mod commands;
mod computer;
mod convert;
mod gauges;
mod matches;
mod meeting;
mod mover;
mod planet;
mod pose;
mod rating;
mod rewards;
mod rounds;
mod ruin;
mod scene_camera;
mod scene_script;
mod scripts;
mod shots;
mod stage_state;
mod states;
mod survivor;
mod training;
mod turn;
mod walls;

use pyo3::prelude::*;

#[pymodule]
fn rules(module: &Bound<'_, PyModule>) -> PyResult<()> {
    action::add(module)?;
    actor::add(module)?;
    blasts::add(module)?;
    bones::add(module)?;
    buttons::add(module)?;
    camera::add(module)?;
    commands::add(module)?;
    computer::add(module)?;
    gauges::add(module)?;
    matches::add(module)?;
    turn::add(module)?;
    rating::add(module)?;
    rewards::add(module)?;
    scene_camera::add(module)?;
    scene_script::add(module)?;
    bystanders::add(module)?;
    stage_state::add(module)?;
    planet::add(module)?;
    areas::add(module)?;
    ruin::add(module)?;
    survivor::add(module)?;
    meeting::add(module)?;
    mover::add(module)?;
    pose::add(module)?;
    rounds::add(module)?;
    scripts::add(module)?;
    shots::add(module)?;
    states::add(module)?;
    training::add(module)?;
    walls::add(module)
}
