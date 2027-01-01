//! `arika_rules::pose`. In Python a pose is a dictionary of bones by name, and
//! each of these one of `translation`, `rotation` and `scale`.
use std::collections::HashMap;

use arika_rules::pose::{self, Bone, BoneTracks, Motion, Pose, Target, Track};
use pyo3::exceptions::PyKeyError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use crate::convert::{numbers, wrong};

const PATHS: [(&str, i64); 3] = [
    ("translation", pose::PLACE),
    ("rotation", pose::TURN),
    ("scale", pose::SIZE),
];

fn item<'py>(from: &Bound<'py, PyAny>, name: &str) -> PyResult<Bound<'py, PyAny>> {
    from.get_item(name)
}

fn sized<const N: usize>(value: &Bound<'_, PyAny>) -> PyResult<[f64; N]> {
    if value.len()? != N {
        return Err(wrong("invalid pose component"));
    }
    numbers(value)
}

pub fn bone(from: &Bound<'_, PyAny>) -> PyResult<Bone> {
    Ok(Bone {
        place: sized(&item(from, "translation")?)?,
        turn: sized(&item(from, "rotation")?)?,
        size: sized(&item(from, "scale")?)?,
    })
}

fn target(from: Option<Bound<'_, PyAny>>) -> PyResult<Option<Target>> {
    let Some(from) = from else { return Ok(None) };
    fn of<const N: usize>(from: &Bound<'_, PyAny>, name: &str) -> PyResult<Option<[f64; N]>> {
        from.contains(name)?
            .then(|| sized(&item(from, name)?))
            .transpose()
    }
    Ok(Some(Target {
        place: of(&from, "translation")?,
        turn: of(&from, "rotation")?,
        size: of(&from, "scale")?,
    }))
}

fn as_dict<'py>(py: Python<'py>, bone: &Bone) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    out.set_item("translation", PyList::new(py, bone.place)?)?;
    out.set_item("rotation", PyList::new(py, bone.turn)?)?;
    out.set_item("scale", PyList::new(py, bone.size)?)?;
    Ok(out)
}

fn track<const N: usize>(from: &Bound<'_, PyAny>) -> PyResult<Track<N>> {
    let values = item(from, "values")?
        .try_iter()?
        .map(|value| sized(&value?))
        .collect::<PyResult<Vec<_>>>()?;
    Track::new(item(from, "times")?.extract()?, values).map_err(wrong)
}

fn tracks(from: &Bound<'_, PyAny>) -> PyResult<BoneTracks> {
    let mut out = BoneTracks::default();
    for (path, bit) in PATHS {
        if !from.contains(path)? {
            continue;
        }
        let one = item(from, path)?;
        if one.contains("animated")? && item(&one, "animated")?.is_truthy()? {
            out.animated |= bit;
        }
        match bit {
            pose::PLACE => out.place = Some(track(&one)?),
            pose::TURN => out.turn = Some(track(&one)?),
            _ => out.size = Some(track(&one)?),
        }
    }
    Ok(out)
}

#[pyfunction]
fn lerp_vector(
    current: &Bound<'_, PyAny>,
    target: &Bound<'_, PyAny>,
    weight: f64,
) -> PyResult<Vec<f64>> {
    Ok(pose::blend_place(sized(current)?, sized(target)?, weight as f32).to_vec())
}

#[pyfunction]
fn blend_quaternion(
    current: &Bound<'_, PyAny>,
    target: &Bound<'_, PyAny>,
    weight: f64,
) -> PyResult<Vec<f64>> {
    Ok(pose::blend_turn(sized(current)?, sized(target)?, weight as f32).to_vec())
}

/// What a track has at a time; a rotation is turned the shorter way.
#[pyfunction]
fn sample_native_track(from: &Bound<'_, PyAny>, time: f64, path: &str) -> PyResult<Vec<f64>> {
    Ok(if path == "rotation" {
        track::<4>(from)?.at(time as f32).map_err(wrong)?.to_vec()
    } else {
        track::<3>(from)?.at(time as f32).map_err(wrong)?.to_vec()
    })
}

