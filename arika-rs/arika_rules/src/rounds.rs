//! The rounds of a match, after 0x3E8BC0 of the EU-beta ELF.
//!
//! A round begins with large words, runs until somebody has no health or the
//! time is up, and goes on for a while after that.

/// Who has all of it.
const HEALTH: i64 = 250;
/// Frames: of a fade, until the next words, until the marks of a round that
/// was won, and until the fade after that.
const FADES: i64 = 15;
const OVER_FOR: i64 = 270;
const MARK_AT: i64 = 60;
const WAIT_FOR: i64 = 90;
/// How long a knockout is shown slowly, by the flags of its blow (0x1D0260,
/// 0x30E060).
const SLOW: i64 = 150;
const SLOWER: i64 = 240;
const LONG_SHOW: i64 = 0x14;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Phase {
    Begin,
    Fight,
    Over,
    Wait,
    Fade,
    Cheer,
    Leave,
}

/// How a round comes to its end.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Kind {
    /// By a knockout or the clock.
    Match,
    /// `finish` tells who is left of many, and that is all of the match.
    LastStanding,
    /// Never.
    Endless,
}

/// Somebody, by the place among the fighters, or nobody.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Winner {
    Nobody,
    Fighter(usize),
}

/// What is written in large letters.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Words {
    Draw,
    Perfect,
    Knockout,
    TimeUp,
    Winner,
    /// Who plays alone has won, or lost.
    Won,
    Lost,
}

/// What a frame changes for the fighters and on the screen.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Change {
    /// Their buttons do nothing.
    Holds(usize, bool),
    /// Their hits count.
    Counts(usize, bool),
    Says(Words),
    /// The gauges show who won how many rounds.
    Marks,
    /// The super gauges are kept for the next round.
    KeepsSupers,
    /// Another match: the gauges and what was eaten are as at first.
    Renews,
    /// The match is over and counts.
    Tells(Winner),
}

/// A fighter in the last frame.
#[derive(Clone, Debug, Default)]
pub struct Stands {
    pub health: i64,
    pub is_beaten: bool,
    /// The flags of what hurt it.
    pub hurt_by: Vec<i64>,
}

#[derive(Clone, Debug)]
pub struct Rounds {
    pub kind: Kind,
    /// Of a round; without them there is no clock.
    pub seconds: Option<f64>,
    /// Rounds that a winner needs.
    pub needed: i64,
    /// The winner is shown elsewhere, after a fade.
    pub scene: bool,
    /// Both are somebody's, not only the first.
    pub versus: bool,
    pub wins: [i64; 2],
    /// Rounds before this one.
    pub before: i64,
    pub phase: Phase,
    pub age: i64,
    /// Frames in which one of `every` moves.
    pub slow: i64,
    pub every: i64,
    pub left: Option<f64>,
    /// Of the round, and of the match once that is over.
    pub winner: Option<Winner>,
    pub ended: Option<Winner>,
    /// The fighters have to be put back.
    pub next: bool,
    /// The winner still speaks.
    pub speaks: bool,
    /// Results follow the match.
    pub has_results: bool,
    pub goes_on: bool,
    last: Option<Winner>,
}

impl Rounds {
    pub fn new(
        kind: Kind,
        seconds: Option<f64>,
        needed: i64,
        (scene, versus): (bool, bool),
    ) -> Self {
        Self {
            kind,
            seconds,
            needed,
            scene,
            versus,
            wins: [0; 2],
            before: 0,
            phase: Phase::Begin,
            age: 0,
            slow: 0,
            every: 2,
            left: seconds,
            winner: None,
            ended: None,
            next: false,
            speaks: false,
            has_results: false,
            goes_on: false,
            last: None,
        }
    }

    /// 0x3E8A80: a round of new fighters.
    pub fn begin(&mut self) {
        self.go(Phase::Begin);
        (self.slow, self.every) = (0, 2);
        (self.left, self.winner, self.next) = (self.seconds, None, false);
        self.last = None;
    }

    /// 0x3EC050
    pub fn is_final(&self) -> bool {
        self.kind != Kind::LastStanding
            && (self.wins[0].min(self.wins[1]) >= self.needed - 1
                || self.before + 1 >= 2 * self.needed - 1)
    }

    /// Who has won the match; none while nobody has.
    pub fn won(&self) -> Option<Winner> {
        let [one, two] = self.wins;
        match self.kind {
            Kind::LastStanding => self.winner,
            Kind::Endless => None,
            Kind::Match if one.max(two) < self.needed => None,
            Kind::Match if one == two => Some(Winner::Nobody),
            Kind::Match => Some(Winner::Fighter(usize::from(two > one))),
        }
    }

    /// Who is left.
    pub fn finish(&mut self, last: Winner) {
        self.last = Some(last);
    }

