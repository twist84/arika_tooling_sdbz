//! What a match gives to a card, after 0x3E9B10 of the EU-beta ELF: the
//! experience and the ranks it turns into, power, wins and losses, and the
//! Dragon Balls and bonuses that are drawn.

pub const MOST_POWER: i64 = 999_999_999_999;
pub const MOST_COUNT: i64 = 99999;
/// 0x1ED660, 0x1ED6F0
const FOUGHT: i64 = 150;
const SPECIAL: i64 = 12;
const MANY_HITS: i64 = 126;
/// For winning so often in a row, and against somebody (0x47C2E0, 0x47C280).
const IN_A_ROW: [(i64, i64); 9] = [
    (10, 82),
    (9, 78),
    (8, 74),
    (6, 70),
    (5, 64),
    (4, 58),
    (3, 50),
    (2, 40),
    (1, 30),
];
const AGAINST: [(i64, i64); 12] = [
    (20, 25),
    (18, 23),
    (15, 21),
    (12, 19),
    (10, 18),
    (8, 17),
    (6, 15),
    (5, 14),
    (4, 13),
    (3, 12),
    (2, 11),
    (1, 10),
];
/// In a hundred, 0x47C250
const LUCK: [i64; 10] = [4, 6, 10, 14, 16, 16, 14, 10, 6, 4];
/// By level: the least power, and what is won and lost (0x47C330).
pub const POWER: [[i64; 3]; 9] = [
    [0, 0, 0],
    [0, 250, -25],
    [1000, 700, -32],
    [2500, 1500, -60],
    [5000, 3500, -100],
    [10000, 7000, -250],
    [30000, 12000, -400],
    [65000, 17000, -650],
    [100000, 20000, -1000],
];
/// By levels, 0x4C1740
const STRONGER: [i64; 15] = [
    -400, -150, -100, -50, 0, 15, 30, 50, 100, 200, 300, 450, 600, 800, 1000,
];
/// 0x4F8118
const ALONE: f64 = 0.4;
const TOGETHER: f64 = 0.6;
/// Matches, 0x4F8140
const FEWER: i64 = 5000;
const ALL_BALLS: i64 = 0x7F;
pub const NO_PRIZE: i64 = -1;
/// What may be drawn as a bonus: more experience, power, or balls.
pub const EXPERIENCE: [(i64, f64); 3] = [(0, 1.5), (1, 2.0), (2, 3.0)];
pub const MORE_POWER: [(i64, f64); 3] = [(3, 2.0), (4, 3.0), (5, 4.0)];
pub const BALLS: [(i64, i64); 3] = [(6, 1), (7, 2), (8, 3)];
/// Of a thousand by the place on the way: how likely, which, and how many
/// balls one has to lack (0x47C3C0, 0x47C430).
const SECOND: [(i64, i64, i64); 9] = [
    (5, 8, 3),
    (10, 7, 2),
    (15, 6, 1),
    (70, 5, 0),
    (100, 4, 0),
    (200, 3, 0),
    (100, 2, 0),
    (200, 1, 0),
    (300, 0, 0),
];
const FIFTH: [(i64, i64, i64); 9] = [
    (5, 8, 3),
    (10, 7, 2),
    (15, 6, 1),
    (100, 5, 0),
    (200, 4, 0),
    (300, 3, 0),
    (70, 2, 0),
    (100, 1, 0),
    (200, 0, 0),
];
/// What the wheel of Z Survivor gives to a card (0x4F8448, 0x4F8450).
pub const WHEEL_BALLS: [(i64, i64); 3] = [(0, 1), (1, 2), (2, 3)];
pub const WHEEL_POINTS: [(i64, i64); 2] = [(6, 25), (7, 60)];
pub const WHEEL_POWER: [(i64, i64); 2] = [(17, 2000), (18, 10000)];

