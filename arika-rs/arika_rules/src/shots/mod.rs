//! Shots of special moves, after the class at 0x4F5160 of the EU-beta ELF.
//!
//! A shot starts at a bone, looks up or down at the opponent, and flies on. By
//! its record it can be steered with up and down, turn after the opponent, or
//! hit more than once: then it does nothing for some frames after each hit.
//! Each kind has a `Flight`. What a shot looks like is not known here, but
//! what that depends on can be asked for by `Flight::shown`.
use std::f64::consts::{PI, TAU};

use crate::space::{add, dot, length, sub, Point};

mod bursts;
mod curves;
mod falling;
mod fields;
mod flying;
mod held;

pub use curves::{CURVES, HUES};
pub use fields::KIAI;

/// What a shot can do, in the flags of its record.
const STEERED: i64 = 0x400;
const FOLLOWS: i64 = 0x800;
/// States of a fighter.
const HIT: i64 = 36;
const THROWN: i64 = 51;
const SPECIAL: i64 = 54;
pub(crate) const UP: u32 = 1;
pub(crate) const UP_OR_DOWN: u32 = 3;
/// So close it does not turn.
pub(crate) const NEAR: f64 = 10.0;
/// What it aims at, above the feet.
pub(crate) const HIGH: f64 = 10.0;

/// What a shot asks of a fighter.
pub trait Who: Clone + Send + Sync + 'static {
    /// The script of a move, or the hits of a motion.
    type Held: Clone + Send + Sync;

    fn position(&self) -> Point;
    fn angle(&self) -> f64;
    fn tumble(&self) -> f64;
    fn state(&self) -> i64;
    fn number(&self) -> i64;
    /// Of the middle of its body above its feet.
    fn height(&self) -> f64;
    fn opponent(&self) -> Option<Self>;
    /// The buttons, and those with up and down as seen from far.
    fn held(&self) -> u32;
    fn steers(&self) -> u32;
    fn presses(&self, buttons: u32) -> bool;
    /// The move that it does now; is it still that one?
    fn attack(&self) -> Self::Held;
    fn is_at(&self, attack: &Self::Held) -> bool;
    /// Where a bone of somebody is, or a place beside it.
    fn reach(&self, of: &Self, bone: &str, offset: Point) -> Point;
    fn floor_below(&self, place: Point) -> Option<f64>;
    /// A sound of something it threw, one of its own or a common one.
    fn sound_far(&self, number: i64, own: bool);
    /// She waves her fan; where her wind stands that others may join.
    fn waves(&self) -> bool;
    fn eye(&self) -> Option<Point>;
    fn grow_eye(&self);
}

/// 72 bytes of the ELF (0x4AD490 and on), in their order.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Record {
    /// Where in the ELF.
    pub at: Option<i64>,
    pub flags: i64,
    pub speed: f64,
    /// For bodies, for other shots, and for the stage.
    pub radius: f64,
    pub wide: f64,
    pub stage: f64,
    /// The steepest aim, or none at all.
    pub cone: f64,
    pub looks: f64,
    /// How far it turns in a frame, what it does not follow, and by buttons.
    pub turns: f64,
    pub widest: f64,
    pub steers: f64,
    pub count: i64,
    pub pause: f64,
    pub life: f64,
}

impl Record {
    fn scaled(mut self, size: f64) -> Self {
        self.radius *= size;
        self.wide *= size;
        self.stage *= size;
        self
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    Starts,
    Flies,
    Hits,
    Fades,
    Ends,
    Gone,
}

/// At which hit the next ones of its motion count.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Rises {
    /// At the last of several.
    Last,
    /// Once it met a body or the stage.
    First,
    Never,
}

/// An effect where a shot is, which may go along with it.
#[derive(Clone, Debug)]
pub struct Flare {
    pub name: String,
    /// Where, turned how to the side and up, and how large; or along.
    pub lies: Option<(Point, f64, f64, f64)>,
    pub group: i64,
    pub then: Option<i64>,
}

