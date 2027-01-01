//! Shots that go somewhere: straight, after the opponent, or there and back.
use std::f64::consts::{FRAC_PI_2, PI, TAU};

use super::{
    aimed, follow, made, norm, scaled, steps, sum, Core, Fired, Flight, Made, More, Piece, Record,
    Rises, Shown, Start, State, Tell, Who, HIGH, NEAR, SPECIAL, UP_OR_DOWN,
};
use crate::space::{add, distance, length, sub, Point};
use crate::specials::remainder;

const QUARTER: f64 = FRAC_PI_2;

pub(super) fn of<W: Who>(kind: &str, core: &mut Core<W>, more: &More) -> Made<W> {
    match kind {
        "c_shot" => made("c_shot", Plain),
        "c_pulses" => made("c_pulses", Plain),
        "c_ray" => made("c_ray", Ray::new(core)),
        "c_first" => {
            core.rises = Rises::First;
            made("c_first", First { fist: false })
        }
        "c_spat" => {
            core.rises = Rises::First;
            made("c_spat", Spat)
        }
        "c_lengthens" => {
            core.rises = Rises::First;
            made("c_lengthens", Lengthens::default())
        }
        "c_corner" => made("c_corner", Corner { phase: 0, still: 0 }),
        "c_guided" => {
            core.rises = Rises::Never;
            let button = more.button;
            made("c_guided", Guided::new(button))
        }
        "c_returns" => {
            core.rises = Rises::First;
            made("c_returns", Returns::new(core, more.back?))
        }
        "c_blade" => {
            core.rises = Rises::Never;
            let returns = Returns::new(core, more.back?);
            let places = [[0.0; 3]; 6];
            made("c_blade", Blade { returns, places })
        }
        "c_stalks" => {
            core.rises = Rises::Never;
            let (heavy, light) = (more.heavy, more.light.clone());
            let pace = 1.0;
            made("c_stalks", Stalks { heavy, light, pace })
        }
        "c_drill" => {
            (core.stays, core.fade) = (true, 1.0 / 30.0);
            made("c_drill", Drill { begin: [0.0; 3] })
        }
        "c_spit" => made("c_spit", Spit),
        "c_beamlet" => {
            core.rises = Rises::Never;
            made("c_beamlet", Beamlet { begin: [0.0; 3] })
        }
        "c_comet" => {
            core.rises = Rises::Never;
            made("c_comet", Comet { done: 0 })
        }
        "c_dashes" => {
            let attack = core.owner.attack();
            let done = false;
            made("c_dashes", Dashes::<W> { attack, done })
        }
        "c_rises" => {
            core.rises = Rises::Never;
            let row = *ROWS.get(more.index.unwrap_or(0) as usize)?;
            made("c_rises", Rising::new(row, more.late))
        }
        "c_under" => {
            core.rises = Rises::Never;
            let waits = more.waits.unwrap_or(10);
            let (phase, stands) = (0, false);
            #[rustfmt::skip]
            return made("c_under", Under { phase, waits, stands });
        }
        "c_seeker" => {
            core.rises = Rises::Never;
            let (begin, far) = ([0.0; 3], 0.0);
            made("c_seeker", Seeker { begin, far })
        }
        "c_wave" => {
            core.rises = Rises::Never;
            made("c_wave", Wave { way: more.way })
        }
        "c_past" => {
            core.spot = Some(more.goal?);
            made("c_past", Past)
        }
        "c_bent" => {
            core.spot = Some(more.goal?);
            let (bend, faster) = (more.bend, more.faster.unwrap_or(1.0));
            made("c_bent", Bent { bend, faster })
        }
        "c_splinter" => {
            let (pitch, yaw) = more.course;
            (core.pitch, core.tilt, core.aims) = (pitch, pitch, false);
            let aside = *ASIDE.get(more.index? as usize)?;
            let course = (pitch, yaw);
            made("c_splinter", Splinter { course, aside })
        }
        "c_splits" => {
            let burst = more.burst?;
            made("c_splits", Splits { burst })
        }
        "c_ring" => {
            let (heavy, long, time) = (more.heavy, 0.5, 0);
            made("c_ring", Ring { heavy, long, time })
        }
        "c_called" => made("c_called", Called::new(more)),
        "c_gust" => made("c_gust", Gust::new(core, more)),
        "c_eye" => {
            (core.rises, core.fade) = (Rises::Never, 1.0 / 60.0);
            let (fast, large, wound) = (core.data.speed, 1.0, 1);
            made("c_eye", Eye { fast, large, wound })
        }
        "c_twister" => {
            core.rises = Rises::Never;
            made("c_twister", Twister)
        }
        _ => None,
    }
}