fn of<T: Copy>(table: &[(i64, T)], key: i64) -> Option<T> {
    table
        .iter()
        .find(|(one, _)| *one == key)
        .map(|(_, value)| *value)
}

/// As a float of the PS2.
fn single(value: f64) -> f64 {
    value as f32 as f64
}

/// Draws of the game.
pub trait Luck {
    /// From 0 to below `count`.
    fn below(&mut self, count: i64) -> i64;
    /// One of these.
    fn pick(&mut self, values: &[i64]) -> i64;
}

/// A card, as much as a match changes it.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Card {
    pub level: i64,
    pub wins: i64,
    pub losses: i64,
    pub power: i64,
    pub points: i64,
    pub rank: i64,
    pub extra: i64,
    pub balls: i64,
    /// Still before its first wish.
    pub young: bool,
    /// 0x2CB110: how many ranks it can still use.
    pub places: i64,
    /// Points from each rank to the next (0x2C6E60).
    pub needs: [i64; 7],
}

impl Card {
    fn needed(&self) -> i64 {
        self.needs[(self.rank + self.extra).clamp(0, 6) as usize]
    }

    fn lacks(&self) -> Vec<i64> {
        (0..7).filter(|ball| self.balls >> ball & 1 == 0).collect()
    }

    fn least(&self) -> i64 {
        POWER[self.level as usize][0]
    }

    fn count(&mut self, won: bool) {
        let count = if won {
            &mut self.wins
        } else {
            &mut self.losses
        };
        *count = MOST_COUNT.min(*count + 1);
    }
}

/// A player since choosing a card.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Record {
    /// Matches won one after the other, alone, and against somebody.
    pub row: i64,
    pub against: i64,
    /// Of the match: rounds won without a scratch, first hits, rounds won with
    /// next to no health, and the longest combo.
    pub perfect: i64,
    pub first: i64,
    pub narrow: i64,
    pub combo: i64,
}

/// What there was before, and what was added.
#[derive(Clone, Debug, PartialEq)]
pub struct Reward {
    pub points: i64,
    pub rank: i64,
    pub power: i64,
    pub prize: i64,
    pub fought: i64,
    pub in_a_row: i64,
    pub special: i64,
    pub prize_points: i64,
    pub prize_power: i64,
    pub gained_power: i64,
    /// New ones, by their bits.
    pub balls: i64,
    pub prize_balls: i64,
}

impl Reward {
    fn before(card: &Card, prize: i64) -> Self {
        Reward {
            points: card.points,
            rank: card.rank,
            power: card.power,
            prize,
            fought: 0,
            in_a_row: 0,
            special: 0,
            prize_points: 0,
            prize_power: 0,
            gained_power: 0,
            balls: 0,
            prize_balls: 0,
        }
    }

    /// 0x1ED470
    pub fn experience(&self) -> i64 {
        self.fought + self.in_a_row + self.special + self.prize_points
    }
}

/// What a card had when a run of Z Survivor began, and learned since.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Stake {
    pub points: i64,
    pub rank: i64,
    pub power: i64,
    pub balls: i64,
    pub learned: i64,
}

/// At least one, if there is anything at all.
fn part(value: i64, scale: f64) -> i64 {
    let value = single(value as f64 * single(scale));
    if 0.0 < value && value < 1.0 {
        1
    } else {
        0.max(value as i64)
    }
}

/// 0x1EE6C0: the points turn into ranks.
pub fn learn(card: &mut Card, points: i64) {
    let extra = card.extra; // counted along, but not kept
    card.points += points;
    while card.points >= card.needed() || card.young && card.rank >= card.places {
        let need = card.needed();
        if !card.young {
            card.points = need;
            break;
        }
        if card.rank >= card.places {
            card.points = 0;
            break;
        }
        card.points -= need;
        card.extra += 1;
        card.rank += 1;
        if card.rank >= card.places {
            card.points = 0;
        }
    }
    card.extra = extra;
}

