//! Moves that strike with the body: kicks, rushes, many blows, and those that
//! only change who does them.
use std::f64::consts::PI;
use std::sync::{
    atomic::{AtomicBool, Ordering::Relaxed},
    Arc,
};

use super::{
    along, goes_on, level, nears, remainder, set_rise, slot_of, Whistle, AIM, BLOWS, DEGREE,
    FOR_SUPERS, LEVELS, STEEPER, STEEPEST,
};
use crate::actor::{Actor, Channel, Glow, Next, Out, Sword};
use crate::buttons::{BACK, HEAVY, LIGHT};
use crate::grip::{Grip, FLOORED, THROWN};
use crate::mover::HOVERING;
use crate::script::frame;
use crate::space::distance;
use crate::states;

const STAND: i64 = 0;
/// Of the moves: 11 degrees up (0x4F8180).
const UP: f64 = 0.1919862;
const VANISHES: &str = "eff/e09/e09249";
/// Reactions out of which a ride takes somebody: 0x20A030.
const RIDDEN: [i64; 3] = [6, 12, 19];

pub fn has(kind: i64) -> bool {
    matches!(
        kind,
        4 | 5 | 6 | 9 | 12 | 20 | 34 | 37 | 43 | 44 | 46 | 47 | 49 | 50 | 84 | 94 | 134
    )
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        4 => rise(one, heavy).await,
        5 => rush(one, heavy).await,
        6 => trade(one).await,
        9 if one.number() == 29 => flurry_of_29(one, heavy).await,
        9 => flurry(one, heavy).await,
        12 => vanish(one).await,
        20 => combination(one, heavy).await,
        34 => afterimage(one).await,
        37 => cuts(one, heavy).await,
        43 => twins_kick(one, heavy).await,
        44 | 94 => crush(one, kind, heavy).await,
        46 => tackle(one, heavy).await,
        47 => stomp(one, heavy).await,
        49 => leap_kick(one, heavy).await,
        50 => flying_kicks(one, heavy).await,
        84 => around(one, heavy).await,
        134 => transform(one).await,
        _ => {}
    }
}

/// 0x1F6DF0, 0x1F6F90: a kick on the way up.
async fn rise(one: &impl Actor, heavy: bool) {
    let (slot, high) = (slot_of(one, 4), one.stance() == HOVERING);
    one.face();
    one.play(slot, if heavy { 3 } else { 0 }, 0.0);
    one.set_ungrabbed(if heavy { 14 } else { 9 });
    one.gain(5.0);
    let (mut phase, mut start) = (0, 0.0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 && at >= 15 {
            phase = 1;
            along(one, 0.0, 1.2, 0.1);
            set_rise(one, if heavy { 3.0 } else { 2.0 });
            one.set_pull([0.0, -0.15, 0.0]);
            one.sound(22, Channel::Voice);
            one.sound(14, Channel::Common);
            one.set_careful(true);
            one.set_still(true);
            start = one.mover().position[1];
        } else if phase == 1 && one.speed()[1] <= 0.5 {
            phase = 2;
            one.play(slot, if heavy { 4 } else { 1 }, 0.02);
            one.set_still(true);
            one.set_pull([0.0, -0.105, 0.0]);
        } else if phase == 2 && (one.is_grounded() || high && one.mover().position[1] <= start) {
            phase = 3;
            if one.is_grounded() {
                one.sound(12, Channel::Common);
            }
            one.halt();
            one.play(slot, 6, 0.0);
            one.advance();
        } else if phase == 3 && at >= 7 {
            one.come_to_rest();
        }
    }
}

/// 0x1F7430, 0x1F75E0: ahead, and then light or heavy goes on.
async fn rush(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 5);
    one.set_speed(one.ahead()); // before it turns
    one.face();
    one.play(slot, 0, 0.02);
    one.set_careful(true);
    one.expect(&[&[LIGHT], &[HEAVY]], &[]);
    one.gain(5.0);
    let mut phase = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 0 {
            if over {
                phase = 1;
                one.play(slot, 1, 0.02);
                along(one, -UP, 2.5, 0.13);
                one.sound(24, Channel::Voice);
            }
        } else if phase == 1 {
            if at >= 35 {
                phase = 2;
                one.sound(14, Channel::Common);
                one.forget_presses();
            }
        } else if phase == 2 {
            if at >= 45 {
                phase = 3;
                set_rise(one, one.speed()[1].max(0.0));
                let [x, _, z] = one.drag();
                one.set_drag([x, 0.0, z]);
                one.set_pull([0.0, -0.1, 0.0]);
            }
        } else if phase == 3 && at >= 47 && (one.count(0) != 0 || one.is_computer() && !heavy) {
            dive(one, slot).await; // 0x1F78BC
        } else if phase == 3 && at >= 47 && (one.count(1) != 0 || one.is_computer()) {
            hop(one, slot).await;
        } else if phase == 3 {
            if at >= 55 {
                phase = 4;
            }
        } else if phase == 4 && at >= 55 && one.is_grounded() {
            phase = 5;
            touch_down(one, slot);
        } else if phase == 4 && at >= 57 {
            phase = 5;
            one.halt();
            one.play(slot, 4, 0.02);
            one.advance();
        } else if over || phase == 5 && at >= 7 {
            one.come_to_rest();
        }
    }
}

