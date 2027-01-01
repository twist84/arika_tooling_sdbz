//! Two fighters during a throw: the thrower moves both, and the other one
//! plays motions out of the thrower's own set, until it is let go.

use crate::actor::{Actor, Blow, Channel};
use crate::mover::HOVERING;

pub const FALL: i64 = 35;
pub const LIE: i64 = 37;
pub const HELD: i64 = 51;
pub const LIE_FACE: i64 = 60;
/// Reactions of somebody let go: a flight, onto the back, down, once more up.
pub const THROWN: i64 = 16;
pub const LANDS: i64 = 17;
pub const FLOORED: i64 = 22;
pub const SENT_DOWN: i64 = 24;
pub const SKIPS: i64 = 25;
pub const BOUNCES: i64 = 27;

pub struct Grip<A> {
    pub me: A,
    pub it: A,
    /// The thrower held back: the other one of its two throws.
    pub back: bool,
    pub high: bool,
    pub slot: i64,
    /// Until it is let go.
    pub held: bool,
    /// Both turn as the bone `Trans` does.
    pub spins: bool,
    /// Those of the motion with which it began.
    pub hits: Vec<Blow>,
}

/// How one is let go: how fast, up by how many degrees, and the pull.
#[derive(Clone, Copy, Debug)]
pub struct LetGo {
    pub speed: f64,
    pub rise: f64,
    pub pull: f64,
    /// What it does on the floor then, or how hard that is.
    pub then: i64,
    /// Waits for the floor.
    pub damage: f64,
}

impl LetGo {
    pub const fn new(speed: f64, rise: f64, pull: f64) -> Self {
        Self {
            speed,
            rise,
            pull,
            then: LANDS,
            damage: 0.0,
        }
    }

    pub const fn then(self, then: i64) -> Self {
        Self { then, ..self }
    }

    pub const fn hurts(self, damage: f64) -> Self {
        Self { damage, ..self }
    }
}

impl<A: Actor> Grip<A> {
    pub fn new(me: A) -> Self {
        me.halt();
        Self::taken(me)
    }

    /// Of two who are in it already.
    pub fn taken(me: A) -> Self {
        let (it, high) = (me.other(), me.stance() == HOVERING);
        Self {
            back: me.is_backward(),
            high,
            slot: if high { 526 } else { 226 },
            held: true,
            spins: false,
            hits: Vec::new(),
            me,
            it,
        }
    }

    /// Put the other one in front, so far away.
    pub fn in_front(&self, far: f64) {
        let ([x, _, z], [a, b, c]) = (self.me.ahead(), self.me.mover().position);
        self.it.set_position([a + x * far, b, c + z * far]);
    }

    /// Take the other in front, as far away as the size asks for.
    pub fn begin(&self, mine: usize, its: usize, gap: f64, blend: f64, turns: bool) {
        if turns {
            self.me.face();
        }
        self.me.play(self.slot, mine, blend);
        self.it.enter(HELD);
        self.in_front(gap * self.me.size());
        self.it.face();
        self.it.follow_of(&self.me, self.slot, its, 0.02);
    }

    /// 0x30D650: what stops one of them stops the other too.
    pub fn keep(&self) {
        for (one, two) in [(&self.it, &self.me), (&self.me, &self.it)] {
            let old = one.mover().position;
            let walled = one.settle();
            let (now, mut place) = (one.mover().position, two.mover().position);
            if walled {
                place[0] += now[0] - old[0];
                place[2] += now[2] - old[2];
            }
            if one.is_grounded() {
                place[1] += now[1] - old[1];
            }
            two.set_position(place);
        }
    }

    /// One frame of both.
    pub fn step(&self) {
        self.step_as(true, true, true);
    }

    pub fn step_as(&self, keeps: bool, safe: bool, its: bool) {
        self.me.advance();
        self.drift(&self.me);
        if self.held && its {
            self.it.advance();
            self.drift_over(&self.it);
            if keeps {
                self.keep();
            }
        }
        self.guard(safe);
    }

    pub fn drift(&self, one: &A) {
        one.drift();
        if self.spins {
            one.spin();
        }
    }

    /// Without looking for the floor.
    pub fn drift_over(&self, one: &A) {
        one.drift_over();
        if self.spins {
            one.spin();
        }
    }

