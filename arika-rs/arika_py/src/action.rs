//! `arika_rules::action` and `clock`.
use std::collections::HashMap;

use arika_rules::action::{
    self, control, Action, Began, Entry, FightAction, Hands, Part, Tick, Way, Ways,
};
use arika_rules::clock::{ClockSnapshot, NativeClock};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use crate::convert::{tuple, wrong};
use crate::pose::{item, sized, turns};

type Triple = (f64, f64, f64);

/// What a clock shows, as the tools write it.
fn shown<'py>(py: Python<'py>, one: &ClockSnapshot) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    for (name, value) in [
        ("position", one.position),
        ("sample_time", one.sample_time),
        ("start_time", one.start_time),
        ("end_time", one.end_time),
        ("baseline", one.baseline),
        ("speed", one.speed),
        ("stop_timer", one.stop_timer),
        ("blend_total", one.blend_total),
        ("blend_remaining", one.blend_remaining),
        ("blend_weight", one.blend_weight),
        ("carry", one.carry),
    ] {
        out.set_item(name, value)?;
    }
    out.set_item("wrap_fraction", one.wrap_fraction)?;
    out.set_item("active", one.active)?;
    out.set_item("flags", one.flags)?;
    out.set_item("advanced", one.advanced)?;
    Ok(out)
}

/// The clock of one motion.
#[pyclass(name = "c_native_clock", module = "arika.rules")]
struct PyClock(NativeClock);

#[pymethods]
impl PyClock {
    #[new]
    #[pyo3(signature = (
        fps, frame_count, start = 0.0, end = -1.0, speed = 1.0, blend = 0.0, reverse = false,
        r#loop = false, stop_after = -1.0, scale_channels = 0, inherited_blend = None))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        fps: f64,
        frame_count: u16,
        start: f64,
        end: f64,
        speed: f64,
        blend: f64,
        reverse: bool,
        r#loop: bool,
        stop_after: f64,
        scale_channels: usize,
        inherited_blend: Option<(f64, f64)>,
    ) -> PyResult<Self> {
        NativeClock::new(
            fps as f32,
            frame_count,
            start as f32,
            end as f32,
            speed as f32,
            blend as f32,
            reverse,
            r#loop,
            stop_after as f32,
            scale_channels,
            inherited_blend.map(|(total, left)| (total as f32, left as f32)),
        )
        .map(Self)
        .map_err(wrong)
    }

    #[getter]
    fn m_frame_period(&self) -> f32 {
        self.0.frame_period
    }

    #[getter]
    fn m_start(&self) -> f32 {
        self.0.start
    }

    #[getter]
    fn m_end(&self) -> f32 {
        self.0.end
    }

    #[getter]
    fn m_speed(&self) -> f32 {
        self.0.speed
    }

    #[getter]
    fn m_baseline(&self) -> f32 {
        self.0.baseline
    }

    #[getter]
    fn m_scale_channels(&self) -> usize {
        self.0.scale_channels
    }

    #[getter]
    fn m_position(&self) -> f32 {
        self.0.position
    }

    #[setter]
    fn set_m_position(&mut self, value: f32) {
        self.0.position = value;
    }

    #[getter]
    fn m_blend_total(&self) -> f32 {
        self.0.blend_total
    }

    #[getter]
    fn m_blend_remaining(&self) -> f32 {
        self.0.blend_remaining
    }

    #[setter]
    fn set_m_blend_remaining(&mut self, value: f32) {
        self.0.blend_remaining = value;
    }

    #[getter]
    fn m_stop_timer(&self) -> f32 {
        self.0.stop_timer
    }

    #[setter]
    fn set_m_stop_timer(&mut self, value: f32) {
        self.0.stop_timer = value;
    }

    #[getter]
    fn m_flags(&self) -> u32 {
        self.0.flags
    }

    #[setter]
    fn set_m_flags(&mut self, flags: u32) {
        self.0.flags = flags;
    }

    #[getter]
    fn m_initialization_tick<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.0
            .initialization_tick
            .as_ref()
            .map(|one| shown(py, one))
            .transpose()
    }

    #[pyo3(signature = (carry = 0.0, wrap_fraction = None, advanced = false))]
    fn snapshot<'py>(
        &self,
        py: Python<'py>,
        carry: f64,
        wrap_fraction: Option<f64>,
        advanced: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        let part = wrap_fraction.map(|part| part as f32);
        shown(py, &self.0.snapshot(carry as f32, part, advanced))
    }

    fn step<'py>(&mut self, py: Python<'py>, delta: f64) -> PyResult<Bound<'py, PyDict>> {
        if !delta.is_finite() {
            return Err(wrong("nonfinite clock delta"));
        }
        shown(py, &self.0.step(delta as f32))
    }
}

