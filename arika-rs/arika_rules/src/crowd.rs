//! More than two on a stage at once: not in the original game.
//!
//! Those who enter wait in a row. Some of them fight at a time, each against
//! whoever is near or hit it last. Who has no health left makes room for the
//! next, and the last one who stands wins.
use std::collections::VecDeque;
use std::f64::consts::TAU;

use crate::homing::{BREAKS_OFF, HOMES, HOMES_HARD, THROWN_OFF};
use crate::matches::{exchange, Scene, Spot, GRABBING};
use crate::rounds::Winner;
use crate::space::{distance, dot, length, sub, Point};

/// Frames: who is beaten lies there, and the next one comes after that.
const LIES_FOR: i64 = 150;
const COMES_AFTER: i64 = 50;
/// Frames that tell who is out.
const OUT_FOR: i64 = 120;
/// Who enters comes from above, so near to the fight.
const FROM_ABOVE: f64 = 45.0;
const ENTERS_NEAR: f64 = 60.0;
/// Around the middle of where a match begins.
const ROOM: f64 = 15.0;
/// How wide somebody is beside a wall.
const WIDE: f64 = 2.0;
/// Frames until another one may be a better target, so much nearer, and until
/// the computer looks for somebody else.
const LOOKS_AGAIN: i64 = 90;
const CLOSER: f64 = 0.6;
const MIXES: i64 = 300;
/// While others wait, all is over sooner.
const FRAIL: f64 = 2.5;
/// From the opponent; 100 in a match.
const FARTHEST: f64 = 110.0;

/// States of a fighter.
const FALL: i64 = 35;
const HIT: i64 = 36;
const GUARDED: i64 = 44;
const GRABS: i64 = 49;
const THROWS: i64 = 50;
const HELD: i64 = 51;
const ATTACK: i64 = 53;
const SPECIAL: i64 = 54;
const CAUGHT: [i64; 2] = [HELD, GUARDED];
/// Nobody turns to another one in these.
const BUSY: [i64; 11] = [
    ATTACK, GRABS, SPECIAL, THROWS, HIT, GUARDED, HELD, HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF,
];

/// Fighters by their places.
pub trait People {
    fn count(&self) -> usize;
    fn state(&self, who: usize) -> i64;
    fn position(&self, who: usize) -> Point;
    fn is_beaten(&self, who: usize) -> bool;
    /// Somebody plays it, not the computer.
    fn is_played(&self, who: usize) -> bool;
    /// Its opponent.
    fn other(&self, who: usize) -> Option<usize>;
    fn set_other(&self, who: usize, other: usize);
    /// It is not on the stage.
    fn is_absent(&self, who: usize) -> bool;
    fn set_absent(&self, who: usize, is: bool);
    fn set_tether(&self, who: usize, most: f64);
    /// How much more hits take from it, and that no hit is its first.
    fn begin_in_crowd(&self, who: usize, frail: f64);
}

/// What only a crowd needs of a match.
pub trait Ring: Scene {
    /// Does the round go on?
    fn is_on(&self) -> bool;
    /// Its buttons and hits do not count any more.
    fn lies(&self, who: usize);
    fn finish(&self, last: Winner);
    /// It comes from there, above a floor so high.
    fn enters(&self, who: usize, place: Point, floor: f64);
    /// It looks at its opponent and begins this state, in which it falls.
    fn falls(&self, who: usize, state: i64);
    /// From 0 to 1.
    fn chance(&self) -> f64;
    fn ground(&self, x: f64, z: f64) -> Point;
    fn is_walled(&self, start: Point, end: Point, wide: f64) -> bool;
    /// Where a match begins, as the last way out.
    fn start(&self) -> [f64; 2];
    fn watch(&self, pair: [usize; 2]);
    /// From the left to the right of the picture.
    fn across(&self) -> Point;
    /// It is to the right of its opponent.
    fn set_mirrored(&self, who: usize, is: bool);
}

#[derive(Clone, Debug)]
pub struct Crowd {
    pub at_once: usize,
    /// Who waits for its turn.
    pub queue: VecDeque<usize>,
    /// Who was told to be out last, and for how long.
    pub told: Option<(usize, i64)>,
    /// Whom the camera follows.
    pub watched: usize,
    /// Frames: how long they lie there, and have the same opponent.
    downs: Vec<i64>,
    looks: Vec<i64>,
    waits: i64,
}

