//! Beams like the Kamehameha, after the class at 0x4F3A20 of the EU-beta ELF.
//!
//! A beam is a row of points that begins at the hands. The first one flies
//! on, and every eighth frame a new one is left behind; once the beam is long
//! enough the last one follows. When it meets somebody it stands still and
//! loses a piece, for as long as there are any, and each time it hits again.
//! Who fires one may bend it sideways meanwhile, with up and down.
use crate::shots::{Piece, State, Who, HIGH, UP, UP_OR_DOWN};
use crate::space::{add, length, sub, sum, Point};

/// 72 bytes of 0x4AD490 and on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Kind {
    pub speed: f64,
    /// How far it bends in a frame, by the buttons.
    pub bends: f64,
    /// Of how many pieces it may be.
    pub most: i64,
    pub life: f64,
    /// For how long a piece comes out.
    pub frames: i64,
    /// The steepest aim, or none at all.
    pub cone: f64,
}

/// How much of it is there.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Grows {
    Not = 0,
    Grows = 1,
    Whole = 2,
}

/// What happens after it met something.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Loses {
    /// It waits, while more of it follows.
    Waits,
    /// What was coming out still does so.
    Comes,
    /// The last piece goes, and then what is left of the one before.
    Last,
    Rest,
}

pub struct Beam<W: Who> {
    pub owner: W,
    pub target: W,
    pub kind: Kind,
    /// How many hits its motion has, and which of them it is.
    pub hit_count: usize,
    pub level: usize,
    /// Pieces that still have to come out, and those that are there.
    pub left: i64,
    pub lit: i64,
    pub life: f64,
    /// Up and down bend it while this move goes on.
    guided: Option<W::Held>,
    pub state: State,
    pub bend: f64,
    pub pitch: f64,
    pub yaw: f64,
    pub place: Option<Point>,
    pub grows: Grows,
    hits: i64,
    time: i64,
    shrink: i64,
    wait: i64,
    loses: Loses,
    /// From where it flies to where it begins, and the way of its last piece.
    pub points: Vec<Point>,
    tail: Point,
    pub solid: bool,
}

impl<W: Who> Beam<W> {
    pub fn new(
        owner: W,
        target: W,
        kind: Kind,
        pieces: i64,
        (hit_count, level): (usize, usize),
        guided: bool,
    ) -> Self {
        Self {
            yaw: owner.angle(),
            guided: guided.then(|| owner.attack()),
            owner,
            target,
            kind,
            hit_count,
            level,
            left: pieces,
            lit: 0,
            life: kind.life,
            state: State::Starts,
            bend: 0.0,
            pitch: 0.0,
            place: None,
            grows: Grows::Not,
            hits: 0,
            time: 0,
            shrink: 0,
            wait: 0,
            loses: Loses::Waits,
            points: vec![[0.0; 3]],
            tail: [0.0; 3],
            solid: true,
        }
    }

    /// 0x3B3DE0, 0x3D1280: from the hands, and up or down at who is met.
    pub fn start(&mut self, place: Point) {
        let ([x, _, z], there) = (self.owner.position(), self.target.position());
        self.place = Some(place);
        if self.kind.cone != 0.0 {
            let rise = there[1] - self.target.height() + HIGH - place[1];
            let far = length(&[there[0] - x, there[2] - z]).max(5.0);
            self.pitch = (-rise).atan2(far).clamp(-self.kind.cone, self.kind.cone);
        }
        self.state = State::Flies;
    }

    /// 0x3B2970: one piece more, while it is not whole yet.
    pub fn grow(&mut self) -> bool {
        let grows = self.may_grow();
        self.left += i64::from(grows);
        grows
    }

    pub fn may_grow(&self) -> bool {
        self.grows == Grows::Grows && self.left + self.lit < self.kind.most
    }

    /// 0x3D0D70
    pub fn step(&mut self) {
        match self.state {
            State::Flies => self.fly(),
            State::Hits => self.lose(),
            State::Ends => self.state = State::Gone,
            _ => {}
        }
        self.life -= 1.0;
    }

    fn leave_point(&mut self) {
        self.points.insert(1, self.points[0]);
    }

    fn tail_from(&mut self) {
        if let [.., before, last] = self.points[..] {
            self.tail = sub(last, before);
        }
    }

    fn pull_tail(&mut self) {
        let left = 1.0 - self.shrink as f64 / self.kind.frames as f64;
        if let [.., before, last] = &mut self.points[..] {
            *last = add(*before, self.tail, left);
        }
    }

