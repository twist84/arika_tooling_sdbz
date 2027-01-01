//! How the computer plays a fighter, after 0x1CA080 of the EU-beta ELF.
//!
//! It holds buttons like a player, but orders special moves by their number.
//! What it does is written in scripts of numbers. There are five kinds: what to
//! do, how to go on, how to get up, what to do about a blow or shot of the
//! opponent, and those that others call.
use std::sync::Arc;

use crate::buttons::{AHEAD, BACK, GUARD};
use crate::space::{distance, length, Point};

/// What a script adds to the number of a move.
const SPECIAL_ORDER: i64 = 237;
/// The five kinds.
pub const PLAIN: usize = 0;
pub const GOES_ON: usize = 1;
pub const GETS_UP: usize = 2;
pub const SEES: usize = 3;
pub const CALLS: usize = 4;
/// What a state allows.
const NOTICES: i64 = 1;
const WAITING: i64 = 2;
const ACTS: i64 = 4;
pub const GUARDS: i64 = 8;
const PRESSES: i64 = 0x10;
const ORDERS: i64 = 0x20;
const ASKS: i64 = 0x80;
const IN_A_BLOW: i64 = 0x100;
const WALKS: i64 = 0x200;
/// What it keeps in mind.
const AT_ONCE: i64 = 1;
const UNSEEING: i64 = 2;
const AFTER_PRESS: i64 = 0x10;
const AFTER_ORDER: i64 = 0x20;
const FORGOTTEN: i64 = 0x17A;
/// Steps of a script.
const WALK: i64 = 1;
const PRESS: i64 = 6;
const ORDER: i64 = 7;
const HOLD: i64 = 8;
const WAIT: i64 = 15;
const NOW_AND_THEN: i64 = 16;
const HOLD_GUARD: i64 = 17;
const END_PRESS: i64 = 19;
const END_ORDER: i64 = 21;
const ELSE: i64 = 22;
const END_IF: i64 = 23;
/// From here on a step asks whether it is skilled enough.
const IF_SKILLED: i64 = 24;
/// Steps of one frame.
const MOST_STEPS: usize = 31;
/// States of a fighter.
const HIT: i64 = 36;
const UP_AGAIN: i64 = 38;
const GUARDED: i64 = 44;
const GRABS: i64 = 49;
const HELD: i64 = 51;
const BLOW: i64 = 53;
const SPECIAL: i64 = 54;
/// Flags of hits that it does not look at.
const UNSEEN: i64 = 0x9000D00;
/// Its chances are of so many.
const SIDES: i64 = 32;

/// How many numbers a step has, with its own.
pub fn length_of(step: i64) -> usize {
    match step {
        WALK => 3,
        ORDER | 11 => 5,
        10 => 9,
        PRESS | HOLD | 9 | WAIT | NOW_AND_THEN | HOLD_GUARD | IF_SKILLED => 2,
        _ => 1,
    }
}

type Script = Arc<[i64]>;
type Row = Vec<i64>;

/// The numbers of a fighter, and those of all.
#[derive(Clone, Debug, Default)]
pub struct Tables {
    /// By kind.
    pub scripts: [Vec<Script>; 5],
    /// Which script: by danger; by rank and danger; to get up; by the height
    /// of what it sees. All by chance.
    pub choices: Vec<Row>,
    pub follow_choices: Vec<Vec<Row>>,
    pub rise_choices: Row,
    pub seen_choices: Vec<Row>,
    /// How often: by danger, and by skill.
    pub rise_chances: Row,
    pub seen_chances: Row,
    pub follow_chances: Row,
    pub guard_chances: Row,
    /// What each state allows.
    pub states: Row,
    /// Frames to wait by skill, and by how much less by chance.
    pub waits: Vec<Row>,
    pub sooner: Vec<Row>,
    /// The directions of walks.
    pub ways: Row,
    /// In danger: seconds left, and health.
    pub seconds_left: Row,
    pub health_left: Row,
    /// How it gets up, and is on its feet at once.
    pub rises: Row,
    pub escapes: Row,
}

fn at(row: &[i64], place: i64) -> i64 {
    let place = usize::try_from(place).ok();
    place
        .and_then(|place| row.get(place))
        .copied()
        .unwrap_or_default()
}

