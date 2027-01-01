//! Grabbing the opponent and throwing it: each fighter has two throws of its
//! own, the second one with back held.
use std::f64::consts::PI;

use crate::actor::{Actor, Blow, Channel, Sword};
use crate::grip::{Grip, LetGo, BOUNCES, FALL, FLOORED, HELD, LIE, LIE_FACE, SENT_DOWN, TUMBLES};
use crate::mover::{AIR, GROUND, HOVERING};
use crate::script::frame;
use crate::space::length;

const HIT: i64 = 36;
const THROWS: i64 = 50;
const RECOVER: i64 = 55;
const BACK: u32 = 4;
const LONG_SAFE: i64 = 240;
/// What one calls who is sent up.
const LAUNCHED: i64 = 2;

/// 0x1DB0E0, 0x1DB200: reach out; what it touches is thrown.
pub async fn grab<A: Actor>(one: A) {
    one.face();
    one.play(if one.stance() == HOVERING { 525 } else { 225 }, 0, 0.02);
    one.set_backward(one.holds(BACK));
    one.halt();
    loop {
        frame().await;
        one.advance();
        one.drift();
        if one.is_finished() {
            one.enter(RECOVER);
        }
    }
}

/// 0x1DFBA0: whoever holds it moves it.
pub async fn held<A: Actor>(one: A) {
    one.halt();
    one.set_still(false);
    one.set_stance(AIR);
    loop {
        frame().await;
    }
}

/// 0x1DAF30
pub async fn throw<A: Actor>(one: A) {
    one.set_still(false);
    one.sound(42, Channel::Common);
    one.tell_throw(); // 0x31AB30
    let number = one.number();
    let grip = Grip::new(one);
    match number {
        1 => goku(grip).await,
        2 | 29 => vegeta(grip).await,
        3 | 30 => piccolo(grip).await,
        4 => krillin(grip).await,
        5 | 27 => gohan(grip).await,
        9 | 11 => frieza(grip).await,
        10 => chichi(grip).await,
        12 => trunks(grip).await,
        22 => cell(grip).await,
        23 => android16(grip).await,
        26 => buu(grip).await,
        _ => android17(grip).await,
    }
}

/// 0x31A8E0, 0x31ABD0: round and round, and down out of a leap.
async fn goku<A: Actor>(mut grip: Grip<A>) {
    const SWINGS_ROUND: [i64; 7] = [44, 63, 79, 93, 104, 114, 124]; // 0x4A1590
    grip.spins = true;
    grip.begin(0, 3, 9.0, 0.02, false);
    grip.rising(true);
    grip.hits = grip.me.motion_hits();
    let (mut phase, mut timer, mut says) = (0, 0, true);
    loop {
        frame().await;
        timer += 1;
        if SWINGS_ROUND.contains(&timer) {
            grip.me.sound(43, Channel::Common);
        }
        grip.me.advance();
        grip.me.set_unpushed();
        grip.me.keep_safe();
        if says && phase == 0 && grip.frame() >= 20 {
            says = false;
            grip.say(21);
        }
        if grip.held {
            grip.it.advance();
            grip.it.set_unpushed();
            grip.it.keep_safe();
        }
        if phase <= 1 && grip.is_over() {
            phase = if phase != 0 || !grip.back { 2 } else { 1 };
            grip.mine(phase, 0.02);
            grip.its(3 + phase, 0.02);
            if phase == 2 || grip.back {
                grip.say(22);
            }
        } else if phase == 2 && grip.is_its_over() {
            phase = 3;
            let [x, _, z] = grip.me.ahead();
            grip.me.set_speed([-2.0 * x, 2.0, -2.0 * z]);
            grip.me.set_pull([0.06 * x, -0.105, 0.06 * z]);
            grip.rising(false);
            grip.it.set_angle(grip.me.angle());
            grip.it.turn_round();
            let damage = grip.damage_of(&grip.hits, 1);
            grip.let_go(LetGo::new(3.0, -45.0, -0.1).then(BOUNCES).hurts(damage));
            grip.its(6, 0.02);
            grip.hurt(0);
            grip.it.keep_safe_for(LONG_SAFE);
            grip.me.sound(44, Channel::Common);
            grip.held = false;
        } else if phase == 3 && grip.me.speed()[1] <= 0.0 {
            phase = 4;
            let (speed, pull) = (grip.me.speed(), grip.me.pull());
            grip.me.set_speed([0.0, speed[1], 0.0]);
            grip.me.set_pull([0.0, pull[1], 0.0]);
        } else if phase == 4 && grip.is_over() {
            grip.me.enter(FALL);
            grip.me.play(736, 1, 0.17);
            continue;
        }
        grip.drift(&grip.me);
        if grip.held {
            grip.drift_over(&grip.it);
            grip.keep();
        }
    }
}

