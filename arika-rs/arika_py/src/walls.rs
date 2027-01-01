//! `arika_rules::walls`, and which things of a stage are there now.
use std::collections::HashMap;
use std::sync::Arc;

use arika_rules::walls::{self, Polygon, Solid, Stop};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFrozenSet, PyList, PySet, PyTuple};

use crate::convert::{matrix, tuple, wrong, Place};

const WALL: i64 = 1;
const FLOOR: i64 = 2;
/// What shots meet.
const EVENT: i64 = 4;
/// Of these, what may hide a fighter.
const HIDES: i64 = 8;
/// Marks of a reference: it breaks; shots, or fighters, do not meet it; it is
/// not in the way of the camera.
const BREAKS: i64 = 1;
const NOT_SHOTS: i64 = 2;
const NOT_FIGHTERS: i64 = 4;
const NOT_IN_THE_WAY: i64 = 0x40;

type Triple = (f64, f64, f64);
/// Where a ball stops, which way that side faces, and its flags.
type Stopped = (Triple, Triple, i64);

fn stopped(((place, normal), flags): (Stop, i64)) -> Stopped {
    (tuple(place), tuple(normal), flags)
}

#[pyclass(name = "c_polygon", frozen, module = "arika.rules")]
struct PyPolygon(Polygon);

#[pymethods]
impl PyPolygon {
    #[new]
    fn new(points: Vec<Place>, normal: Place) -> PyResult<Self> {
        Polygon::new(points.into_iter().map(|point| point.0).collect(), normal.0)
            .map(Self)
            .ok_or_else(|| wrong("a polygon without points"))
    }

    #[getter]
    fn m_points(&self) -> Vec<Triple> {
        self.0.points.iter().copied().map(tuple).collect()
    }

    #[getter]
    fn m_normal(&self) -> Triple {
        tuple(self.0.normal)
    }

    fn beside(&self, start: Place, end: Place, radius: f64) -> bool {
        self.0.beside(start.0, end.0, radius)
    }

    fn reached(&self, start: Place, middle: Place, radius: f64) -> bool {
        self.0.reached(start.0, middle.0, radius)
    }
}

/// One thing of a stage. What hangs with it are numbers of nodes, which mean
/// nothing here.
#[pyclass(name = "c_hit_object", module = "arika.rules")]
struct PyHitObject {
    solid: Arc<Solid>,
    #[pyo3(get, set)]
    m_name: Py<PyAny>,
    #[pyo3(get, set)]
    m_kind: i64,
    #[pyo3(get, set)]
    m_flags: i64,
    #[pyo3(get, set)]
    m_part: Py<PyAny>,
    /// The node that breaks with it.
    #[pyo3(get, set)]
    m_control: Py<PyAny>,
    /// What stands in the training room.
    #[pyo3(get, set)]
    m_crate: Py<PyAny>,
    /// Of some nodes: is it there once that broke?
    #[pyo3(get, set)]
    m_halves: Vec<(i64, bool)>,
    /// The node that it hangs with.
    #[pyo3(get, set)]
    m_group: Py<PyAny>,
}

#[pymethods]
impl PyHitObject {
    #[new]
    #[pyo3(signature = (name, kind, center, radius, polygons, flags = 0))]
    fn new(
        py: Python<'_>,
        name: Py<PyAny>,
        kind: i64,
        center: Place,
        radius: f64,
        polygons: Vec<PyRef<'_, PyPolygon>>,
        flags: i64,
    ) -> Self {
        Self {
            solid: Arc::new(Solid {
                center: center.0,
                radius,
                polygons: polygons.iter().map(|one| one.0.clone()).collect(),
            }),
            m_name: name,
            m_kind: kind,
            m_flags: flags,
            m_part: py.None(),
            m_control: py.None(),
            m_crate: py.None(),
            m_halves: Vec::new(),
            m_group: py.None(),
        }
    }

    #[getter]
    fn m_center(&self) -> Triple {
        tuple(self.solid.center)
    }

    #[getter]
    fn m_radius(&self) -> f64 {
        self.solid.radius
    }

    #[getter]
    fn m_polygons(&self) -> Vec<PyPolygon> {
        self.solid.polygons.iter().cloned().map(PyPolygon).collect()
    }

