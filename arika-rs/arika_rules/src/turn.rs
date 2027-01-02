//! One frame of a match, after the EU-beta ELF: what comes first, what waits
//! for what, and when the fighters move. The scenes, the stage and the words
//! are those of the match; here is only their order.

/// Start leaves a scene; it is not for the fighters.
pub const START: i64 = 0x10;
/// 0x2D51A8: how long all waits while somebody begins a super.
pub const STILL: i64 = 50;

/// What is shown instead of the fighters, or beside them.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Part {
    /// How it ended: nothing moves any more.
    Result,
    /// The last scene of the game.
    Finale,
    /// The scene before the match.
    Before,
    /// The scene after the match.
    After,
    /// Does it go on after a defeat?
    Asks,
    /// Both go to the other area.
    Leaves,
    /// It is still getting light.
    Dawn,
    /// Scouters read the cards.
    Scouters,
    /// What the cards learn from.
    Records,
    /// A match of a game.
    Run,
    /// Training, whose pages count.
    Training,
    /// The ruins, whose ground moves.
    Ruin,
    /// The planet, which turns.
    Planet,
}

/// What a fighter tells the match in a frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum News {
    /// It begins a super: all waits.
    Still,
    /// A camera of its own.
    Film(i64),
    /// The match goes on from there.
    Cut,
    /// So many frames are slow.
    Slow(i64),
}

/// A match, and what belongs to it.
pub trait Match {
    /// What was held in the frame before, and now.
    fn held(&self) -> [i64; 2];
    fn hold(&self, buttons: [i64; 2]);
    fn has(&self, part: Part) -> bool;

    /// The ball ring counts.
    fn ring(&self);
    /// 0x3E7A20: Start of somebody else; is the fight over?
    fn joins(&self, new: i64) -> bool;
    /// The last scene; does Start leave it?
    fn finale(&self, start: bool);
    /// The scene before the match; false once it was left.
    fn before(&self, new: [i64; 2]) -> bool;
    /// The scene after the match.
    fn after(&self);
    /// Whether it speaks, which the rounds wait for.
    fn speak(&self);
    fn ask(&self, new: i64);
    /// Both go to the other area.
    fn leave(&self);
    fn dawn(&self);

    /// 0x2D54B0: how long all still waits, and what rests meanwhile.
    fn still(&self) -> i64;
    fn set_still(&self, frames: i64);
    fn hush(&self);

    fn scout(&self);
    fn learn(&self, button: i64);
    fn rest(&self);

    /// Do the fighters move in this frame?
    fn moves(&self) -> bool;
    fn play(&self, buttons: [i64; 2]);
    fn leave_area(&self);
    fn turn(&self);
    fn crumble(&self);
    fn houses(&self);
    /// The clouds they ride, and how they shake the stage.
    fn ride(&self);
    fn roll_film(&self);
    fn news(&self, index: usize) -> Vec<News>;
    /// Does all wait while this one begins a super?
    fn stands_still(&self, index: usize) -> bool;
    fn film(&self, index: usize, which: Option<i64>);
    fn cut(&self, index: usize);
    fn slow(&self, frames: i64);
    fn planet(&self);

    /// What the rounds tell.
    fn slowed(&self) -> i64;
    fn fights(&self) -> bool;
    fn step_rounds(&self, moved: bool);
    fn is_next(&self) -> bool;
    fn is_elsewhere(&self) -> bool;
    fn cheers(&self) -> bool;
    fn lost_round(&self) -> bool;

    fn record(&self, moved: bool, ended: bool);
    /// 0x2D5220: the stage trembles as the last blow lands.
    fn knocked_out(&self);
    fn tremble(&self);
    fn age(&self);
    /// The rating of a game counts the frame.
    fn rate(&self);
    /// 0x3E75D0: what follows a match of a game, if anything.
    fn follows(&self) -> bool;
    fn lose_round(&self);
    fn begin(&self, lines: bool);
    /// 0x3E5160: the winner's scene.
    fn end(&self);
}

/// One frame; false when the fighters stood still, or began again.
pub fn step<M: Match>(it: &M, buttons: [i64; 2]) -> bool {
    let held = it.held();
    let new = [0, 1].map(|index| buttons[index] & !held[index]);
    it.hold(buttons);
    it.ring();
    let buttons = buttons.map(|one| one & !START);
    if it.has(Part::Result) || it.joins(new[1]) {
        return false;
    }
    if it.has(Part::Finale) {
        it.finale(new[0] & START != 0);
        return true;
    }
    if it.has(Part::Before) {
        return it.before(new);
    }
    if it.has(Part::After) {
        it.after();
        if it.has(Part::Asks) {
            it.ask(new[0]);
            return true;
        }
        it.speak();
        it.step_rounds(false);
        if !it.follows() && it.is_next() {
            it.begin(true);
        }
        return true;
    }
    if it.has(Part::Leaves) {
        it.leave();
        return true;
    }
    if it.has(Part::Dawn) {
        it.dawn();
    }
    let still = it.still();
    if still != 0 {
        it.set_still(still - 1);
        it.roll_film();
        it.hush();
        return true;
    }
    if it.has(Part::Scouters) {
        it.scout();
    }
    let moved = it.moves();
    if it.has(Part::Training) {
        it.learn(buttons[0]);
    }
    it.rest();
    if moved {
        fights(it, buttons);
    }
    if it.has(Part::Asks) {
        it.ask(new[0]);
        return moved;
    }
    let (slow, fought) = (it.slowed(), it.fights());
    it.step_rounds(moved);
    if it.has(Part::Records) {
        it.record(moved, fought && !it.fights());
    }
    if it.slowed() > slow {
        it.knocked_out();
    }
    it.tremble();
    it.age();
    if it.has(Part::Run) {
        if moved && !it.is_elsewhere() {
            it.rate();
        }
        if it.follows() {
            return moved;
        }
    }
    if it.is_next() {
        if it.has(Part::Run) && it.lost_round() {
            it.lose_round();
        }
        it.begin(false);
        return false;
    }
    if it.cheers() && it.is_elsewhere() {
        it.end();
    }
    moved
}

