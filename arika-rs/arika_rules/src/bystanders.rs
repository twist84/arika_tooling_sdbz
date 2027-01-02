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
    /// From 0 to below `count`, as `randrange`.
    fn below(&mut self, count: i64) -> i64;
    /// One of `count`, as `choice`.
    fn choose(&mut self, count: usize) -> usize;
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
    pub const FAR: f64 = 400.0;
    pub const HIGH: f64 = 14.0;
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
    pub const STROLLS: i64 = 16;
    pub const FAR: f64 = 13.0;
    pub const AWAY: f64 = 17.0;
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

/// Pulls what jumps down, in a frame.
const PULL: f64 = 0.25;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Upas {
    Watches,
    Jumps,
    Runs,
}

/// 0x27A690, 0x27A990: Upa runs in a circle below the lookout of stage 3,
/// and watches from there.
#[derive(Clone, Debug, PartialEq)]
pub struct Upa {
    pub state: Upas,
    pub angle: f64,
    pub pace: f64,
    pub rises: f64,
    pub high: f64,
    pub left: f64,
    pub look: f64,
}

impl Upa {
    pub const MIDDLE: [f64; 3] = [-55.0, 4.62, -310.0];
    pub const FAR: f64 = 25.0;
    const NEAR: f64 = 40.0;
    const LASTS: (f64, f64) = (5.0, 5.0);
    const LOOKS_FOR: f64 = 1.65;
    const PACE: f64 = 0.02;
    const STANDS: &str = "msgmk1000";
    const RUNS: &str = "msgmk1001";
    /// 0x48A470
    const SIDES: [&str; 2] = ["msgmk1003", "msgmk1004"];

    pub fn new<C: Chance>(chance: &mut C) -> (Self, Body) {
        let it = Upa {
            state: Upas::Watches,
            angle: 0.0,
            pace: Self::PACE,
            rises: 0.0,
            high: 0.0,
            left: how_long(Self::LASTS, chance),
            look: Self::LOOKS_FOR,
        };
        let mut body = Body::new(Self::MIDDLE, Self::STANDS);
        it.stays(&mut body);
        (it, body)
    }

    fn stays(&self, body: &mut Body) {
        let [x, y, z] = Self::MIDDLE;
        body.position = [
            x + Self::FAR * self.angle.sin(),
            y + self.high,
            z + Self::FAR * self.angle.cos(),
        ];
    }

    fn runs(&mut self, body: &mut Body, pace: f64, seconds: f64) {
        (self.state, self.pace, self.left) = (Upas::Runs, pace, seconds);
        body.play(Self::RUNS);
    }

    fn watches<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.rotation = body.sight(places);
        self.left -= 1.0 / SECOND;
        self.look -= 1.0 / SECOND;
        if body.near(places, Self::NEAR) {
            (self.state, self.rises) = (Upas::Jumps, 2.0);
            body.play(Self::STANDS);
        } else if self.left < 0.0 {
            let seconds = how_long(Self::LASTS, chance);
            self.runs(body, Self::PACE, seconds);
        } else if self.look < 0.0 {
            self.look = Self::LOOKS_FOR;
            let x = (places[0][0] + places[1][0]) / 2.0 - Self::MIDDLE[0];
            let z = (places[0][2] + places[1][2]) / 2.0 - Self::MIDDLE[2];
            let (here, there) = self.angle.sin_cos();
            body.play(if x * here + z * there < 0.0 {
                Self::STANDS
            } else {
                Self::SIDES[(x * there - z * here <= 0.0) as usize]
            });
        }
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        match self.state {
            Upas::Watches => self.watches(body, places, chance),
            Upas::Jumps => {
                self.rises -= PULL;
                self.high += self.rises;
                if self.high < 0.0 {
                    self.high = 0.0;
                    self.runs(body, -Self::PACE, 1.5);
                }
            }
            Upas::Runs => {
                self.angle += self.pace;
                let way = 1f64.copysign(self.pace);
                body.rotation = facing(way * self.angle.cos(), -way * self.angle.sin());
                self.left -= 1.0 / SECOND;
                if self.left < 0.0 {
                    (self.state, self.look) = (Upas::Watches, 0.0);
                    self.left = how_long(Self::LASTS, chance);
                }
            }
        }
        self.stays(body);
    }
}