/// 0x31C620, 0x31C850: thrown up, and a blast sent after it.
async fn vegeta<A: Actor>(grip: Grip<A>) {
    let (mine, its) = if grip.back { (4, 5) } else { (0, 2) };
    grip.begin(mine, its, 9.0, 0.02, false);
    grip.careful(true);
    loop {
        frame().await;
        grip.step();
        if grip.is_over() {
            break;
        }
    }
    if grip.back {
        grip.turn();
    }
    grip.mine_next(1, 0.0);
    grip.its_next(3, 0.0);
    grip.let_go(LetGo::new(1.75, 75.0, -0.038));
    grip.me.sound(43, Channel::Common);
    let mut waits = true;
    loop {
        frame().await;
        grip.step_as(true, false, false);
        if waits && grip.frame() >= 43 {
            waits = false;
            grip.me.shoot_own("vegeta");
            grip.me.sound(31, Channel::Common);
            grip.say(if grip.me.number() == 2 { 15 } else { 14 });
        } else if !waits && grip.is_over() {
            grip.rest(false);
        }
    }
}

/// 0x31F780, 0x31FA60: whirled round by a long arm, then a blast.
async fn piccolo<A: Actor>(mut grip: Grip<A>) {
    grip.spins = true;
    let (mine, its) = if grip.back { (4, 5) } else { (0, 2) };
    grip.begin(mine, its, 9.0, 0.02, false);
    grip.it.set_rising(true);
    let old = grip.me.number() == 30;
    grip.say(if old { 14 } else { 10 });
    loop {
        frame().await;
        grip.step();
        if grip.is_over() {
            break;
        }
    }
    if !old {
        grip.say(15);
    }
    grip.mine(1, 1.0 / 12.0);
    grip.its(3, 0.02);
    loop {
        frame().await;
        grip.step();
        if grip.frame() >= 41 {
            break;
        }
    }
    grip.me.shoot_own("piccolo");
    grip.me.sound(31, Channel::Common);
    grip.it.play(158, 0, 0.5);
    grip.it.advance();
    grip.let_go(LetGo::new(1.85, 65.0, -0.08));
    loop {
        frame().await;
        grip.step_as(true, false, false);
        if grip.is_over() {
            grip.rest(false);
        }
    }
}

