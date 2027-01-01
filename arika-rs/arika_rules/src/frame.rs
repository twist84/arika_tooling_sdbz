//! A frame of a fighter: the buttons are read, a state is chosen, and it moves
//! (0x1CEED0); and what is left to do when everybody has (0x1CEBB0).
use crate::actor::Actor;
use crate::gauges::KI_WAIT;
use crate::mover::{AIR, HOVERING};
use crate::space::total;
use crate::states;

const FALL: i64 = 35;
const GUARDED: i64 = 44;
const CATCHES: i64 = 46;
const SPECIAL: i64 = 54;
/// Ki that hovering takes in a frame.
pub const HOVER_KI: f64 = 0.14;

/// Of a hit: does it move in this frame, or still stand there?
fn moves(one: &impl Actor) -> bool {
    let left = one.stop();
    if left <= 0 {
        return true;
    }
    one.set_stop(left - 1);
    if left > 1 {
        return false;
    }
    one.stops_again();
    true
}

/// The special move that the buttons, or its computer, ask for.
fn asked_move(one: &impl Actor, buttons: u32, moves: bool) -> Option<i64> {
    if !one.is_computer() {
        one.read(if one.is_held() { 0 } else { buttons });
        return one.commanded();
    }
    one.computer_rests();
    if moves {
        one.read(one.computer_holds()); // 0x1CF004
    }
    one.computer_orders()
}

/// May one bat blasts back now (0x4A0C50)? Out of a guard it needs a skill.
fn may_catch(one: &impl Actor) -> bool {
    one.asks_to_catch()
        && match one.state() {
            0..=17 | 39 | 43 | 45 | 52 | 55 | 67..=78 => true,
            GUARDED => one.card_knows("switch guard"),
            _ => false,
        }
        && one.stance() != AIR
}

pub fn step(one: &impl Actor, buttons: u32) {
    one.begins_frame();
    let moves = moves(one);
    let later = one.has_later();
    if later && one.stop() <= 0 {
        one.enter_kept(); // 0x1CEF54
    }
    let place = asked_move(one, buttons, moves);
    if moves {
        one.count_escapes(); // 0x1F1450
    }
    one.forget_touched();
    let begins = place.filter(|_| !later && !one.has_later());
    if let Some(place) = begins {
        one.enter_later_with(SPECIAL, place);
    }
    one.set_reversal(false);
    let catches = begins.is_none() && may_catch(one);
    if catches {
        one.enter(CATCHES);
    }
    let mut fell = false;
    if one.stance() == HOVERING {
        one.pay(HOVER_KI, KI_WAIT);
        // 0x4A0C70
        fell = matches!(one.state(), 0..=8 | 43 | 45 | 52 | 55) && one.ki() <= 0.0;
    }
    if fell {
        one.enter(FALL);
    } else if !catches && !later && begins.is_none() {
        states::choose(one);
    }
    if moves {
        one.count_changes(); // 0x2F1340
        states::update(one);
    }
    one.recover(one.card_part("recovery"));
    if one.stance() != AIR {
        one.stands_here();
    }
}

/// 0x1CEBB0: when everybody has moved.
pub fn look(one: &impl Actor) {
    if let Some((state, with)) = one.wanted() {
        let after = one.take_after();
        one.enter_with(state, with);
        if after != 0 {
            one.set_ungrabbed(after);
        }
    }
    if one.stop() <= 0 {
        one.count_safe(); // 0x1D2DB0
    }
    one.remembers_place();
    let ahead = if one.has_opponent() {
        let way = one.mover().to(one.opponent().0.position);
        let ahead = one.ahead();
        total((0..3).map(|axis| ahead[axis] * way[axis]))
    } else {
        0.0
    };
    one.set_away((ahead < 0.0) != one.is_mirrored());
}
