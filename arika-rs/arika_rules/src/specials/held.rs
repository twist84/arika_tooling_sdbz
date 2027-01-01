//! Moves that one holds or charges, or in which something grows: an arm, a
//! staff, a disc over the head.
use std::collections::VecDeque;
use std::f64::consts::{FRAC_PI_3, PI, TAU};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use super::{
    along, by_stance, goes_on, remainder, slot_of, Whistle, AIM, AT_FEET, BLOWS, DEGREE,
    FOR_SUPERS, HEAD, LEFT_HAND, MIDDLE, RECORD, RIGHT_HAND, STEEPEST,
};
use crate::actor::{Actor, Channel, Shot, Sword, With};
use crate::buttons::{AHEAD, BACK, DOWN, GUARD, HEAVY, LIGHT, UP};
use crate::grip::{Grip, LetGo, HELD, SKIPS};
use crate::limbs::grown;
use crate::mover::{Mover, GROUND};
use crate::script::frame;
use crate::space::length;

const STAND: i64 = 0;

pub fn has(kind: i64) -> bool {
    matches!(
        kind,
        10 | 11 | 15 | 16 | 17 | 21 | 22 | 23 | 31 | 32 | 55 | 56 | 57 | 58 | 71 | 91
    ) || matches!(kind, 106 | 108 | 111 | 118 | 120 | 210)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        10 | 91 | 210 => parry(one, kind).await,
        11 => ride(one).await,
        15 => reach_out(one, heavy).await,
        16 => breath(one, heavy).await,
        17 if one.number() == 30 => quick_mine(one, heavy).await,
        17 => mine(one, heavy).await,
        21 => staff(one, heavy).await,
        22 => blade(one, heavy).await,
        23 => whirlwind(one, heavy).await,
        31 => disc(one, heavy).await,
        32 => scatter(one, heavy).await,
        55 => two_shots(one, heavy).await,
        56 => dart(one, heavy).await,
        57 => flash_blow(one, heavy).await,
        58 => other_sword(one).await,
        71 => charge(one, heavy).await,
        106 => drill(one, heavy).await,
        108 => power_up(one, heavy).await,
        111 => circle_of_discs(one).await,
        118 => shout(one).await,
        120 => gale(one).await,
        _ => {}
    }
}

fn button_of(heavy: bool) -> u32 {
    if heavy {
        HEAVY
    } else {
        LIGHT
    }
}

/// 0x1FC7A0: how far an arm is raised to point at the opponent.
fn raised(me: &Mover, other: &Mover) -> f64 {
    let [x, y, z] = me.to(other.position);
    (-y).atan2(length(&[x, z])).clamp(-STEEPEST, STEEPEST)
}

/// An arm that points at the opponent, and then sinks again.
struct Arm {
    bone: &'static str,
    angle: f64,
    less: f64,
}

impl Arm {
    fn new(bone: &'static str) -> Self {
        Self {
            bone,
            angle: 0.0,
            less: 0.0,
        }
    }

    fn points(&mut self, one: &impl Actor) {
        self.angle = raised(&one.mover(), &one.opponent().0);
    }

    fn sinks_in(&mut self, frames: i64) {
        self.less = self.angle / frames as f64;
    }

    fn step(&mut self, one: &impl Actor, sinking: bool) {
        if sinking {
            self.angle -= self.less;
        }
        one.set_arm(self.bone, self.angle);
    }
}

/// 0x1FEA90, 0x1FEB90: a burst in front of the hand.
async fn breath(one: &impl Actor, heavy: bool) {
    // When it ends: 0x47E470.
    let (mut arm, end) = (Arm::new("LBicep"), [52, 57, 51, 55][by_stance(one, heavy)]);
    one.face();
    one.play(slot_of(one, 16), usize::from(heavy), 0.02);
    one.gain(2.0);
    one.sound(17, Channel::Voice);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            arm.points(one);
        }
        arm.step(one, phase == 2);
        if phase == 0 {
            if at >= 14 {
                phase = 1;
                one.sound(58, Channel::Common);
                let record = 0x4AB820 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_breath", record, LEFT_HAND).look("e03253");
                one.throw(shot.at([-1.0, -1.0, 0.0]));
            }
        } else if phase == 1 {
            if at >= 29 {
                phase = 2;
                arm.sinks_in(end - 29);
            }
        } else if at >= end || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1FF090, 0x1FF180: held back it lasts longer and hits once more.
async fn mine(one: &impl Actor, heavy: bool) {
    const WAITS: i64 = 90;
    // When it leaves, and when it ends: 0x47E620.
    let leaves = if heavy { 7 } else { 5 };
    let ends = if one.stance() == GROUND { 40 } else { 38 };
    let (slot, button) = (slot_of(one, 17), button_of(heavy));
    let last = if heavy { 5 } else { 2 };
    one.face();
    one.play(slot, if heavy { 4 } else { 0 }, 0.02);
    one.shouts(0, None);
    one.gain(3.0);
    let (mut phase, mut held) = (0, 0);
    loop {
        frame().await;
        let holds = one.holds(button);
        if phase == 1 && holds {
            held += 1;
            one.advance_by(1.0 + held as f64 / WAITS as f64);
        } else {
            one.advance();
        }
        one.drift();
        if phase == 0 {
            if !one.is_finished() {
                continue;
            }
            if holds {
                phase = 1;
                one.play(slot, 1, 0.02);
                one.sound(57, Channel::Common);
            } else {
                phase = 2;
                one.play(slot, last, 0.02);
            }
        } else if phase == 1 {
            if !holds || held >= WAITS {
                phase = 2;
                one.play(slot, last, 0.02);
            }
        } else if phase == 2 {
            if one.frame() >= leaves {
                phase = 3;
                one.shouts(1, None);
                one.sound(58, Channel::Common);
                let which = 2 * i64::from(heavy) + i64::from(held >= WAITS);
                throw_mine(one, 0x4ABC30 + RECORD * which, heavy, held);
            }
        } else if one.frame() > ends {
            one.come_to_rest();
        }
    }
}

