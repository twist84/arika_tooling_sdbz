//! `c_program` and `c_machine`: scene scripts are read and run by
//! `arika_rules::scene_script`; the functions they call are of Python.
use std::cell::Cell;

use arika_rules::scene_script::{self as script, Machine, Outside, Program, Stop, Value};
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString};

/// The statements of each section, read from a script.
#[pyclass(module = "arika.rules", name = "c_program")]
pub struct PyProgram {
    program: Program,
}

#[pymethods]
impl PyProgram {
    #[new]
    fn new(script: &[u8]) -> PyResult<Self> {
        let program = Program::new(script).map_err(PyValueError::new_err)?;
        Ok(PyProgram { program })
    }

    #[getter]
    fn m_variables(&self) -> Vec<u32> {
        self.program.variables.clone()
    }
}

fn to_python<'py>(py: Python<'py>, value: &Value) -> PyResult<Bound<'py, PyAny>> {
    Ok(match value {
        Value::Number(value) => PyFloat::new(py, *value).into_any(),
        Value::Bool(value) => PyBool::new(py, *value).to_owned().into_any(),
        Value::Text(value) => PyString::new(py, value).into_any(),
        Value::Nothing => py.None().into_bound(py),
    })
}

fn from_python(value: &Bound<'_, PyAny>) -> PyResult<Value> {
    Ok(if value.is_none() {
        Value::Nothing
    } else if value.is_instance_of::<PyBool>() {
        Value::Bool(value.extract()?)
    } else if value.is_instance_of::<PyFloat>() || value.is_instance_of::<PyInt>() {
        Value::Number(value.extract()?)
    } else if value.is_instance_of::<PyString>() {
        Value::Text(value.extract()?)
    } else {
        return Err(PyTypeError::new_err(format!(
            "a scene script cannot hold {}",
            value.get_type().name()?
        )));
    })
}

/// The functions of Python. What went wrong is raised at the end.
struct Calls<'py> {
    call: Bound<'py, PyAny>,
    error: Cell<Option<PyErr>>,
}

impl Outside for Calls<'_> {
    fn call(&mut self, function: u32, values: Vec<Value>) -> Result<Value, Stop> {
        let py = self.call.py();
        let got = (|| {
            let values = values
                .iter()
                .map(|one| to_python(py, one))
                .collect::<PyResult<Vec<_>>>()?;
            let out = self.call.call1((function, PyList::new(py, values)?))?;
            from_python(&out)
        })();
        got.map_err(|error| {
            self.error.set(Some(error));
            Stop::Outside
        })
    }
}

/// Runs a program; `call(function, values)` does what is outside of it.
#[pyclass(module = "arika.rules", name = "c_machine")]
pub struct PyMachine {
    machine: Machine,
    call: Py<PyAny>,
}

impl PyMachine {
    fn with<T>(
        &mut self,
        py: Python<'_>,
        what: impl FnOnce(&mut Machine, &mut Calls) -> Result<T, Stop>,
    ) -> PyResult<T> {
        let mut calls = Calls {
            call: self.call.bind(py).clone(),
            error: Cell::new(None),
        };
        what(&mut self.machine, &mut calls).map_err(|stop| match stop {
            Stop::Kind(text) => PyTypeError::new_err(text),
            Stop::Outside => calls
                .error
                .take()
                .unwrap_or_else(|| PyValueError::new_err("a scene function failed")),
        })
    }
}

#[pymethods]
impl PyMachine {
    #[new]
    fn new(program: PyRef<'_, PyProgram>, call: Py<PyAny>) -> Self {
        PyMachine {
            machine: Machine::new(program.program.clone()),
            call,
        }
    }

    /// One frame; true once it is over (0x2DF2D0).
    fn step(&mut self, py: Python<'_>) -> PyResult<bool> {
        self.with(py, |machine, calls| machine.step(calls))
    }

    /// End it at once, with what it does then.
    fn stop(&mut self, py: Python<'_>) -> PyResult<()> {
        self.with(py, |machine, calls| machine.stop(calls))
    }

    /// Begins, goes on, is over.
    #[getter]
    fn m_phase(&self) -> u8 {
        self.machine.phase
    }

    #[getter]
    fn m_values<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        for (key, value) in &self.machine.values {
            out.set_item(key, to_python(py, value)?)?;
        }
        Ok(out)
    }
}

/// The kinds of tokens, and the functions of the language itself.
fn words(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let out = PyDict::new(py);
    for (name, value) in [
        ("NUMBER", script::NUMBER),
        ("STRING", script::STRING),
        ("FUNCTION", script::FUNCTION),
        ("VARIABLE", script::VARIABLE),
        ("SIGN", script::SIGN),
    ] {
        out.set_item(name, value)?;
    }
    for (name, value) in [
        ("FLOAT", script::FLOAT),
        ("TEXT", script::TEXT),
        ("ONCE", script::ONCE),
        ("BEGIN", script::BEGIN),
        ("UPDATE", script::UPDATE),
        ("END", script::END),
        ("RETURN", script::RETURN),
        ("IF", script::IF),
        ("ELSE", script::ELSE),
        ("ELSE_IF", script::ELSE_IF),
        ("END_IF", script::END_IF),
        ("TRUE", script::TRUE),
        ("FALSE", script::FALSE),
    ] {
        out.set_item(name, value)?;
    }
    Ok(out)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("SCRIPT_WORDS", words(module.py())?)?;
    module.add_class::<PyProgram>()?;
    module.add_class::<PyMachine>()
}
