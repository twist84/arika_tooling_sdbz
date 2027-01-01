//! Shots that stay where they are; some of their parts go by curves.
use super::curves::{Curve, Hue};
use super::flying::ball;
use super::{made, steps, Core, Flight, Made, More, Piece, Record, Rises, Shown, State, Who};
use crate::space::{sum, Point};

/// Names of parts, and the places of the curves of their turn, their size, and
/// how clear they are.
type By = (&'static [&'static str], [Option<i64>; 3]);

const BREATH: &[By] = &[
    (&["HdAA", "HdBA"], [None, Some(0x4AB5E0), Some(0x4AB6E0)]),
    (
        &[
            "HdAB", "HdAC", "HdAD", "HdAE", "HdBB", "HdBC", "HdBD", "HdBE",
        ],
        [None, Some(0x4AB660), Some(0x4AB6E0)],
    ),
];
const LIGHT: &[By] = &[
    (&["HdAA"], [Some(0x4AB8B0), Some(0x4AB8F0), Some(0x4ABA30)]),
    (&["HdBA"], [None, Some(0x4AB9B0), Some(0x4ABA60)]),
];
const HEAVY: &[By] = &[
    (&["HdAA"], [Some(0x4AB8B0), Some(0x4AB8F0), Some(0x4ABA90)]),
    (&["HdBA"], [None, Some(0x4AB9B0), Some(0x4ABAC0)]),
];
const AWAY: &[By] = &[
    (&["HdAA"], [Some(0x4B2090), Some(0x4B20D0), None]),
    (&["HdBA"], [None, Some(0x4B2150), Some(0x4B2190)]),
];
const BLOWN: &[By] = &[(&["Bdab"], [None, Some(0x4B0CB0), Some(0x4B0D30)])];
const SHELL: &[By] = &[(&["BdAB"], [None, Some(0x4B0CB0), Some(0x4B0D30)])];
const BARRIER: &[By] = &[
    (
        &["HdAA", "BlAA", "BlBA"],
        [None, Some(0x4AD050), Some(0x4AD190)],
    ),
    (
        &["HdAB", "BlAB", "BlBB"],
        [None, Some(0x4AD110), Some(0x4AD1C0)],
    ),
];

pub(super) fn of<W: Who>(kind: &str, core: &mut Core<W>, more: &More) -> Made<W> {
    match kind {
        "c_field" => made("c_field", Field(Parts::by(&[]))),
        "c_crater" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_crater", Field(Parts::by(&[])))
        }
        "c_breath" => {
            core.stays = true;
            let (parts, weak) = (Parts::by(BREATH), 5.0);
            made("c_breath", Breath { parts, weak })
        }
        "c_gale" => {
            (core.stays, core.rises) = (true, Rises::Never);
            let (parts, weak) = (Parts::by(BREATH), 6.0);
            made("c_gale", Breath { parts, weak })
        }
        "c_mine" => {
            (core.rises, core.fade) = (Rises::Never, 1.0 / 15.0);
            let least = if more.heavy { 50.0 } else { 40.0 };
            core.life = least + 5.0 * more.held.div_euclid(6) as f64;
            core.size = [core.data.looks + 0.62 * (core.life - least) / least; 3];
            let parts = Parts::by(if more.heavy { HEAVY } else { LIGHT });
            let gone = false;
            made("c_mine", Mine { parts, gone })
        }
        "c_blown" | "c_shell_burst" => {
            (core.stays, core.rises, core.solid) = (true, Rises::Never, false);
            let waits = more.waits.unwrap_or(0);
            if kind == "c_blown" {
                made("c_blown", Blown::new(BLOWN, waits))
            } else {
                made("c_shell_burst", Blown::new(SHELL, waits))
            }
        }
        "c_barrier" | "c_outburst" => {
            (core.stays, core.rises) = (true, Rises::Never);
            core.life = more.lasts.unwrap_or(90) as f64;
            let parts = Parts::by(BARRIER);
            if kind == "c_barrier" {
                made("c_barrier", Barrier { parts })
            } else {
                made("c_outburst", Outburst { parts })
            }
        }
        "c_shout" | "c_howl" => {
            (core.stays, core.rises) = (true, Rises::Never);
            if kind == "c_shout" {
                made("c_shout", Shout("eff/e28/e28355"))
            } else {
                made("c_howl", Shout("eff/e26/e26356"))
            }
        }
        "c_flash_down" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_flash_down", FlashDown { burst: more.burst })
        }
        "c_cross" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_cross", Cross::default())
        }
        "c_column" => {
            (core.stays, core.rises, core.shown) = (true, Rises::Never, 0.5);
            (core.data.radius, core.data.wide) = (30.0, 30.0); // 0x3AEE40
            core.data.stage = 10.0;
            made("c_column", Column::default())
        }
        "c_shouted" => made("c_shouted", Shouted),
        "c_kiai" => {
            (core.stays, core.rises) = (true, Rises::Never);
            let (heavy, golden) = (more.heavy, more.golden);
            made("c_kiai", Kiai { heavy, golden })
        }
        "c_lance" => {
            (core.stays, core.rises) = (true, Rises::Never);
            (core.spin, core.size) = ([0.0, 0.0, 20.0], [0.1; 3]);
            made("c_lance", Lance)
        }
        _ => None,
    }
}