fn pairs(all: &[usize]) -> impl Iterator<Item = [usize; 2]> + '_ {
    let after = |(place, &one)| all[place + 1..].iter().map(move |&two| [one, two]);
    all.iter().enumerate().flat_map(after)
}

/// Along the floor.
fn apart(one: Point, two: Point) -> f64 {
    length(&[one[0] - two[0], one[2] - two[2]])
}

/// All that are on the stage, also who was just beaten.
pub fn inside(people: &(impl People + ?Sized)) -> Vec<usize> {
    let all = 0..people.count();
    all.filter(|&who| !people.is_absent(who)).collect()
}

pub fn standing(people: &(impl People + ?Sized)) -> Vec<usize> {
    let mut all = inside(people);
    all.retain(|&who| !people.is_beaten(who));
    all
}

/// Does one of them hold the other?
fn is_together(people: &impl People, one: usize, two: usize) -> bool {
    let caught = |one, two| CAUGHT.contains(&people.state(one)) && people.other(one) == Some(two);
    caught(one, two) || caught(two, one)
}

/// Does it hold somebody, or is held?
fn is_bound(people: &impl People, who: usize) -> bool {
    let state = people.state(who);
    state == THROWS
        || CAUGHT.contains(&state)
        || inside(people)
            .into_iter()
            .any(|one| CAUGHT.contains(&people.state(one)) && people.other(one) == Some(who))
}

/// Who may be hit by it: nobody who holds somebody else, or is held.
pub fn foes(people: &impl People, who: usize) -> Vec<usize> {
    let mut all = standing(people);
    all.retain(|&one| one != who && is_foe(people, one, who));
    all
}

fn is_foe(people: &impl People, one: usize, who: usize) -> bool {
    !is_bound(people, one) || is_together(people, one, who)
}

/// The best target: near, and not everybody's already.
fn nearest(people: &impl People, who: usize, but: Option<usize>) -> Option<usize> {
    let mut all = standing(people);
    all.retain(|&one| one != who);
    let aimed: Vec<_> = all.iter().map(|&one| people.other(one)).collect();
    let here = people.position(who);
    let far = |one| {
        let many = aimed.iter().filter(|&&other| other == Some(one)).count();
        distance(people.position(one), here) * (1.0 + 0.5 * many as f64)
    };
    let others = all.iter().filter(|&&one| Some(one) != but);
    let others = others.map(|&one| (far(one), one));
    let best = others.min_by(|(one, _), (two, _)| one.total_cmp(two));
    best.map(|(_, one)| one)
}

/// The places of so many around the middle of a line, `at_once` in a circle.
pub fn circle(line: [f64; 4], at_once: usize, count: usize) -> Vec<[f64; 2]> {
    let (x, z) = ((line[0] + line[2]) / 2.0, (line[1] + line[3]) / 2.0);
    let first = (line[2] - line[0]).atan2(line[3] - line[1]);
    let round = at_once.min(count) as f64;
    let far = ROOM.max(ROOM * round / 4.0);
    let place = |index| {
        let angle = first + TAU * index as f64 / round;
        [x - far * angle.sin(), z - far * angle.cos()]
    };
    (0..count).map(place).collect()
}

impl Crowd {
    /// The first ones are on the stage.
    pub fn new(people: &impl People, at_once: usize) -> Self {
        let count = people.count();
        let queue: VecDeque<usize> = (at_once..count).collect();
        let frail = if queue.is_empty() { 1.0 } else { FRAIL };
        for who in 0..count {
            people.set_absent(who, who >= at_once);
            people.begin_in_crowd(who, frail);
        }
        for who in 0..count {
            if let Some(other) = nearest(people, who, None) {
                people.set_other(who, other);
            }
        }
        Self {
            at_once,
            queue,
            told: None,
            watched: 0,
            downs: vec![0; count],
            looks: vec![0; count],
            waits: 0,
        }
    }