/// 0x3224F0, 0x322780: a kick, a leap onto it, and off again.
async fn krillin<A: Actor>(mut grip: Grip<A>) {
    let high = grip.it.stance() != GROUND; // here the other one's
    (grip.high, grip.slot) = (high, if high { 526 } else { 226 });
    let (me, it) = (&grip.me, &grip.it);
    it.enter(HELD);
    it.face();
    let ([x, _, z], [a, b, c]) = (it.ahead(), it.mover().position);
    me.set_position([a + 9.0 * x, b, c + 9.0 * z]);
    me.face();
    me.play(grip.slot, 0, 0.05);
    it.follow_of(me, grip.slot, 1, 0.02);
    grip.careful(true);
    grip.hits = me.motion_hits();
    let (me, it) = (&grip.me, &grip.it);
    let (mut phase, mut step, mut last) = (1, [0.0; 2], 95);
    frame().await;
    let [x, y, z] = me.mover().position;
    me.set_position([x + 0.01, y, z]); // as the game does (0x323364)
    let mut first = true;
    loop {
        if !first {
            frame().await;
        }
        first = false;
        me.advance();
        me.drift();
        me.set_unpushed();
        me.keep_safe();
        let at = grip.frame();
        match phase {
            1 if at >= 19 => {
                grip.in_front(13.0);
                phase = 2;
                grip.strike(0);
                grip.struck(Some(1), grip.spark_of(0));
                grip.say(12);
            }
            2 if at >= 35 => {
                phase = 3;
                me.sound(10, Channel::Common);
            }
            3 if at >= 44 => {
                phase = 4;
                me.set_still(true);
                let (spot, last) = (me.reach(it, "Head", [0.0, -5.0, 0.0]), me.mover().last);
                step = [0, 2].map(|axis| (spot[axis] - last[axis]) / 43.0);
            }
            4 => {
                let [x, y, z] = me.mover().position;
                let up = me.moved()[1] * me.size();
                me.set_position([x + step[0], y + up, z + step[1]]);
                me.set_tumble(me.tumble() + TUMBLES[0]);
                if at >= 87 {
                    phase = 10;
                    me.set_still(false);
                    if high {
                        grip.mine(3, 0.0);
                        me.drift();
                        last = 7;
                    }
                }
            }
            10 if at >= last => {
                phase = 11;
                grip.strike(1);
                grip.struck(None, grip.spark_of(1));
                me.sound(17, Channel::Common);
                grip.say(17);
                it.cry(LAUNCHED);
                if high {
                    phase = 15;
                    it.set_careful(false);
                    it.play(161, 1, 0.0);
                    grip.let_go(LetGo::new(3.1, -90.0, -0.1).then(BOUNCES));
                }
            }
            11 if at >= 111 => phase = if grip.back { 20 } else { 12 },
            12 if grip.is_over() => {
                phase = 30;
                grip.mine(2, 0.0);
                me.drift();
            }
            15 if at >= 31 => {
                phase = 30;
                if grip.back {
                    phase = 25;
                    let [x, _, z] = me.toward_opponent(None);
                    let flat = match length(&[x, z]) {
                        0.0 => 1.0,
                        flat => flat,
                    };
                    me.set_speed([2.0 * x / flat, 0.0, 2.0 * z / flat]);
                }
            }
            20 => {
                me.turn_by(PI / 8.0);
                if grip.is_over() {
                    phase = 30;
                    grip.mine(2, 0.0);
                    me.drift();
                }
            }
            25 => {
                me.turn_by(-0.241661);
                if at >= 45 {
                    phase = 30;
                    me.set_speed([0.0; 3]);
                }
            }
            30 if grip.is_over() => {
                // It stands on its feet again.
                me.set_still(false);
                grip.rest(true);
                if it.state() == HELD {
                    it.enter(LIE_FACE);
                }
            }
            _ => {}
        }
        if me.state() == THROWS && (!high || phase < 11) {
            it.advance(); // it lies there
            it.drift();
            it.set_unpushed();
            it.keep_safe();
        }
    }
}