fn touch_down(one: &impl Actor, slot: i64) {
    one.sound(12, Channel::Common);
    one.play(slot, 4, 0.02);
    one.advance();
}

/// 0x1F7AD0: straight at the opponent.
async fn dive(one: &impl Actor, slot: i64) {
    frame().await;
    one.halt();
    one.face();
    one.play(slot, 2, 0.0);
    let mut phase = 1;
    loop {
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 1 {
            if at >= 11 {
                phase = 2;
                let (pitch, yaw) = one.aim();
                let pitch = pitch.clamp(-(30.0_f64.to_radians()), 45.0_f64.to_radians());
                let before = one.angle();
                one.set_angle(yaw);
                along(one, pitch, 3.0, 0.1);
                one.set_angle(before);
                one.set_tumble(pitch);
                one.sound(22, Channel::Voice);
                one.sound(14, Channel::Common);
            }
        } else if phase == 2 {
            if at >= 34 {
                phase = 3;
                one.set_pull([0.0, -0.1, 0.0]);
            }
        } else if phase == 3 {
            if level(one, 5.0_f64.to_radians()) <= 0.0 {
                phase = 4; // upright again
            }
        } else if phase == 4 && at >= 46 && one.is_grounded() {
            phase = 5;
            touch_down(one, slot);
        } else if over || phase == 5 && at >= 7 {
            one.come_to_rest();
        }
        frame().await;
    }
}

/// 0x1F7F80: up a little, and down on the opponent.
async fn hop(one: &impl Actor, slot: i64) {
    let ends = if one.is_beta() { 37 } else { 38 };
    frame().await;
    one.halt();
    one.play(slot, 3, 0.0);
    let mut phase = 1;
    loop {
        if phase == 2 && one.frame() >= 14 {
            phase = 3;
            one.sound(14, Channel::Common);
        }
        one.advance();
        one.drift();
        let (at, over) = (one.frame(), one.is_finished());
        if phase == 1 {
            if at >= 4 {
                phase = 2;
                along(one, 0.0, 1.0, 0.03);
                set_rise(one, 0.65);
                one.set_pull([0.0, -0.05, 0.0]);
                one.sound(30, Channel::Voice);
            }
        } else if phase == 4 {
            if at >= 7 {
                one.come_to_rest();
            }
        } else if at >= 36 && one.is_grounded() {
            phase = 4;
            touch_down(one, slot);
        } else if at >= ends {
            phase = 4;
            one.halt();
            one.play(slot, 4, 0.02);
            one.advance();
        } else if over {
            one.come_to_rest();
        }
        frame().await;
    }
}

/// 0x1F8440, 0x1F85D0: health for the super gauge.
async fn trade(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 6), 0, 0.02);
    one.set_glow(Some(Glow {
        effect: "eff/e01/e01243",
        bone: "Ground",
        out: Out::Far(0.0),
        group: 0,
    }));
    let mut done = false;
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if !done && at >= 25 {
            done = true;
            let price = (one.health() - 1).min(40);
            one.give_health(price);
            one.gain(((2 * price).max(20) * 8 / 10) as f64);
            one.sound(26, Channel::Voice);
            one.sound(0, Channel::Own);
        } else if done && at >= 75 {
            one.come_to_rest();
        }
    }
}

/// 0x221C80, 0x221CA0: a Super Saiyan until the round is over.
async fn transform(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 134), 0, 0.02);
    one.keep_safe_for(15);
    let mut frames = 0;
    loop {
        frame().await;
        one.advance();
        one.drift();
        frames += 1;
        if frames == 2 {
            one.stop_time("Head");
            one.spend(FOR_SUPERS);
            let cry = match one.number() {
                1 => 17,
                2 => 23,
                5 => 22,
                _ => 31,
            };
            one.sound(cry, Channel::Voice);
        } else if frames == 15 {
            one.turn_golden();
            one.sound(63, Channel::Common);
        } else if frames > 15 && one.frame() >= 50 {
            one.come_to_rest();
        }
    }
}