fn throw_mine(one: &impl Actor, record: i64, heavy: bool, held: i64) {
    let shot = Shot::new("c_mine", record, MIDDLE).look("e03254");
    let shot = shot.with("heavy", With::Is(heavy));
    one.throw(shot.with("held", With::Whole(held)));
}

/// 0x235D90, 0x235EF0: that of King Piccolo, who does not hold it back.
async fn quick_mine(one: &impl Actor, heavy: bool) {
    let (slot, mut phase) = (slot_of(one, 92), 0);
    one.face();
    one.play(slot, if heavy { 3 } else { 0 }, 0.02);
    one.gain(7.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            if one.is_finished() {
                phase = 1;
                one.play(slot, if heavy { 4 } else { 1 }, 0.02);
            }
        } else if phase == 1 {
            if one.frame() >= 5 {
                phase = 2;
                one.sound(13, Channel::Voice);
                one.sound(58, Channel::Common);
                throw_mine(one, 0x4ABD50 + RECORD * i64::from(heavy), heavy, 0);
            }
        } else if one.frame() > 47 {
            one.come_to_rest();
        }
    }
}

/// 0x21C930, 0x21CA30: the longer it is held, the larger the beam.
async fn drill(one: &impl Actor, heavy: bool) {
    const WAITS: i64 = 160;
    const LARGER: i64 = 70;
    let (sinks, ends) = if one.stance() == GROUND {
        (75, 90)
    } else {
        (72, 89)
    };
    let (slot, button, mut arm) = (slot_of(one, 106), button_of(heavy), Arm::new("LBicep"));
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(11);
    let (mut phase, mut held) = (0, 0);
    loop {
        frame().await;
        let (holds, mut speed) = (one.holds(button), 1.0);
        if (1..=4).contains(&phase) && holds {
            held += 1;
            speed = match held {
                140.. => 2.8,
                70.. => 1.5,
                _ => 0.5,
            };
        }
        one.advance_by(speed);
        one.drift();
        let mut at = one.frame();
        if phase == 0 {
            if one.is_finished() {
                phase = 1;
                one.play(slot, 1, 0.02);
                one.stop_time("Head");
                one.spend(FOR_SUPERS);
                one.sound(22, Channel::Voice);
            }
            continue;
        }
        if phase == 1 {
            phase = 2;
            one.sound(68, Channel::Common);
        }
        if phase == 2 && held >= WAITS - 20 {
            phase = 4;
            one.sound(46, Channel::Common);
            one.look_charged(5.0, 40.0, 10.0);
        }
        if phase == 2 || phase == 4 {
            if holds && held < WAITS {
                continue;
            }
            if held < WAITS {
                one.look_plain();
            }
            (phase, at) = (5, 0);
            one.play(slot, 2, 0.02);
            one.sound(23, Channel::Voice);
            arm.points(one);
            let [x, _, z] = one.mover().to(one.opponent().0.position);
            let mut way = x.atan2(z);
            let off = remainder(one.angle() - way);
            if off.abs() > FRAC_PI_3 {
                way = remainder(way + FRAC_PI_3.copysign(off));
            }
            one.set_angle(way);
        }
        if phase == 5 && at >= 3 {
            phase = 6;
            let kind = match held {
                WAITS.. => 2,
                LARGER.. => 1,
                _ => 0,
            };
            let shot = Shot::new("c_drill", 0x4AD7B0 + RECORD * kind, LEFT_HAND);
            one.throw(shot.level(kind + 1).look("e03343"));
            one.sound(32, Channel::Own);
            arm.sinks_in(ends - sinks);
        }
        arm.step(one, phase == 6 && at >= sinks);
        if phase == 6 && (at >= ends || one.is_finished()) {
            one.come_to_rest();
        }
    }
}

/// An arm that grows and takes the opponent by a foot.
struct LongArm<A> {
    arm: Arm,
    grip: Grip<A>,
    slot: i64,
    long: f64,
}

impl<A: Actor> LongArm<A> {
    fn step(&mut self) {
        self.arm.step(&self.grip.me, false);
        self.grip.me.set_stretch(self.long);
    }

    /// 0x1FE620: its foot is where the hand is.
    fn carry(&self, keeps: bool) {
        let (me, it) = (&self.grip.me, &self.grip.it);
        it.advance();
        self.grip.drift_over(it);
        it.set_still(true);
        if me.has_bones() {
            let (hand, foot) = (
                me.reach(me, "RHand", [0.0; 3]),
                me.reach(it, "LFoot", [0.0; 3]),
            );
            let place = it.mover().position;
            it.set_position(std::array::from_fn(|axis| {
                place[axis] + hand[axis] - foot[axis]
            }));
        }
        if keeps {
            self.grip.keep();
        }
        self.grip.guard(true);
    }
}

/// 0x1FCA10
fn take_foot(me: &impl Actor, slot: i64) {
    let it = me.other();
    it.enter(HELD);
    it.set_angle(remainder(me.angle() + PI));
    it.follow_of(me, slot, 7, 0.17);
    it.advance();
    me.sound(42, Channel::Common);
    if let Some(hit) = me.hits().first() {
        me.spark(hit.spark, me.reach(me, "RHand", [0.0; 3]));
    }
    me.forget_hand();
}

/// When an arm begins to grow, is longest, shrinks, and is back; how long it
/// is: 0x47E110, 0x485020.
fn reaches(number: i64, kind: usize) -> ([f64; 4], f64) {
    match (number == 30, kind) {
        (false, 0) => ([35.0, 40.0, 53.0, 59.0], 4.8),
        (false, 1) => ([43.0, 48.0, 61.0, 67.0], 8.0),
        (true, 0) => ([36.0, 41.0, 54.0, 60.0], 4.0),
        (true, 1) => ([40.0, 45.0, 58.0, 64.0], 7.2),
        _ => ([58.0, 63.0, 76.0, 82.0], 8.0),
    }
}

