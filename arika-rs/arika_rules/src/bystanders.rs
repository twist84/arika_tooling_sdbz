//! Those who live on a stage and watch the match, after the EU-beta ELF:
//! where each goes, which motion it makes and what it waits for. Their models
//! and motions are read and drawn in Python.
use crate::space::{length, total};

/// Frames.
pub const SECOND: f64 = 60.0;
/// Of the rest of a turn, in a frame.
const TURNS: f64 = 0.1;
pub const STILL: [f64; 4] = [0.0, 0.0, 0.0, 1.0];

/// The rotation of somebody who looks that way.
pub fn facing(x: f64, z: f64) -> [f64; 4] {
    let half = x.atan2(z) / 2.0;
    [0.0, half.sin(), 0.0, half.cos()]
}

/// Draws of the game.
pub trait Chance {
    /// From 0 to below 1.
    fn random(&mut self) -> f64;
    /// From 0 to below `count`.
    fn below(&mut self, count: i64) -> i64;
}

/// Where one is, which motion it makes, and for how long already.
#[derive(Clone, Debug, PartialEq)]
pub struct Body {
    pub position: [f64; 3],
    pub rotation: [f64; 4],
    pub motion: &'static str,
    pub seconds: f64,
    /// How much of it is seen.
    pub shown: f64,
}

impl Body {
    pub fn new(position: [f64; 3], motion: &'static str) -> Self {
        Body {
            position,
            rotation: STILL,
            motion,
            seconds: 0.0,
            shown: 1.0,
        }
    }

    pub fn play(&mut self, motion: &'static str) {
        (self.motion, self.seconds) = (motion, 0.0);
    }

    fn tick(&mut self) {
        self.seconds += 1.0 / SECOND;
    }

    /// A tenth of what is left of the way to another rotation.
    pub fn turn(&mut self, wanted: [f64; 4]) {
        let now = self.rotation;
        let wanted = if total((0..4).map(|at| now[at] * wanted[at])) < 0.0 {
            wanted.map(|part| -part)
        } else {
            wanted
        };
        let turned: [f64; 4] =
            std::array::from_fn(|at| (1.0 - TURNS) * now[at] + TURNS * wanted[at]);
        let long = total(turned.iter().map(|part| part * part)).sqrt();
        self.rotation = turned.map(|part| part / long);
    }

    pub fn near(&self, places: &[[f64; 3]], far: f64) -> bool {
        let [x, _, z] = self.position;
        places
            .iter()
            .any(|one| length(&[one[0] - x, one[2] - z]) <= far)
    }

    /// The rotation with which it looks between the fighters.
    pub fn sight(&self, places: &[[f64; 3]]) -> [f64; 4] {
        let (x, z) = (
            (places[0][0] + places[1][0]) / 2.0,
            (places[0][2] + places[1][2]) / 2.0,
        );
        facing(x - self.position[0], z - self.position[2])
    }
}

/// How long it goes on with something: seconds, and how many more at most.
fn how_long<C: Chance>(lasts: (f64, f64), chance: &mut C) -> f64 {
    lasts.0 + lasts.1 * chance.random()
}

/// 0x27BC90, 0x27BED0: Mr. Popo flies around the lookout on a carpet.
#[derive(Clone, Debug, PartialEq)]
pub struct Popo {
    pub angle: f64,
}

impl Popo {
    const FAR: f64 = 400.0;
    const HIGH: f64 = 14.0;
    const PACE: f64 = -0.001;

    pub fn new() -> (Self, Body) {
        (
            Popo { angle: 0.0 },
            Body::new([Self::FAR, Self::HIGH, 0.0], "msgmk1300"),
        )
    }