/// The turns of one bone, for who samples them in each frame.
#[pyclass(name = "c_turns", frozen, module = "arika.rules")]
struct PyTurns(Track<4>);

#[pymethods]
impl PyTurns {
    #[new]
    fn new(times: Vec<f64>, values: Vec<Bound<'_, PyAny>>) -> PyResult<Self> {
        let values = values.iter().map(sized).collect::<PyResult<Vec<_>>>()?;
        Track::new(times, values).map(Self).map_err(wrong)
    }

    fn at(&self, time: f64) -> PyResult<(f64, f64, f64, f64)> {
        let [x, y, z, w] = self.0.at(time as f32).map_err(wrong)?;
        Ok((x, y, z, w))
    }
}

#[pyfunction]
#[pyo3(signature = (current, target, rest, mask, weight, blend_active = true, scale_enabled = true))]
#[allow(clippy::too_many_arguments)]
fn apply_bone<'py>(
    py: Python<'py>,
    current: &Bound<'py, PyAny>,
    target: Option<Bound<'py, PyAny>>,
    rest: &Bound<'py, PyAny>,
    mask: i64,
    weight: f64,
    blend_active: bool,
    scale_enabled: bool,
) -> PyResult<Bound<'py, PyDict>> {
    let out = pose::apply_bone(
        &bone(current)?,
        self::target(target)?.as_ref(),
        &bone(rest)?,
        mask,
        weight,
        blend_active,
        scale_enabled,
    );
    as_dict(py, &out.map_err(wrong)?)
}

#[pyfunction]
#[pyo3(signature = (
    current, first, second, rest, mask, fraction, weight, blend_active = true,
    scale_enabled = true))]
#[allow(clippy::too_many_arguments)]
fn apply_bone_pair<'py>(
    py: Python<'py>,
    current: &Bound<'py, PyAny>,
    first: Option<Bound<'py, PyAny>>,
    second: Option<Bound<'py, PyAny>>,
    rest: &Bound<'py, PyAny>,
    mask: i64,
    fraction: f64,
    weight: f64,
    blend_active: bool,
    scale_enabled: bool,
) -> PyResult<Bound<'py, PyDict>> {
    let out = pose::apply_bone_pair(
        &bone(current)?,
        target(first)?.as_ref(),
        target(second)?.as_ref(),
        &bone(rest)?,
        mask,
        fraction,
        weight,
        blend_active,
        scale_enabled,
    );
    as_dict(py, &out.map_err(wrong)?)
}

/// By its id each motion that was used. It is held, so its id stays taken.
#[derive(Default)]
pub struct Motions(HashMap<usize, (Py<PyAny>, Motion)>);

impl Motions {
    /// Reads a motion once, for the bones that are named.
    pub fn learn(&mut self, motion: &Bound<'_, PyAny>, names: &[String]) -> PyResult<usize> {
        let id = motion.as_ptr() as usize;
        if self.0.contains_key(&id) {
            return Ok(id);
        }
        let mut out = Motion {
            sizes: item(motion, "channel_counts")?
                .get_item(2)?
                .extract::<i64>()?
                > 0,
            ..Motion::default()
        };
        for node in item(motion, "nodes")?.try_iter()? {
            let node = node?;
            if !node.contains("name")? {
                continue;
            }
            let name: String = item(&node, "name")?.extract()?;
            if names.contains(&name) {
                out.bones.insert(name, tracks(&item(&node, "tracks")?)?);
            }
        }
        self.0.insert(id, (motion.clone().unbind(), out));
        Ok(id)
    }

    pub fn of(&self, id: usize) -> &Motion {
        &self.0[&id].1
    }
}

/// The pose of a skeleton, which goes from motion to motion.
#[pyclass(name = "c_native_pose", module = "arika.rules")]
struct PyNativePose {
    pose: Pose,
    motions: Motions,
    /// The pose of now for Python, once somebody asked for it.
    shown: Option<Py<PyDict>>,
}