/// How a shot begins.
#[derive(Clone, Debug, Default)]
pub struct Start {
    pub bone: i64,
    pub offset: Point,
    /// Which hit of its motion it is.
    pub level: usize,
    /// Its model.
    pub look: Option<String>,
    /// How far aside, and how steep, if it does not aim itself.
    pub turn: f64,
    pub pitch: Option<f64>,
    /// How it turns about its axes in a frame, in degrees.
    pub spin: Point,
}

/// What only some kinds are begun with.
#[derive(Clone, Debug, Default)]
pub struct More {
    pub heavy: bool,
    pub golden: bool,
    pub eager: bool,
    pub hovers: bool,
    pub late: bool,
    pub side: bool,
    pub goes_on: bool,
    pub button: u32,
    pub index: Option<i64>,
    pub held: i64,
    pub way: i64,
    pub aside: i64,
    pub waits: Option<i64>,
    pub lasts: Option<i64>,
    pub power: f64,
    pub scale: Option<f64>,
    pub far: f64,
    pub bend: f64,
    pub faster: Option<f64>,
    pub yaw: Option<f64>,
    pub course: (f64, f64),
    pub goal: Option<Point>,
    pub light: Option<String>,
    /// What it is like later, or what comes after it.
    pub back: Option<Record>,
    pub thrown: Option<Record>,
    pub burst: Option<Record>,
    pub falls: Option<Record>,
    pub burns: Option<Record>,
    pub records: Option<[Record; 2]>,
}

/// What its thrower tells a shot.
#[derive(Clone, Copy, Debug)]
pub enum Tell {
    /// Go off, go on, or come back.
    Told(bool),
    Call,
    Done(i64),
    /// Up and down turn it, as long as the move goes on.
    Steered(bool),
    Phase(i64),
    Grows(bool),
    /// One of a row leaves now.
    Leaves(bool),
    Charge,
    LetFly,
    LetGo(f64),
    Throw,
    Send(Record, (f64, f64)),
    /// Up or down, to the side, and how long it was held.
    SendGlobe(Record, (f64, f64), f64),
    Leave,
    Grow,
    End,
    CarryFist,
}

/// What can be asked of a shot, to draw it or to go on.
#[derive(Clone, Debug)]
pub enum Shown {
    Nothing,
    Whole(i64),
    Part(f64),
    Is(bool),
    Name(&'static str),
    Numbers(Vec<f64>),
    Places(Vec<Point>),
    /// Names, and by curves the turn, the size and how clear.
    Parts(Vec<(&'static [&'static str], [Option<f64>; 3])>),
    /// From when, how large, its colour, and whether that is over.
    Glows(Vec<(i64, f64, [f64; 4], bool)>),
}

/// From where to where a part of a shot hits in this frame.
pub type Piece = (Point, Point);

/// What all shots have.
pub struct Core<W: Who> {
    pub owner: W,
    pub target: W,
    /// Whom it follows.
    aim: W,
    /// A place that it goes for instead.
    spot: Option<Point>,
    pub number: i64,
    pub data: Record,
    pub hits: W::Held,
    /// How many those are.
    pub hit_count: usize,
    pub level: usize,
    pub began: usize,
    pub start: Start,
    pub pitch: f64,
    pub yaw: f64,
    pub tilt: f64,
    pub turned: f64,
    /// For the picture; some do not turn like they fly.
    faced: Option<f64>,
    pub aims: bool,
    pub spin: Point,
    pub age: i64,
    hit_before: bool,
    pub after: Vec<Shot<W>>,
    pub flares: Vec<Flare>,
    pub life: f64,
    pub count: i64,
    /// These stay when the record changes.
    pub flags: i64,
    pub state: State,
    pub solid: bool,
    wait: f64,
    spent: bool,
    firm: bool,
    /// So long the stage is not met.
    pub deaf: i64,
    slower: f64,
    pub shown: f64,
    pub size: Point,
    pub placed: bool,
    pub place: Point,
    pub from: Point,
    fade: f64,
    /// It goes on after its last hit.
    stays: bool,
    rises: Rises,
}

