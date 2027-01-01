//! The strings of blows of the fighters, from their classes in the game.
//!
//! `blows.rs` plays them and has those that need more than this.
use crate::buttons::{HEAVY, LIGHT};

/// A frame that none reaches.
pub const ANY: i64 = 999;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Next {
    Blow(usize),
    /// The special move that a string may end with (0x321574).
    Afterimage,
}

/// What to play: an action, added to 100 on the ground and to 400 in the air,
/// the place in it, and the blend. The first blow plays already.
pub type Plays = Option<(i64, usize, f64)>;
/// From which frame, up to before which, a list of buttons, how many of them,
/// and what follows.
pub type Link = (i64, i64, usize, usize, Next);
/// What it plays, after which frame it is over on the ground and while it
/// hovers (None: with its action), and what may follow.
pub type Blow = (Plays, Option<(i64, i64)>, &'static [Link]);

#[derive(Clone, Copy, Debug)]
pub struct String {
    /// The buttons that are counted, in the order of each list.
    pub lists: &'static [&'static [u32]],
    pub blows: &'static [Blow],
    /// In the air with the blows of the ground.
    pub low: bool,
    /// Without the way of the motion, until the next blow.
    pub still: bool,
    /// How a frame goes when it is not advance, look for the next blow, turn
    /// and move. Late: turn and move come before the look, and a new blow only
    /// advances.
    pub late: bool,
    /// Only the turn comes before the look.
    pub early: bool,
    /// A new blow does not turn.
    pub stiff: bool,
    /// Nothing turns.
    pub fixed: bool,
    /// A blow with a last frame may also end with its action.
    pub either: bool,
}

const PLAIN: String = String {
    lists: &[],
    blows: &[],
    low: false,
    still: false,
    late: false,
    early: false,
    stiff: false,
    fixed: false,
    either: false,
};

