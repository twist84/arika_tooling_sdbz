//! `arika_rules::matches` and `arika_rules::crowd` for the fighters of a match
//! and what Python has around them.
use std::cell::Cell;

use arika_rules::bout::{self, Smashes};
use arika_rules::crowd::{self, Crowd, People, Ring};
use arika_rules::matches::{self, Scene, Spot};
use arika_rules::rounds::Winner;
use arika_rules::space::Point;
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::convert::{numbers, tuple, wrong};

/// What went wrong first is raised at the end, and nothing else happens until
/// then.
struct Fight<'py> {
    fighters: Vec<Bound<'py, PyAny>>,
    camera: Option<Bound<'py, PyAny>>,
    meets: Option<Bound<'py, PyAny>>,
    pose: Option<Bound<'py, PyAny>>,
    blasts: Option<Bound<'py, PyAny>>,
    smash: Option<Bound<'py, PyAny>>,
    /// The `c_rumble`, if it is one.
    rumble: Option<Bound<'py, PyAny>>,
    error: Cell<Option<PyErr>>,
}

fn list<'py>(all: &Bound<'py, PyAny>) -> PyResult<Vec<Bound<'py, PyAny>>> {
    all.try_iter()?.collect()
}

fn hit<'py>(hit: Bound<'py, PyAny>) -> PyResult<Option<Bound<'py, PyAny>>> {
    Ok((!hit.is_none()).then_some(hit))
}

fn rumbles<'py>(rumble: &Bound<'py, PyAny>) -> PyResult<Fight<'py>> {
    let of = |name: &str| rumble.getattr_opt(name);
    Ok(Fight {
        fighters: list(&rumble.getattr("m_fighters")?)?,
        camera: of("m_camera")?,
        meets: of("_meets")?,
        pose: of("_pose")?,
        blasts: of("m_blasts")?,
        smash: of("_smash")?,
        rumble: Some(rumble.clone()),
        error: Cell::new(None),
    })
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

    fn check(&self) -> PyResult<()> {
        self.error.take().map_or(Ok(()), Err)
    }

    fn place_of(&self, fighter: &Bound<'py, PyAny>) -> Option<usize> {
        self.fighters.iter().position(|one| one.is(fighter))
    }

    fn truth(&self, who: usize, name: &str) -> bool {
        self.done(|| self.fighters[who].getattr(name)?.is_truthy())
    }

    fn set<'a, T: IntoPyObject<'py>>(&'a self, who: usize, name: &str, value: T) {
        self.done(|| self.fighters[who].setattr(name, value));
    }

    fn call(&self, who: usize, name: &str) {
        self.done(|| self.fighters[who].call_method0(name).map(|_| ()));
    }

    fn of_rumble(&self) -> PyResult<&Bound<'py, PyAny>> {
        let rumble = self.rumble.as_ref();
        rumble.ok_or_else(|| wrong("this is not a rumble"))
    }

    fn of_blasts(&self, name: &str) {
        if let Some(blasts) = &self.blasts {
            self.done(|| blasts.call_method0(name).map(|_| ()));
        }
    }
}

impl People for Fight<'_> {
    fn count(&self) -> usize {
        self.fighters.len()
    }

    fn state(&self, who: usize) -> i64 {
        self.done(|| self.fighters[who].getattr("m_state")?.extract())
    }

    fn position(&self, who: usize) -> Point {
        self.done(|| numbers(&self.fighters[who].getattr("m_position")?))
    }

    fn is_beaten(&self, who: usize) -> bool {
        self.done(|| self.fighters[who].call_method0("beaten")?.is_truthy())
    }

    fn is_played(&self, who: usize) -> bool {
        self.done(|| Ok(self.fighters[who].getattr("m_computer")?.is_none()))
    }

    fn other(&self, who: usize) -> Option<usize> {
        self.done(|| Ok(self.place_of(&self.fighters[who].getattr("m_other")?)))
    }

    fn set_other(&self, who: usize, other: usize) {
        self.set(who, "m_other", &self.fighters[other]);
    }

    fn is_absent(&self, who: usize) -> bool {
        self.truth(who, "m_absent")
    }

    fn set_absent(&self, who: usize, is: bool) {
        self.set(who, "m_absent", is);
    }

    fn set_tether(&self, who: usize, most: f64) {
        self.set(who, "m_tether", most);
    }

    fn begin_in_crowd(&self, who: usize, frail: f64) {
        self.set(who, "m_first", true);
        self.set(who, "m_frail", frail);
    }
}

