//! `arika_rules::gauges` and `skills`, added to what moves by buttons.
use arika_rules::gauges::{self, Attack, Gauges, KI_WAIT};
use arika_rules::skills::{Skills, STATS, SYSTEM};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};

use crate::buttons::PySteered;
use crate::convert::wrong;
use crate::mover::PyMover;

/// Something with health, ki and a super gauge, which others may hit.
#[pyclass(name = "c_gauged", extends = PySteered, subclass, module = "arika.rules")]
struct PyGauged(Gauges);

#[pymethods]
impl PyGauged {
    #[new]
    #[pyo3(signature = (*_args, **_names))]
    fn new(
        py: Python<'_>,
        _args: &Bound<'_, PyTuple>,
        _names: Option<&Bound<'_, PyDict>>,
    ) -> PyResult<PyClassInitializer<Self>> {
        let steered = PySteered::idle(PyMover::still(py)?);
        Ok(steered.add_subclass(Self(Gauges::new(0))))
    }

    /// As at the begin of a fight, with so many blocks of the action gauge.
    fn fill(&mut self, bars: i64) {
        self.0 = Gauges::new(bars);
    }

    #[getter]
    fn m_health(&self) -> i64 {
        self.0.health
    }

    #[setter]
    fn set_m_health(&mut self, value: i64) {
        self.0.health = value;
    }

    #[getter]
    fn m_ki(&self) -> f64 {
        self.0.ki
    }

    #[setter]
    fn set_m_ki(&mut self, value: f64) {
        self.0.ki = value;
    }

    #[getter]
    fn m_most_ki(&self) -> f64 {
        self.0.most_ki
    }

    #[setter]
    fn set_m_most_ki(&mut self, value: f64) {
        self.0.most_ki = value;
    }

    #[getter]
    fn m_wait(&self) -> i64 {
        self.0.wait
    }

    #[setter]
    fn set_m_wait(&mut self, value: i64) {
        self.0.wait = value;
    }

    #[getter]
    fn m_super(&self) -> i64 {
        self.0.super_gauge
    }

    #[setter]
    fn set_m_super(&mut self, value: i64) {
        self.0.super_gauge = value;
    }

    #[getter]
    fn m_combo(&self) -> i64 {
        self.0.combo
    }

    #[setter]
    fn set_m_combo(&mut self, value: i64) {
        self.0.combo = value;
    }

    #[getter]
    fn m_counts(&self) -> bool {
        self.0.counts
    }

    #[setter]
    fn set_m_counts(&mut self, value: bool) {
        self.0.counts = value;
    }

    #[getter]
    fn m_endless_ki(&self) -> bool {
        self.0.endless_ki
    }

    #[setter]
    fn set_m_endless_ki(&mut self, value: bool) {
        self.0.endless_ki = value;
    }

    #[getter]
    fn m_endless_super(&self) -> bool {
        self.0.endless_super
    }

    #[setter]
    fn set_m_endless_super(&mut self, value: bool) {
        self.0.endless_super = value;
    }

    #[getter]
    fn m_unbeaten(&self) -> bool {
        self.0.unbeaten
    }

    #[setter]
    fn set_m_unbeaten(&mut self, value: bool) {
        self.0.unbeaten = value;
    }

    #[getter]
    fn m_frail(&self) -> f64 {
        self.0.frail
    }

    #[setter]
    fn set_m_frail(&mut self, value: f64) {
        self.0.frail = value;
    }

    /// 0x1D0600: fill the super gauge.
    fn gain(&mut self, amount: f64) {
        self.0.gain(amount);
    }

    /// 0x1D0550
    fn spend(&mut self, amount: i64) {
        self.0.spend(amount);
    }

    /// 0x1D0490, 0x1D2680
    #[pyo3(signature = (ki, wait = KI_WAIT))]
    fn pay(&mut self, ki: f64, wait: i64) {
        self.0.pay(ki, wait);
    }

    /// 0x1D2950: once a frame; `more` is how much faster it is.
    fn recover(&mut self, more: f64) {
        self.0.recover(more);
    }

    /// Lose health; true if that was the last of it.
    fn suffer(&mut self, damage: f64) -> bool {
        self.0.suffer(damage)
    }

    /// 0x30E120: what a hit takes that is part of a throw. `card` and `more`
    /// are shares that the attacker adds, and `cancelled` what is left of it.
    fn thrown_by(&self, hurts: i64, more: f64, card: f64, cancelled: f64) -> i64 {
        let damage = hurts as f64 * (1.0 + more + card) * cancelled;
        gauges::less(damage, &[self.0.combo_less()])
    }

    /// 0x1CCAD0: what a hit takes. `attack` are the shares that the attacker
    /// adds: power-up, golden hair, won, of the card; then what is left.
    fn hit_by(&self, hurts: i64, attack: (f64, f64, f64, f64, f64), tough: f64, guard: f64) -> i64 {
        let (more, golden, power, card, cancelled) = attack;
        let attack = Attack {
            more,
            golden,
            power,
            card,
            cancelled,
        };
        gauges::damage(hurts, attack, tough, guard, self.0.combo_less())
    }
}

