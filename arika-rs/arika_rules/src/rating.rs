//! How well somebody plays the original game for one player, by which the
//! computer fights (0x1C9790 to 0x1C9C20).

/// Easy to very hard (0x4CBA80).
pub const LEVELS: [i64; 4] = [1, 3, 5, 8];
/// The least and the most by level; ten are one of skill (0x474D10,
/// 0x474D20).
pub const LEAST: [i64; 8] = [0, 20, 40, 60, 80, 130, 190, 270];
pub const MOST: [i64; 8] = [140, 170, 190, 210, 230, 250, 270, 290];
/// 0x474D30
pub const CONTINUED: [i64; 11] = [0, -10, -13, -16, -19, -22, -25, -28, -31, -35, -40];
/// 0x4F7D60
pub const LOST_ROUND: [i64; 4] = [-10, -20, -15, -30];
/// 0x4F7D58
pub const WON_MATCH: [i64; 4] = [15, 10, -10, -20];
const TOP: i64 = 290;
const STRONG: i64 = 50;
const EASIER: i64 = 20;
const LONG: i64 = 600;

#[derive(Clone, Debug, PartialEq)]
pub struct Rating {
    pub least: i64,
    pub most: i64,
    pub base: i64,
    pub now: i64,
    pub less: i64,
    pub more: i64,
    pub skill: i64,
    pub frames: i64,
    pub eased: bool,
}

impl Rating {
    /// 0x1C9790
    pub fn new(level: i64) -> Self {
        let index = (level.min(LEAST.len() as i64) - 1).rem_euclid(LEAST.len() as i64) as usize;
        let least = LEAST[index];
        Rating {
            least,
            most: MOST[index],
            base: least,
            now: least,
            less: 0,
            more: 0,
            skill: 0,
            frames: 0,
            eased: false,
        }
    }

    fn within(&self, value: i64) -> i64 {
        self.least.max(self.most.min(value))
    }

    /// 0x1C9830
    pub fn begin_match(&mut self, stronger: bool) {
        self.more = if stronger { STRONG } else { 0 };
        self.now = self.base;
        self.skill = self.now.div_euclid(10);
    }

    /// 0x1C9930: the first one after a defeat is easier.
    pub fn begin_round(&mut self) {
        self.less = if self.eased { EASIER } else { 0 };
        (self.eased, self.frames) = (false, 0);
    }

    /// 0x1C9960
    pub fn step(&mut self) {
        self.frames += 1;
        if self.frames > LONG {
            self.frames -= LONG;
            self.now += 1;
        }
        self.now = self.within(self.now);
        self.skill = self
            .least
            .max(TOP.min(self.more + self.now - self.less))
            .div_euclid(10);
    }

    pub fn add(&mut self, points: i64) {
        self.now += points;
    }

    /// 0x1C9B30: one of `LOST_ROUND`, as `pick` chooses.
    pub fn lost_round(&mut self, pick: impl FnOnce(&[i64]) -> i64) {
        self.now += pick(&LOST_ROUND);
    }

    /// 0x1C9C20, 0x1C9820: a chance from 0 to 1; only at less than one in
    /// twenty is one of `WON_MATCH` picked.
    pub fn won(&mut self, chance: impl FnOnce() -> f64, pick: impl FnOnce(&[i64]) -> i64) {
        self.now += if chance() >= 0.05 {
            5
        } else {
            pick(&WON_MATCH)
        };
        self.base = self.now;
    }

    /// 0x1C9B90: easier each time that somebody continues.
    pub fn goes_on(&mut self, times: i64) {
        let times = times.clamp(0, CONTINUED.len() as i64 - 1) as usize;
        self.now = self.within(self.base + CONTINUED[times]);
        self.base = self.now;
        self.eased = true;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_defeat_makes_it_easier() {
        let mut rating = Rating::new(1);
        rating.add(100);
        rating.won(|| 0.5, |_| unreachable!());
        assert_eq!(rating.base, 105);
        rating.goes_on(1);
        assert_eq!((rating.now, rating.eased), (95, true));
        rating.begin_match(true);
        rating.begin_round();
        rating.step();
        assert_eq!(
            (rating.less, rating.skill),
            (EASIER, (95 + STRONG - EASIER) / 10)
        );
    }

    #[test]
    fn it_grows_with_time_within_its_level() {
        let mut rating = Rating::new(8);
        for _ in 0..=LONG * 30 {
            rating.step();
        }
        assert_eq!((rating.now, rating.skill), (290, 29));
        rating.lost_round(|values| values[3]);
        assert_eq!(rating.now, 260);
    }
}
