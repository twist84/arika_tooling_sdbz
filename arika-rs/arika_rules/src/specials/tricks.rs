//! Moves that set something up, take something, or change who does them.
use std::f64::consts::TAU;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use super::{
    along, begins_super, slot_of, Whistle, AT_FEET, BLOWS, CHEST, DEGREE, FOR_SUPERS, LEFT_ARM,
    LEFT_HAND, MIDDLE, RECORD, RIGHT_HAND,
};
use crate::actor::{Actor, Channel, Face, Next, Shot, With};
use crate::buttons::{AHEAD, BACK, DOWN, HEAVY, JUMP, LIGHT, UP};
use crate::grip::{Grip, LetGo, HELD};
use crate::script::frame;
use crate::space::length;

/// States.
const LANDS: i64 = 11;
const FALLS: i64 = 35;
const GUARDED: i64 = 44;
/// Against shots and blows.
const ALL_HITS: i64 = 3;

pub fn has(kind: i64) -> bool {
    matches!(
        kind,
        19 | 41 | 72 | 73 | 74 | 78 | 79 | 80 | 81 | 85 | 87 | 88
    ) || matches!(kind, 141 | 142 | 144 | 146 | 148 | 149 | 151 | 152)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        19 => charged_ball(one, heavy).await,
        41 => drain(one, heavy).await,
        72 => bowed_volley(one, heavy).await,
        73 => standing_wind(one, heavy).await,
        74 => waves_fan(one, heavy).await,
        78 => swoop(one).await,
        79 | 80 => shells(one, kind, heavy).await,
        81 => loaded(one, heavy).await,
        85 => lunge(one, heavy).await,
        87 => dives(one, heavy).await,
        88 => ring(one, heavy).await,
        141 => solar_flare(one).await,
        142 => strews(one).await,
        144 => outburst(one).await,
        146 => storm(one).await,
        148 | 149 => changes(one, kind).await,
        151 => builds(one).await,
        152 => lance(one).await,
        _ => {}
    }
}

