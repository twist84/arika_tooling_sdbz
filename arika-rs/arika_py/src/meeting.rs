//! `arika_rules::meeting` for the `c_blasts` of a match.
use std::cell::{Cell, RefCell};
use std::collections::HashMap;

use arika_rules::meeting::{self, Ball, Flying, Scene, Strikes};
use arika_rules::shots::Piece;
use arika_rules::space::Point;
use pyo3::prelude::*;

use crate::convert::{numbers, tuple, wrong};

/// The match, its fighters and what flies. What went wrong first is raised at
/// the end, and nothing else happens until then.
struct Blasts<'py> {
    all: Bound<'py, PyAny>,
    fighters: Vec<Bound<'py, PyAny>>,
    blasts: Vec<Bound<'py, PyAny>>,
    beams: Vec<Bound<'py, PyAny>>,
    foes: Option<Bound<'py, PyAny>>,
    /// The blow that hits now.
    blow: Option<Bound<'py, PyAny>>,
    bodies: RefCell<HashMap<usize, Vec<Ball>>>,
    error: Cell<Option<PyErr>>,
}

fn list<'py>(all: &Bound<'py, PyAny>, name: &str) -> PyResult<Vec<Bound<'py, PyAny>>> {
    all.getattr(name)?.try_iter()?.collect()
}

fn balls(from: &Bound<'_, PyAny>) -> PyResult<Vec<Ball>> {
    let ball = |ball: PyResult<Bound<'_, PyAny>>| -> PyResult<Ball> {
        let ball = ball?;
        Ok((numbers(&ball.get_item(0)?)?, ball.get_item(1)?.extract()?))
    };
    from.try_iter()?.map(ball).collect()
}

impl<'py> Blasts<'py> {
    fn new(all: &Bound<'py, PyAny>) -> PyResult<Self> {
        let foes = all.getattr("m_foes")?;
        Ok(Self {
            fighters: list(all, "m_fighters")?,
            blasts: list(all, "m_blasts")?,
            beams: list(all, "m_beams")?,
            foes: (!foes.is_none()).then_some(foes),
            blow: None,
            bodies: RefCell::default(),
            error: Cell::new(None),
            all: all.clone(),
        })
    }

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

    fn shot(&self, shot: Flying) -> &Bound<'py, PyAny> {
        match shot {
            Flying::Blast(index) => &self.blasts[index],
            Flying::Beam(index) => &self.beams[index],
        }
    }

    fn place_of(&self, fighter: &Bound<'py, PyAny>) -> PyResult<usize> {
        let place = self.fighters.iter().position(|one| one.is(fighter));
        place.ok_or_else(|| wrong("a shot of somebody who is not in the match"))
    }
}