/// 0x1ED060; the loser learns as much.
fn experience<L: Luck>(
    card: &Card,
    record: &Record,
    alone: bool,
    prize: i64,
    luck: &mut L,
) -> Reward {
    let scale = if alone { ALONE } else { TOGETHER };
    let drawn = luck.below(100);
    let mut lucky = 1
        + (0..LUCK.len())
            .find(|&index| drawn < LUCK[..=index].iter().sum())
            .unwrap_or(0) as i64;
    let (wins, table) = if alone {
        (record.row, &IN_A_ROW[..])
    } else {
        (record.against, &AGAINST[..])
    };
    let mut row = table
        .iter()
        .find(|(count, _)| wins >= *count)
        .map_or(0, |(_, points)| *points);
    if row != 0 {
        lucky = lucky.div_euclid(2);
        row += lucky;
    }
    let kinds = [
        record.first > 0,
        record.perfect > 0,
        record.narrow > 0,
        record.combo >= MANY_HITS,
    ];
    let special = SPECIAL * kinds.iter().filter(|is| **is).count() as i64 + lucky;
    let mut out = Reward {
        fought: part(FOUGHT, scale),
        in_a_row: part(row, scale),
        special: part(special, scale),
        ..Reward::before(card, prize)
    };
    out.prize_points =
        single(out.experience() as f64 * of(&EXPERIENCE, prize).unwrap_or(0.0)) as i64;
    out
}

/// 0x1EEF20: from how many matches each has won.
fn strength(card: &Card, other: Option<&Card>, won: bool) -> f64 {
    if [Some(card), other]
        .into_iter()
        .flatten()
        .any(|one| one.wins + one.losses < 25)
    {
        return 0.5;
    }
    let share = |one: Option<&Card>| {
        one.map_or(0.5, |one| {
            single(one.wins as f64 / single((one.wins + one.losses) as f64))
        })
    };
    let (mine, theirs) = (share(Some(card)), share(other));
    let more = if won { theirs - mine } else { mine - theirs };
    let theirs = if won { theirs } else { 1.0 - theirs };
    0.5 + 2.5 * 0.5 * single(0f64.max(single(more)) + theirs)
}

/// 0x1EE180: how much, and how much of that is the prize.
fn power(card: &Card, other: Option<&Card>, alone: bool, won: bool, prize: i64) -> (i64, i64) {
    let mut amount = POWER[card.level as usize][if won { 1 } else { 2 }] as f64;
    match other {
        None => amount *= single(single(0.2) * strength(card, None, won)),
        Some(other) => {
            amount += STRONGER
                [(other.level - card.level + 7).clamp(0, STRONGER.len() as i64 - 1) as usize]
                as f64;
            let fought = [card.wins + card.losses, other.wins + other.losses];
            let fewer = ((fought[1] - fought[0]) * if won { 1 } else { -1 }).clamp(0, FEWER);
            let share = single(fewer as f64 / FEWER as f64);
            amount *= single(single(0.5 + 4.5 * share) + strength(card, Some(other), won));
        }
    }
    let amount = single(amount);
    let scale = single(if alone { ALONE } else { 1.0 });
    let more = single(single(amount * of(&MORE_POWER, prize).unwrap_or(0.0)) * scale);
    let mut amount = single(amount * scale);
    if 0.0 < amount && amount < 1.0 {
        amount = 1.0;
    }
    (single(amount + more) as i64, more as i64)
}

