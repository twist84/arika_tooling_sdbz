//! What a fighter does is a row of parts of motions, one after the other.
//!
//! What is left of a frame when one is over goes to the next (0x1D73A8).
use std::collections::HashMap;

use crate::clock::{ClockSnapshot, NativeClock, DIRTY};
use crate::pose::Track;
use crate::space::Point;

pub type Error = &'static str;
pub type Turn = [f64; 4];
/// A motion and its variant.
pub type Key = (i64, i64);

pub const LEVEL: Turn = [0.0, 0.0, 0.0, 1.0];
/// More parts than that within one frame never end.
const MOST: usize = 4096;
/// How long one motion flows into the next if a part asks for it.
const BLEND: f32 = 0.17;

/// What comes after a part, by its flags.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Control {
    /// None if the action is over.
    pub next: Option<usize>,
    pub how: &'static str,
    /// How long to blend, or less than 0 to go on with what is left.
    pub blend: f32,
}

/// `index` of `count` parts has these flags.
pub fn control(flags: i64, index: usize, count: usize) -> Result<Control, Error> {
    let jumps = flags & 0x40000 != 0;
    if flags & !(0x270000 | if jumps { 0xFF } else { 0 }) != 0 {
        return Err("unsupported action flags");
    }
    let (next, how) = if flags & 0x20000 != 0 {
        (Some(index), "replay")
    } else if flags & 0x10000 != 0 {
        (None, "stop")
    } else if jumps {
        (Some((flags & 0xFF) as usize), "jump")
    } else {
        (Some(index + 1), "advance")
    };
    if next.is_some_and(|next| next >= count) {
        return Err("action leaves table");
    }
    let blends = matches!(how, "jump" | "advance") && flags & 0x200000 != 0;
    Ok(Control {
        next,
        how,
        blend: if blends { BLEND } else { -1.0 },
    })
}

/// One part of an action.
#[derive(Clone, Debug)]
pub struct Part {
    pub fps: f64,
    pub frames: u16,
    pub scale_channels: usize,
    pub start: f64,
    pub end: f64,
    pub speed: f64,
    pub control: Control,
}

/// That a part began.
#[derive(Clone, Copy, Debug)]
pub struct Began {
    pub part: usize,
    pub how: &'static str,
    pub carry: f32,
    pub blend: f64,
    pub state: ClockSnapshot,
}

/// A tick in which the pose goes on.
#[derive(Clone, Copy, Debug)]
pub struct Tick {
    pub part: usize,
    pub state: ClockSnapshot,
    /// Bone by bone, and not only what the motion moves (0x1B8948).
    pub blends: bool,
}

/// The parts of an action and the clock of the one that plays.
#[derive(Clone, Debug)]
pub struct Action {
    /// By its number; some may not be there.
    parts: Vec<Option<Part>>,
    pub index: usize,
    pub clock: NativeClock,
    pub state: ClockSnapshot,
    pub finished: bool,
    pub carry: f32,
}

impl Action {
    pub fn new(parts: Vec<Option<Part>>, first: usize, blend: f64) -> Result<(Self, Began), Error> {
        if !blend.is_finite() || blend < 0.0 {
            return Err("invalid initial blend");
        }
        let index = Self::there(&parts, first)?;
        let clock = Self::clock(&parts, index, blend, None)?;
        let state = Self::shown(&clock);
        let began = Began {
            part: index,
            how: "initial",
            carry: 0.0,
            blend,
            state,
        };
        let action = Self {
            parts,
            index,
            clock,
            state,
            finished: false,
            carry: 0.0,
        };
        Ok((action, began))
    }

    /// The part itself, or the last one before it that is there.
    fn there(parts: &[Option<Part>], index: usize) -> Result<usize, Error> {
        let is_there = |&index: &usize| parts[index].is_some();
        (0..parts.len().min(index + 1))
            .rev()
            .find(is_there)
            .or_else(|| (0..parts.len()).find(is_there))
            .ok_or("an action has no part")
    }

    fn clock(
        parts: &[Option<Part>],
        index: usize,
        blend: f64,
        old: Option<&NativeClock>,
    ) -> Result<NativeClock, Error> {
        let part = parts[index].as_ref().ok_or("an action has no such part")?;
        NativeClock::new(
            part.fps as f32,
            part.frames,
            part.start as f32,
            part.end as f32,
            part.speed as f32,
            blend as f32,
            false,
            false,
            -1.0,
            part.scale_channels,
            old.map(|old| (old.blend_total, old.blend_remaining)),
        )
    }

    /// A part without length gets its first tick at once (0x1B9968).
    fn shown(clock: &NativeClock) -> ClockSnapshot {
        clock
            .initialization_tick
            .unwrap_or_else(|| clock.snapshot(0.0, None, false))
    }