/// 0x1F9930, 0x1F9AA0: blows that only go on when one hit.
async fn flurry(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 9), if heavy { 2 } else { 0 }, 0.02);
    one.gain(5.0);
    // Until when the first blow has to hit, and what one shouts when
    // (0x47DD10).
    let (until, says): (i64, &[(i64, usize)]) = if heavy {
        (60, &[(14, 6), (30, 6), (48, 6), (67, 7), (128, 8)])
    } else {
        (
            58,
            &[
                (12, 6),
                (28, 6),
                (46, 6),
                (67, 6),
                (74, 6),
                (81, 6),
                (98, 8),
            ],
        )
    };
    let (mut says, mut whistle, mut checked) = (says.iter().peekable(), None, false);
    loop {
        frame().await;
        one.advance();
        one.turn(AIM);
        one.drift();
        let at = one.frame();
        let whistle = whistle.get_or_insert_with(|| Whistle::new(one));
        if !checked && at >= until {
            if !one.has_landed() {
                one.come_to_rest_in(STAND);
                continue;
            }
            checked = true;
        }
        if let Some(&(_, which)) = says.next_if(|&&(first, _)| at >= first) {
            one.says(which);
        }
        if one.is_finished() {
            one.come_to_rest();
        } else {
            whistle.step(one);
        }
    }
}

/// 0x231F80, 0x2320E0
async fn flurry_of_29(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 9), if heavy { 2 } else { 0 }, 0.02);
    one.set_still(true);
    one.gain(5.0);
    let (mut whistle, mut silent) = (None, true);
    loop {
        frame().await;
        one.advance();
        one.turn(AIM);
        one.drift();
        let whistle = whistle.get_or_insert_with(|| {
            one.set_still(false);
            Whistle::new(one)
        });
        if silent && one.frame() >= if heavy { 120 } else { 90 } {
            silent = false;
            one.says(6);
        }
        if one.is_finished() {
            one.come_to_rest();
        } else {
            whistle.step(one);
        }
    }
}

/// 0x1FAE50, 0x1FB050: to one of four places around the opponent.
async fn vanish(one: &impl Actor) {
    // How high and how far out, seen from the opponent, by which command
    // (0x47DF00).
    const AROUND: [(f64, f64); 4] = [(30.0, 15.0), (-25.0, 15.0), (0.0, -15.0), (0.0, 15.0)];
    one.play(slot_of(one, 12), 0, 0.02);
    one.set_careful(true);
    if one.number() == 9 {
        one.gain(1.0);
    }
    let (up, out) = AROUND[one.which_command() & 3];
    let (mut phase, mut frames) = (0, 0);
    loop {
        frame().await;
        one.advance();
        one.drift();
        frames += 1;
        if phase == 0 && frames >= 10 {
            phase = 1;
            one.flash(VANISHES);
            one.says(9);
        } else if phase == 1 && frames >= 15 {
            (phase, frames) = (2, 0);
            let (me, (other, _)) = (one.mover(), one.opponent());
            let yaw = (me.last[0] - other.last[0]).atan2(me.last[2] - other.last[2]);
            let [x, y, z] = other.position;
            one.set_position([x + out * yaw.sin(), y + up, z + out * yaw.cos()]);
            one.settle();
            one.flash(VANISHES);
            one.sound(0, Channel::Own);
        } else if phase == 2 && frames >= 15 {
            one.set_careful(false);
            one.come_to_rest();
        }
    }
}

