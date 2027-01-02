//! Z Survivor: the rules are in `arika_rules::survivor`; a `c_survivor` of
//! Python keeps what is carried from match to match.
use std::cell::Cell;

use arika_rules::survivor::{self, Counted, Kept};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

/// 0x22D500: the rank of so many points, from 0 to 4.
#[pyfunction]
fn survivor_rank(points: i64) -> PyResult<i64> {
    survivor::rank(points)
        .ok_or_else(|| PyValueError::new_err(format!("no rank for {points} points")))
}

/// 0x3EBB30, 0x3E7738: the last one has to be accepted.
#[pyfunction]
fn survivor_over(place: i64, accepted: bool) -> bool {
    survivor::is_over(place, accepted)
}

/// 0x22D2D0: only who was of the best rank meets the last one.
#[pyfunction]
fn survivor_offers(place: i64, before: i64) -> bool {
    survivor::offers(place, before)
}

/// 0x22CED0, 0x22D450: the points after a victory, by the seconds left.
#[pyfunction]
#[pyo3(signature = (before, hits, supers, specials, left, limit))]
fn survivor_points(
    before: i64,
    hits: i64,
    supers: i64,
    specials: i64,
    left: Option<f64>,
    limit: f64,
) -> i64 {
    let counted = Counted {
        hits,
        supers,
        specials,
    };
    survivor::points(before, counted, left.map(|left| left as i64), limit as i64)
}

/// 0x354E30, 0x22CC10: what the seven balls offer, as `chooser` draws.
#[pyfunction]
fn survivor_prizes(rank: i64, stronger: bool, chooser: Bound<'_, PyAny>) -> PyResult<Vec<i64>> {
    let error = Cell::new(None);
    let chance = || match chooser
        .call_method1("randrange", (100,))
        .and_then(|one| one.extract())
    {
        Ok(chance) => chance,
        Err(e) => {
            error.set(Some(e));
            0
        }
    };
    let out = survivor::prizes(rank, stronger, chance);
    error.take().map_or(Ok(out), Err)
}

/// 0x22D1B0: what a prize gives: health, super, and shares of attack and
/// defence.
#[pyfunction]
fn survivor_take(
    prize: i64,
    health: i64,
    super_gauge: i64,
    power: f64,
    tough: f64,
) -> (i64, i64, f64, f64) {
    let mut kept = Kept {
        health,
        super_gauge,
        power,
        tough,
    };
    survivor::take(&mut kept, prize);
    (kept.health, kept.super_gauge, kept.power, kept.tough)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();
    let pairs = |table: &[(i64, i64)]| -> PyResult<Bound<'_, PyTuple>> {
        PyTuple::new(
            py,
            table
                .iter()
                .map(|(a, b)| PyTuple::new(py, [a, b]))
                .collect::<PyResult<Vec<_>>>()?,
        )
    };
    module.add("RANKS", pairs(&survivor::RANKS)?)?;
    let wheels = survivor::WHEELS
        .iter()
        .map(|balls| {
            PyTuple::new(
                py,
                balls
                    .iter()
                    .map(|wheel| pairs(wheel))
                    .collect::<PyResult<Vec<_>>>()?,
            )
        })
        .collect::<PyResult<Vec<_>>>()?;
    module.add("WHEELS", PyTuple::new(py, wheels)?)?;
    let (healths, supers, powers) = (PyDict::new(py), PyDict::new(py), PyDict::new(py));
    for (prize, share) in survivor::HEALTHS {
        healths.set_item(prize, share)?;
    }
    for (prize, more) in survivor::SUPERS {
        supers.set_item(prize, more)?;
    }
    for (prize, shares) in survivor::POWERS {
        powers.set_item(prize, shares)?;
    }
    module.add("HEALTHS", healths)?;
    module.add("SUPERS", supers)?;
    module.add("POWERS", powers)?;
    module.add_function(wrap_pyfunction!(survivor_rank, module)?)?;
    module.add_function(wrap_pyfunction!(survivor_over, module)?)?;
    module.add_function(wrap_pyfunction!(survivor_offers, module)?)?;
    module.add_function(wrap_pyfunction!(survivor_points, module)?)?;
    module.add_function(wrap_pyfunction!(survivor_prizes, module)?)?;
    module.add_function(wrap_pyfunction!(survivor_take, module)?)
}
