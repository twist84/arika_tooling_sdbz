//! Z Survivor, after the EU-beta ELF: its points and ranks, who meets the
//! last opponent, and what the seven balls of the wheel offer and give.

pub const OPPONENTS: i64 = 10;
/// 0x4B24C0: one in three.
pub const STRONG: [i64; 3] = [2, 5, 8];
pub const HEALTH: i64 = 250;
pub const MOST_SUPER: i64 = 240;
pub const MOST_POINTS: i64 = 499;
const FOR_WINNING: i64 = 15;
const FOR_TIME: i64 = 50;
/// Points for each (0x22D450).
const A_HIT: i64 = -3;
const A_SUPER: i64 = 3;
const A_SPECIAL: i64 = 2;
/// The rank that the last one wants.
pub const BEST: i64 = 4;
/// Below so many points, which rank (0x483D50).
pub const RANKS: [(i64, i64); 5] = [(100, 0), (200, 1), (300, 2), (400, 3), (500, 4)];
/// What a prize does, by its number (0x22D1B0): the share of all health, of
/// the super gauge, and shares of attack and defence.
pub const HEALTHS: [(i64, f64); 3] = [(14, 0.2), (15, 0.5), (16, 1.0)];
/// 0x483D88
pub const SUPERS: [(i64, i64); 3] = [(8, 80), (9, 160), (10, 240)];
pub const POWERS: [(i64, (f64, f64)); 6] = [
    (3, (0.1, 0.0)),
    (4, (0.15, 0.0)),
    (5, (0.2, 0.0)),
    (11, (0.0, 0.1)),
    (12, (0.0, 0.15)),
    (13, (0.0, 0.2)),
];

type Wheel = &'static [(i64, i64)];

/// By rank, for each ball: below what of a hundred, which prize (0x483C30).
pub const WHEELS: [[Wheel; 7]; 5] = [
    [
        &[(1, 2), (5, 1), (100, 0)],
        &[(1, 5), (5, 4), (100, 3)],
        &[(20, 7), (100, 6)],
        &[(10, 10), (40, 9), (100, 8)],
        &[(1, 13), (5, 12), (100, 11)],
        &[(5, 16), (35, 15), (100, 14)],
        &[(20, 18), (100, 17)],
    ],
    [
        &[(2, 2), (30, 1), (100, 0)],
        &[(2, 5), (30, 4), (100, 3)],
        &[(30, 7), (100, 6)],
        &[(15, 10), (55, 9), (100, 8)],
        &[(2, 13), (30, 12), (100, 11)],
        &[(10, 16), (50, 15), (100, 14)],
        &[(30, 18), (100, 17)],
    ],
    [
        &[(5, 2), (40, 1), (100, 0)],
        &[(5, 5), (40, 4), (100, 3)],
        &[(40, 7), (100, 6)],
        &[(25, 10), (75, 9), (100, 8)],
        &[(5, 13), (40, 12), (100, 11)],
        &[(15, 16), (65, 15), (100, 14)],
        &[(40, 18), (100, 17)],
    ],
    [
        &[(10, 2), (60, 1), (100, 0)],
        &[(10, 5), (60, 4), (100, 3)],
        &[(50, 7), (100, 6)],
        &[(25, 10), (85, 9), (100, 8)],
        &[(10, 13), (60, 12), (100, 11)],
        &[(20, 16), (80, 15), (100, 14)],
        &[(50, 18), (100, 17)],
    ],
    [
        &[(20, 2), (75, 1), (100, 0)],
        &[(20, 5), (75, 4), (100, 3)],
        &[(60, 7), (100, 6)],
        &[(30, 10), (95, 9), (100, 8)],
        &[(25, 13), (80, 12), (100, 11)],
        &[(25, 16), (90, 15), (100, 14)],
        &[(60, 18), (100, 17)],
    ],
];

fn below(table: &[(i64, i64)], value: i64) -> Option<i64> {
    table
        .iter()
        .find(|(most, _)| value < *most)
        .map(|(_, one)| *one)
}

