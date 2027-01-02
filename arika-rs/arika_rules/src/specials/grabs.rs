//! Moves that take hold of the opponent and do something long to it.
use std::f64::consts::{FRAC_PI_4, PI};
use std::sync::{Arc, Mutex};

use super::{
    along, begins_super, shared, slot_of, AT_FEET, BLOWS, DEGREE, FOR_SUPERS, HEAD, RECORD,
};
use crate::actor::{Actor, Channel, Face, News, Shot, With};
use crate::buttons::{DOWN, UP};
use crate::grip::{Grip, BOUNCES, HELD, THROWN};
use crate::hits::lands_first;
use crate::script::frame;
use crate::space::length;

/// States.
const STANDS: i64 = 0;
const FALLS: i64 = 35;
const GUARDED: i64 = 44;
/// Reactions: in a ball until the floor, and as if sent down, with a ring.
const CAGED: i64 = 21;
const SLAMMED: i64 = 28;
/// How whoever lands hard stays down.
const FLAT: i64 = 19;

pub fn has(kind: i64) -> bool {
    matches!(kind, 48 | 68 | 83 | 137 | 143 | 150)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        48 => driver(one, heavy).await,
        68 => cage(one).await,
        83 => juggle(one, heavy).await,
        137 => giant(one).await,
        143 => finishing_burst(one, heavy).await,
        150 => pile_driver(one).await,
        _ => {}
    }
}

/// One of the films for a throw, by the side that the fighter is on.
fn film(one: &impl Actor, number: i64) {
    one.tell(News::Film(number + i64::from(one.is_mirrored())));
}

/// Play `step` in each frame until the hand holds somebody, which `takes`
/// what it returns then. The frame of that is the first of what follows.
async fn reach<A: Actor, T: Send + 'static>(
    one: &A,
    takes: impl Fn(&A) -> T + Send + Sync + 'static,
    mut step: impl FnMut() + Send,
) -> T {
    let got = Arc::new(Mutex::new(None));
    let holds = got.clone();
    one.on_catch(
        &[],
        Box::new(move |one| {
            let taken = takes(one);
            *shared(&holds) = Some(taken);
        }),
    );
    loop {
        frame().await;
        let taken = shared(&got).take();
        if let Some(taken) = taken {
            return taken;
        }
        step();
    }
}

/// What the hits of four moves do: hold it in front (0x30D180).
fn hold<A: Actor>(
    one: &A,
    slot: i64,
    (mine, its): (usize, usize),
    far: Option<f64>,
    safe: bool,
) -> Grip<A> {
    let two = one.other();
    one.forget_hand();
    one.face();
    let mut grip = Grip::new(one.clone());
    grip.slot = slot;
    if let Some(far) = far {
        grip.in_front(far);
    }
    two.halt();
    two.enter(HELD);
    two.face();
    grip.mine_next(mine, 0.02);
    grip.its_next(its, 0.02);
    grip.careful(true);
    if safe {
        grip.guard(true);
    }
    film(one, 6);
    grip
}

/// Up in the air and down on the head (0x20BFB0, 0x20C4D0, 0x20D420).
///
/// The first time one, the second time two and the third time three.
struct Driver<A> {
    grip: Grip<A>,
    times: i64,
}

// How fast they go up, and come down; a stop for each of the throws
// (0x4F8294 to 0x4F82E0).
const LIFTS: f64 = 2.9;
const PULLS: f64 = -0.11;

impl<A: Actor> Driver<A> {
    /// 0x20E320
    fn take(me: &A, slot: i64) -> Self {
        me.forget_hand();
        let mut grip = Grip::new(me.clone());
        (grip.slot, grip.spins) = (slot, true);
        grip.begin(4, 1, 5.6, 0.1, false);
        grip.careful(true);
        grip.it.set_unwalled(true);
        me.sound(42, Channel::Common);
        let mut times = 0;
        if grip.it.health() > 0 {
            times = me.drivers();
            me.set_drivers((times + 1) % 3);
        }
        Self { grip, times }
    }

    fn up(one: &A, speed: f64) {
        one.set_speed([0.0, speed, 0.0]);
        one.set_pull([0.0, PULLS, 0.0]);
    }

    /// The other one goes up first, a bit further back.
    fn tosses(&self, along: f64, up: f64, its_blend: f64, sound: i64) {
        let (me, it) = (&self.grip.me, &self.grip.it);
        me.sound(sound, Channel::Common);
        me.shake(1, 1.0); // 0x2F03F0
        let [x, _, z] = me.toward_opponent(None);
        it.set_speed([along * x, up, along * z]);
        it.set_pull([0.0, -0.08, 0.0]);
        self.grip.its(18, its_blend);
        it.set_careful(true);
    }

    /// 0x20E0E0: let go, straight down on the floor.
    fn drops(&mut self, loud: i64) {
        let it = &self.grip.it;
        self.grip.held = false;
        it.set_speed([0.0, -2.0, 0.0]);
        it.set_pull([0.0, PULLS, 0.0]);
        it.set_careful(false);
        it.set_unwalled(false);
        let damage = self.grip.damage_of(&self.grip.hits, 0);
        it.enter_hit(SLAMMED, Some(loud), damage);
    }

