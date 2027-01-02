//! Shots that stay with who makes them, until they are let go.
use std::f64::consts::{FRAC_PI_2, PI};

use super::{
    made, meets, Core, Flight, Made, More, Piece, Record, Rises, Shown, State, Tell, Who, HIT,
    SPECIAL, STEERED,
};
use crate::space::{sub, sum, Point};

pub(super) fn of<W: Who>(kind: &str, core: &mut Core<W>, more: &More) -> Made<W> {
    match kind {
        "c_grows" => {
            let over = Over::Hand {
                thrown: more.thrown?,
                goes_on: more.goes_on,
            };
            made("c_grows", Grows::new(core, over))
        }
        "c_globe" => made("c_globe", Grows::new(core, Over::Front)),
        "c_disc" => {
            (core.stays, core.rises) = (true, Rises::Never);
            made("c_disc", Disc(Discs::new(core)))
        }
        "c_circler" => {
            core.rises = Rises::Never;
            let index = more.index?;
            core.level += if index > 0 { 2 } else { 0 };
            made(
                "c_circler",
                Circler {
                    disc: Discs::new(core),
                    index,
                    far: 0.0,
                    round: 0.0,
                    leaves: false,
                    next: more.thrown?,
                    old: 0.0,
                },
            )
        }
        "c_spirit" => {
            core.rises = Rises::Never;
            made("c_spirit", Spirit::new(core, more))
        }
        "c_whip" => {
            (core.stays, core.rises, core.solid) = (true, Rises::Never, false);
            made("c_whip", Whip::default())
        }
        _ => None,
    }
}

/// Where something grows, and what it is like once it is thrown.
enum Over {
    /// 0x3C8D80: over the hand as long as it is held, and then thrown.
    Hand { thrown: Record, goes_on: bool },
    /// 0x3D9AD0: in front of who holds it, and larger the longer that is.
    Front,
}

struct Grows<W: Who> {
    over: Over,
    first: Record,
    held: bool,
    wide: f64,
    attack: W::Held,
    off: Option<Point>,
}

impl<W: Who> Grows<W> {
    const SEEN: &'static str = "eff/e26/e26288";

    fn new(core: &mut Core<W>, over: Over) -> Self {
        let grows = Self {
            first: core.data,
            held: true,
            wide: if matches!(over, Over::Front) {
                8.0
            } else {
                4.0
            },
            attack: core.owner.attack(),
            off: None,
            over,
        };
        grows.grown(core);
        grows
    }

    fn grown(&self, core: &mut Core<W>) {
        let size = self.wide / 4.0;
        core.data = self.first.scaled(size);
        core.size = [size; 3];
    }

    fn grows(&mut self) {
        let (most, more) = match self.over {
            Over::Hand { .. } => (40.0, 0.3),
            Over::Front => (16.0, 4.0 / 30.0),
        };
        if self.wide <= most {
            self.wide = (self.wide + more).min(most);
        }
    }

    /// 0x3C9020, 0x3C90F0: at the opponent, not too steeply.
    fn throw(&mut self, core: &mut Core<W>) {
        let Over::Hand { thrown, .. } = self.over else {
            return;
        };
        (core.pitch, core.yaw) = core.aims_within(thrown.cone);
        self.goes(core, thrown, thrown.count);
    }

    fn goes(&mut self, core: &mut Core<W>, record: Record, count: i64) {
        (self.held, core.hit_before, core.level) = (false, false, 3);
        self.first = record;
        (core.life, core.count) = (record.life, count);
    }
}

impl<W: Who> Flight<W> for Grows<W> {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        if matches!(self.over, Over::Front) {
            core.flare(Self::SEEN, 0, true);
        }
    }

    fn rise(&self, core: &Core<W>) -> usize {
        match self.over {
            Over::Hand { .. } if core.firm && !(self.held || core.hit_before) => 4,
            Over::Hand { .. } => core.level,
            // 0x3D96F0
            Over::Front if core.hit_before => core.level,
            Over::Front if self.held => 2,
            Over::Front => 4,
        }
    }

    /// 0x3C94C0
    fn fly(&mut self, core: &mut Core<W>) {
        if self.held {
            let middle = core.owner.position();
            let off = *self.off.get_or_insert_with(|| sub(core.place, middle));
            if !core.owner.is_at(&self.attack) {
                core.ends(State::Fades);
                return;
            }
            self.grows();
            core.deaf = 5;
            core.from = core.place;
            core.place = sum(off, middle);
            if core.life <= 0.0 {
                core.ends(State::Fades);
            }
        } else {
            if matches!(self.over, Over::Hand { goes_on: true, .. }) {
                self.grows();
            }
            core.fly(self.pace(core), self.turns(core));
        }
        self.grown(core);
    }

    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let pieces = core.pieces();
        if matches!(self.over, Over::Front) {
            return pieces;
        }
        let up = [0.0, 2.0 * core.size[0], 0.0]; // its middle is above the hand
        let higher = |(a, b): Piece| (sum(a, up), sum(b, up));
        pieces.into_iter().map(higher).collect()
    }

    fn tell(&mut self, core: &mut Core<W>, what: Tell) -> bool {
        match what {
            // When the button is let go, unless it is gone by then.
            Tell::LetFly if self.held && core.is_out() => self.throw(core),
            Tell::Throw => self.throw(core),
            // 0x3D9F30
            Tell::SendGlobe(record, (pitch, yaw), power) => {
                (core.pitch, core.yaw) = (pitch, yaw);
                self.goes(core, record, (3.0 * power) as i64 + 2);
                core.flags = record.flags;
                core.flare(Self::SEEN, 1, false);
            }
            _ => return false,
        }
        true
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_held").then_some(Shown::Is(self.held))
    }
}