/// 0x297C80, 0x297F50: a Namekian of stage 5, who walks between four places,
/// and is startled by who comes near.
#[derive(Clone, Debug, PartialEq)]
pub struct Namekian {
    pub at: usize,
    pub way: i64,
    pub left: f64,
    wanted: [f64; 4],
    step: [f64; 2],
}

impl Namekian {
    const NEAR: f64 = 50.0;
    const PACE: f64 = 0.5;
    /// 0x48DE50
    pub const WAY: [[f64; 3]; 4] = [
        [-205.0, 60.82, -228.0],
        [-30.0, 60.82, -228.0],
        [-30.0, 60.82, -143.0],
        [-205.0, 60.82, -143.0],
    ];
    pub const STANDS: &str = "msgmk3000l";
    pub const LOOKS_ON: &str = "msgmk3001l";
    pub const WALKS: &str = "msgmk3002l";
    pub const STARTLED: &str = "msgmk3003";
    /// 0x48DEA0: how often it does each, of sixteen.
    pub const CHOICES: [(&str, usize); 3] =
        [(Self::STANDS, 10), (Self::LOOKS_ON, 5), (Self::WALKS, 1)];
    const LASTS: (f64, f64) = (2.0, 2.0);

    pub fn new() -> (Self, Body) {
        let it = Namekian {
            at: 0,
            way: 1,
            left: 0.0,
            wanted: STILL,
            step: [0.0; 2],
        };
        (it, Body::new(Self::WAY[0], Self::STANDS))
    }

    fn chosen<C: Chance>(chance: &mut C) -> &'static str {
        let mut draw = chance.choose(16);
        for (motion, count) in Self::CHOICES {
            if draw < count {
                return motion;
            }
            draw -= count;
        }
        Self::STANDS
    }

    fn does<C: Chance>(
        &mut self,
        body: &mut Body,
        motion: &'static str,
        seconds: Option<f64>,
        chance: &mut C,
    ) {
        if motion != body.motion {
            body.play(motion);
        }
        self.left = seconds.unwrap_or_else(|| how_long(Self::LASTS, chance));
        if motion == Self::WALKS {
            self.goes(body, chance);
        }
    }

    fn next(&self) -> usize {
        (self.at as i64 + self.way) as usize
    }

    fn goes<C: Chance>(&mut self, body: &mut Body, chance: &mut C) {
        if self.at == 0 {
            self.way = 1;
        } else if self.at >= Self::WAY.len() - 1 {
            self.way = -1;
        } else if chance.below(4) == 0 {
            self.way = [-1, 1][chance.choose(2)];
        }
        let (here, there) = (Self::WAY[self.at], Self::WAY[self.next()]);
        let way = [there[0] - here[0], there[2] - here[2]];
        (body.position, self.wanted) = (here, facing(way[0], way[1]));
        let long = length(&way);
        self.step = way.map(|part| Self::PACE * part / long);
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        self.left -= 1.0 / SECOND;
        if body.motion == Self::WALKS {
            let [x, y, z] = body.position;
            body.position = [x + self.step[0], y, z + self.step[1]];
            let goal = Self::WAY[self.next()];
            if length(&std::array::from_fn::<f64, 3, _>(|at| {
                body.position[at] - goal[at]
            })) < 1.0
            {
                self.at = self.next();
                if self.left < 0.0 {
                    body.position = goal;
                    let motion = Self::chosen(chance);
                    self.does(body, motion, None, chance);
                } else {
                    self.goes(body, chance);
                }
            }
        } else if body.motion == Self::STARTLED {
            if self.left < 0.0 {
                self.does(body, Self::WALKS, None, chance);
            }
        } else {
            self.wanted = body.sight(places);
            if self.left < 0.0 {
                let motion = Self::chosen(chance);
                self.does(body, motion, None, chance);
            } else if body.near(places, Self::NEAR) {
                self.does(body, Self::STARTLED, Some(1.33), chance);
            }
        }
        body.turn(self.wanted);
    }
}

