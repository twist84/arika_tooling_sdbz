//! Ki blasts in flight, after the "shells" of the EU-beta ELF.
//!
//! One starts at a hand, looks up or down to the opponent, flies on while
//! turning a little, and is gone when it meets somebody, something or another
//! blast, or after some time. Some blows send it back, stronger and faster
//! each time (0x3B7200).
use std::f64::consts::PI;

use crate::shots::{follow, Who, HIGH, NEAR};
use crate::space::{add, length, sub, Point};
use crate::specials::remainder;

/// How much faster it is each time that it was sent back (0x4AD8A0).
pub const FASTER: [f64; 6] = [1.5, 1.7, 2.0, 2.3, 2.6, 3.0];

/// The record of one (0x4AD910).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Kind {
    pub speed: f64,
    pub life: i64,
    /// How far it turns in a frame, and what it does not follow.
    pub turn: f64,
    pub widest: f64,
    /// The steepest aim, or none at all.
    pub cone: Option<f64>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    Flies,
    /// It was sent back, and stands for a moment.
    Waits,
    Fades,
    Gone,
}

pub struct Blast<W: Who> {
    pub owner: W,
    pub target: W,
    pub kind: Kind,
    /// Which hit of its motion it is, if any.
    pub level: Option<usize>,
    /// How often it was sent back.
    pub back: usize,
    pub life: i64,
    pub faster: f64,
    pub state: State,
    pub shown: f64,
    pub age: i64,
    wait: i64,
    pub place: Point,
    pub from: Point,
    pub pitch: f64,
    pub yaw: f64,
    /// Where it began, and how it was turned there.
    pub launched: Option<(Point, f64, f64)>,
}

impl<W: Who> Blast<W> {
    pub fn new(
        owner: W,
        target: W,
        kind: Kind,
        level: Option<usize>,
        pitch: f64,
        place: Point,
    ) -> Self {
        // Between the fighter and its hand nothing gets away either.
        let [x, _, z] = owner.position();
        Self {
            yaw: owner.angle(),
            owner,
            target,
            kind,
            level,
            back: 0,
            life: kind.life,
            faster: 1.0,
            state: State::Flies,
            shown: 1.0,
            age: 0,
            wait: 0,
            place,
            from: [x, place[1], z],
            pitch,
            launched: None,
        }
    }

    fn way(&self, start: Point) -> Point {
        let [x, y, z] = self.target.position();
        sub([x, y - self.target.height() + HIGH, z], start)
    }

    /// 0x3D1280: up or down only, as seen from the thrower's middle.
    fn aim(&mut self) {
        if let Some(cone) = self.kind.cone {
            let [x, _, z] = self.owner.position();
            let [x, y, z] = self.way([x, self.place[1], z]);
            let steep = (-y).atan2(length(&[x, z]).max(5.0));
            self.pitch = steep.clamp(-cone, cone);
        }
    }

    pub fn ahead(&self) -> Point {
        let flat = self.pitch.cos();
        [
            flat * self.yaw.sin(),
            -self.pitch.sin(),
            flat * self.yaw.cos(),
        ]
    }

    /// 0x3D0D70: one frame.
    pub fn step(&mut self) {
        self.age += 1;
        match self.state {
            State::Flies => self.fly(),
            State::Waits => {
                self.from = self.place;
                self.wait += 1;
                if self.wait >= 3 {
                    self.state = State::Flies;
                }
            }
            State::Fades => {
                self.shown -= 0.1;
                if self.shown <= 1e-6 {
                    self.state = State::Gone;
                }
            }
            State::Gone => {}
        }
        self.life -= 1;
    }

    fn fly(&mut self) {
        if self.life <= 0 {
            self.state = State::Fades;
        }
        if self.age == 1 {
            self.aim();
            self.launched = Some((self.place, self.pitch, self.yaw));
        }
        let [x, y, z] = self.way(self.place);
        let (far, kind) = (length(&[x, z]), self.kind);
        if far >= NEAR && kind.turn != 0.0 {
            self.pitch = follow(self.pitch, (-y).atan2(far), kind.turn, kind.widest);
            self.yaw = follow(self.yaw, x.atan2(z), kind.turn, kind.widest);
        }
        if self.age > 1 {
            self.from = self.place;
        }
        self.place = add(self.place, self.ahead(), kind.speed * self.faster);
    }

    /// 0x3B7200: now it is the other's.
    pub fn send_back(&mut self) {
        const MOST: usize = 10;
        if self.back >= MOST {
            self.state = State::Gone;
            return;
        }
        if let Some(&faster) = FASTER.get(self.back) {
            self.level = self.level.map(|level| level + 1);
            self.faster = faster;
        }
        self.back += 1;
        std::mem::swap(&mut self.owner, &mut self.target);
        self.life = self.kind.life;
        self.yaw = remainder(self.yaw + PI);
        self.aim();
        (self.state, self.wait) = (State::Waits, 0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::shots::tests::stands;

    fn blast() -> Blast<impl Who> {
        let one = stands();
        let other = one.opponent().unwrap();
        let kind = Kind {
            speed: 1.0,
            life: 140,
            turn: 0.0,
            widest: 1.0,
            cone: Some(PI / 4.0),
        };
        Blast::new(one, other, kind, Some(1), 0.0, [0.0, 10.0, 5.0])
    }

    #[test]
    fn it_flies_to_the_opponent_and_fades() {
        let mut blast = blast();
        for _ in 0..45 {
            blast.step();
        }
        assert_eq!(blast.place, [0.0, 10.0, 50.0]);
        for _ in 0..110 {
            blast.step();
        }
        assert_eq!(blast.state, State::Gone);
    }

    #[test]
    fn sent_back_it_is_faster_until_it_is_gone() {
        let mut blast = blast();
        blast.step();
        blast.send_back();
        assert_eq!((blast.level, blast.faster), (Some(2), 1.5));
        assert_eq!(blast.owner.position(), [0.0, 10.0, 50.0]);
        for _ in 0..9 {
            blast.send_back();
        }
        assert_eq!((blast.level, blast.faster), (Some(7), 3.0));
        blast.send_back();
        assert_eq!(blast.state, State::Gone);
    }
}