/// 0x3DC330: the numbers as they are, so not across half a turn.
pub fn follow(angle: f64, wanted: f64, step: f64, widest: f64) -> f64 {
    if (wanted - angle).abs() > widest {
        return angle;
    }
    let way = (wanted - angle) % TAU;
    if way.abs() <= step {
        return wanted;
    }
    angle
        + if way.rem_euclid(TAU) < PI {
            step
        } else {
            -step
        }
}

/// How steep that way is, and its angle.
fn aimed([x, y, z]: Point) -> (f64, f64) {
    ((-y).atan2(length(&[x, z])), x.atan2(z))
}

fn norm(way: Point) -> f64 {
    dot(way, way).sqrt()
}

fn scaled(way: Point, by: f64) -> Point {
    way.map(|part| part * by)
}

impl<W: Who> Core<W> {
    fn new(owner: W, target: W, data: Record, hits: (W::Held, usize), start: Start) -> Self {
        let (number, yaw) = (owner.number(), owner.angle() + start.turn);
        let pitch = start.pitch.unwrap_or(0.0);
        Self {
            aim: target.clone(),
            owner,
            target,
            spot: None,
            number,
            hits: hits.0,
            hit_count: hits.1,
            level: start.level,
            began: start.level,
            pitch,
            yaw,
            tilt: pitch,
            turned: start.turn,
            faced: None,
            aims: data.cone != 0.0 && start.pitch.is_none(),
            spin: start.spin,
            age: 0,
            hit_before: false,
            after: Vec::new(),
            flares: Vec::new(),
            life: data.life,
            count: data.count,
            flags: data.flags,
            state: State::Starts,
            solid: true,
            wait: 0.0,
            spent: false,
            firm: false,
            deaf: 0,
            slower: 1.0,
            shown: 1.0,
            size: [data.looks; 3],
            placed: false,
            place: [0.0; 3],
            from: [0.0; 3],
            fade: 0.1,
            stays: false,
            rises: Rises::Last,
            start,
            data,
        }
    }

    /// 0x389B10
    fn flare(&mut self, name: &str, group: i64, along: bool) {
        let lies = (!along).then(|| self.lies());
        self.flares.push(Flare {
            name: name.to_owned(),
            lies,
            group,
            then: None,
        });
    }

    pub fn lies(&self) -> (Point, f64, f64, f64) {
        match self.faced {
            Some(yaw) => (self.place, yaw, 0.0, 1.0),
            None => (self.place, self.yaw, self.pitch, self.size[0]),
        }
    }

    /// 0x3D1C90
    pub fn starts(&mut self, place: Point) {
        let [x, _, z] = self.owner.position();
        (self.place, self.from, self.placed) = (place, [x, place[1], z], true);
        if self.aims {
            let (there, goal) = (self.there(), self.goal()); // 0x3D1280
            let (way_x, rise, way_z) = (there[0] - x, goal[1] - place[1], there[2] - z);
            let steep = (-rise).atan2(length(&[way_x, way_z]).max(5.0));
            self.pitch = steep.clamp(-self.data.cone, self.data.cone);
        }
        self.state = State::Flies;
    }

    pub fn there(&self) -> Point {
        self.spot.unwrap_or_else(|| self.target.position())
    }

    pub fn goal(&self) -> Point {
        self.spot.unwrap_or_else(|| {
            let [x, y, z] = self.aim.position();
            [x, y - self.aim.height() + HIGH, z]
        })
    }

    pub fn ahead(&self) -> Point {
        let flat = self.pitch.cos();
        [
            flat * self.yaw.sin(),
            -self.pitch.sin(),
            flat * self.yaw.cos(),
        ]
    }

    /// 0x3BD190: up or down, and to the side.
    pub fn aims_within(&self, cone: f64) -> (f64, f64) {
        let (pitch, yaw) = aimed(sub(self.goal(), self.place));
        (pitch.clamp(-cone, cone), yaw)
    }