/// A hit that may come: of a blow, or of a shot that is somewhere.
#[derive(Clone, Debug)]
pub struct Danger<H> {
    /// Which one of all it is.
    pub hit: H,
    pub flags: i64,
    pub height: i64,
    /// So near it is seen, if it is a shot.
    pub near: f64,
}

/// The fighter that it plays.
pub trait Plays {
    type Hit: Clone + PartialEq;

    fn state(&self) -> i64;
    fn health(&self) -> i64;
    fn position(&self) -> Point;
    fn opponent_position(&self) -> Point;
    fn is_stopped(&self) -> bool;
    /// Its buttons do nothing.
    fn is_held(&self) -> bool;
    /// Its blow met something.
    fn has_connected(&self) -> bool;
    /// A wall stopped it, the opponent did, or how far that may be.
    fn is_walled(&self) -> bool;
    fn has_touched(&self) -> bool;
    fn is_farthest(&self) -> bool;
    fn stands(&self);
    /// What the blow of the opponent would do now, whatever its flags are.
    fn blow(&self) -> Option<Danger<Self::Hit>>;
    fn skill(&self) -> i64;
    /// A number below 0x8000.
    fn chance(&self) -> i64;
}

/// A script of one kind, and how far it is.
#[derive(Clone, Debug, Default)]
struct Plan {
    script: Option<Script>,
    at: usize,
}

impl Plan {
    fn step(&self) -> Option<i64> {
        self.script.as_ref()?.get(self.at).copied()
    }

    /// A number behind the step.
    fn given(&self, which: usize) -> i64 {
        let script = self.script.as_deref().unwrap_or_default();
        script.get(self.at + 1 + which).copied().unwrap_or_default()
    }

    /// 0x1C9350: to the step behind it.
    fn goes_on(&mut self) {
        self.at += self.step().map_or(1, length_of);
    }

    /// 0x1CA980: to the `ELSE` or `END_IF` that belongs to this one.
    fn pass(&mut self) {
        let mut deep = 1;
        while deep > 0 {
            self.goes_on();
            match self.step() {
                Some(END_IF) | None => deep -= 1,
                Some(ELSE) if deep == 1 => deep -= 1,
                Some(step) if step >= IF_SKILLED => deep += 1,
                Some(_) => {}
            }
        }
    }
}

/// How far what it does is.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Phase {
    /// A script has to be chosen.
    Chooses = 0,
    /// A step begins.
    Begins = 1,
    Runs = 2,
}

/// A special move: its number, which of its commands, and the buttons.
pub type Order = (i64, i64, i64);

#[derive(Clone, Debug)]
pub struct Computer<H> {
    tables: Arc<Tables>,
    /// Which of the ten opponents it is.
    rank: usize,
    plans: [Plan; 5],
    pub kind: usize,
    pub phase: Phase,
    pub step: i64,
    pub flags: i64,
    pub danger: usize,
    pub order: Option<Order>,
    pub buttons: u32,
    /// Its state in the frame before, and the hit that it has seen.
    before: Option<i64>,
    seen: Option<Danger<H>>,
    called: i64,
    pub caller: usize,
    /// Of a step: how many frames, and whether it still waits for a state.
    count: i64,
    waits: bool,
    /// Of a walk: its buttons, how far, how far it went, and where it is.
    way: u32,
    far: f64,
    gone: f64,
    place: [f64; 2],
    /// Of an order: which command, and its buttons.
    which: (i64, i64),
    /// The last question was answered with yes.
    yes: bool,
    seconds: f64,
}

impl<H: Clone + PartialEq> Computer<H> {
    pub fn new(tables: Arc<Tables>, rank: usize) -> Self {
        Self {
            tables,
            rank,
            plans: Default::default(),
            kind: PLAIN,
            phase: Phase::Chooses,
            step: 0,
            flags: 0,
            danger: 0,
            order: None,
            buttons: 0,
            before: None,
            seen: None,
            called: 0,
            caller: PLAIN,
            count: 0,
            waits: false,
            way: 0,
            far: 0.0,
            gone: 0.0,
            place: [0.0; 2],
            which: (0, 0),
            yes: false,
            seconds: f64::INFINITY,
        }
    }