/// 0x2A30F0, 0x2A3390: Chiaotzu flies around the palace of stage 4, and
/// watches.
#[derive(Clone, Debug, PartialEq)]
pub struct Chiaotzu {
    pub at: usize,
    pub way: i64,
    pub flies: bool,
    pub left: f64,
    pub cheer: f64,
    wanted: [f64; 4],
    step: [f64; 3],
}

impl Chiaotzu {
    const FLIES: &str = "msgmk3300";
    /// 0x48E820
    pub const CHEERS: [&str; 4] = [Self::FLIES, "msgmk3301", "msgmk3302", "msgmk3303"];
    const CHEERS_FOR: f64 = 4.0;
    const LASTS: (f64, f64) = (5.0, 5.0);
    const PACE: f64 = 0.5;
    /// 0x48E6D0
    pub const WAY: [[f64; 3]; 20] = [
        [-381.9, 59.5, 37.0],
        [-405.9, 59.5, -29.5],
        [-405.9, 53.0, -94.5],
        [-382.9, 51.0, -154.5],
        [-338.9, 51.0, -197.5],
        [-277.9, 54.5, -223.5],
        [-231.4, 57.0, -269.0],
        [-198.4, 57.0, -326.0],
        [-152.4, 43.5, -375.0],
        [-90.9, 34.0, -412.5],
        [-20.9, 34.0, -428.5],
        [48.6, 34.0, -427.5],
        [112.1, 34.0, -411.0],
        [158.1, 34.0, -381.0],
        [194.6, 37.5, -331.5],
        [216.1, 43.5, -270.0],
        [239.6, 50.0, -207.5],
        [269.1, 56.0, -153.0],
        [311.1, 63.5, -106.5],
        [357.6, 63.5, -61.0],
    ];

    pub fn new<C: Chance>(chance: &mut C) -> (Self, Body) {
        let at = chance.below(Self::WAY.len() as i64) as usize;
        let mut it = Chiaotzu {
            at,
            way: 1,
            flies: false,
            left: 0.0,
            cheer: 0.0,
            wanted: STILL,
            step: [0.0; 3],
        };
        let mut body = Body::new(Self::WAY[at], Self::FLIES);
        it.stands(&mut body, chance);
        (it, body)
    }

    fn stands<C: Chance>(&mut self, body: &mut Body, chance: &mut C) {
        (self.flies, self.left) = (false, how_long(Self::LASTS, chance));
        self.cheer = Self::CHEERS_FOR;
        body.position = Self::WAY[self.at];
    }

    fn next(&self) -> usize {
        (self.at as i64 + self.way) as usize
    }

    /// On to the next place; sometimes he turns back before an end.
    fn goes<C: Chance>(&mut self, body: &mut Body, chance: &mut C) {
        if self.at == 0 {
            self.way = 1;
        } else if self.at >= Self::WAY.len() - 1 {
            self.way = -1;
        } else if chance.below(4) == 0 {
            self.way = [-1, 1][chance.choose(2)];
        }
        let (here, there) = (Self::WAY[self.at], Self::WAY[self.next()]);
        body.position = here;
        let way: [f64; 3] = std::array::from_fn(|at| there[at] - here[at]);
        self.wanted = facing(way[0], way[2]);
        let long = length(&way);
        self.step = way.map(|part| Self::PACE * part / long);
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        self.left -= 1.0 / SECOND;
        if self.flies {
            body.position = std::array::from_fn(|at| body.position[at] + self.step[at]);
            let goal = Self::WAY[self.next()];
            if length(&std::array::from_fn::<f64, 3, _>(|at| {
                body.position[at] - goal[at]
            })) < 1.0
            {
                self.at = self.next();
                if self.left < 0.0 {
                    self.stands(body, chance);
                } else {
                    self.goes(body, chance);
                }
            }
        } else {
            self.wanted = body.sight(places);
            self.cheer -= 1.0 / SECOND;
            if self.left < 0.0 {
                (self.flies, self.left) = (true, how_long(Self::LASTS, chance));
                body.play(Self::FLIES);
                self.goes(body, chance);
            } else if self.cheer < 0.0 {
                self.cheer = Self::CHEERS_FOR;
                body.play(Self::CHEERS[chance.choose(Self::CHEERS.len())]);
            }
        }
        body.turn(self.wanted);
    }
}

