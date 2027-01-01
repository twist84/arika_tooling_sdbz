//! Shots that burst where they end, and what they leave there.
use std::f64::consts::FRAC_PI_2;

use super::flying::beside;
use super::{
    made, meets, Core, Flight, Made, More, Piece, Record, Rises, Shown, Start, State, Tell, Who,
};
use crate::space::Point;

pub(super) fn of<W: Who>(kind: &str, core: &mut Core<W>, more: &More) -> Made<W> {
    let (time, heavy) = (0, more.heavy);
    match kind {
        "c_late" => made("c_late", Late { waits: 10, time }),
        "c_splash" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_splash", Late { waits: 5, time })
        }
        "c_print" => {
            (core.stays, core.rises) = (true, Rises::Never);
            let late = Late { waits: 11, time };
            made("c_print", Print { late })
        }
        "c_big_burst" => {
            (core.stays, core.rises) = (true, Rises::Never);
            let late = Late { waits: 10, time };
            made("c_big_burst", BigBurst { late })
        }
        "c_bursts" => {
            let burst = more.burst?;
            made("c_bursts", Bursts { burst, time })
        }
        "c_big_bang" => {
            let burst = more.burst?;
            made("c_big_bang", GoesOff::BigBang { burst })
        }
        "c_shell" => {
            let burst = more.burst?;
            made("c_shell", GoesOff::Shell { burst })
        }
        "c_loaded" => {
            core.yaw += beside(more.aside);
            let (burst, power) = (more.burst?, more.power);
            #[rustfmt::skip]
            return made("c_loaded", GoesOff::Loaded { burst, power, heavy });
        }
        "c_charged" => {
            let (burst, told) = (more.burst?, false);
            let power = (more.power / 105.0).trunc();
            #[rustfmt::skip]
            return made("c_charged", Charged { burst, power, told });
        }
        "c_set_off" => {
            core.rises = Rises::Never;
            let most = core.data.looks + more.power / 2.0;
            core.data.radius *= most;
            core.data.wide *= most;
            core.data.stage *= most;
            core.size = [0.0; 3];
            made("c_set_off", SetOff { most })
        }
        "c_sphere" => {
            (core.stays, core.rises, core.solid) = (true, Rises::Never, false);
            let part = if heavy { 0.5 } else { 0.35 };
            let most = part * core.data.looks + 0.4 * more.power / 100.0;
            made("c_sphere", Sphere { most })
        }
        "c_tall_burst" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_tall_burst", TallBurst)
        }
        "c_lump" => {
            let (burst, power) = (more.burst?, more.power);
            let lump = Lump { burst, power };
            core.size = lump.swells(0);
            made("c_lump", lump)
        }
        _ => None,
    }
}

/// 0x3DEAF0: what bursts where another ended; it hurts a little later.
struct Late {
    waits: i64,
    time: i64,
}

impl Late {
    fn goes<W: Who>(&mut self, core: &mut Core<W>) {
        self.time += 1; // 0x3DEA30
        if self.time == self.waits {
            core.solid = true;
        }
        core.fly(core.data.speed, (core.data.turns, core.data.turns));
    }
}

impl<W: Who> Flight<W> for Late {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.goes(core);
    }
}

/// 0x3DB220: where somebody ran; it bursts a little later.
struct Print {
    late: Late,
}

impl<W: Who> Flight<W> for Print {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
    }

    /// 0x3DAF00
    fn fly(&mut self, core: &mut Core<W>) {
        self.late.goes(core);
        if self.late.time == self.late.waits {
            core.owner.sound_far(33, false);
            core.flare("eff/e26/e26290", 0, false);
        }
    }
}

/// 0x3A9210, 0x3A93E0: the burst of the Big Bang Attack, which grows.
struct BigBurst {
    late: Late,
}

impl<W: Who> Flight<W> for BigBurst {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        (core.solid, core.size) = (false, [0.0; 3]);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.late.goes(core);
        let grown = (self.late.time as f64 / self.late.waits as f64).min(1.0);
        core.size = [core.data.looks * grown; 3];
    }
}

/// 0x3DE390: waits in the air, flies, and bursts wherever it ends.
struct Bursts {
    burst: Record,
    time: i64,
}

impl Bursts {
    const WAITS: i64 = 12;

    /// 0x3DE6F0
    fn end<W: Who>(&self, core: &mut Core<W>) {
        core.state = State::Ends;
        let start = Start {
            level: 2,
            pitch: Some(0.0),
            ..Start::default()
        };
        core.leave("c_late", Some(self.burst), start, More::default());
        core.owner.sound_far(40, false);
    }
}

impl<W: Who> Flight<W> for Bursts {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
    }

    /// 0x3DED90
    fn fly(&mut self, core: &mut Core<W>) {
        if self.time < Self::WAITS {
            if core.lost() {
                core.state = State::Gone;
                return;
            }
            self.time += 1;
            if self.time == Self::WAITS {
                core.solid = true;
                core.owner.sound_far(40, false);
            }
        }
        let slower = core.slower;
        if self.time < Self::WAITS {
            core.slower = 0.0;
        }
        core.fly(self.pace(core), self.turns(core));
        core.slower = slower;
        core.size = [core.data.looks * self.time as f64 / Self::WAITS as f64; 3];
        if core.state == State::Fades {
            self.end(core);
        }
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        self.end(core);
    }
}