impl<'py> Scene for Fight<'py> {
    type Hit = Bound<'py, PyAny>;

    fn clear_news(&self, who: usize) {
        self.call(who, "clear_news");
    }

    fn step(&self, who: usize, held: i64) {
        self.done(|| self.fighters[who].call_method1("step", (held,)).map(|_| ()));
    }

    fn push_apart(&self, one: usize, two: usize) {
        self.done(|| {
            let [one, two] = [one, two].map(|who| self.fighters[who].cast());
            crate::mover::push_apart(one?, two?).map(|_| ())
        });
    }

    fn settle(&self, who: usize) {
        self.call(who, "settle");
    }

    fn look(&self, who: usize) {
        self.call(who, "look");
    }

    fn shots_fly(&self) {
        self.of_blasts("step");
    }

    fn pose(&self) {
        if let Some(pose) = &self.pose {
            self.done(|| pose.call0().map(|_| ()));
            self.of_blasts("settle");
        }
    }

    fn shots_meet(&self) {
        self.of_blasts("meet");
    }

    fn camera_step(&self) {
        if let Some(camera) = &self.camera {
            self.done(|| camera.call_method0("step").map(|_| ()));
        }
    }

    fn waits_for(&self, who: usize) -> Option<Self::Hit> {
        self.done(|| hit(self.fighters[who].call_method0("waits_for")?))
    }

    fn swings(&self, who: usize) -> bool {
        self.done(|| self.fighters[who].call_method0("swings")?.is_truthy())
    }

    fn strikes(&self, who: usize, again: bool) -> Option<Self::Hit> {
        // A match without a stage does not ask for what would meet it.
        if again && self.smash.is_none() {
            return None;
        }
        self.done(|| {
            let who = &self.fighters[who];
            hit(if again {
                who.call_method1("strikes", (true,))?
            } else {
                who.call_method0("strikes")?
            })
        })
    }

    fn flags(&self, hit: &Self::Hit) -> i64 {
        self.done(|| hit.getattr("m_flags")?.extract())
    }

    fn meets(&self, one: usize, two: usize, hit: &Self::Hit) -> Option<Spot> {
        let meets = self.meets.as_ref()?;
        self.done(|| {
            let spot = meets.call1((&self.fighters[one], &self.fighters[two], hit))?;
            if !spot.is_truthy()? {
                return Ok(None);
            }
            // True: yes, but nobody knows where.
            let is_known = spot.len().is_ok();
            Ok(Some(is_known.then(|| numbers(&spot)).transpose()?))
        })
    }

    fn is_safe(&self, who: usize) -> bool {
        self.truth(who, "m_safe")
    }

    fn is_ungrabbed(&self, who: usize) -> bool {
        self.truth(who, "m_ungrabbed")
    }

    fn angle(&self, who: usize) -> f64 {
        self.done(|| self.fighters[who].getattr("m_angle")?.extract())
    }

    fn parries(&self, one: usize, two: usize) {
        self.set(one, "m_parried", true);
        self.connects(one);
        self.connects(two);
        self.call(one, "keep_safe");
    }

    fn connects(&self, who: usize) {
        self.set(who, "m_struck", true);
        self.set(who, "m_connected", true);
    }

    fn set_met(&self, who: usize, is: bool) {
        self.set(who, "m_met", is);
    }

    fn grabs(&self, one: usize, two: usize, hit: &Self::Hit, in_time: bool) {
        self.done(|| {
            let what = (&self.fighters[two], hit, in_time);
            self.fighters[one].call_method1("grabs", what).map(|_| ())
        });
    }

    fn take(&self, who: usize, hit: &Self::Hit, by: usize, angle: f64, spot: Spot) {
        self.done(|| {
            let names = PyDict::new(hit.py());
            names.set_item("point", spot.map(tuple))?;
            let what = (hit, &self.fighters[by], angle);
            let taken = self.fighters[who].call_method("take", what, Some(&names));
            taken.map(|_| ())
        });
    }

    fn has_touched(&self, who: usize) {
        self.done(|| {
            let touch = self.fighters[who].getattr("m_touch")?;
            if !touch.is_none() {
                touch.call0()?;
            }
            Ok(())
        });
    }

    fn smash(&self, who: usize, hit: &Self::Hit) {
        if let Some(smash) = &self.smash {
            self.done(|| smash.call1((&self.fighters[who], hit)).map(|_| ()));
        }
    }

    fn is_first_over(&self, who: usize) -> bool {
        self.truth(who, "m_first")
    }

