//! `arika_rules::mover`, as what `c_fighter` is built on.
//!
//! The scripts of the moves change places and speeds in place, and may keep
//! hold of them. So these are lists, until the scripts are in Rust as well.
use arika_rules::mover::{self, Build, Mover, FAR, GROUND};
use arika_rules::space::Point;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyTuple};

use crate::convert::{numbers, tuple, wrong, Place};

type Triple = (f64, f64, f64);

/// Anything that counts as true or false.
struct Truth(bool);

impl<'py> FromPyObject<'_, 'py> for Truth {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, 'py, PyAny>) -> PyResult<Self> {
        value.is_truthy().map(Self)
    }
}

/// A place that others may hold on to: a list stays the same one.
struct Spot(Py<PyList>);

impl<'py> FromPyObject<'_, 'py> for Spot {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, 'py, PyAny>) -> PyResult<Self> {
        Ok(Self(match value.cast::<PyList>() {
            Ok(list) => list.to_owned().unbind(),
            Err(_) => list(value.py(), numbers(&value)?)?,
        }))
    }
}

fn list(py: Python<'_>, place: Point) -> PyResult<Py<PyList>> {
    Ok(PyList::new(py, place)?.unbind())
}

fn change(py: Python<'_>, list: &Py<PyList>, place: Point) -> PyResult<()> {
    let list = list.bind(py);
    place
        .iter()
        .enumerate()
        .try_for_each(|(axis, value)| list.set_item(axis, value))
}

/// Where a fighter is, where it goes, and what stops it.
///
/// `c_fighter` adds the opponent `m_other`, the measures `m_moves`, the motion
/// `m_action`, and `m_floor` and `m_wall`, which tell where a ball stops.
#[pyclass(name = "c_mover", subclass, module = "arika.rules")]
pub struct PyMover {
    position: Py<PyList>,
    last: Py<PyList>,
    speed: Py<PyList>,
    drag: Py<PyList>,
    pull: Py<PyList>,
    #[pyo3(get, set)]
    m_angle: f64,
    #[pyo3(get, set)]
    m_last_angle: f64,
    #[pyo3(get, set)]
    m_heading: f64,
    #[pyo3(get, set)]
    m_stance: i64,
    #[pyo3(get, set)]
    m_tether: f64,
    #[pyo3(get, set)]
    m_unpushed: i64,
    /// How high it stood last, while not in the air.
    #[pyo3(get, set)]
    m_standing: f64,
    #[pyo3(get)]
    m_grounded: bool,
    #[pyo3(get)]
    m_rising: bool,
    #[pyo3(get)]
    m_careful: bool,
    #[pyo3(get)]
    m_still: bool,
    #[pyo3(get)]
    m_unwalled: bool,
    #[pyo3(get)]
    m_walled: bool,
    #[pyo3(get)]
    m_touched: bool,
    #[pyo3(get)]
    m_farthest: bool,
    /// The wall and the floor that stopped it last.
    #[pyo3(get, set)]
    m_side: Py<PyAny>,
    #[pyo3(get, set)]
    m_ground: Py<PyAny>,
    middle: [f64; 2],
    step: f64,
}

impl PyMover {
    /// Somewhere, and without any speed.
    pub fn still(py: Python<'_>) -> PyResult<Self> {
        let none = || list(py, [0.0; 3]);
        Ok(Self {
            position: none()?,
            last: none()?,
            speed: none()?,
            drag: none()?,
            pull: none()?,
            m_angle: 0.0,
            m_last_angle: 0.0,
            m_heading: 0.0,
            m_stance: GROUND,
            m_tether: FAR,
            m_unpushed: 0,
            m_standing: 0.0,
            m_grounded: true,
            m_rising: false,
            m_careful: false,
            m_still: false,
            m_unwalled: false,
            m_walled: false,
            m_touched: false,
            m_farthest: false,
            m_side: py.None(),
            m_ground: py.None(),
            middle: [0.0; 2],
            step: 0.0,
        })
    }