    /// Who is watched, and its opponent.
    pub fn pair(&self, people: &impl People) -> [usize; 2] {
        let other = people.other(self.watched);
        [self.watched, other.unwrap_or(self.watched)]
    }

    /// How many may still win.
    pub fn left(&self, people: &impl People) -> usize {
        standing(people).len() + self.queue.len()
    }

    /// A player wants another opponent: the next one around it.
    pub fn turn_to_next(&mut self, people: &impl People, who: usize) {
        let mut others = standing(people);
        if !others.contains(&who) || BUSY.contains(&people.state(who)) || others.len() < 3 {
            return;
        }
        others.retain(|&one| one != who);
        let now = people.other(who);
        let place = others.iter().position(|&one| Some(one) == now);
        let next = place.map_or(0, |place| (place + 1) % others.len());
        people.set_other(who, others[next]);
        self.looks[who] = -4 * LOOKS_AGAIN; // and keeps it a while
    }

    /// One frame: as that of a match, with each of them against each.
    pub fn step(&mut self, scene: &impl Ring, buttons: &[i64]) {
        let inside = inside(scene);
        for &who in &inside {
            scene.clear_news(who);
        }
        for &who in &inside {
            scene.step(who, buttons.get(who).copied().unwrap_or(0));
        }
        for [one, two] in pairs(&inside) {
            // Who is held stays where the hand is.
            if !(is_bound(scene, one) || is_bound(scene, two)) || is_together(scene, one, two) {
                scene.push_apart(one, two);
            }
        }
        for &who in &inside {
            scene.settle(who);
        }
        scene.shots_fly();
        scene.pose();
        self.blows(scene, &inside);
        self.targets(scene);
        scene.watch(self.pair(scene));
        scene.camera_step();
        self.mirror(scene);
        for &who in &inside {
            scene.look(who);
        }
        self.row(scene);
    }

    fn blows(&self, scene: &impl Ring, inside: &[usize]) {
        let mut met = vec![false; scene.count()];
        for pair in pairs(inside) {
            for entry in exchange(scene, pair, Some(self)) {
                met[entry.who] = true;
            }
        }
        for &who in inside {
            scene.set_met(who, met[who]);
            if let Some(hit) = scene.strikes(who, true) {
                scene.smash(who, &hit);
            }
        }
        scene.shots_meet();
    }

    /// Does the hit of one reach the other? Then it is between them now.
    pub fn meets<S: Scene>(&self, scene: &S, one: usize, two: usize, hit: &S::Hit) -> Option<Spot> {
        if scene.is_absent(two)
            || scene.is_beaten(two)
            || !is_foe(scene, two, one)
            || scene.is_beaten(one)
            || scene.flags(hit) & GRABBING != 0 && scene.other(one) != Some(two)
        {
            return None;
        }
        let spot = scene.meets(one, two, hit)?;
        if scene.state(one) == ATTACK {
            scene.set_other(one, two);
        }
        if !is_bound(scene, two) {
            scene.set_other(two, one);
        }
        Some(spot)
    }

    /// Who goes for whom from now on.
    pub fn targets(&mut self, people: &impl People) {
        let standing = standing(people);
        for &who in &standing {
            self.looks[who] += 1;
            let age = self.looks[who];
            if BUSY.contains(&people.state(who)) || is_bound(people, who) {
                continue;
            }
            if self.strays(people, who) {
                // All stay in one picture.
                people.set_other(who, self.watched);
                self.looks[who] = 0;
                continue;
            }
            let other = people.other(who).filter(|one| standing.contains(one));
            if other.is_some() && age < LOOKS_AGAIN {
                continue;
            }
            // Or two pairs would remain.
            let mixes = !people.is_played(who) && age >= MIXES;
            let but = people.other(who).filter(|_| mixes);
            let Some(best) = nearest(people, who, but) else {
                continue;
            };
            let here = people.position(who);
            let far = |one| distance(people.position(one), here);
            let is_better = other
                .is_none_or(|other| best != other && (mixes || far(best) < CLOSER * far(other)));
            if is_better {
                people.set_other(who, best);
                self.looks[who] = 0;
            }
        }
        for &who in &standing {
            // Never pulled, only held back.
            let other = people.other(who).unwrap_or(who);
            let far = apart(people.position(who), people.position(other));
            people.set_tether(who, FARTHEST.max(far));
        }
        if !standing.contains(&self.watched) {
            let own = standing.iter().find(|&&who| people.is_played(who));
            self.watched = *own.or(standing.first()).unwrap_or(&self.watched);
        }
    }