    fn end_first(&self, who: usize) {
        self.set(who, "m_first", true);
    }
}

impl Ring for Fight<'_> {
    fn is_on(&self) -> bool {
        self.done(|| {
            let rounds = self.of_rumble()?.getattr("m_rounds")?;
            rounds.getattr("m_phase")?.eq("fight")
        })
    }

    fn lies(&self, who: usize) {
        self.set(who, "m_counts", false);
        self.set(who, "m_held", true);
    }

    fn finish(&self, last: Winner) {
        let last = match last {
            Winner::Nobody => None,
            Winner::Fighter(who) => Some(who),
        };
        self.done(|| {
            let rounds = self.of_rumble()?.getattr("m_rounds")?;
            rounds.call_method1("finish", (last,)).map(|_| ())
        });
    }

    fn enters(&self, who: usize, place: Point, floor: f64) {
        self.set(who, "m_position", place);
        self.set(who, "m_last", place);
        self.set(who, "m_standing", floor);
        self.set(who, "m_held", false);
        self.set(who, "m_counts", true);
    }

    fn falls(&self, who: usize, state: i64) {
        self.done(|| {
            let one = &self.fighters[who];
            one.call_method0("face")?;
            one.setattr("m_last_angle", one.getattr("m_angle")?)?;
            one.call_method1("enter", (state,))?;
            let skeleton = self.of_rumble()?.getattr("m_skeletons")?.get_item(who)?;
            skeleton.call_method0("restart").map(|_| ())
        });
    }

    fn chance(&self) -> f64 {
        self.done(|| {
            let chooser = self.of_rumble()?.getattr("m_chooser")?;
            chooser.call_method0("random")?.extract()
        })
    }

    fn ground(&self, x: f64, z: f64) -> Point {
        self.done(|| numbers(&self.of_rumble()?.call_method1("_ground", (x, z))?))
    }

    fn is_walled(&self, start: Point, end: Point, wide: f64) -> bool {
        self.done(|| {
            let walls = self.of_rumble()?.getattr("m_walls")?;
            let stop = walls.call_method1("wall", (tuple(start), tuple(end), wide))?;
            stop.is_truthy()
        })
    }

    fn start(&self) -> [f64; 2] {
        self.done(|| numbers(&self.of_rumble()?.call_method0("start")?))
    }

    fn watch(&self, pair: [usize; 2]) {
        if let Some(camera) = &self.camera {
            let pair = pair.map(|who| &self.fighters[who]);
            self.done(|| {
                camera
                    .call_method1("watch", ((pair[0], pair[1]),))
                    .map(|_| ())
            });
        }
    }

    fn across(&self) -> Point {
        let camera = self.camera.as_ref();
        camera.map_or([0.0; 3], |camera| {
            self.done(|| numbers(&camera.getattr("m_way")?))
        })
    }

    fn set_mirrored(&self, who: usize, is: bool) {
        self.set(who, "m_mirrored", is);
    }
}

type Met<'py> = (Bound<'py, PyAny>, Bound<'py, PyAny>, Bound<'py, PyAny>, f64);

/// One frame of two fighters, and of the camera that tells left.
///
/// `meets(one, two, hit)` tells whether, or where, a hit of the first reaches
/// the second; `pose` is called before that, when all have moved. `blasts` are
/// the `c_blasts` of a match, and `smash(one, hit)` lets a blow meet the stage.
/// Gives who was met, by which hit, whose that was, and which way that one faced.
#[pyfunction]
#[pyo3(signature = (fighters, buttons, camera = None, meets = None, pose = None,
                    blasts = None, smash = None))]
fn step_match<'py>(
    fighters: &Bound<'py, PyAny>,
    buttons: [i64; 2],
    camera: Option<Bound<'py, PyAny>>,
    meets: Option<Bound<'py, PyAny>>,
    pose: Option<Bound<'py, PyAny>>,
    blasts: Option<Bound<'py, PyAny>>,
    smash: Option<Bound<'py, PyAny>>,
) -> PyResult<Vec<Met<'py>>> {
    let has_blows = meets.is_some();
    let fight = Fight {
        fighters: list(fighters)?,
        camera,
        meets,
        pose,
        blasts,
        smash,
        rumble: None,
        error: Cell::new(None),
    };
    if fight.fighters.len() != 2 {
        return Err(wrong("a match has two fighters"));
    }
    let met = matches::step(&fight, buttons, has_blows);
    fight.check()?;
    let one = |who: usize| fight.fighters[who].clone();
    let met = met.into_iter();
    Ok(met
        .map(|entry| (one(entry.who), entry.hit, one(entry.by), entry.angle))
        .collect())
}

