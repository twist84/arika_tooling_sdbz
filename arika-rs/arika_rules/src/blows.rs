//! The blows of the fighters, each a script with a step for every frame. The
//! numbers next to them are the functions of the game.
//!
//! When a blow is over the fighter goes to another state, which ends its
//! script: that does not go on in the next frame.
use std::f64::consts::{FRAC_PI_2, TAU};

use crate::buttons::{AHEAD, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP};
use crate::mover::{AIR, GROUND, HOVERING};
use crate::script::frame;
use crate::space::{length, Point};
use crate::strings::{string, Next, String, ANY};

/// States that blows lead to.
const LAND: i64 = 11;
const HOVER: i64 = 32;
const FALL: i64 = 35;
/// A turn to the opponent in a frame: half a degree, and two after a dash.
const AIM: f64 = 0.5 * TAU / 360.0;
const AIM_LONG: f64 = 2.0 * TAU / 360.0;
/// The special move that vanishes.
const AFTERIMAGE: i64 = 34;
/// Head over heels in a leap, for each frame: once in so many (0x4F9878).
const GOKU_TURNS: f64 = TAU / 15.0;
const BUU_TURNS: f64 = TAU / 21.0;
/// How long the heavy blow of 22 is held, for each level of it: 0x4963A8.
const HELD: [i64; 2] = [31, 56];

/// Where a sound comes from: the common ones, those of a fighter, its voice.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Channel {
    Common,
    Own,
    Voice,
}

/// What is asked of a sword.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Sword {
    Sheathed = 1,
    Drawn = 2,
    Glows = 0x40,
    Fades = 0x80,
}

/// What one shouts: when a ki blast begins, and in a dash.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Shout {
    Shoots = 0,
    Dashes = 1,
}

/// What a script needs of its fighter.
pub trait Actor: Send + Sync {
    fn number(&self) -> i64;
    /// The last frame of a kind of blows.
    fn ends(&self, kind: usize) -> i64;
    /// Of the motion that plays: its frame, its place in the action, and
    /// whether the action is over.
    fn frame(&self) -> i64;
    fn part(&self) -> i64;
    fn is_finished(&self) -> bool;
    fn play(&self, slot: i64, index: usize, blend: f64);
    fn advance(&self);
    fn drift(&self);
    fn halt(&self);
    fn face(&self);
    fn turn(&self, most: f64);
    fn turn_by(&self, angle: f64);
    fn turn_round(&self);
    fn spin(&self);
    fn angle(&self) -> f64;
    fn ahead(&self) -> Point;
    fn aside(&self) -> f64;
    fn toward_opponent(&self, widest: Option<f64>) -> Point;
    fn jump_ahead(&self, far: f64);
    fn follow_motion(&self, part: f64, angle: f64);
    fn lands(&self, hovered: bool) -> bool;
    fn come_to_rest(&self);
    fn enter(&self, state: i64);
    fn goes_on_with(&self, kind: i64) -> bool;
    fn stance(&self) -> i64;
    fn set_stance(&self, stance: i64);
    fn is_grounded(&self) -> bool;
    fn speed(&self) -> Point;
    fn set_speed(&self, speed: Point);
    fn drag(&self) -> Point;
    fn set_drag(&self, drag: Point);
    fn set_pull(&self, pull: Point);
    fn set_still(&self, still: bool);
    fn set_careful(&self, careful: bool);
    /// The next blow moves by its motion again.
    fn set_forgets(&self, forgets: bool);
    /// Strings whistle before each hit.
    fn set_whistling(&self, whistling: bool);
    /// It may break off the blow.
    fn set_free(&self, free: bool);
    /// Which hit of the motion counts first.
    fn set_level(&self, level: i64);
    fn tumble(&self) -> f64;
    fn set_tumble(&self, angle: f64);
    fn holds(&self, button: u32) -> bool;
    fn pressed(&self, buttons: u32) -> u32;
    /// For how many frames only ahead was held.
    fn forward(&self) -> i64;
    /// Count these buttons in their order from the next frame on. Of the lists
    /// in `far` directions count as seen from far.
    fn expect(&self, lists: &[&[u32]], far: &[usize]);
    fn count(&self, list: usize) -> usize;
    fn forget_presses(&self);
    fn sound(&self, number: i64, channel: Channel);
    fn shout(&self, what: Shout);
    fn has_sword(&self) -> bool;
    /// Once the motion is that far.
    fn sword(&self, what: Sword, frame: i64);
    fn set_fan(&self, open: bool);
    /// The left hand of 23 flies.
    fn set_left_hand_off(&self, off: bool);
    fn shoot(&self, heavy: bool);
    /// The first frame of the first hit of the motion.
    fn first_hit(&self) -> Option<i64>;
}