    pub fn step(&mut self, body: &mut Body) {
        body.tick();
        self.angle += Self::PACE;
        let (sine, cosine) = self.angle.sin_cos();
        body.position = [Self::FAR * cosine, Self::HIGH, -Self::FAR * sine];
        body.rotation = facing(sine, cosine);
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Walk {
    Choose,
    Stands,
    Strolls,
    Startled,
    Flees,
    Aside,
    Returns,
}

/// 0x266DA0, 0x267000: the announcer of the tournament, stage 6. He walks up
/// and down a little, and steps aside from who comes near.
#[derive(Clone, Debug, PartialEq)]
pub struct Announcer {
    pub state: Walk,
    pub left: f64,
    pub way: f64,
}

impl Announcer {
    pub const PLACE: [f64; 3] = [0.0, 24.0, -115.0];
    const NEAR: f64 = 50.0;
    const STANDS: &str = "msgmk2000";
    const STARTLED: &str = "msgmk2001";
    const WALKS: &str = "msgmk2002";
    /// To the left, to the right.
    const ASIDE: [&str; 2] = ["msgmk2004", "msgmk2003"];
    /// Once in so many times.
    const STROLLS: i64 = 16;
    const FAR: f64 = 13.0;
    const AWAY: f64 = 17.0;
    const BACK: f64 = 0.7;
    const LASTS: (f64, f64) = (2.0, 2.0);

    pub fn new() -> (Self, Body) {
        let it = Announcer {
            state: Walk::Choose,
            left: 0.0,
            way: 1.0,
        };
        (it, Body::new(Self::PLACE, Self::STANDS))
    }

    fn walks(&mut self, body: &mut Body) {
        self.way = -self.way;
        body.rotation = facing(self.way, 0.0);
        if body.motion != Self::WALKS {
            body.play(Self::WALKS);
        }
    }

    fn stands<C: Chance>(&mut self, body: &mut Body, chance: &mut C) {
        (body.position, body.rotation) = (Self::PLACE, STILL);
        (self.state, self.left) = (Walk::Stands, how_long(Self::LASTS, chance));
        if body.motion != Self::STANDS {
            body.play(Self::STANDS);
        }
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        let (mut x, home) = (body.position[0], Self::PLACE[0]);
        let near = places
            .iter()
            .any(|one| length(&[one[0] - home, one[2] - Self::PLACE[2]]) <= Self::NEAR);
        if matches!(self.state, Walk::Strolls | Walk::Flees | Walk::Returns) {
            x += self.way;
            body.position = [x, Self::PLACE[1], Self::PLACE[2]];
        }
        self.left -= 1.0 / SECOND;
        let far = (x - home).abs();
        match self.state {
            Walk::Choose => {
                if chance.below(Self::STROLLS) != 0 {
                    self.stands(body, chance);
                } else {
                    (self.state, self.left) = (Walk::Strolls, how_long(Self::LASTS, chance));
                    self.walks(body);
                }
            }
            Walk::Stands => {
                if self.left < 0.0 {
                    self.state = Walk::Choose;
                } else if near {
                    (self.state, self.left) = (Walk::Startled, 0.5);
                    body.play(Self::STARTLED);
                }
            }
            Walk::Strolls => {
                if far >= Self::FAR {
                    self.way = 1f64.copysign(home - x);
                    body.rotation = facing(self.way, 0.0);
                }
                if self.left < 0.0 && far < Self::BACK {
                    self.state = Walk::Choose;
                    (body.position, body.rotation) = (Self::PLACE, STILL);
                }
            }
            Walk::Startled => {
                if self.left < 0.0 {
                    self.state = Walk::Flees;
                    self.walks(body);
                }
            }
            Walk::Flees => {
                if far >= Self::AWAY {
                    (self.state, self.left) = (Walk::Aside, 1.0);
                    body.rotation = STILL;
                    body.play(Self::ASIDE[(x > home) as usize]);
                }
            }
            Walk::Aside => {
                if near {
                    self.left += 1.0 / SECOND; // he waits
                } else if self.left < 0.0 {
                    self.state = Walk::Returns;
                    self.walks(body);
                }
            }
            Walk::Returns => {
                if far < Self::BACK {
                    self.stands(body, chance); // he is back
                }
            }
        }
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// Always the same draw.
    pub struct Same(pub f64);

    impl Chance for Same {
        fn random(&mut self) -> f64 {
            self.0
        }
        fn below(&mut self, count: i64) -> i64 {
            ((count as f64) * self.0) as i64
        }
    }

    #[test]
    fn popo_flies_around() {
        let (mut popo, mut body) = Popo::new();
        for _ in 0..1000 {
            popo.step(&mut body);
        }
        assert!((length(&[body.position[0], body.position[2]]) - 400.0).abs() < 1e-9);
        assert!(body.position[2] > 0.0);
    }

    #[test]
    fn the_announcer_steps_aside() {
        let (mut one, mut body) = Announcer::new();
        one.step(&mut body, &[[300.0, 0.0, 0.0]; 2], &mut Same(0.5));
        assert_eq!(one.state, Walk::Stands);
        one.step(
            &mut body,
            &[[0.0, 0.0, -100.0], [300.0, 0.0, 0.0]],
            &mut Same(0.5),
        );
        assert_eq!((one.state, body.motion), (Walk::Startled, "msgmk2001"));
        for _ in 0..60 {
            one.step(
                &mut body,
                &[[0.0, 0.0, -100.0], [300.0, 0.0, 0.0]],
                &mut Same(0.5),
            );
        }
        assert_eq!(one.state, Walk::Aside);
        assert_eq!(body.motion, "msgmk2004");
    }
}
