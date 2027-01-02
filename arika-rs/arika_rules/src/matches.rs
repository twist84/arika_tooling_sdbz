//! One frame of a match, and whose blows meet whom.
use crate::crowd::{Crowd, People};
use crate::space::Point;

/// Flags of a hit: what belongs to a throw, and what grabs.
const FOR_THROWS: i64 = 0xD00;
pub const GRABBING: i64 = 0x100;

/// Where a blow meets somebody, if that is known.
pub type Spot = Option<Point>;

/// The fighters of a match, by their places, and all that is around them.
pub trait Scene: People {
    type Hit: Clone;

    fn clear_news(&self, who: usize);
    /// Its frame, with the buttons that are held.
    fn step(&self, who: usize, held: i64);
    fn push_apart(&self, one: usize, two: usize);
    fn settle(&self, who: usize);
    fn look(&self, who: usize);

    /// Shots fly on from where the hands were.
    fn shots_fly(&self);
    /// All have moved; new shots begin where the hands are by now.
    fn pose(&self);
    /// What the shots meet.
    fn shots_meet(&self);
    fn camera_step(&self);

    /// The hit of a parry that waits for a blow.
    fn waits_for(&self, who: usize) -> Option<Self::Hit>;
    fn swings(&self, who: usize) -> bool;
    /// The hit that counts now; `again` also if it met somebody before.
    fn strikes(&self, who: usize, again: bool) -> Option<Self::Hit>;
    fn flags(&self, hit: &Self::Hit) -> i64;
    fn meets(&self, one: usize, two: usize, hit: &Self::Hit) -> Option<Spot>;
    /// Nobody hits it now, or grabs it.
    fn is_safe(&self, who: usize) -> bool;
    fn is_ungrabbed(&self, who: usize) -> bool;
    fn angle(&self, who: usize) -> f64;

    fn parries(&self, one: usize, two: usize);
    fn connects(&self, who: usize);
    /// A blow met it in this frame.
    fn set_met(&self, who: usize, is: bool);
    /// `in_time`: a blow met the one who grabs at the same time.
    fn grabs(&self, one: usize, two: usize, hit: &Self::Hit, in_time: bool);
    fn take(&self, who: usize, hit: &Self::Hit, by: usize, angle: f64, spot: Spot);
    /// What its move does when it hits.
    fn has_touched(&self, who: usize);
    /// A blow meets the stage.
    fn smash(&self, who: usize, hit: &Self::Hit);

    /// The first hit of the round is over.
    fn is_first_over(&self, who: usize) -> bool;
    fn end_first(&self, who: usize);
}

/// A hit that met somebody, and which way who did it faced.
pub struct Meeting<H> {
    pub who: usize,
    pub hit: H,
    pub by: usize,
    pub angle: f64,
    spot: Spot,
}

/// 0x2ADAF0, 0x1CC220: whose blows meet the other, and what they do. In a
/// match they meet the stage and shots as well.
pub fn exchange<S: Scene>(
    scene: &S,
    pair: [usize; 2],
    crowd: Option<&Crowd>,
) -> Vec<Meeting<S::Hit>> {
    let meets = |one, two, hit: &S::Hit| match crowd {
        Some(crowd) => crowd.meets(scene, one, two, hit),
        None => scene.meets(one, two, hit),
    };
    let mut met: Vec<Meeting<S::Hit>> = Vec::new();
    for [one, two] in [pair, [pair[1], pair[0]]] {
        let entry = |hit, spot| Meeting {
            who: two,
            hit,
            by: one,
            angle: scene.angle(one),
            spot,
        };
        if let Some(hit) = scene.waits_for(one) {
            let spot = scene.swings(two).then(|| meets(one, two, &hit)).flatten();
            if let Some(spot) = spot {
                // 0x2AE1A0: also what met it in this frame is gone.
                scene.parries(one, two);
                met.retain(|entry| entry.who != one);
                met.push(entry(hit, spot));
            }
        }
        if let Some(hit) = scene.strikes(one, false) {
            let grabs = scene.flags(&hit) & GRABBING != 0;
            if !scene.is_safe(two) && !(grabs && scene.is_ungrabbed(two)) {
                if let Some(spot) = meets(one, two, &hit) {
                    scene.connects(one);
                    met.push(entry(hit, spot));
                }
            }
        }
        if crowd.is_none() {
            if let Some(hit) = scene.strikes(one, true) {
                scene.smash(one, &hit); // 0x2AE200
            }
        }
    }
    for who in pair {
        scene.set_met(who, met.iter().any(|entry| entry.who == who));
    }
    met.sort_by_key(|entry| entry.who != pair[0]);
    for entry in &met {
        if scene.flags(&entry.hit) & GRABBING != 0 {
            // 0x30D180
            let is_blow = |other: &Meeting<S::Hit>| {
                other.who == entry.by && scene.flags(&other.hit) & FOR_THROWS == 0
            };
            let in_time = met.iter().any(is_blow);
            scene.grabs(entry.by, entry.who, &entry.hit, in_time);
        } else {
            // The last one tells where.
            let same = met.iter().rev().find(|other| other.who == entry.who);
            let spot = same.and_then(|other| other.spot);
            scene.take(entry.who, &entry.hit, entry.by, entry.angle, spot);
            scene.has_touched(entry.by);
        }
    }
    if crowd.is_none() {
        scene.shots_meet();
    }
    if pair.iter().any(|&who| scene.is_first_over(who)) {
        pair.iter().for_each(|&who| scene.end_first(who)); // 0x2AD860
    }
    met
}

/// One frame of two fighters. Without `has_blows` nothing meets anything.
pub fn step<S: Scene>(scene: &S, buttons: [i64; 2], has_blows: bool) -> Vec<Meeting<S::Hit>> {
    for who in 0..2 {
        scene.clear_news(who); // one may tell for the other
    }
    for (who, held) in buttons.into_iter().enumerate() {
        scene.step(who, held);
    }
    scene.push_apart(0, 1);
    for who in 0..2 {
        scene.settle(who);
    }
    scene.shots_fly();
    scene.pose();
    let met = if has_blows {
        exchange(scene, [0, 1], None)
    } else {
        Vec::new()
    };
    scene.camera_step();
    for who in 0..2 {
        scene.look(who);
    }
    met
}