/// 0x1EF2A0: the bonus that is drawn, by the place on the way.
pub fn draw_prize<L: Luck>(
    card: &Card,
    other: Option<&Card>,
    place: Option<i64>,
    luck: &mut L,
) -> i64 {
    let rows = match place {
        Some(2) => &SECOND,
        Some(5) => &FIFTH,
        _ => return NO_PRIZE,
    };
    let mut lacks = 7 - (card.balls & ALL_BALLS).count_ones() as i64;
    lacks -= other.is_some_and(|other| other.balls > 0) as i64; // it brings one
    let mut skipped = 0;
    while skipped < rows.len() && 0 < rows[skipped].2 && rows[skipped].2 > lacks {
        skipped += 1;
    }
    let more = rows[..skipped]
        .iter()
        .map(|row| row.0)
        .sum::<i64>()
        .div_euclid((rows.len() - skipped) as i64);
    let (drawn, mut so_far) = (luck.below(1000), 0);
    for &(chance, prize, _) in &rows[skipped..] {
        so_far += chance;
        if drawn < so_far + more {
            return prize;
        }
    }
    rows[rows.len() - 1].1
}

/// 0x1EF110: those of the loser, and what the bonus gives.
fn more_balls<L: Luck>(card: &mut Card, other: Option<&Card>, reward: &mut Reward, luck: &mut L) {
    let Some(other) = other.filter(|other| other.balls & ALL_BALLS != 0) else {
        return;
    };
    reward.balls = other.balls & !card.balls & 0xFF;
    card.balls |= reward.balls;
    for _ in 0..of(&BALLS, reward.prize).unwrap_or(0) {
        let lacks = card.lacks();
        if lacks.is_empty() {
            return;
        }
        let ball = 1 << luck.pick(&lacks);
        reward.prize_balls |= ball;
        reward.balls |= ball;
        card.balls |= ball;
    }
}

fn gain_power(card: &mut Card, other: Option<&Card>, alone: bool, won: bool, out: &mut Reward) {
    let (gained, more) = power(card, other, alone, won, out.prize);
    out.prize_power = more;
    let power = (card.power + gained).clamp(0, MOST_POWER);
    let least = card.least(); // 0x1EF660
    out.gained_power = gained + 0.max(least - power);
    card.power = power.max(least);
}

/// 0x3E9B10 after a match with the computer; changes the card.
///
/// `other` is the card that the computer has. With a `place` on the way of
/// the original game the opponent there is a strong one, and a bonus may be
/// drawn.
pub fn reward<L: Luck>(
    card: &mut Card,
    other: Option<&Card>,
    record: &mut Record,
    won: bool,
    place: Option<i64>,
    luck: &mut L,
) -> Reward {
    let prize = if won {
        draw_prize(card, other, place, luck)
    } else {
        NO_PRIZE
    };
    if won {
        record.row = MOST_COUNT.min(record.row + 1);
    }
    let mut out = experience(card, record, true, prize, luck);
    learn(card, out.experience());
    if won {
        more_balls(card, other, &mut out, luck);
    }
    card.count(won);
    gain_power(card, other, true, won, &mut out);
    out
}

/// 0x3E9B10 in Z Survivor; changes the card, and its `stake`.
///
/// The `last` opponent doubles all that was won in the run (0x1ED490,
/// 0x1EE530), or takes it back (0x1EEAD0, 0x1EE650).
#[allow(clippy::too_many_arguments)]
pub fn reward_survivor<L: Luck>(
    card: &mut Card,
    other: Option<&Card>,
    record: &mut Record,
    won: bool,
    stake: &mut Stake,
    last: bool,
    luck: &mut L,
) -> Reward {
    if !last {
        let out = reward(card, other, record, won, None, luck);
        stake.learned += out.experience();
        return out;
    }
    let mut out = Reward::before(card, NO_PRIZE);
    if won {
        record.row = MOST_COUNT.min(record.row + 1);
        out.prize_points = stake.learned;
        learn(card, stake.learned);
        stake.learned *= 2;
        out.gained_power = card.power - stake.power;
        card.power = (card.power + out.gained_power)
            .clamp(0, MOST_POWER)
            .max(card.least());
    } else {
        (card.points, card.rank) = (stake.points, stake.rank);
        (card.power, card.balls) = (stake.power, stake.balls);
        stake.learned = 0;
    }
    card.count(won);
    out
}