    /// 0x3B3F60
    fn fly(&mut self) {
        let guided = self.guided.as_ref();
        if guided.is_some_and(|attack| self.owner.is_at(attack)) {
            let held = self.owner.steers();
            if held & UP_OR_DOWN != 0 {
                self.bend += self.kind.bends * if held & UP != 0 { -1.0 } else { 1.0 };
            }
        }
        if self.grows == Grows::Not {
            (self.grows, self.lit) = (Grows::Grows, 1);
            self.left -= 1;
            self.leave_point();
            (self.time, self.shrink) = (0, 0);
        }
        let whole = self.grows == Grows::Whole;
        self.time += 1;
        if whole {
            self.shrink += 1;
            if self.time >= self.kind.frames {
                (self.time, self.shrink) = (0, 0);
                self.leave_point();
                self.points.pop();
                self.tail_from();
            }
        } else if self.time >= self.kind.frames {
            self.time = 0;
            self.leave_point();
            if self.left > 0 {
                self.left -= 1;
                self.lit += 1;
            } else {
                self.grows = Grows::Whole;
                self.tail_from();
            }
        }
        let way = [-self.bend.sin(), 0.0, self.bend.cos()];
        self.points[0] = add(self.points[0], way, self.kind.speed);
        if whole {
            self.pull_tail();
        }
        if self.life <= 0.0 {
            self.state = State::Ends;
        }
    }

    /// 0x3B3620: it hit, or was hit.
    pub fn meet(&mut self) {
        if self.hits == 0 {
            self.level += 1;
        }
        self.hits += 1;
        (self.state, self.solid) = (State::Hits, false);
        if self.grows == Grows::Whole {
            self.loses = Loses::Last;
            self.lit -= 1;
        } else if self.left > 0 {
            (self.loses, self.wait) = (Loses::Waits, self.kind.frames);
            self.left -= 1;
        } else {
            (self.loses, self.grows) = (Loses::Comes, Grows::Whole);
            self.shrink = self.time;
            self.lit -= 1;
            self.tail_from();
        }
    }

    fn flies_on(&mut self) {
        (self.state, self.solid, self.loses) = (State::Flies, true, Loses::Waits);
    }

    /// 0x3B37B0
    fn lose(&mut self) {
        let frames = self.kind.frames;
        if self.loses == Loses::Waits {
            self.wait -= 1;
            if self.wait <= 0 {
                self.flies_on();
            }
            return;
        }
        self.shrink += 1;
        if self.loses != Loses::Comes {
            self.pull_tail();
        }
        if self.loses == Loses::Rest {
            if self.shrink >= self.time {
                if self.lit > 0 {
                    self.flies_on();
                } else {
                    self.state = State::Ends;
                }
            }
        } else if self.shrink >= frames {
            if self.loses == Loses::Last {
                self.points.pop();
            }
            (self.loses, self.shrink) = (Loses::Rest, 0);
            self.tail_from();
        }
    }

    /// Which hit of its motion it is now.
    pub fn hit(&self) -> Option<usize> {
        (self.level < self.hit_count).then_some(self.level)
    }

    /// 0x302170: from the row of points to the stage.
    pub fn turned(&self) -> [Point; 3] {
        let ((sx, cx), (sy, cy)) = (self.pitch.sin_cos(), self.yaw.sin_cos());
        [
            [cy, sy * sx, sy * cx],
            [0.0, cx, -sx],
            [-sy, cy * sx, cy * cx],
        ]
    }

    /// 0x3B29C0: each piece that still does something.
    pub fn pieces(&self) -> Vec<Piece> {
        let Some(place) = self.place else {
            return Vec::new();
        };
        let turned = self.turned();
        let on_stage = |[x, y, z]: Point| {
            let way = turned.map(|[a, b, c]| a * x + b * y + c * z);
            sum(place, way)
        };
        let lit = self.lit.max(0) as usize;
        let pieces = self.points.windows(2).take(lit);
        pieces
            .map(|two| (on_stage(two[1]), on_stage(two[0])))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::shots::tests::stands;
    use crate::shots::Who;

    fn beam() -> Beam<impl Who> {
        let one = stands();
        let other = one.opponent().unwrap();
        let kind = Kind {
            speed: 2.0,
            bends: 0.1,
            most: 6,
            life: 180.0,
            frames: 8,
            cone: 0.7,
        };
        let mut beam = Beam::new(one, other, kind, 2, (16, 1), true);
        beam.start([0.0, 10.0, 0.0]);
        beam
    }

    #[test]
    fn it_grows_and_then_follows() {
        let mut beam = beam();
        for _ in 0..8 {
            beam.step();
        }
        assert_eq!((beam.lit, beam.left), (2, 0));
        assert!(beam.grow());
        for _ in 0..24 {
            beam.step();
        }
        assert_eq!((beam.grows, beam.lit), (Grows::Whole, 3));
        assert!(!beam.grow());
        assert_eq!(beam.pieces().len(), 3);
        assert_eq!(beam.pieces()[0].1, [0.0, 10.0, 64.0]);
    }

    #[test]
    fn it_loses_a_piece_with_each_hit() {
        let mut beam = beam();
        let mut met = 0;
        for _ in 0..180 {
            beam.step();
            if beam.solid && beam.state == State::Flies && beam.lit > 1 {
                beam.meet();
                met += 1;
            }
        }
        assert!(met > 0);
        assert_eq!(beam.level, 2);
    }
}
