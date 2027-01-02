//! `arika_rules::rounds` for the fighters of a match.
use arika_rules::bout::{self, Follows};
use arika_rules::rounds::{Change, Kind, Phase, Rounds, Stands, Winner, Words};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

use crate::convert::wrong;

/// Who wins when nobody does.
const NOBODY: i64 = -1;

const PHASES: [(Phase, &str); 7] = [
    (Phase::Begin, "begin"),
    (Phase::Fight, "fight"),
    (Phase::Over, "over"),
    (Phase::Wait, "wait"),
    (Phase::Fade, "fade"),
    (Phase::Cheer, "cheer"),
    (Phase::Leave, "leave"),
];
const KINDS: [(Kind, &str); 3] = [
    (Kind::Match, "match"),
    (Kind::LastStanding, "last standing"),
    (Kind::Endless, "endless"),
];

fn number(winner: Option<Winner>) -> Option<i64> {
    winner.map(|winner| match winner {
        Winner::Nobody => NOBODY,
        Winner::Fighter(who) => who as i64,
    })
}

fn winner(who: i64) -> Winner {
    usize::try_from(who).map_or(Winner::Nobody, Winner::Fighter)
}

/// How a `c_words` begins.
fn words(words: Words) -> (&'static str, i64) {
    match words {
        Words::Draw => ("draw", 0),
        Words::Perfect => ("perfect", 1),
        Words::Knockout => ("knockout", 1),
        Words::TimeUp => ("time up", 0),
        Words::Winner => ("winner", 0),
        Words::Won => ("winner", 1),
        Words::Lost => ("winner", 2),
    }
}

/// The rounds of a match. The class that comes from it writes the words, and
/// begins with `rules`.
#[pyclass(name = "c_judge", subclass, module = "arika.rules")]
struct PyJudge {
    rounds: Rounds,
    /// A `c_tally`: then results follow.
    tally: Option<Py<PyAny>>,
    /// Or those of a card do.
    #[pyo3(get, set)]
    m_waits: bool,
    /// The super gauges at the beginning of a round, and of a match.
    #[pyo3(get, set)]
    m_supers: Vec<i64>,
    #[pyo3(get, set)]
    m_starts: Vec<i64>,
}

fn stands(fighter: &Bound<'_, PyAny>) -> PyResult<Stands> {
    let mut hurt_by = Vec::new();
    for news in fighter.getattr("m_news")?.try_iter()? {
        let news = news?;
        if news.get_item(0)?.eq("hurt")? {
            hurt_by.push(news.get_item(2)?.extract()?);
        }
    }
    Ok(Stands {
        health: fighter.getattr("m_health")?.extract()?,
        is_beaten: fighter.call_method0("beaten")?.is_truthy()?,
        hurt_by,
    })
}

impl PyJudge {
    fn now(&self) -> Rounds {
        let mut rounds = self.rounds.clone();
        rounds.has_results = self.tally.is_some() || self.m_waits;
        rounds
    }
}

#[pymethods]
impl PyJudge {
    #[new]
    #[pyo3(signature = (*_args, **_names))]
    fn new(_args: &Bound<'_, PyTuple>, _names: Option<&Bound<'_, PyDict>>) -> Self {
        Self {
            rounds: Rounds::new(Kind::Match, None, 1, (false, true)),
            tally: None,
            m_waits: false,
            m_supers: vec![0; 2],
            m_starts: vec![0; 2],
        }
    }

    fn rules(
        &mut self,
        kind: &str,
        seconds: Option<f64>,
        wins: i64,
        scene: bool,
        versus: bool,
    ) -> PyResult<()> {
        let found = KINDS.iter().find(|(_, name)| *name == kind);
        let (kind, _) = found.ok_or_else(|| wrong("no such kind of rounds"))?;
        self.rounds = Rounds::new(*kind, seconds, wins, (scene, versus));
        Ok(())
    }

    /// 0x3E8A80: a round of new fighters, who have to wait.
    fn open(&mut self, fighters: Vec<Bound<'_, PyAny>>) -> PyResult<()> {
        self.rounds.begin();
        for (index, fighter) in fighters.iter().enumerate() {
            let gauge = self.m_supers.get(index).copied();
            fighter.setattr("m_super", gauge.unwrap_or(0))?;
            fighter.setattr("m_held", true)?;
            fighter.setattr("m_counts", false)?;
        }
        Ok(())
    }