const C2: &[Blow] = &[
    (
        None,
        None,
        &[(6, 15, 0, 1, Next::Blow(1)), (6, 15, 1, 1, Next::Blow(3))],
    ),
    (Some((115, 0, 0.17)), None, &[(12, 24, 0, 2, Next::Blow(2))]),
    (Some((115, 1, 0.17)), Some((36, 36)), &[]),
    (
        Some((116, 0, 0.17)),
        None,
        &[(18, 25, 1, 2, Next::Blow(4)), (14, 25, 2, 2, Next::Blow(5))],
    ),
    (Some((116, 1, 0.17)), Some((52, 52)), &[]),
    (Some((116, 2, 0.17)), Some((34, 34)), &[]),
];
const C3_LIGHT: &[Blow] = &[
    (None, None, &[(8, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((115, 0, 0.17)),
        Some((29, 29)),
        &[(14, ANY, 0, 2, Next::Blow(2))],
    ),
    (Some((115, 1, 0.17)), None, &[]),
];
const C3_HEAVY: &[Blow] = &[
    (None, None, &[(21, 39, 0, 1, Next::Blow(1))]),
    (
        Some((116, 0, 0.02)),
        Some((35, 35)),
        &[(17, 35, 0, 2, Next::Blow(2))],
    ),
    (Some((116, 1, 0.02)), None, &[]),
];
const C4_HEAVY: &[Blow] = &[
    (None, Some((35, 35)), &[(15, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((116, 0, 1.0 / 15.0)),
        Some((27, 27)),
        &[
            (16, ANY, 0, 2, Next::Blow(2)),
            (16, ANY, 1, 2, Next::Afterimage),
        ],
    ),
    (Some((116, 1, 0.05)), Some((46, 46)), &[]),
];
const C5_LIGHT: &[Blow] = &[
    (None, Some((18, 18)), &[(6, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((116, 0, 1.0 / 30.0)),
        Some((25, 25)),
        &[(12, 14, 0, 2, Next::Blow(2))],
    ),
    (Some((116, 1, 0.02)), Some((45, 45)), &[]),
];
const C5_HEAVY: &[Blow] = &[
    (None, Some((37, 37)), &[(12, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((115, 0, 1.0 / 15.0)),
        Some((38, 38)),
        &[(15, ANY, 0, 2, Next::Blow(2))],
    ),
    (Some((115, 1, 0.02)), Some((44, 42)), &[]),
];
const C9_LIGHT: &[Blow] = &[
    (
        None,
        None,
        &[(7, ANY, 0, 1, Next::Blow(1)), (7, ANY, 1, 1, Next::Blow(4))],
    ),
    (
        Some((115, 0, 0.02)),
        None,
        &[(13, ANY, 0, 2, Next::Blow(2))],
    ),
    (
        Some((115, 1, 0.02)),
        None,
        &[(14, ANY, 0, 3, Next::Blow(3))],
    ),
    (Some((115, 2, 0.02)), Some((35, 35)), &[]),
    (
        Some((116, 0, 0.02)),
        None,
        &[(13, 33, 1, 2, Next::Blow(5)), (13, 33, 2, 2, Next::Blow(6))],
    ),
    (Some((116, 2, 0.02)), Some((41, 41)), &[]),
    (Some((116, 1, 0.02)), Some((40, 40)), &[]),
];
const C10_LIGHT: &[Blow] = &[
    (None, Some((17, 17)), &[(6, 15, 0, 1, Next::Blow(1))]),
    (Some((115, 0, 0.02)), None, &[(11, 25, 0, 1, Next::Blow(2))]),
    (Some((115, 2, 0.02)), Some((33, 33)), &[]),
];
const C10_HEAVY: &[Blow] = &[
    (None, None, &[(26, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((116, 0, 0.02)),
        None,
        &[(15, 23, 0, 2, Next::Blow(2)), (15, 23, 1, 2, Next::Blow(3))],
    ),
    (Some((116, 1, 0.02)), None, &[]),
    (Some((116, 2, 0.02)), None, &[]),
];
const C22_LIGHT: &[Blow] = &[
    (None, Some((16, 16)), &[(6, 100, 0, 1, Next::Blow(1))]),
    (
        Some((115, 0, 0.02)),
        Some((44, 44)),
        &[(23, 100, 0, 2, Next::Blow(2))],
    ),
    (Some((115, 2, 0.02)), None, &[]),
];
const C23_LIGHT: &[Blow] = &[
    (None, Some((18, 18)), &[(5, 19, 0, 1, Next::Blow(1))]),
    (
        Some((115, 0, 0.02)),
        Some((34, 34)),
        &[(10, 29, 0, 2, Next::Blow(2))],
    ),
    (Some((115, 1, 1.0 / 30.0)), Some((40, 40)), &[]),
];
const C23_HEAVY: &[Blow] = &[
    (None, Some((42, 42)), &[(14, ANY, 0, 1, Next::Blow(1))]),
    (Some((116, 0, 1.0 / 12.0)), Some((58, 58)), &[]),
];
const C24: &[Blow] = &[
    (
        None,
        None,
        &[(5, 13, 0, 1, Next::Blow(1)), (5, 13, 2, 1, Next::Blow(5))],
    ),
    (
        Some((115, 0, 0.02)),
        None,
        &[(11, 22, 0, 2, Next::Blow(2)), (11, 22, 1, 2, Next::Blow(4))],
    ),
    (Some((115, 1, 0.0)), None, &[(12, 23, 0, 3, Next::Blow(3))]),
    (Some((115, 2, 0.02)), Some((36, 36)), &[]),
    (Some((115, 3, 0.02)), Some((36, 36)), &[]),
    (
        Some((116, 0, 0.0)),
        None,
        &[(24, 33, 2, 2, Next::Blow(6)), (24, 33, 3, 2, Next::Blow(7))],
    ),
    (Some((116, 1, 0.02)), Some((52, 52)), &[]),
    (Some((116, 2, 0.02)), Some((34, 34)), &[]),
];
const C26_LIGHT: &[Blow] = &[
    (None, Some((19, 19)), &[(6, ANY, 0, 1, Next::Blow(1))]),
    (
        Some((115, 0, 0.05)),
        Some((26, 26)),
        &[
            (10, ANY, 0, 2, Next::Blow(2)),
            (10, ANY, 1, 2, Next::Blow(3)),
        ],
    ),
    (Some((115, 1, 0.05)), None, &[]),
    (Some((115, 2, 1.0 / 15.0)), Some((62, 62)), &[]),
];
const C28: &[Blow] = &[
    (
        None,
        None,
        &[(5, 13, 0, 1, Next::Blow(1)), (5, 13, 2, 1, Next::Blow(5))],
    ),
    (
        Some((115, 0, 0.02)),
        None,
        &[(11, 22, 0, 2, Next::Blow(2)), (11, 22, 1, 2, Next::Blow(4))],
    ),
    (Some((115, 1, 0.0)), None, &[(12, 23, 0, 3, Next::Blow(3))]),
    (Some((115, 2, 0.02)), Some((36, 36)), &[]),
    (Some((115, 3, 0.02)), Some((36, 36)), &[]),
    (Some((116, 0, 0.0)), None, &[(13, 15, 2, 2, Next::Blow(6))]),
    (Some((116, 1, 0.02)), None, &[]),
];

/// Of a fighter, light or heavy.
pub fn string(number: i64, heavy: bool) -> Option<String> {
    Some(match (number, heavy) {
        (2, false) | (29, false) => String {
            lists: &[&[LIGHT, HEAVY], &[HEAVY, HEAVY], &[HEAVY, LIGHT]],
            blows: C2,
            low: true,
            ..PLAIN
        },
        (3, false) | (30, false) => String {
            lists: &[&[LIGHT, HEAVY]],
            blows: C3_LIGHT,
            still: true,
            ..PLAIN
        },
        (3, true) | (30, true) => String {
            lists: &[&[HEAVY, HEAVY]],
            blows: C3_HEAVY,
            fixed: true,
            ..PLAIN
        },
        (4, true) => String {
            lists: &[&[HEAVY, HEAVY], &[HEAVY, LIGHT]],
            blows: C4_HEAVY,
            ..PLAIN
        },
        (5, false) | (27, false) => String {
            lists: &[&[LIGHT, HEAVY]],
            blows: C5_LIGHT,
            ..PLAIN
        },
        (5, true) => String {
            lists: &[&[HEAVY, HEAVY]],
            blows: C5_HEAVY,
            ..PLAIN
        },
        (9, false) | (11, false) => String {
            lists: &[&[LIGHT, HEAVY, HEAVY], &[HEAVY, HEAVY], &[HEAVY, LIGHT]],
            blows: C9_LIGHT,
            ..PLAIN
        },
        (10, false) => String {
            lists: &[&[HEAVY]],
            blows: C10_LIGHT,
            stiff: true,
            ..PLAIN
        },
        (10, true) => String {
            lists: &[&[HEAVY, LIGHT], &[HEAVY, HEAVY]],
            blows: C10_HEAVY,
            stiff: true,
            ..PLAIN
        },
        (22, false) => String {
            lists: &[&[HEAVY, HEAVY]],
            blows: C22_LIGHT,
            ..PLAIN
        },
        (23, false) => String {
            lists: &[&[LIGHT, HEAVY]],
            blows: C23_LIGHT,
            ..PLAIN
        },
        (23, true) => String {
            lists: &[&[HEAVY]],
            blows: C23_HEAVY,
            ..PLAIN
        },
        (24, false) | (25, false) => String {
            lists: &[
                &[LIGHT, HEAVY, HEAVY],
                &[LIGHT, LIGHT],
                &[HEAVY, HEAVY],
                &[HEAVY, LIGHT],
            ],
            blows: C24,
            late: true,
            ..PLAIN
        },
        (26, false) => String {
            lists: &[&[HEAVY, HEAVY], &[HEAVY, LIGHT]],
            blows: C26_LIGHT,
            early: true,
            ..PLAIN
        },
        (28, false) => String {
            lists: &[&[LIGHT, HEAVY, HEAVY], &[LIGHT, LIGHT], &[HEAVY, HEAVY]],
            blows: C28,
            late: true,
            either: true,
            ..PLAIN
        },
        _ => return None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_string_leads_somewhere() {
        let keys = (1..31).flat_map(|number| [(number, false), (number, true)]);
        let strings: Vec<_> = keys
            .filter_map(|(number, heavy)| string(number, heavy))
            .collect();
        assert_eq!(strings.len(), 21);
        for string in strings {
            for (_, _, links) in string.blows {
                for &(first, last, which, count, next) in *links {
                    assert!(first < last && count <= string.lists[which].len());
                    if let Next::Blow(next) = next {
                        assert!(string.blows[next].0.is_some());
                    }
                }
            }
        }
    }
}
