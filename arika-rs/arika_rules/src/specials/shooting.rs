//! Moves that shoot, one shot or many, each on its own way from then on.
use std::f64::consts::{FRAC_PI_2, TAU};

use super::{remainder, slot_of, Mash, BLOWS, DEGREE, FOR_SUPERS};
use crate::actor::{Actor, Channel, Shot, Sword, With, HURT_STATE};
use crate::buttons::{DOWN, HEAVY, LIGHT, UP};
use crate::mover::GROUND;
use crate::script::frame;

/// What shots start at: bones, by their number.
const AT_FEET: i64 = 4;
const MIDDLE: i64 = 5;
const HEAD: i64 = 7;
const LEFT_ARM: i64 = 11;
const LEFT_HAND: i64 = 12;
const RIGHT_ARM: i64 = 14;
const RIGHT_HAND: i64 = 15;
/// How long a record of a shot is.
const RECORD: i64 = 72;
/// How much earlier the last motion ends, by stance and strength: 0x4F81C8.
const ENDS: [i64; 4] = [-2, -1, -4, -3];

pub fn has(kind: i64) -> bool {
    matches!(
        kind,
        7 | 8 | 13 | 14 | 18 | 35 | 36 | 39 | 40 | 42 | 45 | 54 | 67 | 82 | 93 | 95
    ) || matches!(kind, 103 | 105 | 107 | 109 | 112 | 114..=117)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        7 => volley(one, heavy).await,
        8 | 95 => fan(one, kind, heavy).await,
        13 => cutter(one, heavy).await,
        14 => rising(one, heavy).await,
        18 => masenko_beam(one, heavy).await,
        35 => bomb(one, heavy).await,
        36 => waves(one, heavy).await,
        39 => cells_shots(one, heavy).await,
        40 => aside(one, heavy).await,
        42 => photon(one, heavy).await,
        45 => hell_flash(one, heavy).await,
        54 => burst_ball(one, heavy).await,
        67 | 93 => stalkers(one, kind, heavy).await,
        82 => through(one, heavy).await,
        103 => final_flash(one).await,
        105 => death_ball(one).await,
        107 => masenko(one).await,
        109 => returning(one).await,
        112 => cross_cut(one, heavy).await,
        114 => cells_storm(one).await,
        115 => photon_storm(one).await,
        116 => hell_burst(one).await,
        117 => barrier(one).await,
        _ => {}
    }
}

/// Which of four by stance and strength.
fn by_stance(one: &impl Actor, heavy: bool) -> usize {
    usize::from(heavy) + if one.stance() == GROUND { 0 } else { 2 }
}

/// Up and down turn who fires.
fn turns(one: &impl Actor, angle: f64) {
    let held = one.held_from_far();
    if held & (UP | DOWN) != 0 {
        let side = if held & UP != 0 { 1.0 } else { -1.0 };
        one.set_angle(remainder(one.angle() + angle * side));
    }
}

/// What all supers do at first.
fn begins_super(one: &impl Actor) {
    one.stop_time("Head");
    one.spend(FOR_SUPERS);
}