/// The fighters move, and the stage with them.
fn fights<M: Match>(it: &M, buttons: [i64; 2]) {
    it.play(buttons);
    it.leave_area();
    it.turn();
    if it.has(Part::Ruin) {
        it.crumble();
    }
    it.houses();
    it.ride();
    it.roll_film();
    for index in 0..2 {
        for news in it.news(index) {
            match news {
                News::Still if it.stands_still(index) => {
                    it.set_still(STILL);
                    it.film(index, None);
                }
                News::Film(which) => it.film(index, Some(which)),
                News::Cut => it.cut(index),
                News::Slow(frames) => it.slow(frames),
                News::Still => {}
            }
        }
    }
    if it.has(Part::Planet) {
        it.planet();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::RefCell;

    /// A match that writes down what is done to it.
    #[derive(Default)]
    struct Told {
        parts: Vec<Part>,
        news: Vec<News>,
        moves: bool,
        still: RefCell<i64>,
        done: RefCell<Vec<String>>,
    }

    impl Told {
        fn did(&self, what: &str) {
            self.done.borrow_mut().push(what.into());
        }
    }

    impl Match for Told {
        fn held(&self) -> [i64; 2] {
            [START, 0]
        }
        fn hold(&self, _: [i64; 2]) {}
        fn has(&self, part: Part) -> bool {
            self.parts.contains(&part)
        }
        fn ring(&self) {}
        fn joins(&self, _: i64) -> bool {
            false
        }
        fn finale(&self, start: bool) {
            self.did(&format!("finale {start}"));
        }
        fn before(&self, _: [i64; 2]) -> bool {
            self.did("before");
            true
        }
        fn after(&self) {
            self.did("after");
        }
        fn speak(&self) {}
        fn ask(&self, _: i64) {
            self.did("ask");
        }
        fn leave(&self) {
            self.did("leave");
        }
        fn dawn(&self) {
            self.did("dawn");
        }
        fn still(&self) -> i64 {
            *self.still.borrow()
        }
        fn set_still(&self, frames: i64) {
            *self.still.borrow_mut() = frames;
        }
        fn hush(&self) {
            self.did("hush");
        }
        fn scout(&self) {}
        fn learn(&self, _: i64) {}
        fn rest(&self) {}
        fn moves(&self) -> bool {
            self.moves
        }
        fn play(&self, _: [i64; 2]) {
            self.did("play");
        }
        fn leave_area(&self) {}
        fn turn(&self) {}
        fn crumble(&self) {}
        fn houses(&self) {}
        fn ride(&self) {}
        fn roll_film(&self) {}
        fn news(&self, index: usize) -> Vec<News> {
            if index == 0 {
                self.news.clone()
            } else {
                vec![]
            }
        }
        fn stands_still(&self, _: usize) -> bool {
            true
        }
        fn film(&self, index: usize, which: Option<i64>) {
            self.did(&format!("film {index} {which:?}"));
        }
        fn cut(&self, _: usize) {}
        fn slow(&self, frames: i64) {
            self.did(&format!("slow {frames}"));
        }
        fn planet(&self) {}
        fn slowed(&self) -> i64 {
            0
        }
        fn fights(&self) -> bool {
            true
        }
        fn step_rounds(&self, moved: bool) {
            self.did(&format!("rounds {moved}"));
        }
        fn is_next(&self) -> bool {
            false
        }
        fn is_elsewhere(&self) -> bool {
            false
        }
        fn cheers(&self) -> bool {
            false
        }
        fn lost_round(&self) -> bool {
            false
        }
        fn record(&self, _: bool, _: bool) {}
        fn knocked_out(&self) {}
        fn tremble(&self) {}
        fn age(&self) {}
        fn rate(&self) {}
        fn follows(&self) -> bool {
            false
        }
        fn lose_round(&self) {}
        fn begin(&self, _: bool) {}
        fn end(&self) {}
    }

    #[test]
    fn a_scene_comes_before_the_fighters() {
        let told = Told {
            parts: vec![Part::Finale, Part::Before],
            ..Told::default()
        };
        assert!(step(&told, [START, START]));
        assert_eq!(*told.done.borrow(), ["finale false"]);
    }

    #[test]
    fn all_waits_while_a_super_begins() {
        let told = Told {
            moves: true,
            news: vec![News::Still, News::Slow(3)],
            ..Told::default()
        };
        assert!(step(&told, [0; 2]));
        assert_eq!(
            *told.done.borrow(),
            ["play", "film 0 None", "slow 3", "rounds true"]
        );
        assert_eq!(told.still(), STILL);
        told.done.borrow_mut().clear();
        assert!(step(&told, [0; 2]));
        assert_eq!(*told.done.borrow(), ["hush"]);
        assert_eq!(told.still(), STILL - 1);
    }
}
