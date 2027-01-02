//! What a match does around its rounds, after the EU-beta ELF: where the two
//! begin, whose Start leaves a scene, when it may be paused, and what follows a
//! match of a game.
use crate::rounds::{Phase, Rounds, Winner};
use crate::space::{length, Point};

/// Hits that do nothing to the stage (0x2AE264), nor these to anybody
/// (0x2ADBCC).
const NO_STAGE: i64 = 0x4000D00;
const NEITHER: i64 = 0x1000000;
/// Things that one blow meets (0x1D0090).
pub const MOST_THINGS: usize = 4;

/// How far from the middle of its line each begins.
pub const START_APART: f64 = 15.0;

/// 0x23AC90: to both sides of the middle of a line.
pub fn places(line: [f64; 4]) -> [[f64; 2]; 2] {
    let (x, z) = ((line[0] + line[2]) / 2.0, (line[1] + line[3]) / 2.0);
    let (dx, dz) = (line[2] - line[0], line[3] - line[1]);
    let long = match length(&[dx, dz]) {
        0.0 => 1.0,
        long => long,
    };
    [-START_APART, START_APART].map(|way| [x + dx / long * way, z + dz / long * way])
}

/// 0x3E42D0, 0x3F8D00: does Start of either leave the scene?
///
/// When both are somebody's, both leave the look at the stage, and each its own
/// entrance; who plays alone leaves them all.
pub fn skips(both: bool, whose: Option<usize>, starts: [bool; 2]) -> bool {
    let counts = |who| !both || whose.is_none_or(|whose| whose == who);
    (0..2).any(|who| starts[who] && counts(who))
}

/// May it be paused? Not in a scene, nor once it is won.
pub fn pauses(is_busy: bool, rounds: &Rounds) -> bool {
    !is_busy && !matches!(rounds.phase, Phase::Cheer | Phase::Leave)
}

/// What follows a match of a game.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Follows {
    /// It is not over.
    Nothing,
    /// The last picture stays behind the results.
    Results,
    /// It was lost, and was not rated: it is given up.
    GivesUp,
    /// It was lost: does it go on?
    Asks,
    /// It was won, and the next opponent comes.
    Won,
    /// It was won, but the fade is not over.
    Waits,
}

/// 0x3E75D0, 0x3EA0C0 (app 28), 0x3E7774
pub fn follows(rounds: &Rounds, is_rated: bool) -> Follows {
    if rounds.phase != Phase::Leave {
        return Follows::Nothing;
    }
    if rounds.stays() {
        return Follows::Results;
    }
    match rounds.ended {
        Some(Winner::Fighter(1)) if is_rated => Follows::Asks,
        Some(Winner::Fighter(1)) => Follows::GivesUp,
        Some(Winner::Fighter(0)) if rounds.next => Follows::Won,
        Some(Winner::Fighter(0)) => Follows::Waits,
        _ => Follows::Nothing,
    }
}

/// 0x2ADCE0, 0x2AE460: does a blow meet the other's blow, not its body?
pub fn parries(flags: i64) -> bool {
    flags & crate::hits::PARRIES != 0
}

/// A blow of a fighter, and the stage around it.
pub trait Smashes {
    /// What breaks: which one it is.
    type Thing: PartialEq;

    /// The balls of the blow.
    fn balls(&self) -> Vec<(Point, f64)>;
    /// Where its left hand is.
    fn hand(&self) -> Point;
    /// What breaks between the middle of a ball and the hand, and where.
    fn meets(&self, middle: Point, hand: Point, radius: f64) -> Vec<(Option<Self::Thing>, Point)>;
    /// What the blow met already.
    fn met(&self) -> Vec<Self::Thing>;
    /// It meets this one at a spot, on its way.
    fn breaks(&self, thing: Self::Thing, spot: Point, way: Point);
}