/// Who waits, who is watched and who goes for whom in a `c_rumble`, which every
/// question has to come with.
#[pyclass(name = "c_crowd", module = "arika.rules")]
struct PyCrowd(Crowd);

/// What it asks may ask for it again, and finds it as it was before.
fn changes<T>(
    me: &Bound<'_, PyCrowd>,
    rumble: &Bound<'_, PyAny>,
    what: impl FnOnce(&mut Crowd, &Fight<'_>) -> T,
) -> PyResult<T> {
    let fight = rumbles(rumble)?;
    let mut crowd = me.try_borrow()?.0.clone();
    let out = what(&mut crowd, &fight);
    me.try_borrow_mut()?.0 = crowd;
    fight.check()?;
    Ok(out)
}

#[pymethods]
impl PyCrowd {
    /// So many of the fighters are on the stage.
    #[new]
    fn new(rumble: &Bound<'_, PyAny>, at_once: usize) -> PyResult<Self> {
        let fight = rumbles(rumble)?;
        let crowd = Crowd::new(&fight, at_once);
        fight.check()?;
        Ok(Self(crowd))
    }

    /// One frame of all of them.
    fn step(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>, buttons: Vec<i64>) -> PyResult<()> {
        changes(me, rumble, |crowd, fight| crowd.step(fight, &buttons))
    }

    /// Who goes for whom from now on.
    fn targets(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>) -> PyResult<()> {
        changes(me, rumble, |crowd, fight| crowd.targets(fight))
    }

    /// Who is beaten goes, and the next one comes.
    fn row(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>) -> PyResult<()> {
        changes(me, rumble, |crowd, fight| crowd.row(fight))
    }

    fn leave(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>, who: usize) -> PyResult<()> {
        changes(me, rumble, |crowd, fight| crowd.leave(fight, who))
    }

    /// A player wants another opponent: the next one around it.
    fn turn_to_next(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>, who: usize) -> PyResult<()> {
        changes(me, rumble, |crowd, fight| crowd.turn_to_next(fight, who))
    }

    /// How many may still win.
    fn left(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>) -> PyResult<usize> {
        changes(me, rumble, |crowd, fight| crowd.left(fight))
    }

    /// Who is watched, and its opponent.
    fn pair(me: &Bound<'_, Self>, rumble: &Bound<'_, PyAny>) -> PyResult<(usize, usize)> {
        changes(me, rumble, |crowd, fight| crowd.pair(fight).into())
    }

    /// Who was told to be out last, and for how long.
    #[getter]
    fn m_told(&self) -> Option<(usize, i64)> {
        self.0.told
    }
}

/// The places of those who are on the stage, also of who was just beaten.
#[pyfunction]
fn inside(rumble: &Bound<'_, PyAny>) -> PyResult<Vec<usize>> {
    let fight = rumbles(rumble)?;
    let all = crowd::inside(&fight);
    fight.check()?;
    Ok(all)
}

/// The places of those who may be hit by this one.
#[pyfunction]
fn foes(rumble: &Bound<'_, PyAny>, who: usize) -> PyResult<Vec<usize>> {
    let fight = rumbles(rumble)?;
    let all = crowd::foes(&fight, who);
    fight.check()?;
    Ok(all)
}

/// Where a rumble of so many begins, around the middle of a line.
#[pyfunction]
fn circle(line: [f64; 4], at_once: usize, count: usize) -> Vec<(f64, f64)> {
    let places = crowd::circle(line, at_once, count);
    places.into_iter().map(Into::into).collect()
}

/// A blow of a fighter of a `c_fight`, and the stage. What went wrong first is
/// raised at the end.
struct Blow<'py> {
    fight: Bound<'py, PyAny>,
    one: Bound<'py, PyAny>,
    hit: Bound<'py, PyAny>,
    error: Cell<Option<PyErr>>,
}

impl<'py> Blow<'py> {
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
}

/// The same thing of Python, or not.
struct Thing<'py>(Bound<'py, PyAny>);

impl PartialEq for Thing<'_> {
    fn eq(&self, other: &Self) -> bool {
        self.0.eq(&other.0).unwrap_or(false)
    }
}

impl<'py> Smashes for Blow<'py> {
    type Thing = Thing<'py>;

