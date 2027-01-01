//! `arika_rules::shots`, asked and told by what Python calls them. What a shot
//! looks like is in `arika/fight/shots.py`, whose classes come from this one.
use std::sync::Arc;

use arika_rules::shots::{
    self, Core, Flare, More, Piece, Record, Shot, Shown, Start, State, Tell, Who, CURVES, HUES,
    KIAI, KINDS,
};
use arika_rules::space::Point;
use pyo3::exceptions::{PyAttributeError, PyReferenceError, PyTypeError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyTuple, PyType, PyWeakrefReference};

use crate::actor::Trouble;
use crate::convert::{numbers, tuple, wrong, Place};

pub type Triple = (f64, f64, f64);

/// Something of Python, which does not live longer because of this if it can
/// be told when it is gone.
#[derive(Clone)]
pub enum Link {
    Weak(Arc<Py<PyWeakrefReference>>),
    Strong(Arc<Py<PyAny>>),
}

impl Link {
    pub fn weak(what: &Bound<'_, PyAny>) -> Self {
        match PyWeakrefReference::new(what) {
            Ok(link) => Self::Weak(Arc::new(link.unbind())),
            Err(_) => Self::strong(what),
        }
    }

    pub fn strong(what: &Bound<'_, PyAny>) -> Self {
        Self::Strong(Arc::new(what.clone().unbind()))
    }

    pub fn get<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyAny>> {
        match self {
            Self::Weak(link) => link.bind(py).upgrade(),
            Self::Strong(link) => Some(link.bind(py).clone()),
        }
    }
}

impl Link {
    /// One of them, if there are so many.
    pub fn item<'py>(
        &self,
        py: Python<'py>,
        place: Option<usize>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        match (place, self.get(py)) {
            (Some(place), Some(all)) if place < all.len()? => all.get_item(place).map(Some),
            _ => Ok(None),
        }
    }
}

/// Who throws or meets a shot: a `c_fighter`, or whatever answers like one.
#[derive(Clone)]
pub struct Thrower {
    who: Link,
    trouble: Trouble,
}

impl Thrower {
    pub fn new(who: &Bound<'_, PyAny>, trouble: Trouble) -> Self {
        let who = Link::weak(who);
        Self { who, trouble }
    }

    pub fn bound<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let who = self.who.get(py);
        who.ok_or_else(|| PyReferenceError::new_err("the fighter is gone"))
    }

    /// Once something went wrong nothing else happens until the frame ends.
    fn with<T: Default>(&self, what: impl FnOnce(&Bound<'_, PyAny>) -> PyResult<T>) -> T {
        if self.trouble.is_there() {
            return T::default();
        }
        let done = Python::attach(|py| what(&self.bound(py)?));
        done.unwrap_or_else(|error| {
            self.trouble.set(error);
            T::default()
        })
    }

    /// Its buttons now, plain (0) or as seen from far (1).
    fn buttons(&self, which: usize) -> u32 {
        self.with(|who| {
            who.getattr("m_seen")?
                .get_item(0)?
                .get_item(which)?
                .extract()
        })
    }
}

impl Who for Thrower {
    type Held = Link;

    fn position(&self) -> Point {
        self.with(|who| numbers(&who.getattr("m_position")?))
    }

    fn angle(&self) -> f64 {
        self.with(|who| who.getattr("m_angle")?.extract())
    }

    fn tumble(&self) -> f64 {
        self.with(|who| who.getattr("m_tumble")?.extract())
    }

    fn state(&self) -> i64 {
        self.with(|who| who.getattr("m_state")?.extract())
    }

    fn number(&self) -> i64 {
        self.with(|who| who.getattr("m_moves")?.getattr("m_number")?.extract())
    }

    fn height(&self) -> f64 {
        self.with(|who| who.getattr("m_moves")?.getattr("m_height")?.extract())
    }

    fn opponent(&self) -> Option<Self> {
        self.with(|who| {
            let other = who.getattr("m_other")?;
            Ok((!other.is_none()).then(|| Self::new(&other, self.trouble.clone())))
        })
    }

    fn held(&self) -> u32 {
        self.buttons(0)
    }

    fn steers(&self) -> u32 {
        self.buttons(1)
    }

    fn presses(&self, buttons: u32) -> bool {
        self.with(|who| who.call_method1("presses", (buttons,))?.is_truthy())
    }

