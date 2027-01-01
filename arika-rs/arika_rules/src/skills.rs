//! What the skills of a card do in a fight (0x1F1640).
//!
//! A card has raised some stats (0x1CE368) and knows some system skills, of
//! its own and inherited ones. Both are bits, in the order of the names.
use crate::space::total;

pub const STATS: [&str; 11] = [
    "attack",
    "defence",
    "recovery",
    "action gauge",
    "super gauge",
    "super by attacks",
    "super by being hit",
    "on the ground",
    "in the air",
    "weight",
    "impact",
];
pub const SYSTEM: [&str; 17] = [
    "wall smash",
    "super cancel",
    "guard cancel",
    "senzu bean",
    "shield sprint",
    "switch guard",
    "armor strike",
    "omega charge",
    "assault style",
    "infinite rage",
    "energy drain",
    "enhanced force",
    "dragon heart",
    "dragon frenzy",
    "dragon rage",
    "dragon vitality",
    "dragon soul",
];
/// What may grow: how much a raised stat adds, and the skill that adds more.
type Part = (&'static str, f32, Option<(&'static str, f32)>);
const PARTS: [Part; 5] = [
    ("attack", 0.15, None),
    ("defence", 0.1, None),
    ("recovery", 0.1, Some(("dragon heart", 0.1))),
    ("super by attacks", 0.25, Some(("dragon frenzy", 0.25))),
    ("super by being hit", 0.4, Some(("dragon rage", 0.4))),
];
/// What these add with little health, in the order of the parts (0x4C1810).
const WAKES: [(&str, [f64; 5]); 4] = [
    ("assault style", [0.25, -0.2, 0.0, 0.0, 0.0]),
    ("omega charge", [0.4, 0.3, 0.5, 0.0, 0.0]),
    ("infinite rage", [0.0, 0.0, 0.0, 0.5, 0.5]),
    ("enhanced force", [0.1, 0.1, 0.1, 0.0, 0.0]),
];
const TOLD: [usize; 3] = [0, 1, 3];
const LITTLE_HEALTH: f64 = 0.35;
/// One of the three levels of the super gauge.
pub const SUPER_LEVEL: i64 = 80;
/// How much faster one is with a raised stat for that.
const FASTER: f64 = 0.1;
/// What a super hurts after so many cancelled ones (0x4C1860).
const CANCELLED: [f64; 4] = [1.0, 0.95, 0.85, 0.75];
/// The super gauge for each blast in a row that is caught (0x4C13B0).
const DRAINS: [i64; 20] = [7, 6, 5, 5, 4, 4, 4, 3, 3, 3, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2];
/// Ways to be hit that armour takes: 0x47C4D0.
const ARMOURED: [i64; 9] = [0, 1, 2, 3, 4, 5, 10, 11, 13];
/// Kinds of armour: against shots, and against blows.
const SHOTS: i64 = 1;
const BLOWS: i64 = 2;

/// Those of one fighter for a whole match.
#[derive(Clone, Debug, Default)]
pub struct Skills {
    pub stats: u32,
    pub system: u32,
    /// The only senzu bean is gone.
    pub eaten: bool,
    /// Since it had little health in this round.
    pub awake: bool,
    /// Against what, and for how many blows, or 0: for all.
    pub armour: i64,
    pub absorbs: i64,
    /// What a super leads to: another one, and how many did already.
    pub opens: bool,
    pub cancelled: i64,
    /// Frames to go on out of a guard.
    pub escapes: i64,
}

fn place(names: &[&str], name: &str) -> Option<usize> {
    names.iter().position(|one| *one == name)
}

impl Skills {
    /// 0x1CB260: at the begin of a round.
    pub fn reset(&mut self) {
        *self = Self {
            stats: self.stats,
            system: self.system,
            eaten: self.eaten,
            ..Self::default()
        };
    }

    /// None if there is no such stat.
    pub fn raises(&self, name: &str) -> Option<bool> {
        place(&STATS, name).map(|at| self.stats >> at & 1 != 0)
    }

    /// None if there is no such skill.
    pub fn knows(&self, name: &str) -> Option<bool> {
        place(&SYSTEM, name).map(|at| self.system >> at & 1 != 0)
    }

    fn has(&self, name: &str) -> bool {
        self.raises(name).or(self.knows(name)) == Some(true)
    }

    /// How much more of something there is, all together.
    pub fn part(&self, name: &str) -> Option<f32> {
        let at = PARTS.iter().position(|part| part.0 == name)?;
        let (_, raised, dragon) = PARTS[at];
        let mut more = if self.has(name) { raised } else { 0.0 };
        if let Some((_, amount)) = dragon.filter(|(skill, _)| self.has(skill)) {
            more += amount;
        }
        if self.awake {
            let wakes = WAKES.iter().filter(|(skill, _)| self.has(skill));
            more += total(wakes.map(|(_, parts)| parts[at])) as f32;
        }
        Some(more)
    }