    /// 0x1CA080: the buttons it holds now. `shots` of the opponent are with
    /// their places.
    pub fn step(
        &mut self,
        one: &impl Plays<Hit = H>,
        seconds: Option<f64>,
        shots: &[(Danger<H>, Point)],
    ) -> u32 {
        (self.order, self.buttons) = (None, 0);
        if matches!(one.state(), GUARDED | HELD | HIT) {
            self.turn_to(PLAIN);
            return 0;
        }
        if one.is_held() {
            return 0;
        }
        self.seconds = seconds.unwrap_or(f64::INFINITY);
        for _ in 0..MOST_STEPS {
            self.flags &= !AT_ONCE;
            if self.gets_up(one) {
                self.turn_to(GETS_UP);
            } else if self.sees(one, shots) {
                self.turn_to(SEES);
            }
            self.run(one);
            self.before = Some(one.state());
            if self.flags & AT_ONCE == 0 {
                break;
            }
        }
        self.buttons
    }

    fn allows(&self, one: &impl Plays, what: i64) -> bool {
        at(&self.tables.states, one.state()) & what != 0
    }

    // Which script.

    /// 0x1CA4E0: begin one of this kind.
    fn turn_to(&mut self, kind: usize) {
        (self.kind, self.phase) = (kind, Phase::Chooses);
    }

    /// 0x1CA470: go on with the one of this kind.
    fn back_to(&mut self, kind: usize) {
        (self.kind, self.phase) = (kind, Phase::Begins);
        self.flags &= !FORGOTTEN;
        if self.plans[kind].script.is_none() {
            self.turn_to(kind);
        }
    }

    /// 0x1CA230: is the danger another one now?
    fn look(&mut self, one: &impl Plays) -> bool {
        let (old, mut danger) = (self.danger, 3);
        let seconds = if self.seconds == f64::INFINITY {
            99
        } else {
            self.seconds as i64
        };
        let tables = &self.tables;
        while danger > 0
            && at(&tables.seconds_left, danger) < seconds
            && at(&tables.health_left, danger) < one.health()
        {
            danger -= 1;
        }
        self.danger = danger as usize;
        self.danger != old
    }

    /// 0x1C8CE0: something else than to stand, after it got up.
    fn gets_up(&self, one: &impl Plays) -> bool {
        self.allows(one, NOTICES)
            && self.flags & UNSEEING == 0
            && !one.is_stopped()
            && self.before == Some(UP_AGAIN)
            && one.state() != UP_AGAIN
            && dice(one, SIDES) < at(&self.tables.rise_chances, self.danger as i64)
    }

    /// 0x1C8F50: a new blow of the opponent, or a shot that is near.
    fn sees(&mut self, one: &impl Plays<Hit = H>, shots: &[(Danger<H>, Point)]) -> bool {
        let here = one.position();
        let close = |(shot, place): &&(Danger<H>, Point)| distance(*place, here) <= shot.near;
        let near = shots.iter().find(close).map(|(shot, _)| shot.clone());
        let is_near = near.is_some();
        let danger = near.or_else(|| one.blow().filter(|hit| hit.flags & UNSEEN == 0));
        let hit = |danger: &Option<Danger<H>>| danger.as_ref().map(|danger| danger.hit.clone());
        if hit(&danger) == hit(&self.seen) {
            return false;
        }
        self.seen = danger;
        if self.seen.is_none() {
            return false;
        }
        if self.kind == SEES {
            return true;
        }
        let mut chance = at(&self.tables.seen_chances, self.danger as i64);
        if is_near {
            chance = (2 * chance).min(SIDES - 1);
        }
        dice(one, SIDES) < chance
    }

    /// The script of a kind to begin with.
    fn choose(&mut self, one: &impl Plays) {
        self.flags &= !FORGOTTEN;
        let (tables, danger) = (self.tables.clone(), self.danger);
        let empty = Vec::new();
        let row = match self.kind {
            CALLS => None,
            PLAIN => tables.choices.get(danger),
            GOES_ON => tables
                .follow_choices
                .get(self.rank)
                .and_then(|rows| rows.get(danger)),
            GETS_UP => Some(&tables.rise_choices),
            _ => {
                let height = self.seen.as_ref().map_or(0, |seen| seen.height);
                let last = tables.seen_choices.len().saturating_sub(1);
                tables.seen_choices.get((height.max(0) as usize).min(last))
            }
        };
        let which = match self.kind {
            CALLS => self.called,
            _ => at(row.unwrap_or(&empty), dice(one, 16)),
        };
        let scripts = &tables.scripts[self.kind];
        let script = scripts.get(which.max(0) as usize).or(scripts.first());
        self.plans[self.kind] = Plan {
            script: script.cloned(),
            at: 0,
        };
        if self.kind == GETS_UP {
            one.stands();
        }
    }