impl Scene for Blasts<'_> {
    fn fighters(&self) -> usize {
        self.fighters.len()
    }

    fn blow(&mut self, fighter: usize) -> Option<i64> {
        let blow = self.done(|| {
            let hit = self.fighters[fighter].call_method1("strikes", (true,))?;
            if hit.is_none() {
                return Ok(None);
            }
            Ok(Some((hit.getattr("m_flags")?.extract()?, hit)))
        });
        let (flags, hit) = blow.unzip();
        self.blow = hit;
        flags
    }

    fn blow_balls(&self, fighter: usize) -> Vec<Ball> {
        self.done(|| {
            let ask = self.all.getattr("m_blow")?;
            balls(&ask.call1((&self.fighters[fighter], &self.blow))?)
        })
    }

    fn body(&self, fighter: usize) -> Vec<Ball> {
        if let Some(body) = self.bodies.borrow().get(&fighter) {
            return body.clone();
        }
        let body = self.done(|| {
            let ask = self.all.getattr("m_body")?;
            balls(&ask.call1((&self.fighters[fighter],))?)
        });
        self.bodies.borrow_mut().insert(fighter, body.clone());
        body
    }

    fn position(&self, fighter: usize) -> Point {
        self.done(|| numbers(&self.fighters[fighter].getattr("m_position")?))
    }

    fn grown(&self, fighter: usize) -> f64 {
        self.done(|| self.fighters[fighter].getattr("m_grown")?.extract())
    }

    fn is_safe(&self, fighter: usize) -> bool {
        self.done(|| self.fighters[fighter].getattr("m_safe")?.is_truthy())
    }

    fn foes(&self, fighter: usize) -> Option<Vec<usize>> {
        let foes = self.foes.as_ref()?;
        Some(self.done(|| {
            let found = foes.call1((&self.fighters[fighter],))?;
            let place = |one: PyResult<_>| self.place_of(&one?);
            found.try_iter()?.map(place).collect()
        }))
    }

    fn catches(&self, fighter: usize) {
        self.done(|| self.fighters[fighter].setattr("m_caught", true));
    }

    fn blasts(&self) -> Vec<usize> {
        let flies = |&index: &usize| {
            let state = || self.blasts[index].getattr("m_state")?.eq("flies");
            self.done(state)
        };
        (0..self.blasts.len()).filter(flies).collect()
    }

    fn beams(&self) -> Vec<usize> {
        let does =
            |&index: &usize| {
                self.done(|| {
                    let beam = &self.beams[index];
                    Ok(beam.getattr("m_state")?.eq("flies")?
                        && beam.getattr("m_solid")?.is_truthy()?)
                })
            };
        (0..self.beams.len()).filter(does).collect()
    }

    fn owner(&self, shot: Flying) -> usize {
        self.done(|| self.place_of(&self.shot(shot).getattr("m_owner")?))
    }

    fn target(&self, shot: Flying) -> usize {
        self.done(|| self.place_of(&self.shot(shot).getattr("m_target")?))
    }

    fn set_target(&self, shot: Flying, fighter: usize) {
        self.done(|| self.shot(shot).setattr("m_target", &self.fighters[fighter]));
    }

    fn pieces(&self, shot: Flying, for_bodies: bool) -> Vec<(Piece, f64)> {
        self.done(|| {
            let one = self.shot(shot);
            if let Flying::Blast(_) = shot {
                let from = numbers(&one.getattr("m_from")?)?;
                let piece = (from, numbers(&one.getattr("m_place")?)?);
                return Ok(vec![(piece, one.getattr("m_radius")?.extract()?)]);
            }
            let width = if for_bodies { "m_radius" } else { "m_wide" };
            let width: f64 = one.getattr("m_data")?.getattr(width)?.extract()?;
            let own: Vec<f64> = one.call_method0("radii")?.extract()?;
            let mut pieces = Vec::new();
            for (index, piece) in one.call_method0("pieces")?.try_iter()?.enumerate() {
                let piece = piece?;
                let ends = (numbers(&piece.get_item(0)?)?, numbers(&piece.get_item(1)?)?);
                match own.get(index) {
                    Some(&own) => pieces.push((ends, own)),
                    None if own.is_empty() => pieces.push((ends, width)),
                    None => break,
                }
            }
            Ok(pieces)
        })
    }

    fn stage_width(&self, shot: Flying) -> f64 {
        self.done(|| {
            let one = self.shot(shot);
            let width = match shot {
                Flying::Blast(_) => one.getattr("m_wide")?,
                Flying::Beam(_) => one.getattr("m_data")?.getattr("m_stage")?,
            };
            width.extract()
        })
    }

    fn strikes(&self, shot: Flying) -> Option<Strikes> {
        self.done(|| {
            let one = self.shot(shot);
            let hit = one.call_method0("hit")?;
            if hit.is_none() {
                return Ok(None);
            }
            Ok(Some(Strikes {
                flags: hit.getattr("m_flags")?.extract()?,
                pitch: one.getattr("m_pitch")?.extract()?,
            }))
        })
    }

    fn heard(&self, shot: Flying, sound: i64) {
        self.done(|| {
            let owner = self.shot(shot).getattr("m_owner")?;
            owner.call_method1("sound", (sound,)).map(|_| ())
        });
    }

    fn send_back(&self, blast: usize) {
        self.done(|| self.blasts[blast].call_method0("send_back").map(|_| ()));
    }

    fn end(&self, blast: usize) {
        self.done(|| self.blasts[blast].setattr("m_state", "gone"));
    }

    fn levels(&self, beam: usize) -> Vec<usize> {
        self.done(|| {
            let levels = self.beams[beam].getattr_opt("LEVELS")?;
            levels.map_or(Ok(Vec::new()), |levels| levels.extract())
        })
    }

    fn set_level(&self, beam: usize, level: usize) {
        self.done(|| self.beams[beam].setattr("m_level", level));
    }

    fn meets(&self, beam: usize, stage: bool, body: bool) {
        self.done(|| {
            self.beams[beam]
                .call_method1("meet", (stage, body))
                .map(|_| ())
        });
    }

    fn touches(&self, beam: usize) {
        self.done(|| self.beams[beam].call_method0("touch").map(|_| ()));
    }

    fn is_deaf(&self, beam: usize) -> bool {
        self.done(|| {
            let deaf: i64 = self.beams[beam].getattr("m_deaf")?.extract()?;
            if deaf > 0 {
                self.beams[beam].setattr("m_deaf", deaf - 1)?;
            }
            Ok(deaf > 0)
        })
    }

    fn take(&mut self, shot: Flying, fighter: usize, place: Point, pitch: f64) {
        self.done(|| {
            let (one, who) = (self.shot(shot), &self.fighters[fighter]);
            let (hit, owner) = (one.call_method0("hit")?, one.getattr("m_owner")?);
            let yaw = one.getattr("m_yaw")?;
            let goes: f64 = match shot {
                Flying::Blast(_) => one.getattr("m_pitch")?.extract()?,
                Flying::Beam(_) => pitch,
            };
            self.all
                .getattr("m_met")?
                .call_method1("append", ((who, &hit, &owner, &yaw, goes),))?;
            who.call_method1("take", (hit, owner, yaw, true, tuple(place), pitch))?;
            Ok(())
        });
        self.bodies.borrow_mut().clear();
    }

    fn lands(&mut self, shot: Flying, (start, end): Piece, radius: f64) -> bool {
        self.done(|| {
            let what = (self.shot(shot), tuple(start), tuple(end), radius);
            self.all.call_method1("lands", what)?.is_truthy()
        })
    }
}

/// One frame of what all shots of a match meet.
#[pyfunction]
fn meet(blasts: &Bound<'_, PyAny>) -> PyResult<()> {
    let mut scene = Blasts::new(blasts)?;
    meeting::meet(&mut scene);
    scene.error.take().map_or(Ok(()), Err)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(meet, module)?)
}