struct Plain;

impl<W: Who> Flight<W> for Plain {}

/// 0x3B1CA0: part of a row that turns along with who fires it.
struct Ray<W: Who> {
    phase: i64,
    guided: bool,
    attack: W::Held,
    way: Point,
    begin: Point,
    frames: i64,
}

impl<W: Who> Ray<W> {
    fn new(core: &Core<W>) -> Self {
        Self {
            phase: 0,
            guided: true,
            attack: core.owner.attack(),
            way: [0.0; 3],
            begin: [0.0; 3],
            frames: 0,
        }
    }
}

impl<W: Who> Flight<W> for Ray<W> {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        let aimed = std::mem::replace(&mut core.pitch, 0.0);
        self.way = core.ahead(); // not up or down yet
        core.pitch = aimed;
        core.starts(place);
        (self.begin, self.frames) = (place, 0);
        self.attack = core.owner.attack();
        // Of a row, one after the other.
        let thinner = [1.0, 0.8, 0.5][self.phase.clamp(0, 2) as usize];
        let thin = thinner * core.data.looks;
        core.size = [thin, thin, core.data.looks];
    }

    /// 0x3B1AC0
    fn fly(&mut self, core: &mut Core<W>) {
        self.frames += 1;
        if self.frames > 1 {
            core.from = core.place;
        }
        let far = self.frames as f64 * core.data.speed;
        core.place = add(self.begin, self.way, far);
        // Until its owner is out of the move, and then never again.
        let owner = &core.owner;
        self.guided = self.guided && owner.state() == SPECIAL && owner.is_at(&self.attack);
        if self.guided {
            core.yaw = owner.angle();
        }
        self.way = core.ahead(); // seen a frame later
        if core.life <= 0.0 {
            core.ends(State::Ends);
        }
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::Phase(phase) = what {
            self.phase = phase;
        }
        matches!(what, Tell::Phase(_))
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_phase" => Some(Shown::Whole(self.phase)),
            "m_guided" => Some(Shown::Is(self.guided)),
            _ => None,
        }
    }
}

/// 0x3BFE60: its first hit is another one than the rest.
struct First {
    /// It is the fist of 16.
    fist: bool,
}

impl<W: Who> Flight<W> for First {
    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        self.fist |= matches!(what, Tell::CarryFist);
        self.fist
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_fist").then_some(Shown::Is(self.fist))
    }
}

/// 0x3DD350: a shot of which only its two effects are seen.
struct Spat;

impl<W: Who> Flight<W> for Spat {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        for group in [1, 0] {
            core.flare("eff/e30/e30292", group, true);
        }
    }
}

/// 0x3C98A0: looks longer the further it is from where it began.
#[derive(Default)]
struct Lengthens {
    begin: Point,
}

impl<W: Who> Flight<W> for Lengthens {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.begin = place;
        core.size = [core.data.looks, core.data.looks, 0.0];
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
        let far = norm(sub(core.place, self.begin));
        let long = (far / (40.0 * core.data.looks)).min(1.0);
        core.size[2] = core.data.looks * long;
    }
}

/// 0x3B8150: beside the opponent it stops, and goes on toward it.
struct Corner {
    phase: i64,
    still: i64,
}

impl<W: Who> Flight<W> for Corner {
    /// 0x3B83B0
    fn fly(&mut self, core: &mut Core<W>) {
        if self.phase == 0 {
            let [x, _, z] = sub(core.aim.position(), core.place);
            let off = remainder(core.yaw - x.atan2(z));
            let beside = 80.0_f64.to_radians()..=100.0_f64.to_radians();
            if length(&[x, z]) > 4.0 && beside.contains(&off.abs()) {
                (self.phase, self.still) = (1, 10);
                core.yaw = remainder(core.yaw - QUARTER.copysign(off));
            }
        } else if self.phase == 1 {
            self.still -= 1;
            if self.still <= 0 {
                self.phase = 2;
            }
        }
        let slower = core.slower;
        if self.phase == 1 {
            core.slower = 0.0;
        }
        core.fly(self.pace(core), self.turns(core));
        core.slower = slower;
    }
}

