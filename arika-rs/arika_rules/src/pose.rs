//! The pose of a skeleton: what a motion has for each bone at a time, and how
//! that goes over from one motion to the next.
//!
//! The original reckons with 32 bits, so each step is rounded to them. A pose
//! is kept with 64, as one that was never touched is not rounded.
use std::collections::HashMap;

pub type Place = [f64; 3];
pub type Turn = [f64; 4];
pub type Error = &'static str;

/// Below this part of a turn the way between two is taken straight.
const NEAR: f32 = 0.001;
/// A key that is so close to the time counts as reached.
const CLOSE: f32 = 1e-5;

/// Bits of the components that a bone takes from a motion.
pub const PLACE: i64 = 1;
pub const TURN: i64 = 2;
pub const SIZE: i64 = 4;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bone {
    pub place: Place,
    pub turn: Turn,
    pub size: Place,
}

/// What a motion has for a bone at a time; not each has all of it.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Target {
    pub place: Option<Place>,
    pub turn: Option<Turn>,
    pub size: Option<Place>,
}

fn single<const N: usize>(values: [f64; N]) -> [f32; N] {
    values.map(|value| value as f32)
}

fn double<const N: usize>(values: [f32; N]) -> [f64; N] {
    values.map(f64::from)
}

/// A part of the straight way from one to the other.
pub fn blend_place(current: Place, target: Place, weight: f32) -> Place {
    let (a, b) = (single(current), single(target));
    double(std::array::from_fn(|axis| {
        a[axis] + (b[axis] - a[axis]) * weight
    }))
}

/// A part of the shorter turn from one to the other.
///
/// Where both are nearly the same, the original does not normalize what it
/// gets, and neither does this.
pub fn blend_turn(current: Turn, target: Turn, weight: f32) -> Turn {
    let (a, mut b) = (single(current), single(target));
    let mut same = a[1] * b[1];
    for axis in [0, 2, 3] {
        same += a[axis] * b[axis];
    }
    if same < 0.0 {
        same = -same;
        b = b.map(|value| -value);
    }
    let (mut old, mut new) = (1.0 - weight, weight);
    if 1.0 - same > NEAR {
        let sine = |angle: f32| f64::from(angle).sin() as f32;
        let angle = f64::from(same).clamp(-1.0, 1.0).acos() as f32;
        let whole = sine(angle);
        old = sine(angle * old) / whole;
        new = sine(angle * weight) / whole;
    }
    double(std::array::from_fn(|axis| new * b[axis] + old * a[axis]))
}

/// The keys of one component of one bone.
#[derive(Clone, Debug)]
pub struct Track<const N: usize> {
    times: Vec<f64>,
    values: Vec<[f32; N]>,
}

impl<const N: usize> Track<N> {
    pub fn new(times: Vec<f64>, values: Vec<[f64; N]>) -> Result<Self, Error> {
        if times.is_empty() || times.len() != values.len() {
            return Err("invalid pose track");
        }
        if values.iter().flatten().any(|value| !value.is_finite()) {
            return Err("invalid pose component");
        }
        Ok(Self {
            times,
            values: values.into_iter().map(single).collect(),
        })
    }

    /// Between which keys a time is, and how far on the way.
    fn find(&self, time: f32) -> Result<(usize, f32), Error> {
        let exact = f64::from(time);
        if time.is_nan() || time <= 0.0 {
            return Ok((0, 0.0));
        }
        // Keys that are clearly over need no look.
        let last = self.times.len() - 1;
        let first = self
            .times
            .partition_point(|&key| key < exact - 1e-4)
            .min(last);
        let mut index = 0;
        for (number, &key) in self.times.iter().enumerate().skip(first) {
            let here = key as f32;
            if (here - time).abs() < CLOSE {
                return Ok((number, 0.0));
            }
            if key > exact {
                if number == 0 {
                    return Err("track begins after requested positive time");
                }
                let before = self.times[number - 1] as f32;
                return Ok((number - 1, (time - before) / (here - before)));
            }
            index = number;
        }
        Ok((index, 0.0))
    }