/// 0x1FC2E0, 0x1FC560: an arm that grows; what it takes is thrown.
async fn reach_out<A: Actor>(one: &A, heavy: bool) {
    /// 0x1FCA74
    const FLYING: [i64; 4] = [6, 12, 15, 19];
    const SHRINKS: f64 = 0.75;
    let number = one.number();
    let twice = !one.was_once() && one.used_buttons() & BLOWS == BLOWS;
    let kind = if twice { 2 } else { usize::from(heavy) };
    let (times, much) = reaches(number, kind);
    one.face();
    one.halt();
    let slot = slot_of(one, 15);
    let mut long = LongArm {
        arm: Arm::new("RBicep"),
        grip: Grip::new(one.clone()),
        slot,
        long: 1.0,
    };
    long.arm.points(one);
    one.play(slot, kind, 0.02);
    if number == 30 {
        one.gain(6.0);
    }
    // Its voices and own sounds (0x4E5420, 0x4E6A80).
    let (word, grows) = if number == 30 { (16, 27) } else { (11, 29) };
    one.sound(word, Channel::Voice);
    let got = Arc::new(Mutex::new(false));
    let takes = got.clone();
    one.on_catch(
        &FLYING,
        Box::new(move |one| {
            take_foot(one, slot);
            *shared(&takes) = true;
        }),
    );
    let (mut phase, mut time) = (0, 0.0);
    loop {
        frame().await; // 0x1FD230
        if *shared(&got) {
            break;
        }
        one.advance();
        one.drift();
        time += 1.0;
        if phase == 0 && time >= times[0] {
            phase = 1;
            one.play(slot, 3, 0.02);
            one.sound(grows, Channel::Own);
        } else if (1..=3).contains(&phase) {
            long.long = grown(times, much, time);
            if time >= times[phase] {
                phase += 1;
                if phase == 4 {
                    one.play(slot, 4, 0.02);
                }
            }
        } else if phase == 4 && one.is_finished() {
            one.come_to_rest();
        }
        long.step();
    }
    long.long = grown(times, much, time);
    loop {
        // 0x1FD630: pulls it in.
        one.advance();
        one.drift();
        long.step();
        long.carry(false);
        long.long = (long.long - SHRINKS).max(1.0);
        if long.long <= 1.0 {
            break;
        }
        frame().await;
    }
    if one.holds(BACK) {
        hurls(long, twice).await;
    } else {
        swings(long, twice).await;
    }
}

/// 0x1FD9B0: turns round and throws it over the floor.
async fn hurls<A: Actor>(mut long: LongArm<A>, twice: bool) {
    let (slot, mut gone, mut turns) = (long.slot, false, false);
    long.grip.me.play(slot, 9, 0.02);
    long.grip.it.follow_of(&long.grip.me, slot, 12, 0.17);
    loop {
        frame().await;
        let (me, it) = (&long.grip.me, &long.grip.it);
        me.advance();
        me.drift();
        let at = me.frame();
        me.set_unpushed();
        it.set_unpushed();
        if !gone {
            long.carry(true);
            if at >= 7 {
                gone = true;
                it.set_still(false);
                it.set_pull([0.0, -0.1, 0.0]);
                it.set_drag([0.0; 3]);
                long.grip.hits = long.grip.me.motion_hits();
                let grip = &long.grip;
                grip.push(-3.0, 10.0);
                let damage = grip.damage_of(&grip.hits, usize::from(twice));
                grip.it.enter_hit(SKIPS, Some(slot), damage);
            }
        } else if !turns {
            turns = at >= 24;
        } else {
            me.set_angle(remainder(me.angle() - PI / (me.length() - 25) as f64));
            if me.is_finished() {
                me.come_to_rest();
            }
        }
    }
}

/// 0x1FDF40: throws it up, and spits after it.
async fn swings<A: Actor>(long: LongArm<A>, twice: bool) {
    let (me, it, slot) = (&long.grip.me, &long.grip.it, long.slot);
    let (shouts, spits, more) = if me.number() == 30 {
        (17, 28, 29)
    } else {
        (10, 30, 33)
    };
    me.play(slot, 5, 0.02);
    it.follow_of(me, slot, 10, 0.17);
    let mut phase = 0;
    loop {
        frame().await;
        me.advance();
        me.drift();
        let at = me.frame();
        if phase == 0 {
            long.carry(true);
            if at >= 36 {
                phase = 1;
                it.set_still(false);
                long.grip.let_go(LetGo::new(2.5, 80.0, -0.1));
            }
        } else if phase == 1 {
            phase = 2;
            me.play(slot, 11, 0.17);
        } else if phase == 2 && at >= 25 {
            phase = 3;
            me.sound(shouts, Channel::Voice);
            me.sound(if twice { more } else { spits }, Channel::Own);
            if twice {
                me.set_once();
            }
            let record = if twice { 0x4AE120 } else { 0x4AE030 };
            let shot = Shot::new("c_spit", record, HEAD).look("e03252");
            me.throw(shot.level(1 + i64::from(twice)));
        } else if phase == 3 && me.is_finished() {
            me.come_to_rest();
        }
    }
}

/// 0x2023D0, 0x202490: held up for longer it cuts deeper.
async fn disc(one: &impl Actor, heavy: bool) {
    let (slot, record) = (slot_of(one, 31), 0x4AE5B8 + RECORD * i64::from(heavy));
    one.face();
    one.play(slot, usize::from(heavy), 0.02);
    one.gain(2.0);
    let (mut phase, mut disc, mut aimed) = (0, None, (0.0, 0.0));
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        match phase {
            0 => {
                if one.is_finished() {
                    phase = 2;
                    let hits = one.held_hits();
                    one.play(slot, 2 + usize::from(heavy), 0.02);
                    one.advance();
                    let shot = Shot::new("c_disc", 0x4AE570, MIDDLE).look("e04268");
                    let shot = shot.at([0.0, 10.5, -1.5]).hits(&Some(hits));
                    disc = Some(one.throw(shot.with("spin", With::Turns([0.0, 8.0, 0.0]))));
                    one.sound(54, Channel::Common);
                    one.shouts(0, None);
                }
            }
            2 => {
                if at >= 42 {
                    if let Some(disc) = &disc {
                        one.tell_shot(disc, "charge");
                    }
                    one.sound(46, Channel::Common);
                    one.look_charged(5.0, 50.0, 10.0);
                } else if !one.is_computer() && one.holds(BLOWS) {
                    continue;
                }
                phase = 10;
                one.play(slot, 4, 0.02);
                one.advance();
            }
            10 => phase += i64::from(at >= 6),
            11 => {
                if at >= 18 {
                    phase = 20;
                    if let Some(disc) = &disc {
                        aimed = one.aim_shot(disc, record);
                    }
                }
            }
            20 => {
                let off = remainder(aimed.1 - one.angle());
                one.turn_by(off.clamp(-PI / 6.0, PI / 6.0));
                if at >= 24 {
                    phase = 30;
                    if let Some(disc) = &disc {
                        one.send_shot(disc, record, aimed);
                    }
                    one.sound(55, Channel::Common);
                    one.shouts(1, None);
                }
            }
            _ => {
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
        }
    }
}