/// How something Mr. Satan does begins, for how long, and how it goes on.
pub type Deed = (&'static str, Option<f64>, Option<&'static str>);

/// 0x298CD0, 0x298F70: Mr. Satan beside the ring of stage 7. He laughs, and
/// cowers while a fighter is near him.
#[derive(Clone, Debug, PartialEq)]
pub struct Satan {
    /// Which of `DEEDS`.
    pub does: usize,
    pub begins: bool,
    pub left: f64,
    /// Where he still runs to.
    pub flees: Vec<[f64; 3]>,
    pub safe: bool,
}

impl Satan {
    pub const PLACE: [f64; 3] = [-110.0, 12.0, -220.0];
    const NEAR: f64 = 100.0;
    const COWERS: &str = "msgmk3104";
    const RUNS: &str = "msgmk3107";
    const PACE: f64 = 0.5;
    pub const PLANE: &str = "_1scims21B";
    pub const HAVENS: [[f64; 3]; 2] = [[-300.0, 12.0, -200.0], [-500.0, 12.0, -105.0]];
    /// He laughs, boasts, or does the other.
    pub const DEEDS: [Deed; 3] = [
        ("msgmk3101a", Some(0.43), Some("msgmk3101l")),
        ("msgmk3102a", Some(0.566), Some("msgmk3102l")),
        ("msgmk3103", None, None),
    ];
    /// 0x48DEC0: how often he does each, of sixteen.
    pub const CHOICES: [usize; 3] = [12, 2, 2];
    const LASTS: (f64, f64) = (2.0, 2.0);

    pub fn new() -> (Self, Body) {
        let it = Satan {
            does: 0,
            begins: false,
            left: 0.0,
            flees: Vec::new(),
            safe: false,
        };
        (it, Body::new(Self::PLACE, "msgmk3101l"))
    }

    /// 0x25B030: once the plane beside him breaks, he runs away.
    pub fn broke(&mut self, body: &mut Body, name: &str) {
        if name == Self::PLANE && self.flees.is_empty() && !self.safe {
            self.flees = Self::HAVENS.to_vec();
            body.play(Self::RUNS);
        }
    }

    fn runs(&mut self, body: &mut Body) {
        let [x, y, z] = body.position;
        let goal = self.flees[0];
        let far = length(&[goal[0] - x, goal[2] - z]);
        if far > 1.5 {
            body.rotation = facing(goal[0] - x, goal[2] - z);
            body.position = [
                x + Self::PACE * (goal[0] - x) / far,
                y,
                z + Self::PACE * (goal[2] - z) / far,
            ];
            return;
        }
        self.flees.remove(0);
        if self.flees.is_empty() {
            // And laughs on there.
            (body.position, self.safe) = (goal, true);
            body.rotation = facing(-goal[0], -goal[2]);
            (self.does, self.begins) = (0, true);
            self.left = Self::DEEDS[0].1.unwrap_or_default();
            body.play(Self::DEEDS[0].0);
        }
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        if !self.flees.is_empty() {
            self.runs(body);
            return;
        }
        let near = body.near(places, Self::NEAR);
        if body.motion == Self::COWERS {
            if !near {
                self.next(body, places, chance);
            }
            return;
        }
        self.left -= 1.0 / SECOND;
        if self.begins {
            if self.left < 0.0 {
                (self.begins, self.left) = (false, how_long(Self::LASTS, chance));
                if let Some(then) = Self::DEEDS[self.does].2 {
                    body.play(then);
                }
            }
        } else if self.left < 0.0 {
            self.next(body, places, chance);
        } else if near {
            body.play(Self::COWERS);
        }
    }