/// 0x1F8950, 0x1F8BF0: each press adds one more, light or heavy.
async fn volley(one: &impl Actor, heavy: bool) {
    // 0x47DA70: the motion of each shot and when it leaves.
    const VOLLEY: [(usize, i64); 6] = [(0, 14), (0, 24), (1, 9), (2, 9), (1, 9), (2, 9)];
    let (slot, number) = (slot_of(one, 7), one.number());
    let low = one.stance() == GROUND;
    one.face();
    one.play(slot, 0, 0.02);
    let early = ENDS[by_stance(one, heavy)];
    one.says(4);
    one.gain(if number == 2 { 3.0 } else { 2.0 });
    let most = match (number, low) {
        (29, _) => 2,
        (_, true) => 4,
        (_, false) => 6,
    };
    let mut pressed = vec![heavy];
    let (mut heavy, mut phase, mut done, mut waits) = (heavy, 0, 0, 0);
    let (mut frames, mut last, mut hits) = (-1, 0, None);
    loop {
        frame().await;
        if pressed.len() < 6 {
            let button = [LIGHT, HEAVY]
                .into_iter()
                .find(|&one_of| one.pressed(one_of) != 0);
            pressed.extend(button.map(|button| button == HEAVY));
        }
        frames += 1;
        if matches!(phase, 0 | 1 | 10) {
            one.advance();
            one.drift();
            let (_, leaves) = VOLLEY[done];
            if frames < leaves {
                continue;
            }
            let (mut level, mut kind) = (2, i64::from(heavy));
            if phase == 0 {
                level = 1;
                hits = Some(one.held_hits());
            }
            if number == 29 {
                (level, kind) = (2 * level + 1, kind + 4);
            } else if one.is_golden() {
                (level, kind) = (2 * level + 1, kind + 2);
            }
            if phase >= 2 {
                one.says(5);
            }
            let bone = if done % 2 != 0 { LEFT_HAND } else { RIGHT_HAND };
            let shot = Shot::new("c_shot", 0x4ADAC0 + RECORD * kind, bone).look("e02244");
            one.throw(shot.level(level).hits(&hits).with("spin", With::Whole(5)));
            done += 1;
            phase = if done < most { phase + 1 } else { 100 };
            (waits, last) = (30, early + one.length());
            one.sound(31, Channel::Common);
            continue;
        }
        if matches!(phase, 2 | 11) {
            if pressed.len() > done {
                (heavy, phase, frames) = (pressed[done], 10, 0);
                one.play(slot, VOLLEY[done].0, 0.17);
                one.advance();
                continue;
            }
            waits -= 1;
            if waits <= 0 {
                phase = 100;
            }
        }
        one.advance();
        one.drift();
        if one.frame() >= last || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1F9250, 0x1F93B0: five shots from one side to the other.
async fn fan(one: &impl Actor, kind: i64, heavy: bool) {
    // Which way each of five goes, by the command, and which hits (0x47DB00).
    const FAN: [(f64, i64); 5] = [(-50.0, 2), (-25.0, 2), (0.0, 1), (25.0, 2), (50.0, 2)];
    let (slot, turned) = (slot_of(one, kind), one.which_command());
    one.face();
    one.play(slot, 2 * usize::from(heavy) + 4 * turned, 0.02);
    one.gain(if kind == 8 { 4.0 } else { 3.0 });
    let mut fired = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if fired == FAN.len() {
            if one.is_finished() {
                one.come_to_rest();
            }
        } else if one.frame() >= 20 + 8 * fired as i64 {
            if fired == 0 {
                one.shouts(0, Some(16));
                one.looks_angry(0.0, 0.7, 0.25);
            }
            let (way, mut level) = FAN[fired];
            let mut record = i64::from(heavy);
            if one.is_golden() {
                (level, record) = (2 * level + 1, record + 2);
            }
            let way = way.to_radians() * if turned != 0 { -1.0 } else { 1.0 };
            let shot = Shot::new("c_shot", 0x4ADC70 + RECORD * record, AT_FEET).look("e02245");
            let shot = shot.at([0.0, 10.0, 8.0]).level(level);
            one.throw(
                shot.with("turn", With::Part(way))
                    .with("spin", With::Whole(5)),
            );
            one.sound(31, Channel::Common);
            fired += 1;
        }
    }
}

/// 0x21B010, 0x21B1E0: a row of shots; pressing on makes them denser.
async fn final_flash(one: &impl Actor) {
    let low = one.is_grounded();
    one.face();
    one.play(slot_of(one, 103), 0, 0.02);
    let (begin, fires, end, sooner) = if low {
        (7, 11, 96, 1.0)
    } else {
        (5, 9, 94, 1.5)
    };
    one.keep_safe_for(fires + 1);
    let (mut phase, mut pressed, mut fired) = (0, 0, 0);
    let (mut time, mut waits, mut steers) = (0.0, 70, false);
    loop {
        frame().await;
        let golden = one.is_golden();
        pressed += i64::from(one.pressed(BLOWS) != 0);
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= begin {
                (phase, pressed) = (1, 0);
                begins_super(one);
                one.says(9);
            }
        } else if phase == 1 {
            if at >= fires {
                (phase, steers) = (2, true);
            }
        } else if phase <= 3 {
            if phase == 2 {
                waits -= 1;
                if waits <= 0 {
                    phase = 3;
                    if one.opponent().1 == HURT_STATE {
                        one.says(10);
                    }
                }
            }
            if pressed != 0 {
                time -= sooner;
                pressed -= 1;
            }
            time -= 1.0;
            if time <= 0.0 {
                time += 8.0;
                let level = if golden { 3 } else { 1 } + i64::from(fired > 0);
                let record = 0x4AD370 + RECORD * i64::from(golden);
                let shot = Shot::new("c_ray", record, RIGHT_HAND).look("e02340");
                let ray = one.throw(shot.level(level));
                one.set_shot(&ray, "m_phase", fired);
                fired += 1;
                one.sound(0, Channel::Own);
            }
            if at >= end {
                phase += 1;
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
        if steers {
            turns(one, if golden { 1.0 } else { 0.5 } * DEGREE);
        }
    }
}

/// 0x205DA0, 0x205F30: up to three, or pairs of them when heavy.
async fn cells_shots(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 39);
    one.face();
    one.play(slot, if heavy { 4 } else { 0 }, 0.02);
    one.gain(3.0);
    let (mut pressed, mut fired, mut leaves) = (0, 0, 12);
    let (mut phase, mut waits) = (0, 0);
    let button = if heavy { HEAVY } else { LIGHT };
    let ways: &[f64] = if heavy { &[30.0, -30.0] } else { &[0.0] };
    loop {
        frame().await;
        if pressed < 3 && one.pressed(button) != 0 {
            pressed += 1;
        }
        one.advance();
        one.drift();
        if matches!(phase, 0 | 10) {
            if one.frame() < leaves {
                continue;
            }
            for way in ways {
                let record = 0x4AE8D0 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_shot", record, LEFT_ARM).look("e22276");
                let shot = shot.at([4.0, 0.0, 0.0]).with("spin", With::Whole(5));
                one.throw(shot.with("turn", With::Part(way.to_radians())));
            }
            one.sound(37, Channel::Common);
            one.sound(16, Channel::Voice);
            (fired, waits) = (fired + 1, 20);
            phase = if fired < 3 { phase + 1 } else { 100 };
            continue;
        }
        if matches!(phase, 1 | 11) {
            waits -= 1;
            if pressed > fired && waits >= 0 {
                (phase, leaves) = (10, 9);
                one.play(slot, if heavy { 6 } else { 2 }, 0.17);
                one.advance();
                continue;
            }
        }
        if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21F8A0, 0x21F9B0: shots for 70 frames; pressing on hurries them.
async fn cells_storm(one: &impl Actor) {
    let slot = slot_of(one, 114);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(11);
    let (mut phase, mut fired, mut waits) = (0, 0, 0);
    let mut mash = Mash::new(one);
    let (mut leaves, mut time, mut steers) = (12, 0, false);
    loop {
        frame().await;
        one.advance();
        one.drift();
        time += 1;
        if steers {
            turns(one, 2.0 * DEGREE);
            if mash.takes(one) {
                one.advance();
                one.advance();
            }
        }
        let at = one.frame();
        if phase == 0 {
            if at >= 5 {
                (phase, steers, waits) = (1, true, 35);
                mash = Mash::new(one);
                begins_super(one);
                one.sound(21, Channel::Voice);
            }
        } else if phase <= 2 {
            phase = 2;
            if waits >= 0 {
                waits -= 1;
                if waits <= 0 {
                    one.sound(14, Channel::Voice);
                }
            }
            if at >= leaves {
                phase = 3;
                let turn = TAU * f64::from(time) / 30.0;
                let shot = Shot::new("c_shot", 0x4B04B0, LEFT_ARM).look("e22276");
                let shot = shot.at([4.0, turn.sin(), turn.cos()]);
                let level = if fired != 0 { 2 } else { 1 };
                one.throw(shot.level(level).with("spin", With::Whole(5)));
                one.sound(37, Channel::Common);
                fired += 1;
            }
        } else if phase == 3 {
            if time < 70 {
                (phase, leaves) = (2, 9);
                one.play(slot, 1, 0.02);
                one.advance();
            } else {
                (phase, steers) = (4, false);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21D670, 0x21D790: ten shots, or fifteen as a Super Saiyan.
async fn masenko(one: &impl Actor) {
    let (golden, slot) = (one.is_golden(), slot_of(one, 107));
    // Which of the voices (0x4C1BB0, 0x4C1E40).
    let (first, second) = if one.number() == 5 {
        (18, 23)
    } else {
        (23, 24)
    };
    one.face();
    one.play(slot, if golden { 3 } else { 0 }, 0.02);
    let (most, mut again, mut leaves) = if golden { (15, 2, 12) } else { (10, 0, 19) };
    one.sound(first, Channel::Voice);
    one.keep_safe_for(12);
    let (mut phase, mut fired) = (0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 8 {
                phase = 5;
                begins_super(one);
            }
        } else if phase <= 11 {
            if phase == 5 {
                phase = if golden { 10 } else { 11 };
                one.sound(second, Channel::Voice);
            }
            turns(one, 1.2_f64.to_radians());
            if again > 0 && one.has_changed() {
                (again, leaves) = (again - 1, 75);
            }
            if at < leaves {
                continue;
            }
            let level = match (fired > 0, golden) {
                (true, true) => 5,
                (true, false) => 2,
                (false, true) => 3,
                (false, false) => 1,
            };
            let bone = if phase == 11 { LEFT_HAND } else { RIGHT_HAND };
            let record = 0x4B02D0 + RECORD * i64::from(golden);
            one.throw(
                Shot::new("c_lengthens", record, bone)
                    .level(level)
                    .look("e05344"),
            );
            one.sound(37, Channel::Common);
            (leaves, fired) = (leaves + 7, fired + 1);
            phase = match phase {
                11 => 10,
                _ if fired >= most => 30,
                _ => 11,
            };
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1FF8C0, 0x1FFA00: thicker as a Super Saiyan.
async fn masenko_beam(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 18);
    one.face();
    one.play(slot, if heavy { 2 } else { 0 }, 0.02);
    one.gain(3.0);
    let turn: f64 = if heavy { 0.02908882 } else { 0.03739991 };
    let (turn, mut leaves) = (turn.to_degrees().to_radians(), false);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !leaves {
            turns(one, turn);
            if one.is_finished() {
                leaves = true;
                let (golden, hits) = (i64::from(one.is_golden()), one.held_hits());
                one.play(slot, if heavy { 6 } else { 4 }, 0.02);
                let record = 0x4AE180 + RECORD * (i64::from(heavy) + 2 * golden);
                let shot = Shot::new("c_beamlet", record, RIGHT_HAND).look("e05255");
                let shot = shot.level(1 + golden).hits(&Some(hits));
                one.throw(shot.with("spin", With::Whole(20)));
                let older = one.number() == 27;
                one.sound(if older { 2 } else { 25 }, Channel::Own);
                one.sound(if older { 17 } else { 14 }, Channel::Voice);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21E250, 0x21E340: what Chi-Chi throws comes back.
async fn returning(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 109), 0, 0.02);
    one.keep_safe_for(11);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 4 {
            phase = 1;
            begins_super(one);
            one.sound(39, Channel::Voice);
        } else if phase == 1 && at >= 12 {
            phase = 2;
            let shot = Shot::new("c_returns", 0x4B0370, AT_FEET).look("e10346");
            let shot = shot
                .at([0.0, 10.0, 8.0])
                .with("back", With::Record(0x4B03B8));
            one.throw(shot.with("spin", With::Turns([30.0, 0.0, 0.0])));
            one.sound(40, Channel::Voice);
        } else if phase == 2 && one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21C1D0, 0x21C370: grows as long as the button is held.
async fn death_ball(one: &impl Actor) {
    let (slot, late) = (slot_of(one, 105), one.number() == 11);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(10);
    let (mut phase, mut ball) = (0, None);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 5 {
                phase = 1;
                begins_super(one);
                one.says(15);
            }
        } else if phase == 1 {
            if at >= 6 {
                phase = 2;
                let shot = Shot::new("c_grows", 0x4B0220, RIGHT_ARM).look("e09342");
                let shot = shot.at([4.0, 0.0, 0.0]).level(2);
                let shot = shot.with("thrown", With::Record(0x4B0268));
                ball = Some(one.throw(shot.with("goes_on", With::Is(late))));
                one.sound(68, Channel::Common);
            }
        } else if phase == 2 {
            if at >= 12 {
                phase = 10;
            }
        } else if phase == 10 {
            if at < 126 && one.holds(BLOWS) {
                continue;
            }
            phase = 30;
            one.play(slot, 2, 0.02);
            one.advance();
            one.face();
            if let Some(ball) = &ball {
                one.let_fly(ball);
            }
            one.sound(68, Channel::Common);
            one.says(16);
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x20A430, 0x20A530: his fist flies out of the arm.
async fn hell_flash(one: &impl Actor, heavy: bool) {
    // When it may move again (0x47FF10).
    let (end, mut phase) = ([72, 73, 71, 72][by_stance(one, heavy)], 0);
    one.face();
    one.play(slot_of(one, 45), usize::from(heavy), 0.02);
    one.gain(3.0);
    one.sound(18, Channel::Voice);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 18 {
            phase = 1;
            let record = 0x4AEC30 + RECORD * i64::from(heavy);
            let shot = Shot::new("c_first", record, RIGHT_HAND).look("e23282");
            let fist = one.throw(shot.with("spin", With::Whole(50)));
            one.carry_fist(&fist);
            one.set_hands_off("R");
            one.sound(27, Channel::Own);
        } else if phase == 1 && at >= 46 {
            phase = 2;
            one.set_hands_off("");
        } else if phase == 2 && (at >= end || one.is_finished()) {
            one.come_to_rest();
        }
    }
}

/// 0x232840, 0x232920: waits in the air, flies and bursts.
async fn burst_ball(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 54), if heavy { 2 } else { 0 }, 0.02);
    one.gain(3.0);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 4 {
                phase = 1;
                let record = 0x4B1AD0 + 2 * RECORD * i64::from(heavy);
                let shot = Shot::new("c_bursts", record, RIGHT_ARM).look("e29291");
                let shot = shot.at([4.5, 0.0, 0.0]);
                one.throw(shot.with("burst", With::Record(record + RECORD)));
            }
            continue;
        }
        if phase == 1 && at >= 15 {
            phase = 2;
            one.sound(18, Channel::Voice);
        }
        if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1FB570, 0x1FB800: a disc that turns a corner.
async fn cutter(one: &impl Actor, heavy: bool) {
    let mut end = ENDS[by_stance(one, heavy)];
    one.face();
    one.play(slot_of(one, 13), usize::from(heavy), 0.02);
    one.gain(if one.number() == 9 { 3.0 } else { 2.0 });
    let mut fired = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !fired {
            if at < 12 {
                continue;
            }
            fired = true;
            let record = 0x4ADE20 + RECORD * i64::from(heavy);
            let shot = Shot::new("c_corner", record, AT_FEET).look("e09250");
            let shot = shot.at([0.0, 10.0, 8.0]);
            one.throw(shot.with("spin", With::Turns([0.0, 8.0, 0.0])));
            one.sound(52, Channel::Common);
            one.says(10);
            end += one.length();
        } else if at >= end || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x1FBC00, 0x1FBDF0: five from below that wait, and go.
async fn rising(one: &impl Actor, heavy: bool) {
    const RISING: [(i64, f64); 5] = [(22, 14.0), (26, 10.0), (30, 6.0), (34, 12.0), (38, 8.0)];
    let end = ENDS[by_stance(one, heavy)];
    one.face();
    one.play(slot_of(one, 14), if heavy { 3 } else { 0 }, 0.02);
    one.gain(2.0);
    one.forget_shots();
    let mut done = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if let Some(&(_, out)) = RISING.get(done).filter(|(first, _)| at >= *first) {
            let record = 0x4ADED0 + RECORD * i64::from(heavy);
            let shot = Shot::new("c_rises", record, AT_FEET).look("e09251");
            let shot = shot.at([0.0, 0.0, out]).with("late", With::Is(heavy));
            let shot = one.throw(shot.with("index", With::Whole(done as i64)));
            one.wait_for(&shot);
            let taught = one.number() == 22; // 0x1FBAF0
            if done == 0 && taught {
                one.sound(13, Channel::Voice);
            } else if done == 0 {
                one.says(11);
            }
            one.sound(if taught { 25 } else { 3 }, Channel::Own);
            done += 1;
        } else if done == RISING.len() && (at >= one.length() + end || one.is_finished()) {
            one.come_to_rest();
        }
    }
}

/// 0x211430, 0x211670: they turn when they are under the opponent.
async fn stalkers(one: &impl Actor, kind: i64, heavy: bool) {
    let single = kind == 93;
    one.face();
    one.play(slot_of(one, kind), if heavy { 2 } else { 0 }, 0.02);
    one.gain(if single { 2.0 } else { 3.0 });
    let leaves: &[i64] = if single { &[12] } else { &[12, 20, 28] }; // 0x4F8308
    let mut done = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if let Some(&first) = leaves.get(done) {
            if one.frame() >= first {
                if single {
                    one.sound(22, Channel::Voice);
                } else if done == 0 {
                    one.shouts(0, None);
                }
                let record = 0x4AF140 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_under", record, RIGHT_HAND).look("e09304");
                let waits = With::Whole(if single { 14 } else { 10 });
                let shot = shot.at([0.0, 0.0, -2.0]).with("waits", waits);
                one.throw(shot.with("spin", With::Whole(20)));
                one.sound(52, Channel::Common);
                done += 1;
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22BAB0, 0x22BC80: throws one, and the next time it goes off.
async fn bomb(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 35);
    one.halt();
    if one.has_shots() {
        one.play(slot, 6, 0.02);
        one.shouts(1, None);
        let mut told = false;
        loop {
            frame().await;
            one.advance();
            one.drift();
            if !told && one.frame() >= 6 {
                told = true;
                one.tell_shots();
                one.sound(62, Channel::Common);
            } else if told && one.is_finished() {
                one.come_to_rest();
            }
        }
    }
    one.face();
    one.play(slot, if heavy { 3 } else { 0 }, 0.02);
    one.shouts(0, None);
    one.gain(3.0);
    let mut thrown = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !thrown {
            if one.frame() >= 14 {
                thrown = true;
                let record = 0x4B1270 + 2 * RECORD * i64::from(heavy);
                let pitch = if heavy { -50.0_f64 } else { -70.0 }.to_radians();
                let shot = Shot::new("c_bomb", record, RIGHT_HAND).look("e11272");
                let shot = shot.at([0.5, 1.0, 0.0]).with("pitch", With::Part(pitch));
                let shot = shot.with("burst", With::Record(record + RECORD));
                let shot = one.throw(shot.with("spin", With::Turns([0.0, 4.0, 0.0])));
                one.forget_shots();
                one.wait_for(&shot);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2038A0, 0x203B00: a wave out of the sword; two with both buttons.
async fn waves(one: &impl Actor, heavy: bool) {
    let (slot, golden) = (slot_of(one, 36), i64::from(one.is_golden()));
    let mut both = one.holds(LIGHT) && one.holds(HEAVY);
    one.face();
    let index = match (both, heavy) {
        (true, _) => 6,
        (false, true) => 3,
        (false, false) => 0,
    };
    one.play(slot, index, 0.05);
    one.sword(Sword::Drawn, 0);
    one.gain(3.0);
    let (mut phase, mut whistled) = (0, false);
    let leaves = |way: i64| {
        let record = 0x4AE7B0 + RECORD * (i64::from(heavy) + 2 * golden);
        let shot = Shot::new("c_wave", record, HEAD).look("e12273");
        let side = if way & 1 != 0 { 1.7 } else { -1.7 };
        let shot = shot.at([1.3, side, 0.0]).level(1 + golden);
        one.throw(shot.with("way", With::Whole(way)));
        one.sound(31, Channel::Common);
    };
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if both {
                phase = 1;
                continue;
            }
            phase = i64::from(at >= 4);
            let (first, second) = if heavy {
                (HEAVY, LIGHT)
            } else {
                (LIGHT, HEAVY)
            };
            if one.holds(first) && one.pressed(second) != 0 {
                both = true;
                one.play(slot, 6, 0.02);
                phase += 1;
            }
        } else if phase == 1 {
            one.sword(Sword::Glows, 3);
            if both {
                one.sword(Sword::Fades, 22);
            }
            if !whistled && at >= if both { 22 } else { 11 } {
                whistled = true;
                one.sound(1, Channel::Own);
            }
            if at >= if both { 25 } else { 13 } {
                if both {
                    leaves(2);
                    leaves(3);
                } else {
                    leaves(i64::from(heavy));
                }
                one.sound(24, Channel::Voice);
                phase = if both { 3 } else { 2 };
            }
        } else if phase == 2 {
            one.sword(Sword::Fades, 15);
            one.sword(Sword::Sheathed, 47);
            if at >= 50 {
                one.come_to_rest();
            }
        } else {
            one.sword(Sword::Sheathed, 52);
            if one.is_finished() {
                one.come_to_rest();
            }
        }
    }
}

/// 0x216DA0, 0x216F50: a dash that goes through the opponent.
async fn through(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 82);
    one.face();
    one.play(slot, 0, 0.02);
    one.shouts(0, None);
    one.gain(5.0);
    // How long it lasts, how far it gets, and how often it hits.
    let (mut time, far, mut times) = if heavy { (14, 45.0, 4) } else { (10, 32.0, 2) };
    let (mut phase, mut waits) = (0, false);
    let (mut seen, mut speed) = (None, [0.0; 3]);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 {
            if one.is_finished() {
                phase = 1;
                one.set_careful(true);
                one.play(slot, 1, 0.02);
                let way = one.toward_opponent(Some(0.2094395));
                speed = way.map(|part| part * far / f64::from(time));
                one.set_speed(speed);
            }
        } else if phase == 1 {
            phase = 2;
            one.sound(53, Channel::Common);
            let shot = Shot::new("c_dashes", 0x4B0190, HEAD).look("e12319");
            seen = Some(one.throw(shot.at([1.3, -1.7, 0.0])));
        } else if phase < 10 {
            if phase == 3 {
                if waits && one.frame() > 6 {
                    one.set_speed(speed);
                    waits = false;
                }
                if one.is_finished() {
                    phase = 2;
                    one.play(slot, 1, 0.02);
                    one.forget_catch();
                    one.forget_landing();
                }
            }
            let hit = one.has_caught() || one.has_landed();
            if time > 0 && hit {
                times -= 1;
            }
            if time <= 0 || hit && times <= 0 {
                phase = 10;
                one.halt();
                one.play(slot, 2, 0.02);
                one.set_careful(false);
                if let Some(seen) = &seen {
                    one.set_shot(seen, "m_done", 1);
                }
            } else if hit {
                phase = 3;
                one.play(slot, 3, 0.02);
                if one.has_caught() {
                    one.halt();
                    waits = true;
                }
                one.forget_catch();
                one.forget_landing();
            }
            if !waits {
                time -= 1;
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x21F060, 0x21F1A0: five cuts, and when one hit a great one.
async fn cross_cut(one: &impl Actor, heavy: bool) {
    let (slot, golden) = (slot_of(one, 112), i64::from(one.is_golden()));
    one.face();
    one.play(slot, 0, 0.02);
    one.sword(Sword::Drawn, 0);
    one.sword(Sword::Fades, 0);
    one.keep_safe_for(12);
    let (mut phase, mut hit) = (0, false);
    let mut whooshes: &[i64] = &[10];
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 0 {
            if at >= 4 {
                phase = 1;
                begins_super(one);
                one.sound(28, Channel::Voice);
            }
        } else if phase <= 2 {
            if phase == 1 {
                one.sword(Sword::Glows, 8);
            } else {
                hit = hit || one.has_landed();
            }
            if let Some((_, rest)) = whooshes.split_first().filter(|(first, _)| at >= **first) {
                whooshes = rest;
                one.sound(1, Channel::Own);
            }
            if over && phase == 1 {
                (phase, whooshes) = (2, &[2, 13, 22, 29, 40]);
                one.play(slot, 3, 0.02);
                one.advance();
                one.sound(25, Channel::Voice);
            } else if over {
                one.sword(Sword::Fades, 0);
                phase = if hit { 3 } else { 5 };
                one.play(slot, if hit { 7 } else { 6 }, 0.02);
                one.advance();
            }
        } else if phase == 3 {
            if at >= 21 {
                phase = 4;
                one.sound(58, Channel::Common);
                one.sound(19, Channel::Voice);
                let record = 0x4AC510 + RECORD * (i64::from(heavy) + 2 * golden);
                let shot = Shot::new("c_cross", record, HEAD).look("e12349");
                one.throw(shot.at([1.3, -1.7, 0.0]).level(1 + golden));
            }
        } else {
            one.sword(Sword::Sheathed, if phase == 4 { 61 } else { 19 });
            if over {
                one.come_to_rest();
            }
        }
    }
}

/// 0x206760, 0x2068F0: around where the opponent was, and shoots.
async fn aside(one: &impl Actor, heavy: bool) {
    // When it shoots; from when it brakes, and when it ends (0x47F890).
    const SHOTS: [i64; 5] = [14, 22, 30, 38, 999];
    let (slot, which) = (slot_of(one, 40), one.which_command());
    let (brakes, ends) = if heavy { (42, 74) } else { (26, 73) };
    let side: f64 = if which != 0 { -1.0 } else { 1.0 };
    one.face();
    let [x, y, z] = one.opponent().0.position;
    let goal = [x, y - one.opponent_height() + 10.0, z];
    one.play(slot, 3 * which, 0.02);
    one.gain(3.0);
    let (mut phase, mut done) = (0, 0);
    loop {
        frame().await;
        one.advance();
        let at = one.frame();
        if phase == 0 {
            one.drift();
            if at >= 10 {
                phase = 1;
                one.shouts(0, None);
            }
            continue;
        }
        if phase == 1 {
            one.turn_by((-3.0 * side).to_radians());
            let way = one.angle() + side * FRAC_PI_2;
            one.set_speed([3.0 * way.sin(), 0.0, 3.0 * way.cos()]);
            one.drift();
            if at >= SHOTS[done] {
                done += 1;
                let record = 0x4AE960 + RECORD * i64::from(heavy);
                let bone = if which != 0 { RIGHT_ARM } else { LEFT_ARM };
                let shot = Shot::new("c_past", record, bone).look("e22276");
                let shot = shot.at([3.0, 0.0, 0.0]).with("goal", With::Turns(goal));
                one.throw(shot.with("spin", With::Whole(5)));
                one.sound(37, Channel::Common);
                continue;
            }
            if at < brakes {
                continue;
            }
            phase = 2;
            one.set_drag(one.speed().map(|part| -0.1 * part));
            one.play(slot, 3 * which + 2, 0.02);
            continue;
        }
        one.drift();
        if one.frame() >= ends {
            one.come_to_rest();
        }
    }
}

/// 0x208810, 0x208A50: one straight shot.
async fn photon(one: &impl Actor, heavy: bool) {
    const PHOTON_ENDS: [[i64; 4]; 2] = [[-2, -1, -3, -2], [-4, -3, -5, -4]];
    let mut until = PHOTON_ENDS[usize::from(one.number() == 25)][by_stance(one, heavy)];
    one.face();
    one.play(slot_of(one, 42), usize::from(heavy), 0.02);
    one.gain(2.0);
    let mut fired = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !fired {
            if one.frame() < 15 {
                continue;
            }
            fired = true;
            let record = 0x4AEB70 + RECORD * i64::from(heavy);
            let shot = Shot::new("c_pulses", record, LEFT_ARM).look("e25352");
            one.throw(shot.at([2.0, 0.0, 0.0]));
            one.sound(37, Channel::Common);
            one.says(8);
            until += one.length();
        }
        if one.frame() >= until || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x220120, 0x220310: shots from both hands; pressing hurries them.
async fn photon_storm(one: &impl Actor) {
    let (slot, low) = (slot_of(one, 115), one.stance() == GROUND);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(12);
    let (mut phase, mut time, mut fired) = (0, 0, 0);
    let (mut waits, mut until, mut hits) = (13, 0, None);
    let mut mash = Mash::new(one);
    loop {
        frame().await;
        one.advance();
        one.drift();
        time += 1;
        waits -= 1;
        if fired > 0 && mash.takes(one) {
            waits -= 3;
        }
        if phase == 0 {
            if one.frame() >= 5 {
                phase = 1;
                hits = Some(one.held_hits());
                mash = Mash::new(one);
                begins_super(one);
                one.says(17);
            }
        } else if phase == 1 {
            if waits > 0 {
                continue;
            }
            let bone = if fired % 2 != 0 { LEFT_ARM } else { RIGHT_ARM };
            let shot = Shot::new("c_pulses", 0x4B0500, bone).look("e25352");
            let shot = shot.at([3.5, 0.0, 0.0]).hits(&hits);
            one.throw(shot.level(if fired > 0 { 2 } else { 1 }));
            one.sound(37, Channel::Common);
            (fired, phase) = (fired + 1, 2);
        } else if phase == 2 {
            (phase, waits) = (1, 4);
            if time >= 45 {
                phase = 3;
                one.play(slot, 2, 0.02);
                until = if low { 53 } else { 52 };
                if one.opponent().1 == HURT_STATE {
                    one.says(18);
                }
            }
        } else if one.frame() >= until || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x220EB0, 0x220F90: for all of the super gauge.
async fn barrier(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 117), 0, 0.02);
    one.sound(24, Channel::Voice);
    one.keep_safe_for(13);
    let (mut phase, mut hurt) = (0, false);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 8 {
                phase = 1;
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
            }
        } else if phase == 1 {
            if at >= 12 {
                phase = 2;
                one.throw(Shot::new("c_barrier", 0x4ACC10, MIDDLE).look("e24354"));
                one.sound(1, Channel::Own);
            }
        } else if phase == 2 && at >= 14 {
            phase = 3;
            if one.opponent().1 == HURT_STATE {
                hurt = true;
                one.sound(25, Channel::Voice);
            }
        } else if phase == 3 && one.is_finished() {
            if hurt {
                one.sound(26, Channel::Voice);
            }
            one.come_to_rest();
        }
    }
}

/// 0x220810, 0x220930: takes the hands off, and shoots into the floor.
async fn hell_burst(one: &impl Actor) {
    let slot = slot_of(one, 116);
    let until = if one.stance() == GROUND { 53 } else { 52 };
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(16);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 0 {
            if at != 0 {
                phase = 10;
                begins_super(one);
            }
        } else if phase == 10 {
            if over {
                phase = 30;
                one.play(slot, 1, 0.02);
                one.advance();
                let shot = Shot::new("c_flash_down", 0x4AC7B0, RIGHT_ARM).look("e23353");
                let pitch = With::Part(45.0_f64.to_radians());
                let shot = shot.at([5.5, 1.0, -2.0]).with("pitch", pitch);
                one.throw(shot.with("burst", With::Record(0x4ACBC0)));
                one.sound(37, Channel::Common);
                one.sound(21, Channel::Voice);
            }
        } else if at >= until || over {
            one.come_to_rest();
        }
    }
}