    fn sample(
        &self,
        time: f32,
        blend: impl Fn([f64; N], [f64; N], f32) -> [f64; N],
    ) -> Result<[f64; N], Error> {
        let (index, part) = self.find(time)?;
        let value = double(self.values[index]);
        Ok(if part == 0.0 || index + 1 == self.values.len() {
            value
        } else {
            blend(value, double(self.values[index + 1]), part)
        })
    }
}

impl Track<3> {
    pub fn at(&self, time: f32) -> Result<Place, Error> {
        self.sample(time, blend_place)
    }
}

impl Track<4> {
    pub fn at(&self, time: f32) -> Result<Turn, Error> {
        self.sample(time, blend_turn)
    }
}

fn check(mask: i64, weight: f64) -> Result<f32, Error> {
    if !(0..=255).contains(&mask) {
        return Err("invalid bone component flags");
    }
    if !(0.0..=1.0).contains(&weight) {
        return Err("invalid pose blend coefficient");
    }
    Ok(weight as f32)
}

fn finite<const N: usize>(value: [f64; N]) -> Result<[f64; N], Error> {
    if value.iter().all(|part| part.is_finite()) {
        Ok(value)
    } else {
        Err("invalid pose component")
    }
}

/// One bone goes over to a target, or to how it rests without one.
///
/// Only the components of `mask` do; the size only with `sizes`.
pub fn apply_bone(
    current: &Bone,
    target: Option<&Target>,
    rest: &Bone,
    mask: i64,
    weight: f64,
    blends: bool,
    sizes: bool,
) -> Result<Bone, Error> {
    let weight = check(mask, weight)?;
    let (mut out, target) = (*current, target.copied().unwrap_or_default());
    if mask & PLACE != 0 {
        let value = finite(target.place.unwrap_or(rest.place))?;
        out.place = if blends {
            blend_place(current.place, value, weight)
        } else {
            double(single(value))
        };
    }
    if mask & TURN != 0 {
        let value = finite(target.turn.unwrap_or(rest.turn))?;
        out.turn = if blends {
            blend_turn(current.turn, value, weight)
        } else {
            double(single(value))
        };
    }
    if mask & SIZE != 0 && sizes {
        let value = finite(target.size.unwrap_or([1.0; 3]))?;
        out.size = if blends {
            blend_place(current.size, value, weight)
        } else {
            double(single(value))
        };
    }
    Ok(out)
}

/// The same with a target that is a mix of two.
#[allow(clippy::too_many_arguments)]
pub fn apply_bone_pair(
    current: &Bone,
    first: Option<&Target>,
    second: Option<&Target>,
    rest: &Bone,
    mask: i64,
    fraction: f64,
    weight: f64,
    blends: bool,
    sizes: bool,
) -> Result<Bone, Error> {
    if !(0.0..=1.0).contains(&fraction) {
        return Err("invalid source blend fraction");
    }
    // Without a first one the original goes the other way round.
    let (base, other, mix) = match (first, second) {
        (None, None) => return apply_bone(current, None, rest, mask, weight, blends, sizes),
        (None, Some(second)) => (*second, Target::default(), 1.0 - fraction as f32),
        (Some(first), second) => (*first, second.copied().unwrap_or_default(), fraction as f32),
    };
    let mixed = Target {
        place: (mask & PLACE != 0).then(|| {
            let of = |one: Target| one.place.unwrap_or(rest.place);
            blend_place(of(base), of(other), mix)
        }),
        turn: (mask & TURN != 0).then(|| {
            let of = |one: Target| one.turn.unwrap_or(rest.turn);
            blend_turn(of(base), of(other), mix)
        }),
        size: (mask & SIZE != 0 && sizes).then(|| {
            let of = |one: Target| one.size.unwrap_or([1.0; 3]);
            blend_place(of(base), of(other), mix)
        }),
    };
    apply_bone(current, Some(&mixed), rest, mask, weight, blends, sizes)
}

/// What a motion has for one bone.
#[derive(Clone, Debug, Default)]
pub struct BoneTracks {
    pub place: Option<Track<3>>,
    pub turn: Option<Track<4>>,
    pub size: Option<Track<3>>,
    /// Those of them that change at all, as bits.
    pub animated: i64,
}