/// What comes after a part of an action: 0x1D73A8.
#[pyfunction]
fn startup_control<'py>(
    py: Python<'py>,
    records: Vec<Bound<'py, PyAny>>,
    index: usize,
) -> PyResult<Bound<'py, PyDict>> {
    let record = records
        .get(index)
        .ok_or_else(|| wrong("segment index out of range"))?;
    let after = control(item(record, "flags")?.extract()?, index, records.len()).map_err(wrong)?;
    let out = PyDict::new(py);
    out.set_item("segment", after.next)?;
    out.set_item("transition", after.how)?;
    out.set_item("blend_request", after.blend)?;
    Ok(out)
}

/// The parts of an action and the clock of the one that plays. What began and
/// what was to be seen in a step is in `m_began` and `m_ticks`.
#[pyclass(name = "c_action", subclass, module = "arika.rules")]
struct PyAction {
    action: Action,
    began: Vec<Began>,
    ticks: Vec<Tick>,
}

#[pymethods]
impl PyAction {
    /// `segments` have a `record`, a `motion` and the `control` after them.
    #[new]
    fn new(segments: HashMap<usize, Bound<'_, PyAny>>, blend: f64) -> PyResult<Self> {
        let count = segments.keys().max().map_or(0, |last| last + 1);
        let mut parts = vec![None; count];
        for (number, segment) in &segments {
            let (record, motion) = (item(segment, "record")?, item(segment, "motion")?);
            let after = item(segment, "control")?;
            parts[*number] = Some(Part {
                fps: item(&motion, "fps")?.extract()?,
                frames: item(&motion, "frame_count")?.extract()?,
                scale_channels: item(&motion, "channel_counts")?.get_item(2)?.extract()?,
                start: item(&record, "start_frame")?.extract()?,
                end: item(&record, "end_frame")?.extract()?,
                speed: item(&record, "speed")?.extract()?,
                control: action::Control {
                    next: item(&after, "segment")?.extract()?,
                    how: match item(&after, "transition")?.extract::<String>()?.as_str() {
                        "replay" => "replay",
                        "stop" => "stop",
                        "jump" => "jump",
                        _ => "advance",
                    },
                    blend: item(&after, "blend_request")?.extract()?,
                },
            });
        }
        let (action, began) = Action::new(parts, 0, blend).map_err(wrong)?;
        Ok(Self {
            action,
            began: vec![began],
            ticks: Vec::new(),
        })
    }

    #[getter]
    fn m_index(&self) -> usize {
        self.action.index
    }

    #[getter]
    fn m_finished(&self) -> bool {
        self.action.finished
    }

    #[getter]
    fn m_carry(&self) -> f32 {
        self.action.carry
    }

    #[getter]
    fn m_state<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        shown(py, &self.action.state)
    }

    /// A copy of the clock that runs now.
    #[getter]
    fn m_clock(&self) -> PyClock {
        PyClock(self.action.clock.clone())
    }

    /// Part, how it came to it, what was left, the blend and the clock.
    #[getter]
    #[allow(clippy::type_complexity)]
    fn m_began<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Vec<(usize, &'static str, f32, f64, Bound<'py, PyDict>)>> {
        self.began
            .iter()
            .map(|one| {
                Ok((
                    one.part,
                    one.how,
                    one.carry,
                    one.blend,
                    shown(py, &one.state)?,
                ))
            })
            .collect()
    }

    /// Part, the clock, and whether the pose goes bone by bone.
    #[getter]
    fn m_ticks<'py>(&self, py: Python<'py>) -> PyResult<Vec<(usize, Bound<'py, PyDict>, bool)>> {
        self.ticks
            .iter()
            .map(|one| Ok((one.part, shown(py, &one.state)?, one.blends)))
            .collect()
    }

    fn go_on(&mut self, seconds: f64) -> PyResult<()> {
        (self.began, self.ticks) = self.action.step(seconds).map_err(wrong)?;
        Ok(())
    }
}

/// How the motions of a fighter move and turn it, by motion and variant.
#[pyclass(name = "c_ways", frozen, module = "arika.rules")]
struct PyWays(Ways);