    // Its steps.

    /// 0x1C94C0, 0x1C8AC0
    fn run(&mut self, one: &impl Plays) {
        if self.kind == PLAIN && self.phase != Phase::Runs && self.look(one) {
            self.phase = Phase::Chooses;
        }
        if self.phase == Phase::Chooses {
            self.choose(one);
        }
        let kind = self.kind;
        if self.phase != Phase::Runs {
            self.phase = Phase::Runs;
            self.step = self.plans[kind].step().unwrap_or_default();
            self.begin(one, kind);
        }
        if !self.goes(one, kind) {
            self.phase = Phase::Begins;
            self.next(one, kind);
        }
    }

    fn begin(&mut self, one: &impl Plays, kind: usize) {
        let given = |which| self.plans[kind].given(which);
        match self.step {
            WALK => {
                let (way, far) = (at(&self.tables.ways, given(0)), given(1) as f64 / 10.0);
                (self.waits, self.way, self.far) = (true, way as u32, far);
            }
            ORDER => (self.waits, self.which) = (true, (given(1), given(2))),
            NOW_AND_THEN => {
                let which = given(0).max(0) as usize; // 0x1C806C
                let row = |rows: &[Row], place| rows.get(which).map_or(0, |row| at(row, place));
                let most = row(&self.tables.waits, one.skill());
                let count = most - row(&self.tables.sooner, dice(one, 16));
                (self.waits, self.count) = (true, count);
            }
            WAIT | HOLD_GUARD => (self.waits, self.count) = (true, given(0)),
            _ => {}
        }
    }

    /// Is the step still going on?
    fn goes(&mut self, one: &impl Plays, kind: usize) -> bool {
        let given = self.plans[kind].given(0);
        match self.step {
            WALK => return self.walks(one),
            2..=5 | 9..=14 => return !self.allows(one, ACTS),
            PRESS => {
                if !self.may(one, PRESSES) {
                    return true;
                }
                self.buttons |= given as u32;
            }
            HOLD => self.buttons |= given as u32,
            ORDER => {
                // 0x1C6D20
                if self.waits {
                    if !self.may(one, ORDERS) {
                        return true;
                    }
                    self.waits = false;
                    self.order = Some((given - SPECIAL_ORDER, self.which.0, self.which.1));
                }
                return one.is_stopped();
            }
            WAIT | NOW_AND_THEN => {
                // 0x1C80E0, 0x1CA770
                if self.waits {
                    let what = if self.flags & (AFTER_PRESS | AFTER_ORDER) != 0 {
                        IN_A_BLOW
                    } else {
                        WAITING
                    };
                    if one.is_stopped() || !self.allows(one, what) {
                        return true;
                    }
                    self.waits = false;
                }
                if self.count > 0 {
                    self.count -= 1;
                    return true;
                }
            }
            HOLD_GUARD => {
                // 0x1C7670
                if self.waits {
                    if !self.allows(one, GUARDS) {
                        return true;
                    }
                    self.waits = false;
                }
                if self.count > 0 {
                    (self.buttons, self.count) = (GUARD, self.count - 1);
                    return true;
                }
            }
            step if step >= IF_SKILLED => {
                if !self.allows(one, ASKS) {
                    return true;
                }
                self.yes = one.skill() >= given;
            }
            _ => {}
        }
        false
    }

    /// 0x1CA640: press or order something now.
    ///
    /// What should follow a blow does so only when that has met something;
    /// else all of it is left out.
    fn may(&mut self, one: &impl Plays, what: i64) -> bool {
        if self.flags & (AFTER_PRESS | AFTER_ORDER) == 0 {
            return self.allows(one, what);
        }
        if !self.allows(one, IN_A_BLOW) {
            return false;
        }
        let strikes = matches!(one.state(), BLOW | SPECIAL);
        let after_order = self.flags & AFTER_ORDER != 0;
        if strikes {
            return !after_order || one.has_connected();
        }
        self.skip(one, if after_order { END_ORDER } else { END_PRESS });
        false
    }