/// 0x2AE200: a blow meets things that break, each once, and no more than
/// `MOST_THINGS`. Each of its balls is swept to the left hand.
pub fn smash<S: Smashes>(blow: &S, flags: i64, angle: f64) {
    if flags & (NO_STAGE | NEITHER) != 0 {
        return;
    }
    let (mut met, mut hand) = (blow.met(), None);
    for (middle, radius) in blow.balls() {
        let hand = *hand.get_or_insert_with(|| blow.hand());
        for (thing, spot) in blow.meets(middle, hand, radius) {
            if met.len() >= MOST_THINGS {
                return;
            }
            let Some(thing) = thing.filter(|thing| !met.contains(thing)) else {
                continue;
            };
            blow.breaks(thing, spot, [angle.sin(), 0.0, angle.cos()]);
            met = blow.met();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::rounds::Kind;

    /// Two balls, which meet the things of their numbers, some twice.
    struct Crates(std::cell::RefCell<Vec<i64>>);

    impl Smashes for Crates {
        type Thing = i64;

        fn balls(&self) -> Vec<(Point, f64)> {
            vec![([0.0; 3], 1.0), ([1.0; 3], 1.0)]
        }
        fn hand(&self) -> Point {
            [0.0; 3]
        }
        fn meets(&self, middle: Point, _: Point, _: f64) -> Vec<(Option<i64>, Point)> {
            let things = if middle[0] == 0.0 {
                vec![1, 2, 2]
            } else {
                vec![2, 3, 4, 5]
            };
            let mut all: Vec<_> = things.into_iter().map(|one| (Some(one), middle)).collect();
            all.insert(1, (None, middle));
            all
        }
        fn met(&self) -> Vec<i64> {
            self.0.borrow().clone()
        }
        fn breaks(&self, thing: i64, _: Point, _: Point) {
            self.0.borrow_mut().push(thing);
        }
    }

    #[test]
    fn a_blow_breaks_each_thing_once_and_no_more_than_four() {
        let crates = Crates(Default::default());
        smash(&crates, 0, 0.0);
        assert_eq!(crates.met(), [1, 2, 3, 4]);
        let crates = Crates(Default::default());
        smash(&crates, NEITHER, 0.0);
        assert!(crates.met().is_empty());
    }

    #[test]
    fn some_blows_meet_blows() {
        assert!(parries(0x400) && parries(0x800) && !parries(0x1000));
    }

    #[test]
    fn both_begin_on_the_line() {
        assert_eq!(places([0.0, 0.0, 0.0, 40.0]), [[0.0, 5.0], [0.0, 35.0]]);
        assert_eq!(places([3.0, 4.0, 3.0, 4.0]), [[3.0, 4.0]; 2]);
    }

    #[test]
    fn whose_start_leaves_a_scene() {
        let all = |both, whose| {
            [[true, false], [false, true], [false; 2]].map(|starts| skips(both, whose, starts))
        };
        assert_eq!(all(true, None), [true, true, false]);
        assert_eq!(all(true, Some(0)), [true, false, false]);
        assert_eq!(all(true, Some(1)), [false, true, false]);
        assert_eq!(all(false, Some(1)), [true, true, false]);
    }

    #[test]
    fn what_follows_a_match() {
        let mut rounds = Rounds::new(Kind::Match, None, 1, (false, false));
        assert_eq!(follows(&rounds, true), Follows::Nothing);
        assert!(pauses(false, &rounds) && !pauses(true, &rounds));
        rounds.go(Phase::Leave);
        assert!(!pauses(false, &rounds));
        for (ended, next, rated, what) in [
            (1, false, true, Follows::Asks),
            (1, false, false, Follows::GivesUp),
            (0, true, true, Follows::Won),
            (0, false, true, Follows::Waits),
        ] {
            (rounds.ended, rounds.next) = (Some(Winner::Fighter(ended)), next);
            assert_eq!(follows(&rounds, rated), what);
        }
        rounds.ended = Some(Winner::Nobody);
        assert_eq!(follows(&rounds, true), Follows::Nothing);
        // A draw has no results.
        (rounds.has_results, rounds.wins) = (true, [1, 1]);
        assert_eq!(follows(&rounds, true), Follows::Nothing);
        rounds.wins = [1, 0];
        assert_eq!(follows(&rounds, true), Follows::Results);
    }
}