impl PyNativePose {
    fn show<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        for (name, bone) in self.pose.names.iter().zip(&self.pose.bones) {
            out.set_item(name, as_dict(py, bone)?)?;
        }
        Ok(out)
    }
}

#[pymethods]
impl PyNativePose {
    #[new]
    fn new(rest_pose: &Bound<'_, PyDict>, bone_flags: &Bound<'_, PyDict>) -> PyResult<Self> {
        let mut bones = Vec::new();
        for (name, rest) in rest_pose {
            let mask = bone_flags
                .get_item(&name)?
                .map_or(Ok(0), |mask| mask.extract())?;
            bones.push((name.extract()?, bone(&rest)?, mask));
        }
        Ok(Self {
            pose: Pose::new(bones),
            motions: Motions::default(),
            shown: None,
        })
    }

    /// The pose of now; it is not to be changed.
    #[getter]
    fn m_pose<'py>(&mut self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        if let Some(shown) = &self.shown {
            return Ok(shown.bind(py).clone());
        }
        let out = self.show(py)?;
        self.shown = Some(out.clone().unbind());
        Ok(out)
    }

    /// Put the bones that are named somewhere else.
    #[setter]
    fn set_m_pose(&mut self, bones: &Bound<'_, PyDict>) -> PyResult<()> {
        for (name, here) in self.pose.names.iter().zip(&mut self.pose.bones) {
            if let Some(there) = bones.get_item(name)? {
                *here = bone(&there)?;
            }
        }
        self.shown = None;
        Ok(())
    }

    /// A copy of it.
    fn pose<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.show(py)
    }

    #[pyo3(signature = (
        motion, time, weight, blend_active = true, second_time = None, fraction = None))]
    #[allow(clippy::too_many_arguments)]
    fn apply(
        &mut self,
        motion: &Bound<'_, PyAny>,
        time: f64,
        weight: f64,
        blend_active: bool,
        second_time: Option<f64>,
        fraction: Option<f64>,
    ) -> PyResult<()> {
        let id = self.motions.learn(motion, &self.pose.names)?;
        let second = second_time
            .map(|time| {
                fraction
                    .map(|fraction| (time, fraction))
                    .ok_or_else(|| PyKeyError::new_err("a second time needs a fraction"))
            })
            .transpose()?;
        self.shown = None;
        self.pose
            .apply(self.motions.of(id), time, weight, blend_active, second)
            .map_err(wrong)
    }

    #[pyo3(signature = (
        first_motion, first_time, second_motion, second_time, fraction, weight,
        blend_active = true))]
    #[allow(clippy::too_many_arguments)]
    fn apply_sources(
        &mut self,
        first_motion: &Bound<'_, PyAny>,
        first_time: f64,
        second_motion: &Bound<'_, PyAny>,
        second_time: f64,
        fraction: f64,
        weight: f64,
        blend_active: bool,
    ) -> PyResult<()> {
        let first = self.motions.learn(first_motion, &self.pose.names)?;
        let second = self.motions.learn(second_motion, &self.pose.names)?;
        self.shown = None;
        self.pose
            .apply_sources(
                (self.motions.of(first), first_time),
                (self.motions.of(second), second_time),
                fraction,
                weight,
                blend_active,
            )
            .map_err(wrong)
    }

    fn apply_animated(&mut self, motion: &Bound<'_, PyAny>, time: f64) -> PyResult<()> {
        let id = self.motions.learn(motion, &self.pose.names)?;
        self.shown = None;
        self.pose
            .apply_animated(self.motions.of(id), time)
            .map_err(wrong)
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyNativePose>()?;
    module.add_class::<PyTurns>()?;
    module.add_function(wrap_pyfunction!(lerp_vector, module)?)?;
    module.add_function(wrap_pyfunction!(blend_quaternion, module)?)?;
    module.add_function(wrap_pyfunction!(sample_native_track, module)?)?;
    module.add_function(wrap_pyfunction!(apply_bone, module)?)?;
    module.add_function(wrap_pyfunction!(apply_bone_pair, module)?)
}