/// 0x226C70, 0x226D90: a light that dazzles.
async fn solar_flare(one: &impl Actor) {
    let (slot, mut phase, cell) = (slot_of(one, 141), 0, one.number() == 22);
    one.face();
    one.play(slot, 0, 0.02);
    one.keep_safe_for(17);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 5 {
                phase = 1;
                one.sound(if cell { 13 } else { 27 }, Channel::Voice);
                begins_super(one);
            }
        } else if phase == 1 {
            if at >= 13 {
                phase = 2;
                let head = one.reach(one, "Head", [0.0, 5.0, -3.5]);
                one.flare_at("eff/e04/e04378", head, Some(0));
                one.sound(if cell { 28 } else { 34 }, Channel::Own);
                if !cell {
                    one.sound(28, Channel::Voice);
                }
            }
        } else if phase == 2 {
            if at >= 27 {
                phase = 20;
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x215960, 0x215A70: who hits him finds him gone, and above.
async fn swoop(one: &impl Actor) {
    /// Frames, for a blow.
    const WAITS_FOR: i64 = 39;
    let (slot, mut phase, mut time) = (slot_of(one, 78), 0, 0);
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(1.0);
    let above = |up: f64| {
        let ([x, y, z], [ahead, _, side]) = (one.opponent().0.position, one.other().ahead());
        one.set_position([x + 0.2 * ahead, y + up, z + 0.2 * side]);
        one.settle();
    };
    loop {
        frame().await;
        if phase == 30 && one.has_landed() {
            phase = 40; // it hit: off again
            one.play(slot, 4, 0.0);
            let [x, _, z] = one.ahead();
            one.set_speed([-0.7 * x, 1.2, -0.7 * z]);
            one.set_pull([0.0, -0.07, 0.0]);
            one.set_drag([0.005 * x, 0.0, 0.005 * z]);
            one.set_careful(true);
        }
        one.advance();
        one.drift();
        match phase {
            0 => {
                if one.frame() >= 5 {
                    phase = 10;
                    one.looks(Face::Teases, 0.5, -1.0, 0.0);
                }
            }
            10 | 11 => {
                if phase == 10 && one.is_finished() {
                    phase = 11;
                    one.play(slot, 1, 0.02);
                    one.advance();
                    one.sound(24, Channel::Voice);
                }
                if one.has_parried() {
                    (phase, time) = (20, 0); // 0x216130
                    one.forget_parry();
                    one.keep_safe_for(11);
                    one.throw(Shot::new("c_left_behind", 0x4B0010, AT_FEET));
                    one.sound(29, Channel::Own);
                } else if phase == 11 && one.frame() >= WAITS_FOR {
                    phase = 15;
                    one.looks(Face::Rests, 2.0, -1.0, 0.0);
                    one.play(slot, 2, 0.02);
                    one.advance();
                }
            }
            15 => {
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
            20 | 22 => {
                time += 1;
                one.set_unseen(true);
                if phase == 20 && time >= 2 {
                    phase = 22;
                    above(40.0);
                } else if phase == 22 && time >= 9 {
                    phase = 30;
                    one.set_unseen(false);
                    one.forget_landing();
                    above(35.0);
                    one.set_speed([0.0, -7.0, 0.0]);
                    one.play(slot, 3, 0.02);
                    one.advance();
                    one.sound(25, Channel::Voice);
                    one.set_careful(false);
                }
            }
            30 => {
                if one.is_grounded() {
                    one.enter(LANDS);
                }
            }
            _ => {
                if one.is_finished() {
                    one.set_careful(false);
                    one.enter(FALLS);
                }
            }
        }
    }
}

/// 0x1FFFE0, 0x200150: faster the longer it is held; may be set off.
async fn charged_ball(one: &impl Actor, heavy: bool) {
    let (slot, button) = (slot_of(one, 19), if heavy { HEAVY } else { LIGHT });
    let (first, more) = (if heavy { 4 } else { 0 }, i64::from(heavy));
    let (mut phase, mut power, mut ball) = (0, 0, None);
    let gohan = one.number() == 5;
    one.face();
    one.play(slot, first, 0.02);
    one.gain(4.0);
    if gohan {
        one.sound(17, Channel::Voice);
    }
    loop {
        frame().await;
        one.advance();
        one.drift();
        let over = one.is_finished();
        if phase == 0 {
            if over {
                phase = 1;
                one.sound(57, Channel::Common);
                one.play(slot, first + 1, 0.02);
            }
        } else if phase == 1 {
            if one.holds(button) && !over {
                power += 1;
            } else {
                phase = 10;
                one.face();
                one.sound(if gohan { 9 } else { 22 }, Channel::Voice);
                one.play(slot, first + 2, 0.02);
            }
        } else if phase == 10 {
            if one.frame() >= 9 {
                phase = 30;
                let golden = i64::from(one.is_golden());
                let record = 0x4AE2A0 + RECORD * (more + 2 * golden);
                let shot = Shot::new("c_charged", record, LEFT_HAND).look("e05256");
                let shot = shot.level(1 + 2 * golden).with("power", With::Whole(power));
                let shot = shot.with("spin", With::Turns([10.0, 0.0, 0.0]));
                let burst = With::Record(0x4ABEF0 + RECORD * more);
                ball = Some(one.throw(shot.with("burst", burst)));
                one.sound(40, Channel::Common);
            }
        } else {
            if one.pressed(BLOWS) != 0 {
                if let Some(ball) = &ball {
                    one.set_shot(ball, "m_told", With::Is(true));
                }
            }
            if over {
                one.come_to_rest();
            }
        }
    }
}

/// 0x214870, 0x214A30: six from both sides, or eight.
async fn bowed_volley(one: &impl Actor, heavy: bool) {
    // How each ball bends (0x481400).
    const BOWS: [f64; 8] = [
        0.0698, -0.0698, 0.0611, -0.0611, 0.0541, -0.0541, 0.0489, -0.0489,
    ];
    let (slot, golden) = (slot_of(one, 72), one.is_golden());
    let most = if golden { 8 } else { 6 };
    let (mut phase, mut thrown, mut waits) = (0, 0, 4);
    one.face();
    one.play(slot, usize::from(heavy), 0.02);
    one.gain(3.0);
    let [x, y, z] = one.opponent().0.last;
    let goal = [x, y - one.opponent_height() + 10.0, z];
    let mut hits = None; // those of the first
    let mut throws = |thrown: &mut usize| {
        // 0x214D60
        hits = Some(hits.take().unwrap_or_else(|| one.held_hits()));
        let side = if *thrown & 1 != 0 { 1.0 } else { -1.0 };
        let faster = if one.holds(AHEAD) {
            1.4
        } else if one.holds(BACK) {
            0.6
        } else {
            1.0
        };
        let level = match (*thrown < 2, golden) {
            (true, true) => 3,
            (true, false) => 1,
            (false, true) => 5,
            (false, false) => 2,
        };
        let record = 0x4AF6F0 + RECORD * (i64::from(heavy) + 2 * i64::from(golden));
        let shot = Shot::new("c_bent", record, MIDDLE).look("e05309");
        let shot = shot.at([side * 8.0, 0.0, 5.0]).level(level).hits(&hits);
        let shot = shot.with("turn", With::Part((side * 15.0_f64).to_radians()));
        let shot = shot.with("bend", With::Part(BOWS[*thrown & 7]));
        let shot = shot.with("goal", With::Turns(goal));
        one.throw(shot.with("faster", With::Part(faster)));
        one.sound(31, Channel::Common);
        *thrown += 1;
    };
    loop {
        frame().await;
        one.advance();
        one.drift();
        match phase {
            0 => {
                if one.frame() >= 14 {
                    phase = 1;
                    throws(&mut thrown);
                    one.sound(16, Channel::Voice);
                }
            }
            1 => {
                if one.is_finished() {
                    phase = 50;
                    one.play(slot, if golden { 4 } else { 2 }, 0.02);
                }
            }
            50 | 51 => {
                if one.frame() >= waits {
                    throws(&mut thrown);
                    (phase, waits) = (phase + 1, if phase == 50 { 13 } else { 4 });
                    if phase == 52 && thrown >= most - 1 {
                        phase = 10;
                    }
                }
            }
            52 => {
                if one.frame() < waits {
                    phase = 50;
                }
            }
            10 => {
                if one.has_changed() {
                    phase = 30;
                    one.play(slot, if heavy { 8 } else { 6 }, 0.02);
                }
            }
            30 => {
                if one.frame() >= 4 {
                    phase = 31;
                    throws(&mut thrown);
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

/// 0x215150, 0x215290: a wind that stays; only one of them.
async fn standing_wind(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 73), if heavy { 4 } else { 0 }, 0.02);
    one.gain(3.0);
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
            let record = 0x4AFCE0 + RECORD * i64::from(heavy);
            let shot = Shot::new("c_eye", record, AT_FEET).look("e10310");
            one.set_eye(shot.at([0.0, 10.0, 8.0]).level(2));
            one.sound(37, Channel::Voice);
        } else if phase == 3 && at >= 37 {
            phase = 4;
            one.set_fan(false);
        }
        if phase > 2 && one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x215590, 0x2156D0: a wind in the air becomes a tall one.
async fn waves_fan(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 74), usize::from(heavy), 0.02);
    one.gain(3.0);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 3 {
            phase = 1;
            one.set_fan(true);
        }
        if phase == 1 && at >= 19 {
            phase = 2;
            one.sound(4, Channel::Own);
        }
        if phase == 2 && at >= 20 {
            phase = 3;
            one.wave_to_wind();
            one.sound(38, Channel::Voice);
        } else if phase == 3 && at >= 44 {
            phase = 4;
            one.set_fan(false);
        }
        if phase > 2 && one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22B2A0, 0x22B6B0: one that splits into four, or one that bursts.
async fn shells(one: &impl Actor, kind: i64, heavy: bool) {
    let splits = kind == 79;
    one.face();
    one.play(slot_of(one, kind), if heavy { 3 } else { 0 }, 0.02);
    one.says(if splits { 20 } else { 21 });
    one.gain(if splits { 3.0 } else { 4.0 });
    let mut thrown = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !thrown {
            if one.frame() >= if splits { 16 } else { 20 } {
                thrown = true;
                let more = 2 * RECORD * i64::from(heavy);
                let (shot, sound) = if splits {
                    let shot = Shot::new("c_splits", 0x4B1050 + more, CHEST);
                    (shot.at([2.0, 10.0, -3.0]).look("e11316"), 34)
                } else {
                    let shot = Shot::new("c_shell", 0x4B1390 + more, AT_FEET);
                    (shot.at([3.0, 10.0, 6.0]).look("e11317"), 31)
                };
                let burst = With::Record(shot.record + RECORD);
                one.throw(shot.with("burst", burst));
                one.sound(sound, Channel::Common);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22C030, 0x22C110: a super that strews five mines.
async fn strews(one: &impl Actor) {
    const MINES: i64 = 5;
    one.face();
    one.play(slot_of(one, 142), 0, 0.02);
    one.keep_safe_for(8);
    let (mut begun, mut thrown) = (false, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !begun && at >= 2 {
            begun = true;
            begins_super(one);
            one.says(22);
        }
        if thrown < MINES {
            if at >= 9 + thrown {
                if thrown == 0 {
                    one.sound(43, Channel::Common); // 0x4838C8
                }
                let shot = Shot::new("c_strewn", 0x4B14B0, AT_FEET).look("e11379");
                let shot = shot.at([0.0, 10.0, 8.0]).with("index", With::Whole(thrown));
                one.throw(shot.with("burst", With::Record(0x4B14F8)));
                thrown += 1;
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x228C60, 0x228DE0: a super of many blows, of 24, 25 and 28.
async fn storm(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 146), 0, 0.02);
    one.keep_safe_for(13);
    let (mut begun, mut whistle) = (false, None);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let whistle = whistle.get_or_insert_with(|| {
            let mut whistle = Whistle::of(one, 22);
            whistle.firsts.pop_front(); // not before the first
            whistle
        });
        let at = one.frame();
        if !begun {
            if at >= 5 {
                begun = true;
                begins_super(one);
                one.says(19);
                one.set_careful(true);
            }
        } else if at >= 52 {
            one.come_to_rest();
        }
        whistle.step(one);
    }
}

/// 0x232310, 0x232440: a super that goes through everything.
async fn lance(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 152), 0, 0.02);
    one.keep_safe_for(13);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 7 {
                phase = 1;
                one.spend(FOR_SUPERS);
                one.stop_time("Head");
                one.sound(24, Channel::Voice);
            }
        } else if phase == 1 {
            if at >= 14 {
                phase = 2;
                let shot = Shot::new("c_lance", 0x4B21C0, LEFT_ARM).look("e29389");
                one.throw(shot.at([1.0, 0.0, 0.0]));
                one.sound(0, Channel::Own);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2294C0, 0x2298B0: much faster, or not to be moved by blows.
async fn changes(one: &impl Actor, kind: i64) {
    const QUICK_FOR: i64 = 600; // 0x4F9610
    const BEARS_FOR: i64 = 480; // 0x4F9618
    let quick = kind == 148;
    one.face();
    one.play(slot_of(one, kind), 0, 0.02);
    one.keep_safe_for(16);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= if quick { 8 } else { 10 } {
                phase = 1;
                begins_super(one);
                one.sound(if quick { 22 } else { 23 }, Channel::Voice);
            }
        } else if phase == 1 {
            if at >= 15 {
                phase = 2;
                let (effect, out, size) = if quick {
                    one.set_changed(QUICK_FOR, 0);
                    one.set_armour(0);
                    ("eff/e23/e23385", 0.0, 1.0)
                } else {
                    one.set_changed(0, BEARS_FOR);
                    one.set_armour(ALL_HITS);
                    ("eff/e23/e23386", 3.0, 3.0)
                };
                one.flare_upright(effect, "Center", [0.0, 0.0, out], size);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x227ED0, 0x227FB0: an ultimate one while he is hit, and only then.
async fn outburst(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 144), 0, 0.02);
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
                one.spend(3 * FOR_SUPERS);
                one.stop_time("Head");
                one.sound(20, Channel::Voice);
            }
        } else if phase == 1 {
            if at >= 12 {
                phase = 2;
                let shot = Shot::new("c_outburst", 0x4AD320, MIDDLE).look("e22381");
                one.throw(shot.with("lasts", With::Whole(48)));
                one.sound(29, Channel::Own);
                one.sound(22, Channel::Voice);
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22FAA0, 0x22FC10: whom it hits is shut in for a while.
async fn ring(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 88), if heavy { 2 } else { 0 }, 0.02);
    one.sound(30, Channel::Voice);
    one.gain(3.0);
    one.set_flesh(true); // 0x35C370
    let mut thrown = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !thrown {
            if one.frame() >= 19 {
                thrown = true;
                one.set_flesh(false);
                let record = 0x4B1E80 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_ring", record, RIGHT_HAND).look("e26325");
                one.throw(shot.with("heavy", With::Is(heavy)));
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x22F320, 0x22F460: is gone, and falls on the opponent.
async fn dives(one: &impl Actor, heavy: bool) {
    const SEEN: &str = "eff/e26/e26324";
    let (slot, first) = (slot_of(one, 87), if heavy { 4 } else { 0 });
    one.face();
    one.play(slot, first, 0.02);
    one.gain(7.0);
    let (mut phase, mut time) = (0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if phase == 0 && one.frame() >= 10 {
            phase = 1;
            one.flare_at(SEEN, one.mover().position, Some(0));
            one.sound(2, Channel::Own);
        }
        match phase {
            1 => {
                if one.is_finished() {
                    phase = 10;
                    one.sound(29, Channel::Voice);
                }
            }
            10 => {
                one.set_unseen(true);
                time += 1;
                if time < 2 {
                    one.keep_safe(); // 0x484310
                    continue;
                }
                phase = 20;
                one.set_unseen(false);
                let (place, [x, _, z]) = (one.opponent().0.position, one.other().ahead());
                one.set_position([place[0] + 0.2 * x, place[1] + 30.0, place[2] + 0.2 * z]);
                one.set_careful(true);
                one.play(slot, first + 1, 0.02);
                one.advance();
                one.set_still(true);
            }
            20 => {
                if one.is_finished() {
                    phase = 30;
                    one.set_speed([0.0, -3.0, 0.0]);
                    one.play(slot, first + 2, 0.02);
                    one.advance();
                    one.sound(8, Channel::Common);
                    one.set_careful(false);
                }
            }
            30 => {
                if one.is_grounded() {
                    phase = 31;
                    one.play(slot, first + 3, 0.02);
                    one.advance();
                    one.shake(0, 1.0);
                    one.sound(45, Channel::Common);
                }
            }
            31 | 32 => {
                if phase == 31 {
                    phase = 32;
                    one.flare_at(SEEN, one.reach(one, "Ground", [0.0; 3]), Some(1));
                }
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
            _ => {}
        }
    }
}

/// While one may break off a blow, and whether a button was pressed then.
#[derive(Default)]
struct Feint {
    breaks: bool,
    pressed: bool,
}

/// 0x219E20, 0x21A140: a slow blow that one may break off at first.
async fn lunge(one: &impl Actor, heavy: bool) {
    let (slot, seen) = (slot_of(one, 85), "eff/e25/e25322");
    one.face();
    one.play(slot, if heavy { 3 } else { 0 }, 0.02);
    one.says(15);
    let feint = Arc::new(Mutex::new(Feint::default()));
    let asked = feint.clone();
    one.on_choose(Box::new(move |one| {
        // 0x21A7D0: into a dash, a jump or a walk.
        let mut feint = shared(&asked);
        feint.pressed |= one.pressed(JUMP | 0xF) != 0;
        if !feint.pressed || !feint.breaks {
            return None;
        }
        one.feints().map(Next::State)
    }));
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        match phase {
            0 if at >= 8 => {
                phase = 1; // 0x481CF0
                shared(&feint).breaks = true;
            }
            1 if at >= 9 => {
                phase = 2;
                one.flare(seen, "Ground", [0.0; 3], 0);
            }
            2 if at >= 10 => {
                phase = 3;
                one.sound(46, Channel::Common);
                one.look_still_charged(0.0);
            }
            3 if at >= 18 => {
                phase = 4;
                shared(&feint).breaks = false;
            }
            4 if at >= 27 => {
                phase = 5;
                one.says(16);
                one.set_still(true);
                let (speed, brake) = if heavy { (4.0, 0.25) } else { (2.0, 0.15) };
                along(one, 0.0, speed, brake);
            }
            5 if at >= 29 => {
                phase = 6;
                one.sound(22, Channel::Common);
                one.wear_fist("e25322");
            }
            6 => {
                one.step_worn();
                if at >= 33 {
                    phase = 7;
                    one.wear(None);
                }
            }
            7 => phase += i64::from(at >= 43),
            8..18 => {
                phase += 1; // its colour goes back
                let part = (phase - 8) as f64 / 10.0;
                if part < 1.0 {
                    one.look_still_charged(part);
                } else {
                    one.look_plain();
                }
            }
            18.. if one.is_finished() => one.come_to_rest(),
            _ => {}
        }
    }
}

/// How far back a loaded shot throws one, frame by frame.
const RECOILS: [f64; 10] = [2.0, 2.0, 2.0, 0.6, 0.4, 0.2, 0.2, 0.1, 0.04, 0.02];
/// For how long it may be charged, and how steeply it goes down.
const CHARGED: i64 = 64;
const DOWNWARD: [f64; 2] = [33.0, 22.0];

/// 0x216420, 0x216570: charged as long as it is held; up and down turn.
async fn loaded(one: &impl Actor, heavy: bool) {
    let (slot, button) = (slot_of(one, 81), if heavy { HEAVY } else { LIGHT });
    one.face();
    one.play(slot, 0, 0.02);
    one.gain(2.0);
    let (mut phase, mut time) = (0, 0);
    loop {
        frame().await;
        one.advance();
        let at = one.frame();
        if phase == 3 && (26..36).contains(&at) {
            let ([x, _, z], [a, b, c]) = (one.ahead(), one.mover().position);
            let back = RECOILS[(at - 26) as usize];
            one.set_position([a - back * x, b, c - back * z]);
        }
        one.drift();
        if phase == 0 {
            if one.is_finished() {
                phase = 1;
                one.play(slot, 1, 0.02);
                one.sound(3, Channel::Own);
            }
        } else if phase == 1 {
            if !one.holds(button) || time >= CHARGED {
                phase = 2;
                one.play(slot, if heavy { 3 } else { 2 }, 0.02);
            }
            time += 1;
        } else if phase == 2 {
            if one.is_finished() {
                phase = 3;
                one.play(slot, 4, 0.0);
                let (held, golden) = (one.held_from_far(), i64::from(one.is_golden()));
                let more = i64::from(heavy);
                let record = 0x4B0060 + RECORD * (more + 2 * golden);
                let shot = Shot::new("c_loaded", record, AT_FEET).look("e12318");
                let shot = shot.at([0.0, 10.0, 8.0]).level(1 + golden);
                let spin = if heavy { 10.0 } else { 8.0 };
                let shot = shot.with("spin", With::Turns([spin, 0.0, 0.0]));
                let pitch = DOWNWARD[usize::from(heavy)].to_radians();
                let shot = shot.with("pitch", With::Part(pitch));
                let shot = shot.with("power", With::Whole(100 * time / 64));
                let aside = match held & (UP | DOWN) {
                    0 => 0,
                    DOWN => 2,
                    _ => 1,
                };
                let shot = shot.with("heavy", With::Is(heavy));
                let shot = shot.with("aside", With::Whole(aside));
                one.throw(shot.with("burst", With::Record(0x4AC3C0 + RECORD * more)));
                one.sound(40, Channel::Common);
                one.sound(21, Channel::Voice);
            }
        } else if phase == 3 {
            phase += i64::from(at >= 36);
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2302D0, 0x2303C0: shuts the other one in a house for ten seconds.
async fn builds(one: &impl Actor) {
    one.halt();
    one.face();
    one.play(slot_of(one, 151), 0, 0.02);
    one.keep_safe_for(9);
    let mut waits = [4, 10, 35, 38, 44].into_iter().peekable();
    loop {
        frame().await;
        one.advance();
        one.drift();
        if waits.peek().is_some() {
            match waits.next_if(|&first| one.frame() >= first) {
                Some(4) => {
                    one.spend(FOR_SUPERS);
                    one.stop_time("Head");
                    one.sound(33, Channel::Voice);
                }
                Some(10) => {
                    one.set_house(Shot::new("c_house", 0x4B0010, 0).level(0).look("e26388"))
                }
                Some(35) => one.sound(18, Channel::Voice),
                Some(_) => one.sound(0, Channel::Common),
                None => {}
            }
        } else if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// The tail of Cell, and whom it holds (0x207020, 0x208460).
struct Tail<A> {
    slot: i64,
    /// How long it is, how much it bends, how far it is raised, and how much
    /// of a light is left that runs along it.
    long: f64,
    bent: f64,
    raised: f64,
    left: f64,
    missed: bool,
    back: i64,
    grip: Option<Grip<A>>,
}

/// 0x208150: how far up or down the opponent's chest is.
fn chest(one: &impl Actor) -> f64 {
    let (me, it) = (one.mover(), one.opponent().0);
    let ([x, y, z], size) = (me.to(it.position), one.size());
    (y + 13.0 * one.other().size() - 7.0 * size).atan2((length(&[x, z]) + size).max(1e-3))
}

fn shared<T>(state: &Mutex<T>) -> MutexGuard<'_, T> {
    state.lock().unwrap_or_else(PoisonError::into_inner)
}

impl<A: Actor> Tail<A> {
    const FAR: f64 = 11.0;
    const RAISED: f64 = 40.0 * DEGREE;

    fn show(&mut self, one: &A) {
        self.left = (self.left - 1.0 / 30.0).max(0.0);
        one.set_tail([self.long, self.bent, self.raised, self.left]);
    }

    /// 0x207F20
    fn pulls_in(&mut self, one: &A) {
        self.back = if one.frame() >= 12 {
            (self.back + 1).min(30)
        } else {
            0
        };
        self.bent = -20.0 * (TAU * self.back as f64 / 30.0).sin();
        self.long = (self.long - 1.0 / 3.0).max(1.0);
    }

    fn touch(&mut self, me: &A) {
        if self.missed || self.grip.is_some() {
            return;
        }
        let it = me.other();
        if it.health() == 0 || me.was_met() || it.state() == GUARDED {
            self.missed = true;
            return;
        }
        let grip = Grip::new(me.clone());
        me.face();
        me.play(self.slot, 2, 0.02);
        me.advance();
        it.face();
        it.enter(HELD);
        it.follow_of(me, self.slot, 5, 0.02);
        it.advance();
        Self::carry(&grip);
        self.grip = Some(grip);
        self.raised = chest(me);
        me.keep_safe();
        it.keep_safe();
        me.sound(18, Channel::Voice);
    }

    /// 0x208050: a little in front of the tip.
    fn carry(grip: &Grip<A>) {
        let (me, it) = (&grip.me, &grip.it);
        let (tip, ahead) = (me.reach(me, "TailEBone", [0.0; 3]), me.ahead());
        let high = it.mover().position[1];
        it.set_position([tip[0] + 2.0 * ahead[0], high, tip[2] + 2.0 * ahead[2]]);
        grip.keep();
    }

    /// 0x207C50
    fn lets_go(&mut self, grip: &mut Grip<A>) {
        grip.me.play(self.slot, 3, 0.17);
        grip.me.advance();
        self.back = 0;
        grip.held = false;
        grip.let_go(LetGo::new(1.0, 45.0, -0.11));
        grip.it.keep_safe_for(240);
        grip.it.play(458, 0, 0.17);
        grip.it.advance();
    }
}

/// What the tail takes.
#[derive(Clone, Copy, PartialEq)]
enum Takes {
    Super = 1,
    Ki = 2,
    /// It would take a command.
    Move = 3,
}

/// 0x207020, 0x207210, 0x2076B0: a tail that takes hold, and drinks.
///
/// Light takes ki, heavy the super gauge, and both would take a command.
async fn drain<A: Actor>(one: &A, heavy: bool) {
    let takes = match one.used_buttons() & BLOWS {
        BLOWS => Takes::Move,
        HEAVY => Takes::Super,
        _ => Takes::Ki,
    };
    one.face();
    let slot = slot_of(one, 41);
    let raised = chest(one).clamp(-Tail::<A>::RAISED, Tail::<A>::RAISED);
    let tail = Arc::new(Mutex::new(Tail {
        slot,
        long: 1.0,
        bent: 0.0,
        raised,
        left: 0.0,
        missed: false,
        back: 0,
        grip: None,
    }));
    one.play(slot, usize::from(heavy), 0.02);
    one.gain(5.0);
    let touches = tail.clone();
    one.on_touch(Box::new(move |one| shared(&touches).touch(one)));
    let (mut phase, mut time) = (0, 0);
    let grip = loop {
        frame().await;
        let mut tail = shared(&tail);
        if let Some(grip) = tail.grip.take() {
            tail.missed = true; // it takes only one
            break grip;
        }
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 12 {
            phase = 1;
            one.sound(13, Channel::Voice);
        }
        if phase <= 1 {
            tail.bent = (tail.bent - 1.875).max(-30.0);
            tail.long = (tail.long + 0.125).min(3.0);
            time += 1;
            if time >= 16 {
                (time, phase, tail.left) = (0, phase + 1, 1.0);
                one.sound(24, Channel::Own);
            }
        } else if phase == 2 {
            tail.bent = (tail.bent + 15.0).min(0.0);
            tail.long = (tail.long + 8.0 / 9.0).min(Tail::<A>::FAR);
            if tail.missed {
                phase = 10;
                one.play(slot, 3, 0.17);
                one.advance();
            } else {
                time += 1;
                if time >= 9 {
                    (time, phase) = (0, 3);
                }
            }
        } else if phase == 3 {
            time += 1;
            if time >= 15 {
                phase = 10;
                one.play(slot, 3, 0.17);
                one.advance();
            }
        } else {
            tail.pulls_in(one);
            if at >= 42 {
                one.come_to_rest();
            }
        }
        tail.show(one);
    };
    drinks(tail, grip, takes).await;
}

/// 0x2076B0
async fn drinks<A: Actor>(tail: Arc<Mutex<Tail<A>>>, mut grip: Grip<A>, takes: Takes) {
    const KEEPS: i64 = 80;
    const DRAINS: i64 = 40;
    let (me, it) = (grip.me.clone(), grip.it.clone());
    let (mut phase, mut drunk) = (0, 0);
    let (mut shows, mut waits, mut moves) = (0, 0, 1);
    shared(&tail).bent = 0.0;
    loop {
        grip.step();
        if phase == 2 && me.frame() >= 42 {
            me.come_to_rest();
            frame().await;
        }
        {
            let mut tail = shared(&tail);
            if phase == 0 {
                if grip.is_its_over() {
                    phase = 1;
                    it.follow_of(&me, tail.slot, 6, 0.02);
                }
            } else if phase == 1 {
                moves -= 1;
                let more = match takes {
                    Takes::Ki => {
                        let more = it.ki() > 0.0 && drunk < KEEPS;
                        if more {
                            it.pay(1.0, 45);
                            me.add_ki(1.0);
                            drunk += 1;
                        }
                        more
                    }
                    Takes::Super => {
                        waits -= 1;
                        if waits <= 0 {
                            waits = 2;
                            let more = it.super_gauge() > 0 && drunk < DRAINS;
                            if more {
                                it.spend(1);
                                me.gain(1.0);
                                drunk += 1;
                            }
                            more
                        } else {
                            true
                        }
                    }
                    Takes::Move => {
                        drunk += 1;
                        drunk < KEEPS
                    }
                };
                if more {
                    shows -= 1;
                    if shows <= 0 {
                        shows += 60;
                        let mouth = me.reach(&me, "WeaponNull", [0.0; 3]);
                        me.flare_at("eff/e22/e22278", mouth, Some(takes as i64));
                    }
                } else {
                    phase = 2;
                    tail.lets_go(&mut grip);
                }
            }
            if moves <= 0 {
                (moves, tail.left) = (moves + 30, 1.0);
                me.sound(26, Channel::Own);
            }
            if phase == 2 {
                tail.pulls_in(&me);
            } else {
                Tail::carry(&grip);
                tail.raised = chest(&me);
            }
            tail.show(&me);
        }
        frame().await;
    }
}
