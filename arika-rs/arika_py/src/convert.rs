//! Numbers from Python: a place may be a tuple, a list or a row of numpy.
use arika_rules::space::Point;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

pub fn numbers<const N: usize>(value: &Bound<'_, PyAny>) -> PyResult<[f64; N]> {
    let mut out = [0.0; N];
    for (index, part) in out.iter_mut().enumerate() {
        *part = value.get_item(index)?.extract()?;
    }
    Ok(out)
}

/// A place, as an argument of a function.
pub struct Place(pub Point);

impl<'py> FromPyObject<'_, 'py> for Place {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, 'py, PyAny>) -> PyResult<Self> {
        numbers(&value).map(Self)
    }
}

pub fn matrix(value: &Bound<'_, PyAny>) -> PyResult<[[f64; 4]; 4]> {
    let mut out = [[0.0; 4]; 4];
    for (index, row) in out.iter_mut().enumerate() {
        *row = numbers(&value.get_item(index)?)?;
    }
    Ok(out)
}

pub fn tuple([x, y, z]: Point) -> (f64, f64, f64) {
    (x, y, z)
}

pub fn wrong(message: &'static str) -> PyErr {
    PyValueError::new_err(message)
}