/// 0x3250D0, 0x325300: kicked up, overtaken, and struck down.
async fn gohan<A: Actor>(mut grip: Grip<A>) {
    let young = grip.me.number() == 5;
    grip.it.enter(HELD);
    grip.it.face();
    grip.in_front(9.0 * grip.me.size());
    grip.me.play(grip.slot, 0, 0.05);
    grip.it.follow_of(&grip.me, grip.slot, 1, 0.02);
    grip.hits = grip.me.motion_hits();
    let (mut phase, mut timer, mut plays) = (1, 0, true);
    loop {
        frame().await;
        let (me, it) = (&grip.me, &grip.it);
        if plays {
            me.advance();
        }
        me.drift();
        if grip.held {
            it.advance();
            it.drift_over();
            grip.keep();
        }
        grip.guard(true);
        timer += 1;
        let at = grip.frame();
        if phase == 1 && at >= 20 {
            (phase, timer) = (2, 0);
            let [x, _, z] = it.ahead();
            let away = match (young, grip.back) {
                (true, _) => 0.0,
                (false, true) => 0.1,
                (false, false) => -0.1,
            } * it.size();
            it.set_speed([away * x, 3.2, away * z]);
            it.set_drag([0.0, -0.05, 0.0]);
            it.play(154, 0, 0.02);
            it.set_careful(true);
            grip.strike(0);
            grip.struck(None, 4);
            me.sound(17, Channel::Common);
            grip.say(if young { 12 } else { 14 });
        } else if phase == 2 && timer >= 10 {
            (phase, timer) = (3, 0);
            grip.its_next(4, 0.17);
        }
        if phase == 3 && grip.is_over() {
            (phase, timer) = (10, 0);
            me.sound(10, Channel::Common);
            me.set_speed([0.0, 4.2, 0.0]);
            me.set_drag([0.0, -0.093, 0.0]);
            me.set_careful(true);
        } else if phase == 10 && timer >= 10 {
            (phase, timer, plays) = (11, 0, false);
            grip.its_next(5, 0.17);
            if grip.back {
                me.set_angle(it.angle());
                let ([x, _, z], [a, _, c]) = (it.ahead(), it.mover().position);
                let high = me.mover().position[1];
                me.set_position([a - 9.0 * x, high, c - 9.0 * z]);
            }
            grip.mine_next(2, 0.02);
            me.sword(Sword::Drawn, 0); // 0x391390: only 27 has one
            me.sword(Sword::Glows, 0);
        } else if phase == 11 && timer >= 5 {
            (phase, plays) = (20, true);
        } else if phase == 20 && at >= if young { 19 } else { 21 } {
            (phase, timer) = (21, 0);
            grip.let_go(LetGo::new(3.0, -90.0, it.fall()).then(BOUNCES));
            it.set_careful(false);
            grip.strike(1);
            grip.struck(young.then_some(1), if young { 5 } else { 6 });
            if !young {
                me.sound(24, Channel::Common);
            }
            grip.say(if young { 9 } else { 13 });
            it.keep_safe_for(LONG_SAFE);
            me.set_rising(false);
            grip.held = false;
        } else if phase == 21 && timer >= 12 {
            phase = 30;
        }
        let me = &grip.me;
        if phase == 30 && grip.is_over() {
            phase = 31;
            me.play(431, 0, 0.17);
            me.sword(Sword::Sheathed, 0);
            me.set_pull([0.0, me.fall(), 0.0]);
            me.set_drag([0.0; 3]);
        } else if phase == 31 && me.is_grounded() {
            me.set_careful(false);
            me.enter(FALL);
        }
    }
}

/// One of the blows of Frieza.
#[derive(Clone, Copy, Debug)]
pub struct Strike {
    /// Where it appears next to the other, and how it is turned.
    pub along: f64,
    pub up: f64,
    pub turn: f64,
    pub plays: usize,
    pub frame: i64,
    /// How it sends the other off.
    pub rise: f64,
    pub speed: f64,
    pub pull: f64,
    pub turns_round: bool,
    /// What that one plays; the last one strikes it down.
    pub its: Option<usize>,
    pub sound: i64, // 0x2D83BC
}

const fn strike(
    (along, up, turn): (f64, f64, f64),
    (plays, frame): (usize, i64),
    (rise, speed, pull): (f64, f64, f64),
    turns_round: bool,
    (its, sound): (Option<usize>, i64),
) -> Strike {
    Strike {
        along,
        up,
        turn,
        plays,
        frame,
        rise,
        speed,
        pull,
        turns_round,
        its,
        sound,
    }
}

/// 0x491F40
pub const STRIKES: [Strike; 6] = [
    strike(
        (0.0, 0.0, 180.0),
        (0, 11),
        (85.0, 3.0, -0.1),
        true,
        (Some(3), 2),
    ),
    strike(
        (-10.0, -5.0, 0.0),
        (2, 8),
        (15.0, 2.8, -0.08),
        true,
        (Some(3), 1),
    ),
    strike(
        (-25.0, 0.0, 0.0),
        (5, 8),
        (-60.0, 1.5, -0.05),
        true,
        (Some(6), 0),
    ),
    strike(
        (3.0, -15.0, 180.0),
        (7, 9),
        (90.0, 2.4, -0.06),
        true,
        (Some(8), 1),
    ),
    strike(
        (-14.0, -15.0, 0.0),
        (7, 9),
        (90.0, 2.4, -0.06),
        false,
        (Some(8), 1),
    ),
    strike((0.0, 0.0, 0.0), (0, 3), (-90.0, 3.0, -0.1), true, (None, 2)),
];

/// Only the thrower moves; the other flies on by itself.
fn free<A: Actor>(grip: &Grip<A>) {
    grip.step_as(true, true, false);
}

