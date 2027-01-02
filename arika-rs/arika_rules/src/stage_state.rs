//! What breaks on a stage, after the kind-6 controls of the EU-beta ELF: hit
//! points (0x2403D0), breaking spreads to the controls inside (0x240860), an
//! update pass switches broken ones to their other half (0x1C4180, 0x240710),
//! and a reset (0x240220, 0x240910). Which nodes are which is read from the
//! file in Python.
use std::collections::{BTreeSet, HashMap};

/// Hidden and without collision; this stops the update pass; and this the
/// draw pass.
pub const INITIAL_MASK: i64 = 0x300;
pub const UPDATE_BLOCK_MASK: i64 = 0x100;
pub const DRAW_BLOCK_MASK: i64 = 0x200;
const WORD: i64 = 0xFFFF_FFFF;

/// A node of the stage: its children, and whether it is a node that is hit.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Node {
    pub children: Vec<usize>,
    pub is_hit: bool,
}

/// A control: where it is in its life, and its hit points, unless its table
/// does not have them.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Control {
    pub node: usize,
    pub phase: i64,
    pub hit_points: Option<i64>,
    pub most: Option<i64>,
    /// What it shows first, and what once broken.
    pub primary: Option<usize>,
    pub secondary: Option<usize>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Outcome {
    Survived,
    Broken,
    /// It starts without hit points, or is broken already.
    Ignored,
    /// Its hit points are not in the table.
    Unknown,
}

#[derive(Clone, Debug, PartialEq)]
pub struct StageState {
    nodes: Vec<Node>,
    roots: Vec<usize>,
    /// What breaking takes from the controls inside.
    cascade: i64,
    pub controls: Vec<Control>,
    index: HashMap<usize, usize>,
    /// The flags of each target, in their order, and as they began.
    pub flags: Vec<(usize, i64)>,
    baseline: Vec<(usize, i64)>,
    pub hit_disabled: BTreeSet<usize>,
}

impl StageState {
    pub fn new(
        nodes: Vec<Node>,
        roots: Vec<usize>,
        controls: Vec<Control>,
        flags: Vec<(usize, i64)>,
        cascade: i64,
    ) -> Self {
        let index = controls
            .iter()
            .enumerate()
            .map(|(at, one)| (one.node, at))
            .collect();
        let mut out = StageState {
            nodes,
            roots,
            cascade,
            controls,
            index,
            baseline: flags.clone(),
            flags,
            hit_disabled: BTreeSet::new(),
        };
        out.reset_to_initial();
        out
    }

    pub fn control(&self, node: usize) -> Option<&Control> {
        self.index.get(&node).map(|at| &self.controls[*at])
    }

    fn control_mut(&mut self, node: usize) -> Option<&mut Control> {
        self.index.get(&node).map(|at| &mut self.controls[*at])
    }

    pub fn flags_of(&self, node: usize) -> i64 {
        self.flags
            .iter()
            .find(|(one, _)| *one == node)
            .map_or(0, |(_, flags)| *flags)
    }

    fn change_flags(&mut self, node: usize, change: impl FnOnce(i64) -> i64) {
        match self.flags.iter_mut().find(|(one, _)| *one == node) {
            Some((_, flags)) => *flags = change(*flags),
            None => self.flags.push((node, change(0))),
        }
    }

    fn preorder(&self, root: usize) -> Vec<usize> {
        let (mut out, mut stack) = (Vec::new(), vec![root]);
        while let Some(index) = stack.pop() {
            out.push(index);
            stack.extend(self.nodes[index].children.iter().rev());
        }
        out
    }

    fn postorder(&self, root: usize, out: &mut Vec<usize>) {
        for &child in &self.nodes[root].children {
            self.postorder(child, out);
        }
        out.push(root);
    }

    /// Sets 0x300, and no hit node below it is met (0x2409A0).
    fn suppress(&mut self, target: usize) {
        self.change_flags(target, |flags| flags | INITIAL_MASK);
        for index in self.preorder(target) {
            if self.nodes[index].is_hit {
                self.hit_disabled.insert(index);
            }
        }
    }

    /// Clears 0x300; hit nodes are met again, and nested controls re-seat.
    fn reveal(&mut self, target: usize) {
        self.change_flags(target, |flags| flags & !INITIAL_MASK & WORD);
        self.reveal_subtree(target);
    }

    /// 0x2409F0: a nested control re-seats its own two targets, and its other
    /// children are not visited.
    fn reveal_subtree(&mut self, index: usize) {
        if self.control(index).is_some() {
            self.seat(index);
            return;
        }
        if self.nodes[index].is_hit {
            self.hit_disabled.remove(&index);
        }
        for child in self.nodes[index].children.clone() {
            self.reveal_subtree(child);
        }
    }

    /// 0x240910: reveals the primary, then suppresses the secondary.
    fn seat(&mut self, node: usize) {
        let Some(&Control {
            primary, secondary, ..
        }) = self.control(node)
        else {
            return;
        };
        if let Some(primary) = primary {
            self.reveal(primary);
        }
        if let Some(secondary) = secondary {
            self.suppress(secondary);
        }
    }

    fn refill(&mut self) {
        for control in &mut self.controls {
            control.phase = 0;
            control.hit_points = control.most;
        }
    }

    /// As the loader left it: children are done before a control binds its
    /// targets.
    pub fn reset_to_initial(&mut self) {
        self.flags = self.baseline.clone();
        self.hit_disabled.clear();
        self.refill();
        let mut order = Vec::new();
        for root in self.roots.clone() {
            self.postorder(root, &mut order);
        }
        for index in order {
            if self.control(index).is_some() {
                self.seat(index);
            }
        }
    }