    /// 0x1EFE40, 0x1EFE50
    pub fn faster(&self, hovering: bool) -> f64 {
        let name = if hovering {
            "in the air"
        } else {
            "on the ground"
        };
        if self.has(name) {
            FASTER
        } else {
            0.0
        }
    }

    /// 0x1CE4F8: how many more blocks the action gauge has.
    pub fn bars(&self) -> i64 {
        i64::from(self.has("action gauge")) + i64::from(self.has("dragon vitality"))
    }

    /// 0x1CB1C0: the super gauge before the first round.
    pub fn begins(&self) -> i64 {
        SUPER_LEVEL * (i64::from(self.has("super gauge")) + i64::from(self.has("dragon soul")))
    }

    /// 0x1F0580: at rest, with so much of the health; is it new?
    pub fn wakes(&mut self, health: f64) -> bool {
        let wakes = !self.awake
            && 0.0 < health
            && health < LITTLE_HEALTH
            && WAKES.iter().any(|(skill, _)| self.has(skill));
        self.awake |= wakes;
        wakes
    }

    /// 0x1F0798: what it reads when they wake, as the attack and the defence
    /// in percent, and whether it has a guard. Three together tell nothing.
    pub fn tells(&self) -> Option<(i64, i64, bool)> {
        let awake: Vec<_> = TOLD
            .iter()
            .map(|&at| WAKES[at])
            .filter(|(skill, _)| self.has(skill))
            .collect();
        if awake.is_empty() || awake.len() == TOLD.len() {
            return None;
        }
        let percent = |at: usize| {
            let sum = total(awake.iter().map(|(_, parts)| parts[at]));
            (100.0 * sum).round_ties_even() as i64
        };
        Some((percent(0), percent(1), !self.has("omega charge")))
    }

    /// 0x1C98A8: in a rage without a limit one has no guard.
    pub fn guards(&self) -> bool {
        !(self.awake && self.has("omega charge"))
    }

    /// 0x1F0480
    pub fn revives(&self) -> bool {
        self.has("senzu bean") && !self.eaten
    }

    /// 0x1F0AD0: is it hit like this without being moved?
    pub fn stands(&self, kind: i64, shot: bool) -> bool {
        ARMOURED.contains(&kind) && self.armour & if shot { SHOTS } else { BLOWS } != 0
    }

    /// 0x1F0E30: one less, if they are counted.
    pub fn absorb(&mut self) {
        if self.absorbs != 0 {
            self.absorbs -= 1;
            if self.absorbs == 0 {
                self.armour = 0;
            }
        }
    }

    /// 0x1E50B8
    pub fn drains(&self, count: usize) -> i64 {
        if self.has("energy drain") {
            DRAINS[count.min(DRAINS.len() - 1)]
        } else {
            0
        }
    }

    /// 0x1F1220: a move right out of a guard, for one level more.
    pub fn cancels(&self, guarded: bool, gauge: i64, cost: i64) -> bool {
        guarded && self.has("guard cancel") && self.escapes > 0 && gauge >= cost + SUPER_LEVEL
    }

    /// 0x1F1160
    pub fn hurts(&self) -> f64 {
        CANCELLED[self.cancelled.clamp(0, 3) as usize]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn with(names: &[&str]) -> Skills {
        let bits = |all: &[&str]| {
            let places = names.iter().filter_map(|name| place(all, name));
            places.fold(0, |bits, at| bits | 1 << at)
        };
        Skills {
            stats: bits(&STATS),
            system: bits(&SYSTEM),
            ..Skills::default()
        }
    }

    #[test]
    fn stats_and_dragons_add_up() {
        let one = with(&["recovery", "dragon heart"]);
        assert_eq!(one.part("recovery"), Some(0.2));
        assert_eq!(one.part("attack"), Some(0.0));
        assert_eq!(one.part("size"), None);
        assert_eq!(
            (one.knows("attack"), one.raises("attack")),
            (None, Some(false))
        );
    }

    #[test]
    fn some_wake_with_little_health() {
        let mut one = with(&["omega charge", "attack"]);
        assert!(!one.wakes(0.5) && one.guards());
        assert!(one.wakes(0.3) && !one.wakes(0.3) && !one.guards());
        assert_eq!(one.part("attack"), Some(0.15 + 0.4));
        one.reset();
        assert!(!one.awake && one.has("attack"));
    }

    #[test]
    fn three_that_wake_tell_nothing() {
        let all = ["assault style", "omega charge", "enhanced force"];
        assert_eq!(with(&all).tells(), None);
        assert_eq!(with(&all[1..]).tells(), Some((50, 40, false)));
        assert_eq!(with(&all[..1]).tells(), Some((25, -20, true)));
        assert_eq!(with(&[]).tells(), None);
    }

    #[test]
    fn armour_takes_some_blows() {
        let mut one = Skills {
            armour: 3,
            absorbs: 2,
            ..Skills::default()
        };
        assert!(one.stands(0, true) && one.stands(0, false) && !one.stands(6, false));
        one.absorb();
        assert_eq!(one.armour, 3);
        one.absorb();
        assert_eq!(one.armour, 0);
    }
}