/// 0x22D500: from 0 to 4.
pub fn rank(points: i64) -> Option<i64> {
    below(&RANKS, points)
}

/// Is this the last opponent?
pub fn is_last(place: i64) -> bool {
    place == OPPONENTS - 1
}

/// 0x3EBB30, 0x3E7738: the last one has to be accepted.
pub fn is_over(place: i64, accepted: bool) -> bool {
    place >= OPPONENTS || is_last(place) && !accepted
}

/// 0x22D2D0: only who was of the best rank meets the last one.
pub fn offers(place: i64, before: i64) -> bool {
    is_last(place) && rank(before).is_some_and(|rank| rank >= BEST)
}

pub fn is_stronger(place: i64) -> bool {
    STRONG.contains(&place)
}

/// What gives and takes points in a match.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Counted {
    pub hits: i64,
    pub supers: i64,
    pub specials: i64,
}

/// 0x22CED0, 0x22D450: after a victory, by the seconds left, if the match
/// had a limit.
pub fn points(before: i64, counted: Counted, left: Option<i64>, limit: i64) -> i64 {
    let mut points = FOR_WINNING + FOR_TIME - left.map_or(0, |left| limit - left);
    points += A_HIT * counted.hits + A_SUPER * counted.supers + A_SPECIAL * counted.specials;
    (before + points).clamp(0, MOST_POINTS)
}

/// 0x354E30, 0x22CC10: what the seven balls offer, each by a chance below a
/// hundred. Before a stronger one they are a rank better.
pub fn prizes(rank: i64, stronger: bool, mut chance: impl FnMut() -> i64) -> Vec<i64> {
    let rank = BEST.min(rank + stronger as i64) as usize;
    WHEELS[rank]
        .iter()
        .map(|wheel| below(wheel, chance()).unwrap_or(0))
        .collect()
}

/// What is carried from match to match.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Kept {
    pub health: i64,
    pub super_gauge: i64,
    /// Shares of more attack, and of less damage.
    pub power: f64,
    pub tough: f64,
}

fn of<T: Copy>(table: &[(i64, T)], key: i64) -> Option<T> {
    table
        .iter()
        .find(|(one, _)| *one == key)
        .map(|(_, value)| *value)
}

/// 0x22D1B0: what a prize gives to who plays.
pub fn take(kept: &mut Kept, prize: i64) {
    if let Some(share) = of(&HEALTHS, prize) {
        kept.health = HEALTH.min(kept.health + (HEALTH as f64 * share) as i64);
    } else if let Some(more) = of(&SUPERS, prize) {
        kept.super_gauge = MOST_SUPER.min(kept.super_gauge + more);
    } else if let Some((more, tough)) = of(&POWERS, prize) {
        kept.power += more;
        kept.tough += tough;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn points_and_ranks() {
        let counted = Counted {
            hits: 2,
            supers: 1,
            specials: 3,
        };
        assert_eq!(points(0, counted, Some(40), 60), 15 + 50 - 20 - 6 + 3 + 6);
        assert_eq!(points(490, counted, None, 60), MOST_POINTS);
        assert_eq!(
            (rank(99), rank(400), rank(499)),
            (Some(0), Some(4), Some(4))
        );
        assert!(offers(9, 400) && !offers(9, 399) && !offers(8, 499));
        assert!(is_over(9, false) && !is_over(9, true) && is_over(10, true));
    }

    #[test]
    fn the_wheel_and_its_prizes() {
        assert_eq!(prizes(3, true, || 0), [2, 5, 7, 10, 13, 16, 18]);
        assert_eq!(prizes(0, false, || 99), [0, 3, 6, 8, 11, 14, 17]);
        let mut kept = Kept {
            health: 100,
            super_gauge: 200,
            ..Kept::default()
        };
        for prize in [16, 10, 12] {
            take(&mut kept, prize);
        }
        assert_eq!(
            kept,
            Kept {
                health: 250,
                super_gauge: 240,
                power: 0.0,
                tough: 0.15
            }
        );
    }
}
