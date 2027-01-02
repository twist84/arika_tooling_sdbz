//! What a match does around its rounds, after the EU-beta ELF: where the two
//! begin, whose Start leaves a scene, when it may be paused, and what follows a
//! match of a game.
use crate::rounds::{Phase, Rounds, Winner};
use crate::space::length;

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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::rounds::Kind;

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