/// 0x3C0680: waits while the button is held, then goes for the other.
struct Guided {
    button: u32,
    held: bool,
    let_go: bool,
    beat: f64,
}

impl Guided {
    fn new(button: u32) -> Self {
        Self {
            button,
            held: true,
            let_go: false,
            beat: 0.0,
        }
    }
}

impl<W: Who> Flight<W> for Guided {
    fn fly(&mut self, core: &mut Core<W>) {
        const WAITS: i64 = 45;
        const FAR: f64 = 110.0;
        const LEFT: f64 = 300.0;
        if core.owner.held() & self.button == 0 {
            self.held = false;
        }
        if self.let_go {
            core.fly(self.pace(core), self.turns(core));
        } else if core.lost() {
            core.ends(State::Fades);
            return;
        } else if core.age >= WAITS && !self.held {
            (self.let_go, core.life) = (true, LEFT);
            core.aim_at_target();
            core.owner.sound_far(52, false);
        } else if core.life <= 0.0 || distance(core.place, core.owner.position()) >= FAR {
            core.ends(State::Fades);
        }
        self.beat = (self.beat + 0.05235988).rem_euclid(PI);
        core.size = [core.data.looks * (1.0 + 0.2 * self.beat.sin()); 3];
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_button").then_some(Shown::Whole(self.button.into()))
    }
}

/// 0x3CA040: flies, stops, and comes back to who threw it.
struct Returns {
    back: Record,
    phase: i64,
    time: i64,
    fast: f64,
}

impl Returns {
    fn new<W: Who>(core: &Core<W>, back: Record) -> Self {
        Self {
            back,
            phase: 0,
            time: 60,
            fast: core.data.speed,
        }
    }

    /// 0x3CA8A0
    fn goes<W: Who>(&mut self, core: &mut Core<W>) {
        const FAST: f64 = 1.5;
        if core.lost() {
            core.ends(State::Fades);
            return;
        }
        if self.phase <= 1 {
            self.time -= self.phase;
            self.phase = 1;
            if self.time <= 0 {
                self.phase = 3;
            }
        } else if self.phase == 3 {
            self.fast -= 0.1;
            if self.fast <= 0.0 {
                (self.fast, self.phase) = (0.0, 4);
                (core.aim, core.data) = (core.owner.clone(), self.back);
                core.life = core.data.life;
                let [x, y, z] = sub(core.owner.position(), core.place);
                core.yaw = x.atan2(z);
                core.pitch = (-y - HIGH).atan2(length(&[x, z]));
            }
        } else if self.phase == 4 {
            self.fast += 0.1;
            if self.fast >= FAST {
                (self.fast, self.phase) = (FAST, 5);
            }
        } else if norm(sub(core.owner.position(), core.place)) <= 5.0 {
            core.ends(State::Fades);
            return;
        }
        let slower = core.slower;
        core.slower *= self.fast / core.data.speed;
        core.fly(core.data.speed, (core.data.turns, core.data.turns));
        core.slower = slower;
    }
}

impl<W: Who> Flight<W> for Returns {
    fn rise(&self, core: &Core<W>) -> usize {
        if core.firm && !core.hit_before {
            2
        } else {
            core.level
        }
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.goes(core);
    }
}

/// 0x3BB5C0: a blade, and faintly where it was some frames before.
struct Blade {
    returns: Returns,
    places: [Point; 6],
}

impl<W: Who> Flight<W> for Blade {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.places = [place; 6];
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.returns.goes(core);
        self.places.rotate_right(1);
        self.places[0] = core.place;
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_places").then(|| Shown::Places(self.places.to_vec()))
    }
}

/// 0x3C0E30, 0x3C1170: a light one gets faster, a heavy one slower.
struct Stalks {
    heavy: bool,
    /// The effect that goes along.
    light: Option<String>,
    pace: f64,
}

impl<W: Who> Flight<W> for Stalks {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        if let Some(light) = &self.light {
            core.flare(light, 0, true);
        }
    }

    fn fly(&mut self, core: &mut Core<W>) {
        self.pace = if self.heavy {
            (self.pace - 0.005).max(0.5) // 0x4FC6EC
        } else {
            (self.pace + 0.01).min(3.0)
        };
        core.fly(self.pace(core), self.turns(core));
    }

    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed * self.pace
    }
}

