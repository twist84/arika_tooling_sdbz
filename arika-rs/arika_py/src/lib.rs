//! The Python module `arika.rules`: what `arika_rules` has, under the names
//! that the Python code uses. Nothing is decided here.
mod convert;
mod pose;
mod walls;

use pyo3::prelude::*;

#[pymodule]
fn rules(module: &Bound<'_, PyModule>) -> PyResult<()> {
    pose::add(module)?;
    walls::add(module)
}