/// 0x1CD1B0: which blow it is, by what came before, stance and buttons.
pub async fn blow<A: Actor>(one: A, was_dashing: bool) {
    let heavy = one.pressed(LIGHT) == 0;
    let number = one.number();
    if was_dashing {
        after_dash(&one, heavy).await;
    } else if one.stance() == AIR {
        in_the_air(&one, heavy).await;
    } else if (1..=10).contains(&one.forward()) {
        throw(&one, heavy).await;
    } else {
        // 0x30D020: some do not whistle before each hit.
        one.set_whistling(!(heavy && matches!(number, 5 | 12 | 27)));
        match (number, heavy) {
            (1, false) => goku_light(&one).await,
            (4, false) => light_of_4(&one).await,
            (12, false) => light_of_12(&one).await,
            (12 | 27, true) => heavy_of_12(&one).await,
            (22 | 29, true) => heavy_of_22(&one).await,
            (26, true) => heavy_of_26(&one).await,
            _ => match string(number, heavy) {
                Some(row) => play_string(&one, slot_of(heavy), row).await,
                None => {
                    one.set_whistling(false);
                    plain(&one, heavy).await;
                }
            },
        }
    }
}

fn slot_of(heavy: bool) -> i64 {
    100 + i64::from(heavy)
}

/// 0x1CCDA0, 0x1CDAE0
fn is_over(one: &impl Actor, kind: usize) -> bool {
    one.is_finished() || one.frame() >= one.ends(kind)
}

/// 0x3124F0; returns what the slots add in this stance.
fn start(one: &impl Actor, slot: i64) -> i64 {
    let base = if one.stance() == GROUND { 100 } else { 400 };
    one.halt();
    one.face();
    one.play(base + slot, 0, 0.02);
    base
}

/// 0x312460, 0x312DB0: one blow.
async fn plain(one: &impl Actor, heavy: bool) {
    start(one, slot_of(heavy));
    one.sound(14, Channel::Common);
    loop {
        frame().await;
        one.advance();
        one.drift();
        if is_over(one, usize::from(heavy)) {
            one.come_to_rest();
        }
    }
}

/// At which frames a ki blast leaves the hand.
fn leaves(number: i64, heavy: bool) -> Vec<i64> {
    let first = match number {
        22 => 14,
        23 => 12,
        _ => 10,
    };
    match (number, heavy) {
        (4, true) => vec![first, 20],
        (9 | 11, true) => vec![first, 19],
        _ => vec![first],
    }
}

/// 0x312DB0 and those of some fighters: a ki blast.
async fn throw(one: &impl Actor, heavy: bool) {
    start(one, 110 + i64::from(heavy));
    let number = one.number();
    let mut left = leaves(number, heavy).into_iter().peekable();
    let (mut silent, mut steams) = (true, number == 23);
    if steams {
        one.set_left_hand_off(true); // 0x2F1B80
    }
    if matches!(number, 9..=12 | 22..=25) {
        one.shout(Shout::Shoots); // the others at frame 10
        silent = false;
    }
    loop {
        frame().await;
        one.advance();
        one.drift();
        if silent && one.frame() >= 10 {
            silent = false;
            one.shout(Shout::Shoots);
        }
        if steams && one.frame() >= 35 {
            steams = false;
            one.set_left_hand_off(false);
        }
        if number == 10 {
            one.set_fan((2..30).contains(&one.frame())); // 0x2DAB50
        }
        if is_over(one, 4 + usize::from(heavy)) {
            one.come_to_rest();
        } else if left.next_if(|&first| one.frame() >= first).is_some() {
            if number == 10 {
                one.sound(4, Channel::Own); // 0x2DAC00
            }
            if number == 4 && left.peek().is_none() && heavy {
                one.shout(Shout::Shoots); // for the second one
            }
            one.shoot(heavy);
        }
    }
}