/// Some parts of a model, and their curves.
struct Parts(Vec<(&'static [&'static str], [Option<Curve>; 3])>);

impl Parts {
    fn by(parts: &[By]) -> Self {
        let curves = |places: [Option<i64>; 3]| places.map(|place| place.map(Curve::new));
        Self(
            parts
                .iter()
                .map(|&(names, places)| (names, curves(places)))
                .collect(),
        )
    }

    fn step(&mut self) {
        for (_, curves) in &mut self.0 {
            curves.iter_mut().flatten().for_each(Curve::step);
        }
    }

    fn shown(&self) -> Shown {
        let value = |curve: &Option<Curve>| curve.as_ref().map(|curve| curve.value);
        Shown::Parts(
            self.0
                .iter()
                .map(|(names, [turn, size, clear])| {
                    (*names, [value(turn), value(size), value(clear)])
                })
                .collect(),
        )
    }

    fn flies<W: Who>(&mut self, core: &mut Core<W>) {
        core.fly(core.data.speed, (core.data.turns, core.data.turns));
        self.step();
    }
}

struct Field(Parts);

impl<W: Who> Flight<W> for Field {
    fn fly(&mut self, core: &mut Core<W>) {
        self.0.flies(core);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| self.0.shown())
    }
}

/// 0x3A3F10, 0x3DF730: a burst out of the mouth; it takes other shots along.
struct Breath {
    parts: Parts,
    /// At its end it does nothing for so long.
    weak: f64,
}

impl<W: Who> Flight<W> for Breath {
    fn fly(&mut self, core: &mut Core<W>) {
        self.parts.flies(core);
        if core.life <= self.weak {
            core.solid = false;
        }
        if core.life <= 0.0 {
            core.state = State::Ends;
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| self.parts.shown())
    }
}

/// 0x3A4E00: longer and larger the longer it was held back.
struct Mine {
    parts: Parts,
    gone: bool,
}

impl<W: Who> Flight<W> for Mine {
    fn fly(&mut self, core: &mut Core<W>) {
        self.parts.flies(core);
    }

    fn step(&mut self, core: &mut Core<W>) {
        steps(self, core);
        if core.state == State::Ends {
            core.state = State::Fades; // 0x3DC760
        }
        if core.state == State::Fades {
            if !self.gone {
                self.gone = true;
                let clear = self.parts.0[0].1[2].take();
                self.parts = Parts::by(AWAY);
                self.parts.0[0].1[2] = clear; // goes down with it
            }
            self.parts.step();
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| self.parts.shown())
    }
}

/// 0x3D3610: the burst of a bomb or a shell; its hit ends before it does.
struct Blown {
    parts: Parts,
    waits: i64,
    time: i64,
    glows: [(i64, Curve, Hue); 2],
}

impl Blown {
    fn new(parts: &[By], waits: i64) -> Self {
        let glow = |begins, hue| (begins, Curve::new(0x4B0D60), Hue::new(hue));
        Self {
            parts: Parts::by(parts),
            waits,
            time: 0,
            glows: [glow(5, 0x4B0E30), glow(10, 0x4B0F30)], // 0x3D36F0
        }
    }
}