    fn near(&self, start: Place, end: Place, radius: f64) -> bool {
        self.solid.near(start.0, end.0, radius)
    }

    fn hides(&self, start: Place, middle: Place, radius: f64) -> bool {
        self.solid.hides(start.0, middle.0, radius)
    }

    /// Where a ball meets it, and which way that faces.
    fn touched(&self, start: Place, end: Place, radius: f64) -> Option<(Triple, Triple)> {
        let (spot, normal) = self.solid.touched(start.0, end.0, radius)?;
        Some((tuple(spot), tuple(normal)))
    }
}

/// All things of a stage; those in `m_gone` are not there now.
///
/// `m_broken` has the nodes that broke, which the match fills.
#[pyclass(name = "c_stage_things", subclass, module = "arika.rules")]
struct PyStageThings {
    everything: Vec<Py<PyHitObject>>,
    #[pyo3(get)]
    m_objects: Vec<Py<PyHitObject>>,
    #[pyo3(get, set)]
    m_gone: Py<PyAny>,
    #[pyo3(get, set)]
    m_broken: Py<PyAny>,
    /// Those crates that are there.
    #[pyo3(get, set)]
    m_crates: Py<PyAny>,
    /// What fighters put up, and whose it is.
    #[pyo3(get, set)]
    m_houses: Py<PyList>,
    /// On the planet no floor is for fighters, and so all marks are idle.
    marked: bool,
    parts: Option<Py<PyDict>>,
    /// Things that were taken elsewhere, by their number.
    moved: HashMap<usize, Py<PyHitObject>>,
}

type Things<'py> = Vec<PyRef<'py, PyHitObject>>;

impl PyStageThings {
    fn is_kind(one: &PyHitObject, kind: i64, py: Python<'_>) -> bool {
        if kind == HIDES {
            return one.m_kind & (WALL | FLOOR | EVENT) != 0
                && one.m_flags & NOT_IN_THE_WAY == 0
                && !one.m_group.is_none(py);
        }
        one.m_kind & kind != 0
    }

    /// Is it part of the half that shows now?
    fn is_whole(&self, one: &PyHitObject, py: Python<'_>) -> PyResult<bool> {
        for &(node, later) in &one.m_halves {
            if self.m_broken.bind(py).contains(node)? != later {
                return Ok(false);
            }
        }
        Ok(true)
    }

    fn is_there(&self, one: &PyHitObject, py: Python<'_>) -> PyResult<bool> {
        Ok(!self.m_gone.bind(py).contains(&one.m_name)?
            && self.is_whole(one, py)?
            && (one.m_crate.is_none(py) || self.m_crates.bind(py).contains(&one.m_crate)?))
    }

