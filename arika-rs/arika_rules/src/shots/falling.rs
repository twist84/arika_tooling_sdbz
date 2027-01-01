//! Shots with a weight, those that stand somewhere, and a house.
use std::f64::consts::PI;

use super::{
    aimed, made, meets, scaled, steps, sum, Core, Fired, Flare, Flight, Made, More, Piece, Record,
    Rises, Shown, Start, State, Tell, Who, THROWN,
};
use crate::space::{add, Point};

const ON_THE_GROUND: &str = "Ground";

pub(super) fn of<W: Who>(kind: &str, core: &mut Core<W>, more: &More) -> Made<W> {
    match kind {
        "c_falling" => made("c_falling", Falls::by(0.0)),
        "c_lob" => {
            core.rises = Rises::Never;
            let parts = Parting {
                side: more.side,
                record: more.falls?,
                burns: more.burns?,
                gone: 0,
                time: 0,
            };
            let falls = Falls::by(-0.04);
            made("c_lob", Lob { falls, parts })
        }
        "c_scatters" => {
            core.rises = Rises::Never;
            let pitch = 122.0_f64.to_radians();
            (core.pitch, core.tilt, core.aims) = (pitch, pitch, false);
            core.yaw = more.yaw.unwrap_or(core.yaw);
            made(
                "c_scatters",
                Scatters {
                    falls: Falls::by(-0.5),
                    burns: more.burns?,
                    index: more.index? as usize,
                },
            )
        }
        "c_bomb" => {
            core.rises = Rises::Never;
            made("c_bomb", Bomb::new(more.burst?))
        }
        "c_strewn" => {
            core.rises = Rises::Never;
            let pitch = (-50.0_f64).to_radians();
            (core.pitch, core.tilt, core.aims) = (pitch, pitch, false);
            let aside = *[-50.0_f64, -25.0, 0.0, 25.0, 50.0].get(more.index? as usize)?;
            core.yaw += aside.to_radians();
            core.turned = aside.to_radians();
            made(
                "c_strewn",
                Strewn {
                    falls: Falls::by(-0.08),
                    burst: more.burst?,
                    phase: 0,
                    time: 0,
                },
            )
        }
        "c_pillar" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made(
                "c_pillar",
                Pillar {
                    tall: 1.3,
                    more: 0.027,
                    top: false,
                },
            )
        }
        "c_fire" => {
            (core.stays, core.rises) = (true, Rises::Never);
            let scale = more.scale.unwrap_or(1.0);
            core.size = [scale; 3];
            made(
                "c_fire",
                Fire {
                    far: more.far,
                    tall: 10.0 * scale,
                    step: -1,
                },
            )
        }
        "c_house" => {
            (core.fade, core.solid) = (0.05, false);
            (core.life, core.shown) = (600.0, 0.0);
            core.faced = Some(core.yaw);
            made(
                "c_house",
                House {
                    lit: true,
                    grown: 0.0,
                    stands: false,
                },
            )
        }
        "c_left_behind" => made("c_left_behind", LeftBehind),
        _ => None,
    }
}

/// With a weight: it only goes on, and falls.
struct Falls {
    pull: f64,
    way: Point,
    brake: Point,
}

impl Falls {
    fn by(pull: f64) -> Self {
        Self {
            pull,
            way: [0.0; 3],
            brake: [0.0; 3],
        }
    }

    fn begin<W: Who>(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.way = scaled(core.ahead(), core.data.speed);
        self.brake = [0.0; 3];
    }

    fn goes<W: Who>(&mut self, core: &mut Core<W>) {
        if core.age > 1 {
            core.from = core.place;
        }
        core.place = add(core.place, self.way, core.slower);
        self.way = sum(self.way, self.brake);
        for (way, brake) in self.way.iter_mut().zip(&mut self.brake) {
            if *way * *brake > 0.0 {
                (*way, *brake) = (0.0, 0.0);
            }
        }
        self.way[1] += self.pull;
        if core.life <= 0.0 {
            core.ends(State::Fades);
        }
    }
}

impl<W: Who> Flight<W> for Falls {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        self.begin(core, place);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.goes(core);
    }
}