/// 0x2D7E30, 0x2D8040: gone, and there again before it comes down.
async fn frieza<A: Actor>(mut grip: Grip<A>) {
    grip.begin(0, 1, 9.0, 0.17, false);
    grip.careful(true);
    grip.hits = grip.me.motion_hits();
    let (me, it) = (&grip.me, &grip.it);
    let (strikes, falls) = if me.number() == 9 { (16, 24) } else { (11, 18) };
    let (mut first, mut says) = (true, true);
    for number in [0, 1, 2, if grip.back { 4 } else { 3 }, 5] {
        let strike = STRIKES[number];
        if number == 5 {
            while !grip.is_over() {
                frame().await;
                free(&grip);
            }
            me.set_speed([0.0, 3.3, 0.0]);
            me.set_pull([0.0, -0.1, 0.0]);
            grip.mine_next(10, 0.0);
            for count in 0..30 {
                frame().await;
                free(&grip);
                me.set_tumble(me.tumble() + TUMBLES[if count < 15 { 1 } else { 2 }]);
            }
            grip.mine(11, 0.0);
            grip.say(falls);
        } else if !first {
            loop {
                frame().await;
                free(&grip);
                if grip.is_over() {
                    break;
                }
            }
            let ([x, _, z], [a, b, c]) = (it.ahead(), it.mover().position);
            me.set_position([a + strike.along * x, b + strike.up, c + strike.along * z]);
            me.set_angle(it.angle());
            me.turn_by(strike.turn.to_radians());
            grip.mine(strike.plays, 0.0);
            me.sound(0, Channel::Own);
            grip.say(strikes);
        }
        loop {
            frame().await;
            if first {
                grip.step();
            } else {
                free(&grip);
            }
            if says {
                says = false;
                grip.say(strikes);
            }
            if grip.frame() >= strike.frame {
                break;
            }
        }
        first = false;
        it.set_careful(false);
        it.set_angle(me.angle());
        if strike.turns_round {
            it.turn_round();
        }
        let then = if strike.its.is_none() {
            BOUNCES
        } else {
            FLOORED
        };
        grip.let_go(LetGo::new(strike.speed, strike.rise, strike.pull).then(then));
        match strike.its {
            None => {
                it.follow_of(me, 458, 0, 0.0);
                me.set_pull([0.0, -0.05, 0.0]);
                grip.hurt(1);
                grip.struck(Some(strike.sound), 5);
            }
            Some(its) => {
                grip.its_next(its, 0.0);
                grip.hurt(0);
                grip.struck(Some(strike.sound), 4);
            }
        }
        it.advance();
    }
    loop {
        frame().await;
        free(&grip);
        if me.is_grounded() {
            grip.rest(true);
        }
    }
}

/// 0x2DB3C0, 0x2DB6B0: slaps, and a last one that sends it off.
async fn chichi<A: Actor>(mut grip: Grip<A>) {
    grip.spins = true;
    grip.begin(1, 0, 9.0, 0.02, true);
    grip.rising(true);
    grip.hits = grip.me.motion_hits();
    let mut slaps = [37, 45, 53, 61, 69, 77].into_iter().peekable();
    let mut says = [6, 34, 42, 50, 58, 66, 74].into_iter().peekable(); // 0x4935A0
    let mut phase = 0;
    loop {
        frame().await;
        grip.step();
        let at = grip.frame();
        if phase == 0 {
            if let Some(first) = says.next_if(|&first| at >= first) {
                grip.say(if first == 6 { 32 } else { 23 });
            }
            if slaps.next_if(|&first| at >= first).is_some() {
                grip.hurt(0);
                grip.struck(Some(0), 0);
            } else if grip.is_over() {
                phase = 1;
                grip.mine_next(if grip.back { 3 } else { 2 }, 0.02);
            }
        } else if phase == 1 && grip.is_its_over() {
            phase = 2;
            let (me, it) = (&grip.me, &grip.it);
            if grip.back {
                it.turn_round();
            }
            let [x, _, z] = it.ahead();
            me.set_careful(false);
            me.set_rising(false);
            grip.let_go(LetGo::new(0.0, 0.0, -0.11));
            it.set_speed([-4.0 * x, 0.0, -4.0 * z]);
            it.play(458, 0, 0.0);
            it.advance();
            grip.hurt(1);
            grip.struck(Some(1), 5);
            grip.say(26);
            grip.held = false;
        } else if phase == 2 && grip.is_over() {
            grip.rest(true);
        }
    }
}