    /// 0x3CC2E0: at the opponent; returns which way that is.
    pub fn aim_at_target(&mut self) -> f64 {
        (self.pitch, self.yaw) = aimed(sub(self.there(), self.place));
        self.yaw
    }

    /// 0x3B6DF0
    fn fly(&mut self, pace: f64, turns: (f64, f64)) {
        let held = if self.flags & STEERED != 0 {
            self.owner.steers()
        } else {
            0
        };
        if held & UP_OR_DOWN != 0 && self.state != State::Hits {
            self.steer(held);
        } else if self.flags & FOLLOWS != 0 && held & UP_OR_DOWN == 0 {
            self.follow(turns);
        }
        self.goes(pace);
        if self.life <= 0.0 {
            self.ends(State::Fades);
        }
    }

    /// 0x3D1350
    fn steer(&mut self, held: u32) {
        self.yaw += self.data.steers * if held & UP != 0 { 1.0 } else { -1.0 };
    }

    fn goes(&mut self, pace: f64) {
        if self.age > 1 {
            self.from = self.place;
        }
        self.place = add(self.place, self.ahead(), pace * self.slower);
    }

    /// 0x3D1070
    fn follow(&mut self, (rises, turns): (f64, f64)) {
        let way = sub(self.goal(), self.place);
        if length(&[way[0], way[2]]) >= NEAR {
            let ((pitch, yaw), widest) = (aimed(way), self.data.widest);
            self.pitch = follow(self.pitch, pitch, rises, widest);
            self.yaw = follow(self.yaw, yaw, turns, widest);
        }
    }

    /// It is over, and does nothing from now on.
    fn ends(&mut self, state: State) {
        (self.state, self.solid) = (state, false);
    }

    fn is_out(&self) -> bool {
        matches!(self.state, State::Flies | State::Hits)
    }

    /// Who threw it was hit, or is held.
    fn lost(&self) -> bool {
        matches!(self.owner.state(), HIT | THROWN)
    }

    /// The hit after this one.
    fn rise(&self) -> usize {
        let more = match self.rises {
            Rises::Last => 2 <= self.data.count && self.data.count == self.count,
            Rises::First => self.firm && !self.hit_before,
            Rises::Never => false,
        };
        self.level + usize::from(more)
    }

    /// One more at the first of its hits.
    fn rise_at_first(&self) -> usize {
        self.level + usize::from(self.count == self.data.count)
    }

    fn hit(&self, level: usize) -> Option<usize> {
        (!self.spent && level < self.hit_count).then_some(level)
    }

    /// 0x3CFA20: whom it hurt last is not hurt again.
    pub fn touch(&mut self) {
        self.spent = self.stays && self.count <= 1;
    }

    fn pieces(&self) -> Vec<Piece> {
        if self.placed {
            vec![(self.from, self.place)]
        } else {
            Vec::new()
        }
    }

    /// One that begins where this one is, with the same hits.
    fn leave(&mut self, kind: &'static str, data: Option<Record>, start: Start, more: More) {
        let start = Start {
            bone: self.start.bone,
            ..start
        };
        let hits = (self.hits.clone(), self.hit_count);
        let (owner, target) = (self.owner.clone(), self.owner_target());
        let data = data.unwrap_or(self.data);
        if let Some(shot) = Shot::new(kind, owner, target, data, hits, start, more) {
            self.after.push(shot);
        }
    }

    fn owner_target(&self) -> W {
        self.owner.opponent().unwrap_or_else(|| self.target.clone())
    }

    /// The same model, lying flat.
    fn same_look(&self, level: usize) -> Start {
        Start {
            level,
            look: self.start.look.clone(),
            pitch: Some(0.0),
            ..Start::default()
        }
    }
}

/// How one kind of shots flies.
pub trait Flight<W: Who>: Send + Sync {
    fn start(&mut self, core: &mut Core<W>, place: Point) {
        core.starts(place);
    }