    fn halts(&self) {
        self.grip.me.halt();
        self.grip.it.halt();
    }

    fn lands(&self) -> bool {
        self.grip.me.is_grounded() || self.grip.it.is_grounded()
    }

    /// The same way for both, once the other one is caught in the air.
    fn catches(&self) {
        let (me, it) = (&self.grip.me, &self.grip.it);
        it.enter(HELD);
        it.set_speed(me.speed());
        it.set_pull(me.pull());
    }

    async fn plays(mut self) {
        self.first().await;
        if self.times >= 1 {
            self.grip.hurt(self.times as usize);
            frame().await;
            self.second().await;
            if self.times >= 2 {
                self.grip.hurt(1);
                frame().await;
                self.third().await;
            }
        }
        // What is left once the other one flies.
        loop {
            frame().await;
            self.grip.step();
            if self.grip.is_over() {
                self.grip.me.come_to_rest();
            }
        }
    }

    /// 0x20BFB0
    async fn first(&mut self) {
        let (me, it) = (self.grip.me.clone(), self.grip.it.clone());
        self.grip.hits = me.motion_hits();
        let mut phase = 0;
        loop {
            self.grip.step();
            let at = self.grip.frame();
            if phase == 0 {
                phase = 1;
                me.sound(13, Channel::Voice);
            }
            if phase == 1 && at >= 20 {
                phase = 10;
                Self::up(&me, LIFTS);
                Self::up(&it, LIFTS);
                me.sound(10, Channel::Common);
            } else if phase == 10 && at >= 50 {
                phase = 11;
                self.grip.careful(false);
                it.set_unwalled(false);
            } else if phase == 11 && self.lands() {
                phase = 20;
                self.halts();
                self.grip.mine_next(6, 0.0);
                self.grip.its_next(3, 0.0);
                me.sound(10, Channel::Voice);
                if self.times != 0 {
                    return;
                }
            } else if phase == 20 && at >= 2 {
                self.drops(0);
                return;
            }
            frame().await;
        }
    }

    /// 0x20C4D0
    async fn second(&mut self) {
        let (me, it) = (self.grip.me.clone(), self.grip.it.clone());
        let (mut phase, mut waits) = (1, 0);
        loop {
            self.grip.step();
            let at = self.grip.frame();
            if phase == 1 && at >= 3 {
                phase = 2;
                self.tosses(-0.25, 3.65, 0.0, 45);
                self.grip.in_front(7.5 * me.size());
            } else if phase == 2 && at >= 5 {
                (phase, waits) = (3, 0);
                self.grip.mine(10, 0.03333334);
                self.grip.hits = me.motion_hits();
                me.set_careful(true);
            } else if phase == 3 {
                waits += 1;
                if waits >= 10 {
                    (phase, waits) = (10, 0);
                    Self::up(&me, 3.75);
                    me.sound(14, Channel::Voice);
                    me.sound(10, Channel::Common);
                }
            } else if phase == 10 {
                waits += 1;
                if waits >= 15 {
                    phase = 11;
                    self.catches();
                    self.grip.mine_next(15, 0.05);
                    self.grip.its_next(7, 0.05);
                    self.grip.careful(false);
                    me.sound(42, Channel::Common);
                }
            } else if phase == 11 && at >= 3 {
                phase = 20;
                let ([s, _, c], size) = (me.ahead(), me.size());
                let [x, y, z] = me.mover().position;
                it.set_position([
                    x + size * (1.2 * s + 1.65 * c),
                    y + size * 18.74,
                    z + size * (1.2 * c - 1.65 * s),
                ]);
            } else if phase == 20 && at >= 12 {
                phase = 21;
                me.sound(43, Channel::Common);
            } else if phase == 21 && self.lands() {
                phase = 22;
                self.halts();
                self.grip.mine_next(17, 0.0);
                self.grip.its_next(9, 0.0);
                me.sound(13, Channel::Voice);
            } else if phase == 22 {
                phase = 30;
                self.grip.turn();
                if self.times >= 2 {
                    return;
                }
            } else if phase == 30 && (at >= 4 || self.grip.is_its_over()) {
                self.drops(1);
                return;
            }
            frame().await;
        }
    }