    /// 0x1CA7D0
    fn skip(&mut self, one: &impl Plays, wanted: i64) {
        let kind = self.kind;
        while self.step != wanted {
            self.ends(self.step);
            self.plans[kind].goes_on();
            match self.plans[kind].step() {
                Some(step) => self.step = step,
                None => break,
            }
        }
        self.next(one, kind);
        self.step = self.plans[kind].step().unwrap_or_default();
    }

    /// What should follow a blow is over.
    fn ends(&mut self, step: i64) {
        match step {
            END_PRESS => self.flags &= !AFTER_PRESS,
            END_ORDER => self.flags &= !AFTER_ORDER,
            _ => {}
        }
    }

    /// 0x1C8290: until it is far enough, or something is in the way.
    fn walks(&mut self, one: &impl Plays) -> bool {
        let [x, _, z] = one.position();
        if self.waits {
            if !self.allows(one, WALKS) {
                return true;
            }
            (self.waits, self.place, self.gone) = (false, [x, z], 0.0);
        }
        self.buttons = self.way;
        self.gone += length(&[x - self.place[0], z - self.place[1]]);
        self.place = [x, z];
        let stopped = one.is_walled()
            || one.has_touched() && self.way & AHEAD != 0
            || one.is_farthest() && self.way & BACK != 0;
        if !stopped && self.gone < self.far || !self.allows(one, WALKS) {
            return true;
        }
        one.stands();
        self.flags |= AT_ONCE;
        false
    }

    /// What a step does at its end.
    fn next(&mut self, one: &impl Plays, kind: usize) {
        let step = self.step;
        let mut more = !matches!(step, 0 | WALK | PRESS | ORDER | HOLD);
        match step {
            9..=11 => {
                if let Some(which) = self.calls(one, kind, step) {
                    (self.called, self.caller) = (which, self.kind); // 0x1C8890
                    self.turn_to(CALLS);
                }
                self.plans[kind].goes_on();
            }
            ELSE => self.plans[kind].pass(), // 0x1C7130
            _ => {
                self.plans[kind].goes_on();
                match step {
                    2 => self.turn_to(PLAIN), // from the beginning
                    3 | 4 => {
                        // 0x1C7EF0
                        let chance = at(&self.tables.follow_chances, one.skill());
                        more = step == 3 || dice(one, SIDES) < chance;
                        if more {
                            self.turn_to(GOES_ON);
                        }
                    }
                    5 => {
                        // 0x1C7480
                        if self.kind == SEES {
                            self.seen = None; // 0x1C9340
                        }
                        self.back_to(PLAIN);
                    }
                    12 => self.back_to(self.caller), // 0x1C7390
                    13 => self.flags |= UNSEEING,
                    14 => self.flags &= !UNSEEING,
                    18 => self.flags |= AFTER_PRESS,
                    20 => self.flags |= AFTER_ORDER,
                    END_PRESS | END_ORDER => self.ends(step),
                    _ if step >= IF_SKILLED && !self.yes => {
                        self.plans[kind].pass();
                        self.plans[kind].goes_on();
                    }
                    _ => {}
                }
            }
        }
        if more {
            self.flags |= AT_ONCE;
        }
    }

    /// Which other script a step calls: a given one, one of four, or one by
    /// the distance, if any.
    fn calls(&self, one: &impl Plays, kind: usize, step: i64) -> Option<i64> {
        let plan = &self.plans[kind];
        match step {
            9 => Some(plan.given(0)),
            11 => Some(plan.given(dice(one, 4) as usize)),
            _ => {
                let (here, there) = (one.position(), one.opponent_position());
                let far = length(&[here[0] - there[0], here[2] - there[2]]);
                let near = (0..4).find(|&which| far <= plan.given(which) as f64);
                near.map(|which| plan.given(4 + which))
            }
        }
    }

    // What it decides without a script.

    /// 0x1CA310: is it lucky, when something meets it? It does not have to be
    /// while it is careful.
    pub fn guards(&self, one: &impl Plays, careful: bool) -> bool {
        self.allows(one, GUARDS) && (careful || self.is_lucky(one))
    }

    /// 0x1CA400
    pub fn is_lucky(&self, one: &impl Plays) -> bool {
        dice(one, SIDES) < at(&self.tables.guard_chances, one.skill())
    }