    /// He goes on with the same without beginning it again.
    fn next<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        let before = (body.motion != Self::COWERS).then_some(self.does);
        let mut draw = chance.choose(16);
        self.does = Self::CHOICES
            .iter()
            .position(|&count| {
                let this = draw < count;
                draw = draw.saturating_sub(count);
                this
            })
            .unwrap_or(0);
        let (begins, lasts, _then) = Self::DEEDS[self.does];
        if Some(self.does) != before {
            body.play(begins);
        }
        self.begins = lasts.is_some();
        self.left = match lasts {
            Some(lasts) => lasts,
            None => how_long(Self::LASTS, chance),
        };
        if !self.safe {
            body.rotation = body.sight(places);
        }
    }
}

/// How much less of what fades is seen, in a frame.
const FADES: f64 = 0.05;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Flight {
    Away,
    Jumps,
    Poses,
    Starts,
    Flies,
}

/// 0x28FDB0, 0x290150: Suppaman, who comes out when the telephone box of
/// stage 2 breaks, and flies away on his skateboard.
#[derive(Clone, Debug, PartialEq)]
pub struct Suppaman {
    pub state: Flight,
    pub left: f64,
    pub rises: f64,
}

impl Suppaman {
    pub const PLACE: [f64; 3] = [-167.3, 49.7, -124.5];
    pub const BOX: &str = "_1telboxB";
    const POSES: &str = "msgmk2700";
    const STARTS: &str = "msgmk2701a";
    const FLIES: &str = "msgmk2701l";

    pub fn new() -> (Self, Body) {
        let mut body = Body::new(Self::PLACE, Self::POSES);
        body.shown = 0.0;
        let it = Suppaman {
            state: Flight::Away,
            left: 0.0,
            rises: 0.0,
        };
        (it, body)
    }

    /// 0x290780
    pub fn broke(&mut self, body: &mut Body, name: &str) {
        if name == Self::BOX {
            (self.state, self.rises, body.shown) = (Flight::Jumps, 2.0, 1.0);
            body.position = Self::PLACE;
            body.play(Self::POSES);
        }
    }

    pub fn step(&mut self, body: &mut Body) {
        body.tick();
        self.left -= 1.0 / SECOND;
        match self.state {
            Flight::Jumps => {
                self.rises -= PULL;
                let mut y = body.position[1] + self.rises;
                if y < Self::PLACE[1] {
                    (self.state, self.left, y) = (Flight::Poses, 1.0, Self::PLACE[1]);
                }
                body.position[1] = y;
            }
            Flight::Poses => {
                if self.left < 0.0 {
                    (self.state, self.left) = (Flight::Starts, 0.75);
                    body.play(Self::STARTS);
                }
            }
            Flight::Starts => {
                body.position[2] += 0.5;
                if self.left < 0.0 {
                    (self.state, self.left) = (Flight::Flies, 3.2);
                    body.play(Self::FLIES);
                }
            }
            Flight::Flies => {
                body.position[2] += 0.75;
                if self.left < 2.0 {
                    body.shown = (body.shown - FADES).max(0.0);
                }
                if self.left < 0.0 {
                    self.state = Flight::Away;
                }
            }
            Flight::Away => {}
        }
    }
}

/// 0x2A5AE0, 0x2A5D40: Oolong drives the taxi of stage 2. When a car there
/// breaks for the first time, he gets up and runs away.
#[derive(Clone, Debug, PartialEq)]
pub struct Oolong {
    /// Which of `DOES` he does, if anything.
    pub part: Option<usize>,
    pub done: bool,
    pub left: f64,
    step: [f64; 2],
}