/// What a blow keeps of a dash: so much less of its speed in a frame.
fn dash_brake(number: i64, heavy: bool) -> f64 {
    match (number, heavy) {
        (9 | 11 | 12 | 27, true) => 0.0625,
        (12 | 27, false) => 0.125,
        _ => 0.065,
    }
}

/// 0x312820, 0x3126D0: with what is left of the speed of a dash.
async fn after_dash(one: &impl Actor, heavy: bool) {
    let speed = length(&one.speed());
    one.halt();
    let [x, _, z] = one.ahead();
    let (number, speed) = (one.number(), [speed * x, 0.0, speed * z]);
    one.set_speed(speed);
    let brake = dash_brake(number, heavy);
    one.set_drag(speed.map(|part| -brake * part));
    let slot = if one.is_grounded() { 205 } else { 505 } + i64::from(heavy);
    one.play(slot, 0, 0.02);
    one.set_still(true);
    one.sword(Sword::Drawn, 0); // 0x2EAAD0, 0x2EA860
    if one.has_sword() {
        one.sound(43, Channel::Common);
    }
    // 9 and 11 hold that blow back.
    let (mut silent, holds_back) = (true, heavy && matches!(number, 9 | 11));
    loop {
        frame().await;
        one.turn(AIM_LONG);
        one.advance();
        one.drift();
        one.sword(Sword::Glows, i64::from(heavy));
        one.sword(Sword::Fades, 15);
        if heavy {
            one.sword(Sword::Sheathed, 44);
        }
        if heavy && number == 26 {
            one.spin(); // 0x364E00
        }
        if holds_back && !one.holds(HEAVY) && (19..38).contains(&one.frame()) {
            one.play(slot, 1, 0.02); // 0x2D7CB0: let go
            one.advance();
        }
        // 0x312A40
        if holds_back {
            if silent && one.frame() >= 38 {
                silent = false;
                one.sound(43, Channel::Common);
                one.sound(18, Channel::Voice);
            }
        } else if silent && one.first_hit().is_some_and(|hit| one.frame() >= hit - 2) {
            silent = false;
            one.shout(Shout::Dashes);
            one.sound(43, Channel::Common);
        }
        if is_over(one, 6 + usize::from(heavy)) {
            one.come_to_rest();
        }
    }
}

/// 0x312C60, 0x312B70: without a change of the flight.
async fn in_the_air(one: &impl Actor, heavy: bool) {
    one.play(800 + i64::from(heavy), 0, 0.02);
    one.set_careful(true);
    if heavy {
        one.sword(Sword::Drawn, 0); // 0x2E9660
    }
    if !heavy || !one.has_sword() {
        one.sound(14, Channel::Common);
    } else {
        one.sound(0, Channel::Own); // 0x361D70
    }
    loop {
        frame().await;
        one.advance();
        one.drift();
        if heavy {
            one.sword(Sword::Glows, 2);
            one.sword(Sword::Fades, 15);
        }
        if one.is_grounded() {
            one.set_speed([0.0; 3]);
            one.enter(LAND);
        } else if is_over(one, 8 + usize::from(heavy)) {
            let hovers = one.holds(GUARD) && !matches!(one.number(), 3 | 30);
            one.enter(if hovers { HOVER } else { FALL });
        }
    }
}

fn go(one: &impl Actor) {
    one.advance();
    one.turn(AIM);
    one.drift();
}

/// Turn and move, but do not advance.
fn follow(one: &impl Actor) {
    one.turn(AIM);
    one.drift();
}

/// The rest of a blow, up to a frame or the end of its action.
async fn finish(one: &impl Actor, last: Option<i64>) {
    loop {
        frame().await;
        go(one);
        if last.map_or(one.is_finished(), |last| one.frame() >= last) {
            one.come_to_rest();
        }
    }
}

/// Who presses only just in time strikes harder (+0x1814): up to which frame
/// it counts as too early, and for which blow. Only light ones.
fn in_time(number: i64, slot: i64) -> Option<(i64, usize)> {
    match (number, slot) {
        (5 | 27, 100) => Some((11, 2)),
        (28, 100) => Some((12, 6)),
        _ => None,
    }
}