    /// Go on by some seconds; tells what began and what was to be seen.
    pub fn step(&mut self, seconds: f64) -> Result<(Vec<Began>, Vec<Tick>), Error> {
        if !seconds.is_finite() || seconds < 0.0 {
            return Err("invalid action delta");
        }
        let (mut left, mut began, mut ticks) = (seconds as f32, Vec::new(), Vec::new());
        if self.finished {
            self.carry = left;
            return Ok((began, ticks));
        }
        for _ in 0..MOST {
            let fresh = self.clock.flags & DIRTY != 0;
            let blend = self.clock.blend_remaining;
            self.state = self.clock.step(left);
            if self.state.advanced {
                ticks.push(Tick {
                    part: self.index,
                    state: self.state,
                    blends: fresh || self.state.blend_remaining > 0.0 || blend > 0.0,
                });
            }
            self.carry = self.state.carry;
            if self.state.active {
                return Ok((began, ticks));
            }
            let control = self.parts[self.index]
                .as_ref()
                .ok_or("an action has no such part")?
                .control;
            let Some(next) = control.next else {
                self.finished = true;
                return Ok((began, ticks));
            };
            let index = Self::there(&self.parts, next)?;
            let blend = f64::from(control.blend);
            self.clock = Self::clock(&self.parts, index, blend, Some(&self.clock))?;
            (self.index, self.state) = (index, Self::shown(&self.clock));
            began.push(Began {
                part: index,
                how: control.how,
                carry: self.carry,
                blend,
                state: self.state,
            });
            left = self.carry;
        }
        Err("action startup iteration limit (zero-duration cycle or excessive transitions)")
    }
}

/// The way of the bone `Trans` in one motion, which moves the fighter.
#[derive(Clone, Debug)]
pub struct Way {
    pub times: Vec<f64>,
    pub places: Vec<Point>,
}

impl Way {
    fn at(&self, time: f64) -> Point {
        let after = self.times.partition_point(|&key| key <= time + 1e-6);
        if after == 0 || after == self.times.len() {
            return self.places[after.saturating_sub(1)];
        }
        let (one, two) = (self.places[after - 1], self.places[after]);
        let part = (time - self.times[after - 1]) / (self.times[after] - self.times[after - 1]);
        std::array::from_fn(|axis| one[axis] + (two[axis] - one[axis]) * part.max(0.0))
    }
}

/// How the motions of a fighter move and turn it.
#[derive(Clone, Debug, Default)]
pub struct Ways {
    pub ways: HashMap<Key, Way>,
    pub turns: HashMap<Key, Track<4>>,
}

fn product([ax, ay, az, aw]: Turn, [bx, by, bz, bw]: Turn) -> Turn {
    [
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ]
}

/// What of a record tells whether the next one goes on with it.
#[derive(Clone, Copy, Debug)]
pub struct Entry {
    pub key: Key,
    /// It begins again, even if it is the same motion.
    pub again: bool,
}

/// How far a fighter has come and turned in its motion.
#[derive(Clone, Debug)]
pub struct Trail {
    place: Point,
    faced: Turn,
    /// In this frame.
    pub moved: Point,
    pub turned: Turn,
    /// Whether another part plays since this frame (+0xA9).
    pub changed: bool,
}

impl Default for Trail {
    fn default() -> Self {
        Self {
            place: [0.0; 3],
            faced: LEVEL,
            moved: [0.0; 3],
            turned: LEVEL,
            changed: false,
        }
    }
}

/// 0x1D6FE0, 0x1D7120: the same motion, only another part of it.
fn goes_on(old: Entry, new: Entry) -> bool {
    !new.again && old.key == new.key
}

/// An action of a fighter, which its motions move and turn.
#[derive(Clone, Debug)]
pub struct FightAction {
    pub action: Action,
    pub trail: Trail,
    entries: Vec<Entry>,
}

impl FightAction {
    /// It may begin with any part. `before` is what came before, if that is
    /// the `same` action.
    pub fn new(
        entries: Vec<Entry>,
        parts: Vec<Option<Part>>,
        first: usize,
        blend: f64,
        before: Option<(&Self, bool)>,
    ) -> Result<Self, Error> {
        let mut trail = Trail::default();
        if let Some((before, same)) = before {
            (trail.moved, trail.turned) = (before.trail.moved, before.trail.turned);
            let old = before.action.index;
            let goes = same && !before.action.finished && old != first;
            if goes && goes_on(entries[old], *entries.get(first).ok_or("no such part")?) {
                (trail.place, trail.faced) = (before.trail.place, before.trail.faced);
            }
        }
        let (action, _) = Action::new(parts, first, blend)?;
        Ok(Self {
            action,
            trail,
            entries,
        })
    }