/// How far the throw of Trunks is.
struct Cuts {
    /// What the other one plays.
    part: i64,
    count: usize,
    /// The hit that cut it last.
    last: Option<usize>,
    /// It was sent to the floor.
    sent: bool,
}

/// One hit of the motion, when its frames begin.
fn slash<A: Actor>(grip: &Grip<A>, cuts: &mut Cuts) -> bool {
    let (me, it, now) = (&grip.me, &grip.it, grip.frame());
    let before = me.seen_frame();
    let hits: Vec<Blow> = me.hits();
    let Some(blow) = hits.iter().find(|blow| blow.last >= before) else {
        return false;
    };
    if cuts.last == Some(blow.id) || !(blow.first..blow.last).contains(&now) {
        return false;
    }
    let [x, _, z] = me.ahead();
    if cuts.count < 3 {
        if !grip.back && cuts.count >= 2 {
            grip.its_next(2, 0.02);
        } else {
            it.follow_of(me, 154, 0, 0.02);
            it.set_still(true);
        }
    } else if it.is_grounded() {
        grip.its_next(6, 0.02);
    } else {
        it.enter_hit(SENT_DOWN, Some(FLOORED), 0.0);
        cuts.sent = true;
        cuts.part += 1;
    }
    grip.hurt_by(blow); // 0x30E270
    me.spark(blow.spark, it.mover().position);
    if cuts.count < 3 {
        it.struck(0);
    } else {
        me.sound(24, Channel::Common);
        grip.say(21);
    }
    // 0x2E6A60 and 0x2EBC20: how far a cut pushes, only for one frame.
    let far = [4.0, 3.0, 4.0, 4.0][cuts.count.min(3)];
    it.set_speed([far * x, 0.0, far * z]);
    it.set_drag([-far * x, 0.0, -far * z]);
    cuts.last = Some(blow.id);
    cuts.count += 1;
    true
}

/// 0x2EAD00, 0x2EB0A0, 0x2EB530: strikes while the sword is in the air.
///
/// He throws it up, leaps, catches it and cuts from above.
async fn trunks<A: Actor>(grip: Grip<A>) {
    let (me, it, back) = (&grip.me, &grip.it, grip.back);
    me.play(grip.slot, 0, 0.05);
    it.enter(HELD);
    grip.in_front(11.0);
    it.face();
    let mut cuts = Cuts {
        part: 0,
        count: 0,
        last: None,
        sent: false,
    };
    let (mut phase, mut angle, mut fell) = (0, 0.0, false);
    loop {
        frame().await;
        me.advance();
        me.drift();
        if !fell {
            it.advance();
            it.drift_over();
            grip.keep();
            fell = it.state() == HIT;
        }
        for one in [me, it] {
            one.set_unpushed();
            one.keep_safe();
        }
        let at = grip.frame();
        match phase {
            0 if at >= 3 => {
                phase = 1;
                grip.in_front(8.5);
            }
            0 => {}
            1 => {
                me.sword(Sword::Drawn, 9);
                phase += i64::from(at >= 9);
            }
            2 => {
                me.sword(Sword::Rises, 27);
                if at >= 27 {
                    phase = 3;
                    it.set_careful(false);
                }
            }
            3 => {
                slash(&grip, &mut cuts);
                if !back {
                    me.sword(Sword::Called, 53);
                }
                if at >= if back { 63 } else { 53 } {
                    phase = 4;
                    me.set_careful(true);
                    cuts.part += 1;
                }
            }
            4 if back => {
                phase = 5;
                grip.mine_next(3, 0.0);
            }
            4 => {
                slash(&grip, &mut cuts);
                if at >= 63 {
                    phase = 5;
                    me.set_still(false);
                    me.sound(10, Channel::Common);
                }
            }
            5 if back => {
                phase = 6;
                angle = it.angle();
                me.turn_round();
            }
            5 => {
                me.sword(Sword::Drawn, 78);
                me.sword(Sword::Glows, 78);
                if at >= 78 {
                    phase = 6;
                    me.set_careful(false);
                }
            }
            6 if back => {
                me.sword(Sword::Called, 2);
                me.sword(Sword::Drawn, 32);
                me.sword(Sword::Glows, 32);
                phase += i64::from(at >= 32);
            }
            6 => phase += i64::from(slash(&grip, &mut cuts)),
            7 if back => phase += i64::from(slash(&grip, &mut cuts)),
            7 => {
                me.sword(Sword::Fades, 110);
                me.sword(Sword::Sheathed, 136);
                if at >= 136 {
                    phase = 8;
                    me.set_careful(false);
                    me.set_still(false);
                }
            }
            8 if back => {
                me.sword(Sword::Fades, 50);
                if grip.is_over() {
                    phase = 9;
                    grip.mine_next(5, 0.02);
                    me.set_careful(false);
                    me.set_still(true);
                }
            }
            _ if back => {
                phase = 10;
                me.set_still(false);
                me.sword(Sword::Sheathed, 44);
            }
            _ => {}
        }
        match cuts.part {
            0 => {
                cuts.part = 1;
                grip.its_next(1, 0.02);
            }
            2 if !back => {
                if phase >= 4 {
                    cuts.part = 3;
                    it.set_still(false);
                    grip.its_next(2, 0.02);
                }
            }
            2 if phase >= 6 => {
                cuts.part = 3;
                it.set_still(false);
                grip.its_next(4, 0.0);
            }
            3 if back && it.state() == HELD => it.set_angle(angle),
            _ => {}
        }
        if grip.is_over() && phase >= if back { 10 } else { 7 } {
            grip.rest(true);
            if !cuts.sent {
                it.enter(LIE_FACE);
            }
        }
        me.set_seen_frame(at);
    }
}