/// What the skills of a card do; `stats` and `system` are its bits.
#[pyclass(name = "c_skills", subclass, module = "arika.rules")]
struct PySkills(Skills);

#[pymethods]
impl PySkills {
    #[new]
    #[pyo3(signature = (stats = 0, system = 0, *_more))]
    fn new(stats: u32, system: u32, _more: &Bound<'_, PyTuple>) -> Self {
        Self(Skills {
            stats,
            system,
            ..Skills::default()
        })
    }

    #[getter]
    fn m_stats(&self) -> u32 {
        self.0.stats
    }

    #[getter]
    fn m_system(&self) -> u32 {
        self.0.system
    }

    #[getter]
    fn m_eaten(&self) -> bool {
        self.0.eaten
    }

    #[setter]
    fn set_m_eaten(&mut self, value: bool) {
        self.0.eaten = value;
    }

    #[getter]
    fn m_awake(&self) -> bool {
        self.0.awake
    }

    #[setter]
    fn set_m_awake(&mut self, value: bool) {
        self.0.awake = value;
    }

    #[getter]
    fn m_armour(&self) -> i64 {
        self.0.armour
    }

    #[setter]
    fn set_m_armour(&mut self, value: i64) {
        self.0.armour = value;
    }

    #[getter]
    fn m_absorbs(&self) -> i64 {
        self.0.absorbs
    }

    #[setter]
    fn set_m_absorbs(&mut self, value: i64) {
        self.0.absorbs = value;
    }

    #[getter]
    fn m_opens(&self) -> bool {
        self.0.opens
    }

    #[setter]
    fn set_m_opens(&mut self, value: bool) {
        self.0.opens = value;
    }

    #[getter]
    fn m_cancelled(&self) -> i64 {
        self.0.cancelled
    }

    #[setter]
    fn set_m_cancelled(&mut self, value: i64) {
        self.0.cancelled = value;
    }

    #[getter]
    fn m_escapes(&self) -> i64 {
        self.0.escapes
    }

    #[setter]
    fn set_m_escapes(&mut self, value: i64) {
        self.0.escapes = value;
    }

    /// 0x1CB260: at the begin of a round.
    fn reset(&mut self) {
        self.0.reset();
    }

    fn raises(&self, name: &str) -> PyResult<bool> {
        self.0.raises(name).ok_or_else(|| wrong("no such stat"))
    }

    fn knows(&self, name: &str) -> PyResult<bool> {
        self.0.knows(name).ok_or_else(|| wrong("no such skill"))
    }

    /// How much more of something there is, all together.
    fn part(&self, name: &str) -> PyResult<f32> {
        self.0.part(name).ok_or_else(|| wrong("no such part"))
    }

    /// 0x1EFE40, 0x1EFE50
    fn faster(&self, hovering: bool) -> f64 {
        self.0.faster(hovering)
    }

    /// 0x1CE4F8: how many more blocks the action gauge has.
    fn bars(&self) -> i64 {
        self.0.bars()
    }

    /// 0x1CB1C0: the super gauge before the first round.
    fn begins(&self) -> i64 {
        self.0.begins()
    }

    /// 0x1F0580: at rest, with so much of the health; is it new?
    fn wakes(&mut self, health: f64) -> bool {
        self.0.wakes(health)
    }

    /// 0x1F0798: what it reads when they wake: attack and defence in percent,
    /// and whether it has a guard, or None.
    fn tells(&self) -> Option<(i64, i64, bool)> {
        self.0.tells()
    }

    /// 0x1C98A8: in a rage without a limit one has no guard.
    fn guards(&self) -> bool {
        self.0.guards()
    }

    /// 0x1F0480
    fn revives(&self) -> bool {
        self.0.revives()
    }

    /// 0x1F0AD0: is it hit like this without being moved?
    fn stands(&self, kind: i64, shot: bool) -> bool {
        self.0.stands(kind, shot)
    }

    /// 0x1F0B70
    #[pyo3(signature = (kinds, blows = 0))]
    fn armour(&mut self, kinds: i64, blows: i64) {
        (self.0.armour, self.0.absorbs) = (kinds, blows);
    }

    /// 0x1F0E30: one less, if they are counted.
    fn absorbs(&mut self) {
        self.0.absorb();
    }

    /// 0x1E50B8
    fn drains(&self, count: usize) -> i64 {
        self.0.drains(count)
    }

    /// 0x1F1220: a move right out of a guard, for one level more.
    fn cancels(&self, guarded: bool, gauge: i64, cost: i64) -> bool {
        self.0.cancels(guarded, gauge, cost)
    }

    /// 0x1F1160
    fn hurts(&self) -> f64 {
        self.0.hurts()
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("STATS", STATS.to_vec())?;
    module.add("SYSTEM", SYSTEM.to_vec())?;
    module.add_class::<PyGauged>()?;
    module.add_class::<PySkills>()
}