    pub fn mover(&self, py: Python<'_>) -> PyResult<Mover> {
        let of = |list: &Py<PyList>| numbers(list.bind(py));
        Ok(Mover {
            position: of(&self.position)?,
            last: of(&self.last)?,
            speed: of(&self.speed)?,
            drag: of(&self.drag)?,
            pull: of(&self.pull)?,
            angle: self.m_angle,
            last_angle: self.m_last_angle,
            heading: self.m_heading,
            stance: self.m_stance,
            grounded: self.m_grounded,
            rising: self.m_rising,
            careful: self.m_careful,
            still: self.m_still,
            tether: self.m_tether,
            farthest: self.m_farthest,
            unpushed: self.m_unpushed,
        })
    }
}

/// The opponent, if there is one.
fn other<'py>(me: &Bound<'py, PyMover>) -> PyResult<Option<Mover>> {
    let other = me.getattr("m_other")?;
    if other.is_none() {
        return Ok(None);
    }
    let other = other.cast::<PyMover>()?.borrow();
    other.mover(me.py()).map(Some)
}

fn opponent(me: &Bound<'_, PyMover>) -> PyResult<Mover> {
    other(me)?.ok_or_else(|| wrong("there is no opponent"))
}

fn now(me: &Bound<'_, PyMover>) -> PyResult<Mover> {
    me.borrow().mover(me.py())
}

fn build(me: &Bound<'_, PyMover>) -> PyResult<Build> {
    let moves = me.getattr("m_moves")?;
    Ok(Build {
        size: moves.getattr("m_size")?.extract()?,
        thick: moves.getattr("m_thick")?.extract()?,
        tall: moves.getattr("m_tall")?.extract()?,
    })
}

/// What the motion did, and the size of the fighter that it belongs to.
fn moved(me: &Bound<'_, PyMover>) -> PyResult<(Point, f64)> {
    let mut moves = me.getattr("m_borrowed")?;
    if moves.is_none() {
        moves = me.getattr("m_moves")?;
    }
    let way = numbers(&me.getattr("m_action")?.getattr("m_moved")?)?;
    Ok((way, moves.getattr("m_size")?.extract()?))
}

#[pymethods]
impl PyMover {
    /// Takes whatever `c_fighter` takes, and nothing of it.
    #[new]
    #[pyo3(signature = (*_args, **_names))]
    fn new(
        py: Python<'_>,
        _args: &Bound<'_, PyTuple>,
        _names: Option<&Bound<'_, PyDict>>,
    ) -> PyResult<Self> {
        Self::still(py)
    }

    #[getter]
    fn m_position(&self, py: Python<'_>) -> Py<PyList> {
        self.position.clone_ref(py)
    }

    #[setter]
    fn set_m_position(&mut self, place: Spot) {
        self.position = place.0;
    }

    #[getter]
    fn m_last(&self, py: Python<'_>) -> Py<PyList> {
        self.last.clone_ref(py)
    }

    #[setter]
    fn set_m_last(&mut self, place: Spot) {
        self.last = place.0;
    }

    #[getter]
    fn m_speed(&self, py: Python<'_>) -> Py<PyList> {
        self.speed.clone_ref(py)
    }

    #[setter]
    fn set_m_speed(&mut self, speed: Spot) {
        self.speed = speed.0;
    }

    #[getter]
    fn m_drag(&self, py: Python<'_>) -> Py<PyList> {
        self.drag.clone_ref(py)
    }

    #[setter]
    fn set_m_drag(&mut self, drag: Spot) {
        self.drag = drag.0;
    }

    #[getter]
    fn m_pull(&self, py: Python<'_>) -> Py<PyList> {
        self.pull.clone_ref(py)
    }

    #[setter]
    fn set_m_pull(&mut self, pull: Spot) {
        self.pull = pull.0;
    }