    fn attack(&self) -> Link {
        Python::attach(|py| {
            let attack = self.with(|who| Ok(Some(who.getattr("m_attack")?.unbind())));
            Link::weak(attack.unwrap_or_else(|| py.None()).bind(py))
        })
    }

    fn is_at(&self, attack: &Link) -> bool {
        self.with(|who| {
            let (now, then) = (who.getattr("m_attack")?, attack.get(who.py()));
            Ok(then.is_some_and(|then| then.is(&now)))
        })
    }

    fn reach(&self, of: &Self, bone: &str, offset: Point) -> Point {
        self.with(|who| {
            let of = of.bound(who.py())?;
            numbers(&who.call_method1("reach", (of, bone, tuple(offset)))?)
        })
    }

    fn floor_below(&self, place: Point) -> Option<f64> {
        self.with(|who| who.call_method1("floor_below", (tuple(place),))?.extract())
    }

    fn sound_far(&self, number: i64, own: bool) {
        self.with(|who| who.call_method1("sound_far", (number, own)).map(|_| ()));
    }

    fn waves(&self) -> bool {
        self.with(|who| who.getattr("m_waves")?.is_truthy())
    }

    fn eye(&self) -> Option<Point> {
        self.with(|who| {
            let eye = who.getattr("m_eye")?;
            if eye.is_none() {
                return Ok(None);
            }
            let state: String = eye.getattr("m_state")?.extract()?;
            if state != name_of(State::Flies) && state != name_of(State::Hits) {
                return Ok(None);
            }
            numbers(&eye.getattr("m_place")?).map(Some)
        })
    }

    fn grow_eye(&self) {
        self.with(|who| who.getattr("m_eye")?.call_method0("grow").map(|_| ()));
    }
}

pub fn name_of(state: State) -> &'static str {
    match state {
        State::Starts => "starts",
        State::Flies => "flies",
        State::Hits => "hits",
        State::Fades => "fades",
        State::Ends => "ends",
        State::Gone => "gone",
    }
}

fn record(from: &Bound<'_, PyAny>) -> PyResult<Record> {
    let part = |name: &str| -> PyResult<f64> { from.getattr(name)?.extract() };
    Ok(Record {
        at: from.getattr("m_at")?.extract()?,
        flags: from.getattr("m_flags")?.extract()?,
        speed: part("m_speed")?,
        radius: part("m_radius")?,
        wide: part("m_wide")?,
        stage: part("m_stage")?,
        cone: part("m_cone")?,
        looks: part("m_looks")?,
        turns: part("m_turns")?,
        widest: part("m_widest")?,
        steers: part("m_steers")?,
        count: from.getattr("m_count")?.extract()?,
        pause: part("m_pause")?,
        life: part("m_life")?,
    })
}

/// What a shot is like now: its record, which may have grown.
#[pyclass(name = "c_shot_record", frozen, get_all, module = "arika.rules")]
struct PyRecord {
    m_at: Option<i64>,
    m_flags: i64,
    m_speed: f64,
    m_radius: f64,
    m_wide: f64,
    m_stage: f64,
    m_cone: f64,
    m_looks: f64,
    m_turns: f64,
    m_widest: f64,
    m_steers: f64,
    m_count: i64,
    m_pause: f64,
    m_life: f64,
}

impl From<Record> for PyRecord {
    fn from(data: Record) -> Self {
        Self {
            m_at: data.at,
            m_flags: data.flags,
            m_speed: data.speed,
            m_radius: data.radius,
            m_wide: data.wide,
            m_stage: data.stage,
            m_cone: data.cone,
            m_looks: data.looks,
            m_turns: data.turns,
            m_widest: data.widest,
            m_steers: data.steers,
            m_count: data.count,
            m_pause: data.pause,
            m_life: data.life,
        }
    }
}