/// What one shouts then.
fn in_time_voice(number: i64) -> Option<i64> {
    match number {
        5 => Some(9),
        12 => Some(19),
        27 => Some(15),
        _ => None,
    }
}

async fn play_string(one: &impl Actor, slot: i64, row: String) {
    let (number, hovers) = (one.number(), one.stance() != GROUND);
    let mut base = start(one, slot);
    if row.low {
        base = 100;
    }
    if row.still {
        one.set_still(true);
        one.set_forgets(true);
    }
    one.expect(row.lists, &[]);
    let (_, mut end, mut links) = row.blows[0];
    let just = in_time(number, slot);
    let mut counted = 0;
    loop {
        frame().await;
        one.advance();
        if (row.late || row.early) && !row.fixed {
            one.turn(AIM);
        }
        if row.late {
            one.drift();
        }
        let at = one.frame();
        if at <= just.map_or(ANY, |(last, _)| last) {
            counted = one.count(row.lists.len() - 1);
        }
        let next = links.iter().find(|&&(first, last, which, count, _)| {
            (first..last).contains(&at) && one.count(which) >= count
        });
        let mut follower = None;
        match next.map(|link| link.4) {
            Some(Next::Afterimage) => {
                if one.goes_on_with(AFTERIMAGE) {
                    frame().await; // never comes back here
                }
            }
            Some(Next::Blow(next)) => follower = Some(next),
            None => {}
        }
        if let Some(next) = follower {
            let (plays, last, more) = row.blows[next];
            (end, links) = (last, more);
            match (number, slot, next) {
                (10, 100, 1) => one.forget_presses(),
                (10, 100, 2) => one.halt(),
                (9 | 11, 100, 5) => {
                    one.jump_ahead(30.0); // 0x2D7858: through the opponent
                    one.turn_round();
                }
                _ => {}
            }
            if let Some((add, index, blend)) = plays {
                one.play(base + add, index, blend);
            }
            one.advance();
            if just.is_some_and(|(_, blow)| blow == next) && counted < 2 {
                one.set_level(1);
                if let Some(voice) = in_time_voice(number) {
                    one.sound(voice, Channel::Voice);
                }
            }
        } else if !(row.late || row.early || row.fixed) {
            one.turn(AIM);
        }
        if !row.late {
            if follower.is_some() && !(row.early || row.stiff || row.fixed) {
                one.turn(AIM);
            }
            one.drift();
        }
        if let Some(next) = follower {
            if (slot, number, next) == (100, 10, 1) {
                let [x, _, z] = one.ahead(); // 0x2DB00C: a slide
                one.set_speed([x, 0.0, z]);
                one.set_drag([-0.1 * x, 0.0, -0.1 * z]);
            }
            continue;
        }
        let ended = (end.is_none() || row.either) && one.is_finished();
        if ended || end.is_some_and(|(low, high)| at >= if hovers { high } else { low }) {
            one.come_to_rest();
        }
    }
}

/// 0x321DA0: the first blow goes 0.4 as far as its motion.
async fn light_of_4(one: &impl Actor) {
    let base = start(one, 100);
    one.set_still(true);
    one.expect(&[&[LIGHT, LIGHT, HEAVY]], &[]);
    loop {
        frame().await;
        one.advance();
        if one.frame() >= 6 && one.count(0) != 0 {
            break;
        }
        follow(one);
        one.follow_motion(0.4, one.angle());
        if one.frame() >= 17 {
            one.come_to_rest();
        }
    }
    one.set_still(false);
    one.play(base + 115, 0, 1.0 / 30.0);
    go(one);
    for (count, first, end) in [(2, 10, 26), (3, 11, 27)] {
        loop {
            frame().await;
            one.advance();
            if one.frame() >= first && one.count(0) >= count {
                break;
            }
            follow(one);
            if one.frame() >= end {
                one.come_to_rest();
            }
        }
        one.play(base + 115, count - 1, 0.05);
        go(one);
    }
    finish(one, Some(43)).await;
}