/// 0x2EF520, 0x2EF7E0: lifted, and a blast right through it.
async fn cell<A: Actor>(mut grip: Grip<A>) {
    grip.spins = true;
    let first = if grip.back { 4 } else { 0 };
    grip.begin(first, first + 2, 8.16, 0.02, false);
    grip.careful(true);
    grip.hits = grip.me.motion_hits();
    let mut says = true;
    loop {
        frame().await;
        grip.step();
        if says && grip.frame() >= 20 {
            says = false;
            grip.say(15);
        }
        if grip.is_its_over() {
            break;
        }
    }
    if grip.back {
        grip.turn();
    }
    grip.me.shoot_own("cell");
    grip.me.sound(31, Channel::Common);
    grip.it.sound(33, Channel::Common);
    grip.struck(None, 4);
    grip.hurt(0);
    grip.mine(first + 1, 0.0);
    grip.its(first + 3, 0.0);
    loop {
        frame().await;
        grip.step();
        if grip.it.frame() >= 48 {
            break;
        }
    }
    grip.me.set_careful(false);
    if grip.high {
        grip.let_go(LetGo::new(1.0, -90.0, -0.105));
        grip.it.play(458, 1, 0.17);
        grip.it.advance();
        grip.held = false;
    }
    let mut thuds = !grip.high;
    loop {
        frame().await;
        grip.step();
        if thuds && grip.frame() >= 58 {
            thuds = false;
            grip.me.sound(9, Channel::Common);
        }
        if grip.frame() >= 64 {
            if grip.held {
                grip.it.enter(LIE);
            }
            grip.rest(true);
        }
    }
}

/// 0x2F2370, 0x2F2610: swung round and dashed to the floor.
async fn android16<A: Actor>(mut grip: Grip<A>) {
    let (mine, its) = if grip.back { (4, 5) } else { (0, 2) };
    grip.begin(mine, its, 6.65, 0.1166667, false);
    grip.it.set_careful(true);
    loop {
        frame().await;
        grip.step();
        if grip.is_its_over() {
            break;
        }
    }
    if grip.back {
        grip.turn();
    }
    grip.mine(1, 0.0);
    grip.its(3, 0.0);
    let mut phase = 0;
    loop {
        frame().await;
        grip.step();
        if phase == 0 {
            if grip.frame() >= 10 {
                phase = 1;
                grip.say(16);
            }
        } else if phase == 1 && grip.is_its_over() {
            phase = 2;
            if grip.high {
                grip.its_next(6, 0.0);
            }
            let damage = grip.damage_of(&grip.me.hits(), 0);
            grip.let_go_as(BOUNCES, LetGo::new(2.5, -80.0, -0.15).then(2).hurts(damage));
            grip.me.sound(43, Channel::Common);
            grip.held = false;
        } else if phase == 2 && grip.is_over() {
            grip.rest(true);
        }
    }
}