/// A disc that stays with who throws it, until it is thrown.
struct Discs<W: Who> {
    held: bool,
    /// One that was held long.
    more: bool,
    attack: W::Held,
    off: Option<Point>,
    large: f64,
}

impl<W: Who> Discs<W> {
    fn new(core: &Core<W>) -> Self {
        Self {
            held: true,
            more: false,
            attack: core.owner.attack(),
            off: None,
            large: 0.0,
        }
    }

    /// Whether its owner still does the move.
    fn stays(&self, core: &mut Core<W>) -> bool {
        if !core.owner.is_at(&self.attack) {
            core.ends(State::Fades);
        }
        core.state != State::Fades
    }

    fn grows(&mut self, core: &mut Core<W>) {
        if self.large < 1.0 {
            self.large += 0.25;
        }
        core.size = [self.large, 0.5, self.large];
    }

    fn charge(&mut self, core: &mut Core<W>) {
        self.more = true;
        core.level += 1;
    }

    fn go(&mut self, core: &mut Core<W>, record: Record, level: usize, aimed: (f64, f64)) {
        (self.held, core.data) = (false, record);
        (core.level, core.flags) = (level + usize::from(self.more), core.flags | record.flags);
        (core.life, core.count) = (record.life, record.count);
        (core.pitch, core.yaw) = aimed;
        (core.spin, core.spent, core.solid) = ([0.0, 8.0, 0.0], false, true);
    }

    fn shown(&self, name: &str) -> Option<Shown> {
        match name {
            "m_held" => Some(Shown::Is(self.held)),
            "m_more" => Some(Shown::Is(self.more)),
            _ => None,
        }
    }
}

/// 0x3BCFA0: cuts through everybody.
struct Disc<W: Who>(Discs<W>);

impl<W: Who> Flight<W> for Disc<W> {
    /// 0x3BD600
    fn fly(&mut self, core: &mut Core<W>) {
        let disc = &mut self.0;
        if disc.held {
            if !disc.stays(core) {
                return;
            }
            let middle = core.owner.position();
            let off = *disc.off.get_or_insert_with(|| sub(core.place, middle));
            disc.grows(core);
            core.place = sum(off, middle);
        }
        core.fly(self.pace(core), self.turns(core));
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
        if self.0.held {
            self.0.off = Some(sub(core.place, core.owner.position())); // 0x3BD530: once more
        }
    }

    fn tell(&mut self, core: &mut Core<W>, what: Tell) -> bool {
        match what {
            Tell::Charge => self.0.charge(core),
            // 0x3BD270
            Tell::Send(record, aimed) => {
                self.0.go(core, record, 3, aimed);
                core.deaf = 5;
            }
            _ => return false,
        }
        true
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        self.0.shown(name)
    }
}

/// 0x3CB080: circles around who made it, wider and wider.
struct Circler<W: Who> {
    disc: Discs<W>,
    index: i64,
    far: f64,
    round: f64,
    leaves: bool,
    next: Record,
    /// How its owner was turned.
    old: f64,
}