    /// Is it too far from the one whom the camera follows?
    fn strays(&self, people: &impl People, who: usize) -> bool {
        !people.is_played(who)
            && foes(people, who).contains(&self.watched)
            && apart(people.position(who), people.position(self.watched)) > FARTHEST
    }

    /// Ahead is where its opponent is in the picture.
    fn mirror(&self, scene: &impl Ring) {
        let (across, pair) = (scene.across(), self.pair(scene));
        for who in inside(scene) {
            let Some(other) = scene.other(who).filter(|_| !pair.contains(&who)) else {
                continue;
            };
            let way = sub(scene.position(who), scene.position(other));
            scene.set_mirrored(who, dot(across, way) > 0.0);
        }
    }

    /// Who is beaten goes, and the next one comes from above.
    pub fn row(&mut self, scene: &impl Ring) {
        self.told = self
            .told
            .and_then(|(who, age)| (age < OUT_FOR).then_some((who, age + 1)));
        if !scene.is_on() {
            return;
        }
        for who in 0..scene.count() {
            if scene.is_absent(who) || !scene.is_beaten(who) {
                continue;
            }
            self.downs[who] += 1;
            scene.lies(who);
            if self.downs[who] >= LIES_FOR
                && !is_bound(scene, who)
                && (!self.queue.is_empty() || standing(scene).len() > 1)
            {
                self.leave(scene, who);
            }
        }
        let standing = standing(scene);
        if standing.len() < self.at_once && !self.queue.is_empty() {
            self.waits += 1;
            if self.waits >= COMES_AFTER {
                self.waits = 0;
                if let Some(next) = self.queue.pop_front() {
                    self.enters(scene, next);
                }
            }
        } else if standing.len() < 2 {
            let last = standing.first();
            scene.finish(last.map_or(Winner::Nobody, |&who| Winner::Fighter(who)));
        }
    }

    pub fn leave(&mut self, scene: &impl Scene, who: usize) {
        self.told = Some((who, 0));
        scene.set_absent(who, true);
        scene.clear_news(who);
        for one in standing(scene) {
            if scene.other(one) == Some(who) {
                scene.set_other(one, nearest(scene, one, None).unwrap_or(who));
            }
        }
    }

    fn enters(&self, scene: &impl Ring, who: usize) {
        scene.set_absent(who, false);
        let [x, y, z] = self.free_place(scene);
        scene.enters(who, [x, y + FROM_ABOVE, z], y);
        scene.set_other(who, nearest(scene, who, None).unwrap_or(self.watched));
        scene.falls(who, FALL);
    }

    /// Near the fight, with room around it, and not behind a wall.
    fn free_place(&self, scene: &impl Ring) -> Point {
        let others: Vec<Point> = inside(scene)
            .into_iter()
            .map(|who| scene.position(who))
            .collect();
        let middle = scene.position(self.watched);
        let room = |spot: Point| {
            let far = others.iter().map(|&other| distance(spot, other));
            far.reduce(f64::min).unwrap_or(0.0)
        };
        let mut best: Option<(f64, Point)> = None;
        for index in 0..12 {
            let way = TAU * (f64::from(index) + scene.chance()) / 12.0;
            let far = ENTERS_NEAR * (0.4 + 0.6 * scene.chance());
            let spot = scene.ground(middle[0] + far * way.sin(), middle[2] + far * way.cos());
            if !scene.is_walled(middle, spot, WIDE) {
                let room = room(spot);
                if best.is_none_or(|(most, _)| room > most) {
                    best = Some((room, spot));
                }
            }
        }
        best.map_or_else(
            || {
                let [x, z] = scene.start();
                scene.ground(x, z)
            },
            |(_, spot)| spot,
        )
    }
}

#[cfg(test)]
mod tests {
    use std::cell::{Cell, RefCell};

    use super::*;

    #[derive(Clone, Default)]
    struct One {
        place: Point,
        state: i64,
        health: i64,
        other: Option<usize>,
        absent: bool,
        computer: bool,
        met: bool,
    }