#[pymethods]
impl PyWays {
    /// Both have the times of keys, and the places or rotations there.
    #[new]
    fn new(ways: &Bound<'_, PyDict>, rotations: &Bound<'_, PyDict>) -> PyResult<Self> {
        let mut out = Ways::default();
        for (key, track) in ways {
            let (times, places): (Vec<f64>, Vec<Bound<'_, PyAny>>) = track.extract()?;
            if times.is_empty() || times.len() != places.len() {
                return Err(wrong("a way needs as many places as times"));
            }
            let places = places
                .iter()
                .map(sized::<3>)
                .collect::<PyResult<Vec<_>>>()?;
            out.ways.insert(key.extract()?, Way { times, places });
        }
        for (key, track) in rotations {
            let (times, values): (Vec<f64>, Vec<Bound<'_, PyAny>>) = track.extract()?;
            out.turns.insert(key.extract()?, turns(times, &values)?);
        }
        Ok(Self(out))
    }
}

/// An action of a fighter that may begin with any of its records.
#[pyclass(name = "c_fight_action", module = "arika.rules")]
struct PyFightAction {
    action: FightAction,
    #[pyo3(get)]
    m_records: Py<PyList>,
    /// The frames of the motion of each record, if it is there.
    frames: Vec<Option<u16>>,
    ways: Option<Py<PyWays>>,
}

#[pymethods]
impl PyFightAction {
    /// `lengths` has the frames of each (motion, variant) that is there.
    #[new]
    #[pyo3(signature = (records, index, blend, lengths, ways = None, before = None))]
    fn new(
        py: Python<'_>,
        records: Bound<'_, PyList>,
        index: usize,
        blend: f64,
        lengths: &Bound<'_, PyAny>,
        ways: Option<Py<PyWays>>,
        before: Option<Py<PyFightAction>>,
    ) -> PyResult<Self> {
        let (mut entries, mut parts, mut frames) = (Vec::new(), Vec::new(), Vec::new());
        for (place, record) in records.iter().enumerate() {
            let key = (
                item(&record, "motion_id")?.extract()?,
                item(&record, "variant")?.extract()?,
            );
            entries.push(Entry {
                key,
                again: item(&record, "again")?.is_truthy()?,
            });
            let flags = item(&record, "flags")?.extract()?;
            let long: Option<u16> = lengths
                .contains(key)?
                .then(|| lengths.get_item(key)?.extract())
                .transpose()?;
            frames.push(long);
            let Some(long) = long else {
                parts.push(None); // the arcade disc has fewer
                continue;
            };
            parts.push(Some(Part {
                fps: 60.0,
                frames: long,
                scale_channels: 0,
                start: item(&record, "start_frame")?.extract()?,
                end: item(&record, "end_frame")?.extract()?,
                speed: item(&record, "speed")?.extract()?,
                control: control(flags, place, records.len()).map_err(wrong)?,
            }));
        }
        let before = before.as_ref().map(|one| one.bind(py).borrow());
        let action = FightAction::new(
            entries,
            parts,
            index,
            blend,
            before
                .as_ref()
                .map(|one| (&one.action, one.m_records.bind(py).is(&records))),
        )
        .map_err(wrong)?;
        Ok(Self {
            action,
            m_records: records.unbind(),
            frames,
            ways,
        })
    }

    fn step(&mut self, seconds: f64) -> PyResult<()> {
        let none = Ways::default();
        let ways = self.ways.as_ref().map_or(&none, |ways| &ways.get().0);
        self.action.step(seconds, ways).map_err(wrong)
    }

    #[getter]
    fn m_index(&self) -> usize {
        self.action.action.index
    }

    #[getter]
    fn m_finished(&self) -> bool {
        self.action.action.finished
    }

    #[getter]
    fn m_changed(&self) -> bool {
        self.action.trail.changed
    }

    #[getter]
    fn m_moved(&self) -> Triple {
        tuple(self.action.trail.moved)
    }

    #[getter]
    fn m_turned(&self) -> (f64, f64, f64, f64) {
        self.action.trail.turned.into()
    }

    #[getter]
    fn m_state<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        shown(py, &self.action.action.state)
    }

    /// Counted in the motion that plays now (0x1D7870).
    #[getter]
    fn frame(&self) -> i64 {
        self.action.frame()
    }

    /// All frames of the motion, whatever part of it is played.
    #[getter]
    fn length(&self) -> PyResult<u16> {
        self.frames[self.action.action.index].ok_or_else(|| wrong("the motion is not there"))
    }
}

/// What both hands of a motion hold, for who asks in each frame.
#[pyclass(name = "c_hands", frozen, module = "arika.rules")]
struct PyHands(Hands);

#[pymethods]
impl PyHands {
    #[new]
    fn new(motion: &Bound<'_, PyAny>) -> PyResult<Self> {
        for node in item(motion, "nodes")?.try_iter()? {
            let node = node?;
            if !node.contains("name")? || item(&node, "name")?.extract::<String>()? != "HandAni" {
                continue;
            }
            let track = item(&item(&node, "tracks")?, "translation")?;
            let mut shapes = Vec::new();
            for value in item(&track, "values")?.try_iter()? {
                let value = value?;
                let of = |axis: usize| -> PyResult<i64> {
                    Ok(value.get_item(axis)?.extract::<f64>()? as i64)
                };
                shapes.push((of(0)?, of(2)?));
            }
            return Ok(Self(Hands {
                times: item(&track, "times")?.extract()?,
                shapes,
            }));
        }
        Ok(Self(Hands::default()))
    }

    /// Left and right; a negative one stays as it was.
    fn at(&self, time: f64) -> PyResult<(i64, i64)> {
        let (left, right) = self.0.at(time);
        if left.max(right) >= 10 {
            return Err(wrong("HandAni index exceeds the runtime hand table"));
        }
        Ok((left, right))
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyClock>()?;
    module.add_class::<PyAction>()?;
    module.add_class::<PyWays>()?;
    module.add_class::<PyFightAction>()?;
    module.add_class::<PyHands>()?;
    module.add_function(wrap_pyfunction!(startup_control, module)?)
}
