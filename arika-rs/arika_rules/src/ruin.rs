//! Stage 5, after the EU-beta ELF: it is ruined once enough of it broke
//! (0x2708F0, 0x26E470), and in the ruins five groups of pieces of ground rise
//! one after the other while a round is fought, and the earth trembles
//! (0x26F830).

/// What broke counts so much before it is ruined.
pub const RUINED: i64 = 10;
/// Seconds until a group rises, for how long, and the numbers of its pieces
/// (0x4881D0, 0x4881B0).
pub const RISES: [(i64, i64, &[i64]); 5] = [
    (13, 7, &[0, 21, 22]),
    (4, 3, &[1, 24, 25, 26]),
    (2, 5, &[2, 29, 30]),
    (5, 8, &[3]),
    (8, 5, &[5, 15, 17]),
];
/// How the earth trembles: always in the ruins, now and then, and when a
/// group has risen.
pub const ALWAYS: (i64, f64) = (3, 0.2);
pub const NOW_AND_THEN: (i64, f64) = (4, 0.65);
pub const RISEN: (i64, f64) = (5, 2.15);

/// What breaks counts, by its handler: trees, rocks and houses.
pub fn counts(handler: i64) -> i64 {
    match handler {
        1..=3 => 1,
        5..=12 => 5,
        13..=18 => 3,
        _ => 0,
    }
}

/// A piece that rises: its name, how high its place is, and the piece that
/// rises below it, if any.
#[derive(Clone, Debug, PartialEq)]
pub struct Piece {
    pub name: String,
    pub high: f64,
    pub above: Option<String>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Ruin {
    pub count: i64,
    pub group: i64,
    pub wait: i64,
    /// As exact as the game counts.
    pub time: f32,
    pub up: f64,
    pub pieces: Vec<Piece>,
}

impl Ruin {
    pub fn new(pieces: Vec<Piece>) -> Self {
        Ruin {
            count: 0,
            group: 0,
            wait: 0,
            time: 0.0,
            up: 0.0,
            pieces,
        }
    }

    pub fn restart(&mut self) {
        (self.count, self.group, self.wait) = (0, 0, 0);
        (self.time, self.up) = (0.0, 0.0);
    }

    pub fn broke(&mut self, handler: i64) {
        self.count += counts(handler);
    }

    pub fn is_ruined(&self) -> bool {
        self.count >= RUINED
    }

    /// One frame in the ruins; how the earth trembles. `wait` draws from 0 to
    /// below 60.
    pub fn step(&mut self, fights: bool, wait: impl FnOnce() -> i64) -> Vec<(i64, f64)> {
        let mut quakes = Vec::new();
        if fights && (self.group as usize) < RISES.len() {
            let (starts, lasts, _) = RISES[self.group as usize];
            self.time += (1.0 / 60.0) as f32;
            if self.time >= starts as f32 {
                self.up = 1f64.min(((self.time - starts as f32) / lasts as f32) as f64);
                if self.up == 1.0 {
                    self.group += 1;
                    (self.time, self.up) = (0.0, 0.0);
                    quakes.push(RISEN);
                }
            }
        }
        self.wait -= 1;
        if self.wait < 0 {
            self.wait = 120 + wait();
            quakes.push(NOW_AND_THEN);
        }
        quakes
    }

    fn piece(&self, name: &str) -> Option<&Piece> {
        self.pieces.iter().find(|piece| piece.name == name)
    }

    /// How far below its place a piece still is, without those below it.
    fn low(&self, name: &str) -> f64 {
        let number = name.get(4..).and_then(|number| number.parse::<i64>().ok());
        for (group, (_, _, numbers)) in RISES.iter().enumerate() {
            let group = group as i64;
            if number.is_some_and(|number| numbers.contains(&number)) && group >= self.group {
                let part = if group == self.group { self.up } else { 0.0 };
                return (part - 1.0) * self.piece(name).map_or(0.0, |piece| piece.high);
            }
        }
        0.0
    }

    /// By their names, how far below their places those are that are not up
    /// yet.
    pub fn lows(&self) -> Vec<(String, f64)> {
        let mut out = Vec::new();
        for piece in &self.pieces {
            let (mut low, mut above) = (0.0, Some(piece.name.clone()));
            while let Some(name) = above {
                low += self.low(&name);
                above = self.piece(&name).and_then(|piece| piece.above.clone());
            }
            if low != 0.0 {
                out.push((piece.name.clone(), low));
            }
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ruin() -> Ruin {
        let piece = |name: &str, high, above: Option<&str>| Piece {
            name: name.into(),
            high,
            above: above.map(Into::into),
        };
        Ruin::new(vec![
            piece("Figm00", 10.0, None),
            piece("Figm01", 4.0, Some("Figm00")),
            piece("Figm09", 3.0, None),
        ])
    }

    #[test]
    fn what_breaks_ruins_it() {
        let mut one = ruin();
        for handler in [1, 13, 4, 5] {
            one.broke(handler);
        }
        assert_eq!((one.count, one.is_ruined()), (9, false));
        one.broke(2);
        assert!(one.is_ruined());
    }

    #[test]
    fn the_groups_rise_one_after_the_other() {
        let mut one = ruin();
        assert_eq!(
            one.lows(),
            [("Figm00".into(), -10.0), ("Figm01".into(), -14.0)]
        );
        let mut risen = 0;
        for _ in 0..60 * 21 {
            risen += one
                .step(true, || 59)
                .iter()
                .filter(|quake| **quake == RISEN)
                .count();
        }
        assert_eq!((risen, one.group), (1, 1));
        assert_eq!(one.lows(), [("Figm01".into(), -4.0)]);
        assert!(!one.step(false, || 0).contains(&RISEN)); // not between rounds
    }
}