    fn balls(&self) -> Vec<(Point, f64)> {
        self.done(|| {
            let balls = self.fight.call_method1("_blow", (&self.one, &self.hit))?;
            let ball = |ball: PyResult<Bound<'_, PyAny>>| -> PyResult<(Point, f64)> {
                let ball = ball?;
                Ok((numbers(&ball.get_item(0)?)?, ball.get_item(1)?.extract()?))
            };
            balls.try_iter()?.map(ball).collect()
        })
    }

    fn hand(&self) -> Point {
        self.done(|| {
            let what = (&self.one, "LHand", (0.0, 0.0, 0.0));
            numbers(&self.fight.call_method1("_hand", what)?)
        })
    }

    fn meets(&self, middle: Point, hand: Point, radius: f64) -> Vec<(Option<Thing<'py>>, Point)> {
        self.done(|| {
            let walls = self.fight.getattr("m_walls")?;
            let found = walls.call_method1("smash", (tuple(middle), tuple(hand), radius))?;
            let one = |one: PyResult<Bound<'py, PyAny>>| -> PyResult<(Option<Thing<'py>>, Point)> {
                let one = one?;
                let control = one.get_item(0)?.getattr("m_control")?;
                let thing = (!control.is_none()).then_some(Thing(control));
                Ok((thing, numbers(&one.get_item(1)?)?))
            };
            found.try_iter()?.map(one).collect()
        })
    }

    fn met(&self) -> Vec<Thing<'py>> {
        self.done(|| {
            let met = self.one.getattr("m_smashed")?;
            met.try_iter()?.map(|one| one.map(Thing)).collect()
        })
    }

    fn breaks(&self, thing: Thing<'py>, spot: Point, way: Point) {
        self.done(|| {
            let what = (&self.one, &self.hit, thing.0, tuple(spot), tuple(way));
            self.fight.call_method1("_breaks", what).map(|_| ())
        });
    }
}

/// 0x2AE200: a blow of `one` of a `c_fight` meets things that break.
#[pyfunction]
fn smash<'py>(
    fight: Bound<'py, PyAny>,
    one: Bound<'py, PyAny>,
    hit: Bound<'py, PyAny>,
) -> PyResult<()> {
    let flags: i64 = hit.getattr("m_flags")?.extract()?;
    let angle: f64 = one.getattr("m_angle")?.extract()?;
    let blow = Blow {
        fight,
        one,
        hit,
        error: Cell::new(None),
    };
    bout::smash(&blow, flags, angle);
    blow.error.take().map_or(Ok(()), Err)
}

/// 0x2ADCE0, 0x2AE460: where a blow of `one` of a `c_fight` meets `two`:
/// its body, or its blow if this one parries.
#[pyfunction]
fn meets<'py>(
    fight: &Bound<'py, PyAny>,
    one: &Bound<'py, PyAny>,
    two: &Bound<'py, PyAny>,
    hit: &Bound<'py, PyAny>,
) -> PyResult<Bound<'py, PyAny>> {
    let blow = fight.call_method1("_blow", (one, hit))?;
    let other = if bout::parries(hit.getattr("m_flags")?.extract()?) {
        fight.call_method1("_blow", (two, two.call_method0("swings")?))?
    } else {
        fight.call_method1("_body", (two,))?
    };
    fight
        .py()
        .import("arika.rules")?
        .getattr("touch")?
        .call1((blow, other))
}

/// 0x23AC90: where the two begin, to both sides of the middle of a line.
#[pyfunction]
fn places(line: [f64; 4]) -> [(f64, f64); 2] {
    bout::places(line).map(|[x, z]| (x, z))
}

/// 0x3E42D0, 0x3F8D00: does Start of either leave the scene? `both`: both
/// are somebody's; `whose` entrance it is, if it is one.
#[pyfunction]
fn skips(both: bool, whose: Option<usize>, starts: [bool; 2]) -> bool {
    bout::skips(both, whose, starts)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyCrowd>()?;
    module.add_function(wrap_pyfunction!(step_match, module)?)?;
    module.add_function(wrap_pyfunction!(inside, module)?)?;
    module.add_function(wrap_pyfunction!(foes, module)?)?;
    module.add_function(wrap_pyfunction!(circle, module)?)?;
    module.add_function(wrap_pyfunction!(places, module)?)?;
    module.add_function(wrap_pyfunction!(skips, module)?)?;
    module.add_function(wrap_pyfunction!(smash, module)?)?;
    module.add_function(wrap_pyfunction!(meets, module)?)
}