    /// 0x240220: refills hit points, then re-seats the outermost controls.
    pub fn stage_reset(&mut self) {
        self.refill();
        for root in self.roots.clone() {
            let mut stack = vec![root];
            while let Some(index) = stack.pop() {
                if self.control(index).is_some() {
                    self.seat(index);
                } else {
                    stack.extend(self.nodes[index].children.iter().rev());
                }
            }
        }
    }

    /// 0x2403D0: so much damage; and the controls that broke of it, inside
    /// ones after.
    pub fn damage(&mut self, node: usize, amount: i64) -> (Outcome, Vec<usize>) {
        let mut broken = Vec::new();
        let outcome = self.hurt(node, amount, &mut broken);
        (outcome, broken)
    }

    fn hurt(&mut self, node: usize, amount: i64, broken: &mut Vec<usize>) -> Outcome {
        let cascade = self.cascade;
        let Some(control) = self.control_mut(node) else {
            return Outcome::Unknown;
        };
        let Some(left) = control.hit_points else {
            return Outcome::Unknown;
        };
        if left <= 0 {
            return Outcome::Ignored;
        }
        control.hit_points = Some(left - amount);
        if left - amount > 0 {
            return Outcome::Survived;
        }
        control.phase = 1;
        let primary = control.primary;
        broken.push(node);
        if let Some(primary) = primary {
            for index in self.preorder(primary) {
                // 0x240860 skips a control whose own object has both bits set.
                if self.control(index).is_some()
                    && self.flags_of(index) & INITIAL_MASK != INITIAL_MASK
                {
                    self.hurt(index, cascade, broken);
                }
            }
        }
        Outcome::Broken
    }

    /// Update passes (0x1C4180): broken controls switch their targets. Those
    /// that switched, and those broken but still waiting inside a hidden one.
    pub fn advance(&mut self, passes: usize) -> (Vec<usize>, Vec<usize>) {
        let mut switched = Vec::new();
        for _ in 0..passes {
            for root in self.roots.clone() {
                self.update(root, &mut switched);
            }
        }
        let waiting = self
            .controls
            .iter()
            .filter(|one| one.phase == 1)
            .map(|one| one.node)
            .collect();
        (switched, waiting)
    }

    fn update(&mut self, index: usize, switched: &mut Vec<usize>) {
        if self.flags_of(index) & UPDATE_BLOCK_MASK != 0 {
            return;
        }
        if self.control(index).is_some_and(|one| one.phase == 1) {
            self.turn(index);
            switched.push(index);
        }
        for child in self.nodes[index].children.clone() {
            self.update(child, switched);
        }
    }

    fn turn(&mut self, node: usize) {
        let Some(&Control {
            primary, secondary, ..
        }) = self.control(node)
        else {
            return;
        };
        if let Some(primary) = primary {
            self.suppress(primary);
        }
        if let Some(secondary) = secondary {
            self.reveal(secondary);
        }
        if let Some(control) = self.control_mut(node) {
            control.phase += 1;
        }
    }

    /// 0x240710 alone on one control; only a broken one switches.
    pub fn switch(&mut self, node: usize) -> bool {
        let broken = self.control(node).is_some_and(|one| one.phase == 1);
        if broken {
            self.turn(node);
        }
        broken
    }

    /// 0x240910 alone on one control; phase and hit points stay.
    pub fn restore(&mut self, node: usize) {
        self.seat(node);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A root with a crate (1) of two halves (2, 3); inside the first half a
    /// pot (4) of two halves (5, 6); hit nodes below the halves.
    fn stage() -> StageState {
        let node = |children: Vec<usize>, is_hit| Node { children, is_hit };
        let nodes = vec![
            node(vec![1], false),
            node(vec![2, 3], false),
            node(vec![4, 7], false),
            node(vec![8], false),
            node(vec![5, 6], false),
            node(vec![], true),
            node(vec![], true),
            node(vec![], true),
            node(vec![], true),
        ];
        let control = |node, most, primary, secondary| Control {
            node,
            phase: 0,
            hit_points: Some(most),
            most: Some(most),
            primary: Some(primary),
            secondary: Some(secondary),
        };
        let flags = [2, 3, 5, 6].map(|one| (one, 0)).to_vec();
        StageState::new(
            nodes,
            vec![0],
            vec![control(1, 100, 2, 3), control(4, 30, 5, 6)],
            flags,
            50,
        )
    }

    #[test]
    fn breaking_spreads_inside_and_switches_halves() {
        let mut one = stage();
        assert_eq!(one.hit_disabled, BTreeSet::from([6, 8]));
        assert_eq!(one.damage(1, 60), (Outcome::Survived, vec![]));
        assert_eq!(one.damage(1, 40), (Outcome::Broken, vec![1, 4]));
        assert_eq!(one.damage(1, 40).0, Outcome::Ignored);
        assert_eq!(one.advance(1), (vec![1], vec![4]));
        assert_eq!(one.flags_of(2) & INITIAL_MASK, INITIAL_MASK);
        assert_eq!(one.hit_disabled, BTreeSet::from([5, 6, 7]));
        one.reset_to_initial();
        assert_eq!(
            (one.control(1).unwrap().hit_points, one.hit_disabled.clone()),
            (Some(100), BTreeSet::from([6, 8]))
        );
    }
}