/// 0x202D80, 0x202EB0: up, apart, and down as fire.
async fn scatter(one: &impl Actor, heavy: bool) {
    let (slot, side) = (slot_of(one, 32), one.which_command());
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(2.0);
    let (mut phase, mut waits) = (0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 14 {
            phase = 1;
            let record = 0x4AE690 + RECORD * i64::from(heavy);
            let pitch = if heavy { -31.5_f64 } else { -40.0 }.to_radians();
            let shot = Shot::new("c_lob", record, AT_FEET).look("e04269");
            let shot = shot
                .at([0.0, 15.0, 5.0])
                .with("side", With::Whole(side as i64));
            let shot = shot.with("falls", With::Record(0x4AE730));
            let shot = shot.with("burns", With::Record(0x4AC020));
            let shot = shot
                .with("spin", With::Whole(20))
                .with("pitch", With::Part(pitch));
            let shot = one.throw(shot);
            one.forget_shots();
            one.wait_for(&shot);
            one.sound(19, Channel::Voice);
            one.sound(31, Channel::Own);
        }
        match phase {
            0 | 1 => {
                if one.is_finished() {
                    phase = 10;
                    one.play(slot, 1 + usize::from(heavy), 0.0);
                }
            }
            10 => {
                if at >= 2 {
                    phase = 11;
                    if !one.has_shots() {
                        (phase, waits) = (30, 24);
                        one.play(101, 0, 2.0);
                    }
                }
            }
            11 => {
                if at >= 24 {
                    phase = 20;
                    one.sound(20, Channel::Voice);
                }
            }
            20 => {
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
            _ => {
                waits -= 1;
                if waits < 0 {
                    one.come_to_rest();
                }
            }
        }
    }
}

/// 0x21E720, 0x21E7F0: ten discs around him, and then all at once.
async fn circle_of_discs(one: &impl Actor) {
    const MOST: usize = 10;
    const EVERY: i64 = 9;
    let slot = slot_of(one, 111);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(10);
    let (mut phase, mut held, mut gone) = (0, 0, 0);
    let (mut make, mut leave) = (0, 0);
    let (mut discs, mut charged, mut hits) = (Vec::new(), false, None);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        match phase {
            0 => {
                if over {
                    phase = 10;
                    hits = Some(one.held_hits());
                    one.play(slot, 1, 0.02);
                    one.advance();
                    one.sound(16, Channel::Voice);
                    one.stop_time("RHand");
                    one.spend(FOR_SUPERS);
                    continue;
                }
            }
            10 | 11 => {
                if held >= 70 {
                    phase = 11;
                }
                if one.holds(BLOWS) && held < 90 {
                    held += 1;
                } else {
                    phase = 15;
                    one.play(slot, 3, 0.17);
                    if held >= 90 {
                        charged = true;
                        one.sound(46, Channel::Common);
                        one.look_charged(5.0, 125.0, 10.0);
                    }
                }
            }
            15 => phase += i64::from(at >= 6),
            16 => {
                if over {
                    phase = 20;
                    one.play(slot, 4, 0.02);
                    one.advance();
                }
            }
            20 => {
                if gone >= 2 {
                    phase = 21;
                    one.sound(26, Channel::Voice);
                }
            }
            21 => {
                if gone >= MOST {
                    phase = 30;
                    one.play(slot, 2, 0.02);
                    one.advance();
                }
            }
            _ => {
                if over {
                    one.come_to_rest();
                }
            }
        }
        if discs.len() < MOST && phase >= 10 {
            make -= 1;
            if make <= 0 {
                make = EVERY;
                let made = discs.len() as i64;
                let side = if made % 2 != 0 { 10.0 } else { -10.0 };
                let shot = Shot::new("c_circler", 0x4B0420, MIDDLE).look("e04268");
                let shot = shot.at([side, 9.5, -7.0]).hits(&hits);
                let shot = shot.with("index", With::Whole(made));
                let shot = shot.with("thrown", With::Record(0x4B0468));
                discs.push(one.throw(shot.with("spin", With::Turns([0.0, 8.0, 0.0]))));
                if phase == 10 {
                    one.sound(54, Channel::Common);
                }
            }
        }
        if gone < MOST && phase >= 16 {
            leave -= 1;
            if leave <= 0 {
                (leave, gone) = (EVERY, gone + 1);
                one.turn(PI);
            }
        }
        for (index, disc) in discs.iter().enumerate() {
            if charged && one.shot_is(disc, "m_held") && !one.shot_is(disc, "m_more") {
                one.tell_shot(disc, "charge");
            }
            one.set_shot(disc, "m_leaves", With::Is(index < gone));
        }
    }
}

fn shared<T>(state: &Mutex<T>) -> MutexGuard<'_, T> {
    state.lock().unwrap_or_else(PoisonError::into_inner)
}

/// The flight of a charge (0x214590), and what each hit does to it.
struct Flight<H> {
    slot: i64,
    goes: bool,
    /// How often it may still hit, and for how long it stands still then.
    left: i64,
    still: i64,
    waits: i64,
    /// The motions of the flight, and of its end.
    index: usize,
    end: usize,
    comet: Option<H>,
}