    /// Also take the way of the bone `Trans`, which moves the fighter.
    ///
    /// When an action is over, its last bit is repeated (0x1D7870 returns).
    pub fn step(&mut self, seconds: f64, ways: &Ways) -> Result<(), Error> {
        if self.action.finished {
            self.action.step(seconds)?;
            return Ok(());
        }
        let old = self.action.index;
        self.action.step(seconds)?;
        let new = if self.action.finished {
            old
        } else {
            self.action.index
        };
        let trail = &mut self.trail;
        trail.changed = new != old;
        if new != old && !goes_on(self.entries[old], self.entries[new]) {
            (trail.place, trail.faced) = ([0.0; 3], LEVEL);
        }
        let (key, time) = (self.entries[new].key, self.action.state.sample_time);
        let place = ways
            .ways
            .get(&key)
            .map_or([0.0; 3], |way| way.at(f64::from(time)));
        trail.moved = if place.iter().any(|part| part.abs() > 1e-5) {
            std::array::from_fn(|axis| place[axis] - trail.place[axis])
        } else {
            [0.0; 3]
        };
        trail.place = place;
        let faced = ways
            .turns
            .get(&key)
            .map_or(Ok(LEVEL), |track| track.at(time))?;
        let [x, y, z, w] = trail.faced;
        trail.turned = product([-x, -y, -z, w], faced);
        trail.faced = faced;
        Ok(())
    }

    /// Counted in the motion that plays now (0x1D7870).
    pub fn frame(&self) -> i64 {
        (f64::from(self.action.state.sample_time) * 60.0 + 1e-3) as i64
    }
}

/// What both hands of a motion hold: its track `HandAni`.
#[derive(Clone, Debug, Default)]
pub struct Hands {
    pub times: Vec<f64>,
    /// Of the left and the right; less than 0 leaves one as it is.
    pub shapes: Vec<(i64, i64)>,
}

impl Hands {
    /// 0x1D7C38: always that of a key, also if one is as good as there.
    pub fn at(&self, time: f64) -> (i64, i64) {
        let (time, mut index) = (time as f32, 0);
        if time > 0.0 {
            for (number, &key) in self.times.iter().enumerate() {
                if ((key - f64::from(time)) as f32).abs() < 1e-5 {
                    index = number;
                    break;
                }
                if key > f64::from(time) {
                    break;
                }
                index = number;
            }
        }
        self.shapes.get(index).copied().unwrap_or((0, 0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn part(flags: i64, index: usize, count: usize) -> Option<Part> {
        Some(Part {
            fps: 2.0,
            frames: 3,
            scale_channels: 0,
            start: 0.0,
            end: -1.0,
            speed: 1.0,
            control: control(flags, index, count).unwrap(),
        })
    }

    fn pair(flags: i64) -> Vec<Option<Part>> {
        vec![part(flags, 0, 2), part(0x10000, 1, 2)]
    }

    #[test]
    fn what_is_left_goes_to_the_next_part() {
        let (mut action, _) = Action::new(pair(0), 0, 0.0).unwrap();
        let (began, _) = action.step(1.75).unwrap();
        assert_eq!((action.index, action.state.position), (1, -0.25));
        assert_eq!((began.len(), began[0].carry), (1, 0.25));
        action.step(1.5).unwrap();
        assert!(action.finished);
        assert_eq!(action.carry, 0.25);
    }

    #[test]
    fn flags_tell_what_comes_next() {
        let next = |flags| control(flags, 0, 2).unwrap();
        assert_eq!((next(0x230000).how, next(0x230000).blend), ("replay", -1.0));
        assert_eq!((next(0x240001).next, next(0x240001).blend), (Some(1), 0.17));
        assert_eq!(next(0x250001).next, None);
        assert!(control(0x100000, 0, 2).is_err());
        assert!(control(0, 1, 2).is_err());
    }

    #[test]
    fn a_part_that_is_not_there_gives_way_to_the_one_before() {
        let parts = vec![part(0, 0, 3), None, part(0x10000, 2, 3)];
        assert_eq!(Action::new(parts, 1, 0.0).unwrap().0.index, 0);
        let parts = vec![None, None, part(0x10000, 2, 3)];
        assert_eq!(Action::new(parts, 1, 0.0).unwrap().0.index, 2);
        assert!(Action::new(vec![None], 0, 0.0).is_err());
    }

    #[test]
    fn a_motion_moves_the_fighter() {
        let entry = Entry {
            key: (7, 0),
            again: false,
        };
        let way = Way {
            times: vec![0.0, 1.0],
            places: vec![[0.0; 3], [0.0, 0.0, 8.0]],
        };
        let ways = Ways {
            ways: HashMap::from([((7, 0), way)]),
            turns: HashMap::new(),
        };
        let mut one = FightAction::new(vec![entry; 2], pair(0), 0, 0.0, None).unwrap();
        one.step(0.5, &ways).unwrap();
        assert_eq!(one.trail.moved, [0.0; 3]);
        one.step(0.25, &ways).unwrap();
        assert_eq!(one.trail.moved, [0.0, 0.0, 2.0]);
        assert_eq!((one.frame(), one.trail.turned), (15, LEVEL));
    }

    #[test]
    fn hands_change_at_keys() {
        let hands = Hands {
            times: vec![0.0, 0.5],
            shapes: vec![(1, -1), (2, 3)],
        };
        assert_eq!(hands.at(0.4), (1, -1));
        assert_eq!(hands.at(0.499995), (2, 3));
        assert_eq!(Hands::default().at(1.0), (0, 0));
    }
}