    /// 0x20D420
    async fn third(&mut self) {
        let (me, it) = (self.grip.me.clone(), self.grip.it.clone());
        let (mut phase, mut waits) = (1, 0);
        loop {
            self.grip.step();
            let at = self.grip.frame();
            if phase == 1 && at >= 4 {
                phase = 2;
                self.tosses(-0.55, 3.0, 0.5, 79);
            } else if phase == 2 && at >= 15 {
                phase = 3;
                self.grip.mine(19, 0.0);
                self.grip.hits = me.motion_hits();
                me.set_careful(true);
            } else if phase == 3 && (at >= 5 || self.grip.is_over()) {
                (phase, waits) = (10, 0);
                Self::up(&me, LIFTS);
                me.sound(15, Channel::Voice);
                me.sound(10, Channel::Common);
            } else if phase == 10 {
                waits += 1;
                if waits >= 14 {
                    phase = 20;
                    self.catches();
                    self.grip.mine(21, 0.05);
                    self.grip.its(12, 0.05);
                    let [x, y, z] = me.mover().position;
                    it.set_position([x, y + 18.1 * me.size(), z]);
                    self.grip.careful(false);
                    me.sound(42, Channel::Common);
                }
            } else if phase == 20 && me.is_grounded() {
                phase = 21;
                self.halts();
                self.grip.mine_next(23, 0.0);
                self.grip.its_next(14, 0.0);
                me.effect(21, "Ground", 2.5, 0);
                me.shake(1, 1.0); // 0x2F03F0
                me.sound(80, Channel::Common);
                me.sound(17, Channel::Common);
                me.sound(16, Channel::Voice);
                self.grip.hurt(0);
            } else if phase == 21 {
                phase = 22;
                self.grip.turn();
            } else if phase == 22 && at >= 49 {
                phase = 30;
                let [x, _, z] = me.ahead();
                it.set_speed([2.0 * x, 1.2, 2.0 * z]);
                it.set_pull([0.0, PULLS, 0.0]);
                me.sound(43, Channel::Common);
            } else if phase == 30 && self.grip.is_its_over() {
                self.grip.held = false;
                it.set_careful(false);
                it.set_unwalled(false);
                it.play(158, 1, 1.0);
                it.enter_hit(THROWN, Some(FLAT), 0.0);
                it.keep_safe_for(480);
                return;
            }
            frame().await;
        }
    }
}

/// 0x20BD80, 0x20BF10: a grab with both arms.
async fn driver<A: Actor>(one: &A, heavy: bool) {
    one.set_careful(false);
    one.face();
    let slot = slot_of(one, 48);
    one.play(slot, if heavy { 24 } else { 0 }, 0.02);
    one.sound(6, Channel::Voice);
    let step = || {
        one.advance();
        one.drift();
        if one.is_finished() {
            one.come_to_rest();
        }
    };
    let driver = reach(one, move |one| Driver::take(one, slot), step).await;
    driver.plays().await;
}

/// Many punches, and then he grows (0x223A30 to 0x225440).
struct Giant<A> {
    grip: Grip<A>,
    says: GiantSays,
}

/// Voices as he comes, takes hold and lets go, and two of his breath, with
/// the sound of that.
#[derive(Clone, Copy)]
struct GiantSays {
    comes: i64,
    takes: i64,
    throws: i64,
    breathes_out: i64,
    breathes: i64,
    breath: i64,
}

impl GiantSays {
    fn of(number: i64) -> Self {
        let [comes, takes, throws, breathes_out, breathes, breath] = if number == 30 {
            [22, 23, 17, 24, 17, 28]
        } else {
            [26, 14, 10, 24, 25, 30]
        };
        Self {
            comes,
            takes,
            throws,
            breathes_out,
            breathes,
            breath,
        }
    }
}

const PUNCHES: [usize; 7] = [11, 12, 13, 14, 15, 16, 15];

impl<A: Actor> Giant<A> {
    /// 0x223A30
    fn take(me: &A, slot: i64, says: GiantSays) -> Self {
        me.forget_touch();
        me.set_tumble(0.0);
        lands_first(me);
        me.reset_commands();
        let mut grip = Grip::new(me.clone());
        (grip.slot, grip.spins) = (slot, true);
        me.face();
        grip.in_front(8.5 * me.size());
        grip.it.face();
        grip.it.enter(HELD);
        grip.mine(PUNCHES[0], 0.02);
        grip.it.play(151, 0, 0.17);
        grip.it.advance();
        grip.careful(true);
        me.sound(says.takes, Channel::Voice);
        film(me, 6); // 0x22595C
        me.expect(&[&[BLOWS; 9]], &[]); // 0x4F83A0
        Self { grip, says }
    }

    /// One more frame of both, and which of the motion it is.
    fn frames(&self, speed: f64, held: bool) -> i64 {
        let (me, it) = (&self.grip.me, &self.grip.it);
        me.advance_by(speed);
        self.grip.drift(me);
        if self.grip.held {
            it.advance();
            self.grip.drift_over(it);
            if held {
                self.lifts();
            }
            self.grip.keep();
        }
        self.grip.guard(true);
        self.grip.frame()
    }

    /// 0x225520: the chest of the other one in his right hand.
    fn lifts(&self) {
        let (me, it) = (&self.grip.me, &self.grip.it);
        let size = me.grown() * me.size();
        it.set_rising(true);
        let hand = me.reach(me, "RHand", [0.0; 3]);
        let chest = me.reach(it, "Chest", [0.0; 3]);
        let ([x, _, z], place) = (me.ahead(), it.mover().position);
        let more = [0.8 * x, 0.6, 0.8 * z];
        it.set_position(std::array::from_fn(|axis| {
            place[axis] - chest[axis] + hand[axis] + size * more[axis]
        }));
    }