/// 0x3B4EE0: a long beam that goes through everybody.
struct Drill {
    begin: Point,
}

impl Drill {
    fn far<W: Who>(&self, core: &Core<W>) -> f64 {
        norm(sub(core.place, self.begin))
    }
}

impl<W: Who> Flight<W> for Drill {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.begin = place;
    }

    fn rise(&self, core: &Core<W>) -> usize {
        core.level + if core.hit_before { 0 } else { 3 }
    }

    fn step(&mut self, core: &mut Core<W>) {
        steps(self, core);
        if core.state == State::Fades {
            core.place = add(core.place, core.ahead(), core.data.speed); // 0x3B5DB0: goes on
        }
    }

    /// 0x3B5AA0: as long as it has come, up to its whole length.
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        if !core.placed {
            return Vec::new();
        }
        let most = 97.6 * core.data.looks;
        let tail = if self.far(core) < most {
            self.begin
        } else {
            add(core.place, core.ahead(), -most)
        };
        vec![(tail, core.place)]
    }

    fn shown(&self, core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_far").then(|| Shown::Part(self.far(core)))
    }
}

/// 0x3B9000, 0x3B9C20: out of the mouth, up at an angle.
struct Spit;

impl<W: Who> Flight<W> for Spit {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.pitch = (-50.0_f64).to_radians();
    }
}

/// 0x3BAA50: as long as it has come, and shorter with each hit.
struct Beamlet {
    begin: Point,
}

impl<W: Who> Flight<W> for Beamlet {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.begin = place;
        core.size[2] = 0.0;
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
        let looks = core.data.looks;
        let left = core.count.max(0) as f64 / core.data.count as f64;
        let long = norm(sub(core.place, self.begin)) / (65.0 * looks);
        core.size = [looks, looks, looks * left.min(long)];
    }
}

/// 0x3D1E70: rings around who flies; they do nothing.
struct Comet {
    done: i64,
}

impl<W: Who> Flight<W> for Comet {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        (core.solid, self.done) = (false, 0);
    }

    fn hit(&self, _core: &Core<W>) -> Option<usize> {
        None
    }

    /// 0x3D26A0
    fn step(&mut self, core: &mut Core<W>) {
        core.age += 1;
        if core.state != State::Flies {
            core.shown -= core.fade;
            if core.shown <= 1e-6 {
                core.state = State::Gone;
            }
            return;
        }
        match self.done {
            2 => core.state = State::Gone,
            0 => {
                let owner = &core.owner;
                core.place = owner.reach(owner, "Center", core.start.offset);
                (core.yaw, core.pitch) = (owner.angle(), owner.tumble());
            }
            _ => core.state = State::Fades,
        }
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::Done(done) = what {
            self.done = done;
        }
        matches!(what, Tell::Done(_))
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_done").then_some(Shown::Whole(self.done))
    }
}

/// 0x3C8830: what is seen around who dashes; it does nothing.
struct Dashes<W: Who> {
    attack: W::Held,
    done: bool,
}

impl<W: Who> Flight<W> for Dashes<W> {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
    }

    fn hit(&self, _core: &Core<W>) -> Option<usize> {
        None
    }

    /// 0x3C8B90
    fn fly(&mut self, core: &mut Core<W>) {
        let owner = &core.owner;
        if self.done || !owner.is_at(&self.attack) {
            core.state = State::Gone;
            return;
        }
        core.place = owner.reach(owner, "Head", core.start.offset);
        core.from = core.place;
        if core.life <= 0.0 {
            core.state = State::Fades;
        }
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        if let Tell::Done(done) = what {
            self.done = done != 0;
        }
        matches!(what, Tell::Done(_))
    }
}