    /// Fighters without bodies: the blow of each in `ATTACK` meets all.
    #[derive(Default)]
    struct Flat {
        all: RefCell<Vec<One>>,
        last: Cell<Option<Winner>>,
    }

    impl Flat {
        fn new(places: &[[f64; 2]]) -> Self {
            let one = |&[x, z]: &[f64; 2]| One {
                place: [x, 0.0, z],
                health: 250,
                ..One::default()
            };
            Self {
                all: RefCell::new(places.iter().map(one).collect()),
                ..Self::default()
            }
        }

        fn change(&self, who: usize, what: impl FnOnce(&mut One)) {
            what(&mut self.all.borrow_mut()[who]);
        }
    }

    impl People for Flat {
        fn count(&self) -> usize {
            self.all.borrow().len()
        }
        fn state(&self, who: usize) -> i64 {
            self.all.borrow()[who].state
        }
        fn position(&self, who: usize) -> Point {
            self.all.borrow()[who].place
        }
        fn is_beaten(&self, who: usize) -> bool {
            self.all.borrow()[who].health <= 0
        }
        fn is_played(&self, who: usize) -> bool {
            !self.all.borrow()[who].computer
        }
        fn other(&self, who: usize) -> Option<usize> {
            self.all.borrow()[who].other
        }
        fn set_other(&self, who: usize, other: usize) {
            self.change(who, |one| one.other = Some(other));
        }
        fn is_absent(&self, who: usize) -> bool {
            self.all.borrow()[who].absent
        }
        fn set_absent(&self, who: usize, is: bool) {
            self.change(who, |one| one.absent = is);
        }
        fn set_tether(&self, _: usize, _: f64) {}
        fn begin_in_crowd(&self, _: usize, _: f64) {}
    }

    impl Scene for Flat {
        type Hit = i64;

        fn clear_news(&self, _: usize) {}
        fn step(&self, _: usize, _: i64) {}
        fn push_apart(&self, _: usize, _: usize) {}
        fn settle(&self, _: usize) {}
        fn look(&self, _: usize) {}
        fn shots_fly(&self) {}
        fn pose(&self) {}
        fn shots_meet(&self) {}
        fn camera_step(&self) {}
        fn waits_for(&self, _: usize) -> Option<i64> {
            None
        }
        fn swings(&self, _: usize) -> bool {
            false
        }
        fn strikes(&self, who: usize, _: bool) -> Option<i64> {
            (self.state(who) == ATTACK).then_some(0)
        }
        fn flags(&self, hit: &i64) -> i64 {
            *hit
        }
        fn meets(&self, _: usize, _: usize, _: &i64) -> Option<Spot> {
            Some(None)
        }
        fn is_safe(&self, _: usize) -> bool {
            false
        }
        fn is_ungrabbed(&self, _: usize) -> bool {
            false
        }
        fn angle(&self, _: usize) -> f64 {
            0.0
        }
        fn parries(&self, _: usize, _: usize) {}
        fn connects(&self, _: usize) {}
        fn set_met(&self, who: usize, is: bool) {
            self.change(who, |one| one.met = is);
        }
        fn grabs(&self, _: usize, _: usize, _: &i64, _: bool) {}
        fn take(&self, who: usize, _: &i64, _: usize, _: f64, _: Spot) {
            self.change(who, |one| one.health -= 100);
        }
        fn has_touched(&self, _: usize) {}
        fn smash(&self, _: usize, _: &i64) {}
        fn is_first_over(&self, _: usize) -> bool {
            true
        }
        fn end_first(&self, _: usize) {}
    }

    impl Ring for Flat {
        fn is_on(&self) -> bool {
            true
        }
        fn lies(&self, _: usize) {}
        fn finish(&self, last: Winner) {
            self.last.set(Some(last));
        }
        fn enters(&self, who: usize, place: Point, _: f64) {
            self.change(who, |one| one.place = place);
        }
        fn falls(&self, _: usize, _: i64) {}
        fn chance(&self) -> f64 {
            0.5
        }
        fn ground(&self, x: f64, z: f64) -> Point {
            [x, 0.0, z]
        }
        fn is_walled(&self, _: Point, _: Point, _: f64) -> bool {
            false
        }
        fn start(&self) -> [f64; 2] {
            [0.0; 2]
        }
        fn watch(&self, _: [usize; 2]) {}
        fn across(&self) -> Point {
            [1.0, 0.0, 0.0]
        }
        fn set_mirrored(&self, _: usize, _: bool) {}
    }

