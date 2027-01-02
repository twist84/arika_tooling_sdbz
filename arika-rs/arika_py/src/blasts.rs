//! `arika_rules::beams` and `blasts`, asked and told by what Python calls
//! them. `arika/fight/beams.py` and `blasts.py` have what they look like.
use arika_rules::beams::{self, Beam};
use arika_rules::blasts::{self, Blast, State, FASTER};
use arika_rules::shots::Who;
use pyo3::prelude::*;

use crate::actor::Trouble;
use crate::convert::{tuple, wrong, Place};
use crate::shots::{as_pieces, name_of, Link, Thrower, Triple};

/// Who throws something, whom it is for, and where their errors go.
fn both(owner: &Bound<'_, PyAny>) -> PyResult<(Thrower, Thrower, Trouble)> {
    let trouble = Trouble::default();
    let owner = Thrower::new(owner, trouble.clone());
    let target = owner.opponent();
    trouble.check()?;
    let target = target.ok_or_else(|| wrong("a shot needs an opponent"))?;
    Ok((owner, target, trouble))
}

#[pyclass(name = "c_beam_flight", subclass, weakref, module = "arika.rules")]
struct PyBeam {
    beam: Beam<Thrower>,
    hits: Link,
    trouble: Trouble,
    /// Its record, and where it begins.
    #[pyo3(get)]
    m_data: Py<PyAny>,
    #[pyo3(get)]
    m_bone: i64,
    #[pyo3(get)]
    m_offset: Triple,
}

#[pymethods]
impl PyBeam {
    /// One that is `guided` is bent by up and down while the move goes on.
    #[allow(clippy::too_many_arguments)]
    #[new]
    #[pyo3(signature = (owner, data, pieces, hits, bone, offset, level = 1, guided = false))]
    fn new(
        owner: &Bound<'_, PyAny>,
        data: &Bound<'_, PyAny>,
        pieces: i64,
        hits: &Bound<'_, PyAny>,
        bone: i64,
        offset: Place,
        level: usize,
        guided: bool,
    ) -> PyResult<Self> {
        let (owner, target, trouble) = both(owner)?;
        let kind = beams::Kind {
            speed: data.getattr("m_speed")?.extract()?,
            bends: data.getattr("m_bends")?.extract()?,
            most: data.getattr("m_most")?.extract()?,
            life: data.getattr("m_life")?.extract()?,
            frames: data.getattr("m_frames")?.extract()?,
            cone: data.getattr("m_cone")?.extract()?,
        };
        let beam = Beam::new(owner, target, kind, pieces, (hits.len()?, level), guided);
        trouble.check()?;
        Ok(Self {
            beam,
            trouble,
            hits: Link::strong(hits),
            m_data: data.clone().unbind(),
            m_bone: bone,
            m_offset: tuple(offset.0),
        })
    }

    fn start(&mut self, place: Place) -> PyResult<()> {
        self.beam.start(place.0);
        self.trouble.check()
    }

    fn step(&mut self) -> PyResult<()> {
        self.beam.step();
        self.trouble.check()
    }

    /// Whatever it meets does the same to it.
    #[pyo3(signature = (_stage = false, _body = false))]
    fn meet(&mut self, _stage: bool, _body: bool) {
        self.beam.meet();
    }

    /// One piece more, while it is not whole yet; was there room for that?
    fn grow(&mut self) -> bool {
        self.beam.grow()
    }

    fn may_grow(&self) -> bool {
        self.beam.may_grow()
    }

    fn pieces(&self) -> Vec<(Triple, Triple)> {
        as_pieces(self.beam.pieces())
    }

    fn hit<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyAny>>> {
        self.hits.item(py, self.beam.hit())
    }

    /// All pieces are as wide as its record says.
    fn radii(&self) -> Vec<f64> {
        Vec::new()
    }

    /// Only other shots are not hurt twice.
    fn touch(&self) {}

    /// It always meets the stage.
    #[getter]
    fn m_deaf(&self) -> i64 {
        0
    }

    /// From the row of points to the stage.
    fn turned(&self) -> [Triple; 3] {
        self.beam.turned().map(tuple)
    }

    #[getter]
    fn m_owner<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.beam.owner.bound(py)
    }

    #[getter]
    fn m_target<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.beam.target.bound(py)
    }

    #[setter]
    fn set_m_target(&mut self, target: &Bound<'_, PyAny>) {
        self.beam.target = Thrower::new(target, self.trouble.clone());
    }

    #[getter]
    fn m_hits<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyAny>> {
        self.hits.get(py)
    }

    #[getter]
    fn m_state(&self) -> &'static str {
        name_of(self.beam.state)
    }

    #[getter]
    fn m_place(&self) -> Option<Triple> {
        self.beam.place.map(tuple)
    }

    /// Of the row, as if it flew along z.
    #[getter]
    fn m_points(&self) -> Vec<Triple> {
        self.beam.points.iter().copied().map(tuple).collect()
    }

    #[getter]
    fn m_grows(&self) -> i64 {
        self.beam.grows as i64
    }

    #[getter]
    fn m_level(&self) -> usize {
        self.beam.level
    }

    #[getter]
    fn m_left(&self) -> i64 {
        self.beam.left
    }

    #[getter]
    fn m_lit(&self) -> i64 {
        self.beam.lit
    }

    #[getter]
    fn m_life(&self) -> f64 {
        self.beam.life
    }

    #[getter]
    fn m_solid(&self) -> bool {
        self.beam.solid
    }

    #[getter]
    fn m_bend(&self) -> f64 {
        self.beam.bend
    }

    #[getter]
    fn m_pitch(&self) -> f64 {
        self.beam.pitch
    }

    #[getter]
    fn m_yaw(&self) -> f64 {
        self.beam.yaw
    }
}

