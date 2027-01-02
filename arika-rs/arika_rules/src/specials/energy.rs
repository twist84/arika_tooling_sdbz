//! Moves that gather energy and let it go: waves, balls and rays; and runs,
//! dashes and blows that leave some behind.
use super::{
    along, begins_super, by_stance, remainder, slot_of, turns, Whistle, AT_FEET, BLOWS, FOR_SUPERS,
    HEAD, LEFT_ARM, MIDDLE, RECORD, RIGHT_ARM, RIGHT_HAND, STEEPEST,
};
use crate::actor::{Actor, Beam, Channel, Face, Glow, Next, Out, Shot, With, HURT_STATE};
use crate::buttons::{AHEAD, BACK, DOWN, HEAVY, LIGHT, UP};
use crate::gauges::KI_WAIT;
use crate::mover::{GROUND, HOVERING};
use crate::script::frame;
use crate::space::{length, Point};
use crate::states;

/// A turn to the opponent in a frame, while one strikes.
const STRIKE_TURN: f64 = 0.008726646;

pub fn has(kind: i64) -> bool {
    matches!(
        kind,
        3 | 33 | 51 | 52 | 53 | 63 | 64 | 65 | 66 | 69 | 70 | 86 | 89 | 90
    ) || matches!(kind, 104 | 119 | 133 | 135 | 145 | 147)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        3 | 33 => wave(one, kind, heavy).await,
        51 => globe(one, heavy).await,
        52 => lumps(one, heavy).await,
        53 => runs(one, heavy).await,
        63 => kiai(one, heavy).await,
        64 => guided_wave(one).await,
        65 => big_bang(one, heavy).await,
        66 => stalk_energy(one, heavy).await,
        69 => called_ball(one, heavy).await,
        70 => spiral(one, heavy).await,
        86 => teleport(one).await,
        89 => bites(one).await,
        90 => pillar_of_fire(one).await,
        104 => great_wave(one).await,
        119 => howl(one).await,
        133 => spirit_bomb(one, heavy).await,
        135 => endive(one).await,
        145 => last_flash(one).await,
        147 => blast_flurry(one).await,
        _ => {}
    }
}

/// 0x3DC430: how far down, but it is never nearer than five.
fn steep(here: Point, there: Point) -> f64 {
    let [x, y, z]: Point = std::array::from_fn(|axis| there[axis] - here[axis]);
    (-y).atan2(length(&[x, z]).max(5.0))
        .clamp(-STEEPEST, STEEPEST)
}

/// Is a button held? The computer holds it for some frames.
fn holds_on(one: &impl Actor, frames: i64, time: i64) -> bool {
    if one.is_computer() {
        time < frames
    } else {
        one.holds(BLOWS)
    }
}