/// 0x2DD960, 0x2DDCD0: over the shoulder.
async fn android17<A: Actor>(mut grip: Grip<A>) {
    grip.spins = true;
    let back = grip.back;
    let (mine, its) = if back { (3, 5) } else { (0, 2) };
    grip.begin(mine, its, 9.0, 0.02, true);
    grip.rising(true);
    let (voice, mut says) = match grip.me.number() {
        24 => (21, true),
        25 => (22, true),
        _ => (17, false),
    };
    if !says {
        grip.say(voice);
    }
    let mut phase = 0;
    loop {
        frame().await;
        grip.step();
        if says && grip.frame() >= 25 {
            says = false;
            grip.say(voice);
        }
        let (me, it) = (&grip.me, &grip.it);
        if phase == 0 && grip.is_its_over() {
            if back {
                it.turn_round();
            }
            if grip.high {
                phase = 1;
                grip.its(7, 0.0);
            } else {
                phase = 2;
                let ([x, _, z], [a, b, c]) = (it.ahead(), it.mover().position);
                it.set_position([a - 8.0 * x, b, c - 8.0 * z]);
                grip.rising(false);
                let damage = grip.damage_of(&me.hits(), 0);
                grip.let_go_as(BOUNCES, LetGo::new(2.0, -90.0, -0.15).then(3).hurts(damage));
                grip.its(6, 0.0);
                it.set_still(true);
                grip.held = false;
            }
        } else if phase == 1 && grip.is_its_over() {
            phase = 2;
            let [x, _, z] = it.ahead();
            grip.rising(false);
            let damage = grip.damage_of(&me.hits(), 0);
            grip.let_go(LetGo::new(2.5, -90.0, -0.1).then(BOUNCES).hurts(damage));
            let steep = 100.0_f64.to_radians();
            let (flat, down) = (2.5 * steep.cos(), -2.5 * steep.sin());
            it.set_speed([flat * x, down, flat * z]);
            grip.held = false;
        } else if phase == 2 && grip.is_over() {
            if back {
                me.turn_round();
                me.play(if grip.high { 401 } else { 101 }, 0, 0.0);
                me.advance();
            }
            grip.rest(true);
        }
    }
}

/// 0x364F10, 0x3651C0: held up, and thrown far.
async fn buu<A: Actor>(mut grip: Grip<A>) {
    grip.spins = true;
    let (first, swing) = if grip.back { (4, 40) } else { (0, 20) };
    grip.begin(first, first + 2, 10.16, 0.02, false);
    grip.careful(true);
    let mut swings = true;
    loop {
        frame().await;
        grip.step();
        if swings && grip.frame() >= swing {
            swings = false;
            grip.me.sound(22, Channel::Common);
            grip.say(22);
        }
        if grip.is_its_over() {
            break;
        }
    }
    if grip.back {
        grip.turn();
    }
    grip.mine(first + 1, 0.0);
    grip.its(first + 3, 0.0);
    let mut swings = [1, 17, 31].into_iter().peekable();
    loop {
        frame().await;
        grip.step();
        if swings.next_if(|&first| grip.frame() >= first).is_some() {
            grip.me.sound(22, Channel::Common);
        }
        if grip.frame() >= 61 {
            break;
        }
    }
    grip.rising(false);
    grip.let_go(LetGo::new(4.0, 30.0, -0.11));
    if let Some(blow) = grip.me.hits().first() {
        grip.hurt_by(blow);
    }
    grip.struck(Some(1), 5);
    grip.say(23);
    grip.held = false;
    loop {
        frame().await;
        grip.step();
        if grip.is_over() {
            grip.rest(true);
        }
    }
}