    fn step(&mut self, core: &mut Core<W>) {
        steps(self, core);
    }

    fn fly(&mut self, core: &mut Core<W>) {
        core.fly(self.pace(core), self.turns(core));
    }

    fn pace(&self, core: &Core<W>) -> f64 {
        core.data.speed
    }

    /// How fast it follows up and down, and to the sides.
    fn turns(&self, core: &Core<W>) -> (f64, f64) {
        (core.data.turns, core.data.turns)
    }

    fn meet(&mut self, core: &mut Core<W>, stage: bool, body: bool) {
        meets(self, core, stage, body);
    }

    fn rise(&self, core: &Core<W>) -> usize {
        core.rise()
    }

    fn hit(&self, core: &Core<W>) -> Option<usize> {
        core.hit(core.level)
    }

    fn pieces(&self, core: &Core<W>) -> Vec<Piece> {
        core.pieces()
    }

    /// How wide each piece is, if that is not what the record says.
    fn radii(&self, _core: &Core<W>) -> Vec<f64> {
        Vec::new()
    }

    /// Whether the next one has to wait for it.
    fn busy(&self, core: &Core<W>) -> bool {
        core.state != State::Gone
    }

    /// What of a shot is told apart when it begins: the record, the hit, the
    /// bone, the offset, and how it is turned up and to the side.
    fn fired(&self, core: &Core<W>) -> Fired {
        Fired::of(core)
    }

    fn tell(&mut self, _core: &mut Core<W>, _what: Tell) -> bool {
        false
    }

    fn shown(&self, _core: &Core<W>, _name: &str) -> Option<Shown> {
        None
    }
}

/// See `Flight::fired`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Fired {
    pub began: usize,
    pub bone: i64,
    pub offset: Point,
    pub tilt: f64,
    pub turned: f64,
}

impl Fired {
    fn of<W: Who>(core: &Core<W>) -> Self {
        Self {
            began: core.began,
            bone: core.start.bone,
            offset: core.start.offset,
            tilt: core.tilt,
            turned: core.turned,
        }
    }
}

/// 0x3D0D70
fn steps<W: Who>(flight: &mut (impl Flight<W> + ?Sized), core: &mut Core<W>) {
    core.age += 1;
    match core.state {
        State::Flies | State::Hits => {
            flight.fly(core);
            if core.state == State::Hits {
                core.wait -= 1.0; // 0x3B6C80
                if core.wait <= 0.0 {
                    (core.state, core.solid, core.slower) = (State::Flies, true, 1.0);
                }
            }
        }
        State::Fades => {
            core.shown -= core.fade;
            if core.shown <= 1e-6 {
                core.state = State::Gone;
            }
        }
        State::Ends => core.state = State::Gone,
        State::Starts | State::Gone => {}
    }
    core.life -= 1.0;
}

/// 0x3B6BE0, 0x3DF930: a body, the stage, or else a blow or shot.
fn meets<W: Who>(
    flight: &mut (impl Flight<W> + ?Sized),
    core: &mut Core<W>,
    stage: bool,
    body: bool,
) {
    core.firm = stage || body;
    core.level = flight.rise(core);
    core.hit_before = core.hit_before || core.firm || core.rises == Rises::Last;
    core.count -= 1;
    core.solid = false;
    if core.count > 0 {
        (core.state, core.wait) = (State::Hits, core.data.pause);
        core.slower = if stage { 0.0 } else { 0.1 };
    } else if core.stays {
        core.solid = true; // 0x3DC620
    } else {
        core.state = State::Ends;
    }
}

/// One that flies.
pub struct Shot<W: Who> {
    pub kind: &'static str,
    pub core: Core<W>,
    flight: Box<dyn Flight<W>>,
}