/// 0x1F5DE0, 0x1F6060: gathers strength for as long as it is held.
async fn wave(one: &impl Actor, kind: i64, heavy: bool) {
    /// Frames for one more piece, and for how long each of them flies out.
    const CHARGE: i64 = 26;
    const FRAMES: i64 = 8;
    let (slot, button) = (slot_of(one, kind), if heavy { HEAVY } else { LIGHT });
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(3.0);
    let (mut held, mut phase, mut pieces) = (true, 0, 2);
    let (mut time, mut wait, mut last) = (0, 0, 0);
    let high = one.stance() != GROUND;
    loop {
        frame().await;
        one.advance();
        held = held && one.holds(button);
        let at = one.frame();
        if phase == 0 {
            phase = i64::from(at >= 2);
            one.set_glow((phase != 0).then_some(Glow {
                effect: "eff/e01/e01240",
                bone: "RForearm",
                out: Out::Far(3.5),
                group: 1,
            }));
        } else if phase == 1 {
            if one.is_finished() {
                (phase, wait) = (2, 35);
                one.play(slot, 1, 0.3);
                one.advance();
                one.sound(48, Channel::Common);
            }
        } else if phase == 2 {
            if wait > 0 {
                wait -= 1;
                if wait == 0 {
                    one.sound(49, Channel::Common);
                }
            }
            time += 1;
            if time >= CHARGE {
                (pieces, time) = (pieces + 1, time - CHARGE);
            }
            if !held || pieces >= 6 {
                phase = 3;
                one.shouts(0, Some(21));
                one.play(slot, 2, 0.0);
                one.advance();
            }
        } else if phase == 3 {
            if at >= 252 {
                phase = 4;
                one.set_glow(None);
                wait = pieces * FRAMES;
                let golden = one.is_golden() && kind == 3;
                one.fire(Beam {
                    move_kind: kind,
                    heavy,
                    golden,
                    pieces: pieces + i64::from(golden),
                    bone: RIGHT_HAND,
                    offset: [0.0; 3],
                    level: if golden { 3 } else { 1 },
                });
                one.sound(50, Channel::Common);
            }
        } else if phase == 4 {
            wait -= 1;
            if wait <= 0 {
                phase = 5;
                last = one.length() - if high { 4 } else { 1 };
                one.play(slot, 3, 0.02);
            }
        } else if at >= last || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21B9D0, 0x21BB10: press on and on for a longer beam.
async fn great_wave(one: &impl Actor) {
    const SLOT: i64 = 341; // also in the air
    const MOST: i64 = 10;
    one.face();
    one.play(SLOT, 0, 0.02);
    let gohan = one.number() == 5; // only by a card
    one.sound(if gohan { 20 } else { 28 }, Channel::Voice);
    one.keep_safe_for(11);
    let (mut phase, mut pieces) = (0, 6);
    let (mut wait, mut pressed, mut beam) = (0, 0, None);
    loop {
        frame().await;
        one.advance();
        let at = one.frame();
        if phase == 0 {
            if at >= 7 {
                phase = 1;
                one.spend(if gohan { 3 * FOR_SUPERS } else { FOR_SUPERS });
                one.stop_time("RHand");
                one.sound(48, Channel::Common);
            }
        } else if phase == 1 {
            if at >= 252 {
                (phase, wait, pressed) = (2, pieces * 8 - 10, 0);
                one.sound(if gohan { 21 } else { 23 }, Channel::Voice);
                one.sound(66, Channel::Common);
                let golden = one.is_golden();
                beam = Some(one.fire(Beam {
                    move_kind: 104,
                    heavy: golden,
                    golden: false,
                    pieces,
                    bone: AT_FEET,
                    offset: [0.0, 10.0, 10.0],
                    level: if golden { 3 } else { 1 },
                }));
            }
        } else if phase == 2 {
            pressed += i64::from(one.pressed(BLOWS) != 0);
            wait -= 1;
            if wait > 0 {
                continue;
            }
            let grows = pieces < MOST && pressed >= 3;
            if grows
                && beam
                    .as_ref()
                    .is_some_and(|beam| one.shot_does(beam, "grow"))
            {
                (pressed, wait, pieces) = (pressed - 3, 8, pieces + 1);
            } else {
                phase = 3;
                one.play(SLOT, 2, 0.02);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22DA10, 0x22DBF0: grows while held, and is thrown.
async fn globe(one: &impl Actor, heavy: bool) {
    let (slot, mut phase, mut time) = (slot_of(one, 51), 0, 14);
    one.face();
    one.play(slot, if heavy { 2 } else { 0 }, 0.02);
    one.gain(3.0);
    let (mut hits, mut ball, mut held, mut pitch) = (None, None, true, 0.0);
    let long = (60.0 * one.random()) as i64; // 0x22DB54
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            phase = 1;
            hits = Some(one.held_hits());
        }
        if phase == 1 {
            time -= 1;
            if time <= 0 {
                (phase, time) = (10, 0);
                let shot = Shot::new("c_globe", 0x4B1BF0, AT_FEET).hits(&hits);
                ball = Some(one.throw(shot.at([0.0, 10.0, 17.0])));
                one.sound(49, Channel::Common);
            }
        } else if phase == 10 {
            time += 1;
            if !holds_on(one, long, time) {
                held = false;
            }
            if time >= 60 {
                (time, held) = (60, false);
            }
            if held {
                continue;
            }
            phase = 20;
            if let Some((here, there)) = ball.as_ref().and_then(|ball| one.shot_goes(ball)) {
                pitch = steep(here, there);
            }
            one.play(slot, 4, 0.02);
            one.advance();
        } else if phase == 20 {
            if one.frame() >= 10 {
                phase = 30;
                if let Some(ball) = &ball {
                    let record = 0x4B1C38 + RECORD * i64::from(heavy);
                    one.throw_globe(ball, record, pitch, time as f64 / 60.0);
                }
                one.sound(50, Channel::Common);
                one.sound(24, Channel::Voice);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22E150, 0x22E2A0: five of them, larger the longer one holds on.
async fn lumps(one: &impl Actor, heavy: bool) {
    // Which hit each of the five is, and how far aside they go (0x483EE0).
    const LUMPS: [(i64, f64); 5] = [(3, -50.0), (3, -25.0), (1, 0.0), (3, 25.0), (3, 50.0)];
    let way = one.which_command();
    let (slot, index) = (slot_of(one, 52), 5 * way);
    one.face();
    one.play(slot, index, 0.02);
    one.gain(2.0);
    let (mut phase, mut time, mut gone) = (0, 0, 0);
    let (mut next, mut pitch) = (5, 0.0);
    let long = (120.0 * one.random()) as i64; // 0x22E290
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase < 10 {
            if phase == 0 && time >= 20 {
                phase = 1;
                one.sound(25, Channel::Voice);
            }
            time += 1;
            if time < 10 || time < 120 && holds_on(one, long, time) {
                continue;
            }
            phase = 10;
            one.play(slot, index + 1, 0.02);
            pitch = steep(
                one.reach(one, "Ground", [0.0, 9.0, 10.0]),
                one.reach(&one.other(), "Ground", [0.0; 3]),
            );
            if !heavy {
                pitch += 7.0_f64.to_radians();
            }
            one.sound(26, Channel::Voice);
        } else if let Some(&(level, aside)) = LUMPS.get(gone) {
            if one.frame() < next {
                continue;
            }
            if gone == 0 {
                one.looks(Face::Angry, 0.0, 0.7, 0.25);
            }
            let aside = aside.to_radians() * if way != 0 { -1.0 } else { 1.0 };
            one.sound(1, Channel::Own);
            let more = RECORD * i64::from(heavy);
            let shot = Shot::new("c_lump", 0x4B1CD0 + more, AT_FEET).look("e26289");
            let shot = shot.at([10.0 * aside.sin(), 9.0, 10.0 * aside.cos()]);
            let shot = shot.level(level).with("pitch", With::Part(pitch));
            let shot = shot.with("turn", With::Part(aside));
            let shot = shot.with("power", With::Part(time as f64 / 120.0));
            one.throw(shot.with("burst", With::Record(0x4B1D60 + more)));
            (next, gone) = (next + 2, gone + 1);
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22E990, 0x22EAE0: runs, and it bursts where he was.
async fn runs(one: &impl Actor, heavy: bool) {
    // How fast he runs, what it costs, and how he can turn.
    const SPEED: f64 = 2.6;
    const COSTS: f64 = 1.621622;
    const TURNS: f64 = 0.05235988;
    let (slot, index) = (slot_of(one, 53), if heavy { 3 } else { 0 });
    one.face();
    one.play(slot, index, 0.02);
    one.shouts(0, None);
    one.gain(3.0);
    let (mut phase, mut time, mut calls) = (0, 16, 10);
    let (mut every, mut prints) = (0, 0);
    let (mut way, mut hits) = (one.angle(), None);
    let goes = |way: f64| one.set_speed([SPEED * way.sin(), 0.0, SPEED * way.cos()]);
    loop {
        frame().await;
        if phase == 0 {
            one.advance();
            one.drift();
            time -= 1;
            if time <= 0 {
                (phase, time) = (1, if heavy { 37 } else { 23 });
                hits = Some(one.held_hits());
                goes(way);
                one.set_still(true);
                one.sound(53, Channel::Common);
            }
        } else if phase <= 2 {
            if phase == 1 {
                calls -= 1;
                if calls < 0 {
                    phase = 2;
                    one.shouts(1, None);
                }
            }
            one.set_unpushed();
            one.pay(COSTS, KI_WAIT);
            if prints >= 2 && one.ki() <= 0.0 {
                time = 0;
            }
            time -= 1;
            if time <= 0 {
                phase = 10;
                one.set_speed([0.0; 3]);
                one.play(slot, index + 2, 0.02);
                one.advance();
                one.drift();
                continue;
            }
            let held = one.held_from_behind();
            if held & (UP | DOWN) != 0 {
                way = remainder(way + if held & UP != 0 { TURNS } else { -TURNS });
                goes(way);
            }
            one.advance();
            one.drift();
            one.set_angle(way);
            every -= 1;
            if every <= 0 {
                (every, prints) = (7, prints + 1);
                let shot = Shot::new("c_print", 0x4B1E00, AT_FEET).hits(&hits);
                one.throw(shot.with("pitch", With::Part(0.0)));
            }
        } else {
            one.advance();
            one.drift();
            if one.is_finished() {
                one.come_to_rest();
            }
        }
    }
}

/// 0x22FF40, 0x22FFF0: a super that hits all around, again and again.
async fn howl(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 119), 0, 0.02);
    one.set_still(true);
    one.sound(31, Channel::Voice);
    one.keep_safe_for(13);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 8 {
                phase = 1;
                one.spend(FOR_SUPERS);
                one.stop_time("Head");
            }
        } else if phase == 1 {
            if at >= 14 {
                phase = 2;
                one.throw(Shot::new("c_howl", 0x4B1F10, MIDDLE));
                one.sound(32, Channel::Voice);
                one.sound(3, Channel::Own);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// One of the blows of a row (0x484A00).
struct Bite {
    speed: f64,
    brake: f64,
    part: usize,
    /// When it goes ahead, from when to when the next button is awaited, and
    /// when that follows. Pressed too early nothing follows.
    goes: i64,
    first: i64,
    last: i64,
    follows: i64,
    button: u32,
}

const fn bite(
    (speed, brake): (f64, f64),
    part: usize,
    [goes, first, last, follows]: [i64; 4],
    button: u32,
) -> Bite {
    Bite {
        speed,
        brake,
        part,
        goes,
        first,
        last,
        follows,
        button,
    }
}

const BITES: [Bite; 5] = [
    bite((1.2, 0.0), 0, [10, 14, 20, 20], LIGHT),
    bite((0.7, -0.05), 2, [6, 11, 17, 17], LIGHT),
    bite((0.7, -0.05), 4, [6, 12, 18, 18], LIGHT),
    bite((0.5, -0.05), 6, [7, 19, 21, 25], HEAVY),
    bite((1.0, -0.06), 7, [13, 13, 15, 20], HEAVY),
];

/// 0x233CA0, 0x233DC0: each button in time brings one more blow.
async fn bites(one: &impl Actor) {
    let (slot, mut place, mut phase) = (slot_of(one, 89), 0, 0);
    one.face();
    let begin = |place: usize| {
        one.halt();
        one.play(slot, BITES[place].part, 0.02);
        one.expect(&[&[BITES[place].button]], &[]);
    };
    begin(place);
    one.gain(5.0);
    let mut whistle = Whistle::new(one);
    loop {
        frame().await;
        one.advance();
        one.turn(STRIKE_TURN);
        one.drift();
        let (now, at) = (&BITES[place], one.frame());
        if phase == 0 {
            phase = 1;
            whistle = Whistle::new(one);
            continue;
        }
        if phase == 1 && at >= now.goes {
            phase = 2;
            if place == 0 {
                one.set_still(true);
            }
            let [x, _, z] = one.ahead();
            one.set_speed([now.speed * x, 0.0, now.speed * z]);
            one.set_drag([now.brake * x, 0.0, now.brake * z]);
            one.shouts(usize::from(place == 4), None);
            if place < 4 {
                whistle.step(one);
                continue;
            }
        }
        if place == 4 && phase == 2 {
            if at >= now.first {
                phase = 5;
                one.flare_at("eff/e00/e00326", one.mover().position, Some(0));
            }
        } else if phase == 2 {
            if at >= now.first {
                phase = if one.count(0) != 0 { 5 } else { 3 };
            }
        } else if phase == 3 || phase == 4 {
            if phase == 3 && at >= now.last {
                phase = if one.count(0) != 0 { 4 } else { 5 };
            }
            if phase != 5 && at >= now.follows {
                (place, phase) = (place + 1, 0);
                begin(place);
            }
        } else if phase >= 5 {
            if phase == 5 && (place != 0 || at >= 30) {
                phase = 6;
                if place == 0 {
                    one.set_still(false);
                    one.halt();
                }
            }
            if one.is_finished() {
                one.come_to_rest();
                continue;
            }
        } else if one.is_finished() {
            one.come_to_rest();
            continue;
        }
        whistle.step(one);
    }
}

/// 0x233860, 0x233980: far ahead, or nearer, by the command.
async fn pillar_of_fire(one: &impl Actor) {
    let (slot, near) = (slot_of(one, 90), one.which_command() == 0);
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(4.0);
    let mut burns = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !burns {
            if one.frame() >= 24 {
                burns = true;
                one.shouts(0, None);
                let shot = Shot::new("c_fire", 0x4B1F60, 0).look("e11379");
                let shot = shot.with("scale", With::Part(0.7));
                one.throw(shot.with("far", With::Part(if near { 50.0 } else { 80.0 })));
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x229040, 0x229130: more and more blows.
async fn blast_flurry(one: &impl Actor) {
    // What Goku shouts, and when (0x483268).
    const SHOUTS: [(i64, i64); 4] = [(8, 30), (24, 30), (39, 31), (83, 22)];
    let (slot, mut phase) = (slot_of(one, 147), 0);
    let mut shouts = SHOUTS.into_iter().peekable();
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(10);
    let mut whistle = Whistle::new(one);
    loop {
        frame().await;
        one.advance();
        one.turn(STRIKE_TURN);
        one.drift();
        let at = one.frame();
        if phase == 0 {
            phase = 1;
            whistle = Whistle::new(one);
            whistle.firsts.pop_front();
        }
        if phase == 1 {
            if at >= 5 {
                phase = 2;
                begins_super(one);
                one.sound(27, Channel::Voice);
            }
        } else if phase <= 3 {
            if phase == 2 && at >= 9 {
                phase = 3;
                one.sound(30, Channel::Voice);
            }
            if one.is_finished() {
                phase = 4;
                one.play(slot, 1, 0.02);
                one.advance();
                whistle = Whistle::new(one);
            }
        } else {
            if let Some((_, voice)) = shouts.next_if(|&(first, _)| at >= first) {
                one.sound(voice, Channel::Voice);
            }
            if one.is_finished() {
                one.come_to_rest();
                continue;
            }
        }
        whistle.step(one);
    }
}

/// 0x21AA90, 0x21ABA0: to one of four places by the command.
async fn teleport(one: &impl Actor) {
    // From where one looks at the opponent: how far up and ahead (0x481E70).
    const PLACES: [(f64, f64); 4] = [(30.0, 15.0), (-25.0, 15.0), (0.0, 15.0), (0.0, 30.0)];
    let (slot, mut phase) = (slot_of(one, 86), 0);
    let (up, ahead) = PLACES[one.which_command() & 3];
    one.play(slot, 0, 0.17);
    one.set_careful(true);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            if one.frame() >= 12 {
                phase = 1;
                one.flare_at("eff/e01/e01323", one.mover().position, Some(0));
                one.sound(if one.number() == 22 { 23 } else { 2 }, Channel::Own);
            }
        } else if phase == 1 {
            if one.is_finished() {
                phase = 2;
                let (me, (other, _)) = (one.mover(), one.opponent());
                let yaw = (me.last[0] - other.last[0]).atan2(me.last[2] - other.last[2]);
                let [x, y, z] = other.position;
                one.set_position([x + ahead * yaw.sin(), y + up, z + ahead * yaw.cos()]);
                one.settle();
                one.face();
                one.play(slot, 1, 0.17);
            }
        } else if one.frame() >= 18 {
            one.set_careful(false);
            one.come_to_rest();
        }
    }
}

/// 0x210270, 0x210430: out of one hand or both.
async fn guided_wave(one: &impl Actor) {
    let slot = slot_of(one, 64);
    let hands = one.free_hands();
    let index = match hands[..] {
        [_, _] => 4,
        [HEAVY] => 2,
        _ => 0,
    };
    one.face();
    one.play(slot, index, 0.02);
    one.gain(3.0);
    let (leaves, mut thrown) = (if hands.len() > 1 { 35 } else { 25 }, false);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !thrown {
            if at >= leaves {
                thrown = true;
                let golden = i64::from(one.is_golden());
                one.forget_gone_shots();
                for &button in &hands {
                    let arm = if button == LIGHT { LEFT_ARM } else { RIGHT_ARM };
                    let shot = Shot::new("c_guided", 0x4AECC0 + RECORD * golden, arm);
                    let shot = shot.at([6.5, 0.0, 0.0]).level(1 + golden).look("e01301");
                    let button = With::Whole(i64::from(button));
                    let shot = one.throw(shot.with("button", button));
                    one.wait_for(&shot);
                }
                one.sound(1, Channel::Own);
                one.sound(18, Channel::Voice);
            }
        } else if one.is_finished()
            || at >= one.length() - if one.stance() == GROUND { 1 } else { 6 }
        {
            one.come_to_rest();
        }
    }
}

/// 0x20FD70, 0x20FEA0
async fn kiai(one: &impl Actor, heavy: bool) {
    let (slot, mut thrown) = (slot_of(one, 63), false);
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(4.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !thrown {
            if at >= 28 {
                thrown = true;
                let golden = one.is_golden();
                let record = 0x4AC2A0 + RECORD * (i64::from(heavy) + 2 * i64::from(golden));
                let shot = Shot::new("c_kiai", record, AT_FEET).look("e01300");
                let shot = shot.level(1 + 2 * i64::from(golden));
                let shot = shot.with("heavy", With::Is(heavy));
                one.throw(shot.with("golden", With::Is(golden)));
                one.sound(18, Channel::Voice);
                one.sound(40, Channel::Common);
            }
        } else if one.is_finished()
            || at >= one.length() - if one.stance() == GROUND { 1 } else { 4 }
        {
            one.come_to_rest();
        }
    }
}

/// 0x2108E0, 0x210A40
async fn big_bang(one: &impl Actor, heavy: bool) {
    let (slot, mut thrown) = (slot_of(one, 65), false);
    let ends = [-2, -1, -4, -3][by_stance(one, heavy)];
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(2.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !thrown {
            if at >= 20 {
                thrown = true;
                let golden = i64::from(one.is_golden());
                let record = 0x4AED50 + 2 * RECORD * (i64::from(heavy) + 2 * golden);
                let shot = Shot::new("c_big_bang", record, AT_FEET).look("e02302");
                let shot = shot.at([0.0, 10.0, 8.0]).level(1 + 2 * golden);
                let shot = shot.with("burst", With::Record(record + RECORD));
                let spin = if heavy { 10.0 } else { 8.0 };
                one.throw(shot.with("spin", With::Turns([spin, 0.0, 0.0])));
                one.sound(40, Channel::Common);
                one.sound(18, Channel::Voice);
            }
        } else if one.is_finished() || at >= one.length() + ends {
            one.come_to_rest();
        }
    }
}

/// 0x210F20, 0x211060: Krillin has one with other numbers.
async fn stalk_energy(one: &impl Actor, heavy: bool) {
    let krillin = one.number() == 4;
    let (slot, mut thrown) = (slot_of(one, 66), false);
    let ends = if krillin {
        999
    } else {
        [59, 60, 57, 58][by_stance(one, heavy)] // 0x4F82F8
    };
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(3.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !thrown {
            if at >= if krillin { 29 } else { 24 } {
                thrown = true;
                let golden = i64::from(one.is_golden());
                let (first, look, light) = if krillin {
                    (0x4AF0B0, "e04314", "eff/e04/e04314")
                } else {
                    (0x4AEF90, "e02303", "eff/e02/e02303")
                };
                let record = first + RECORD * (i64::from(heavy) + 2 * golden);
                let shot = Shot::new("c_stalks", record, AT_FEET).look(look);
                let shot = shot.at([0.0, 10.0, 20.0]).level(1 + golden);
                let shot = shot.with("heavy", With::Is(heavy));
                one.throw(shot.with("light", With::Name(light)));
                if krillin {
                    one.sound(33, Channel::Own);
                } else {
                    one.sound(52, Channel::Common);
                }
                one.sound(if krillin { 23 } else { 11 }, Channel::Voice);
            }
        } else if one.is_finished() || at >= ends {
            one.come_to_rest();
        }
    }
}

/// 0x228330, 0x228500: rays one after the other; pressing brings more.
async fn last_flash(one: &impl Actor) {
    // How long it goes on, until which frame, and for how long each (0x228430).
    const LASTS: i64 = 70;
    const END: i64 = 84;
    const EACH: f64 = 8.0;
    let (slot, mut phase, mut left) = (slot_of(one, 145), 0, LASTS);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(20);
    one.expect(&[&[BLOWS; 99]], &[]); // also while it waits
    let (mut used, mut wait, mut fired) = (0, 0.0, 0);
    let (mut pitch, mut ends) = (0.0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, golden) = (one.frame(), i64::from(one.is_golden()));
        let record = 0x4AD400 + RECORD * golden;
        if phase == 0 {
            if at >= 5 {
                phase = 2;
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
                one.sound(25, Channel::Voice);
            }
            continue;
        }
        if phase == 2 {
            if one.part() != 1 {
                continue;
            }
            phase = 3;
            pitch = steep(one.mover().position, one.opponent().0.position);
        } else if phase <= 4 {
            if phase == 3 {
                left -= 1;
                if left <= 0 {
                    phase = 4;
                    if one.opponent().1 == HURT_STATE {
                        one.sound(24, Channel::Voice);
                    }
                }
            }
            if one.count(0) > used {
                (used, wait) = (used + 1, wait - 1.0);
            }
            wait -= 1.0;
            if wait <= 0.0 {
                wait += EACH;
                let level = 1 + 2 * golden + i64::from(fired > 0);
                let shot = Shot::new("c_ray", record, RIGHT_HAND).look("e02340");
                let ray = one.throw(shot.level(level));
                one.set_shot(&ray, "m_pitch", With::Part(pitch));
                one.set_shot(&ray, "m_aims", With::Is(false));
                fired += 1;
                one.sound(0, Channel::Own);
            }
            if at >= END {
                phase += 1;
                ends = one.length() - if one.stance() == GROUND { 1 } else { 3 };
            }
        } else if one.is_finished() || at >= ends {
            one.come_to_rest();
        }
        turns(one, one.steers_by(record));
    }
}

/// Where one dashes by the directions, a button held or not: how steep, and
/// how far aside (0x4829F0, 0x4C1C40).
fn dashes_to(held: u32, button: bool) -> Option<(f64, f64)> {
    const AHEAD_UP: u32 = AHEAD | UP;
    const BACK_UP: u32 = BACK | UP;
    const BACK_DOWN: u32 = BACK | DOWN;
    const AHEAD_DOWN: u32 = AHEAD | DOWN;
    let (steep, side, aside) = match held & 15 {
        AHEAD => (0.0, 0.0, 0.0),
        AHEAD_UP => (-45.0, 0.0, 45.0),
        UP => (-90.0, 0.0, 90.0),
        BACK_UP => (-45.0, 180.0, 135.0),
        BACK => (0.0, 180.0, 180.0),
        BACK_DOWN => (45.0, 180.0, 225.0),
        DOWN => (90.0, 0.0, 270.0),
        AHEAD_DOWN => (45.0, 0.0, 315.0),
        _ => return None,
    };
    Some(if button { (0.0, aside) } else { (steep, side) })
}

/// 0x222220, 0x2223F0: three dashes in a light, each where one wants.
async fn endive(one: &impl Actor) {
    let (number, slot) = (one.number(), slot_of(one, 135));
    let (mut phase, mut part, mut time) = (0, 0, 0);
    let (mut again, mut used) = (0, 0);
    one.face();
    one.play(slot, 0, 0.02);
    one.set_careful(true);
    one.keep_safe_for(13);
    one.expect(&[&[BLOWS; 99]], &[]);
    let follows = |phase: &mut i64, part: &mut usize| {
        (*phase, *part) = (*phase + 1, *part + 1);
        one.play(slot, *part, 0.02);
    };
    loop {
        frame().await;
        one.advance();
        if phase == 0 {
            if one.frame() >= 5 {
                phase = 1;
                begins_super(one);
                if number == 22 {
                    one.sound(13, Channel::Voice);
                } else {
                    one.says(11);
                }
            }
            continue;
        }
        if matches!(phase, 1 | 5 | 9) {
            if phase > 1 {
                let (pitch, yaw) = one.aim();
                one.set_tumble(pitch);
                one.set_angle(yaw);
            }
            phase += 1;
        }
        if matches!(phase, 2 | 6 | 10) {
            if one.frame() < 11 {
                continue;
            }
            (phase, time, again) = (phase + 1, 0, 0);
            let (mut pitch, mut yaw) = one.aim();
            let button = one.holds(BLOWS);
            let held = if button {
                one.held_from_far()
            } else {
                one.held_from_near()
            };
            if let Some((steep, side)) = dashes_to(held, button) {
                (pitch, yaw) = (steep.to_radians(), yaw + side.to_radians());
            }
            one.set_angle(remainder(yaw));
            one.set_tumble(pitch);
            along(one, pitch, 3.0, 0.0);
            one.wear(Some("e02372"));
            one.expect(&[&[BLOWS; 99]], &[]);
            used = 0;
            one.sound(53, Channel::Common);
            if number == 29 && phase > 3 {
                one.sound(if phase == 7 { 21 } else { 22 }, Channel::Voice);
            }
        } else if matches!(phase, 3 | 7 | 11) {
            if phase == 11 {
                if one.count(0) > used {
                    (used, again) = (used + 1, again + 1 + i64::from(number == 29));
                }
                again += 1;
                if again >= 5 {
                    again = 0;
                    one.strike_again();
                }
            }
            one.set_unpushed();
            one.drift();
            one.step_worn();
            time += 1;
            if time >= 30 {
                if phase == 11 {
                    one.set_tumble(0.0);
                }
                follows(&mut phase, &mut part);
                one.wear(None);
                one.halt();
            }
        } else if one.is_finished() {
            if phase == 12 {
                one.face();
                one.come_to_rest();
            } else {
                follows(&mut phase, &mut part);
            }
        }
    }
}

/// 0x221350, 0x2214E0: grows until the button is let go.
async fn spirit_bomb(one: &impl Actor, heavy: bool) {
    /// In a frame, to throw it.
    const TURN: f64 = 0.2094395;
    const MOST: f64 = 100.0;
    const DASH_AHEAD: i64 = 18;
    let (slot, button) = (slot_of(one, 133), if heavy { HEAVY } else { LIGHT });
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(18);
    let (mut phase, mut ball, mut wanted, mut patience) = (0, None, 0.0, 180);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 16 {
                phase = 1;
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
                one.sound(29, Channel::Voice);
            }
        } else if phase == 1 {
            if at >= 17 {
                phase = 10;
                // 0x221B70: runs away.
                one.on_choose(Box::new(|one| {
                    let dash = states::dash(one);
                    dash.filter(|&dash| dash == DASH_AHEAD).map(Next::State)
                }));
                let shot = Shot::new("c_spirit", 0x4B0560, AT_FEET).look("e01370");
                let shot = shot.at([0.0, 18.0, 0.0]).level(2);
                let shot = shot.with("golden", With::Is(one.is_golden()));
                let shot = shot.with("hovers", With::Is(one.stance() == HOVERING));
                let records = With::Records([0x4B05A8, 0x4B05F0]);
                ball = Some(one.throw(shot.with("records", records)));
            }
        } else if phase <= 11 {
            if phase == 10 && one.is_finished() {
                phase = 11;
                one.play(slot, 1, 0.17);
            }
            let Some(ball) = &ball else {
                continue;
            };
            let gone = one.is_gone(ball);
            let mut holds = !gone;
            if one.is_computer() {
                patience -= 1;
                holds = holds && patience > 0;
            } else if !one.holds(button) {
                holds = false;
            }
            if holds && one.shot_number(ball, "m_power") < MOST {
                continue;
            }
            phase = 20;
            one.set_shot(ball, "m_grows", With::Is(false));
            one.forget_question();
            one.play(slot, 2, 0.17);
            wanted = one.aim_spirit(ball).unwrap_or_else(|| one.angle());
        } else {
            if phase == 20 {
                let off = remainder(wanted - one.angle());
                if off.abs() <= TURN {
                    phase = 21;
                    one.set_angle(wanted);
                } else {
                    one.set_angle(remainder(one.angle() + TURN.copysign(off)));
                }
            }
            if phase == 21 && at >= 15 {
                phase = 30;
                if let Some(ball) = ball.as_ref().filter(|ball| !one.is_gone(ball)) {
                    one.tell_shot(ball, "throw");
                }
                one.sound(20, Channel::Voice);
            }
            if one.is_finished() {
                one.come_to_rest();
            }
        }
    }
}

/// 0x213180, 0x213320: one ball, which the same move calls back.
async fn called_ball(one: &impl Actor, heavy: bool) {
    let (slot, wide) = (slot_of(one, 69), one.number() == 30);
    let ends = [50, 52, 48, 50][by_stance(one, heavy)]; // 0x480F00
    let old = one.ball().filter(|ball| !one.is_gone(ball));
    one.face();
    let index = if old.is_some() { 3 } else { usize::from(heavy) };
    one.play(slot, index, 0.02);
    one.gain(3.0);
    // Voice and sound of the ball, and of its call.
    let calls = |again: bool| {
        let (voice, sound) = match (wide, again) {
            (false, false) => (20, 28),
            (false, true) => (10, 27),
            (true, false) => (19, 26),
            (true, true) => (20, 25),
        };
        one.sound(voice, Channel::Voice);
        one.sound(sound, Channel::Own);
    };
    let mut done = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if let Some(old) = &old {
            if !done {
                if at >= 2 {
                    done = true;
                    if !one.is_gone(old) {
                        one.tell_shot(old, "call");
                    }
                    calls(true);
                }
            } else if at >= 22 {
                one.come_to_rest();
            }
        } else if !done {
            if at >= 14 {
                done = true;
                let record = 0x4AF340 + RECORD * (i64::from(heavy) + 2 * i64::from(wide));
                let shot = Shot::new("c_called", record, RIGHT_HAND).look("e03306");
                let shot = shot.with("eager", With::Is(wide));
                let ball = one.throw(shot.with("heavy", With::Is(heavy)));
                one.set_ball(&ball);
                calls(false);
            }
        } else if one.is_finished() || at >= ends {
            one.come_to_rest();
        }
    }
}

/// 0x2139B0, 0x213B10
async fn spiral(one: &impl Actor, heavy: bool) {
    let (slot, mut thrown) = (slot_of(one, 70), false);
    let ends = [67, 72, 64, 69][by_stance(one, heavy)];
    one.face();
    one.play(slot, usize::from(heavy), 0.02);
    one.gain(2.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !thrown {
            if at >= 27 {
                thrown = true;
                let record = 0x4AF650 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_shot", record, HEAD).look("e03307");
                one.throw(shot.at([2.3, -2.0, 0.0]));
                one.sound(31, Channel::Own);
                one.sound(18, Channel::Voice);
            }
        } else if one.is_finished() || at >= ends {
            one.come_to_rest();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::PI;

    #[test]
    fn a_ball_is_never_thrown_too_steeply() {
        assert_eq!(steep([0.0; 3], [0.0, -90.0, 0.0]), PI / 4.0);
        assert_eq!(steep([0.0; 3], [0.0, 5.0, 0.0]), -PI / 4.0);
        assert!(steep([0.0; 3], [0.0, -1.0, 10.0]) < 0.1);
    }

    #[test]
    fn a_dash_goes_up_or_around_by_the_button() {
        assert_eq!(dashes_to(UP, false), Some((-90.0, 0.0)));
        assert_eq!(dashes_to(UP, true), Some((0.0, 90.0)));
        assert_eq!(dashes_to(0, true), None);
    }
}