    #[setter]
    fn set_m_grounded(&mut self, is: Truth) {
        self.m_grounded = is.0;
    }

    #[setter]
    fn set_m_rising(&mut self, is: Truth) {
        self.m_rising = is.0;
    }

    #[setter]
    fn set_m_careful(&mut self, is: Truth) {
        self.m_careful = is.0;
    }

    #[setter]
    fn set_m_still(&mut self, is: Truth) {
        self.m_still = is.0;
    }

    #[setter]
    fn set_m_unwalled(&mut self, is: Truth) {
        self.m_unwalled = is.0;
    }

    #[setter]
    fn set_m_walled(&mut self, is: Truth) {
        self.m_walled = is.0;
    }

    #[setter]
    fn set_m_touched(&mut self, is: Truth) {
        self.m_touched = is.0;
    }

    #[setter]
    fn set_m_farthest(&mut self, is: Truth) {
        self.m_farthest = is.0;
    }

    /// The way to where the opponent is now.
    fn distance(me: &Bound<'_, Self>) -> PyResult<Triple> {
        let other = other(me)?;
        let way = other.map(|other| Ok(now(me)?.to(other.position)));
        way.unwrap_or(Ok([0.0; 3])).map(tuple)
    }

    fn ahead(&self) -> Triple {
        (self.m_angle.sin(), 0.0, self.m_angle.cos())
    }

    /// 0x301CC0: turn to the opponent at once.
    fn face(me: &Bound<'_, Self>) -> PyResult<()> {
        if let Some(other) = other(me)? {
            let mut one = now(me)?;
            one.face(other.position);
            me.borrow_mut().m_angle = one.angle;
        }
        Ok(())
    }

    /// 0x302750: the angle to where the opponent was a frame ago.
    fn bearing(me: &Bound<'_, Self>) -> PyResult<f64> {
        Ok(now(me)?.bearing(opponent(me)?.last))
    }

    /// 0x302750: how steep it was up to the opponent, down is more.
    fn above(me: &Bound<'_, Self>) -> PyResult<f64> {
        Ok(now(me)?.above(opponent(me)?.last))
    }

    /// 0x302750: how steep and where the opponent was a frame ago.
    fn aim(me: &Bound<'_, Self>) -> PyResult<(f64, f64)> {
        let (one, other) = (now(me)?, opponent(me)?);
        Ok((one.above(other.last), one.bearing(other.last)))
    }

    /// 0x1E37B0
    fn is_behind(me: &Bound<'_, Self>) -> PyResult<bool> {
        let other = other(me)?;
        other.map_or(Ok(false), |other| Ok(now(me)?.is_behind(&other)))
    }

    /// How far the opponent is from ahead, by the last frame.
    fn aside(me: &Bound<'_, Self>) -> PyResult<f64> {
        Ok(now(me)?.aside(opponent(me)?.position))
    }