impl<W: Who> Flight<W> for Circler<W> {
    /// 0x3CB760
    fn fly(&mut self, core: &mut Core<W>) {
        if !self.disc.held {
            core.fly(self.pace(core), self.turns(core));
            return;
        }
        if !self.disc.stays(core) {
            return;
        }
        let (middle, angle) = (core.owner.position(), core.owner.angle());
        if self.disc.off.is_none() {
            self.old = angle;
        }
        let off = self.disc.off.get_or_insert_with(|| sub(core.place, middle));
        self.far += core.data.speed * core.slower;
        let way = if self.index % 2 != 0 { -1.0 } else { 1.0 };
        self.round += 10.25_f64.to_radians() * way;
        let turn = angle - self.old;
        if turn != 0.0 {
            let ([x, y, z], (sine, cosine)) = (*off, (turn.sin(), turn.cos()));
            *off = [x * cosine + z * sine, y, z * cosine - x * sine];
            self.old = angle;
        }
        let way = angle + self.round;
        core.from = core.place;
        core.place = sum(
            sum(*off, middle),
            [self.far * way.sin(), 0.0, self.far * way.cos()],
        );
        self.disc.grows(core);
        core.deaf = 10;
        if self.leaves && core.is_out() {
            // 0x3CB2A0: each at the opponent, but not too steeply.
            let aimed = core.aims_within(self.next.cone);
            let level = if self.index > 0 { 5 } else { 3 };
            self.disc.go(core, self.next, level, aimed);
            core.owner.sound_far(55, false);
        }
    }

    fn tell(&mut self, core: &mut Core<W>, what: Tell) -> bool {
        match what {
            Tell::Charge => self.disc.charge(core),
            Tell::Leaves(leaves) => self.leaves = leaves,
            _ => return false,
        }
        true
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        self.disc.shown(name)
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Ball {
    Held,
    Thrown,
    /// Alone, where it was held.
    Left,
}

/// 0x3CBD90, 0x3CCC10: grows overhead, is thrown, or stays there alone.
struct Spirit<W: Who> {
    first: Record,
    /// Of a thrown one, and of one that is left.
    records: [Record; 2],
    grows: bool,
    phase: Ball,
    power: f64,
    more: f64,
    attack: W::Held,
    off: Option<Point>,
    /// Which hit it is.
    strong: usize,
}

impl<W: Who> Spirit<W> {
    /// What a hit takes of it.
    const A_HIT: f64 = 3.0;

    fn new(core: &mut Core<W>, more: &More) -> Self {
        let twice = if more.golden { 2.0 } else { 1.0 };
        let spirit = Self {
            first: core.data,
            records: more.records.unwrap_or([core.data; 2]),
            grows: more.index.unwrap_or(1) != 0,
            phase: Ball::Held,
            power: 15.0,
            more: 0.225 * twice * if more.hovers { 1.05 } else { 1.0 },
            attack: core.owner.attack(),
            off: None,
            strong: core.level,
        };
        spirit.grown(core);
        spirit
    }

    fn grown(&self, core: &mut Core<W>) {
        let size = self.power / 10.0;
        core.data = self.first.scaled(size);
        core.data.stage = core.data.stage.max(5.0);
        core.size = [size; 3];
    }

    fn hits_left(&self) -> i64 {
        (self.power / Self::A_HIT) as i64
    }

    fn goes_on(&mut self, core: &mut Core<W>, phase: Ball, level: usize) {
        (self.phase, self.strong) = (phase, level);
        self.first = self.records[usize::from(phase == Ball::Left)];
        (core.life, core.count) = (self.first.life, self.hits_left());
        self.grown(core);
    }

    /// 0x3CC470: who held it does something else, or was hit.
    fn leave(&mut self, core: &mut Core<W>) {
        if core.owner.state() == HIT {
            self.power = 10.0 + (self.power - 10.0) / 2.0;
        }
        self.goes_on(core, Ball::Left, 4);
    }
}

impl<W: Who> Flight<W> for Spirit<W> {
    /// 0x3CC870
    fn hit(&self, core: &Core<W>) -> Option<usize> {
        core.hit(self.strong)
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.flare("eff/e01/e01370", 0, true);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        const MOST: f64 = 100.0;
        if self.phase == Ball::Held {
            let middle = core.owner.position();
            let off = *self.off.get_or_insert_with(|| sub(core.place, middle));
            core.place = sum(off, middle);
            core.from = core.place;
            if !core.owner.is_at(&self.attack) || core.owner.state() != SPECIAL {
                self.leave(core);
            } else if self.grows {
                self.power = (self.power + self.more).min(MOST);
            }
        } else {
            if !core.owner.is_at(&self.attack) {
                core.flags &= !STEERED;
            }
            core.fly(self.pace(core), self.turns(core));
            if self.phase == Ball::Left {
                self.power -= 0.15;
                core.count = self.hits_left();
                if self.power <= 3.0 {
                    core.state = State::Gone;
                }
            }
        }
        self.grown(core);
    }

    /// 0x3CCA60: smaller by each hit.
    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        if self.phase != Ball::Held {
            self.power -= Self::A_HIT;
            core.count = self.hits_left();
            self.grown(core);
        }
        meets(self, core, stage, body);
    }

    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let up = [0.0, 5.0 * core.size[1], 0.0];
        let higher = |(a, b): Piece| (sum(a, up), sum(b, up));
        core.pieces().into_iter().map(higher).collect()
    }