/// What one is begun with, by the names that Python has for it.
fn begins(given: Option<&Bound<'_, PyDict>>, start: &mut Start) -> PyResult<More> {
    let mut more = More::default();
    for (name, value) in given.into_iter().flatten() {
        let name: String = name.extract()?;
        match name.as_str() {
            "offset" => start.offset = numbers(&value)?,
            "level" => start.level = value.extract()?,
            "look" => start.look = value.extract()?,
            "turn" => start.turn = value.extract()?,
            "pitch" => start.pitch = value.extract()?,
            "spin" => {
                start.spin = match value.extract() {
                    Ok(spin) => [0.0, 0.0, spin],
                    Err(_) => numbers(&value)?,
                }
            }
            "heavy" => more.heavy = value.is_truthy()?,
            "golden" => more.golden = value.is_truthy()?,
            "eager" => more.eager = value.is_truthy()?,
            "hovers" => more.hovers = value.is_truthy()?,
            "late" => more.late = value.is_truthy()?,
            "side" => more.side = value.is_truthy()?,
            "goes_on" => more.goes_on = value.is_truthy()?,
            "button" => more.button = value.extract()?,
            "index" => more.index = Some(value.extract()?),
            "held" => more.held = value.extract()?,
            "way" => more.way = value.extract()?,
            "aside" => more.aside = value.extract()?,
            "waits" => more.waits = Some(value.extract()?),
            "lasts" => more.lasts = Some(value.extract()?),
            "power" => more.power = value.extract()?,
            "scale" => more.scale = Some(value.extract()?),
            "far" => more.far = value.extract()?,
            "bend" => more.bend = value.extract()?,
            "faster" => more.faster = Some(value.extract()?),
            "yaw" => more.yaw = value.extract()?,
            "course" => more.course = value.extract()?,
            "goal" => more.goal = Some(numbers(&value)?),
            "light" => more.light = value.extract()?,
            "back" => more.back = Some(record(&value)?),
            "thrown" => more.thrown = Some(record(&value)?),
            "burst" => more.burst = (!value.is_none()).then(|| record(&value)).transpose()?,
            "falls" => more.falls = Some(record(&value)?),
            "burns" => more.burns = Some(record(&value)?),
            "records" => {
                let [first, then] = [0, 1].map(|index| value.get_item(index));
                more.records = Some([record(&first?)?, record(&then?)?]);
            }
            _ => {
                let what = format!("a shot is not begun with {name:?}");
                return Err(PyTypeError::new_err(what));
            }
        }
    }
    Ok(more)
}

/// One that another shot left behind, on its way to its class.
#[pyclass(name = "c_left_shot", module = "arika.rules")]
struct Ready(Option<Shot<Thrower>>);

/// A shot. The class that comes from this one has the name of its kind, or
/// comes from one that has.
#[pyclass(name = "c_flight", subclass, weakref, module = "arika.rules")]
struct PyShot {
    shot: Shot<Thrower>,
    trouble: Trouble,
}

/// Does something to a shot, and then tells its owner what is seen of that.
fn does<T>(me: &Bound<'_, PyShot>, what: impl FnOnce(&mut Shot<Thrower>) -> T) -> PyResult<T> {
    let (done, flares, owner, trouble) = {
        let mut shot = me.try_borrow_mut()?;
        let done = what(&mut shot.shot);
        let flares = std::mem::take(&mut shot.shot.core.flares);
        let owner = shot.shot.core.owner.clone();
        (done, flares, owner, shot.trouble.clone())
    };
    trouble.check()?;
    if !flares.is_empty() {
        let seen = owner.bound(me.py())?.getattr("m_flares")?;
        for flare in flares {
            seen.call_method1("append", (as_python(me, flare)?,))?;
        }
    }
    Ok(done)
}

/// The name, where or along with what it runs, which one, and what follows.
fn as_python<'py>(me: &Bound<'py, PyShot>, flare: Flare) -> PyResult<Bound<'py, PyAny>> {
    let py = me.py();
    let place = match flare.lies {
        Some(lies) => lying(lies).into_pyobject(py)?.into_any(),
        None => me.clone().into_any(),
    };
    Ok(match flare.then {
        Some(then) => (flare.name, place, flare.group, then)
            .into_pyobject(py)?
            .into_any(),
        None => (flare.name, place, flare.group)
            .into_pyobject(py)?
            .into_any(),
    })
}

fn lying((place, yaw, pitch, size): (Point, f64, f64, f64)) -> (Triple, f64, f64, f64) {
    (tuple(place), yaw, pitch, size)
}

pub fn as_pieces(pieces: Vec<Piece>) -> Vec<(Triple, Triple)> {
    let piece = |(from, to)| (tuple(from), tuple(to));
    pieces.into_iter().map(piece).collect()
}

