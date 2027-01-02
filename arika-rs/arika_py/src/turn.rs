//! One frame of a `c_fight`, in the order of `arika_rules::turn`; what is done
//! in it is done by the match.
use std::cell::Cell;

use arika_rules::turn::{self, Match, News, Part};
use pyo3::prelude::*;

/// A `c_fight` of Python. What went wrong first is raised at the end.
struct Fight<'py> {
    it: Bound<'py, PyAny>,
    phases: (Bound<'py, PyAny>, Bound<'py, PyAny>),
    error: Cell<Option<PyErr>>,
}

impl<'py> Fight<'py> {
    fn done<T: Default>(&self, what: impl FnOnce() -> PyResult<T>) -> T {
        let before = self.error.take();
        if before.is_some() {
            self.error.set(before);
            return T::default();
        }
        what().unwrap_or_else(|error| {
            self.error.set(Some(error));
            T::default()
        })
    }

    fn get(&self, name: &str) -> PyResult<Bound<'py, PyAny>> {
        self.it.getattr(name)
    }

    fn rounds(&self) -> PyResult<Bound<'py, PyAny>> {
        self.get("m_rounds")
    }

    /// One of its methods.
    fn call(&self, name: &str, args: impl pyo3::call::PyCallArgs<'py>) {
        self.done(|| self.it.call_method1(name, args).map(|_| ()));
    }

    fn of_rounds<T: for<'a> FromPyObject<'a, 'py> + Default>(&self, name: &str) -> T {
        self.done(|| Ok(self.rounds()?.getattr(name)?.extract().unwrap_or_default()))
    }

    fn is_phase(&self, phase: &Bound<'py, PyAny>) -> bool {
        self.done(|| self.rounds()?.getattr("m_phase")?.eq(phase))
    }
}