    fn tell(&mut self, core: &mut Core<W>, what: Tell) -> bool {
        match what {
            Tell::Grows(grows) => self.grows = grows,
            // 0x3CC3A0: up and down steer it as long as the move goes on.
            Tell::Throw if self.phase == Ball::Held => {
                self.goes_on(core, Ball::Thrown, 3);
                core.flags |= STEERED;
            }
            Tell::Leave => self.leave(core),
            _ => return false,
        }
        true
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_phase" => Some(Shown::Whole(self.phase as i64)),
            "m_power" => Some(Shown::Part(self.power)),
            _ => None,
        }
    }
}

#[derive(Clone, Copy, Default, PartialEq)]
enum Lash {
    #[default]
    Waits,
    Grows,
    Lasts,
    Shrinks,
}

/// 0x3CEA70, 0x3CF100: five pieces that hang on the hand and swing.
struct Whip {
    most: Option<f64>,
    wide: f64,
    time: i64,
    phase: Lash,
    swung: i64,
    bends: f64,
    bend: f64,
}

impl Default for Whip {
    fn default() -> Self {
        Self {
            most: None,
            wide: 0.0,
            time: 0,
            phase: Lash::default(),
            swung: 0,
            bends: Self::bends(),
            bend: Self::bends(),
        }
    }
}

impl Whip {
    /// How long a piece is.
    const PART: f64 = 38.18076;
    const PIECES: i64 = 5;

    fn bends() -> f64 {
        40.0_f64.to_radians()
    }

    fn swing<W: Who>(&mut self, core: &mut Core<W>, most: f64) {
        const GROWS: i64 = 8;
        const SHRINKS: i64 = 15;
        if self.phase == Lash::Waits {
            (self.phase, core.solid) = (Lash::Grows, true);
        }
        self.time += 1;
        let quarter = |frames: i64| (FRAC_PI_2 * self.time as f64 / frames as f64).sin();
        match self.phase {
            Lash::Grows | Lash::Waits => {
                self.wide = most * quarter(GROWS);
                if self.time >= GROWS {
                    (self.phase, self.time) = (Lash::Lasts, 0);
                }
            }
            Lash::Lasts => {
                if self.time >= 15 {
                    (self.phase, self.time, core.solid) = (Lash::Shrinks, 0, false);
                }
            }
            Lash::Shrinks => {
                if self.time >= SHRINKS {
                    core.state = State::Gone;
                    return;
                }
                self.wide = most * (1.0 - quarter(SHRINKS));
            }
        }
        self.swung += 1;
        self.bends = (self.bends - Self::bends() / 60.0).max(0.0);
        self.bend = self.bends * (2.0 * PI / 100.0 * self.swung as f64).cos(); // 0x4FC778
    }

    /// Where its joints are, by the hand: along it, and to the side.
    fn joints<W: Who>(&self, core: &Core<W>) -> Vec<Point> {
        let (mut far, mut side) = (0.0, 0.0);
        let mut places = vec![(far, side)];
        for index in 0..Self::PIECES {
            far += Self::PART * (index as f64 * self.bend).cos();
            side += Self::PART * (index as f64 * self.bend).sin();
            places.push((far, side));
        }
        let owner = &core.owner;
        let place = |(far, side)| [self.wide * far, 0.0, 2.0 + self.wide * side];
        let joint = |at| owner.reach(owner, "RHand", place(at));
        places.into_iter().map(joint).collect()
    }
}

impl<W: Who> Flight<W> for Whip {
    fn step(&mut self, core: &mut Core<W>) {
        core.age += 1;
        core.from = core.place;
        if core.state == State::Gone {
            return;
        }
        if core.owner.state() == HIT {
            core.ends(State::Gone);
        } else if let Some(most) = self.most {
            self.swing(core, most);
        } else {
            core.solid = false;
        }
    }

    /// 0x3CED20
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        if self.most.is_none() || core.state == State::Gone {
            return Vec::new();
        }
        let joints = self.joints(core);
        joints.windows(2).map(|two| (two[0], two[1])).collect()
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::LetGo(wide) = what {
            self.most = Some(wide);
        }
        matches!(what, Tell::LetGo(_))
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_most" => Some(self.most.map_or(Shown::Nothing, Shown::Part)),
            "m_wide" => Some(Shown::Part(self.wide)),
            "m_bend" => Some(Shown::Part(self.bend)),
            _ => None,
        }
    }
}
