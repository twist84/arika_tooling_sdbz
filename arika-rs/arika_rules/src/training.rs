//! Training, after app 15 of the EU beta (0x406F20 and on).
//!
//! Health comes back when nobody was hurt for a while, and the opponent
//! answers as the pages of the pause menu tell.

/// States of a fighter.
const HIT: i64 = 36;
const UP_AGAIN: i64 = 38;
const RISES_BACK: i64 = 39;
const GUARDED: i64 = 44;
const HELD: i64 = 51;
const AT_REST: [i64; 4] = [0, 32, 39, 55];
const GUARD_OUT: i64 = 55;
/// In these somebody is not over it yet.
const UPSET: [i64; 8] = [76, 77, 78, 60, GUARDED, 37, HELD, HIT];

/// Frames without a hit until health comes back, and how much of it does
/// (0x1D0304, 0x407C80).
const QUIET: i64 = 20;
const COMES_BACK: i64 = 3;
const HEALTH: i64 = 250;
const MOST_SUPER: i64 = 240;

/// What a page says about an answer.
const LIGHTLY: i64 = 1;
const HARD: i64 = 2;
const SUPER: i64 = 3;
const ULTIMATE: i64 = 4;
/// About guarding.
const AUTO: i64 = 0;
const ALWAYS: i64 = 2;
/// About ways to escape, or to get up (0x4C1910, 0x4C11E0).
const RANDOM: i64 = 5;
const ESCAPE_WAYS: [Option<i64>; 5] = [None, Some(79), Some(80), Some(82), Some(81)];
const RISE_WAYS: [i64; 5] = [UP_AGAIN, RISES_BACK, 40, 42, 41];

const LIGHT: u32 = 0x100;
const HEAVY: u32 = 0x40;

/// What happened to one of the two in a frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum News {
    /// Hurt, with so much health before and now.
    Hurt(i64, i64),
    /// Nothing holds or hits it any more.
    Free,
}

/// For the numbers on the screen: what one hit took, or several in a row.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Tells {
    Hit(i64),
    String(i64),
}

/// How long nobody has to be hurt yet, and what a string took so far.
#[derive(Clone, Copy, Debug, Default)]
pub struct Recovery {
    pub quiet: i64,
    string: i64,
}

impl Recovery {
    /// The news of the player and of the opponent.
    pub fn hear(&mut self, news: [&[News]; 2]) -> Vec<Tells> {
        let mut tells = Vec::new();
        for (who, all) in news.into_iter().enumerate() {
            for one in all {
                match *one {
                    News::Hurt(before, now) => {
                        self.quiet = QUIET;
                        if who == 1 {
                            let damage = (before - now).max(0);
                            tells.push(Tells::Hit(damage));
                            self.string += damage;
                        }
                    }
                    News::Free if who == 1 && self.string != 0 => {
                        tells.push(Tells::String(self.string));
                        self.string = 0;
                    }
                    News::Free => {}
                }
            }
        }
        tells
    }

    /// 0x407C80, 0x407B60: does health come back now? `calm`: neither of the
    /// two stands still after a hit, nor is upset by one.
    pub fn step(&mut self, calm: bool) -> bool {
        if self.quiet == 0 {
            return true;
        }
        self.quiet -= i64::from(calm);
        false
    }
}

pub fn is_upset(state: i64) -> bool {
    UPSET.contains(&state)
}

/// Health and the super gauge after a frame in which they come back.
pub fn recovered(health: i64, gauge: i64) -> (i64, i64) {
    (
        HEALTH.min(health + COMES_BACK),
        MOST_SUPER.min(gauge + COMES_BACK),
    )
}

/// What the pages say that the opponent does.
#[derive(Clone, Copy, Debug, Default)]
pub struct Pages {
    pub after_hit: i64,
    pub guarding: i64,
    pub after_guard: i64,
    pub escaping: i64,
    pub after_escape: i64,
    pub rising: i64,
    pub after_rising: i64,
}

/// What the opponent does now.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Answer {
    Nothing,
    Presses(u32),
    Super,
    Ultimate,
}

/// Who stands there and answers as it was told.
#[derive(Clone, Copy, Debug)]
pub struct Partner {
    /// Its state, and the one before that.
    pub now: i64,
    pub last: Option<i64>,
}

impl Partner {
    pub fn new(state: i64) -> Self {
        Self {
            now: state,
            last: None,
        }
    }

    /// Each frame, with its state.
    pub fn rest(&mut self, state: i64) {
        if state != self.now {
            (self.last, self.now) = (Some(self.now), state);
        }
    }