/// 0x2E9C90: the third blow is a leap at the opponent, also upward.
async fn light_of_12(one: &impl Actor) {
    let base = start(one, 100);
    one.expect(&[&[LIGHT, HEAVY, HEAVY]], &[]);
    for (index, frames, count, end) in [(0, 4..ANY, 1, 16), (1, 9..20, 2, 25)] {
        loop {
            frame().await;
            go(one);
            if frames.contains(&one.frame()) && one.count(0) >= count {
                break;
            }
            if one.frame() >= end {
                one.come_to_rest();
            }
        }
        one.play(base + 116, index, 0.17);
        one.advance();
    }
    let mut early = false;
    loop {
        frame().await;
        go(one);
        let at = one.frame();
        if at <= 18 {
            early = one.count(0) > 2;
        }
        if (19..21).contains(&at) && one.count(0) > 2 {
            break;
        }
        if at >= 41 {
            one.come_to_rest();
        }
    }
    one.play(base + 116, 2, 0.17);
    one.advance();
    one.sword(Sword::Drawn, 0);
    one.set_level(if early { 0 } else { 2 });
    if !early {
        one.sound(19, Channel::Voice);
    }
    let way = one.toward_opponent(Some(30.0_f64.to_radians()));
    let speed = way.map(|part| 3.25 * part);
    one.set_speed(speed);
    one.set_drag(speed.map(|part| -0.1 * 0.30769 * part));
    one.set_careful(true);
    loop {
        frame().await;
        go(one);
        let at = one.frame();
        one.sword(Sword::Glows, 5);
        one.sword(Sword::Fades, 30);
        one.sword(Sword::Sheathed, 47);
        if (17..20).contains(&at) {
            one.set_drag(one.drag().map(|part| 1.3 * part));
        }
        if (27..41).contains(&at) && way[1] != 0.0 {
            one.set_careful(false);
        }
        if at >= 51 || at >= 44 && !one.is_grounded() {
            one.come_to_rest();
        }
    }
}

fn shine(one: &impl Actor, glows: i64, fades: i64, away: i64) {
    one.sword(Sword::Glows, glows);
    one.sword(Sword::Fades, fades);
    one.sword(Sword::Sheathed, away);
}

/// 0x2E8B10: down or up and one goes round the opponent.
async fn heavy_of_12(one: &impl Actor) {
    const AGAIN: usize = 0;
    const BELOW: usize = 1;
    const ABOVE: usize = 2;
    let base = start(one, 101);
    let hovers = one.stance() == HOVERING;
    one.expect(
        &[&[HEAVY, HEAVY], &[HEAVY, DOWN], &[HEAVY, UP]],
        &[BELOW, ABOVE],
    );
    one.sword(Sword::Drawn, 0);
    loop {
        frame().await;
        go(one);
        let at = one.frame();
        if at == 14 && one.count(AGAIN) != 0 {
            break;
        }
        shine(one, 7, 15, 44);
        if at >= 37 {
            one.come_to_rest();
        }
    }
    one.play(base + 115, 0, 0.17);
    one.advance();
    one.sword(Sword::Drawn, 0);
    one.sword(Sword::Fades, 0);
    loop {
        frame().await;
        go(one);
        let at = one.frame();
        shine(one, 5, 20, 44);
        if (22..35).contains(&at) {
            if one.count(AGAIN) > 1 {
                one.play(base + 115, 6, 0.17);
                one.advance();
                break;
            }
            let down = one.count(BELOW) > 1;
            if down || one.count(ABOVE) > 1 {
                one.play(base + 115, 9, 0.17);
                one.advance();
                go_round(one, down, hovers).await;
            }
        }
        if at >= 43 {
            one.come_to_rest();
        }
    }
    one.sword(Sword::Fades, 0);
    loop {
        frame().await;
        go(one);
        shine(one, 5, 20, 47);
        if one.frame() >= 41 {
            one.come_to_rest();
        }
    }
}

fn turned(x: f64, z: f64, angle: f64) -> (f64, f64) {
    let (s, c) = (angle.sin(), angle.cos());
    (x * c + z * s, z * c - x * s)
}