fn seen(py: Python<'_>, what: Shown) -> PyResult<Py<PyAny>> {
    Ok(match what {
        Shown::Nothing => py.None(),
        Shown::Whole(value) => value.into_pyobject(py)?.into_any().unbind(),
        Shown::Part(value) => value.into_pyobject(py)?.into_any().unbind(),
        Shown::Is(value) => value.into_pyobject(py)?.to_owned().into_any().unbind(),
        Shown::Name(name) => name.into_pyobject(py)?.into_any().unbind(),
        Shown::Numbers(values) => values.into_pyobject(py)?.into_any().unbind(),
        Shown::Places(places) => {
            let places = places.into_iter().map(tuple);
            PyList::new(py, places.collect::<Vec<_>>())?
                .into_any()
                .unbind()
        }
        Shown::Parts(parts) => {
            let parts = parts
                .into_iter()
                .map(|(names, [turn, size, clear])| (names.to_vec(), (turn, size, clear)));
            PyList::new(py, parts.collect::<Vec<_>>())?
                .into_any()
                .unbind()
        }
        Shown::Glows(glows) => glows.into_pyobject(py)?.into_any().unbind(),
    })
}

impl PyShot {
    fn core(&self) -> &Core<Thrower> {
        &self.shot.core
    }
}

#[pymethods]
impl PyShot {
    /// Whose it is, its record, the hits that it has, and the bone where it
    /// begins; then how far from that, and which hit it is.
    #[allow(clippy::too_many_arguments)] // Python has them by name
    #[new]
    #[classmethod]
    #[pyo3(signature = (owner, data = None, hits = None, bone = 0, offset = None, level = 1,
                        **more))]
    fn new(
        cls: &Bound<'_, PyType>,
        owner: &Bound<'_, PyAny>,
        data: Option<&Bound<'_, PyAny>>,
        hits: Option<&Bound<'_, PyAny>>,
        bone: i64,
        offset: Option<Place>,
        level: usize,
        more: Option<&Bound<'_, PyDict>>,
    ) -> PyResult<Self> {
        if let Ok(ready) = owner.cast::<Ready>() {
            let shot = ready.borrow_mut().0.take();
            let shot = shot.ok_or_else(|| wrong("that shot has its class already"))?;
            let trouble = shot.core.owner.trouble.clone();
            return Ok(Self { shot, trouble });
        }
        let (Some(data), Some(hits)) = (data, hits) else {
            return Err(PyTypeError::new_err("a shot needs its record and its hits"));
        };
        let trouble = Trouble::default();
        let mut start = Start {
            bone,
            level,
            offset: offset.map_or([0.0; 3], |offset| offset.0),
            ..Start::default()
        };
        let more = begins(more, &mut start)?;
        let owner = Thrower::new(owner, trouble.clone());
        let target = owner.opponent();
        trouble.check()?;
        let target = target.ok_or_else(|| wrong("a shot needs an opponent"))?;
        let (data, count) = (record(data)?, hits.len()?);
        let classes = cls.mro();
        let names = classes.iter().map(|class| class.cast::<PyType>()?.name());
        let names = names.collect::<PyResult<Vec<_>>>()?;
        let kind = names.iter().find_map(|name| {
            let name = name.to_cow().ok()?;
            KINDS.iter().find(|kind| **kind == name)
        });
        let kind = kind.ok_or_else(|| wrong("there is no such shot"))?;
        let hits = (Link::strong(hits), count);
        let shot = Shot::new(kind, owner, target, data, hits, start, more);
        trouble.check()?;
        let shot = shot.ok_or_else(|| wrong("something that the shot needs is missing"))?;
        Ok(Self { shot, trouble })
    }

    fn start(me: &Bound<'_, Self>, place: Option<Place>) -> PyResult<()> {
        let place = place.map_or([0.0; 3], |place| place.0); // some know it
        does(me, |shot| shot.start(place))
    }

    /// At that place, also if its kind begins somewhere else.
    fn start_at(me: &Bound<'_, Self>, place: Place) -> PyResult<()> {
        does(me, |shot| shot.core.starts(place.0))
    }

    /// One frame.
    fn step(me: &Bound<'_, Self>) -> PyResult<()> {
        does(me, Shot::step)
    }

    /// A body, the stage, or else a blow or another shot.
    #[pyo3(signature = (stage = false, body = false))]
    fn meet(me: &Bound<'_, Self>, stage: bool, body: bool) -> PyResult<()> {
        does(me, |shot| shot.meet(stage, body))
    }

    fn touch(&mut self) {
        self.shot.core.touch();
    }

    /// What it does to whom it meets now, if it does anything.
    fn hit<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyAny>>> {
        self.core().hits.item(py, self.shot.hit())
    }

    fn pieces(&self) -> PyResult<Vec<(Triple, Triple)>> {
        let pieces = self.shot.pieces();
        self.trouble.check()?;
        Ok(as_pieces(pieces))
    }

    fn radii(&self) -> Vec<f64> {
        self.shot.radii()
    }

    fn busy(&self) -> bool {
        self.shot.busy()
    }

    /// What the comparison with the original looks at.
    fn fired<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyTuple>> {
        let (fired, at) = (self.shot.fired(), self.core().data.at);
        let [x, y, z] = fired.offset;
        let (began, bone) = (fired.began, fired.bone);
        (at, began, bone, x, y, z, fired.tilt, fired.turned).into_pyobject(py)
    }

    /// Those that it left since the last time, for their classes in Python.
    fn take_after<'py>(me: &Bound<'py, Self>) -> PyResult<Vec<Bound<'py, PyAny>>> {
        let after = std::mem::take(&mut me.borrow_mut().shot.core.after);
        if after.is_empty() {
            return Ok(Vec::new());
        }
        let classes = me.py().import("arika.fight.shots")?;
        let made = after.into_iter().map(|shot| {
            let kind = classes.getattr(shot.kind)?;
            kind.call1((Ready(Some(shot)),))
        });
        made.collect()
    }

    fn lies(&self) -> (Triple, f64, f64, f64) {
        lying(self.core().lies())
    }

    fn ahead(&self) -> Triple {
        tuple(self.core().ahead())
    }

    // What its owner tells it.

    fn call(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::Call))
    }

    fn charge(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::Charge))
    }

    fn let_fly(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::LetFly))
    }

    fn let_go(me: &Bound<'_, Self>, wide: f64) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::LetGo(wide)))
    }

    fn leave(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::Leave))
    }

    fn grow(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::Grow))
    }

    fn ends(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::End))
    }

    fn carry_fist(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::CarryFist))
    }

    fn throw(me: &Bound<'_, Self>) -> PyResult<bool> {
        does(me, |shot| shot.tell(Tell::Throw))
    }

    /// With another record, up or down and to the side; if it was held for
    /// some time also how long.
    #[pyo3(signature = (data, aimed, power = None))]
    fn send(
        me: &Bound<'_, Self>,
        data: &Bound<'_, PyAny>,
        aimed: (f64, f64),
        power: Option<f64>,
    ) -> PyResult<bool> {
        let data = record(data)?;
        does(me, |shot| {
            shot.tell(match power {
                Some(power) => Tell::SendGlobe(data, aimed, power),
                None => Tell::Send(data, aimed),
            })
        })
    }

    /// Up or down, and to the side, to where it goes.
    fn aims(&self, cone: f64) -> PyResult<(f64, f64)> {
        let aimed = self.core().aims_within(cone);
        self.trouble.check()?;
        Ok(aimed)
    }

    /// Turn to the opponent; which way that is.
    fn aim(&mut self) -> PyResult<f64> {
        let yaw = self.shot.core.aim_at_target();
        self.trouble.check()?;
        Ok(yaw)
    }

    /// Where it goes.
    fn goal(&self) -> PyResult<Triple> {
        let goal = self.core().goal();
        self.trouble.check()?;
        Ok(tuple(goal))
    }

    #[setter]
    fn set_m_told(me: &Bound<'_, Self>, told: bool) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Told(told))).map(|_| ())
    }

    #[setter]
    fn set_m_grows(me: &Bound<'_, Self>, grows: bool) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Grows(grows))).map(|_| ())
    }

    #[setter]
    fn set_m_leaves(me: &Bound<'_, Self>, leaves: bool) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Leaves(leaves))).map(|_| ())
    }

    #[setter]
    fn set_m_done(me: &Bound<'_, Self>, done: i64) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Done(done))).map(|_| ())
    }

    #[setter]
    fn set_m_steered(me: &Bound<'_, Self>, steered: bool) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Steered(steered))).map(|_| ())
    }

    #[setter]
    fn set_m_phase(me: &Bound<'_, Self>, phase: i64) -> PyResult<()> {
        does(me, |shot| shot.tell(Tell::Phase(phase))).map(|_| ())
    }

    // What all of them have.

    #[getter]
    fn m_owner<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.core().owner.bound(py)
    }

    #[getter]
    fn m_target<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.core().target.bound(py)
    }

    #[setter]
    fn set_m_target(&mut self, target: &Bound<'_, PyAny>) {
        self.shot.core.target = Thrower::new(target, self.trouble.clone());
    }

    #[getter]
    fn m_hits<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyAny>> {
        self.core().hits.get(py)
    }

    #[getter]
    fn m_data(&self) -> PyRecord {
        self.core().data.into()
    }

    #[getter]
    fn m_state(&self) -> &'static str {
        name_of(self.core().state)
    }

    #[getter]
    fn m_place(&self) -> Option<Triple> {
        let core = self.core();
        core.placed.then(|| tuple(core.place))
    }

    #[getter]
    fn m_from(&self) -> Option<Triple> {
        let core = self.core();
        core.placed.then(|| tuple(core.from))
    }

    #[getter]
    fn m_number(&self) -> i64 {
        self.core().number
    }

    #[getter]
    fn m_level(&self) -> usize {
        self.core().level
    }

    #[setter]
    fn set_m_level(&mut self, level: usize) {
        self.shot.core.level = level;
    }

    #[getter]
    fn m_began(&self) -> usize {
        self.core().began
    }

    #[getter]
    fn m_bone(&self) -> i64 {
        self.core().start.bone
    }

    #[getter]
    fn m_offset(&self) -> Triple {
        tuple(self.core().start.offset)
    }

    #[getter]
    fn m_look(&self) -> Option<&str> {
        self.core().start.look.as_deref()
    }

    #[getter]
    fn m_pitch(&self) -> f64 {
        self.core().pitch
    }

    #[setter]
    fn set_m_pitch(&mut self, pitch: f64) {
        self.shot.core.pitch = pitch;
    }

    #[getter]
    fn m_yaw(&self) -> f64 {
        self.core().yaw
    }

    #[setter]
    fn set_m_yaw(&mut self, yaw: f64) {
        self.shot.core.yaw = yaw;
    }

    #[setter]
    fn set_m_aims(&mut self, aims: bool) {
        self.shot.core.aims = aims;
    }

    #[getter]
    fn m_spin(&self) -> Triple {
        tuple(self.core().spin)
    }

    #[getter]
    fn m_age(&self) -> i64 {
        self.core().age
    }

    #[getter]
    fn m_life(&self) -> f64 {
        self.core().life
    }

    #[setter]
    fn set_m_life(&mut self, life: f64) {
        self.shot.core.life = life;
    }

    #[getter]
    fn m_count(&self) -> i64 {
        self.core().count
    }

    #[getter]
    fn m_flags(&self) -> i64 {
        self.core().flags
    }

    #[getter]
    fn m_solid(&self) -> bool {
        self.core().solid
    }

    #[getter]
    fn m_deaf(&self) -> i64 {
        self.core().deaf
    }

    #[setter]
    fn set_m_deaf(&mut self, deaf: i64) {
        self.shot.core.deaf = deaf;
    }

    #[getter]
    fn m_shown(&self) -> f64 {
        self.core().shown
    }

    #[getter]
    fn m_size(&self) -> Triple {
        tuple(self.core().size)
    }

    /// What only its kind has.
    fn __getattr__(me: &Bound<'_, Self>, name: &str) -> PyResult<Py<PyAny>> {
        let shown = me.try_borrow()?.shot.shown(name);
        let shown = shown.ok_or_else(|| {
            let class = me.get_type().name().map(|name| name.to_string());
            let class = class.unwrap_or_default();
            PyAttributeError::new_err(format!("{class:?} has no {name:?}"))
        })?;
        seen(me.py(), shown)
    }
}

/// An angle that goes after another one.
#[pyfunction]
fn follow(angle: f64, wanted: f64, step: f64, widest: f64) -> f64 {
    shots::follow(angle, wanted, step, widest)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();
    module.add_class::<PyShot>()?;
    module.add_class::<PyRecord>()?;
    module.add_function(wrap_pyfunction!(follow, module)?)?;
    // For the comparison with the ELF.
    let curves = PyDict::new(py);
    for (place, keys) in CURVES {
        curves.set_item(place, keys.to_vec())?;
    }
    module.add("CURVES", curves)?;
    let hues = PyDict::new(py);
    for (place, keys) in HUES {
        hues.set_item(place, keys.to_vec())?;
    }
    module.add("HUES", hues)?;
    module.add("KIAI", KIAI)
}