impl BoneTracks {
    fn at(&self, mask: i64, time: f32, sizes: bool) -> Result<Target, Error> {
        const MISSING: Error = "a bone has no track";
        let mut out = Target::default();
        if mask & PLACE != 0 {
            out.place = Some(self.place.as_ref().ok_or(MISSING)?.at(time)?);
        }
        if mask & TURN != 0 {
            out.turn = Some(self.turn.as_ref().ok_or(MISSING)?.at(time)?);
        }
        if mask & SIZE != 0 && sizes {
            out.size = Some(self.size.as_ref().ok_or(MISSING)?.at(time)?);
        }
        Ok(out)
    }
}

/// A motion as a pose needs it.
#[derive(Clone, Debug, Default)]
pub struct Motion {
    pub bones: HashMap<String, BoneTracks>,
    /// Whether it changes the size of any bone.
    pub sizes: bool,
}

/// The pose of a skeleton now.
#[derive(Clone, Debug)]
pub struct Pose {
    pub names: Vec<String>,
    pub bones: Vec<Bone>,
    rest: Vec<Bone>,
    masks: Vec<i64>,
}

impl Pose {
    /// Of each bone its name, how it rests, and what it takes of a motion.
    pub fn new(bones: impl IntoIterator<Item = (String, Bone, i64)>) -> Self {
        let mut out = Self {
            names: Vec::new(),
            bones: Vec::new(),
            rest: Vec::new(),
            masks: Vec::new(),
        };
        for (name, rest, mask) in bones {
            out.names.push(name);
            out.bones.push(rest);
            out.rest.push(rest);
            out.masks.push(mask);
        }
        out
    }

    /// Back to how all bones rest.
    pub fn rest(&mut self) {
        self.bones.clone_from(&self.rest);
    }

