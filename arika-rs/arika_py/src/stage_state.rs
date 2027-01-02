//! `c_stage_state`: what breaks on a stage is decided in
//! `arika_rules::stage_state`; `c_native_stage_state_runtime` of Python reads
//! the stage and reports what happened.
use arika_rules::stage_state::{Control, Node, Outcome, StageState};
use pyo3::prelude::*;

/// A control: node, hit points or None, primary and secondary targets.
type Seated = (usize, Option<i64>, Option<usize>, Option<usize>);

#[pyclass(module = "arika.rules", name = "c_stage_state")]
pub struct PyStageState {
    state: StageState,
}

#[pymethods]
impl PyStageState {
    /// `nodes`: the children of each node and whether it is a hit node;
    /// `controls`: node, hit points or None, primary and secondary targets;
    /// `flags`: of each target, in order; `cascade`: what breaking takes
    /// from the controls inside.
    #[new]
    fn new(
        nodes: Vec<(Vec<usize>, bool)>,
        roots: Vec<usize>,
        controls: Vec<Seated>,
        flags: Vec<(usize, i64)>,
        cascade: i64,
    ) -> Self {
        let nodes = nodes
            .into_iter()
            .map(|(children, is_hit)| Node { children, is_hit })
            .collect();
        let controls = controls
            .into_iter()
            .map(|(node, most, primary, secondary)| Control {
                node,
                phase: 0,
                hit_points: most,
                most,
                primary,
                secondary,
            })
            .collect();
        PyStageState {
            state: StageState::new(nodes, roots, controls, flags, cascade),
        }
    }

    fn reset_to_initial(&mut self) {
        self.state.reset_to_initial();
    }

    /// 0x240220
    fn stage_reset(&mut self) {
        self.state.stage_reset();
    }

    /// 0x2403D0: 'survived', 'broken', 'ignored' or 'unknown', and the
    /// controls that broke.
    fn damage(&mut self, node: usize, amount: i64) -> (&'static str, Vec<usize>) {
        let (outcome, broken) = self.state.damage(node, amount);
        let outcome = match outcome {
            Outcome::Survived => "survived",
            Outcome::Broken => "broken",
            Outcome::Ignored => "ignored",
            Outcome::Unknown => "unknown",
        };
        (outcome, broken)
    }

    /// 0x1C4180: those that switched, and those still waiting.
    fn advance(&mut self, passes: usize) -> (Vec<usize>, Vec<usize>) {
        self.state.advance(passes)
    }

    /// 0x240710 alone: false unless it was broken.
    fn switch(&mut self, node: usize) -> bool {
        self.state.switch(node)
    }

    /// 0x240910 alone.
    fn restore(&mut self, node: usize) {
        self.state.restore(node);
    }

    /// Each control: node, phase, hit points and the most of them.
    fn controls(&self) -> Vec<(usize, i64, Option<i64>, Option<i64>)> {
        self.state
            .controls
            .iter()
            .map(|one| (one.node, one.phase, one.hit_points, one.most))
            .collect()
    }

    fn flags(&self) -> Vec<(usize, i64)> {
        self.state.flags.clone()
    }

    fn hit_disabled(&self) -> Vec<usize> {
        self.state.hit_disabled.iter().copied().collect()
    }
}

pub fn add(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyStageState>()
}