    /// The blow, with its sound and its flash.
    fn hits(&mut self, index: usize, bone: &str, at_me: bool) {
        self.grip.hits = self.grip.me.motion_hits();
        let (me, it) = (&self.grip.me, &self.grip.it);
        if let Some(hit) = self.grip.hits.get(index) {
            let place = me.reach(if at_me { me } else { it }, bone, [0.0; 3]);
            me.spark(hit.spark, place);
            it.struck(hit.sound);
        }
        self.grip.hurt(index);
    }

    /// 0x223EA0: which of the three ends it has earned.
    async fn punches(&mut self) -> usize {
        // How much harder a press makes them, and for how long they go on.
        const HARDEST: f64 = 4.2;
        const HARDER: f64 = 0.15;
        const LASTS: i64 = 85;
        const TAKES: [i64; 6] = [150, 151, 151, 153, 154, 154];
        const FISTS: [&str; 7] = [
            "LHand", "RFoot", "RShin", "LFoot", "LHand", "RHand", "LHand",
        ];
        let (me, it) = (self.grip.me.clone(), self.grip.it.clone());
        let (mut power, mut time, mut which, mut done) = (1.0, 0, 0, 0);
        let mut punches = true;
        loop {
            let at = self.frames(if punches { power } else { 1.0 }, false);
            time += 1;
            if punches {
                let presses = me.count(0);
                let more = if me.is_computer() {
                    let skill = it.rated();
                    skill >= 20 || skill >= 10 && time % 4 == 0
                } else {
                    presses != 0
                };
                if more {
                    power = HARDEST.min(power + HARDER);
                    me.set_count(0, presses.saturating_sub(1));
                }
                let hit = me.motion_hits().get(done).copied();
                if let Some(hit) = hit.filter(|hit| at >= hit.first) {
                    it.play(TAKES[hit.kind.rem_euclid(6) as usize], 0, 0.0);
                    self.hits(done, FISTS[which], true);
                    done += 1;
                }
                if me.is_finished() {
                    if time < LASTS {
                        (which, done) = ((which + 1) % 7, 0);
                        me.play(self.grip.slot, PUNCHES[which], 0.02);
                    } else {
                        punches = false;
                        self.grip.mine_next(3, 0.02);
                        self.grip.its_next(4, 0.02);
                    }
                }
            } else if at >= 18 {
                me.sound(42, Channel::Common);
                it.set_rising(false);
                me.set_rising(false);
                film(&me, 8);
                return usize::from(power >= 3.0) + usize::from(power >= HARDEST);
            }
            frame().await;
        }
    }

    /// 0x224390, 0x2248B0, 0x224E20
    async fn finishes(mut self, which: usize) {
        // How much larger, and the frames of the last one (0x482EC0).
        const GROWS: [f64; 3] = [1.0, 1.5, 2.0];
        const BREATHS: [(i64, i64); 3] = [(19, 22), (35, 39), (75, 86)];
        let (me, more) = (self.grip.me.clone(), GROWS[which]);
        let (mut phase, mut breath) = (0, 0);
        loop {
            frame().await;
            let at = self.frames(1.0, which > 0 || phase < 20);
            if phase == 0 {
                if at >= 33 {
                    phase = 10;
                }
            } else if phase == 10 {
                if me.is_finished() {
                    phase = 11;
                    me.tell(News::Film(10 + which as i64)); // 0x225A64
                    self.grip.mine_next(5 + 2 * which, 0.0);
                    self.grip.its_next(6 + 2 * which, 0.0);
                    me.set_rising(false);
                } else {
                    me.set_grown(me.grown() + more / 50.0);
                }
            } else if phase == 11 && which == 2 {
                let (begins, ends) = BREATHS[breath]; // 0x2250A0
                if at == begins {
                    me.looks(Face::Angry, 0.5, 3.0, 0.5);
                }
                if breath == 2 && at == begins - 15 {
                    me.sound(self.says.breathes_out, Channel::Voice);
                }
                if at >= ends {
                    breath += 1;
                    let large = breath > 2;
                    self.hits(usize::from(large), "Chest", false);
                    self.shouts(large);
                    if large {
                        phase = 21;
                        self.throws();
                    } else {
                        me.sound(self.says.breathes, Channel::Voice);
                    }
                }
            } else if phase == 11 {
                if which > 0 && at >= 20 {
                    phase = 12;
                    me.sound(self.says.breathes_out, Channel::Voice);
                } else if which == 0 && at >= 39 {
                    phase = 21;
                    self.hits(0, "LHand", true);
                    me.sound(self.says.throws, Channel::Voice);
                    self.throws();
                }
            } else if phase == 12 {
                if at == 35 {
                    me.looks(Face::Angry, 0.5, 2.5, 1.0);
                }
                if at >= 42 {
                    phase = 21;
                    self.hits(0, "Chest", false);
                    self.shouts(false);
                    self.throws();
                }
            } else if phase == 21 {
                if me.is_finished() {
                    phase = 30;
                    self.grip.mine_next(17, 0.17);
                }
            } else {
                let smaller = me.grown() - more / 25.0;
                if smaller > 1.0 {
                    me.set_grown(smaller);
                } else {
                    me.play(self.grip.slot, 18, 0.02);
                    me.tell(News::Cut);
                    me.come_to_rest();
                }
            }
        }
    }