    /// 0x1DD254: the state in which it gets up.
    pub fn rises(&self, one: &impl Plays) -> i64 {
        if self.is_lucky(one) {
            at(&self.tables.rises, (one.chance() >> 5) % 10)
        } else {
            UP_AGAIN
        }
    }

    /// 0x1F485C: the state in which it is on its feet at once.
    pub fn escapes(&self, one: &impl Plays) -> i64 {
        if self.is_lucky(one) {
            at(&self.tables.escapes, (one.chance() >> 5) % 10)
        } else {
            80
        }
    }
}

/// Of 4, 16 or 32 sides.
fn dice(one: &impl Plays, sides: i64) -> i64 {
    one.chance() >> 5 & (sides - 1)
}

/// States in which the opponent has a blow to look at.
pub fn swings(state: i64) -> bool {
    matches!(state, 26 | 27 | GRABS | BLOW | SPECIAL)
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;

    use super::*;

    #[derive(Default)]
    struct Stands {
        state: Cell<i64>,
        health: i64,
        connected: bool,
        walled: bool,
        touched: bool,
        farthest: bool,
    }

    impl Plays for Stands {
        type Hit = i64;

        fn state(&self) -> i64 {
            self.state.get()
        }

        fn health(&self) -> i64 {
            self.health
        }

        fn position(&self) -> Point {
            [0.0; 3]
        }

        fn opponent_position(&self) -> Point {
            [30.0, 0.0, 0.0]
        }

        fn is_stopped(&self) -> bool {
            false
        }

        fn is_held(&self) -> bool {
            false
        }

        fn has_connected(&self) -> bool {
            self.connected
        }

        fn is_walled(&self) -> bool {
            self.walled
        }

        fn has_touched(&self) -> bool {
            self.touched
        }

        fn is_farthest(&self) -> bool {
            self.farthest
        }

        fn stands(&self) {
            self.state.set(0);
        }

        fn blow(&self) -> Option<Danger<i64>> {
            None
        }

        fn skill(&self) -> i64 {
            0
        }

        fn chance(&self) -> i64 {
            0
        }
    }

    fn plays(script: &[i64]) -> Computer<i64> {
        let tables = Tables {
            scripts: std::array::from_fn(|_| vec![script.into()]),
            choices: vec![vec![0; 16]; 4],
            states: vec![1023; 83],
            ways: vec![0, 6, 2, 10, 4, 0, 8],
            seconds_left: vec![60, 45, 30, 15],
            health_left: vec![200, 150, 100, 50],
            ..Tables::default()
        };
        Computer::new(Arc::new(tables), 0)
    }

    #[test]
    fn more_danger_with_less_health_and_time() {
        for (health, seconds, danger) in [
            (250, 60.0, 0),
            (150, 60.0, 1),
            (100, 60.0, 2),
            (50, 60.0, 3),
            (250, 45.0, 1),
            (250, 29.0, 2),
            (250, 15.0, 3),
            (250, f64::INFINITY, 0),
        ] {
            let one = Stands {
                health,
                ..Stands::default()
            };
            let mut computer = plays(&[2]);
            computer.seconds = seconds;
            computer.look(&one);
            assert_eq!(computer.danger, danger, "{health} {seconds}");
        }
    }

    #[test]
    fn a_walk_ends_where_something_is_in_the_way() {
        for (way, (walled, touched, farthest), goes) in [
            (6, (false, false, false), true),
            (6, (false, true, false), false),
            (4, (false, true, false), true),
            (4, (false, false, true), false),
            (6, (true, false, false), false),
        ] {
            let one = Stands {
                health: 250,
                walled,
                touched,
                farthest,
                ..Stands::default()
            };
            let mut computer = plays(&[WALK, way, 300, 2]);
            let buttons = computer.step(&one, Some(60.0), &[]);
            assert_eq!(buttons, if way == 6 { AHEAD } else { BACK });
            assert_eq!(computer.phase == Phase::Runs && computer.step == WALK, goes);
        }
    }

    #[test]
    fn what_should_follow_a_miss_is_left_out() {
        for (connected, buttons) in [(false, 0), (true, 0x100)] {
            let one = Stands {
                health: 250,
                connected,
                ..Stands::default()
            };
            one.state.set(BLOW);
            let mut computer = plays(&[20, PRESS, 0x100, END_ORDER, 5]);
            assert_eq!(computer.step(&one, Some(60.0), &[]), buttons);
        }
    }
}
