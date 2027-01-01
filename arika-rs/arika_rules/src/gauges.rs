//! Health, ki and the super gauge of a fighter, and what a hit takes away.

pub const HEALTH: i64 = 250;
pub const MOST_SUPER: i64 = 240; // 0x1D2730
/// How much ki a block of the gauge has, comes back in a frame, and how long
/// that waits.
const BAR: f64 = 20.0;
const KI_PER_FRAME: f64 = 0.381;
pub const KI_WAIT: i64 = 45;
/// The most that an attack grows to, and how bad a defence gets: 0x1CCAD0.
const MOST_ATTACK: f64 = 1.75;
const LEAST_DEFENCE: f32 = -0.3;
/// What a combo takes off: up to there, and after fifty hits.
const COMBO_LESS: f64 = 0.65;
const MOST_COMBO_LESS: f64 = 0.8;
const LONG_COMBO: i64 = 50;

#[derive(Clone, Debug)]
pub struct Gauges {
    pub health: i64,
    pub ki: f64,
    pub most_ki: f64,
    /// Frames until the ki grows again.
    pub wait: i64,
    pub super_gauge: i64,
    /// While a round goes on.
    pub counts: bool,
    /// In training: some never run out, and nobody is beaten.
    pub endless_ki: bool,
    pub endless_super: bool,
    pub unbeaten: bool,
    /// How much more hurts it: in a rumble.
    pub frail: f64,
    /// How many hits in a row it took.
    pub combo: i64,
}

impl Gauges {
    /// `bars` are the blocks of the action gauge.
    pub fn new(bars: i64) -> Self {
        let most_ki = BAR * bars as f64;
        Self {
            health: HEALTH,
            ki: most_ki,
            most_ki,
            wait: 0,
            super_gauge: 0,
            counts: true,
            endless_ki: false,
            endless_super: false,
            unbeaten: false,
            frail: 1.0,
            combo: 0,
        }
    }

    /// 0x1D0600: fill the super gauge.
    pub fn gain(&mut self, amount: f64) {
        if amount > 0.0 && self.counts {
            self.super_gauge = MOST_SUPER.min(self.super_gauge + (amount as i64).max(1));
        }
    }

    /// 0x1D0550
    pub fn spend(&mut self, amount: i64) {
        if self.counts && !self.endless_super {
            self.super_gauge = (self.super_gauge - amount).max(0);
        }
    }

    /// 0x1D0490, 0x1D2680
    pub fn pay(&mut self, ki: f64, wait: i64) {
        if self.counts && !self.endless_ki {
            (self.ki, self.wait) = ((self.ki - ki).max(0.0), wait);
        }
    }

    /// 0x1D2950: once a frame; `more` is how much faster it is.
    pub fn recover(&mut self, more: f64) {
        if self.wait > 0 {
            self.wait -= 1;
        } else if self.counts {
            self.ki = self.most_ki.min(self.ki + KI_PER_FRAME * (1.0 + more));
        }
    }

    /// Lose health; true if that was the last of it.
    pub fn suffer(&mut self, damage: f64) -> bool {
        let alive = self.health;
        let lost = (damage * self.frail).round_ties_even() as i64;
        self.health = (alive - lost).max(i64::from(self.unbeaten));
        alive != 0 && self.health == 0
    }

    /// 0x30E0A0: of the damage, after three hits in a row.
    pub fn combo_less(&self) -> f64 {
        if self.combo > LONG_COMBO {
            return MOST_COMBO_LESS.min(COMBO_LESS + 0.01 * (self.combo - LONG_COMBO) as f64);
        }
        COMBO_LESS.min(0.05 * (self.combo - 2).max(0) as f64)
    }
}

/// So much less, as exact as the original's numbers are.
pub fn less(damage: f64, parts: &[f64]) -> i64 {
    let less = parts.iter().fold(0.0_f32, |less, &part| part as f32 + less);
    let damage = damage as f32;
    (damage - damage * less.clamp(LEAST_DEFENCE, 1.0)) as i64
}

/// What the attacker adds to the damage of a hit, each as a share.
#[derive(Clone, Copy, Debug, Default)]
pub struct Attack {
    /// Of Gohan after his power-up, of a Super Saiyan, and won in Z Survivor.
    pub more: f64,
    pub golden: f64,
    pub power: f64,
    /// Of the card.
    pub card: f64,
    /// After cancelled supers; all of it is taken times this.
    pub cancelled: f64,
}

/// 0x1CCAD0: less for a tough one, through a guard, and in a combo.
pub fn damage(hurts: i64, attack: Attack, tough: f64, guard: f64, combo: f64) -> i64 {
    let share = 1.0 + attack.more + attack.golden + attack.power + attack.card;
    let damage = hurts as f64 * share.min(MOST_ATTACK) * attack.cancelled;
    less(damage, &[tough, guard, combo]).max(1)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ki_waits_and_then_grows() {
        let mut one = Gauges::new(4);
        one.pay(20.0, 1);
        one.recover(0.0);
        assert_eq!((one.ki, one.wait), (60.0, 0));
        one.recover(0.0);
        assert_eq!(one.ki, 60.381);
        one.endless_ki = true;
        one.pay(20.0, 1);
        assert_eq!(one.ki, 60.381);
    }

    #[test]
    fn a_little_super_is_at_least_one() {
        let mut one = Gauges::new(4);
        one.gain(0.2);
        one.gain(0.0);
        assert_eq!(one.super_gauge, 1);
        one.gain(999.0);
        assert_eq!(one.super_gauge, MOST_SUPER);
        one.spend(300);
        assert_eq!(one.super_gauge, 0);
    }

    #[test]
    fn health_ends_once() {
        let mut one = Gauges::new(4);
        assert!(!one.suffer(249.0));
        assert!(one.suffer(5.0) && !one.suffer(5.0));
        let mut other = Gauges {
            unbeaten: true,
            ..Gauges::new(4)
        };
        assert!(!other.suffer(999.0));
        assert_eq!(other.health, 1);
    }

    #[test]
    fn a_long_combo_hurts_less() {
        let less = |combo| {
            let gauges = Gauges {
                combo,
                ..Gauges::new(4)
            };
            gauges.combo_less()
        };
        assert_eq!([2, 4, 50, 200].map(less), [0.0, 0.1, 0.65, 0.8]);
    }

    #[test]
    fn who_is_tough_loses_less() {
        let plain = Attack {
            cancelled: 1.0,
            ..Attack::default()
        };
        assert_eq!(damage(20, plain, 0.15, 0.0, 0.0), 17);
        assert_eq!(damage(20, plain, 0.15, 0.75, 0.0), 2);
        assert_eq!(damage(20, plain, 1.5, 0.0, 0.0), 1);
        let strong = Attack { more: 2.0, ..plain };
        assert_eq!(damage(20, strong, 0.0, 0.0, 0.0), 35);
    }
}