    /// 0x2256E0
    fn shouts(&self, large: bool) {
        let me = &self.grip.me;
        let record = 0x4ACE30 + RECORD * i64::from(large);
        let shot = Shot::new("c_shouted", record, HEAD).look("e03253").level(0);
        let shot = shot.at([0.0, -1.5, 0.0]).with("spin", With::Whole(20));
        me.throw(shot.with("pitch", With::Part(PI / 6.0)));
        me.sound(self.says.breath, Channel::Own);
    }

    /// 0x1CB7C0: fast and down, and up again from the floor.
    fn throws(&mut self) {
        let (me, it) = (&self.grip.me, &self.grip.it);
        self.grip.held = false;
        it.set_careful(false);
        it.set_rising(false);
        let [x, _, z] = me.ahead();
        it.set_speed([5.0 * x, -3.0, 5.0 * z]);
        it.set_pull([0.0, -0.11, 0.0]);
        it.set_drag([0.0; 3]);
        it.play(158, 0, 0.02);
        it.advance();
        it.enter_hit(THROWN, Some(BOUNCES), 0.0);
        it.keep_safe_for(240);
    }
}

/// What the flight of `giant` met: somebody, or the guard of somebody.
enum Meets<A> {
    Nobody,
    Guard,
    Takes(Giant<A>),
}