impl<H: Clone + Send + Sync> Flight<H> {
    /// Once when it meets somebody, and again when it stopped a shot.
    fn hits<A: Actor<Held = H>>(&mut self, one: &A) -> bool {
        if !self.goes {
            return false;
        }
        self.left -= 1;
        if self.left > 0 {
            one.play(self.slot, self.index, 0.02);
        } else {
            self.goes = false;
            one.play(self.slot, self.end, 0.02);
            if let Some(comet) = &self.comet {
                one.set_shot(comet, "m_done", With::Whole(2));
            }
        }
        self.still = 6;
        if one.has_caught() {
            one.gain(3.0);
            one.forget_catch();
            self.waits = 4;
        }
        true
    }

    fn ends<A: Actor<Held = H>>(&self, one: &A) {
        one.halt();
        one.set_tumble(0.0);
        if let Some(comet) = self
            .comet
            .as_ref()
            .filter(|comet| !one.shot_is(comet, "m_done"))
        {
            one.set_shot(comet, "m_done", With::Whole(1));
        }
    }
}

/// 0x213E70, 0x213F90: head first; light or heavy once more goes on.
async fn charge<A: Actor>(one: &A, heavy: bool) {
    /// How fast, how long it gets ready, how long it flies, how often it may
    /// hit (0x481230): light and heavy.
    const CHARGES: [(f64, i64, i64, i64); 2] = [(2.0, 13, 15, 2), (3.0, 15, 17, 2)];
    let slot = slot_of(one, 71);
    one.face();
    one.play(slot, 0, 0.02);
    let (mut speed, ready, mut lasts, mut times) = CHARGES[usize::from(heavy)];
    let mut heavy = usize::from(heavy);
    one.shouts(0, None);
    one.gain(6.0);
    let fly = Arc::new(Mutex::new(Flight {
        slot,
        goes: false,
        left: 0,
        still: 0,
        waits: 0,
        index: 1 + heavy,
        end: 3 + heavy,
        comet: None,
    }));
    let strikes = fly.clone();
    one.on_touch(Box::new(move |one| {
        shared(&strikes).hits(one);
    }));
    let (mut first, mut phase, mut left) = (true, 0, 0);
    loop {
        frame().await;
        let mut fly = shared(&fly);
        if phase == 0 {
            one.advance();
            one.turn(AIM);
            one.drift();
            if one.frame() < ready {
                continue;
            }
            (phase, left) = (10, lasts);
            (fly.still, fly.waits) = (0, 0);
            (fly.left, fly.goes) = (times, true);
            let (mut pitch, yaw) = one.aim();
            if first {
                pitch = pitch.clamp(-STEEPEST, STEEPEST);
            }
            one.set_angle(yaw);
            one.set_tumble(pitch);
            along(one, pitch, speed, 0.0);
            one.set_careful(true);
            one.play(slot, fly.index, 0.02);
            let shot = Shot::new("c_comet", 0x4B0010, MIDDLE).look("e05308");
            fly.comet = Some(one.throw(shot.level(0).hits(&Some(one.no_hits()))));
            one.sound(53, Channel::Common);
        } else if phase == 10 {
            one.set_unpushed();
            if fly.still > 0 {
                fly.still -= 1;
            } else {
                one.advance();
            }
            one.turn(AIM);
            if fly.waits > 0 {
                fly.waits -= 1;
            } else {
                one.drift();
            }
            if one.has_caught() && fly.hits(one) {
                continue;
            }
            let pressed = if first { one.pressed(BLOWS) } else { 0 };
            if pressed != 0 {
                (phase, first, fly.goes) = (0, false, false);
                one.face();
                heavy = usize::from(pressed & LIGHT == 0);
                (speed, _, lasts, times) = CHARGES[heavy];
                (fly.index, fly.end) = (5 + heavy, 7 + heavy);
                one.play(slot, 0, 0.02);
                fly.ends(one);
                one.advance();
                continue;
            }
            left -= 1;
            if left <= 0 {
                (phase, fly.goes) = (30, false);
            }
        } else {
            if phase == 30 {
                phase = 31;
                fly.ends(one);
                one.set_careful(false);
                one.play(slot, 9 + heavy, 0.02);
            }
            one.advance();
            one.turn(AIM);
            one.drift();
            if one.is_finished() {
                one.come_to_rest();
            }
        }
    }
}