    /// A thing where its part of the stage is now.
    fn now<'py>(&mut self, number: usize, py: Python<'py>) -> PyResult<PyRef<'py, PyHitObject>> {
        let one = self.everything[number].bind(py);
        let Some(parts) = &self.parts else {
            return Ok(one.borrow());
        };
        if let Some(moved) = self.moved.get(&number) {
            return Ok(moved.bind(py).borrow());
        }
        let here = one.borrow();
        let Some(place) = parts.bind(py).get_item(&here.m_part)? else {
            return Ok(here);
        };
        let moved = Bound::new(
            py,
            PyHitObject {
                solid: Arc::new(here.solid.moved(&matrix(&place)?)),
                m_name: here.m_name.clone_ref(py),
                m_kind: here.m_kind,
                m_flags: here.m_flags,
                m_part: here.m_part.clone_ref(py),
                m_control: here.m_control.clone_ref(py),
                m_crate: py.None(),
                m_halves: Vec::new(),
                m_group: here.m_group.clone_ref(py),
            },
        )?;
        self.moved.insert(number, moved.clone().unbind());
        Ok(moved.borrow())
    }

    /// Those of a kind that a ball on that way could meet.
    fn around<'py>(
        &mut self,
        kind: i64,
        start: &Place,
        end: &Place,
        radius: f64,
        py: Python<'py>,
    ) -> PyResult<Things<'py>> {
        // Something that is of two kinds hides once for each.
        let kinds: &[i64] = if kind == HIDES {
            &[WALL, FLOOR, EVENT]
        } else {
            &[0]
        };
        let mut out = Vec::new();
        for &each in kinds {
            for number in 0..self.everything.len() {
                let here = self.everything[number].bind(py).borrow();
                if !Self::is_kind(&here, kind, py) || here.m_kind & each != each {
                    continue;
                }
                let one = self.now(number, py)?;
                if one.solid.near(start.0, end.0, radius) && self.is_there(&here, py)? {
                    out.push(one);
                }
            }
        }
        Ok(out)
    }

    /// Does it let these through? On the planet all have both marks, and what
    /// the game does there instead was not looked up.
    fn spares(&self, one: &PyHitObject, mark: i64) -> bool {
        one.m_flags & mark != 0 && !self.marked
    }

    /// 0x3D94D0: its owner goes through the walls of a house.
    fn built<'py>(&self, kind: i64, side: Option<i64>, py: Python<'py>) -> PyResult<Things<'py>> {
        let mut out = Vec::new();
        for house in self.m_houses.bind(py) {
            let (owner, things): (Option<i64>, Things<'py>) = house.extract()?;
            if kind == FLOOR || owner != side {
                out.extend(things.into_iter().filter(|one| one.m_kind & kind != 0));
            }
        }
        Ok(out)
    }

    fn stand_in_the_way<'py>(
        &mut self,
        kind: i64,
        (start, end, radius): (&Place, &Place, f64),
        side: Option<i64>,
        py: Python<'py>,
    ) -> PyResult<Things<'py>> {
        let mut things = self.around(kind, start, end, radius, py)?;
        things.retain(|one| !self.spares(one, NOT_FIGHTERS));
        things.extend(
            self.built(kind, side, py)?
                .into_iter()
                .filter(|one| kind == FLOOR || one.solid.near(start.0, end.0, radius)),
        );
        Ok(things)
    }
}