/// How a ball comes apart.
struct Parting {
    /// To the other side.
    side: bool,
    record: Record,
    burns: Record,
    gone: usize,
    time: i64,
}

/// 0x3BD7B0: a ball that comes apart in the air.
struct Lob {
    falls: Falls,
    parts: Parting,
}

impl<W: Who> Flight<W> for Lob {
    fn fired(&self, core: &Core<W>) -> Fired {
        Fired {
            turned: core.yaw,
            ..Fired::of(core)
        }
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        self.falls.begin(core, place);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.falls.goes(core);
    }

    /// 0x3BDBE0
    fn step(&mut self, core: &mut Core<W>) {
        const PARTS: usize = 5;
        if core.state != State::Fades {
            steps(self, core);
            if core.state == State::Fades {
                core.owner.sound_far(32, true);
            }
            return;
        }
        let parts = &mut self.parts;
        (core.age, core.shown) = (core.age + 1, 0.0);
        parts.time -= 1;
        if parts.time > 0 {
            return;
        }
        parts.time = 5;
        // To which side each of them goes (0x4AE6F0).
        let way = (-35.0 * parts.gone as f64).to_radians();
        let yaw = core.yaw + way * if parts.side { -1.0 } else { 1.0 };
        let start = Start {
            level: parts.gone + 2,
            look: core.start.look.clone(),
            spin: [0.0, 0.0, 20.0],
            ..Start::default()
        };
        let more = More {
            burns: Some(parts.burns),
            index: Some(parts.gone as i64),
            yaw: Some(yaw),
            ..More::default()
        };
        core.leave("c_scatters", Some(parts.record), start, more);
        parts.gone += 1;
        if parts.gone == PARTS {
            core.state = State::Gone;
        }
    }
}

/// 0x3BE090: falls, and burns where it lands.
struct Scatters {
    falls: Falls,
    burns: Record,
    index: usize,
}

impl<W: Who> Flight<W> for Scatters {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        self.falls.begin(core, place);
        self.falls.way[1] = 0.0;
        self.falls.brake = scaled(self.falls.way, -0.04);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.falls.goes(core);
        (core.pitch, core.yaw) = aimed(self.falls.way);
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        if stage || body {
            core.state = State::Ends; // 0x3BE380
            core.place[1] -= 4.0;
            let start = Start {
                spin: [0.0, 40.0, 0.0],
                ..core.same_look(self.index + 7)
            };
            core.leave("c_pillar", Some(self.burns), start, More::default());
        }
    }
}

/// 0x3A7DB0: fire that rises from the ground.
struct Pillar {
    tall: f64,
    more: f64,
    top: bool,
}

impl<W: Who> Flight<W> for Pillar {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.size = [2.75, 1.3, 2.75];
    }

    fn busy(&self, core: &Core<W>) -> bool {
        core.state != State::Gone && core.life > 45.0
    }

    /// 0x3A82F0
    fn fly(&mut self, core: &mut Core<W>) {
        if core.life > 90.0 {
            self.tall += self.more;
            self.more -= 0.0005;
        } else if core.life <= 10.0 {
            self.tall -= 0.09;
        }
        core.size = [2.75, self.tall.max(0.0), 2.75];
        self.top = !self.top;
        core.from = core.place;
        if core.life <= 0.0 {
            core.state = State::Ends;
        }
    }

    /// 0x3A80E0: every other frame it is higher up.
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let up = if self.top && core.life > 15.0 {
            11.5 * self.tall
        } else {
            7.0
        };
        let middle = sum(core.place, [0.0, up, 0.0]);
        vec![(middle, middle)]
    }
}

/// 0x3D70E0, 0x3D79C0, 0x3DF580: fire on the spot, at three heights.
struct Fire {
    /// Ahead on the ground.
    far: f64,
    tall: f64,
    step: i64,
}

impl<W: Who> Flight<W> for Fire {
    fn start(&mut self, core: &mut Core<W>, _place: Point) {
        let (owner, angle) = (&core.owner, core.owner.angle());
        let [x, y, z] = owner.position();
        let place = [
            x + self.far * angle.sin(),
            y - owner.height(),
            z + self.far * angle.cos(),
        ];
        core.starts(place);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        (core.from, self.step) = (core.place, (self.step + 1) % 3);
        if core.age > 25 {
            self.tall -= 1.0;
        }
        if core.age == 35 {
            core.solid = false; // 0x3D1020
        }
        if core.life <= 0.0 {
            core.state = State::Fades;
        }
    }