/// How many frames it goes up, how much sooner it is ready, and which of its
/// shapes it has (0x4ADEF0).
type Row = (i64, i64, &'static str);

const ROWS: [Row; 5] = [
    (10, 0, "A"),
    (12, 4, "B"),
    (8, 8, "C"),
    (4, 12, "A"),
    (6, 16, "B"),
];

/// 0x3B88B0: comes up in front, waits, and goes where the other was.
struct Rising {
    grows: i64,
    shape: &'static str,
    leaves: i64,
    ready: i64,
    phase: i64,
    time: i64,
    low: f64,
    angle: f64,
    going: Point,
}

impl Rising {
    fn new((grows, sooner, shape): Row, late: bool) -> Self {
        let leaves = if late { 20 } else { 60 };
        Self {
            grows,
            shape,
            leaves,
            ready: leaves - sooner,
            phase: 0,
            time: 0,
            low: 0.0,
            angle: 0.0,
            going: [0.0; 3],
        }
    }
}

impl<W: Who> Flight<W> for Rising {
    fn fired(&self, core: &Core<W>) -> Fired {
        let began = core.began;
        Fired {
            began,
            bone: 0,
            offset: [0.0; 3],
            tilt: 0.0,
            turned: 0.0,
        }
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.solid = false;
    }

    /// 0x3B8CE0
    fn fly(&mut self, core: &mut Core<W>) {
        if core.lost() {
            core.ends(State::Fades);
            return;
        }
        self.time += 1;
        if self.phase == 3 {
            core.fly(self.pace(core), self.turns(core));
            return;
        }
        core.from = core.place;
        if self.phase == 0 {
            core.place[1] += 1.1;
            if self.time >= self.grows {
                (self.phase, self.low, core.solid) = (1, core.place[1], true);
            }
        } else {
            if self.phase == 1 && self.time >= self.ready {
                (self.phase, self.going) = (2, core.goal());
            }
            self.angle += 5.0_f64.to_radians();
            core.place[1] = self.low + 2.0 * self.angle.sin();
        }
        if self.phase == 2 && self.time >= self.leaves {
            self.phase = 3;
            (core.pitch, core.yaw) = aimed(sub(self.going, core.place));
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_shape").then_some(Shown::Name(self.shape))
    }
}

/// 0x3C1260: under or over the opponent it turns to it.
struct Under {
    phase: i64,
    waits: i64,
    stands: bool,
}

impl<W: Who> Flight<W> for Under {
    fn fly(&mut self, core: &mut Core<W>) {
        let slower = core.slower;
        if self.stands {
            core.slower = 0.0;
        }
        core.fly(self.pace(core), self.turns(core));
        core.slower = slower;
    }

    /// 0x3C1470: first where to, and then the way.
    fn step(&mut self, core: &mut Core<W>) {
        if core.state == State::Flies {
            if self.phase == 0 {
                let [x, y, z] = sub(core.goal(), core.place);
                if length(&[x, z]) <= 4.0 {
                    (self.phase, self.stands) = (1, true);
                    core.pitch = QUARTER * if y >= 0.0 { -1.0 } else { 1.0 };
                }
            } else if self.phase == 1 {
                self.waits -= 1;
                if self.waits <= 0 {
                    (self.phase, self.stands) = (2, false);
                }
            }
        }
        steps(self, core);
    }
}

/// 0x3B7BB0: straight at the opponent, and longer the further it is.
struct Seeker {
    begin: Point,
    far: f64,
}

impl<W: Who> Flight<W> for Seeker {
    fn fired(&self, core: &Core<W>) -> Fired {
        Fired {
            turned: 0.0,
            ..Fired::of(core)
        }
    }

    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        self.begin = place;
    }

    /// 0x3B7FF0
    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
        self.far = (norm(sub(core.place, self.begin)) / 42.5).min(1.0);
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_far").then_some(Shown::Part(self.far))
    }
}

/// 0x3BE700: out of a sword; it lies flat, stands up, or both cross.
struct Wave {
    way: i64,
}

impl<W: Who> Flight<W> for Wave {
    fn turns(&self, core: &Core<W>) -> (f64, f64) {
        let (turns, slowly) = (core.data.turns, core.data.turns * (1.0 / 6.0));
        match self.way {
            0 => (slowly, turns),
            1 => (turns, slowly),
            _ => (turns, turns),
        }
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_way").then_some(Shown::Whole(self.way))
    }
}

/// 0x3BEF70: at where the opponent was when the move began.
struct Past;

impl<W: Who> Flight<W> for Past {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.yaw = aimed(sub(core.goal(), core.place)).1;
    }
}

/// 0x3C3DC0, 0x3C3F90: in a bow to where the opponent was.
struct Bent {
    bend: f64,
    faster: f64,
}

