//! `arika_rules::training` for the pages of the pause menu and the fighters of
//! Python.
use arika_rules::training::{self, Answer, News, Pages, Partner, Recovery, Tells};
use pyo3::prelude::*;

/// A `c_training`, by the names of its rows.
fn pages(training: &Bound<'_, PyAny>) -> PyResult<Pages> {
    let row = |name: &str| -> PyResult<i64> { training.get_item(name)?.extract() };
    Ok(Pages {
        after_hit: row("after hit")?,
        guarding: row("guarding")?,
        after_guard: row("after guard")?,
        escaping: row("escaping")?,
        after_escape: row("after escape")?,
        rising: row("rising")?,
        after_rising: row("after rising")?,
    })
}

/// What the opponent answers, from the state it is in.
#[pyclass(name = "c_answers", module = "arika.rules")]
struct PyAnswers(Partner);

#[pymethods]
impl PyAnswers {
    #[new]
    fn new(state: i64) -> Self {
        Self(Partner::new(state))
    }

    /// Each frame, with its state.
    fn rest(&mut self, state: i64) {
        self.0.rest(state);
    }

    /// 0x1CA080, 0x407D60: ('press', buttons), ('super', 0), ('ultimate', 0)
    /// or None.
    fn step(
        &mut self,
        state: i64,
        is_held: bool,
        training: &Bound<'_, PyAny>,
    ) -> PyResult<Option<(&'static str, u32)>> {
        Ok(match self.0.step(state, is_held, &pages(training)?) {
            Answer::Nothing => None,
            Answer::Presses(buttons) => Some(("press", buttons)),
            Answer::Super => Some(("super", 0)),
            Answer::Ultimate => Some(("ultimate", 0)),
        })
    }

    /// Its state, and the one before that.
    #[getter]
    fn m_now(&self) -> i64 {
        self.0.now
    }

    #[setter]
    fn set_m_now(&mut self, state: i64) {
        self.0.now = state;
    }

    #[getter]
    fn m_last(&self) -> Option<i64> {
        self.0.last
    }

    #[setter]
    fn set_m_last(&mut self, state: Option<i64>) {
        self.0.last = state;
    }
}

/// 0x1CA310: does it guard, when its state lets it?
#[pyfunction]
fn partner_guards(training: &Bound<'_, PyAny>, careful: bool) -> PyResult<bool> {
    Ok(training::guards(&pages(training)?, careful))
}

/// 0x1F4878: how it is on its feet at once, if it is.
#[pyfunction]
fn partner_escapes(
    training: &Bound<'_, PyAny>,
    escapes: Vec<i64>,
    chance: &Bound<'_, PyAny>,
) -> PyResult<Option<i64>> {
    training::escapes(&pages(training)?, &escapes, || chance.call0()?.extract())
}

/// 0x1DD270: the state in which it gets up.
#[pyfunction]
fn partner_rises(
    training: &Bound<'_, PyAny>,
    rises: Vec<i64>,
    chance: &Bound<'_, PyAny>,
) -> PyResult<i64> {
    training::rises(&pages(training)?, &rises, || chance.call0()?.extract())
}

/// When health comes back, and what the hits of the player took.
#[pyclass(name = "c_recovery", module = "arika.rules")]
#[derive(Default)]
struct PyRecovery(Recovery);

fn news(fighter: &Bound<'_, PyAny>) -> PyResult<Vec<News>> {
    let now: i64 = fighter.getattr("m_health")?.extract()?;
    let mut out = Vec::new();
    for one in fighter.getattr("m_news")?.try_iter()? {
        let one = one?;
        let what = one.get_item(0)?;
        if what.eq("hurt")? {
            out.push(News::Hurt(one.get_item(1)?.extract()?, now));
        } else if what.eq("free")? {
            out.push(News::Free);
        }
    }
    Ok(out)
}

#[pymethods]
impl PyRecovery {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    /// The news of the player and of the opponent: what the hits took, as
    /// ('hit', damage) or, for several in a row, ('string', damage).
    fn hear(
        &mut self,
        player: &Bound<'_, PyAny>,
        other: &Bound<'_, PyAny>,
    ) -> PyResult<Vec<(&'static str, i64)>> {
        let (one, two) = (news(player)?, news(other)?);
        let tells = self.0.hear([&one, &two]).into_iter();
        let tell = |tells| match tells {
            Tells::Hit(damage) => ("hit", damage),
            Tells::String(damage) => ("string", damage),
        };
        Ok(tells.map(tell).collect())
    }

    /// 0x407C80, 0x407B60: does health come back now? `calm`: nobody stands
    /// still after a hit, nor is upset by one.
    fn step(&mut self, calm: bool) -> bool {
        self.0.step(calm)
    }

    #[getter]
    fn m_quiet(&self) -> i64 {
        self.0.quiet
    }
}

/// Is somebody in this state not over a hit yet?
#[pyfunction]
fn is_upset(state: i64) -> bool {
    training::is_upset(state)
}

/// Health and the super gauge after a frame in which they come back.
#[pyfunction]
fn recovered(health: i64, gauge: i64) -> (i64, i64) {
    training::recovered(health, gauge)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyAnswers>()?;
    module.add_class::<PyRecovery>()?;
    module.add_function(wrap_pyfunction!(partner_guards, module)?)?;
    module.add_function(wrap_pyfunction!(partner_escapes, module)?)?;
    module.add_function(wrap_pyfunction!(partner_rises, module)?)?;
    module.add_function(wrap_pyfunction!(is_upset, module)?)?;
    module.add_function(wrap_pyfunction!(recovered, module)?)
}