    /// 0x302670: to where the opponent was a frame ago, or with a widest
    /// angle (0x2EA480) straight ahead if it is further aside.
    #[pyo3(signature = (widest = None))]
    fn toward_opponent<'py>(
        me: &Bound<'py, Self>,
        widest: Option<f64>,
    ) -> PyResult<Bound<'py, PyList>> {
        PyList::new(me.py(), now(me)?.toward(&opponent(me)?, widest))
    }

    fn turn_by(&mut self, angle: f64) {
        self.m_angle = mover::wrap(self.m_angle + angle);
    }

    fn turn_round(&mut self) {
        self.turn_by(std::f64::consts::PI);
    }

    /// 0x1D14B0: toward the opponent, unless it is at one's back.
    fn turn(me: &Bound<'_, Self>, most: f64) -> PyResult<()> {
        if let Some(other) = other(me)? {
            let mut one = now(me)?;
            one.turn(other.last, most);
            let mut me = me.borrow_mut();
            (me.m_angle, me.m_heading) = (one.angle, one.heading);
        }
        Ok(())
    }

    /// 0x1D1370: turn as the bone `Trans` did; some throws ask for it.
    fn spin(me: &Bound<'_, Self>) -> PyResult<()> {
        let turned = numbers(&me.getattr("m_action")?.getattr("m_turned")?)?;
        let mut one = now(me)?;
        one.spin(turned);
        me.borrow_mut().m_angle = one.angle;
        Ok(())
    }

    fn halt(&mut self, py: Python<'_>) -> PyResult<()> {
        for way in [&mut self.speed, &mut self.pull, &mut self.drag] {
            *way = list(py, [0.0; 3])?;
        }
        Ok(())
    }

    /// From where the last frame left it.
    fn jump_ahead(me: &Bound<'_, Self>, far: f64) -> PyResult<()> {
        let mut one = now(me)?;
        one.jump_ahead(far);
        me.borrow_mut().position = list(me.py(), one.position)?;
        Self::settle(me).map(|_| ())
    }

    /// Move by what the bone `Trans` did, turned like the fighter.
    fn follow_motion(me: &Bound<'_, Self>, part: f64, angle: f64) -> PyResult<()> {
        let (way, size) = moved(me)?;
        let mut one = now(me)?;
        one.follow_motion(way, size, part, angle);
        change(me.py(), &me.borrow().position, one.position)
    }

    /// 0x1CB6E0: move, pull, stay near the opponent, find the floor.
    #[pyo3(signature = (floor = true))]
    fn drift(me: &Bound<'_, Self>, floor: bool) -> PyResult<()> {
        let py = me.py();
        let mut one = now(me)?;
        let (way, size) = if one.still {
            ([0.0; 3], 1.0)
        } else {
            moved(me)?
        };
        one.drift(way, size, other(me)?.map(|other| other.position));
        {
            let mut me = me.borrow_mut();
            me.m_farthest = one.farthest;
            change(py, &me.position, one.position)?;
            change(py, &me.speed, one.speed)?;
            change(py, &me.drag, one.drag)?;
        }
        if floor {
            Self::land(me)?;
        }
        Ok(())
    }

    /// 0x318470, 0x1DF110: with a wall behind one stays, and the opponent goes
    /// back in its place.
    fn drift_against(me: &Bound<'_, Self>) -> PyResult<()> {
        let (py, before) = (me.py(), now(me)?.position);
        Self::drift(me, false)?;
        let went = now(me)?.position;
        me.borrow_mut().position = list(py, before)?;
        let other = me.getattr("m_other")?;
        let other = other.cast::<Self>()?;
        let mut place = now(other)?.position;
        for axis in [0, 2] {
            place[axis] += before[axis] - went[axis];
        }
        change(py, &other.borrow().position, place)?;
        Self::settle(other).map(|_| ())
    }

    /// 0x1DCD30: around where the opponent is now, by an angle each frame.
    fn begin_circle(me: &Bound<'_, Self>, step: f64) -> PyResult<()> {
        let one = now(me)?;
        let middle = other(me)?.map_or(one.position, |other| other.position);
        let mut me = me.borrow_mut();
        // As exact as the way there and back.
        let way = [0, 2].map(|axis| one.position[axis] + (middle[axis] - one.position[axis]));
        (me.middle, me.step) = (way, step);
        Ok(())
    }

    /// 0x1DC8E0: turn to the opponent, and have the speed of one step.
    fn circle(me: &Bound<'_, Self>) -> PyResult<()> {
        let mut one = now(me)?;
        let (middle, step) = (me.borrow().middle, me.borrow().step);
        one.circle(middle, step, other(me)?.map(|other| other.last));
        let speed = list(me.py(), one.speed)?;
        let mut me = me.borrow_mut();
        (me.m_angle, me.speed) = (one.angle, speed);
        Ok(())
    }

    /// 0x1D0E60, after all have moved: the walls, and the floor again.
    ///
    /// True when a wall was there.
    fn settle(me: &Bound<'_, Self>) -> PyResult<bool> {
        let (py, mut one) = (me.py(), now(me)?);
        let wall = me.getattr("m_wall")?;
        let wide: f64 = me.getattr("m_moves")?.getattr("m_wide")?.extract()?;
        let mut stop = None;
        if !wall.is_none() && !me.borrow().m_unwalled {
            let (last, position) = (
                me.borrow().last.clone_ref(py),
                me.borrow().position.clone_ref(py),
            );
            let found = wall.call1((last, position, wide))?;
            stop = found.is_truthy()?.then_some(found);
        }
        {
            let mut me = me.borrow_mut();
            me.m_side = stop
                .as_ref()
                .map_or_else(|| py.None(), |stop| stop.clone().unbind());
            if one.has_moved() {
                me.m_walled = stop.is_some(); // 0x2FFBB0
            }
            if let Some(stop) = &stop {
                let flags = match stop.getattr_opt("m_flags")? {
                    Some(flags) => flags.extract()?,
                    None => 0,
                };
                one.stops_at(numbers(stop)?, flags, wide);
                me.position = list(py, one.position)?;
            }
        }
        Self::land(me)?;
        Ok(stop.is_some())
    }

    /// Come down to the floor, if it is close.
    fn land(me: &Bound<'_, Self>) -> PyResult<()> {
        if me.borrow().m_rising {
            me.borrow_mut().m_grounded = false;
            return Ok(());
        }
        let (py, one) = (me.py(), now(me)?);
        let height: f64 = me.getattr("m_moves")?.getattr("m_height")?.extract()?;
        let (start, end) = one.looks_down(height);
        let stop = me
            .getattr("m_floor")?
            .call1((list(py, start)?, list(py, end)?))?;
        let mut me = me.borrow_mut();
        let spot = if stop.is_none() {
            one.lowest()
        } else {
            let spot = one.stands_on(numbers(&stop)?, height);
            if spot.is_some() {
                me.m_ground = stop.unbind();
            }
            spot
        };
        me.m_grounded = spot.is_some();
        if let Some(spot) = spot {
            me.position = list(py, spot)?;
        }
        Ok(())
    }
}