impl Oolong {
    pub const PLACE: [f64; 3] = [321.512, 50.0, -330.929];
    const PACE: f64 = 0.5;
    const CARS: [&str; 5] = ["_1fiatto", "_1taxi", "_1wagon", "_1AFskycar", "_1wg"];
    /// Each motion, and for how many seconds, and how many more at most.
    pub const DOES: [(&str, f64, f64); 5] = [
        ("msgmk3502", 0.75, 0.0),
        ("msgmk3503", 1.0, 1.0),
        ("msgmk3504", 1.0, 1.0),
        ("msgmk3505", 0.65, 0.0),
        ("msgmk3507", 6.0, 0.0),
    ];

    pub fn new() -> (Self, Body) {
        let mut body = Body::new(Self::PLACE, "msgmk3500");
        body.shown = 0.0;
        let it = Oolong {
            part: None,
            done: false,
            left: 0.0,
            step: [0.0; 2],
        };
        (it, body)
    }

    /// 0x2A64A0
    pub fn broke<C: Chance>(&mut self, body: &mut Body, name: &str, chance: &mut C) {
        if Self::CARS.iter().any(|car| name.starts_with(car)) && !self.done {
            (self.done, body.shown) = (true, 1.0);
            self.does(body, 0, chance);
        }
    }

    fn does<C: Chance>(&mut self, body: &mut Body, part: usize, chance: &mut C) {
        self.part = Some(part);
        let (motion, least, more) = Self::DOES[part];
        self.left = least + more * chance.random();
        body.play(motion);
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        let Some(part) = self.part else {
            return;
        };
        self.left -= 1.0 / SECOND;
        let last = Self::DOES.len() - 1;
        if part < last {
            if self.left < 0.0 {
                self.does(body, part + 1, chance);
                if part + 1 == last {
                    self.runs(body, places);
                }
            }
            return;
        }
        body.position[0] += self.step[0];
        body.position[2] += self.step[1];
        if self.left < 4.0 {
            body.shown = (body.shown - FADES).max(0.0);
        }
        if self.left < 0.0 {
            self.part = None;
        }
    }

    /// Away from the fighters.
    fn runs(&mut self, body: &mut Body, places: &[[f64; 3]]) {
        let x = (places[0][0] + places[1][0]) / 2.0;
        let z = (places[0][2] + places[1][2]) / 2.0;
        let way = [Self::PLACE[0] - x, Self::PLACE[2] - z];
        body.rotation = facing(way[0], way[1]);
        let long = match length(&way) {
            0.0 => 1.0,
            long => long,
        };
        self.step = way.map(|part| Self::PACE * part / long);
    }
}

/// A 4×4 matrix, in rows.
pub type Matrix = [[f64; 4]; 4];

pub const EYE: Matrix = [
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
];