    /// 0x1CA080, 0x407D60
    pub fn step(&mut self, state: i64, is_held: bool, pages: &Pages) -> Answer {
        if is_held || !AT_REST.contains(&state) {
            return Answer::Nothing;
        }
        let what = match self.last {
            Some(HIT) => pages.after_hit,
            Some(GUARDED) => {
                self.last = Some(GUARD_OUT);
                pages.after_guard
            }
            Some(79..=82) => pages.after_escape,
            Some(37..=42) => pages.after_rising,
            _ => return Answer::Nothing,
        };
        match what {
            LIGHTLY | HARD if state == RISES_BACK => Answer::Nothing,
            LIGHTLY => Answer::Presses(LIGHT),
            HARD => Answer::Presses(HEAVY),
            SUPER => Answer::Super,
            ULTIMATE => Answer::Ultimate,
            _ => Answer::Nothing,
        }
    }
}

/// 0x1CA310: does it guard, when its state lets it?
pub fn guards(pages: &Pages, is_careful: bool) -> bool {
    pages.guarding == ALWAYS || pages.guarding == AUTO && is_careful
}

/// 0x1F4878: how it is on its feet at once, if it is; `chance` is below
/// 0x8000.
pub fn escapes<E>(
    pages: &Pages,
    escapes: &[i64],
    chance: impl FnOnce() -> Result<i64, E>,
) -> Result<Option<i64>, E> {
    if pages.escaping == RANDOM {
        return Ok(escapes.get((chance()? >> 5 & 3) as usize).copied());
    }
    let way = usize::try_from(pages.escaping).ok();
    Ok(way.and_then(|way| ESCAPE_WAYS.get(way).copied()).flatten())
}

/// 0x1DD270: the state in which it gets up.
pub fn rises<E>(
    pages: &Pages,
    rises: &[i64],
    chance: impl FnOnce() -> Result<i64, E>,
) -> Result<i64, E> {
    let (way, ways) = if pages.rising == RANDOM {
        match (chance()? >> 5) % 5 {
            4 => return Ok(UP_AGAIN),
            way => (way, rises),
        }
    } else {
        (pages.rising, &RISE_WAYS[..])
    };
    Ok(ways.get(way as usize).copied().unwrap_or(UP_AGAIN))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn luck(number: i64) -> impl FnOnce() -> Result<i64, ()> {
        move || Ok(number)
    }

    #[test]
    fn health_comes_back_when_it_is_quiet() {
        let mut recovery = Recovery::default();
        assert!(recovery.step(true));
        let hurt = [News::Hurt(250, 240), News::Hurt(240, 235)];
        let tells = recovery.hear([&[], &hurt]);
        assert_eq!(tells, [Tells::Hit(10), Tells::Hit(5)]);
        assert!(!recovery.step(false));
        for _ in 0..QUIET {
            assert!(!recovery.step(true));
        }
        assert!(recovery.step(true));
        assert_eq!(recovery.hear([&[News::Free], &[]]), []);
        assert_eq!(recovery.hear([&[], &[News::Free]]), [Tells::String(15)]);
        assert_eq!(recovered(249, 10), (250, 13));
    }

    #[test]
    fn it_answers_once_after_a_guard() {
        let pages = Pages {
            after_guard: HARD,
            after_hit: SUPER,
            ..Pages::default()
        };
        let mut partner = Partner::new(0);
        assert_eq!(partner.step(0, false, &pages), Answer::Nothing);
        partner.rest(GUARDED);
        assert_eq!(partner.step(GUARDED, false, &pages), Answer::Nothing);
        partner.rest(0);
        assert_eq!(partner.step(0, true, &pages), Answer::Nothing);
        assert_eq!(partner.step(0, false, &pages), Answer::Presses(HEAVY));
        assert_eq!(partner.step(0, false, &pages), Answer::Nothing);
        partner.rest(HIT);
        partner.rest(0);
        assert_eq!(partner.step(0, false, &pages), Answer::Super);
    }

    #[test]
    fn it_escapes_and_gets_up_as_it_was_told() {
        let mut pages = Pages::default();
        assert_eq!(escapes(&pages, &[7; 4], luck(0)), Ok(None));
        assert_eq!(rises(&pages, &[7; 4], luck(0)), Ok(UP_AGAIN));
        (pages.escaping, pages.rising) = (3, 1);
        assert_eq!(escapes(&pages, &[7; 4], luck(0)), Ok(Some(82)));
        assert_eq!(rises(&pages, &[7; 4], luck(0)), Ok(RISES_BACK));
        (pages.escaping, pages.rising) = (RANDOM, RANDOM);
        assert_eq!(escapes(&pages, &[1, 2, 3, 4], luck(64)), Ok(Some(3)));
        assert_eq!(rises(&pages, &[1, 2, 3, 4], luck(4 << 5)), Ok(UP_AGAIN));
    }
}