impl<W: Who> Flight<W> for Bent {
    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed * self.faster
    }

    fn rise(&self, core: &Core<W>) -> usize {
        core.level + usize::from(!core.hit_before)
    }

    fn fly(&mut self, core: &mut Core<W>) {
        const LESS: f64 = 0.0013962634; // 0x4FC728, in a frame
        core.yaw += self.bend;
        self.bend = (self.bend.abs() - LESS).max(0.0).copysign(self.bend);
        core.fly(self.pace(core), self.turns(core));
    }
}

/// How four of them part: up or down, and to the side, in degrees.
const ASIDE: [(f64, f64); 4] = [(45.0, 0.0), (0.0, 45.0), (-45.0, 0.0), (0.0, -45.0)];

/// 0x3D6CB0, 0x3D6550: turned aside at first, and straight again.
struct Splinter {
    course: (f64, f64),
    aside: (f64, f64),
}

impl<W: Who> Flight<W> for Splinter {
    fn fly(&mut self, core: &mut Core<W>) {
        let left = (1.0 - core.age as f64 / 30.0).max(0.0);
        core.pitch = self.course.0 + self.aside.0.to_radians() * left;
        core.yaw = self.course.1 + self.aside.1.to_radians() * left;
        core.fly(self.pace(core), self.turns(core));
    }
}

/// 0x3D4480, 0x3D53E0: into four, at a word or at its end.
struct Splits {
    burst: Record,
}

impl Splits {
    const SEEN: &'static str = "eff/e11/e11316";
}

impl<W: Who> Flight<W> for Splits {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.flare(Self::SEEN, 1, true);
    }

    /// 0x3D6060
    fn fly(&mut self, core: &mut Core<W>) {
        const LIGHT_OR_HEAVY: u32 = 0x140;
        if core.owner.presses(LIGHT_OR_HEAVY) {
            (core.from, core.state) = (core.place, State::Fades);
        } else {
            core.fly(self.pace(core), self.turns(core));
        }
        if core.state != State::Fades {
            return;
        }
        core.solid = false;
        core.flare(Self::SEEN, 0, false);
        for index in 0..4 {
            let start = core.same_look(core.began + 1);
            let more = More {
                index: Some(index),
                course: (core.pitch, core.yaw),
                ..More::default()
            };
            core.leave("c_splinter", Some(self.burst), start, more);
        }
        core.owner.sound_far(32, false);
    }
}

/// 0x3DB590, 0x3DBB50: spins, and follows to the sides or up and down.
struct Ring {
    heavy: bool,
    long: f64,
    time: i64,
}

impl<W: Who> Flight<W> for Ring {
    fn fly(&mut self, core: &mut Core<W>) {
        self.long = (self.long + 0.025).min(1.25);
        self.time -= 1;
        if self.time <= 0 {
            self.time = 15;
            core.owner.sound_far(22, false);
        }
        let way = sub(core.goal(), core.place);
        if length(&[way[0], way[2]]) >= NEAR {
            let ((pitch, yaw), data) = (aimed(way), core.data);
            if self.heavy {
                core.pitch = follow(core.pitch, pitch, data.turns, data.widest);
            } else {
                core.yaw = follow(core.yaw, yaw, data.turns, data.widest);
            }
        }
        core.fly(self.pace(core), self.turns(core));
    }

    /// 0x3DB720: it is as wide as it is long, on one axis.
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let (far, pitch, yaw) = (6.0 * self.long, core.pitch, core.yaw);
        let side = if self.heavy {
            let steep = pitch.sin();
            [steep * yaw.sin(), pitch.cos(), steep * yaw.cos()]
        } else {
            [yaw.cos(), 0.0, -yaw.sin()]
        };
        let mut pieces = core.pieces();
        for far in [far, -far] {
            pieces.push((core.place, add(core.place, side, far)));
        }
        pieces
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_heavy" => Some(Shown::Is(self.heavy)),
            "m_long" => Some(Shown::Part(self.long)),
            _ => None,
        }
    }
}

/// 0x3C1780, 0x3C1FB0: turns to the opponent when it is called again.
struct Called {
    eager: bool,
    steered: bool,
    /// So many frames at its first speed.
    fast: f64,
    call: bool,
    turning: bool,
    left: i64,
    speed: f64,
    to: Point,
}