    /// 0x3DF620
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let up = 15.0 + self.tall * self.step.max(0) as f64;
        let middle = sum(core.place, [0.0, up, 0.0]);
        vec![(middle, middle)]
    }
}

/// What a bomb does.
#[derive(Clone, Copy, PartialEq)]
enum Does {
    Flies,
    Met,
    Sticks,
    Falls,
    Drops,
}

/// 0x3D3B10: sticks to whom it meets, and waits for a word.
struct Bomb {
    falls: Falls,
    burst: Record,
    told: bool,
    does: Does,
    left: i64,
    time: i64,
    /// When it is heard again.
    next: i64,
}

impl Bomb {
    /// From here on it beats faster.
    const HURRIES: i64 = 180;

    fn new(burst: Record) -> Self {
        Self {
            falls: Falls::by(-0.08),
            burst,
            told: false,
            does: Does::Flies,
            left: 600,
            time: 0,
            next: 60,
        }
    }

    /// 0x3D3F80
    fn bursts<W: Who>(&self, core: &mut Core<W>, late: i64) {
        core.ends(State::Gone);
        let more = More {
            waits: Some(late),
            ..More::default()
        };
        let start = core.same_look(core.level + 1);
        core.leave("c_blown", Some(self.burst), start, more);
        core.owner.sound_far(33, false);
    }

    fn sticks<W: Who>(&mut self, core: &mut Core<W>) {
        let one = core.target.clone();
        if self.does == Does::Met {
            const GUARDS: [i64; 2] = [43, 44];
            if GUARDS.contains(&one.state()) {
                self.comes_off(core);
                return;
            }
            self.does = Does::Sticks;
            one.sound_far(60, false);
        }
        core.place = core.owner.reach(&one, "Chest", [0.0, -1.5, 0.0]);
        core.from = core.place;
        self.time += 1;
        if self.next < self.time {
            self.next += if self.left > Self::HURRIES { 60 } else { 15 };
            one.sound_far(61, false);
        }
        if core.lost() {
            self.does = Does::Falls;
            return;
        }
        self.left -= 1;
        if self.told || self.left <= 0 {
            self.bursts(core, 0);
        }
    }

    /// 0x3D4F04: off somebody who guards, or when its owner is hit.
    fn comes_off<W: Who>(&mut self, core: &mut Core<W>) {
        (self.does, core.life) = (Does::Drops, 12.0);
        core.yaw = core.target.angle() + PI;
        core.pitch = (-60.0_f64).to_radians();
        self.falls.way = scaled(core.ahead(), 0.8);
        self.drops(core);
    }

    fn drops<W: Who>(&mut self, core: &mut Core<W>) {
        self.falls.goes(core);
        core.life -= 1.0;
    }
}

impl<W: Who> Flight<W> for Bomb {
    fn fired(&self, core: &Core<W>) -> Fired {
        Fired {
            tilt: 0.0,
            ..Fired::of(core)
        }
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        self.falls.begin(core, place);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.falls.goes(core);
    }

    /// 0x3D4B90
    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        if body {
            (core.state, self.does) = (State::Flies, Does::Met);
        } else {
            self.bursts(core, if stage { 10 } else { 0 });
        }
    }

    /// 0x3D8820, 0x3D4BE0
    fn step(&mut self, core: &mut Core<W>) {
        if core.state != State::Flies {
            steps(self, core);
            return;
        }
        match self.does {
            Does::Flies if self.told => self.bursts(core, 0),
            Does::Flies => steps(self, core),
            Does::Falls => self.comes_off(core),
            Does::Drops => self.drops(core),
            Does::Met | Does::Sticks => self.sticks(core),
        }
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::Told(told) = what {
            self.told = told;
        }
        matches!(what, Tell::Told(_))
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        let phase = match self.does {
            Does::Flies => "flies",
            Does::Met => "met",
            Does::Sticks => "sticks",
            Does::Falls => "falls",
            Does::Drops => "drops",
        };
        match name {
            "m_phase" => Some(Shown::Name(phase)),
            "m_time" => Some(Shown::Whole(self.time)),
            "m_left" => Some(Shown::Whole(self.left)),
            _ => None,
        }
    }
}