impl<W: Who> Shot<W> {
    /// None if there is no such kind, or if something it needs is missing.
    pub fn new(
        kind: &str,
        owner: W,
        target: W,
        data: Record,
        hits: (W::Held, usize),
        start: Start,
        more: More,
    ) -> Option<Self> {
        let mut core = Core::new(owner, target, data, hits, start);
        let (kind, flight) = flying::of(kind, &mut core, &more)
            .or_else(|| bursts::of(kind, &mut core, &more))
            .or_else(|| fields::of(kind, &mut core, &more))
            .or_else(|| held::of(kind, &mut core, &more))
            .or_else(|| falling::of(kind, &mut core, &more))?;
        Some(Self { kind, core, flight })
    }

    pub fn start(&mut self, place: Point) {
        self.flight.start(&mut self.core, place);
    }

    pub fn step(&mut self) {
        self.flight.step(&mut self.core);
    }

    pub fn meet(&mut self, stage: bool, body: bool) {
        self.flight.meet(&mut self.core, stage, body);
    }

    /// Which hit of its motion it is now.
    pub fn hit(&self) -> Option<usize> {
        self.flight.hit(&self.core)
    }

    pub fn pieces(&self) -> Vec<Piece> {
        self.flight.pieces(&self.core)
    }

    pub fn radii(&self) -> Vec<f64> {
        self.flight.radii(&self.core)
    }

    pub fn busy(&self) -> bool {
        self.flight.busy(&self.core)
    }

    pub fn fired(&self) -> Fired {
        self.flight.fired(&self.core)
    }

    /// Tell it something; did that do anything?
    pub fn tell(&mut self, what: Tell) -> bool {
        self.flight.tell(&mut self.core, what)
    }

    pub fn shown(&self, name: &str) -> Option<Shown> {
        self.flight.shown(&self.core, name)
    }
}

/// All that there are.
pub const KINDS: [&str; 74] = [
    "c_barrier",
    "c_beamlet",
    "c_bent",
    "c_big_bang",
    "c_big_burst",
    "c_blade",
    "c_blown",
    "c_bomb",
    "c_breath",
    "c_bursts",
    "c_called",
    "c_charged",
    "c_circler",
    "c_column",
    "c_comet",
    "c_corner",
    "c_crater",
    "c_cross",
    "c_dashes",
    "c_disc",
    "c_drill",
    "c_eye",
    "c_falling",
    "c_field",
    "c_fire",
    "c_first",
    "c_flash_down",
    "c_gale",
    "c_globe",
    "c_grows",
    "c_guided",
    "c_gust",
    "c_house",
    "c_howl",
    "c_kiai",
    "c_lance",
    "c_late",
    "c_left_behind",
    "c_lengthens",
    "c_loaded",
    "c_lob",
    "c_lump",
    "c_mine",
    "c_outburst",
    "c_past",
    "c_pillar",
    "c_print",
    "c_pulses",
    "c_ray",
    "c_returns",
    "c_ring",
    "c_rises",
    "c_scatters",
    "c_seeker",
    "c_set_off",
    "c_shell",
    "c_shell_burst",
    "c_shot",
    "c_shout",
    "c_shouted",
    "c_spat",
    "c_sphere",
    "c_spirit",
    "c_spit",
    "c_splash",
    "c_splinter",
    "c_splits",
    "c_stalks",
    "c_strewn",
    "c_tall_burst",
    "c_twister",
    "c_under",
    "c_wave",
    "c_whip",
];