    /// Half as fast after a knockout: do the fighters move now?
    pub fn moves(&self) -> bool {
        self.slow == 0 || self.slow % self.every == 1
    }

    /// 0x2D5220: a move may ask for it, but not after a knockout.
    pub fn slows(&mut self, frames: i64, every: i64) {
        if self.slow == 0 && self.phase == Phase::Fight {
            (self.slow, self.every) = (frames, every);
        }
    }

    pub fn go(&mut self, phase: Phase) {
        (self.phase, self.age) = (phase, 0);
    }

    /// Is this the picture behind the results? A draw has none.
    pub fn stays(&self) -> bool {
        self.has_results && self.phase == Phase::Leave && self.won() != Some(Winner::Nobody)
    }

    /// Is the winner shown by a scene?
    pub fn is_elsewhere(&self) -> bool {
        self.scene && matches!(self.won(), Some(Winner::Fighter(0 | 1)))
    }

    /// 0x3E5160: the winner, or whoever played against the machine.
    pub fn shown(&self) -> Option<Winner> {
        if self.versus {
            self.won()
        } else {
            Some(Winner::Fighter(0))
        }
    }

    /// One frame of so many fighters; `has_said` tells that the words are
    /// over.
    pub fn step(
        &mut self,
        count: usize,
        has_said: bool,
        stands: impl FnOnce() -> Vec<Stands>,
    ) -> Vec<Change> {
        self.age += 1;
        self.slow = (self.slow - 1).max(0);
        let mut changes = Vec::new();
        match self.phase {
            Phase::Begin if has_said => {
                self.go(Phase::Fight);
                let free = |who| [Change::Holds(who, false), Change::Counts(who, true)];
                changes.extend((0..count).flat_map(free));
            }
            Phase::Fight => {
                if self.kind == Kind::Match {
                    self.fight(&stands(), &mut changes);
                } else if let Some(last) = self.last {
                    self.ends(last, &mut changes, count);
                }
            }
            Phase::Over => {
                if self.kind == Kind::LastStanding {
                    self.wins = [0; 2];
                }
                if self.age == MARK_AT {
                    changes.push(Change::Marks);
                }
                if self.age >= OVER_FOR {
                    self.go(Phase::Wait);
                }
            }
            Phase::Wait if self.age >= WAIT_FOR => {
                changes.extend((0..count).map(|who| Change::Holds(who, true)));
                self.go(Phase::Fade);
                if self.won().is_some() && !self.is_elsewhere() {
                    self.cheer(&mut changes);
                }
            }
            Phase::Fade if self.age >= FADES => {
                if self.won().is_some() {
                    self.cheer(&mut changes);
                } else {
                    changes.push(Change::KeepsSupers);
                    self.next = true;
                }
            }
            // 0x3E57B0
            Phase::Cheer if has_said && !self.speaks => {
                self.go(Phase::Leave);
                self.ended = self.won();
                changes.extend(self.ended.map(Change::Tells));
            }
            // Another match with the same two.
            Phase::Leave if self.goes_on || self.age >= FADES && !self.stays() => {
                self.goes_on = false;
                (self.wins, self.before) = ([0; 2], 0);
                changes.push(Change::Renews);
                self.next = true;
            }
            _ => {}
        }
        changes
    }

    fn fight(&mut self, all: &[Stands], changes: &mut Vec<Change>) {
        self.left = self.left.map(|left| (left - 1.0 / 60.0).max(0.0));
        let [one, two] = all else { return };
        let is_knockout = one.is_beaten || two.is_beaten;
        if !is_knockout && self.left != Some(0.0) {
            return;
        }
        let winner = if one.health == two.health {
            Winner::Nobody
        } else {
            Winner::Fighter(usize::from(two.health > one.health))
        };
        self.winner = Some(winner);
        for stands in all.iter().filter(|stands| stands.is_beaten) {
            for flags in &stands.hurt_by {
                self.slow = if flags & LONG_SHOW != 0 { SLOWER } else { SLOW };
                self.every = 2;
            }
        }
        for who in 0..all.len() {
            changes.push(Change::Counts(who, false));
            // Who knocked the other out may still move.
            let holds = !is_knockout || winner != Winner::Fighter(who);
            changes.push(Change::Holds(who, holds));
        }
        changes.push(Change::Says(if winner == Winner::Nobody {
            Words::Draw // 0x3E96A0
        } else if !is_knockout {
            Words::TimeUp
        } else if one.health.max(two.health) >= HEALTH {
            Words::Perfect
        } else {
            Words::Knockout
        }));
        self.before += 1;
        for (who, wins) in self.wins.iter_mut().enumerate() {
            // 0x3EBE80
            *wins += i64::from(winner == Winner::Nobody || winner == Winner::Fighter(who));
        }
        self.go(Phase::Over);
    }