async fn go_round(one: &impl Actor, down: bool, hovers: bool) {
    let [x, _, z] = one.toward_opponent(None);
    let side = if down { -1.0 } else { 1.0 };
    let (mut x, mut z) = turned(2.3 * x, 2.3 * z, side * FRAC_PI_2);
    if !hovers {
        one.set_pull([0.0, 10.0, 0.0]); // each speed is set again
    }
    one.face();
    loop {
        frame().await;
        go(one);
        one.sword(Sword::Sheathed, 11);
        if one.frame() >= 15 {
            break;
        }
        (x, z) = turned(x, z, -side * 0.1780236);
        one.set_speed([x, 0.0, z]);
    }
    one.halt();
    let step = one.aside() / 18.0;
    loop {
        frame().await;
        go(one);
        one.turn_by(step);
        if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x2EE7B0: the third blow waits as long as heavy is held; also of 29.
async fn heavy_of_22(one: &impl Actor) {
    let slot = start(one, 101) + if one.number() == 29 { 117 } else { 116 };
    one.expect(&[&[HEAVY, HEAVY]], &[]);
    loop {
        frame().await;
        one.advance();
        if (21..33).contains(&one.frame()) && one.count(0) != 0 {
            break;
        }
        follow(one);
        if one.is_finished() {
            one.come_to_rest();
        }
    }
    one.play(slot, 0, 0.02);
    go(one);
    loop {
        frame().await;
        one.advance();
        if (17..100).contains(&one.frame()) && one.count(0) > 1 {
            break;
        }
        follow(one);
        if one.frame() >= 35 {
            one.come_to_rest();
        }
    }
    one.play(slot, 1, 0.02);
    go(one);
    let held = loop {
        frame().await;
        one.advance();
        let at = one.frame();
        if at >= 7 {
            if one.holds(GUARD) {
                one.play(slot, 3, 0.17); // not at all
                one.advance();
                loop {
                    frame().await;
                    one.advance();
                    one.drift();
                    if one.frame() >= 12 {
                        one.come_to_rest();
                    }
                }
            }
            if !one.holds(HEAVY) || at >= HELD[1] {
                break at;
            }
        }
        follow(one);
        if one.is_finished() {
            one.come_to_rest();
        }
    };
    one.play(slot, 2, 0.02);
    go(one);
    one.set_level(HELD.iter().filter(|&&frames| held >= frames).count() as i64);
    finish(one, None).await;
}

/// 0x35C830: with jump at last up and over the opponent.
///
/// On the way down one may strike, dash or hover at once.
async fn heavy_of_26(one: &impl Actor) {
    let slot = start(one, 101) + 116;
    one.expect(&[&[HEAVY, JUMP]], &[]);
    for (index, first, end) in [(0, 20, None), (1, 24, Some(43))] {
        loop {
            frame().await;
            one.advance();
            one.turn(AIM);
            let at = one.frame();
            if at >= first && one.count(0) > index {
                break;
            }
            one.drift();
            if end.map_or(one.is_finished(), |end| at >= end) {
                one.come_to_rest();
            }
        }
        one.play(slot, index, 0.0);
        one.advance();
        one.drift();
    }
    frame().await;
    one.advance();
    leap(one);
    while one.part() == 1 {
        one.drift();
        frame().await;
        one.advance();
    }
    let mut free = false;
    loop {
        if one.speed()[1] <= 0.0 {
            free = true;
            one.set_free(true);
        }
        one.drift();
        one.set_tumble(one.tumble() + BUU_TURNS); // 0x35CD44
        if free && one.is_grounded() {
            one.set_tumble(0.0);
            one.play(736, 3, 0.0);
            one.sound(12, Channel::Common);
            one.advance();
            one.come_to_rest();
        }
        frame().await;
        one.advance();
    }
}

/// Up and ahead, over the opponent.
fn leap(one: &impl Actor) {
    let [x, _, z] = one.ahead();
    one.set_speed([1.2 * x, 1.9, 1.2 * z]);
    one.set_pull([0.0, -0.1, 0.0]);
    one.set_drag([-0.02 * x, 0.0, -0.02 * z]);
    one.set_stance(AIR);
    one.set_careful(true);
    one.set_still(true);
}

/// 0x3194C0: light goes on with light or heavy.
async fn goku_light(one: &impl Actor) {
    let base = start(one, 100);
    one.expect(&[&[HEAVY, HEAVY], &[LIGHT]], &[]);
    loop {
        frame().await;
        one.advance();
        if (8..15).contains(&one.frame()) {
            if one.count(0) != 0 {
                goku_light_heavy(one, base).await;
            }
            if one.count(1) != 0 {
                goku_light_light(one, base).await;
            }
        }
        follow(one);
        if one.is_finished() {
            one.come_to_rest();
        }
    }
}

/// 0x319750
async fn goku_light_heavy(one: &impl Actor, base: i64) {
    one.play(base + 115, 0, 0.17);
    go(one);
    let [x, _, z] = one.ahead();
    one.set_speed([0.5 * x, 0.0, 0.5 * z]);
    one.set_drag([0.0; 3]);
    let mut steps = true;
    loop {
        frame().await;
        if steps && one.frame() >= 5 {
            steps = false;
            one.set_speed([0.0; 3]);
        }
        go(one);
        if one.frame() >= 11 && !steps {
            break;
        }
    }
    let early = one.count(0) > 1;
    loop {
        frame().await;
        one.advance();
        if one.frame() < 14 && one.count(0) > 1 {
            one.play(215, 1, 0.17); // also when hovering
            go(one);
            one.set_level(i64::from(!early)); // just in time
            one.sound(if early { 14 } else { 16 }, Channel::Voice);
            finish(one, None).await;
        }
        follow(one);
        if one.frame() >= 26 {
            one.come_to_rest();
        }
    }
}

/// 0x319BF0: heavy, or a direction and heavy.
async fn goku_light_light(one: &impl Actor, base: i64) {
    let slot = base + 116;
    one.play(slot, 0, 0.17);
    go(one);
    one.expect(
        &[&[UP, HEAVY], &[AHEAD, HEAVY], &[DOWN, HEAVY], &[HEAVY]],
        &[0, 2, 3],
    );
    let way = loop {
        frame().await;
        one.advance();
        let pressed = (0..4).find(|&way| one.count(way) != 0);
        if let Some(way) = pressed.filter(|_| (10..17).contains(&one.frame())) {
            break way;
        }
        follow(one);
        if one.frame() >= 25 {
            one.come_to_rest();
        }
    };
    let (index, blend) = match way {
        0 => (1, 0.17),
        1 => (5, 0.0),
        2 => (2, 0.17),
        _ => (4, 0.17),
    };
    one.play(slot, index, blend);
    go(one);
    match way {
        1 => goku_leap(one, slot).await,
        3 => finish(one, Some(41)).await,
        _ => {}
    }
    loop {
        frame().await;
        go(one);
        one.face();
        if one.frame() >= 18 {
            if one.count(way) > 1 {
                one.play(slot, 3, 0.17);
                one.advance();
                finish(one, None).await;
            }
            one.come_to_rest();
        }
    }
}

/// 0x31A1D8: over the opponent, and with heavy down on them.
async fn goku_leap(one: &impl Actor, slot: i64) {
    /// The list of ahead and heavy.
    const AHEAD_HEAVY: usize = 1;
    frame().await;
    go(one);
    let hovered = one.stance() == HOVERING;
    leap(one);
    loop {
        frame().await;
        one.advance();
        if one.is_finished() {
            break;
        }
        one.drift();
    }
    one.play(slot, 6, 0.17);
    one.advance();
    let mut frames = 0;
    loop {
        one.drift();
        one.set_tumble(one.tumble() + GOKU_TURNS); // 0x31A43C
        frames += 1;
        if frames > 22 {
            if one.lands(hovered) {
                one.set_tumble(0.0); // 0x1D1800
                finish(one, None).await;
            }
            if one.count(AHEAD_HEAVY) > 1 {
                break;
            }
        }
        frame().await;
        one.advance();
    }
    one.turn_round();
    one.set_tumble(0.0);
    one.play(slot, 7, 0.0);
    one.advance();
    loop {
        frame().await;
        one.advance();
        one.drift();
        if one.lands(hovered) {
            finish(one, None).await;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn heavy_blasts_of_some_are_two() {
        assert_eq!(leaves(1, false), [10]);
        assert_eq!(leaves(9, false), [10]);
        assert_eq!(leaves(9, true), [10, 19]);
    }

    #[test]
    fn the_last_blow_of_some_strings_has_to_come_in_time() {
        for number in 1..31 {
            if let Some((last, blow)) = in_time(number, 100) {
                let row = string(number, false).unwrap();
                assert!(last < ANY && row.blows[blow].0.is_some());
            }
            assert_eq!(in_time(number, 101), None);
        }
    }
}