type Made<W> = Option<(&'static str, Box<dyn Flight<W>>)>;

fn made<W: Who>(kind: &'static str, flight: impl Flight<W> + 'static) -> Made<W> {
    Some((kind, Box::new(flight)))
}

#[cfg(test)]
pub(crate) mod tests {
    use std::sync::{Arc, Mutex};

    use super::*;
    use crate::space::sum;

    /// Two who stand there, and what one of them was heard to do.
    #[derive(Clone)]
    struct Stands {
        place: Point,
        other: Point,
        sounds: Arc<Mutex<Vec<i64>>>,
    }

    impl Who for Stands {
        type Held = ();

        fn position(&self) -> Point {
            self.place
        }

        fn angle(&self) -> f64 {
            0.0
        }

        fn tumble(&self) -> f64 {
            0.0
        }

        fn state(&self) -> i64 {
            SPECIAL
        }

        fn number(&self) -> i64 {
            1
        }

        fn height(&self) -> f64 {
            10.0
        }

        fn opponent(&self) -> Option<Self> {
            Some(Self {
                place: self.other,
                other: self.place,
                sounds: self.sounds.clone(),
            })
        }

        fn held(&self) -> u32 {
            0
        }

        fn steers(&self) -> u32 {
            0
        }

        fn presses(&self, _buttons: u32) -> bool {
            false
        }

        fn attack(&self) {}

        fn is_at(&self, _attack: &()) -> bool {
            true
        }

        fn reach(&self, of: &Self, _bone: &str, offset: Point) -> Point {
            sum(of.place, offset)
        }

        fn floor_below(&self, _place: Point) -> Option<f64> {
            Some(0.0)
        }

        fn sound_far(&self, number: i64, _own: bool) {
            self.sounds.lock().unwrap().push(number);
        }

        fn waves(&self) -> bool {
            false
        }

        fn eye(&self) -> Option<Point> {
            None
        }

        fn grow_eye(&self) {}
    }

    /// Somebody at the middle, and an opponent 50 ahead.
    pub fn stands() -> impl Who {
        standing()
    }

    fn standing() -> Stands {
        Stands {
            place: [0.0, 10.0, 0.0],
            other: [0.0, 10.0, 50.0],
            sounds: Arc::default(),
        }
    }

    fn thrown(kind: &str) -> Option<Shot<Stands>> {
        let data = Record {
            speed: 2.0,
            radius: 2.0,
            wide: 2.0,
            stage: 4.0,
            cone: PI / 4.0,
            looks: 1.0,
            count: 1,
            pause: 4.0,
            life: 60.0,
            ..Record::default()
        };
        let more = More {
            index: Some(1),
            goal: Some([0.0, 10.0, 50.0]),
            back: Some(data),
            thrown: Some(data),
            burst: Some(data),
            falls: Some(data),
            burns: Some(data),
            ..More::default()
        };
        let one = standing();
        let other = one.opponent()?;
        Shot::new(kind, one, other, data, ((), 16), Start::default(), more)
    }

    #[test]
    fn all_of_them_fly_and_are_met() {
        for kind in KINDS {
            let mut shot = thrown(kind).unwrap_or_else(|| panic!("no {kind}"));
            assert_eq!(shot.kind, kind);
            shot.start([0.0, 10.0, 0.0]);
            for frame in 0..200 {
                shot.step();
                assert!(shot.pieces().len() < 8);
                if frame == 30 && shot.core.solid {
                    shot.meet(false, true);
                }
            }
        }
        assert!(thrown("c_nothing").is_none());
    }

    #[test]
    fn one_meets_the_opponent_and_is_gone() {
        let mut shot = thrown("c_shot").unwrap();
        shot.start([0.0, 10.0, 0.0]);
        for _ in 0..25 {
            shot.step();
        }
        assert_eq!(shot.core.place, [0.0, 10.0, 50.0]);
        shot.meet(false, true);
        assert_eq!(shot.core.state, State::Ends);
        shot.step();
        assert_eq!(shot.core.state, State::Gone);
    }

    #[test]
    fn what_bursts_leaves_something() {
        let mut shot = thrown("c_big_bang").unwrap();
        shot.start([0.0, 10.0, 0.0]);
        shot.step();
        shot.meet(true, false);
        assert_eq!(shot.core.after[0].kind, "c_big_burst");
        assert_eq!(*shot.core.owner.sounds.lock().unwrap(), [40]);
    }

    #[test]
    fn nothing_turns_across_half_a_turn() {
        assert_eq!(follow(0.0, 2.0, 0.1, 1.0), 0.0);
        assert_eq!(follow(0.0, 0.05, 0.1, 1.0), 0.05);
        assert_eq!(follow(0.0, -0.5, 0.1, 1.0), -0.1);
    }
}