    /// Of many only this one is left.
    fn ends(&mut self, last: Winner, changes: &mut Vec<Change>, count: usize) {
        (self.winner, self.slow, self.every) = (Some(last), SLOW, 2);
        for who in 0..count {
            changes.push(Change::Counts(who, false));
            changes.push(Change::Holds(who, last != Winner::Fighter(who)));
        }
        changes.push(Change::Says(if last == Winner::Nobody {
            Words::Draw
        } else {
            Words::Knockout
        }));
        self.go(Phase::Over);
    }

    fn cheer(&mut self, changes: &mut Vec<Change>) {
        changes.push(Change::Says(match self.won() {
            Some(Winner::Nobody) => Words::Draw,
            _ if self.versus => Words::Winner,
            Some(Winner::Fighter(0)) | None => Words::Won,
            Some(Winner::Fighter(_)) => Words::Lost,
        }));
        self.go(Phase::Cheer);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Play until the fighters have to be put back; the words said.
    fn plays(rounds: &mut Rounds, health: [i64; 2], flags: i64) -> Vec<Words> {
        let mut said = Vec::new();
        rounds.begin();
        for _ in 0..9000 {
            let stands = || {
                let one = |health| Stands {
                    health,
                    is_beaten: health <= 0,
                    hurt_by: vec![flags],
                };
                health.map(one).to_vec()
            };
            for change in rounds.step(2, true, stands) {
                if let Change::Says(words) = change {
                    said.push(words);
                }
            }
            if rounds.next {
                break;
            }
        }
        said
    }

    fn of_two() -> Rounds {
        Rounds::new(Kind::Match, Some(60.0), 2, (false, true))
    }

    #[test]
    fn two_rounds_win_a_match() {
        let mut rounds = of_two();
        assert_eq!(plays(&mut rounds, [90, 0], 0), [Words::Knockout]);
        assert_eq!((rounds.wins, rounds.before), ([1, 0], 1));
        assert_eq!(plays(&mut rounds, [0, 250], 0), [Words::Perfect]);
        assert!(rounds.is_final());
        let said = plays(&mut rounds, [5, 0], 0);
        assert_eq!(said, [Words::Knockout, Words::Winner]);
        assert_eq!(rounds.ended, Some(Winner::Fighter(0)));
        assert_eq!((rounds.wins, rounds.before), ([0, 0], 0));
    }

    #[test]
    fn the_time_ends_it_and_a_draw_counts_for_both() {
        let mut rounds = of_two();
        assert_eq!(plays(&mut rounds, [9, 8], 0), [Words::TimeUp]);
        assert_eq!(plays(&mut rounds, [9, 9], 0), [Words::Draw, Words::Winner]);
        rounds.seconds = None;
        assert!(plays(&mut rounds, [9, 8], 0).is_empty());
        assert_eq!(rounds.phase, Phase::Fight);
    }

    #[test]
    fn a_knockout_is_slow() {
        for (flags, frames) in [(0, SLOW), (0x10, SLOWER)] {
            let mut rounds = of_two();
            rounds.go(Phase::Fight);
            let down = Stands {
                is_beaten: true,
                hurt_by: vec![flags],
                ..Stands::default()
            };
            let up = Stands {
                health: 9,
                ..Stands::default()
            };
            let changes = rounds.step(2, false, || vec![up, down]);
            assert_eq!(rounds.slow, frames);
            assert!(changes.contains(&Change::Holds(0, false)));
            assert!(changes.contains(&Change::Holds(1, true)));
            assert!(!rounds.moves());
            rounds.slow -= 1;
            assert!(rounds.moves());
        }
    }

    #[test]
    fn whoever_is_left_of_many_wins() {
        for (last, words) in [
            (Winner::Fighter(2), [Words::Knockout, Words::Winner]),
            (Winner::Nobody, [Words::Draw, Words::Draw]),
        ] {
            let mut rounds = Rounds::new(Kind::LastStanding, None, 1, (false, true));
            rounds.go(Phase::Fight);
            assert!(rounds.step(3, true, Vec::new).is_empty());
            rounds.finish(last);
            let mut said = Vec::new();
            while !rounds.next {
                for change in rounds.step(3, true, Vec::new) {
                    if let Change::Says(words) = change {
                        said.push(words);
                    }
                }
            }
            assert_eq!(said, words);
            assert_eq!(rounds.ended, Some(last));
        }
    }

    #[test]
    fn results_keep_the_last_picture() {
        let mut rounds = Rounds::new(Kind::Match, None, 1, (false, true));
        rounds.has_results = true;
        plays(&mut rounds, [9, 0], 0);
        assert!(rounds.stays() && !rounds.next);
        rounds.goes_on = true;
        rounds.step(2, true, Vec::new);
        assert!(rounds.next);
    }
}