fn solids<'a>(things: &'a [PyRef<'_, PyHitObject>]) -> Vec<&'a Solid> {
    things.iter().map(|one| &*one.solid).collect()
}

#[pymethods]
impl PyStageThings {
    #[new]
    fn new(py: Python<'_>, objects: Vec<Py<PyHitObject>>) -> PyResult<Self> {
        let mut out = Self {
            everything: objects,
            m_objects: Vec::new(),
            m_gone: PySet::empty(py)?.into_any().unbind(),
            m_broken: PySet::empty(py)?.into_any().unbind(),
            m_crates: PyFrozenSet::empty(py)?.into_any().unbind(),
            m_houses: PyList::empty(py).unbind(),
            marked: true,
            parts: None,
            moved: HashMap::new(),
        };
        for one in &out.everything {
            let here = one.bind(py).borrow();
            if out.is_whole(&here, py)? {
                out.m_objects.push(one.clone_ref(py));
                out.marked &= here.m_kind & FLOOR == 0 || here.m_flags & NOT_FIGHTERS != 0;
            }
        }
        Ok(out)
    }

    /// The things of each kind.
    #[getter]
    fn m_kinds<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        for kind in [WALL, FLOOR, EVENT, HIDES] {
            let mine: Vec<_> = self
                .everything
                .iter()
                .filter(|one| Self::is_kind(&one.bind(py).borrow(), kind, py))
                .map(|one| one.clone_ref(py))
                .collect();
            out.set_item(kind, PyTuple::new(py, [mine])?)?;
        }
        Ok(out)
    }

    /// The nodes that a part of the stage hangs with.
    fn groups<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PySet>> {
        let out = PySet::empty(py)?;
        for one in &self.everything {
            let here = one.bind(py).borrow();
            if Self::is_kind(&here, HIDES, py) {
                out.add(&here.m_group)?;
            }
        }
        Ok(out)
    }

    /// Take the things of some parts elsewhere, by a matrix for each.
    #[pyo3(name = "move")]
    fn go(&mut self, parts: Bound<'_, PyDict>) {
        self.parts = (!parts.is_empty()).then(|| parts.unbind());
        self.moved.clear();
    }

    /// One of them, where its part of the stage is now.
    fn r#where<'py>(
        &mut self,
        py: Python<'py>,
        one: &Bound<'py, PyHitObject>,
    ) -> PyResult<PyRef<'py, PyHitObject>> {
        let number = self.everything.iter().position(|other| other.is(one));
        self.now(number.ok_or_else(|| wrong("it is not of this stage"))?, py)
    }

    fn _whole(&self, py: Python<'_>, one: PyRef<'_, PyHitObject>) -> PyResult<bool> {
        self.is_whole(&one, py)
    }

    fn _around<'py>(
        &mut self,
        py: Python<'py>,
        kind: i64,
        start: Place,
        end: Place,
        radius: f64,
    ) -> PyResult<Things<'py>> {
        self.around(kind, &start, &end, radius, py)
    }

    /// What is in the way from a point to a ball, for the camera.
    fn hiding<'py>(
        &mut self,
        py: Python<'py>,
        start: Place,
        middle: Place,
        radius: f64,
    ) -> PyResult<Things<'py>> {
        let mut out = self.around(HIDES, &middle, &start, radius, py)?;
        out.retain(|one| one.solid.hides(start.0, middle.0, radius));
        Ok(out)
    }

    /// What a shot meets on its way, and where: 0x3D1450, 0x3D1790.
    ///
    /// First what breaks, else walls and floors. It has to come from behind a
    /// face, or move against it.
    fn strike<'py>(
        &mut self,
        py: Python<'py>,
        start: Place,
        end: Place,
        radius: f64,
    ) -> PyResult<Vec<(PyRef<'py, PyHitObject>, Triple)>> {
        let mut out = Vec::new();
        for kind in [EVENT, WALL, FLOOR] {
            if kind == WALL && !out.is_empty() {
                break;
            }
            for one in self.around(kind, &start, &end, radius, py)? {
                if self.spares(&one, NOT_SHOTS) || kind == EVENT && one.m_flags & BREAKS == 0 {
                    continue;
                }
                if let Some(spot) = one.solid.struck(start.0, end.0, radius) {
                    out.push((one, tuple(spot)));
                }
            }
        }
        Ok(out)
    }

    /// What the ball of a blow meets on the way to a hand: things that break,
    /// and where (0x2AE3E0).
    fn smash<'py>(
        &mut self,
        py: Python<'py>,
        middle: Place,
        hand: Place,
        radius: f64,
    ) -> PyResult<Vec<(PyRef<'py, PyHitObject>, Triple)>> {
        Ok(self
            .around(EVENT, &middle, &hand, radius, py)?
            .into_iter()
            .filter(|one| one.m_flags & BREAKS != 0)
            .filter_map(|one| {
                let (spot, _) = one.solid.touched(middle.0, hand.0, radius)?;
                Some((one, tuple(spot)))
            })
            .collect())
    }

    /// Is anything so close?
    fn crowded(&mut self, py: Python<'_>, place: Place, radius: f64) -> PyResult<bool> {
        for kind in [WALL, FLOOR, EVENT] {
            let things = self.around(kind, &place, &place, radius, py)?;
            if things.iter().any(|one| one.solid.crowds(place.0, radius)) {
                return Ok(true);
            }
        }
        Ok(false)
    }

    fn rests_on(
        &mut self,
        py: Python<'_>,
        start: Place,
        end: Place,
        radius: f64,
    ) -> PyResult<Option<Stopped>> {
        let things = self.stand_in_the_way(FLOOR, (&start, &end, radius), None, py)?;
        Ok(walls::floor(&solids(&things), start.0, end.0, radius)
            .map(|(stop, by)| stopped((stop, things[by].m_flags))))
    }

    #[pyo3(signature = (start, end, radius, side = None))]
    fn slides_along(
        &mut self,
        py: Python<'_>,
        start: Place,
        end: Place,
        radius: f64,
        side: Option<i64>,
    ) -> PyResult<Option<Stopped>> {
        let things = self.stand_in_the_way(WALL, (&start, &end, radius), side, py)?;
        Ok(walls::wall(&solids(&things), start.0, end.0, radius)
            .map(|(stop, by)| stopped((stop, things[by].m_flags))))
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyPolygon>()?;
    module.add_class::<PyHitObject>()?;
    module.add_class::<PyStageThings>()
}