/// 0x2006E0, 0x200810: a kick, and if it hits many more.
async fn combination(one: &impl Actor, heavy: bool) {
    let (slot, mut index) = (slot_of(one, 20), if heavy { 5 } else { 0 });
    one.face();
    one.play(slot, index, 0.02);
    one.set_careful(true);
    one.gain(9.0);
    let (mut phase, mut again) = (0, if heavy { 4 } else { 2 });
    let mut whistle = None;
    let part = |which| {
        one.play(slot, which, 0.02);
        one.advance();
    };
    loop {
        frame().await;
        one.advance();
        one.turn(DEGREE);
        one.drift();
        let over = one.is_finished();
        let whistle = whistle.get_or_insert_with(|| Whistle::new(one));
        if phase != 1 {
            whistle.step(one);
        }
        match phase {
            0 => {
                if one.frame() >= 38 {
                    phase = 1;
                    if one.has_landed() {
                        (phase, index) = (10, index + 1);
                        part(index);
                        along(one, 0.0, 0.7125, 0.0);
                        one.set_still(true);
                        if heavy {
                            one.sound(15, Channel::Voice);
                        }
                        *whistle = Whistle::new(one);
                    }
                }
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
            10 if over => {
                (phase, index) = (11, index + 1);
                part(index);
                one.set_still(true);
                *whistle = Whistle::new(one);
            }
            11 if over => {
                again -= 1;
                if again > 0 {
                    part(index);
                    one.set_still(true);
                } else {
                    (phase, index) = (30, index + 1);
                    one.halt();
                    part(index);
                    one.sound(13, Channel::Voice);
                }
                *whistle = Whistle::new(one);
            }
            10 | 11 => {}
            _ => {
                if over {
                    one.come_to_rest();
                }
            }
        }
    }
}

/// 0x208DA0, 0x208F60
async fn twins_kick(one: &impl Actor, heavy: bool) {
    one.face();
    one.play(slot_of(one, 43), usize::from(heavy), 0.02);
    one.gain(5.0);
    let (mut whistle, mut silent) = (None, true);
    loop {
        frame().await;
        one.advance();
        one.turn(AIM);
        one.drift();
        let whistle = whistle.get_or_insert_with(|| {
            one.says(9);
            Whistle::new(one)
        });
        if silent && one.frame() >= 41 {
            silent = false;
            one.says(10);
        }
        if one.is_finished() {
            one.come_to_rest();
        } else {
            whistle.step(one);
        }
    }
}

/// 0x203470, 0x203590: nobody pushes one away, and any way out of it.
async fn afterimage(one: &impl Actor) {
    one.face();
    one.play(slot_of(one, 34), 0, 0.02);
    one.sound(7, Channel::Common);
    one.sound(22, Channel::Voice);
    one.gain(1.0);
    one.reset_commands();
    let ready = Arc::new(AtomicBool::new(false));
    let asked = ready.clone();
    one.on_choose(Box::new(move |one| {
        // 0x203720
        let leaves = asked.load(Relaxed).then(|| states::leaves_image(one));
        leaves.flatten().map(Next::State)
    }));
    loop {
        frame().await;
        one.set_unpushed();
        one.advance();
        one.drift();
        let is_ready = ready.load(Relaxed);
        if !is_ready && one.frame() >= 29 {
            ready.store(true, Relaxed);
            one.set_open();
        } else if is_ready && one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2042A0, 0x204460: three cuts, and with heavy two more.
async fn cuts(one: &impl Actor, heavy: bool) {
    let (slot, own) = (slot_of(one, 37), one.number() == 12);
    one.face();
    let other = one.has_other_sword(); // 0x38AB60
    one.play(slot, usize::from(other), 0.02);
    one.sword(Sword::Drawn, 0);
    one.sword(Sword::Glows, 0);
    one.gain(5.0);
    one.sound(if own { 25 } else { 18 }, Channel::Voice);
    let mut whooshes: &[i64] = &[8, 18, 29];
    let whoosh = |whooshes: &mut &[i64]| {
        if let Some((&first, rest)) = whooshes.split_first() {
            if one.frame() >= first {
                *whooshes = rest;
                if own {
                    one.sound(1, Channel::Own);
                } else {
                    one.sound(22, Channel::Common);
                }
            }
        }
    };
    let (mut ends, mut shouts) = (false, own);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !ends {
            one.sword(Sword::Glows, 6);
            whoosh(&mut whooshes);
            if one.is_finished() {
                (ends, whooshes) = (true, &[8, 28]);
                let last = if other { 6 } else { 4 };
                one.play(slot, if heavy { last } else { 3 }, 0.02);
                one.advance();
            }
            continue;
        }
        one.sword(Sword::Fades, if heavy { 30 } else { 6 });
        if heavy {
            if shouts && one.frame() >= 28 {
                shouts = false;
                one.sound(19, Channel::Voice);
            }
            whoosh(&mut whooshes);
        }
        one.sword(Sword::Sheathed, if heavy { 57 } else { 23 });
        if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2091A0, 0x2094B0: flies at the opponent and takes it down.
async fn crush<A: Actor>(one: &A, kind: i64, heavy: bool) {
    let (slot, speed) = (slot_of(one, kind), if heavy { 2.5 } else { 2.0 });
    one.face();
    one.play(slot, if heavy { 4 } else { 0 }, 0.02);
    one.set_careful(true);
    if kind == 94 {
        one.says(11); // 0x238CA0, 0x209420
        one.gain(3.0);
    } else {
        one.shouts(0, None);
    }
    let taken = Arc::new(AtomicBool::new(false));
    let takes = taken.clone();
    one.on_catch(
        &RIDDEN,
        Box::new(move |one| {
            // 0x20A070
            one.forget_hand();
            let grip = Grip {
                slot,
                spins: true,
                ..Grip::new(one.clone())
            };
            one.set_tumble(0.0);
            grip.begin(11, 8, 9.0, 0.02, true);
            one.advance();
            grip.careful(true);
            one.sound(42, Channel::Common);
            takes.store(true, Relaxed);
        }),
    );
    let (mut phase, mut pitch) = (0, 0.0);
    loop {
        frame().await; // 0x2094B0
        if taken.load(Relaxed) {
            break;
        }
        if phase == 2 {
            let goal = one.above();
            pitch = nears(pitch, goal, STEEPER);
            along(one, pitch, speed, 0.0);
            one.set_tumble(nears(one.tumble(), goal, STEEPER));
        } else if phase == 10 && level(one, LEVELS) <= 0.0 {
            phase = 11;
        }
        one.advance();
        if phase != 0 {
            one.turn(AIM);
        }
        one.drift();
        if phase == 0 && one.frame() >= 9 {
            phase = 1;
        } else if phase == 1 && one.is_finished() {
            phase = 2;
            one.face();
            pitch = one.above().clamp(-STEEPEST, STEEPEST);
            along(one, pitch, speed, 0.0);
            one.play(slot, if heavy { 5 } else { 1 }, 0.02);
            one.sound(53, Channel::Common);
        } else if phase == 2 && one.frame() >= 25 {
            phase = 10;
            let now = one.speed();
            along(one, one.tumble(), speed, speed / 10.0);
            one.set_speed(now);
        } else if phase >= 10 && one.is_finished() {
            one.come_to_rest();
        }
    }
    let grip = Grip {
        slot,
        spins: true,
        ..Grip::taken(one.clone())
    };
    crushes(grip, kind).await;
}

/// 0x209A30
async fn crushes<A: Actor>(mut grip: Grip<A>, kind: i64) {
    let mut phase = 0;
    loop {
        grip.step();
        let (me, it) = (&grip.me, &grip.it);
        if phase == 0 && grip.frame() >= 15 {
            phase = 1;
            if kind == 94 {
                me.says(12);
            } else {
                me.shouts(1, None);
            }
        } else if phase == 1 && grip.frame() >= 70 {
            phase = 2;
            me.set_speed([0.0, -5.0, 0.0]);
            it.set_speed([0.0, -5.0, 0.0]);
            grip.careful(false);
        } else if phase == 2 && (me.is_grounded() || it.is_grounded()) {
            phase = 3;
            me.set_speed([0.0, -0.1, 0.0]);
            grip.mine(13, 0.0);
            it.set_speed([0.0, 1.5, 0.0]);
            it.set_pull([0.0, -0.15, 0.0]);
            it.set_careful(false);
            it.set_rising(false);
            it.enter_hit(THROWN, Some(FLOORED), 0.0);
            grip.its(10, 0.0);
            if let Some(blow) = me.motion_hits().first() {
                grip.hurt_by(blow);
            }
            me.effect(2, "Ground", 1.0, 0);
            me.shake(0, 1.0);
            me.sound(9, Channel::Common);
            grip.held = false;
        } else if phase == 3 && grip.is_over() {
            me.come_to_rest();
        }
        frame().await;
    }
}

/// Dust behind a dash: every time a little later, and less of it.
struct Dust {
    waits: i64,
    every: i64,
    size: f64,
    /// How much less each time.
    less: f64,
}

impl Dust {
    /// The size of the next one, when it is time for one.
    fn step(&mut self) -> Option<f64> {
        self.waits -= 1;
        if self.waits > 0 {
            return None;
        }
        (self.waits, self.every) = (self.every, self.every + 1);
        self.size -= self.less;
        Some(self.size)
    }
}

/// 0x20AAE0, 0x20AC50: with the shoulder, and dust behind.
async fn tackle(one: &impl Actor, heavy: bool) {
    let slot = slot_of(one, 46);
    one.face();
    one.play(slot, if heavy { 3 } else { 0 }, 0.02);
    one.set_careful(true);
    one.set_still(true);
    one.gain(8.0);
    one.shouts(0, None);
    let (far, mut time, leaves) = if heavy { (45.0, 12, 28) } else { (30.0, 8, 20) };
    let mut phase = 0;
    let mut dust = Dust {
        waits: 0,
        every: 3,
        size: 1.5,
        less: 0.2,
    };
    let blows = |dust: &mut Dust| {
        if let Some(size) = dust.step() {
            one.effect(25, "Ground", size + 0.4 * one.random(), 1);
        }
    };
    loop {
        frame().await;
        one.advance();
        one.follow_motion(0.2, one.angle());
        one.drift();
        let over = one.is_finished();
        if phase == 0 {
            if one.frame() >= leaves {
                phase = 1;
                let way = one.toward_opponent(Some(PI / 4.0));
                let speed = way.map(|part| part * far / f64::from(time));
                one.set_speed(speed);
                one.set_drag(speed.map(|part| -part / f64::from(2 * time)));
                one.sound(53, Channel::Common);
            }
        } else if phase == 1 {
            time -= 1;
            if over {
                phase = 10;
                one.play(slot, 1, 0.02);
                one.advance();
            }
        } else if phase == 10 {
            blows(&mut dust);
            time -= 1;
            if time <= 0 {
                phase = 30;
                one.set_speed([0.0; 3]);
                one.play(slot, 2, 0.02);
                one.advance();
            }
        } else {
            if phase == 30 {
                blows(&mut dust);
                phase += i64::from(one.frame() >= 17);
            }
            if over {
                one.come_to_rest();
            }
        }
    }
}

/// 0x20B8B0, 0x20B9C0: straight down out of the air.
async fn stomp(one: &impl Actor, heavy: bool) {
    let (slot, mut down) = (slot_of(one, 47), false);
    one.play(slot, 0, 0.02);
    one.gain(12.0);
    one.sound(17, Channel::Voice);
    while !one.is_finished() {
        frame().await;
        one.advance();
        one.drift();
    }
    one.set_speed([0.0, -1.5, 0.0]);
    one.set_pull([0.0, -0.147, 0.0]);
    one.play(slot, 1, 0.02);
    one.advance();
    one.sound(44, Channel::Common);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if !down {
            if one.is_grounded() {
                down = true;
                one.set_speed([0.0; 3]);
                one.play(slot, 2, 0.02);
                one.advance();
                one.shake(1, 1.0); // 0x2F03F0
                one.sound(45, Channel::Common);
            }
        } else if one.is_finished() || !heavy && one.frame() >= 55 {
            one.come_to_rest();
        }
    }
}

/// 0x20E7C0, 0x20EB30: a kick on the way up that may go on twice.
async fn leap_kick(one: &impl Actor, heavy: bool) {
    const FALLS_ON: f64 = -0.11;
    const GOES_ON: i64 = 3;
    /// How fast, the brake, how fast up, the pull.
    type Leap = (f64, f64, f64, f64);
    const LEAPS: [Leap; 2] = [(1.3, -0.05, 1.9, -0.15), (1.8, -0.05, 2.2, -0.15)];
    const SPRINGS: [Leap; 2] = [(1.5, -0.03, 2.0, -0.11), (-1.0, 0.03, 2.0, -0.11)];
    let slot = slot_of(one, 49);
    one.face();
    one.play(slot, if heavy { 4 } else { 0 }, 0.02);
    one.set_careful(true);
    one.gain(5.0);
    let (mut ends, mut phase, mut waits) = (if heavy { 7 } else { 3 }, 0, 0);
    let (mut back, mut delay) = (false, 0);
    let goes = |(speed, brake, up, pull): Leap| {
        let [x, _, z] = one.ahead();
        one.set_speed([speed * x, up, speed * z]);
        one.set_drag([brake * x, 0.0, brake * z]);
        one.set_pull([0.0, pull, 0.0]);
    };
    let lands = |index| {
        one.set_tumble(0.0);
        one.sound(12, Channel::Common);
        one.play(slot, index, 0.0);
        one.advance();
        100
    };
    // 0x20FC60: light or heavy now goes on.
    let struck = Arc::new(AtomicBool::new(false));
    let strikes = struck.clone();
    one.on_touch(Box::new(move |one| {
        strikes.store(true, Relaxed);
        one.expect(&[&[BLOWS]], &[]);
    }));
    loop {
        frame().await;
        if struck.swap(false, Relaxed) {
            waits = GOES_ON;
        }
        let at = one.frame();
        if phase == 0 {
            one.advance();
            one.turn(AIM);
            one.drift();
            if one.frame() > 0 {
                phase = 1;
                goes(LEAPS[usize::from(heavy)]);
                one.shouts(0, None);
                one.sound(11, Channel::Common);
            }
        } else if phase <= 3 {
            if phase == 1 && at >= 17 {
                phase = 2;
                one.sound(14, Channel::Common);
            }
            if phase == 2 && at >= 22 {
                phase = 3;
            }
            if waits > 0 {
                if one.expects() && goes_on(one) {
                    phase = 10;
                    back = if one.is_computer() {
                        one.random() < 0.5 // 0x20F67C
                    } else {
                        one.holds(BACK)
                    };
                    delay = 10;
                    one.play(slot, if back { 11 } else { 8 }, 0.0);
                    one.advance();
                    continue;
                }
                waits -= 1;
            }
            one.advance();
            one.turn(AIM);
            one.drift();
            if one.speed()[1] <= 0.0 && one.is_grounded() {
                phase = lands(ends);
            } else if one.is_finished() {
                phase = 30;
                one.set_pull([0.0, FALLS_ON, 0.0]);
                one.play(slot, 22, 0.17);
            }
        } else if phase == 10 {
            one.advance();
            if one.is_finished() {
                (phase, waits) = (11, 10);
                one.play(slot, if back { 12 } else { 9 }, 0.0);
                goes(SPRINGS[usize::from(back)]);
                one.sound(11, Channel::Common);
            }
        } else if phase == 11 {
            let mut button = 0;
            if waits > 0 {
                waits -= 1;
            } else if one.is_computer() {
                delay -= 1; // 0x20F840
                button = if delay <= 0 { LIGHT } else { 0 };
            } else {
                button = one.pressed(BLOWS);
            }
            if button != 0 {
                phase = 20;
                let (pitch, yaw) = one.aim();
                one.set_angle(yaw);
                one.set_tumble(pitch);
                along(one, pitch, 3.0, 0.0);
                one.set_pull([0.0; 3]);
                let light = button & LIGHT != 0;
                ends = if light { 17 } else { 21 };
                one.play(slot, if light { 14 } else { 18 }, 0.0);
                continue;
            }
            one.advance();
            one.drift();
            if one.is_grounded() {
                phase = lands(10);
            }
        } else if phase == 20 {
            one.advance();
            if one.frame() >= 13 {
                phase = 21;
                one.shouts(1, None);
                one.sound(14, Channel::Common);
            }
        } else if phase == 21 {
            one.advance();
            one.turn(AIM);
            one.drift();
            if one.is_grounded() {
                phase = lands(ends);
            } else if one.frame() >= 23 {
                phase = 22;
                one.set_speed([0.0, one.speed()[1].min(0.0), 0.0]);
                one.set_pull([0.0, FALLS_ON, 0.0]);
            }
        } else if phase <= 30 {
            if phase == 22 {
                level(one, 5.0_f64.to_radians());
                if one.tumble() == 0.0 {
                    phase = 23;
                }
            }
            one.advance();
            one.drift();
            if phase != 30 && one.is_finished() {
                phase = 30;
                one.play(slot, 22, 0.17);
            }
            if one.is_grounded() {
                phase = lands(ends);
            }
        } else {
            one.advance();
            if one.is_finished() {
                one.come_to_rest();
            }
        }
    }
}

/// 0x218F10, 0x219160: in an arc to the side, and a blow on the way.
async fn around(one: &impl Actor, heavy: bool) {
    let (slot, which) = (slot_of(one, 84), one.which_command());
    // To which side (0x481B70): that and the fighter turn in a frame.
    let side = if which == 0 { 1.0 } else { -1.0 };
    let (aside, bends, turns) = (1.396263 * side, -0.0907571 * side, -0.1256637 * side);
    let (mut speed, mut left) = (2.0_f64, 25);
    one.face();
    one.play(slot, 3 * which, 0.02);
    one.set_still(true);
    let mut way = remainder(one.angle() + aside);
    let (mut phase, mut ready) = (0, false);
    let mut dust = Dust {
        waits: 0,
        every: 2,
        size: 0.7,
        less: 0.1,
    };
    let mut whistle = None;
    one.says(13);
    let goes = |speed: f64, way: f64| one.set_speed([speed * way.sin(), 0.0, speed * way.cos()]);
    loop {
        frame().await;
        let button = if !ready {
            0
        } else if !one.is_computer() {
            one.pressed(BLOWS)
        } else if left > 5 {
            0 // 0x219198
        } else if heavy {
            HEAVY
        } else {
            LIGHT
        };
        if button != 0 {
            ready = false; // 0x2191D4, 0x2192B4
            let heavy = button & HEAVY != 0;
            phase = if heavy { 20 } else { 10 };
            one.halt();
            one.face();
            one.play(slot, if heavy { 7 } else { 6 }, 0.0);
            one.advance();
            one.drift();
            whistle = Some(Whistle::of(one, 22));
            one.says(14);
            one.gain(4.0);
            continue;
        }
        if phase == 0 {
            one.advance();
            if one.frame() >= 5 {
                phase = 1;
                one.sound(0, Channel::Own);
            }
        } else if phase <= 2 {
            way = remainder(way + bends); // 0x2198B0
            goes(speed, way);
            one.set_angle(remainder(one.angle() + turns));
            if let Some(size) = dust.step() {
                one.effect(29, "Ground", size + 0.2 * one.random(), 0); // 0x219B20
            }
            left -= 1;
            one.advance();
            one.drift();
            if phase == 1 {
                if one.has_changed() {
                    (phase, ready) = (2, true);
                }
                continue;
            }
            let stops = one.number() == 28 && one.guards();
            if stops {
                ready = false;
            }
            if stops || left <= 0 {
                (phase, left) = (3, 10);
                one.play(slot, if which != 0 { 5 } else { 2 }, 0.0);
                one.set_still(true);
            }
        } else if phase == 3 {
            speed = (speed - 0.2).max(0.0);
            goes(speed, way);
            left -= 1;
            one.advance();
            one.drift();
            if left <= 0 {
                one.come_to_rest();
            }
        } else {
            one.advance();
            one.drift();
            if let Some(whistle) = &mut whistle {
                whistle.step(one);
            }
            if one.is_finished() || phase == 20 && one.frame() >= 51 {
                one.come_to_rest();
            }
        }
    }
}

/// How one goes on from kick to kick: faster or slower in each frame.
struct Kick {
    speed: f64,
    brake: f64,
}

impl Kick {
    fn goes(&mut self, one: &impl Actor, angle: f64) {
        along(one, angle, self.speed, -self.brake);
        self.speed += self.brake;
    }
}

/// 0x230C10, 0x230DC0: up to three kicks out of the air, each when one
/// presses on.
async fn flying_kicks(one: &impl Actor, heavy: bool) {
    // 0x4F8470 to 0x4F84A8: for how long one goes there at most and at least,
    // how near is enough, then each kick.
    const NEAR: f64 = 25.0;
    const KICKS_ON: f64 = 1.5;
    const KICK_FALLS: f64 = -0.05;
    let (speed, most, least) = if heavy { (1.8, 15, 9) } else { (1.6, 10, 7) };
    let slot = slot_of(one, 50);
    one.face();
    one.play(slot, 0, 0.02);
    one.set_careful(true);
    one.set_still(true);
    one.gain(4.0);
    let mut kick = Kick {
        speed,
        brake: -0.05,
    };
    let (mut phase, mut time, mut pitch) = (0, 0, 0.0);
    let mut whistle = Whistle::new(one);
    let kicks = |index, moves| {
        one.play(slot, index, 0.02);
        one.set_still(true);
        if moves {
            one.advance();
        }
        Whistle::new(one)
    };
    // Until it is over, or the floor is there (0x23127C).
    let falls = |phase: i64| {
        if one.is_finished() {
            one.come_to_rest();
        } else if one.is_grounded() {
            one.set_tumble(0.0);
            one.sound(12, Channel::Common);
            one.play(slot, 4, 0.02);
            one.advance();
            return 100;
        }
        phase
    };
    loop {
        frame().await;
        let at = one.frame();
        match phase {
            0 | 1 => {
                if phase == 0 {
                    phase = 1;
                    one.face();
                    pitch = one.above().clamp(-STEEPEST, STEEPEST);
                    one.set_tumble(pitch);
                }
                let goal = one.above();
                pitch = nears(pitch, goal, STEEPER);
                along(one, pitch, kick.speed, 0.0);
                one.set_tumble(nears(one.tumble(), goal, STEEPER));
                one.advance();
                one.turn(AIM);
                one.drift();
                time += 1;
                let apart = distance(one.mover().position, one.opponent().0.position);
                if time >= least && apart <= NEAR {
                    time = most;
                }
                if time >= most {
                    (phase, kick.speed) = (10, KICKS_ON);
                    whistle = kicks(1, false);
                    one.shouts(0, None);
                }
            }
            10 => {
                whistle.step(one);
                one.turn(AIM);
                one.advance();
                if one.frame() < 35 {
                    kick.goes(one, remainder(one.tumble() - 35.0_f64.to_radians()));
                } else {
                    phase = 11;
                    one.expect(&[&[BLOWS]], &[]);
                    kick.goes(one, one.tumble());
                }
                one.drift();
            }
            11 | 20 | 21 => {
                if phase == 20 {
                    kick.goes(one, one.tumble());
                    if at >= 11 {
                        phase = 21;
                        one.expect(&[&[BLOWS]], &[]);
                    }
                }
                if phase != 11 {
                    whistle.step(one);
                }
                one.turn(AIM);
                if phase != 20 && at >= if phase == 11 { 49 } else { 22 } {
                    if goes_on(one) {
                        if phase == 11 {
                            (phase, kick.speed) = (20, KICKS_ON);
                            along(one, one.tumble(), kick.speed, -kick.brake);
                            whistle = kicks(2, true);
                            one.drift();
                            one.shouts(0, None);
                        } else {
                            phase = 30;
                            whistle = kicks(3, true);
                            one.set_speed([0.0; 3]);
                        }
                        continue;
                    }
                    phase += 1;
                    one.set_pull([0.0, KICK_FALLS, 0.0]);
                }
                one.advance();
                one.drift();
            }
            12 | 22 => {
                one.turn(AIM);
                level(one, LEVELS);
                one.advance();
                one.drift();
                phase = falls(phase);
            }
            30 => {
                pitch = nears(pitch, 0.0, STEEPER);
                kick.goes(one, pitch);
                one.set_tumble(nears(one.tumble(), 0.0, STEEPER));
                one.advance();
                if one.frame() >= 9 {
                    phase = 31;
                    along(one, one.tumble(), KICKS_ON, 1.0);
                    set_rise(one, one.speed()[1] + 1.5);
                    one.set_pull([0.0, -0.1, 0.0]);
                    one.shouts(1, None);
                }
                one.turn(AIM);
                one.drift();
            }
            31 => {
                whistle.step(one);
                if at >= 20 {
                    level(one, LEVELS);
                }
                one.turn(AIM);
                one.advance();
                one.drift();
                phase = falls(phase);
            }
            _ => {
                one.advance();
                one.turn(AIM);
                one.drift();
                if one.is_finished() {
                    one.come_to_rest();
                }
            }
        }
    }
}