    /// One frame; `has_said` tells that the words are over. Which words come
    /// now, if any, and whether the gauges show who won.
    fn judge(
        &mut self,
        fighters: Vec<Bound<'_, PyAny>>,
        has_said: bool,
    ) -> PyResult<(Option<(&'static str, i64)>, bool)> {
        let (mut rounds, mut error) = (self.now(), None);
        let changes = rounds.step(fighters.len(), has_said, || {
            let all: PyResult<_> = fighters.iter().map(stands).collect();
            all.unwrap_or_else(|wrong| {
                error = Some(wrong);
                Vec::new()
            })
        });
        if let Some(error) = error {
            return Err(error);
        }
        self.rounds = rounds;
        let (mut says, mut marks) = (None, false);
        for change in changes {
            match change {
                Change::Holds(who, is) => fighters[who].setattr("m_held", is)?,
                Change::Counts(who, is) => fighters[who].setattr("m_counts", is)?,
                Change::Says(what) => says = Some(words(what)),
                Change::Marks => marks = true,
                Change::KeepsSupers => {
                    let gauge = |one: &Bound<'_, PyAny>| one.getattr("m_super")?.extract();
                    self.m_supers = fighters.iter().map(gauge).collect::<PyResult<_>>()?;
                }
                Change::Renews => {
                    self.m_supers = self.m_starts.clone();
                    for fighter in &fighters {
                        fighter.getattr("m_skills")?.setattr("m_eaten", false)?;
                    }
                }
                Change::Tells(winner) => {
                    if let (Some(tally), Some(py)) = (&self.tally, fighters.first().map(Bound::py))
                    {
                        tally.call_method1(py, "count", (number(Some(winner)),))?;
                    }
                }
            }
        }
        Ok((says, marks))
    }

    /// Go on to another phase.
    fn go(&mut self, phase: &str) -> PyResult<()> {
        let found = PHASES.iter().find(|(_, name)| *name == phase);
        let (phase, _) = found.ok_or_else(|| wrong("no such phase of a round"))?;
        self.rounds.go(*phase);
        Ok(())
    }

    /// Who is left of many, or None.
    fn finish(&mut self, who: Option<usize>) {
        self.rounds
            .finish(who.map_or(Winner::Nobody, Winner::Fighter));
    }

    /// Who has won the match; None while nobody has.
    fn won(&self) -> Option<i64> {
        number(self.rounds.won())
    }

    /// 0x3E5160: the winner, or whoever played against the machine.
    fn shown(&self) -> Option<i64> {
        number(self.rounds.shown())
    }

    /// Half as fast after a knockout: do the fighters move now?
    fn moves(&self) -> bool {
        self.rounds.moves()
    }

    /// 0x2D5220: a move may ask for it, but not after a knockout.
    fn slows(&mut self, frames: i64, every: i64) {
        self.rounds.slows(frames, every);
    }

    /// Is this the picture behind the results? A draw has none.
    fn stays(&self) -> bool {
        self.now().stays()
    }

    /// Is the winner shown by a scene?
    fn elsewhere(&self) -> bool {
        self.rounds.is_elsewhere()
    }

    fn is_final(&self) -> bool {
        self.rounds.is_final()
    }

    /// May the match be paused, if no scene is busy?
    fn pauses(&self, is_busy: bool) -> bool {
        bout::pauses(is_busy, &self.rounds)
    }

    /// 0x3E75D0: what follows a match of a game: 'results', 'give up',
    /// 'asks', 'won', 'waits', or None while it is not over.
    fn follows(&self, is_rated: bool) -> Option<&'static str> {
        match bout::follows(&self.now(), is_rated) {
            Follows::Nothing => None,
            Follows::Results => Some("results"),
            Follows::GivesUp => Some("give up"),
            Follows::Asks => Some("asks"),
            Follows::Won => Some("won"),
            Follows::Waits => Some("waits"),
        }
    }

    #[getter]
    fn m_phase(&self) -> &'static str {
        let found = PHASES.iter().find(|(phase, _)| *phase == self.rounds.phase);
        found.map_or("", |(_, name)| name)
    }

    #[getter]
    fn m_age(&self) -> i64 {
        self.rounds.age
    }

    #[getter]
    fn m_slow(&self) -> i64 {
        self.rounds.slow
    }

    /// Seconds of the round, or None.
    #[getter]
    fn m_left(&self) -> Option<f64> {
        self.rounds.left
    }

    /// Rounds that a winner needs, that both have, and that were before.
    #[getter]
    fn m_needed(&self) -> i64 {
        self.rounds.needed
    }

    #[getter]
    fn m_wins(&self) -> Vec<i64> {
        self.rounds.wins.to_vec()
    }

    #[setter]
    fn set_m_wins(&mut self, wins: [i64; 2]) {
        self.rounds.wins = wins;
    }

    #[getter]
    fn m_before(&self) -> i64 {
        self.rounds.before
    }

    #[setter]
    fn set_m_before(&mut self, before: i64) {
        self.rounds.before = before;
    }

    /// Of the round; None while it runs.
    #[getter]
    fn m_winner(&self) -> Option<i64> {
        number(self.rounds.winner)
    }

    /// Of the match that is over.
    #[getter]
    fn m_ended(&self) -> Option<i64> {
        number(self.rounds.ended)
    }

    #[setter]
    fn set_m_ended(&mut self, who: Option<i64>) {
        self.rounds.ended = who.map(winner);
    }

    /// The fighters have to be put back.
    #[getter]
    fn m_next(&self) -> bool {
        self.rounds.next
    }

    #[setter]
    fn set_m_next(&mut self, is: bool) {
        self.rounds.next = is;
    }

    #[getter]
    fn m_speaks(&self) -> bool {
        self.rounds.speaks
    }

    #[setter]
    fn set_m_speaks(&mut self, is: bool) {
        self.rounds.speaks = is;
    }

    #[getter]
    fn m_goes_on(&self) -> bool {
        self.rounds.goes_on
    }

    #[setter]
    fn set_m_goes_on(&mut self, is: bool) {
        self.rounds.goes_on = is;
    }

    #[getter]
    fn m_tally(&self, py: Python<'_>) -> Option<Py<PyAny>> {
        self.tally.as_ref().map(|tally| tally.clone_ref(py))
    }

    #[setter]
    fn set_m_tally(&mut self, tally: Option<Py<PyAny>>) {
        self.tally = tally;
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyJudge>()
}