/// Multiplied in plain order, to within a little of what numpy gives.
fn times(a: &Matrix, b: &Matrix) -> Matrix {
    std::array::from_fn(|row| {
        std::array::from_fn(|column| (0..4).fold(0.0, |sum, at| sum + a[row][at] * b[at][column]))
    })
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Hopping {
    Sits,
    Hops,
    Leaves,
    Runs,
}

/// 0x2AB230, 0x2AB4D0: Bubbles, the monkey on the small planet of stage 12.
/// He hops as soon as the fighters are in the air, and runs around the planet
/// from who comes near.
#[derive(Clone, Debug, PartialEq)]
pub struct Bubbles {
    pub state: Hopping,
    pub time: f64,
    pub left: f64,
    /// How far around the planet he is.
    pub angle: f64,
    pub way: i64,
    pub wary: bool,
    /// How far the planet is from where the file puts it, and what carries
    /// him.
    pub ball: Matrix,
    pub within: Matrix,
}

impl Bubbles {
    /// Of the planet.
    const DEEP: f64 = 150.0;
    pub const TOP: f64 = 150.0;
    const HOPS: &str = "msgmk4100";
    const LEAVES: &str = "msgmk4101";
    const RUNS: &str = "msgmk4102";
    const BEAT: f64 = 1.07;
    const WAITS: f64 = 0.23;
    const LIFTS: f64 = 7.0;
    /// Squares of how far.
    const AWAY: f64 = 1000.0;
    const CLOSE: f64 = 512.0;
    const SLOW: f64 = 0.1 * std::f64::consts::PI / 180.0;
    const FAST: f64 = 0.3 * std::f64::consts::PI / 180.0;

    pub fn new() -> (Self, Body) {
        let mut it = Bubbles {
            state: Hopping::Sits,
            time: 0.0,
            left: 0.0,
            angle: 0.0,
            way: 1,
            wary: false,
            ball: EYE,
            within: EYE,
        };
        it.carry(EYE);
        (it, Body::new([0.0, Self::TOP, 0.0], Self::HOPS))
    }

    /// The planet turns him about its middle.
    pub fn carry(&mut self, ball: Matrix) {
        self.ball = ball;
        let (sine, cosine) = self.angle.sin_cos();
        let mut middle = EYE;
        middle[1][3] = -Self::DEEP;
        let mut turn = EYE;
        (turn[0][0], turn[0][1], turn[1][0], turn[1][1]) = (cosine, -sine, sine, cosine);
        let mut back = EYE;
        back[1][3] = Self::DEEP;
        self.within = times(&times(&times(&ball, &middle), &turn), &back);
    }

    /// Where he is in the world.
    pub fn place(&self, body: &Body) -> [f64; 3] {
        let [x, y, z] = body.position;
        std::array::from_fn(|row| {
            let line = self.within[row];
            line[0] * x + line[1] * y + line[2] * z + line[3]
        })
    }

    pub fn step<C: Chance>(&mut self, body: &mut Body, places: &[[f64; 3]], chance: &mut C) {
        body.tick();
        let here = self.place(body);
        let near = places
            .iter()
            .map(|one| (0..3).fold(0.0, |sum, at| sum + (one[at] - here[at]).powi(2)))
            .fold(f64::INFINITY, f64::min);
        self.left -= 1.0 / SECOND;
        match self.state {
            Hopping::Sits => {
                let high = (places[0][1] + places[1][1]) / 2.0;
                if (high - Self::TOP).abs() > 0.1 {
                    (self.state, self.time, self.wary) = (Hopping::Hops, 0.0, false);
                    body.play(Self::HOPS);
                }
            }
            Hopping::Hops => self.hops(body, near, places, here, chance),
            Hopping::Leaves | Hopping::Runs => {
                let leaves = self.state == Hopping::Leaves;
                self.angle += self.way as f64 * if leaves { Self::SLOW } else { Self::FAST };
                if leaves && near < Self::CLOSE {
                    (self.state, self.left) = (Hopping::Runs, 1.0);
                    body.play(Self::RUNS);
                } else if near > Self::AWAY && self.left < 0.0 {
                    self.state = Hopping::Sits;
                }
            }
        }
        self.carry(self.ball);
    }

    fn hops<C: Chance>(
        &mut self,
        body: &mut Body,
        near: f64,
        places: &[[f64; 3]],
        here: [f64; 3],
        chance: &mut C,
    ) {
        self.time += 1.0 / SECOND;
        if self.time > Self::BEAT {
            self.time = 0.0;
        }
        let late = (self.time - Self::WAITS) / (Self::BEAT - Self::WAITS);
        body.position = [
            0.0,
            Self::TOP + Self::LIFTS * (std::f64::consts::PI * late.max(0.0)).sin(),
            0.0,
        ];
        // He sees the fighters from where the planet has turned him to.
        let way: [f64; 3] =
            std::array::from_fn(|at| (places[0][at] + places[1][at]) / 2.0 - here[at]);
        let seen =
            |column: usize| (0..3).fold(0.0, |sum, row| sum + self.within[row][column] * way[row]);
        body.rotation = facing(seen(0), seen(2));
        self.wary = self.wary || near < Self::AWAY;
        if self.wary && self.time < Self::WAITS {
            (self.state, self.left) = (Hopping::Leaves, 1.0);
            body.position = [0.0, Self::TOP, 0.0];
            self.way = [-1, 1][chance.choose(2)];
            body.rotation = facing(-self.way as f64, 0.0);
            body.play(Self::LEAVES);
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
        fn choose(&mut self, count: usize) -> usize {
            ((count as f64) * self.0) as usize
        }
    }

    #[test]
    fn upa_jumps_when_somebody_comes_near() {
        let (mut upa, mut body) = Upa::new(&mut Same(0.5));
        let here = body.position;
        upa.step(&mut body, &[here; 2], &mut Same(0.5));
        assert_eq!(upa.state, Upas::Jumps);
        for _ in 0..20 {
            upa.step(&mut body, &[[300.0, 0.0, 0.0]; 2], &mut Same(0.5));
        }
        assert_eq!(
            (upa.state, body.motion, upa.pace),
            (Upas::Runs, "msgmk1001", -0.02)
        );
    }

    #[test]
    fn the_namekian_walks_to_the_next_place() {
        let (mut one, mut body) = Namekian::new();
        one.does(&mut body, Namekian::WALKS, Some(10.0), &mut Same(0.5));
        for _ in 0..351 {
            one.step(&mut body, &[[300.0, 0.0, 0.0]; 2], &mut Same(0.5));
        }
        assert_eq!(one.at, 1);
    }

    #[test]
    fn chiaotzu_flies_on_after_watching() {
        let (mut one, mut body) = Chiaotzu::new(&mut Same(0.5));
        assert_eq!(one.at, 10);
        for _ in 0..451 {
            one.step(&mut body, &[[0.0; 3]; 2], &mut Same(0.5));
        }
        assert!(one.flies);
    }

    #[test]
    fn satan_runs_once_the_plane_breaks() {
        let (mut one, mut body) = Satan::new();
        one.broke(&mut body, "_1scims10B");
        assert!(one.flees.is_empty());
        one.broke(&mut body, Satan::PLANE);
        for _ in 0..2000 {
            one.step(&mut body, &[[0.0; 3]; 2], &mut Same(0.5));
        }
        assert_eq!((body.position, one.safe), (Satan::HAVENS[1], true));
    }

    #[test]
    fn suppaman_comes_out_of_the_box_and_flies_off() {
        let (mut one, mut body) = Suppaman::new();
        one.broke(&mut body, Suppaman::BOX);
        for _ in 0..400 {
            one.step(&mut body);
        }
        assert_eq!((one.state, body.shown), (Flight::Away, 0.0));
        assert!(body.position[2] > Suppaman::PLACE[2] + 150.0);
    }

    #[test]
    fn oolong_runs_once_a_car_breaks() {
        let (mut one, mut body) = Oolong::new();
        one.broke(&mut body, "_1taxi01B", &mut Same(0.0));
        for _ in 0..400 {
            one.step(&mut body, &[[0.0; 3]; 2], &mut Same(0.0));
        }
        assert_eq!(body.motion, "msgmk3507");
        assert!(body.position[0] > Oolong::PLACE[0]);
    }

    #[test]
    fn bubbles_hops_then_runs_around_his_planet() {
        let (mut one, mut body) = Bubbles::new();
        let fighters = [[-15.0, 152.0, 0.0], [15.0, 152.0, 0.0]];
        for _ in 0..600 {
            one.carry(EYE);
            one.step(&mut body, &fighters, &mut Same(0.5));
        }
        assert_ne!(one.state, Hopping::Sits);
        assert!(one.angle.abs() > 0.1);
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