    #[test]
    fn each_goes_for_who_is_near() {
        let flat = Flat::new(&[[0.0, 0.0], [20.0, 0.0], [100.0, 0.0], [120.0, 0.0]]);
        let mut crowd = Crowd::new(&flat, 4);
        let others: Vec<_> = (0..4).map(|who| flat.other(who)).collect();
        assert_eq!(others, [Some(1), Some(0), Some(3), Some(2)]);
        flat.change(0, |one| one.place[0] = 95.0);
        for _ in 0..200 {
            crowd.targets(&flat);
        }
        assert_eq!(flat.other(0), Some(2));
    }

    #[test]
    fn a_blow_makes_them_opponents() {
        let flat = Flat::new(&[[0.0, 0.0], [20.0, 0.0], [30.0, 0.0]]);
        let crowd = Crowd::new(&flat, 4);
        flat.change(0, |one| one.state = ATTACK);
        assert_eq!(crowd.meets(&flat, 0, 2, &0), Some(None));
        assert_eq!((flat.other(0), flat.other(2)), (Some(2), Some(0)));
        // Who holds somebody, or is held, is left alone by the others.
        flat.change(1, |one| (one.state, one.other) = (HELD, Some(2)));
        assert_eq!(crowd.meets(&flat, 0, 1, &0), None);
        assert_eq!(crowd.meets(&flat, 0, 2, &0), None);
        assert_eq!(crowd.meets(&flat, 2, 1, &0), Some(None));
    }

    #[test]
    fn two_blows_at_once_meet_both() {
        let flat = Flat::new(&[[0.0, 0.0], [20.0, 0.0]]);
        flat.change(0, |one| one.state = ATTACK);
        let who_was_met = || {
            let met = exchange(&flat, [0, 1], None);
            met.iter().map(|entry| entry.who).collect::<Vec<_>>()
        };
        assert_eq!(who_was_met(), [1]);
        flat.change(1, |one| one.state = ATTACK);
        assert_eq!(who_was_met(), [0, 1]);
        assert_eq!(flat.all.borrow()[0].health, 150);
        assert_eq!(flat.all.borrow()[1].health, 50);
    }

    #[test]
    fn the_next_one_comes_and_the_last_one_wins() {
        let flat = Flat::new(&[[0.0, 0.0], [20.0, 0.0], [0.0, 0.0]]);
        let mut crowd = Crowd::new(&flat, 2);
        assert_eq!((crowd.left(&flat), flat.is_absent(2)), (3, true));
        flat.change(1, |one| one.health = 0);
        for _ in 0..LIES_FOR {
            crowd.step(&flat, &[]);
        }
        assert!(flat.is_absent(1) && !flat.is_absent(2));
        assert_eq!(flat.position(2)[1], FROM_ABOVE);
        assert_eq!((crowd.pair(&flat), crowd.left(&flat)), ([0, 2], 2));
        assert_eq!(flat.last.get(), None);
        flat.change(0, |one| one.health = 0);
        crowd.step(&flat, &[]);
        assert_eq!(flat.last.get(), Some(Winner::Fighter(2)));
        assert_eq!(crowd.watched, 2);
    }

    #[test]
    fn a_computer_comes_back_and_a_player_goes_where_it_likes() {
        let flat = Flat::new(&[[0.0, 0.0], [20.0, 0.0], [0.0, 300.0], [20.0, 300.0]]);
        let mut crowd = Crowd::new(&flat, 4);
        crowd.targets(&flat);
        assert_eq!(flat.other(2), Some(3));
        flat.change(2, |one| one.computer = true);
        crowd.targets(&flat);
        assert_eq!(flat.other(2), Some(0));
        crowd.turn_to_next(&flat, 0);
        assert_eq!(flat.other(0), Some(2));
    }
}