impl<W: Who> Flight<W> for Blown {
    /// 0x3D28A0
    fn fly(&mut self, core: &mut Core<W>) {
        self.time += 1;
        core.solid = (self.waits..25).contains(&self.time);
        core.fly(self.pace(core), self.turns(core));
        if self.time > 5 {
            self.parts.step();
        }
        for (begins, size, hue) in &mut self.glows {
            if self.time > *begins {
                size.step();
                hue.step();
            }
        }
        if core.life <= 0.0 {
            core.state = State::Ends;
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        let glow =
            |(begins, size, hue): &(i64, Curve, Hue)| (*begins, size.value, hue.value, hue.over);
        match name {
            "m_parts" => Some(self.parts.shown()),
            "m_time" => Some(Shown::Whole(self.time)),
            "m_glows" => Some(Shown::Glows(self.glows.iter().map(glow).collect())),
            _ => None,
        }
    }
}

/// 0x3ADCE0: a ball around who makes it, that hits again and again.
struct Barrier {
    parts: Parts,
}

impl<W: Who> Flight<W> for Barrier {
    fn rise(&self, core: &Core<W>) -> usize {
        core.rise_at_first()
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.parts.flies(core);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| self.parts.shown())
    }
}

/// 0x3AF740: the same, around somebody who breaks out.
struct Outburst {
    parts: Parts,
}

impl<W: Who> Flight<W> for Outburst {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        if core.number == 22 {
            core.owner.sound_far(30, true); // 0x3B0680
        }
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.parts.flies(core);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| self.parts.shown())
    }
}

/// 0x3D8880, 0x3DBFB0: in front of who shouts, or all around, and it hits
/// again and again. Its effect is all that is seen.
struct Shout(&'static str);

impl<W: Who> Flight<W> for Shout {
    /// 0x3DE1D0
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.flare(self.0, 0, false);
    }

    fn rise(&self, core: &Core<W>) -> usize {
        core.rise_at_first()
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_parts").then(|| Shown::Parts(Vec::new()))
    }
}

/// 0x3AAD70: out of an arm into the floor, where it bursts.
struct FlashDown {
    burst: Option<Record>,
}

impl<W: Who> Flight<W> for FlashDown {
    fn fired(&self, core: &Core<W>) -> super::Fired {
        super::Fired {
            turned: core.yaw,
            ..super::Fired::of(core)
        }
    }

    fn step(&mut self, core: &mut Core<W>) {
        steps(self, core);
        if core.state == State::Fades {
            if let Some(burst) = self.burst.take() {
                let start = core.same_look(2); // 0x3AB3C0
                core.leave("c_crater", Some(burst), start, More::default());
            }
        }
    }
}

/// 0x3AA060: a great cut that stays, and grows before it is gone.
struct Cross {
    wide: f64,
    tall: f64,
    time: i64,
    part: usize,
    fast: [f64; 2],
    turn: f64,
}

impl Default for Cross {
    fn default() -> Self {
        Self {
            wide: 1.0,
            tall: 1.0,
            time: 0,
            part: 0,
            fast: [0.6; 2],
            turn: 0.0,
        }
    }
}

impl<W: Who> Flight<W> for Cross {
    /// 0x3AA660
    fn fly(&mut self, core: &mut Core<W>) {
        // Until when its three parts last, and how fast it goes in each.
        const PARTS: [(i64, f64); 3] = [(5, 0.1), (15, 0.025), (20, 0.05)];
        self.time += 1;
        core.from = core.place;
        if core.life <= 0.0 {
            core.state = State::Ends;
            return;
        }
        let (until, less) = PARTS[self.part];
        if self.part > 0 {
            self.fast = self.fast.map(|fast| fast - 0.03);
        }
        core.shown = (core.shown - less).max(0.0);
        self.wide = (self.wide + self.fast[0]).max(0.0);
        self.tall = (self.tall + self.fast[1]).max(0.0);
        self.turn += 0.0305;
        if self.time >= until && self.part < 2 {
            self.part += 1;
            if self.part == 1 {
                self.fast = [0.15, 0.09];
            }
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_wide" => Some(Shown::Part(self.wide)),
            "m_tall" => Some(Shown::Part(self.tall)),
            "m_turn" => Some(Shown::Part(self.turn)),
            _ => None,
        }
    }
}

/// 0x3AEB30, 0x3AF070: goes off high above the feet.
struct Column {
    phase: i64,
    /// Of four parts: across and along, and how fast that changes.
    sizes: [[f64; 2]; 4],
    more: [[f64; 2]; 4],
}