/// 0x223560, 0x223BF0: flies at the opponent and takes it.
async fn giant<A: Actor>(one: &A) {
    let (slot, says) = (slot_of(one, 137), GiantSays::of(one.number()));
    // 0x223E00
    fn stops(one: &impl Actor, slot: i64) {
        one.forget_touch();
        one.halt();
        one.set_tumble(0.0);
        one.set_careful(false);
        one.play(slot, 2, 0.0);
    }
    one.face();
    one.play(slot, 0, 0.02);
    one.sound(says.comes, Channel::Voice);
    one.keep_safe_for(10);
    let (mut phase, mut time) = (0, 0);
    let meets = Arc::new(Mutex::new(Meets::Nobody));
    let touches = meets.clone();
    one.on_touch(Box::new(move |one| {
        // 0x223920: takes hold, but not of who blocks or hits as well.
        let met = if one.was_met() || one.other().state() == GUARDED {
            stops(one, slot);
            Meets::Guard
        } else {
            Meets::Takes(Giant::take(one, slot, says))
        };
        *shared(&touches) = met;
    }));
    let mut giant = loop {
        frame().await;
        let met = std::mem::replace(&mut *shared(&meets), Meets::Nobody);
        match met {
            Meets::Takes(giant) => break giant,
            Meets::Guard => phase = 30,
            Meets::Nobody => {}
        }
        one.advance();
        one.drift();
        time += 1;
        if phase == 0 {
            if one.frame() >= 3 {
                phase = 1;
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
            }
        } else if phase == 1 {
            phase = 2;
            let (pitch, angle) = one.aim();
            one.set_angle(angle);
            one.set_tumble(pitch);
            one.set_careful(true);
            along(one, pitch, 3.5, 0.0);
            one.play(slot, 1, 0.0);
            one.sound(8, Channel::Common);
        } else if phase == 2 {
            if time >= 60 {
                phase = 30;
                stops(one, slot);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    };
    let which = giant.punches().await;
    giant.finishes(which).await;
}

/// 0x218810: how each of two blows of the kicks sends it (0x481AC0).
fn kicked(one: &impl Actor, pitch: f64, speed: f64, pull: f64) {
    let (two, pitch, [x, _, z]) = (one.other(), pitch.to_radians(), one.ahead());
    let flat = speed * pitch.cos();
    two.set_speed([flat * x, -speed * pitch.sin(), flat * z]);
    two.set_pull([0.0, pull, 0.0]);
}

/// 0x217A80, 0x217CD0: up, after it and down; harder with a command.
async fn juggle<A: Actor>(one: &A, heavy: bool) {
    const ENDS_HARDER: [u32; 5] = [0, 1, UP, DOWN, BLOWS]; // 0x481B10
    let slot = slot_of(one, 83);
    one.face();
    one.play(slot, usize::from(heavy), 0.02);
    one.looks_for(&ENDS_HARDER);
    let takes = move |one: &A| {
        // 0x218B00
        let grip = hold(one, slot, (3, 2), Some(9.0 * one.size()), true);
        one.set_keeps_view(true);
        one.sound(42, Channel::Common);
        one.sound(13, Channel::Voice);
        grip
    };
    let step = || {
        one.advance();
        one.drift();
        if one.is_finished() {
            one.come_to_rest();
        }
    };
    let mut grip = reach(one, takes, step).await;
    let (mut phase, two) = (0, grip.it.clone());
    loop {
        one.advance();
        one.drift();
        one.set_unpushed();
        one.keep_safe();
        two.keep_safe();
        let at = one.frame();
        // It flies, or is held where the other one is.
        two.advance();
        if phase == 1 || phase == 2 {
            two.drift();
        } else {
            two.drift_over();
            grip.keep();
        }
        two.set_unpushed();
        if phase == 0 {
            if at >= 16 {
                phase = 1;
                kicked(one, -85.0, 2.0, -0.05);
                two.set_angle(one.angle());
                two.turn_round();
                grip.hits = one.motion_hits();
                grip.hurt(0);
                one.sound(17, Channel::Common);
                one.spark(9, two.mover().position);
            }
        } else if phase == 1 {
            if at >= 25 {
                phase = 2; // 0x4F8334
                let ([x, _, z], [a, b, c]) = (two.ahead(), two.mover().position);
                one.set_position([a - 25.0 * x, b, c - 25.0 * z]);
                one.settle();
                let [x, _, z] = one.mover().position;
                one.set_position([x, b + 30.0, z]);
                one.set_angle(two.angle());
                one.play(slot, 6, 0.0);
                one.advance();
                one.sound(23, Channel::Own);
            }
        } else if phase == 2 {
            if one.is_finished() {
                phase = 3;
                two.halt();
                two.set_angle(one.angle());
                two.turn_round();
                one.set_position(two.mover().position);
                one.settle();
                one.play(slot, 8, 0.0);
                one.advance();
                one.drift();
                grip.its_next(7, 0.0);
                two.advance();
                two.drift_over();
                grip.keep();
                film(one, 8);
            }
        } else if phase == 3 {
            if at >= 8 {
                phase = 4;
                one.sound(27, Channel::Own);
                grip.hits = one.motion_hits();
                let harder = one.was_given() || one.is_computer();
                grip.hurt(usize::from(harder));
                if harder {
                    one.sound(19, Channel::Voice);
                }
                one.spark(grip.spark_of(usize::from(harder)), two.mover().position);
                one.shake(2, 3.0); // 0x2D5220
                one.tell(News::Slow(30));
            }
        } else if one.is_finished() {
            kicked(one, 90.0, 8.0, -0.1);
            two.set_careful(false);
            two.set_rising(false);
            two.enter_hit(THROWN, Some(FLAT), 0.0);
            two.keep_safe_for(300);
            one.tell(News::Cut);
            one.enter(FALLS);
            one.play(736, 2, 0.8);
        }
        frame().await;
    }
}

/// 0x227190, 0x227320: a kick up, and a blast from below.
async fn finishing_burst<A: Actor>(one: &A, heavy: bool) {
    let slot = slot_of(one, 143);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(11);
    one.set_keeps_view(true);
    let takes = move |one: &A| {
        // 0x227BC0
        let mut grip = hold(one, slot, (2, 1), Some(9.0), false);
        grip.spins = true;
        grip.it.set_rising(true);
        one.sound(42, Channel::Common);
        grip
    };
    let mut begun = false;
    let step = || {
        one.advance();
        one.drift();
        if !begun {
            if one.frame() >= 7 {
                begun = true;
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
                one.sound(29, Channel::Voice);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    };
    let grip = reach(one, takes, step).await;
    let (two, mut phase, mut time) = (grip.it.clone(), 2, 0);
    let mut swings = [30, 70].into_iter().peekable();
    let (mut humming, mut still) = (false, false);
    loop {
        one.advance();
        one.drift();
        one.set_unpushed();
        two.set_unpushed();
        if phase == 2 {
            let at = one.frame();
            two.advance();
            two.drift_over();
            grip.keep();
            two.spin();
            if swings.next_if(|&swings| at >= swings).is_some() {
                one.sound(43, Channel::Common);
            }
            if one.is_finished() {
                phase = 3;
                one.play(slot, 3, 0.02);
                still = true;
                one.set_still(true);
                two.set_careful(false);
                two.set_rising(false);
            }
            if !humming && two.is_finished() {
                humming = true;
                two.halt();
                two.set_speed([0.0, 1.35, 0.0]);
                two.set_pull([0.0, -0.04, 0.0]);
                one.sound(57, Channel::Own);
                one.sound(30, Channel::Voice);
            }
            one.keep_safe();
            two.keep_safe();
        } else if phase == 3 {
            two.advance();
            two.drift();
            one.keep_safe();
            if std::mem::take(&mut still) {
                one.set_still(true);
            }
            if time >= 11 {
                (phase, still) = (4, true);
                let golden = i64::from(one.is_golden());
                let record = 0x4ACEF0 + RECORD * (i64::from(heavy) + 2 * golden);
                let shot = Shot::new("c_column", record, AT_FEET).look("e12349");
                one.throw(shot.level(1 + 2 * golden));
                one.sound(58, Channel::Common);
            }
            time += 1;
        } else if phase == 4 {
            if time >= 86 {
                phase = 5;
                one.play(slot, 4, 0.02);
                one.set_still(true);
            }
            time += 1;
        } else {
            if std::mem::take(&mut still) {
                one.set_still(true);
            }
            if one.is_finished() {
                one.tell(News::Cut);
                if two.state() == HELD {
                    two.set_careful(false); // 0x2278E0
                    two.set_rising(false);
                    two.settle();
                    two.enter(if two.is_grounded() { STANDS } else { FALLS });
                }
                one.come_to_rest();
            }
        }
        frame().await;
    }
}

/// 0x211A20, 0x211CA0: caught in a ball, and thrown down in it.
async fn cage<A: Actor>(one: &A) {
    const MIDDLING: f64 = 0.4;
    let slot = slot_of(one, 68);
    one.face();
    one.play(slot, 0, 0.02);
    let ball = one.wear_cage("e09305");
    let sized = |large: f64| one.set_shot(&ball, "m_large", With::Part(large));
    let (mut phase, mut large) = (0, 0.0);
    let closes = ball.clone();
    let takes = move |one: &A| {
        // 0x212D30
        let grip = hold(one, slot, (2, 4), None, true);
        one.advance();
        grip.it.advance();
        one.set_shot(&closes, "m_large", With::Part(MIDDLING));
        one.close_cage(&closes);
        grip.it.set_careful(false);
        one.sound(68, Channel::Common);
        one.says(13);
        grip
    };
    let step = || {
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 7 {
            phase = 1;
            one.sound(1, Channel::Own);
        }
        if phase == 1 {
            large = MIDDLING.min(large + MIDDLING / 3.0);
            sized(large);
            phase += i64::from(large >= MIDDLING);
        } else if phase == 2 {
            phase += i64::from(at >= 15);
        } else if phase == 3 {
            large = (large - 1.0 / 30.0).max(0.0);
            sized(large);
            phase += i64::from(large == 0.0);
        } else if phase == 4 && one.is_finished() {
            one.come_to_rest();
        }
    };
    let mut grip = reach(one, takes, step).await;
    let two = grip.it.clone();
    let apart_now = || {
        let [x, _, z] = one.mover().to(two.mover().position);
        length(&[x, z])
    };
    let places = |apart: f64| {
        let ([x, _, z], [a, _, c]) = (one.ahead(), one.mover().position);
        [a + x * apart, two.mover().position[1], c + z * apart]
    };
    let (mut apart, mut time, mut holds) = (apart_now(), 0, true);
    (phase, large) = (0, MIDDLING);
    loop {
        one.advance();
        one.drift();
        one.set_unpushed();
        one.keep_safe();
        if holds {
            two.advance();
            two.drift_over();
            two.set_unpushed();
            two.keep_safe();
        }
        let at = one.frame();
        if (2..5).contains(&phase) {
            one.tell_shot(&ball, "turn");
        }
        if phase <= 1 {
            if phase == 0 {
                two.look_caged(10.0);
            }
            phase = 1;
            if apart < 15.0 {
                apart = 15.0_f64.min(apart + 0.5);
                let [x, _, z] = places(apart);
                two.set_position([x, one.mover().position[1], z]);
            }
            large = 1.0_f64.min(large + 0.06);
            sized(large);
            if at >= 34 {
                phase = 2;
                one.set_speed([0.0, 1.5, 0.0]);
                two.set_speed([0.0, 1.5, 0.0]);
                grip.careful(true);
            }
        } else if phase == 2 {
            let held = one.held_from_far() & (UP | DOWN);
            if held != 0 {
                let now = apart_now(); // 0x2125E0
                one.turn_by(if held & DOWN != 0 { -3.0 } else { 3.0 } * DEGREE);
                apart = now;
                two.set_position(places(apart));
                two.face();
            }
            time += 1;
            if time >= 60 {
                phase = 3;
                one.set_pull([0.0, -0.1, 0.0]);
                two.set_pull([0.0, -0.1, 0.0]);
            }
        } else if phase == 3 {
            if one.speed()[1] <= 0.0 {
                phase = 4;
                for who in [one, &two] {
                    who.set_speed([0.0; 3]);
                    who.set_pull([0.0; 3]);
                }
                one.play(slot, 3, 0.17);
            }
        } else if phase == 4 {
            if at >= 30 {
                (phase, holds) = (5, false);
                let [x, _, z] = one.ahead();
                one.set_speed([-2.0 * x, 2.0, -2.0 * z]);
                one.set_drag([0.06 * x, 0.0, 0.06 * z]);
                one.set_pull([0.0, -0.105, 0.0]);
                two.set_speed([3.0 * x, -4.0, 3.0 * z]);
                two.set_careful(false);
                two.enter_hit(CAGED, None, 0.0);
                grip.its_next(6, 0.0);
                grip.hits = one.motion_hits();
                grip.hurt(0);
                one.says(14);
                one.sound(31, Channel::Common);
            }
        } else if phase == 5 {
            let up = one.speed()[1];
            if up <= 0.0 {
                phase = 6;
                one.set_speed([0.0, up, 0.0]);
                one.set_drag([0.0; 3]);
            }
        } else if one.is_finished() {
            one.tell(News::Cut);
            one.enter(FALLS);
            one.play(736, 2, 0.17);
        }
        if holds {
            grip.keep();
        }
        frame().await;
    }
}

/// 0x229D00, 0x229F50: up with the other one, round and down.
async fn pile_driver<A: Actor>(one: &A) {
    // When it swishes (0x4834B0).
    const SWISHES: [i64; 10] = [39, 48, 59, 72, 89, 108, 135, 158, 171, 255];
    let slot = slot_of(one, 150);
    one.face();
    one.play(slot, 0, 0.02);
    one.sound(6, Channel::Voice);
    one.keep_safe_for(14);
    let takes = move |one: &A| {
        // 0x22AE00
        let grip = hold(one, slot, (2, 5), Some(6.6 * one.size()), false);
        grip.mine_next(2, 0.1);
        one.set_keeps_view(true);
        one.sound(42, Channel::Common);
        grip
    };
    let mut begun = false;
    let step = || {
        one.advance();
        one.drift();
        if !begun {
            if one.frame() >= 5 {
                begun = true;
                begins_super(one);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    };
    let mut grip = reach(one, takes, step).await;
    let two = grip.it.clone();
    grip.hits = one.motion_hits();
    let mut swishes = SWISHES.into_iter().peekable();
    let (mut phase, mut wait) = (0, 0);
    let both = |does: &dyn Fn(&A)| [one, &two].into_iter().for_each(does);
    loop {
        one.advance();
        one.drift();
        one.set_unpushed();
        one.keep_safe();
        if phase != 21 {
            one.spin();
        }
        if phase < 30 {
            two.advance();
            two.drift_over();
            if phase != 21 {
                two.spin();
            }
            grip.keep();
            two.set_unpushed();
            two.keep_safe();
        }
        let at = one.frame();
        if phase == 21 {
            wait -= 1;
            if wait <= 0 {
                wait = 9;
                one.sound(43, Channel::Common);
            }
        } else if phase < 22 && swishes.next_if(|&first| at >= first).is_some() {
            one.sound(43, Channel::Common);
        }
        if phase == 0 {
            if at >= 37 {
                phase = 10;
                both(&|who| {
                    who.set_speed([0.0, 4.0, 0.0]); // 0x4F842C
                    who.set_pull([0.0, -0.048, 0.0]);
                });
                one.sound(25, Channel::Voice);
            }
        } else if phase == 10 {
            if at >= 49 {
                phase = 11;
                two.set_rising(true);
            }
        } else if phase < 22 {
            if phase == 11 {
                let [x, y, z] = one.mover().position;
                two.set_position([x, y + 17.6, z]);
                if one.speed()[1] <= -0.5 {
                    phase = 20;
                }
            }
            if phase != 21 && one.is_finished() {
                phase = 21;
                one.play(slot, 3, 0.0);
                grip.its_next(6, 0.0);
                both(&|who| who.advance());
                both(&|who| who.set_still(true));
                two.set_rising(false);
            }
            if one.speed()[1] <= 0.0 && (one.is_grounded() || two.is_grounded()) {
                phase = 22;
                both(&|who| {
                    who.set_speed([0.0; 3]);
                    who.set_pull([0.0; 3]);
                });
                two.turn_round();
                both(&|who| who.set_still(false));
                one.play(slot, 4, 0.0);
                grip.its_next(7, 0.0);
                both(&|who| who.advance());
                one.effect(21, "Ground", 6.0, 0);
                one.shake(1, 1.0);
                one.sound(46, Channel::Common);
                one.sound(26, Channel::Voice);
            } else if phase == 21 {
                both(&|who| who.turn_by(FRAC_PI_4));
                let (size, [x, _, z]) = (one.size(), one.ahead());
                let ([a, b, c], up) = (one.mover().position, 2.0);
                two.set_position([a + -x * size, b + up * size, c + -z * size]);
            }
        } else if phase == 22 {
            if at >= 4 || one.is_finished() {
                phase = 30;
                let [x, _, z] = one.ahead();
                one.set_speed([-0.85 * x, 3.32, -0.85 * z]); // 0x496B50
                one.set_pull([0.0, -0.105, 0.0]);
                one.play(737, 0, 0.0);
                one.set_careful(true);
                one.set_keeps_view(false);
                two.set_careful(false);
                two.set_rising(false);
                two.set_still(false);
                two.set_speed([0.0, -2.0, 0.0]);
                two.set_pull([0.0, -0.11, 0.0]);
                two.enter_hit(SLAMMED, None, grip.damage_of(&grip.hits, 0));
            }
        } else if phase == 30 || phase == 31 {
            let falls = one.speed()[1] <= 0.0;
            if phase == 30 && falls {
                phase = 31;
                one.set_careful(false);
            }
            if falls && one.is_grounded() {
                phase = 32;
                one.play(737, 3, 0.02);
            }
        } else if at >= 4 {
            one.come_to_rest();
        }
        frame().await;
    }
}