/// 0x3D47A0, 0x3D5D10: a mine that falls, lies, blinks and goes off.
struct Strewn {
    falls: Falls,
    burst: Record,
    /// It falls, lies, and blinks.
    phase: i64,
    time: i64,
}

impl Strewn {
    /// 0x3D8280
    fn goes_off<W: Who>(&self, core: &mut Core<W>) {
        core.ends(State::Ends);
        let start = core.same_look(core.began + 1);
        core.leave("c_tall_burst", Some(self.burst), start, More::default());
    }
}

impl<W: Who> Flight<W> for Strewn {
    fn fired(&self, core: &Core<W>) -> Fired {
        Fired {
            tilt: 0.0, // it turns itself
            turned: 0.0,
            ..Fired::of(core)
        }
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        self.falls.begin(core, place);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        const SEEN_ONLY: i64 = 999;
        if self.phase == 0 {
            self.falls.goes(core);
            let floor = core.owner.floor_below(core.place);
            if let Some(floor) = floor.filter(|floor| core.place[1] - floor <= 4.0) {
                (self.phase, core.life) = (1, 240.0);
                core.place[1] = floor + 1.0;
                core.deaf = SEEN_ONLY;
                core.owner.sound_far(41, false);
            } else if core.state == State::Fades {
                self.goes_off(core);
            }
            return;
        }
        (core.from, core.deaf) = (core.place, SEEN_ONLY);
        if self.phase == 1 {
            if core.life <= 0.0 {
                self.phase = 2;
            }
        } else {
            self.time += 1;
            if self.time >= 40 {
                self.goes_off(core);
            }
        }
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        self.goes_off(core);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_phase" => Some(Shown::Whole(self.phase)),
            "m_time" => Some(Shown::Whole(self.time)),
            _ => None,
        }
    }
}

/// 0x3D8B40, 0x3D9220: comes down around the other one, who cannot leave.
struct House {
    /// Its light goes on.
    lit: bool,
    grown: f64,
    stands: bool,
}

impl House {
    const LIGHT: &'static str = "eff/e26/e26388";
}

impl<W: Who> Flight<W> for House {
    fn start(&mut self, core: &mut Core<W>, _place: Point) {
        core.starts(
            core.owner
                .reach(&core.target, ON_THE_GROUND, [0.0, 0.0, 0.0]),
        );
        core.from = core.place;
        core.flares.push(Flare {
            name: Self::LIGHT.to_owned(), // 0x3D8F60: and then the next
            lies: None,
            group: 0,
            then: Some(1),
        });
        core.owner.sound_far(0, true);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        const SIZE: f64 = 1.5;
        const GROWS: i64 = 35;
        const LOST: [i64; 2] = [THROWN - 1, THROWN];
        if LOST.contains(&core.owner.state()) || core.life <= 0.0 {
            core.state = State::Fades;
            (self.stands, self.lit) = (false, false);
            core.flare(Self::LIGHT, 2, false);
            return;
        }
        let age = core.age as f64;
        self.grown = (age / GROWS as f64).min(1.0);
        self.stands = core.age >= GROWS;
        core.shown = (age / 45.0).min(1.0);
        let turns: f64 = if core.age < 40 { 5.0 } else { 2.5 };
        core.yaw += turns.to_radians();
        core.size = [SIZE * self.grown, SIZE, SIZE * self.grown];
    }

    fn pieces(&self, _core: &Core<W>) -> Vec<Piece> {
        Vec::new()
    }

    fn shown(&self, core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_lit" => Some(Shown::Is(self.lit)),
            "m_stands" => Some(Shown::Is(self.stands)),
            "m_grown" => Some(Shown::Part(self.grown)),
            "m_faced" => core.faced.map(Shown::Part),
            _ => None,
        }
    }
}

/// 0x3C7C70: only an effect, where somebody was.
struct LeftBehind;

impl<W: Who> Flight<W> for LeftBehind {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
        core.flare("eff/e04/e04315", 0, false);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        if core.age >= 30 {
            core.state = State::Gone;
        }
    }
}