/// 0x2AC440: fighters who overlap go half of it each. True if they did.
#[pyfunction]
pub fn push_apart(one: &Bound<'_, PyMover>, two: &Bound<'_, PyMover>) -> PyResult<bool> {
    let (py, movers) = (one.py(), [now(one)?, now(two)?]);
    let ways = mover::push_apart([&movers[0], &movers[1]], [build(one)?, build(two)?]);
    let Some(ways) = ways else {
        return Ok(false);
    };
    for ((who, mut mover), [x, z]) in [one, two].into_iter().zip(movers).zip(ways) {
        mover.position[0] += x;
        mover.position[2] += z;
        let mut who = who.borrow_mut();
        who.m_touched = true; // 0x2AD224
        change(py, &who.position, mover.position)?;
    }
    Ok(true)
}

/// Where the middle of a ball rests on a level floor at 0.
///
/// `c_stage_walls.floor` does the same with a real stage.
#[pyfunction]
fn flat_floor(py: Python<'_>, start: Place, end: Place) -> PyResult<Option<Bound<'_, PyList>>> {
    mover::flat_floor(start.0, end.0)
        .map(|place| PyList::new(py, place))
        .transpose()
}

#[pyfunction]
fn wrap(angle: f64) -> f64 {
    mover::wrap(angle)
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyMover>()?;
    module.add_function(wrap_pyfunction!(push_apart, module)?)?;
    module.add_function(wrap_pyfunction!(flat_floor, module)?)?;
    module.add_function(wrap_pyfunction!(wrap, module)?)
}