impl Called {
    const FIRST: f64 = 1.1;

    fn new(more: &More) -> Self {
        Self {
            eager: more.eager,
            steered: true,
            fast: if more.heavy { 12.0 } else { 13.0 },
            call: false,
            turning: false,
            left: 0,
            speed: Self::FIRST,
            to: [0.0; 3],
        }
    }

    fn turn<W: Who>(&mut self, core: &mut Core<W>) {
        let by = 14.0_f64.to_radians(); // 0x4FC708
        let (pitch, yaw) = aimed(sub(self.to, core.place));
        self.left -= 1;
        let mut done = self.left < 0;
        if done {
            (core.pitch, core.yaw) = (pitch, yaw);
        } else {
            for (way, wanted) in [(&mut core.pitch, pitch), (&mut core.yaw, yaw)] {
                let mut off = remainder(wanted - *way);
                done = off.abs() < by; // the last one says so
                if !done {
                    off = if off > 0.0 { by } else { -by };
                }
                *way = remainder(*way + off);
            }
        }
        if done {
            (self.call, self.turning) = (false, false);
        }
    }
}

impl<W: Who> Flight<W> for Called {
    fn fly(&mut self, core: &mut Core<W>) {
        if self.call && !self.turning {
            (self.turning, self.left) = (true, 20);
            (self.to, core.life) = (core.goal(), core.data.life);
            self.speed = Self::FIRST * if self.eager { 1.4 } else { 1.0 };
        }
        if self.turning {
            self.turn(core);
        }
        if core.life <= core.data.life - self.fast {
            self.speed = (self.speed - 0.0423077).max(0.6);
        }
        let held = core.owner.steers();
        if self.steered && held & UP_OR_DOWN != 0 {
            core.steer(held);
        }
        core.follow(self.turns(core));
        core.goes(self.pace(core));
        if core.life <= 0.0 {
            core.ends(State::Fades);
        }
    }

    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed * self.speed
    }

    fn tell(&mut self, _core: &mut Core<W>, what: Tell) -> bool {
        match what {
            Tell::Call => self.call = true,
            Tell::Steered(steered) => self.steered = steered,
            _ => return false,
        }
        true
    }

    fn shown(&self, core: &Core<W>, name: &str) -> Option<Shown> {
        match name {
            "m_call" => Some(Shown::Is(self.call)),
            "m_eager" => Some(Shown::Is(self.eager)),
            "m_pace" => Some(Shown::Part(self.pace(core))),
            _ => None,
        }
    }
}

/// What a wind does besides flying on.
#[derive(Clone, Copy, PartialEq)]
enum Does {
    Nothing,
    Called,
    Joins,
}

/// 0x3BC2F0: a wind that a light one speeds up, and a heavy one slows.
struct Gust {
    heavy: bool,
    burst: Option<Record>,
    does: Does,
    phase: i64,
    fast: f64,
}

impl Gust {
    fn new<W: Who>(core: &Core<W>, more: &More) -> Self {
        Self {
            heavy: more.heavy,
            burst: more.burst,
            does: Does::Nothing,
            phase: 0,
            fast: core.data.speed,
        }
    }

    fn does<W: Who>(&mut self, core: &mut Core<W>, what: Does) {
        (self.does, self.phase, core.from) = (what, 0, core.place);
        if what == Does::Called {
            self.fast = 0.0;
        }
    }

    /// 0x3BC950: four frames later it is another one.
    fn bursts<W: Who>(&mut self, core: &mut Core<W>) {
        core.from = core.place;
        self.phase += 1;
        if self.phase >= 4 {
            core.ends(State::Gone);
            let start = Start {
                look: Some("e10311".to_owned()),
                ..core.same_look(3)
            };
            core.leave("c_twister", self.burst, start, More::default());
            core.owner.sound_far(7, true);
        }
    }