    /// Nobody else hits them, and they do not push each other.
    pub fn guard(&self, safe: bool) {
        let both = [&self.me, &self.it];
        for one in &both[..if self.held { 2 } else { 1 }] {
            one.set_unpushed();
            if safe {
                one.keep_safe();
            }
        }
    }

    pub fn mine(&self, index: usize, blend: f64) {
        self.mine_next(index, blend);
        self.me.advance();
    }

    /// From the next frame on.
    pub fn mine_next(&self, index: usize, blend: f64) {
        self.me.play(self.slot, index, blend);
    }

    pub fn its(&self, index: usize, blend: f64) {
        self.its_next(index, blend);
        self.it.advance();
    }

    pub fn its_next(&self, index: usize, blend: f64) {
        self.it.follow_of(&self.me, self.slot, index, blend);
    }

    pub fn is_over(&self) -> bool {
        self.me.is_finished()
    }

    pub fn is_its_over(&self) -> bool {
        self.it.is_finished()
    }

    pub fn frame(&self) -> i64 {
        self.me.frame()
    }

    pub fn careful(&self, careful: bool) {
        self.me.set_careful(careful);
        self.it.set_careful(careful);
    }

    /// As well off the floor, or back to it.
    pub fn rising(&self, rising: bool) {
        for one in [&self.me, &self.it] {
            one.set_careful(rising);
            one.set_rising(rising);
        }
    }

    pub fn turn(&self) {
        self.me.turn_round();
        self.it.turn_round();
    }

    /// 0x30E400
    pub fn hurt_by(&self, blow: &Blow) {
        self.it.lose(self.it.thrown_damage(blow));
        self.it.shaken_by(blow);
    }

    pub fn hurt(&self, index: usize) {
        if let Some(blow) = self.hits.get(index) {
            self.hurt_by(blow);
        }
    }

    /// One that also fills the super gauge, as only 4, 5 and 27 do.
    pub fn strike(&self, index: usize) {
        self.hurt(index);
        self.me
            .gain(self.hits.get(index).map_or(0, |blow| blow.reward) as f64);
    }

    /// 0x30E120: less for one who was already hit in a row.
    pub fn damage_of(&self, hits: &[Blow], index: usize) -> f64 {
        hits.get(index)
            .map_or(0.0, |blow| self.it.thrown_damage(blow))
    }

    /// The flash of one of its hits.
    pub fn spark_of(&self, index: usize) -> i64 {
        self.hits.get(index).map_or(0, |blow| blow.spark)
    }

    /// The speed of the other, up by an angle, ahead of the thrower.
    pub fn push(&self, speed: f64, rise: f64) {
        let (rise, [x, _, z]) = (rise.to_radians(), self.me.ahead());
        let flat = speed * rise.cos();
        self.it.set_speed([flat * x, speed * rise.sin(), flat * z]);
    }

    /// 0x3157F0: it flies away.
    pub fn let_go(&self, how: LetGo) {
        self.let_go_as(THROWN, how);
    }

    /// Into another reaction.
    pub fn let_go_as(&self, kind: i64, how: LetGo) {
        self.push(how.speed, how.rise);
        self.it.set_pull([0.0, how.pull, 0.0]);
        self.it.set_drag([0.0; 3]);
        self.it.set_careful(false);
        self.it.set_rising(false);
        self.it.enter_hit(kind, Some(how.then), how.damage);
    }

    /// The sound and the flash of a blow of the throw.
    pub fn struck(&self, number: Option<i64>, spark: i64) {
        if let Some(number) = number {
            self.it.struck(number);
        }
        self.me.spark(spark, self.it.mover().position);
    }

    pub fn say(&self, number: i64) {
        self.me.sound(number, Channel::Voice);
    }

    /// The thrower stands again, and lets go of who was still held.
    pub fn rest(&self, loosens: bool) {
        self.me.set_careful(false);
        self.me.set_rising(false);
        self.me.set_still(false);
        if self.held && loosens {
            self.it.set_careful(false);
            self.it.set_rising(false);
        }
        self.me.come_to_rest();
    }
}

/// Head over heels, in a frame.
#[allow(clippy::approx_constant)] // as exact as in the game
pub const TUMBLES: [f64; 3] = [0.4383618, 1.047198, 0.2094395];