impl Match for Fight<'_> {
    fn held(&self) -> [i64; 2] {
        self.done(|| self.get("m_pressed")?.extract())
    }

    fn hold(&self, buttons: [i64; 2]) {
        self.done(|| self.it.setattr("m_pressed", (buttons[0], buttons[1])));
    }

    fn has(&self, part: Part) -> bool {
        let name = match part {
            Part::Result => "m_result",
            Part::Finale => "m_finale",
            Part::Before => "m_before",
            Part::After => "m_after",
            Part::Asks => "m_asks",
            Part::Leaves => "m_leaves",
            Part::Dawn => "m_dawn",
            Part::Run => "m_run",
            Part::Training => "m_training",
            Part::Ruin => "m_ruin",
            Part::Planet => "m_planet",
            Part::Scouters => return self.done(|| self.get("m_scouters")?.is_truthy()),
            Part::Records => {
                let any = |records: Bound<'_, PyAny>| -> PyResult<bool> {
                    for one in records.try_iter()? {
                        if one?.is_truthy()? {
                            return Ok(true);
                        }
                    }
                    Ok(false)
                };
                return self.done(|| any(self.get("m_records")?));
            }
        };
        self.done(|| Ok(!self.get(name)?.is_none()))
    }

    fn ring(&self) {
        self.call("_ring", ());
    }

    fn joins(&self, new: i64) -> bool {
        self.done(|| self.it.call_method1("_joined", (new,))?.is_truthy())
    }

    fn finale(&self, start: bool) {
        self.call("_finale", (start,));
    }

    fn before(&self, new: [i64; 2]) -> bool {
        self.done(|| {
            self.it
                .call_method1("_before", ((new[0], new[1]),))?
                .is_truthy()
        })
    }

    fn after(&self) {
        self.done(|| self.get("m_after")?.call_method0("step").map(|_| ()));
    }

    fn speak(&self) {
        self.call("_speak", ());
    }

    fn ask(&self, new: i64) {
        self.call("_ask", (new,));
    }

    fn leave(&self) {
        self.call("_leave", ());
    }

    fn dawn(&self) {
        self.call("_dawns", ());
    }

    fn still(&self) -> i64 {
        self.done(|| self.get("m_still")?.extract())
    }

    fn set_still(&self, frames: i64) {
        self.done(|| self.it.setattr("m_still", frames));
    }

    fn hush(&self) {
        self.call("_hush", ());
    }

    fn scout(&self) {
        self.call("_scout", ());
    }

    fn learn(&self, button: i64) {
        self.done(|| {
            self.rounds()?
                .getattr("m_history")?
                .call_method1("step", (button,))
                .map(|_| ())
        });
    }

    fn rest(&self) {
        self.done(|| self.get("m_things")?.call_method0("rest").map(|_| ()));
    }

    fn moves(&self) -> bool {
        self.done(|| self.rounds()?.call_method0("moves")?.is_truthy())
    }

    fn play(&self, buttons: [i64; 2]) {
        self.call("_match", ((buttons[0], buttons[1]),));
    }

    fn leave_area(&self) {
        self.call("_leave_area", ());
    }

    fn turn(&self) {
        self.done(|| self.get("m_things")?.call_method0("turn").map(|_| ()));
    }

    fn crumble(&self) {
        self.call("_crumbles", ());
    }

    fn houses(&self) {
        self.call("_houses", ());
    }

    fn ride(&self) {
        self.call("_ride", ());
    }

    fn roll_film(&self) {
        self.call("_roll_film", ());
    }

    fn news(&self, index: usize) -> Vec<News> {
        self.done(|| {
            let fighter = self.get("m_fighters")?.get_item(index)?;
            let mut all = Vec::new();
            for one in fighter.getattr("m_news")?.try_iter()? {
                let one = one?;
                let what: String = one.get_item(0)?.extract()?;
                let number = || one.get_item(1)?.extract::<i64>();
                all.extend(match what.as_str() {
                    "still" => Some(News::Still),
                    "film" => Some(News::Film(number()?)),
                    "cut" => Some(News::Cut),
                    "slow" => Some(News::Slow(number()?)),
                    _ => None,
                });
            }
            Ok(all)
        })
    }

    fn stands_still(&self, index: usize) -> bool {
        self.done(|| self.it.call_method1("_stands_still", (index,))?.is_truthy())
    }

    fn film(&self, index: usize, which: Option<i64>) {
        self.done(|| {
            let which = match which {
                Some(which) => which,
                None => {
                    let fighter = self.get("m_fighters")?.get_item(index)?;
                    i64::from(fighter.getattr("m_mirrored")?.is_truthy()?)
                }
            };
            self.it.call_method1("film", (index, which)).map(|_| ())
        });
    }

    fn cut(&self, index: usize) {
        self.call("_cut", (index,));
    }

    fn slow(&self, frames: i64) {
        self.done(|| {
            self.rounds()?
                .call_method1("slows", (frames, 3))
                .map(|_| ())
        });
    }

    fn planet(&self) {
        self.call("_turn_planet", ());
    }

    fn slowed(&self) -> i64 {
        self.of_rounds("m_slow")
    }

    fn fights(&self) -> bool {
        self.is_phase(&self.phases.0)
    }

    fn step_rounds(&self, moved: bool) {
        self.done(|| self.rounds()?.call_method1("step", (moved,)).map(|_| ()));
    }

    fn is_next(&self) -> bool {
        self.of_rounds("m_next")
    }

    fn is_elsewhere(&self) -> bool {
        self.done(|| self.rounds()?.call_method0("elsewhere")?.is_truthy())
    }

    fn cheers(&self) -> bool {
        self.is_phase(&self.phases.1)
    }

    fn lost_round(&self) -> bool {
        self.done(|| Ok(!self.rounds()?.getattr("m_winner")?.eq(0)?))
    }

    fn record(&self, moved: bool, ended: bool) {
        self.call("_record", (moved, ended));
    }

    fn knocked_out(&self) {
        self.call("_knocked_out", ());
    }

    fn tremble(&self) {
        self.done(|| self.get("m_trembles")?.call_method0("step").map(|_| ()));
    }

    fn age(&self) {
        self.done(|| {
            let age: i64 = self.get("m_age")?.extract()?;
            self.it.setattr("m_age", age + 1)
        });
    }

    fn rate(&self) {
        self.call("_rate", ());
    }

    fn follows(&self) -> bool {
        self.done(|| self.it.call_method0("_leaves")?.is_truthy())
    }

    fn lose_round(&self) {
        self.done(|| {
            let rating = self.get("m_run")?.getattr("m_rating")?;
            rating.call_method0("lost_round").map(|_| ())
        });
    }

    fn begin(&self, lines: bool) {
        if lines {
            self.call("_choose_lines", ());
        }
        self.call("_begin", ());
    }

    fn end(&self) {
        self.call("_end", ());
    }
}

/// One frame of a `c_fight`; false when the fighters stood still, or began
/// again.
#[pyfunction]
fn play_frame(fight: Bound<'_, PyAny>, buttons: [i64; 2]) -> PyResult<bool> {
    let rounds = fight.py().import("arika.fight.rounds")?;
    let fight = Fight {
        phases: (rounds.getattr("FIGHT")?, rounds.getattr("CHEER")?),
        it: fight,
        error: Cell::new(None),
    };
    let moved = turn::step(&fight, buttons);
    fight.error.take().map_or(Ok(moved), Err)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("START", turn::START)?;
    module.add("STILL", turn::STILL)?;
    module.add_function(wrap_pyfunction!(play_frame, module)?)
}