impl Default for Column {
    fn default() -> Self {
        Self {
            phase: 0,
            sizes: [[1.0; 2]; 4],
            more: [[1.0; 2]; 4],
        }
    }
}

impl Column {
    fn widens<W: Who>(&mut self, core: &mut Core<W>) {
        let first = self.phase == 0;
        core.shown = (core.shown - if first { 0.05 } else { 0.0125 }).max(0.0);
        for (size, more) in self.sizes.iter_mut().zip(&mut self.more) {
            if !first {
                more[0] -= 0.05;
            }
            size[0] += more[0];
            size[1] += more[1];
        }
        if first && core.age >= 5 {
            self.phase = 1;
            self.more = [[0.25, 0.25], [0.15, 0.1], [0.15, 0.1], [0.15, 0.5]];
        } else if self.phase == 1 && core.age >= 15 || self.phase == 3 && core.age >= 55 {
            self.phase += 1;
        }
    }
}

impl<W: Who> Flight<W> for Column {
    fn rise(&self, core: &Core<W>) -> usize {
        core.rise_at_first()
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        if core.life <= 0.0 {
            core.state = State::Gone;
        } else if self.phase != 2 {
            self.widens(core);
        } else if core.age >= 45 {
            self.phase = 3;
        }
    }

    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let middle = sum(core.place, [0.0, 70.0, 0.0]);
        vec![(middle, middle)]
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_sizes").then(|| Shown::Numbers(self.sizes.concat()))
    }
}

/// 0x3AE0B0, 0x3AE390: out of the mouth of a giant, and stays there.
struct Shouted;

impl<W: Who> Flight<W> for Shouted {
    fn fly(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        if core.life <= 0.0 {
            core.state = State::Gone;
        }
    }
}

/// How far ahead each ball of a kiai is, and how large: light, heavy and both
/// as a Super Saiyan (0x4AC1F0, 0x4AC230).
pub const KIAI: [([f64; 4], [f64; 4]); 4] = [
    ([10.0, 20.0, 29.0, 50.0], [15.0, 15.0, 19.0, 30.0]),
    ([12.0, 30.0, 55.0, 90.0], [20.0, 20.0, 25.0, 30.0]),
    ([13.0, 26.0, 38.0, 62.0], [19.5, 19.5, 24.7, 39.0]),
    ([15.0, 36.0, 64.0, 102.0], [26.0, 26.0, 32.5, 39.0]),
];

/// 0x3A85F0, 0x3A8EF0: a gust that is there at once, in four balls.
struct Kiai {
    heavy: bool,
    golden: bool,
}

impl Kiai {
    /// How much of that it is.
    fn part(&self) -> f64 {
        if self.heavy {
            0.39
        } else {
            0.445
        }
    }

    fn balls(&self) -> ([f64; 4], [f64; 4]) {
        KIAI[usize::from(self.heavy) + 2 * usize::from(self.golden)]
    }
}

impl<W: Who> Flight<W> for Kiai {
    fn fly(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        if core.age >= 15 {
            core.state = State::Ends;
        }
    }

    fn radii(&self, _core: &Core<W>) -> Vec<f64> {
        self.balls().1.map(|wide| wide * self.part()).to_vec()
    }

    /// 0x3A89F0
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let ((far, wide), part, way) = (self.balls(), self.part(), core.ahead());
        let balls = far.into_iter().zip(wide);
        balls
            .map(|(far, wide)| ball(core.place, way, far, part, wide * part))
            .collect()
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_heavy" => Some(Shown::Is(self.heavy)),
            "m_golden" => Some(Shown::Is(self.golden)),
            _ => None,
        }
    }
}

/// 0x3DD910, 0x3DDE20: longer and longer, and it goes through.
struct Lance;

impl<W: Who> Flight<W> for Lance {
    fn rise(&self, core: &Core<W>) -> usize {
        core.rise_at_first()
    }

    fn fly(&mut self, core: &mut Core<W>) {
        if core.age > 10 {
            core.size = [2.0, 2.0, 5.0];
        } else if core.age > 1 {
            let since = (core.age - 1) as f64;
            let wide = 0.1 + 0.19 * since;
            core.size = [wide, wide, 0.1 + 0.49 * since];
        }
        core.fly(self.pace(core), self.turns(core));
    }

    /// 0x3DD9A0
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let (tip, _) = ball(core.place, core.ahead(), 10.0, core.size[2], 0.0);
        vec![(tip, core.place)]
    }
}