const STATES: [(State, &str); 4] = [
    (State::Flies, "flies"),
    (State::Waits, "waits"),
    (State::Fades, "fades"),
    (State::Gone, "gone"),
];

#[pyclass(name = "c_blast_flight", subclass, weakref, module = "arika.rules")]
struct PyBlast {
    blast: Blast<Thrower>,
    hits: Link,
    trouble: Trouble,
    /// How wide it is for bodies and blasts, and for the stage.
    #[pyo3(get)]
    m_radius: f64,
    #[pyo3(get)]
    m_wide: f64,
}

#[pymethods]
impl PyBlast {
    /// `data` is how fast it is, for how many frames it lives, how wide it is
    /// for bodies and for the stage, how far it turns in a frame, what it does
    /// not follow, and the steepest aim.
    #[new]
    fn new(
        owner: &Bound<'_, PyAny>,
        data: (f64, i64, f64, f64, f64, f64, Option<f64>),
        level: Option<usize>,
        pitch: f64,
        place: Place,
        hits: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (owner, target, trouble) = both(owner)?;
        let (speed, life, m_radius, m_wide, turn, widest, cone) = data;
        let kind = blasts::Kind {
            speed,
            life,
            turn,
            widest,
            cone,
        };
        let blast = Blast::new(owner, target, kind, level, pitch, place.0);
        trouble.check()?;
        Ok(Self {
            blast,
            trouble,
            hits: Link::strong(hits),
            m_radius,
            m_wide,
        })
    }

    fn step(&mut self) -> PyResult<()> {
        self.blast.step();
        self.trouble.check()
    }

    fn send_back(&mut self) -> PyResult<()> {
        self.blast.send_back();
        self.trouble.check()
    }

    fn ahead(&self) -> Triple {
        tuple(self.blast.ahead())
    }

    /// What it does to somebody; None when its numbers are missing.
    fn hit<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyAny>>> {
        self.hits.item(py, self.blast.level)
    }

    /// Where it began and how it was turned there, once.
    fn take_launch(&mut self) -> Option<(Triple, f64, f64)> {
        let launched = self.blast.launched.take();
        launched.map(|(place, pitch, yaw)| (tuple(place), pitch, yaw))
    }

    #[getter]
    fn m_owner<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.blast.owner.bound(py)
    }

    #[getter]
    fn m_target<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.blast.target.bound(py)
    }

    #[setter]
    fn set_m_target(&mut self, target: &Bound<'_, PyAny>) {
        self.blast.target = Thrower::new(target, self.trouble.clone());
    }

    #[getter]
    fn m_hits<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyAny>> {
        self.hits.get(py)
    }

    #[getter]
    fn m_state(&self) -> &'static str {
        let found = STATES.iter().find(|(state, _)| *state == self.blast.state);
        found.map_or("gone", |(_, name)| name)
    }

    #[setter]
    fn set_m_state(&mut self, name: &str) -> PyResult<()> {
        let found = STATES.iter().find(|(_, known)| *known == name);
        self.blast.state = found.ok_or_else(|| wrong("no such state"))?.0;
        Ok(())
    }

    #[getter]
    fn m_place(&self) -> Triple {
        tuple(self.blast.place)
    }

    #[getter]
    fn m_from(&self) -> Triple {
        tuple(self.blast.from)
    }

    #[getter]
    fn m_pitch(&self) -> f64 {
        self.blast.pitch
    }

    #[setter]
    fn set_m_pitch(&mut self, pitch: f64) {
        self.blast.pitch = pitch;
    }

    #[getter]
    fn m_yaw(&self) -> f64 {
        self.blast.yaw
    }

    #[setter]
    fn set_m_yaw(&mut self, yaw: f64) {
        self.blast.yaw = yaw;
    }

    #[getter]
    fn m_level(&self) -> Option<usize> {
        self.blast.level
    }

    #[getter]
    fn m_back(&self) -> usize {
        self.blast.back
    }

    #[getter]
    fn m_faster(&self) -> f64 {
        self.blast.faster
    }

    #[getter]
    fn m_life(&self) -> i64 {
        self.blast.life
    }

    #[getter]
    fn m_age(&self) -> i64 {
        self.blast.age
    }

    #[getter]
    fn m_shown(&self) -> f64 {
        self.blast.shown
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyBeam>()?;
    module.add_class::<PyBlast>()?;
    module.add("FASTER", FASTER)
}
