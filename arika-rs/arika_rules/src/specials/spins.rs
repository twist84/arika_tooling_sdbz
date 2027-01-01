//! Moves in which a fighter turns round and round: with a sword, a staff, or
//! all of the body; and the whip.
use std::f64::consts::{FRAC_PI_3, FRAC_PI_4, PI};

use super::{
    along, begins_super, remainder, set_rise, slot_of, AT_FEET, BLOWS, DEGREE, FOR_SUPERS, RECORD,
};
use crate::actor::{Actor, Channel, Glow, Out, Shot, Sword};
use crate::buttons::{AHEAD, BACK, DOWN, HEAVY, LIGHT, UP};
use crate::mover::{AIR, HOVERING};
use crate::script::frame;

pub fn has(kind: i64) -> bool {
    matches!(kind, 38 | 136 | 139 | 153)
}

pub async fn play<A: Actor>(one: &A, kind: i64, heavy: bool) {
    match kind {
        38 => rolls(one, heavy).await,
        136 => whip(one, heavy).await,
        139 => wheel(one).await,
        153 => whirl(one).await,
        _ => {}
    }
}

/// What the directions add to the way to the opponent (0x4FCCE4).
fn leads(held: u32) -> Option<f64> {
    const AHEAD_UP: u32 = AHEAD | UP;
    const BACK_UP: u32 = BACK | UP;
    const BACK_DOWN: u32 = BACK | DOWN;
    const AHEAD_DOWN: u32 = AHEAD | DOWN;
    let eighths = match held & 15 {
        AHEAD => 0.0,
        AHEAD_UP => 1.0,
        UP => 2.0,
        BACK_UP => 3.0,
        BACK => 4.0,
        BACK_DOWN => 5.0,
        DOWN => 6.0,
        AHEAD_DOWN => 7.0,
        _ => return None,
    };
    Some(FRAC_PI_4 * eighths)
}

/// 0x237930: the held direction leads him; without one he slows down.
fn steer(one: &impl Actor) {
    /// How fast he goes, and how far that turns in a frame.
    const SPEED: f64 = 1.5;
    const TURNS: f64 = 4.0 * DEGREE;
    let held = if one.is_computer() {
        AHEAD
    } else {
        one.held_from_far()
    };
    let Some(more) = leads(held) else {
        return;
    };
    let (mut goal, [x, y, z]) = (remainder(one.aim().1 + more), one.speed());
    if [x, y, z].iter().any(|part| part.abs() > 1e-5) {
        let now = x.atan2(z);
        let off = remainder(goal - now);
        if off.abs() > TURNS {
            goal = remainder(now + TURNS.copysign(off));
        }
    }
    let (x, z) = goal.sin_cos();
    one.set_speed([SPEED * x, 0.0, SPEED * z]);
    one.set_drag([-SPEED / 60.0 * x, 0.0, -SPEED / 60.0 * z]);
}