    fn moving(&self) -> impl Iterator<Item = usize> + '_ {
        (0..self.names.len()).filter(|&index| self.masks[index] & (PLACE | TURN | SIZE) != 0)
    }

    /// All go over to a motion at a time, by a part of the way if it `blends`.
    ///
    /// With `second`, a time and a fraction, the target is between two times.
    pub fn apply(
        &mut self,
        motion: &Motion,
        time: f64,
        weight: f64,
        blends: bool,
        second: Option<(f64, f64)>,
    ) -> Result<(), Error> {
        let mut bones = self.bones.clone();
        for index in self.moving() {
            let (mask, rest) = (self.masks[index], &self.rest[index]);
            let tracks = motion.bones.get(&self.names[index]);
            let at = |time: f64| {
                tracks
                    .map(|tracks| tracks.at(mask, time as f32, motion.sizes))
                    .transpose()
            };
            let (current, target) = (&self.bones[index], at(time)?);
            bones[index] = match second {
                None => apply_bone(
                    current,
                    target.as_ref(),
                    rest,
                    mask,
                    weight,
                    blends,
                    motion.sizes,
                )?,
                Some((time, fraction)) => apply_bone_pair(
                    current,
                    target.as_ref(),
                    at(time)?.as_ref(),
                    rest,
                    mask,
                    fraction,
                    weight,
                    blends,
                    motion.sizes,
                )?,
            };
        }
        self.bones = bones;
        Ok(())
    }

    /// The same toward a mix of two motions, each with its time.
    pub fn apply_sources(
        &mut self,
        first: (&Motion, f64),
        second: (&Motion, f64),
        fraction: f64,
        weight: f64,
        blends: bool,
    ) -> Result<(), Error> {
        let sizes = second.0.sizes;
        if sizes && !first.0.sizes {
            return Err("mixed scale-channel transition is unsupported");
        }
        let mut bones = self.bones.clone();
        for index in self.moving() {
            let mask = self.masks[index];
            let at = |(motion, time): (&Motion, f64)| {
                motion
                    .bones
                    .get(&self.names[index])
                    .map(|tracks| tracks.at(mask, time as f32, sizes))
                    .transpose()
            };
            bones[index] = apply_bone_pair(
                &self.bones[index],
                at(first)?.as_ref(),
                at(second)?.as_ref(),
                &self.rest[index],
                mask,
                fraction,
                weight,
                blends,
                sizes,
            )?;
        }
        self.bones = bones;
        Ok(())
    }

    /// 0x1B0C30: only what the motion changes; the rest stays as it is.
    pub fn apply_animated(&mut self, motion: &Motion, time: f64) -> Result<(), Error> {
        let time = time as f32;
        for (name, bone) in self.names.iter().zip(&mut self.bones) {
            let Some(tracks) = motion.bones.get(name) else {
                continue;
            };
            let moves = |bit: i64| tracks.animated & bit != 0;
            if let Some(track) = tracks.place.as_ref().filter(|_| moves(PLACE)) {
                bone.place = track.at(time)?;
            }
            if let Some(track) = tracks.turn.as_ref().filter(|_| moves(TURN)) {
                bone.turn = track.at(time)?;
            }
            if let Some(track) = tracks.size.as_ref().filter(|_| moves(SIZE)) {
                bone.size = track.at(time)?;
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const REST: Bone = Bone {
        place: [0.0; 3],
        turn: [0.0, 0.0, 0.0, 1.0],
        size: [2.0; 3],
    };
    const THERE: Target = Target {
        place: Some([10.0, 20.0, 30.0]),
        turn: Some([0.0, 0.0, 1.0, 0.0]),
        size: Some([4.0; 3]),
    };

    #[test]
    fn only_what_the_mask_has_moves() {
        let out = apply_bone(&REST, Some(&THERE), &REST, PLACE, 0.5, true, true).unwrap();
        assert_eq!(
            out,
            Bone {
                place: [5.0, 10.0, 15.0],
                ..REST
            }
        );
        let out = apply_bone(&REST, Some(&THERE), &REST, SIZE, 1.0, true, false).unwrap();
        assert_eq!(out, REST);
    }

    #[test]
    fn without_a_target_it_rests_at_its_own_size() {
        let out = apply_bone(&REST, None, &REST, 7, 1.0, false, true).unwrap();
        assert_eq!(
            out,
            Bone {
                size: [1.0; 3],
                ..REST
            }
        );
    }

    #[test]
    fn a_turn_goes_the_shorter_way() {
        let one = [0.0, 0.0, 0.0, 1.0];
        assert_eq!(blend_turn(one, [0.0, 0.0, 0.0, -1.0], 0.5), one);
        let half = blend_turn(one, [0.0, 0.0, 1.0, 0.0], 0.5);
        assert!((half[2] - 0.5_f64.sqrt()).abs() < 1e-6);
    }

    #[test]
    fn a_track_has_ends_and_snaps_to_keys() {
        let track = Track::new(
            vec![0.0, 1.0, 2.0],
            vec![[0.0; 3], [10.0, 0.0, 0.0], [20.0, 0.0, 0.0]],
        )
        .unwrap();
        for (time, x) in [(1.000001, 10.0), (0.5, 5.0), (9.0, 20.0), (-1.0, 0.0)] {
            assert_eq!(track.at(time).unwrap(), [x, 0.0, 0.0]);
        }
        assert!(Track::<3>::new(vec![0.0], vec![]).is_err());
    }

    #[test]
    fn two_targets_are_mixed_first() {
        let current = Bone {
            place: [12.0; 3],
            ..REST
        };
        let rest = Target {
            place: Some([0.0; 3]),
            ..THERE
        };
        let out = apply_bone_pair(
            &current,
            Some(&THERE),
            Some(&rest),
            &REST,
            PLACE,
            0.25,
            0.5,
            true,
            true,
        )
        .unwrap();
        assert_eq!(out.place, [9.75, 13.5, 17.25]);
        assert!(apply_bone_pair(
            &REST,
            Some(&THERE),
            None,
            &REST,
            7,
            f64::NAN,
            1.0,
            true,
            true
        )
        .is_err());
    }

    #[test]
    fn a_motion_without_the_bone_lets_it_rest() {
        let start = Bone {
            place: [3.0; 3],
            ..REST
        };
        let mut pose = Pose::new([("bone".to_string(), start, 7)]);
        pose.bones[0].place = [8.0; 3];
        pose.apply(&Motion::default(), 0.0, 1.0, false, None)
            .unwrap();
        assert_eq!(pose.bones[0], start);
    }
}