/// Goes off wherever it ends.
enum GoesOff {
    /// 0x3C0AD0
    BigBang { burst: Record },
    /// 0x3D4230, 0x3D8460
    Shell { burst: Record },
    /// 0x3C82E0, 0x3C86F0: down, or up a little.
    Loaded {
        burst: Record,
        power: f64,
        heavy: bool,
    },
}

impl GoesOff {
    fn end<W: Who>(&self, core: &mut Core<W>) {
        core.state = State::Ends;
        match *self {
            Self::BigBang { burst } => {
                let start = core.same_look(core.level + 1); // 0x3C0C60
                core.leave("c_big_burst", Some(burst), start, More::default());
                core.owner.sound_far(40, false);
            }
            Self::Shell { burst } => {
                core.solid = false;
                let (start, waits) = (core.same_look(core.began + 1), Some(10));
                let more = More {
                    waits,
                    ..More::default()
                };
                core.leave("c_shell_burst", Some(burst), start, more);
                core.owner.sound_far(33, false);
            }
            Self::Loaded {
                burst,
                power,
                heavy,
            } => {
                core.solid = false;
                let more = More {
                    power,
                    heavy,
                    ..More::default()
                };
                let start = core.same_look(core.began);
                core.leave("c_sphere", Some(burst), start, more);
            }
        }
    }
}

impl<W: Who> Flight<W> for GoesOff {
    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
        if core.state == State::Fades {
            self.end(core);
        }
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        self.end(core);
    }
}

/// 0x3BB180: goes off wherever it ends, or when it is told to.
struct Charged {
    burst: Record,
    power: f64,
    told: bool,
}

impl Charged {
    /// 0x3BB4A0
    fn goes_off<W: Who>(&self, core: &mut Core<W>) {
        core.ends(State::Ends);
        let start = Start {
            look: Some("e03254".to_owned()),
            ..core.same_look(core.began + 1)
        };
        let more = More {
            power: self.power,
            ..More::default()
        };
        core.leave("c_set_off", Some(self.burst), start, more);
        core.owner.sound_far(58, false);
    }
}

impl<W: Who> Flight<W> for Charged {
    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed * (1.0 + self.power)
    }

    /// 0x3BB370
    fn fly(&mut self, core: &mut Core<W>) {
        if !self.told {
            core.fly(self.pace(core), self.turns(core));
        }
        if self.told || core.state == State::Fades {
            self.goes_off(core);
        }
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        self.goes_off(core);
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::Told(told) = what {
            self.told = told;
        }
        matches!(what, Tell::Told(_))
    }
}

/// 0x3A68C0, 0x3A6E80: what is left of a charged ball.
struct SetOff {
    most: f64,
}

impl<W: Who> Flight<W> for SetOff {
    fn fly(&mut self, core: &mut Core<W>) {
        const LASTS: i64 = 30;
        core.from = core.place;
        let grown = (core.age as f64 / 5.0).min(1.0);
        core.size = [self.most * grown; 3];
        core.shown = (0.5 * (1.0 - core.age as f64 / LASTS as f64)).max(0.0);
        if core.age >= LASTS {
            core.state = State::Gone;
        }
    }
}

/// 0x3A98C0, 0x3A9C40: what is left of a charged one; it stays.
struct Sphere {
    most: f64,
}

impl Sphere {
    fn now<W: Who>(&self, core: &Core<W>) -> f64 {
        let grown = (core.age as f64 / 10.0).min(1.0);
        self.most * (FRAC_PI_2 * grown).sin()
    }
}

impl<W: Who> Flight<W> for Sphere {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
        core.owner.sound_far(8, false);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        if core.age == 10 {
            core.solid = true;
        }
        core.size = [self.now(core); 3];
        core.fly(self.pace(core), self.turns(core));
    }

    fn radii(&self, core: &Core<W>) -> Vec<f64> {
        vec![core.data.wide * self.now(core)]
    }
}

/// 0x3D70E0, 0x3D79C0: where a mine goes off; higher in each frame.
struct TallBurst;

impl<W: Who> Flight<W> for TallBurst {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.owner.sound_far(33, false);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        core.solid = core.age < 35;
        if core.life <= 0.0 {
            core.state = State::Ends;
        }
    }

    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        const HIGHS: [f64; 3] = [5.0, 15.0, 25.0]; // 0x3D77D0
        let [x, y, z] = core.place;
        let middle = [x, y + HIGHS[(core.age - 1).max(0) as usize % 3], z];
        vec![(middle, middle)]
    }
}

/// 0x3DA660: larger the longer it was held back.
struct Lump {
    burst: Record,
    power: f64,
}

impl Lump {
    /// 0x3DD0F0: from small to wide and long, in ten frames.
    fn swells(&self, frame: i64) -> Point {
        let [wide, long] = [0.19, 0.49].map(|more| 0.1 + frame.min(10) as f64 * more);
        let size = 0.5 + 0.5 * self.power;
        [wide * size, wide * size, long * size]
    }

    /// 0x3DA340
    fn end<W: Who>(&self, core: &mut Core<W>) {
        core.state = State::Ends;
        let size = self.burst.looks + 0.8 * self.power;
        let mut data = self.burst.scaled(size);
        data.looks = size;
        let start = Start {
            level: core.began + 1,
            pitch: Some(0.0),
            ..Start::default()
        };
        core.leave("c_splash", Some(data), start, More::default());
        core.owner.sound_far(40, false);
    }
}

impl<W: Who> Flight<W> for Lump {
    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed + 4.0
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
        core.size = self.swells(core.age);
        if core.state == State::Fades {
            self.end(core);
        }
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        self.end(core);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_power").then_some(Shown::Part(self.power))
    }
}