/// 0x21DF30, 0x21E000: light for more power, heavy for more speed.
async fn power_up(one: &impl Actor, heavy: bool) {
    const POWERED: i64 = 900;
    one.face();
    one.play(slot_of(one, 108), 0, 0.02);
    one.keep_safe_for(16);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            if one.frame() >= 6 {
                phase = 10;
                one.stop_time("Head");
                one.spend(FOR_SUPERS);
                one.sound(19, Channel::Voice);
            }
        } else if phase == 10 {
            phase = 30;
            one.sound(58, Channel::Common);
            one.boost(usize::from(heavy), POWERED);
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1F9D20: it waits for a blow, and stops it.
async fn parry(one: &impl Actor, kind: i64) {
    let (slot, elder) = (slot_of(one, if kind == 10 { 10 } else { 91 }), kind == 91);
    one.face();
    one.play(slot, 0, 0.02);
    one.shouts(0, Some(if elder { 10 } else { 9 }));
    if !elder && one.number() == 2 {
        one.gain(1.0);
    }
    let mut phase = 0;
    loop {
        frame().await;
        let at = one.frame();
        if phase == 0 && one.has_parried() {
            phase = 1;
            one.play(slot, 2, 0.02);
            one.shouts(1, Some(17));
            one.advance();
            one.drift();
            continue;
        }
        if phase == 1 && at >= 5 {
            phase = 2;
            one.sound(22, Channel::Common);
        }
        one.advance();
        one.drift();
        let over = match phase {
            0 => one.is_finished(),
            2 => one.frame() >= 41,
            _ => false,
        };
        if over {
            one.come_to_rest();
        }
    }
}

/// To which side of the opponent a ride goes.
fn ride_to(held: u32) -> Option<f64> {
    const UP_BACK: u32 = UP | BACK;
    const DOWN_BACK: u32 = DOWN | BACK;
    const UP_AHEAD: u32 = UP | AHEAD;
    const DOWN_AHEAD: u32 = DOWN | AHEAD;
    Some(match held & 15 {
        UP => 90.0,
        DOWN => 270.0,
        BACK => 180.0,
        UP_BACK => 135.0,
        DOWN_BACK => 225.0,
        AHEAD => 0.0,
        UP_AHEAD => 45.0,
        DOWN_AHEAD => 315.0,
        _ => return None,
    })
}

/// 0x1FA0D0, 0x1FA370: glides around for as long as the ki lasts.
async fn ride(one: &impl Actor) {
    const SPEED: f64 = 1.1;
    const TURNS: f64 = 4.0 * DEGREE;
    let (slot, low) = (slot_of(one, 11), one.stance() == GROUND);
    let costs = if low { 1.0 / 3.0 } else { 1.0 / 6.0 };
    one.face();
    one.play(slot, 0, 0.02);
    one.reset_commands();
    one.says(8);
    one.pay(20.0, crate::gauges::KI_WAIT);
    one.gain(3.0);
    let (mut phase, mut frames, mut way) = (0, 0, one.angle());
    let (mut waits, mut hums, mut hits) = (20, 15, None);
    let (computer, mut pause) = (one.is_computer(), 0);
    let curve = [UP, DOWN][one.random_below(2)]; // 0x1FA2B8
    let goes = |way: f64| one.set_speed([SPEED * way.sin(), 0.0, SPEED * way.cos()]);
    loop {
        frame().await;
        if phase == 1 {
            if low {
                hums -= 1;
                if hums <= 0 {
                    hums = 15;
                    one.sound(2, Channel::Own);
                }
            }
            one.pay(costs, crate::gauges::KI_WAIT);
            one.round_ki();
            if one.ki() <= 0.0 {
                phase = 2;
                one.halt();
                one.play(slot, 4, 0.02);
                one.advance();
                one.drift();
                one.set_gliding(false);
                continue;
            }
            let held = if computer { curve } else { one.held_from_far() };
            if let Some(side) = ride_to(held).filter(|_| held & GUARD == 0) {
                let goal = remainder(one.aim().1 + side.to_radians());
                let off = (goal - way) % TAU; // so it may overshoot
                way = if off.abs() <= TURNS {
                    goal
                } else if off.rem_euclid(TAU) < PI {
                    way + TURNS
                } else {
                    way - TURNS
                };
                goes(way);
            }
        }
        one.advance();
        one.drift();
        if phase == 0 {
            frames += 1;
            if frames >= 8 {
                phase = 1;
                one.set_gliding(true);
                hits = Some(one.held_hits());
                goes(way);
            }
        } else if phase == 1 {
            one.set_angle(remainder(way));
            waits -= 1;
            let mut pressed = if computer { 0 } else { one.pressed(BLOWS) };
            if computer && waits <= 0 {
                pause -= 1; // 0x1FA70C
                if pause <= 0 {
                    (pressed, pause) = (LIGHT, (30.0 * one.random()) as i64);
                }
            }
            if waits <= 0 && pressed != 0 {
                waits = 25;
                let record = 0x4ADD90 + RECORD * i64::from(pressed & LIGHT == 0);
                let shot = Shot::new("c_seeker", record, HEAD).look("e09248");
                let shot = shot.at([1.3, -1.7, 0.0]).hits(&hits);
                one.throw(shot.with("turn", With::Part(one.aim().1 - way)));
                one.sound(37, Channel::Common);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// How a staff grows, by the frame.
type Keys = [(i64, f64); 5];
/// Of each blow with it: 0x47ED00.
const STAFFS: [Keys; 4] = [
    [(77, 0.0), (81, 1.0), (84, 1.0), (90, 0.0), (999, 0.0)],
    [(77, 0.0), (81, 1.0), (90, 1.0), (97, 0.0), (999, 0.0)],
    [(10, 0.0), (12, 1.0), (15, 1.0), (20, 0.0), (999, 0.0)],
    [(10, 0.0), (14, 1.0), (23, 1.0), (27, 0.0), (999, 0.0)],
];

/// 0x2D9900, 0x2D9DA0: in the hand, and how much longer it is.
struct Pole {
    grows: f64,
    keys: Keys,
    at: usize,
    long: f64,
    slope: f64,
}

impl Pole {
    fn new(keys: Keys) -> Self {
        Self {
            grows: 0.0,
            keys,
            at: 0,
            long: 0.0,
            slope: 0.0,
        }
    }

    fn swing(&mut self, keys: Keys) {
        let grows = self.grows;
        *self = Self {
            grows,
            ..Self::new(keys)
        };
    }

    /// 0x2017F0: how long it is now.
    fn step(&mut self, frame: i64) -> f64 {
        if let [(start, long), (end, value), ..] = self.keys[self.at..] {
            if frame >= start {
                self.long = long;
                self.at += 1;
                self.slope = (value - long) / (end - start) as f64;
            }
        }
        self.long += self.slope;
        1.0 + self.grows * self.long
    }
}

/// 0x200D50, 0x200F40: a blow that grows while held, and two more.
async fn staff(one: &impl Actor, heavy: bool) {
    let (slot, mut index) = (slot_of(one, 21), if heavy { 7 } else { 0 });
    one.face();
    one.play(slot, index, 0.02);
    let (mut pole, mut phase) = (Pole::new(STAFFS[usize::from(heavy)]), 0);
    one.set_staff(Some(1.0));
    one.gain(2.0);
    let mut humming = false;
    let expect = || one.expect(&[&[BLOWS]], &[]);
    expect();
    let strikes = |index: usize, angle: f64, blend| {
        one.turn(angle.to_radians());
        one.play(slot, index, blend);
        one.advance();
    };
    loop {
        frame().await;
        one.advance();
        one.turn(AIM);
        one.drift();
        let (at, more) = (one.frame(), goes_on(one));
        let again = |index| {
            strikes(index, 10.0, 0.0);
            expect();
            one.set_staff(Some(1.0));
            one.gain(2.0);
        };
        match phase {
            0 => {
                if at < 8 {
                    continue;
                }
                if one.held_near() & BLOWS != 0 {
                    pole.grows += 1.0 / 15.0; // 0x201730
                    if !humming {
                        humming = true;
                        one.sound(49, Channel::Common);
                    }
                    if at < 77 {
                        continue;
                    }
                }
                (phase, index) = (1, index + 1);
                one.sound(33, Channel::Voice);
                one.sound(1, Channel::Own);
                strikes(index, 30.0, 0.02);
            }
            1 | 21 => {
                one.set_staff(Some(pole.step(at)));
                if one.has_changed() {
                    phase += 1;
                } else if at >= if phase == 1 { 90 } else { 20 } && more {
                    (phase, index) = (if phase == 1 { 20 } else { 30 }, index + 2);
                    again(index);
                }
            }
            2 => {
                if at >= if heavy { 110 } else { 13 } {
                    phase = 3;
                    one.set_staff(None);
                }
            }
            3 => {
                if one.is_finished() || !heavy && at >= 18 {
                    one.come_to_rest();
                }
            }
            20 | 30 => {
                if at >= 9 {
                    pole.swing(STAFFS[if phase == 20 { 2 } else { 3 }]);
                    one.sound(if phase == 20 { 33 } else { 26 }, Channel::Voice);
                    one.sound(1, Channel::Own);
                    phase += 1;
                }
            }
            31 => {
                one.set_staff(Some(pole.step(at)));
                phase += i64::from(one.has_changed());
            }
            22 | 32 => {
                if at >= if phase == 22 { 9 } else { 14 } {
                    phase = 40;
                    one.set_staff(None);
                }
            }
            _ => {
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
        }
    }
}

/// 0x201A90, 0x201B80: throws a blade; it comes back.
async fn blade(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 22), if heavy { 3 } else { 0 }, 0.02);
    one.gain(3.0);
    let mut thrown = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !thrown {
            if one.frame() >= 13 {
                thrown = true;
                let record = 0x4AE3C0 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_blade", record, AT_FEET).look("e10346");
                let shot = shot.at([0.0, 10.0, 8.0]);
                let shot = shot.with("back", With::Record(record + 2 * RECORD));
                one.throw(shot.with("spin", With::Turns([30.0, 0.0, 0.0])));
                one.shouts(0, None);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x201F40, 0x202010: a wind that is slow at first, or at last.
async fn whirlwind(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 23), if heavy { 3 } else { 0 }, 0.02);
    one.gain(2.0);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 2 {
            phase = 1;
            one.set_fan(true);
        }
        if phase == 1 && at >= 21 {
            phase = 2;
            one.sound(4, Channel::Own);
        }
        if phase == 2 && at >= 22 {
            phase = 3;
            let more = RECORD * i64::from(heavy);
            let shot = Shot::new("c_gust", 0x4AE4E0 + more, AT_FEET).look("e10260");
            let shot = shot
                .at([0.0, 10.0, 8.0])
                .level(2)
                .with("heavy", With::Is(heavy));
            one.throw(shot.with("burst", With::Record(0x4AFF70 + more)));
            one.sound(36, Channel::Voice);
            one.sound(5, Channel::Own);
        } else if phase == 3 && at >= 52 {
            phase = 4;
            one.set_fan(false);
        }
        if at >= 55 {
            one.come_to_rest();
        }
    }
}

/// 0x2308A0, 0x230920: a super that hits in front again and again.
async fn shout(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 118), 0, 0.02);
    one.set_still(true);
    one.sound(25, Channel::Voice);
    one.keep_safe_for(11);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 4 {
                phase = 1;
                one.spend(FOR_SUPERS);
                one.stop_time("Head");
            }
        } else if phase == 1 {
            if at >= 12 {
                phase = 2;
                let shot = Shot::new("c_shout", 0x4B19E0, AT_FEET);
                one.throw(shot.at([0.0, 10.0, 10.0]));
                one.sound(50, Channel::Common);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x236350, 0x236440: suddenly he is there, and strikes.
async fn flash_blow(one: &impl Actor, heavy: bool) {
    // How long before it he is gone, and how far that takes him.
    let (leaves, far) = if heavy { (20, 60.0) } else { (16, 30.0) };
    let slot = slot_of(one, 57);
    one.face();
    one.play(slot, 0, 0.02);
    one.set_careful(true);
    one.gain(5.0);
    let flare = |bone, down, group| {
        let [x, y, z] = one.reach(one, bone, [0.0; 3]);
        one.flare_at("eff/e27/e27294", [x, y - down, z], Some(group));
    };
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 0 {
            if at >= leaves - 8 {
                phase = 1;
                flare("HipBone", 0.0, 1);
            }
        } else if phase == 1 {
            if at >= leaves || over {
                phase = 2;
                let (place, way) = (one.mover().position, one.toward_opponent(None));
                one.set_position(std::array::from_fn(|axis| place[axis] + far * way[axis]));
                one.settle();
                one.play(slot, 1, 0.02);
                one.shouts(0, None);
            }
        } else if phase == 2 {
            phase = 3;
            flare("HipBone", 0.0, 1);
            one.sound(14, Channel::Common);
        } else if phase == 3 {
            if at >= 4 || over {
                phase = 4;
                if one.is_grounded() {
                    flare("LFoot", 1.0, 0);
                }
            }
        } else if at >= 36 || over {
            one.set_careful(false);
            one.come_to_rest();
        }
    }
}

/// 0x236A50, 0x236B80: changes his sword; with the other he is slow.
async fn other_sword(one: &impl Actor) {
    one.face();
    one.change_sword();
    one.sword(Sword::Drawn, 0);
    let index = if one.has_other_sword() { 2 } else { 0 };
    one.play(slot_of(one, 58), index, 0.17);
    one.gain(1.0);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            phase = 1;
            one.sound(20, Channel::Voice);
        } else if phase == 1 {
            if one.frame() >= 20 {
                phase = 2;
                let hand = one.reach(one, "RHand", [0.0; 3]);
                one.flare_at("eff/e27/e27295", hand, None);
            }
        } else if one.frame() >= 35 || one.is_finished() {
            one.sword(Sword::Sheathed, 0);
            one.come_to_rest_in(STAND);
        }
    }
}

/// 0x234590, 0x234740: one, and another when one presses again.
async fn two_shots(one: &impl Actor, heavy: bool) {
    // When each leaves, and how much before the end of the motion one may move
    // again: after one or two, by stance and strength (0x484B70).
    const LEAVES: [i64; 2] = [14, 10];
    const SPITS_END: [[i64; 4]; 2] = [[-4, -3, -6, -5], [-9, -8, -11, -10]];
    let kind = usize::from(heavy) + if one.is_grounded() { 0 } else { 2 };
    let (slot, mut heavy) = (slot_of(one, 55), heavy);
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(2.0);
    let (mut phase, mut time, mut fired) = (0, -1, 0);
    let (mut waits, mut end, mut hits) = (0, 0, None);
    one.expect(&[&[LIGHT], &[HEAVY]], &[]);
    if one.is_computer() && one.random() < 0.8 {
        one.set_count(usize::from(heavy), 1); // 0x2346F4
    }
    loop {
        frame().await;
        time += 1;
        if phase == 0 || phase == 2 {
            one.advance();
            one.drift();
            if time < LEAVES[fired] {
                continue;
            }
            if fired == 0 {
                hits = Some(one.held_hits());
            }
            let record = 0x4B1FB0 + RECORD * i64::from(heavy);
            let bone = if fired != 0 { LEFT_HAND } else { RIGHT_HAND };
            let shot = Shot::new("c_spat", record, bone).hits(&hits);
            one.throw(shot.level(1 + i64::from(heavy)));
            one.sound(15, Channel::Voice);
            one.sound(31, Channel::Common);
            end = one.length() + SPITS_END[fired][kind];
            (fired, waits) = (fired + 1, 30);
            phase = if fired < 2 { 1 } else { 100 };
            continue;
        }
        if phase == 1 {
            let light = one.count(0) != 0;
            if one.frame() >= 15 && (light || one.count(1) != 0) {
                (phase, time, heavy) = (2, 0, !light);
                one.play(slot, 1, 0.17);
                one.advance();
                one.gain(1.0);
                continue;
            }
            waits -= 1;
            if waits <= 0 {
                phase = 100;
            }
        }
        one.advance();
        one.drift();
        if one.frame() >= end || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x235250, 0x2353D0: a kick through the air, and with heavy one more.
async fn dart(one: &impl Actor, heavy: bool) {
    // How far a kick gets in how many frames (0x235930).
    const FAR: f64 = 33.75;
    const TIME: f64 = 15.0;
    /// Against shots and blows.
    const ALL_HITS: i64 = 3;
    let (slot, mut phase) = (slot_of(one, 56), 0);
    one.face();
    one.play(slot, usize::from(heavy), 0.02);
    one.set_careful(true);
    one.set_still(true);
    one.set_armour(ALL_HITS);
    one.gain(5.0);
    let mut last = 0;
    let mut whistle = Whistle {
        firsts: VecDeque::new(),
        number: 14,
    };
    loop {
        frame().await;
        one.advance();
        one.turn(AIM);
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 0 {
            phase = 1;
            last = one.hits().first().map_or(0, |hit| hit.last);
        }
        match phase {
            1 => {
                if at >= 16 {
                    phase = 2;
                    let way = one.toward_opponent(Some(PI / 4.0));
                    let speed = way.map(|part| part * FAR / TIME);
                    one.set_speed(speed);
                    one.set_drag(speed.map(|part| -part / (2.0 * TIME)));
                    one.shouts(0, None);
                    one.sound(53, Channel::Common);
                    whistle = Whistle::new(one);
                }
            }
            2 => {
                whistle.step(one);
                if at >= last {
                    one.set_armour(0);
                    phase = if heavy { 20 } else { 10 };
                }
            }
            10 => {
                if at >= 55 || over {
                    one.come_to_rest();
                }
            }
            20 => {
                if over {
                    phase = 30;
                    one.play(slot, 4, 0.02);
                    one.advance();
                    one.set_still(false);
                    one.shouts(0, None);
                    one.gain(2.0);
                    whistle = Whistle::new(one);
                }
            }
            _ => {
                whistle.step(one);
                if at >= 47 || over {
                    one.come_to_rest();
                }
            }
        }
    }
}

/// 0x234D90, 0x234E90: a breath that hits again and again.
async fn gale(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 120), 0, 0.02);
    one.sound(22, Channel::Voice);
    one.keep_safe_for(10);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 5 {
                phase = 1;
                one.spend(FOR_SUPERS);
                one.stop_time("Head");
            }
        } else if phase == 1 {
            if at >= 11 {
                phase = 2;
                one.sound(66, Channel::Common);
                let shot = Shot::new("c_gale", 0x4B2040, RIGHT_HAND).look("e03253");
                one.throw(shot.at([-2.0, -5.0, 0.0]));
            }
        } else if phase == 2 {
            if at >= 19 {
                phase = 3;
                one.sound(21, Channel::Voice);
            }
        } else if at >= 60 || one.is_finished() {
            one.come_to_rest();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_staff_grows_and_shrinks() {
        let mut pole = Pole::new(STAFFS[2]);
        pole.grows = 2.0;
        let long: Vec<_> = (9..22).map(|frame| pole.step(frame)).collect();
        assert_eq!(long[0], 1.0);
        assert_eq!(long[2], 3.0);
        assert!((long[10] - 1.0).abs() < 1e-9 && long[12] < 1.0 + 1e-9);
    }

    #[test]
    fn a_ride_goes_to_eight_sides() {
        let sides: Vec<_> = (0..16).filter_map(ride_to).collect();
        assert_eq!(sides.len(), 8);
        assert_eq!(ride_to(UP | DOWN), None);
    }
}