    /// 0x3BCAF0: waits, and then into the one that stands there.
    fn joins<W: Who>(&mut self, core: &mut Core<W>, eye: Option<Point>) {
        core.from = core.place;
        let way = eye.map(|eye| sub(eye, core.place));
        if way.is_some_and(|way| norm(way) < 10.0) {
            core.owner.grow_eye(); // 0x4FC6B8
            core.ends(State::Fades);
            return;
        }
        if self.phase == 0 {
            self.fast = 0.0;
        }
        self.phase += 1;
        if self.phase >= 10 {
            let (step, widest) = if self.phase == 10 {
                (TAU, TAU)
            } else {
                (core.data.turns, core.data.widest)
            };
            if let Some(way) = way.filter(|way| length(&[way[0], way[2]]) >= NEAR) {
                let (pitch, yaw) = aimed(way);
                core.pitch = follow(core.pitch, pitch, step, widest);
                core.yaw = follow(core.yaw, yaw, step, widest);
            }
            if self.phase == 10 {
                self.fast = 0.8;
            } else {
                core.place = add(core.place, core.ahead(), self.fast * core.slower);
            }
        }
        if core.life <= 0.0 {
            core.ends(State::Fades);
        }
    }
}

impl<W: Who> Flight<W> for Gust {
    /// 0x3BCEC0
    fn fly(&mut self, core: &mut Core<W>) {
        if self.does == Does::Called {
            self.bursts(core);
            return;
        }
        if core.owner.waves() {
            self.does(core, Does::Called); // 0x3BC890, 0x3BCAF0
            return;
        }
        let eye = core.owner.eye();
        if self.does == Does::Joins {
            self.joins(core, eye);
            return;
        }
        let (change, end) = if self.heavy {
            (-0.07, 0.3)
        } else {
            (0.02, 1.2)
        };
        self.fast += change;
        if (end - self.fast) * change <= 0.0 {
            self.fast = end;
        }
        if eye.is_some() {
            self.does(core, Does::Joins);
        } else {
            core.fly(self.fast, self.turns(core));
        }
    }

    fn pace(&self, _core: &Core<W>) -> f64 {
        self.fast
    }
}

/// 0x3C4450: a wind that comes to stand, and others make it larger.
struct Eye {
    fast: f64,
    large: f64,
    wound: i64,
}

impl<W: Who> Flight<W> for Eye {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
        core.owner.sound_far(6, true);
    }

    fn pace(&self, _core: &Core<W>) -> f64 {
        self.fast
    }

    /// 0x3C5AE0
    fn fly(&mut self, core: &mut Core<W>) {
        self.fast = (self.fast - 0.07).max(0.0);
        core.fly(self.fast, self.turns(core));
    }

    fn tell(&mut self, core: &mut Core<W>, what: Tell) -> bool {
        match what {
            Tell::End if core.is_out() => core.ends(State::Fades),
            // 0x3C4B40
            Tell::Grow if self.wound < 4 => {
                self.wound += 1;
                if core.count > 0 {
                    core.count += 1;
                    self.large += 0.2;
                    core.size = [self.large; 3];
                }
            }
            _ => return false,
        }
        true
    }

    /// 0x3C49F0: where it is, and higher up a wider one.
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        let (mut pieces, up) = (core.pieces(), [0.0, 12.0 * self.large, 0.0]);
        pieces.extend(core.pieces().iter().map(|&(a, b)| (sum(a, up), sum(b, up))));
        pieces
    }

    fn radii(&self, core: &Core<W>) -> Vec<f64> {
        let wide = core.data.wide * self.large;
        vec![wide, 1.7 * wide]
    }

    fn shown(&self, _core: &Core<W>, name: &str) -> Option<Shown> {
        (name == "m_wound").then_some(Shown::Whole(self.wound))
    }
}

/// 0x3C6890: a tall one, where a flying one was when she waved.
struct Twister;

impl<W: Who> Flight<W> for Twister {
    /// 0x3C6B10
    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        vec![(sum(core.place, [0.0, 85.0, 0.0]), core.place)]
    }
}

/// Of a loaded shot, by up and down.
pub(super) fn beside(aside: i64) -> f64 {
    match aside {
        1 => PI / 6.0,
        2 => -PI / 6.0,
        _ => 0.0,
    }
}

/// How far ahead and how much higher a ball is.
pub(super) fn ball(place: Point, way: Point, far: f64, part: f64, up: f64) -> Piece {
    let ball = sum(add_scaled(place, way, far, part), [0.0, up, 0.0]);
    (ball, ball)
}

fn add_scaled(place: Point, way: Point, far: f64, part: f64) -> Point {
    sum(place, scaled(scaled(way, far), part))
}