/// 0x22D1B0: what the wheel of Z Survivor gives to a card.
pub fn take_prize<L: Luck>(card: &mut Card, prize: i64, stake: &mut Stake, luck: &mut L) {
    for _ in 0..of(&WHEEL_BALLS, prize).unwrap_or(0) {
        // 0x22D600
        let lacks = card.lacks();
        if !lacks.is_empty() {
            card.balls |= 1 << luck.pick(&lacks);
        }
    }
    if let Some(points) = of(&WHEEL_POINTS, prize) {
        // 0x22D750
        learn(card, points);
        stake.learned += points;
    }
    if let Some(power) = of(&WHEEL_POWER, prize) {
        // 0x22D8E0
        card.power = (card.power + power).clamp(0, MOST_POWER).max(card.least());
    }
}

/// The same after a match of two players; no balls change hands. Either card
/// may be missing, and its record.
pub fn reward_both<L: Luck>(
    cards: &mut [Option<Card>; 2],
    records: &mut [Option<Record>; 2],
    winner: i64,
    luck: &mut L,
) -> [Option<Reward>; 2] {
    // As Python counts, one from the end for a draw.
    if let Some(record) = &mut records[winner.rem_euclid(2) as usize] {
        record.against = MOST_COUNT.min(record.against + 1);
    }
    let mut out = [None, None];
    for player in 0..2 {
        if let Some(card) = &mut cards[player] {
            let record = records[player].clone().unwrap_or_default();
            let got = experience(card, &record, false, NO_PRIZE, luck);
            learn(card, got.experience());
            out[player] = Some(got);
        }
    }
    for (player, card) in cards.iter_mut().enumerate() {
        if let Some(card) = card {
            card.count(player as i64 == winner);
        }
    }
    for player in 0..2 {
        let other = cards[1 - player].clone();
        if let (Some(card), Some(got)) = (&mut cards[player], &mut out[player]) {
            gain_power(card, other.as_ref(), false, player as i64 == winner, got);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Fixed(i64);

    impl Luck for Fixed {
        fn below(&mut self, count: i64) -> i64 {
            self.0.min(count - 1)
        }
        fn pick(&mut self, values: &[i64]) -> i64 {
            values[0]
        }
    }

    fn card(level: i64) -> Card {
        Card {
            level,
            young: level < 5,
            places: 5,
            needs: [700, 900, 1100, 1400, 1400, 1400, 1800],
            ..Card::default()
        }
    }

    #[test]
    fn points_turn_into_ranks() {
        let mut one = card(1);
        learn(&mut one, 710);
        assert_eq!((one.rank, one.points), (1, 10));
        learn(&mut one, 50000);
        assert_eq!((one.rank, one.points), (5, 0));
        let mut old = Card {
            points: 1700,
            needs: [1800; 7],
            ..card(6)
        };
        learn(&mut old, 500);
        assert_eq!((old.rank, old.points), (0, 1800));
    }

    #[test]
    fn who_loses_learns_too() {
        let mut one = Card {
            power: 9000,
            ..card(4)
        };
        let other = Card {
            balls: 4,
            ..card(1)
        };
        let got = reward(
            &mut one,
            Some(&other),
            &mut Record::default(),
            false,
            None,
            &mut Fixed(50),
        );
        assert!(one.points > 0 && got.experience() > 0);
        assert_eq!((one.wins, one.losses, one.balls), (0, 1, 0));
        assert_eq!(one.power, 9000 + got.gained_power);
    }

    #[test]
    fn the_winner_takes_the_balls_of_the_loser() {
        let mut one = card(2);
        let other = Card {
            balls: 6,
            ..card(1)
        };
        let got = reward(
            &mut one,
            Some(&other),
            &mut Record::default(),
            true,
            None,
            &mut Fixed(0),
        );
        assert_eq!((one.balls, got.balls, one.wins), (6, 6, 1));
    }
}