/// 0x2371F0, 0x237310: spins with the sword, a blow in each 9 frames.
async fn whirl(one: &impl Actor) {
    const LIGHT_OF_IT: &str = "eff/e27/e27390";
    const ABOVE: [f64; 3] = [0.0, 15.0, 0.0];
    /// For how long he spins, and how far in a frame (0x4F8544, 0x4F8550).
    const LASTS: i64 = 116;
    const SPINS: f64 = 0.5009132;
    one.halt();
    one.face();
    one.play(slot_of(one, 153), 0, 0.02);
    one.keep_safe_for(13);
    one.sword(Sword::Drawn, 0);
    one.take_both_swords();
    let (mut phase, mut since, mut spun, mut age) = (0, 0, 0, 0);
    let flares = |group| {
        let place = one.reach(one, "Ground", ABOVE);
        one.flare_at(LIGHT_OF_IT, place, Some(group));
    };
    loop {
        frame().await;
        one.advance();
        one.drift();
        age += 1;
        one.set_glow((phase == 3 && age >= 25).then_some(Glow {
            effect: LIGHT_OF_IT,
            bone: "Ground",
            out: Out::At(ABOVE),
            group: 1,
        }));
        let at = one.frame();
        match phase {
            0 => {
                if at >= 5 {
                    phase = 1;
                    one.spend(FOR_SUPERS);
                    one.stop_time("Head");
                    one.sound(25, Channel::Voice);
                }
            }
            1 | 2 => {
                if phase == 1 {
                    phase = 2;
                    flares(0);
                    one.sound(3, Channel::Own);
                }
                if one.has_changed() {
                    phase = 3;
                    one.sound(16, Channel::Voice);
                    one.sound(22, Channel::Common);
                }
            }
            3 => {
                spun += 1;
                one.set_angle(remainder(one.angle() + SPINS));
                steer(one);
                since += 1;
                if since >= 9 {
                    since = 0;
                    one.strike_again();
                    one.sound(22, Channel::Common);
                }
                if spun >= LASTS {
                    phase = 4;
                    one.play(slot_of(one, 153), 2, 0.02);
                    one.set_drag(one.drag().map(|part| 10.0 * part));
                    flares(2);
                }
            }
            4 => {
                if at >= 1 {
                    phase = 5;
                    one.sound(15, Channel::Voice);
                }
            }
            5 => {
                if at >= 28 {
                    phase = 6;
                    one.sword(Sword::Sheathed, 0);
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

/// The turning staff of 10.
struct Wheel {
    /// From 1 to 2, and how it grows; how fast she rises.
    size: f64,
    grows: f64,
    rises: f64,
    /// By the presses in one turn, and how many turns may follow.
    level: usize,
    left: i64,
    leads: bool,
}

impl Wheel {
    /// 0x2264A0
    fn spin(&mut self, one: &impl Actor) {
        self.size = (self.size + self.grows).clamp(1.0, 2.0);
        one.set_staff(Some(1.8 * self.size));
        one.turn_wheel(self.size);
    }

    /// 0x226710
    fn lead(&self, one: &impl Actor) {
        const LEADS: f64 = 0.3; // 0x4F8410
        if !self.leads {
            return;
        }
        let held = if one.is_computer() {
            0
        } else {
            one.held_from_far() & 15
        };
        let (mut x, mut z) = (0.0, 0.0);
        if held != 0 {
            let yaw = one.aim().1 + leads(held).unwrap_or(0.0);
            (x, z) = (LEADS * yaw.sin(), LEADS * yaw.cos());
        }
        one.set_speed([x, self.rises, z]);
    }

    /// 0x226960: whether there is one more.
    fn turns(&mut self, one: &impl Actor) -> bool {
        // For the presses in one (0x4F8408, 0x4F8418).
        const PRESSES: [usize; 3] = [0, 3, 6];
        const RISES: [f64; 4] = [0.0, -0.15, 0.0, 0.3];
        const GROWS: [f64; 4] = [0.0, -0.5 / 30.0, 0.0, 0.5 / 30.0];
        if self.left == 0 {
            return false;
        }
        self.left -= 1;
        self.level = match one.skill() {
            Some(skill) => 2 + usize::from(skill >= 15),
            None => PRESSES.iter().filter(|&&most| one.count(0) > most).count(),
        };
        self.rises = RISES[self.level];
        if self.level == 0 {
            self.leads = false;
            return false;
        }
        self.grows = GROWS[self.level];
        if self.level == 3 {
            self.leads = true;
            one.set_stance(AIR);
        }
        one.set_count(0, 0);
        true
    }
}

/// 0x225C70, 0x225F10: turns the staff; presses keep it up, and rise.
async fn wheel(one: &impl Actor) {
    /// How many frames a turn lasts.
    const LASTS: i64 = 30;
    /// From blow to blow (0x4F8414).
    const BLOWS_IN: [i64; 4] = [12, 11, 10, 9];
    let slot = slot_of(one, 139);
    one.halt();
    one.face();
    one.play(slot, 0, 0.02);
    one.set_careful(true);
    one.keep_safe_for(13);
    one.set_staff(Some(1.0));
    let (mut phase, mut time, mut wait) = (0, 0, 12);
    let mut wheel = Wheel {
        size: 1.0,
        grows: 0.0,
        rises: 0.0,
        level: 1,
        left: 5,
        leads: false,
    };
    loop {
        frame().await;
        one.advance();
        let at = one.frame();
        if phase == 0 {
            if at >= 6 {
                phase = 1;
                begins_super(one);
                one.sound(41, Channel::Voice);
            }
        } else if phase <= 2 {
            if phase == 1 && at >= 12 {
                phase = 2;
                one.sound(1, Channel::Own);
            }
            if at >= 17 {
                phase = 3;
                one.set_staff(Some(1.8));
            }
        } else if phase == 3 {
            wheel.spin(one);
            if one.has_changed() {
                phase = 4;
                one.sound(42, Channel::Voice);
                one.sound(43, Channel::Common);
                one.expect(&[&[BLOWS; 255]], &[]);
                one.wear_wheel("e10376");
                one.strike_again();
            }
        } else if phase == 4 {
            time += 1;
            if time >= LASTS && !wheel.turns(one) {
                phase = 5;
                one.set_staff(Some(1.0));
                one.wear(None);
                one.set_speed([0.0; 3]);
                one.play(slot, 2, 0.02);
            } else {
                time %= LASTS;
                wait -= 1;
                if wait <= 0 {
                    wait = BLOWS_IN[wheel.level];
                    one.strike_again();
                    one.sound(43, Channel::Common);
                }
                wheel.spin(one);
                wheel.lead(one);
            }
        } else {
            if at >= 21 {
                one.set_staff(None);
            }
            if one.is_finished() {
                one.set_careful(false);
                one.come_to_rest();
                continue;
            }
        }
        one.drift();
        if one.is_grounded() {
            wheel.leads = false;
            one.set_speed([0.0; 3]);
        }
    }
}

/// 0x222CC0, 0x222EE0: longer the longer it is held, up to a second.
async fn whip(one: &impl Actor, heavy: bool) {
    const CHARGES: i64 = 60;
    let (slot, index) = (slot_of(one, 136), if heavy { 2 } else { 0 });
    one.face();
    one.play(slot, index, 0.02);
    one.keep_safe_for(15);
    let (mut phase, mut time, mut ends, mut whip) = (0, 0, 0, None);
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        if phase == 0 {
            if at >= 5 {
                phase = 1;
                begins_super(one);
                one.says(17);
                let record = 0x4B0AB0 + RECORD * i64::from(heavy);
                let shot = Shot::new("c_whip", record, AT_FEET).look("e09373");
                whip = Some(one.throw(shot.at([0.0, 10.0, 8.0]).level(2)));
            }
        } else if phase <= 2 {
            if phase == 1 {
                phase = 2;
                one.sound(68, Channel::Common);
            }
            time += 1;
            if time > 8 {
                (phase, time) = (3, 0);
            }
        } else if phase == 3 {
            let held = one.holds(BLOWS);
            if held {
                time = CHARGES.min(time + 1);
            }
            if !held || time >= CHARGES {
                phase = 4;
                if let Some(whip) = &whip {
                    one.let_go_whip(whip, 0.28 + 0.3 * time as f64 / CHARGES as f64);
                }
                one.sound(4, Channel::Own);
                one.says(18);
                one.play(slot, index + 1, 0.02);
                one.advance();
                ends = one.length() - if one.is_grounded() { 1 } else { 3 };
            }
        } else if at >= ends || one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x204A10, 0x204C70: leaps, and with a button dives, rolling.
async fn rolls(one: &impl Actor, heavy: bool) {
    /// Of the leap (0x4F8200 and on), light and heavy: how fast it rises,
    /// when the button may be pressed for the dive, and when it would fall
    /// slower.
    const RISES: [f64; 2] = [2.7, 3.2];
    const DIVES_AT: [i64; 2] = [24, 30];
    const HANGS_AT: [i64; 2] = [25, 29];
    /// In the dive he turns so far each frame, for so long.
    const ROLLS: f64 = PI / 5.0;
    const LASTS: i64 = 43;
    let (slot, own, strong) = (slot_of(one, 38), one.number() == 12, usize::from(heavy));
    let other = usize::from(!own && one.has_other_sword());
    let hovers = one.stance() == HOVERING;
    one.halt();
    one.face();
    one.set_careful(true);
    one.set_still(true);
    one.play(slot, other, 0.02);
    let (way, high) = (one.angle(), one.mover().position[1] + 20.0);
    one.sword(Sword::Drawn, 0);
    one.gain(4.0);
    one.sound(if own { 23 } else { 13 }, Channel::Voice);
    let (mut phase, mut rolled, mut since, mut blows) = (0, 0, 0, 0);
    let (mut whirred, mut risen) = ([false; 2], 0.0);
    // 0x205BE0
    let whir = || {
        if own {
            one.sound(1, Channel::Own);
        } else {
            one.sound(22, Channel::Common);
        }
    };
    let mut whir_once = |which: usize| {
        if !whirred[which] && one.frame() >= [8, 4][which] {
            whirred[which] = true;
            whir();
        }
    };
    let down = || one.is_grounded() || hovers && one.mover().position[1] < high;
    // 0x205914: one who hovered goes on to do so.
    let lands = || {
        one.play(slot, 8, 0.02);
        one.halt();
    };
    let ends = || {
        one.set_tumble(0.0);
        one.set_careful(false);
        one.set_still(false);
        one.sword(Sword::Sheathed, 0);
        one.come_to_rest();
    };
    loop {
        frame().await;
        one.advance();
        one.drift();
        let at = one.frame();
        match phase {
            0 => {
                one.face();
                one.sword(Sword::Glows, 2);
                whir_once(0);
                if at >= 11 {
                    (phase, risen) = (1, one.mover().position[1]);
                    if heavy {
                        along(one, 0.0, 1.5, 0.0);
                    } else {
                        one.halt();
                    }
                    set_rise(one, RISES[strong]);
                    let [x, _, z] = one.ahead();
                    one.set_drag([-0.1 * x, 0.0, -0.1 * z]);
                    one.set_pull([0.0, -0.18, 0.0]);
                }
            }
            1 => {
                one.sword(Sword::Fades, 22);
                if at >= 24 {
                    one.set_careful(false);
                }
                if at >= HANGS_AT[strong] {
                    one.set_pull([0.0, -0.07, 0.0]);
                }
                let grounded = one.is_grounded();
                if grounded || hovers && one.mover().position[1] <= risen {
                    if grounded {
                        one.sound(12, Channel::Common);
                    }
                    one.halt();
                    one.play(slot, 3, 0.02);
                    phase = 2;
                } else if (at - DIVES_AT[strong]).abs() <= 5 {
                    let button = if one.is_computer() {
                        [LIGHT, HEAVY][one.random_below(2)]
                    } else if one.pressed(HEAVY) != 0 {
                        HEAVY
                    } else {
                        one.pressed(LIGHT)
                    };
                    if button != 0 {
                        phase = 3;
                        one.set_angle(way);
                        one.play(slot, 4 + other, 0.02);
                        let steep = if button == HEAVY {
                            35.0_f64.to_radians()
                        } else {
                            FRAC_PI_3
                        };
                        along(one, steep, 4.0 / 3.0, 0.0);
                        one.set_pull([0.0; 3]);
                        one.sound(if own { 19 } else { 21 }, Channel::Voice);
                    }
                }
            }
            2 => {
                one.sword(Sword::Sheathed, 25);
                if one.is_finished() {
                    ends();
                }
            }
            3 => {
                whir_once(1);
                if one.is_finished() {
                    phase = 4;
                    one.sword(Sword::Glows, 0);
                    one.set_careful(false);
                }
            }
            4 => {
                one.set_tumble(remainder(one.tumble() + ROLLS));
                if rolled % 5 == 0 {
                    whir();
                }
                if one.has_landed() {
                    since += 1;
                    if blows < 2 && since >= 5 {
                        (blows, since) = (blows + 1, 0);
                        one.strike_again();
                        one.forget_landing();
                    }
                }
                rolled += 1;
                if one.is_grounded() || rolled > LASTS + 1 {
                    one.set_tumble(0.0);
                    if down() {
                        phase = 6;
                        lands();
                        one.sword(Sword::Sheathed, 0);
                        if hovers {
                            (phase, since) = (20, 20);
                            one.play(401, 0, 0.8333334);
                        }
                    } else {
                        phase = 5;
                        one.halt();
                        one.set_pull([0.0, -0.18, 0.0]);
                        one.play(slot, 7, 0.02);
                        let on_floor = slot == 275;
                        let what = if on_floor {
                            Sword::Sheathed
                        } else {
                            Sword::Fades
                        };
                        one.sword(what, 0);
                    }
                }
            }
            5 => {
                if down() && one.is_finished() {
                    phase = 6;
                    lands();
                    if hovers {
                        one.sword(Sword::Sheathed, 0);
                    }
                }
            }
            6 => {
                one.sword(Sword::Sheathed, 2);
                if one.is_finished() {
                    ends();
                }
            }
            _ => {
                since -= 1;
                if since <= 0 {
                    ends();
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_direction_leads_around_the_opponent() {
        assert_eq!(leads(AHEAD), Some(0.0));
        assert_eq!(leads(BACK), Some(PI));
        assert_eq!(leads(DOWN | AHEAD), Some(7.0 * FRAC_PI_4));
        assert_eq!(leads(0), None);
    }
}
