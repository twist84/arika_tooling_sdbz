//! What shots meet: blows, each other, bodies and the stage (0x2ADEA0,
//! 0x2AE540), and in a rumble whom of many.
use crate::shots::Piece;
use crate::space::{apart, dot, sub, Point};

/// Flags of a hit: it breaks shots, or sends them back; whom it hits goes
/// where the shot went.
pub const BREAKS: i64 = 0x2010000;
pub const SENDS_BACK: i64 = 0x2000000;
pub const LEANS: i64 = 0x800000;
/// Sounds of a shot that a blow broke, or sent back.
const BROKEN: i64 = 20;
const SENT_BACK: i64 = 41;
/// So far from the middle of a fighter nothing of its body is.
const BODY: f64 = 25.0;

pub type Ball = (Point, f64);

/// A ki blast, or anything else that flies, by its place among those.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Flying {
    Blast(usize),
    Beam(usize),
}

/// What a shot does to somebody: the flags of that, and how it goes.
#[derive(Clone, Copy, Debug)]
pub struct Strikes {
    pub flags: i64,
    pub pitch: f64,
}

impl Strikes {
    /// How steep whom it hits goes.
    fn leans(&self) -> f64 {
        if self.flags & LEANS != 0 {
            self.pitch
        } else {
            0.0
        }
    }
}

/// A match, as far as shots see it. Fighters are known by their place.
pub trait Scene {
    fn fighters(&self) -> usize;
    /// The flags of the blow that hits now, if there is one, and its balls.
    fn blow(&mut self, fighter: usize) -> Option<i64>;
    fn blow_balls(&self, fighter: usize) -> Vec<Ball>;
    fn body(&self, fighter: usize) -> Vec<Ball>;
    fn position(&self, fighter: usize) -> Point;
    /// How much larger it is now.
    fn grown(&self, fighter: usize) -> f64;
    fn is_safe(&self, fighter: usize) -> bool;
    /// In a rumble, whom all it may meet; of two it is always the other one.
    fn foes(&self, fighter: usize) -> Option<Vec<usize>>;
    /// Its blow caught a shot.
    fn catches(&self, fighter: usize);

    /// Those that fly now, and those that do something now.
    fn blasts(&self) -> Vec<usize>;
    fn beams(&self) -> Vec<usize>;
    fn owner(&self, shot: Flying) -> usize;
    fn target(&self, shot: Flying) -> usize;
    fn set_target(&self, shot: Flying, fighter: usize);
    /// From where to where each piece goes, and how wide it is for bodies, or
    /// for other shots.
    fn pieces(&self, shot: Flying, for_bodies: bool) -> Vec<(Piece, f64)>;
    /// How wide it is for the stage.
    fn stage_width(&self, shot: Flying) -> f64;
    /// What it does now, if anything.
    fn strikes(&self, shot: Flying) -> Option<Strikes>;
    fn heard(&self, shot: Flying, sound: i64);
    fn send_back(&self, blast: usize);
    fn end(&self, blast: usize);
    /// Which hit each piece of a whip has.
    fn levels(&self, beam: usize) -> Vec<usize>;
    fn set_level(&self, beam: usize, level: usize);
    fn meets(&self, beam: usize, stage: bool, body: bool);
    fn touches(&self, beam: usize);
    /// It does not meet the stage yet; counts down.
    fn is_deaf(&self, beam: usize) -> bool;
    /// Somebody is hit at a place.
    fn take(&mut self, shot: Flying, fighter: usize, place: Point, pitch: f64);
    /// Something of the stage is in the way; that is seen and heard.
    fn lands(&mut self, shot: Flying, piece: Piece, radius: f64) -> bool;
}

/// The middle of the first ball that a shot touches.
fn touched(pieces: &[(Piece, f64)], balls: &[Ball]) -> Option<Point> {
    pieces.iter().find_map(|&((start, end), own)| {
        let touches = |&&(middle, wide): &&Ball| apart(start, end, middle, middle) < own + wide;
        balls.iter().find(touches).map(|&(middle, _)| middle)
    })
}

fn cross(one: &[(Piece, f64)], two: &[(Piece, f64)]) -> bool {
    one.iter().any(|&((a, b), wide)| {
        two.iter()
            .any(|&((c, d), other)| apart(a, b, c, d) < wide + other)
    })
}

/// Can what is between these places touch it at all? Quickly told.
pub fn near((start, end): Piece, middle: Point, radius: f64) -> bool {
    let (way, to) = (sub(end, start), sub(middle, start));
    let long = dot(way, way);
    let part = if long != 0.0 {
        (dot(to, way) / long).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let off: Point = std::array::from_fn(|axis| to[axis] - way[axis] * part);
    dot(off, off) < radius * radius
}

/// Whom of many a shot meets; not its target when that is held by another.
fn finds(scene: &impl Scene, shot: Flying) -> Option<usize> {
    let foes = scene.foes(scene.owner(shot))?;
    let pieces = scene.pieces(shot, true);
    let meets = |&&fighter: &&usize| {
        let (middle, body) = (scene.position(fighter), BODY * scene.grown(fighter));
        !scene.is_safe(fighter)
            && pieces
                .iter()
                .any(|&(piece, wide)| near(piece, middle, wide + body))
            && touched(&pieces, &scene.body(fighter)).is_some()
    };
    let target = scene.target(shot);
    let found = foes.iter().find(meets).copied();
    Some(found.unwrap_or(match foes.first() {
        Some(&first) if !foes.contains(&target) => first,
        _ => target,
    }))
}

/// One frame of all that.
pub fn meet(scene: &mut impl Scene) {
    for blast in scene.blasts() {
        if let Some(fighter) = finds(scene, Flying::Blast(blast)) {
            scene.set_target(Flying::Blast(blast), fighter);
        }
    }
    for fighter in 0..scene.fighters() {
        if let Some(flags) = scene.blow(fighter).filter(|flags| flags & BREAKS != 0) {
            strike(scene, fighter, flags);
        }
    }
    beams_meet(scene);
    blasts_meet(scene);
    for blast in scene.blasts() {
        blast_meets(scene, blast);
    }
    for beam in scene.beams() {
        let meant = scene.target(Flying::Beam(beam));
        let found = finds(scene, Flying::Beam(beam));
        if let Some(fighter) = found {
            scene.set_target(Flying::Beam(beam), fighter);
        }
        beam_meets(scene, beam);
        if found.is_some() {
            scene.set_target(Flying::Beam(beam), meant);
        }
    }
}

/// 0x2ADEA0: a blow on shots of others.
fn strike(scene: &impl Scene, fighter: usize, flags: i64) {
    let back = flags & SENDS_BACK != 0;
    let sound = if back { SENT_BACK } else { BROKEN };
    let balls = std::cell::OnceCell::new();
    let hits = |shot: Flying| {
        scene.owner(shot) != fighter && {
            let balls = balls.get_or_init(|| scene.blow_balls(fighter));
            touched(&scene.pieces(shot, true), balls).is_some()
        }
    };
    for blast in scene.blasts() {
        if hits(Flying::Blast(blast)) {
            scene.catches(fighter);
            scene.heard(Flying::Blast(blast), sound); // 0x2AECF0
            if back {
                scene.send_back(blast);
            } else {
                scene.end(blast);
            }
        }
    }
    for beam in scene.beams() {
        if hits(Flying::Beam(beam)) {
            scene.catches(fighter);
            scene.heard(Flying::Beam(beam), sound);
            scene.meets(beam, false, false);
        }
    }
}

/// 0x2AE540: beams on each other and on blasts.
fn beams_meet(scene: &impl Scene) {
    let (beams, mut met) = (scene.beams(), Vec::new());
    for (index, &beam) in beams.iter().enumerate() {
        let one = Flying::Beam(beam);
        let (owner, pieces) = (scene.owner(one), scene.pieces(one, false));
        for &other in &beams[index + 1..] {
            let two = Flying::Beam(other);
            if scene.owner(two) != owner && cross(&pieces, &scene.pieces(two, false)) {
                met.extend([beam, other]);
            }
        }
        for blast in scene.blasts() {
            let two = Flying::Blast(blast);
            if scene.owner(two) != owner && cross(&pieces, &scene.pieces(two, false)) {
                met.push(beam);
                scene.end(blast);
            }
        }
    }
    for (index, &beam) in met.iter().enumerate() {
        if !met[..index].contains(&beam) {
            scene.meets(beam, false, false);
        }
    }
}

fn blasts_meet(scene: &impl Scene) {
    let blasts = scene.blasts();
    for (index, &one) in blasts.iter().enumerate() {
        for &two in &blasts[index + 1..] {
            let [a, b] = [one, two].map(Flying::Blast);
            if scene.owner(a) != scene.owner(b)
                && cross(&scene.pieces(a, false), &scene.pieces(b, false))
            {
                scene.end(one);
                scene.end(two);
            }
        }
    }
}

fn blast_meets(scene: &mut impl Scene, blast: usize) {
    let shot = Flying::Blast(blast);
    let (fighter, pieces) = (scene.target(shot), scene.pieces(shot, true));
    let strikes = scene.strikes(shot).filter(|_| !scene.is_safe(fighter));
    let strikes = strikes.filter(|_| touched(&pieces, &scene.body(fighter)).is_some());
    if let Some(strikes) = strikes {
        let place = pieces[0].0 .1;
        scene.take(shot, fighter, place, strikes.leans());
    } else if !scene.lands(shot, pieces[0].0, scene.stage_width(shot)) {
        return;
    }
    scene.end(blast);
}

fn beam_meets(scene: &mut impl Scene, beam: usize) {
    let shot = Flying::Beam(beam);
    let (fighter, pieces) = (scene.target(shot), scene.pieces(shot, true));
    // 0x3CEEB0: each piece of a whip has its own hit.
    let levels = scene.levels(beam);
    if !levels.is_empty() {
        let body = scene.body(fighter);
        let hits = |piece: &&(Piece, f64)| touched(&[**piece], &body).is_some();
        let found = pieces.iter().zip(levels).find(|(piece, _)| hits(piece));
        if let Some((_, level)) = found {
            scene.set_level(beam, level);
        }
    }
    let strikes = scene.strikes(shot).filter(|_| !scene.is_safe(fighter));
    let place = strikes.and_then(|_| touched(&pieces, &scene.body(fighter)));
    if let (Some(strikes), Some(place)) = (strikes, place) {
        scene.take(shot, fighter, place, strikes.leans());
        scene.touches(beam);
        scene.meets(beam, false, true);
    } else if !scene.is_deaf(beam) {
        // 0x2AE800
        let wide = scene.stage_width(shot);
        if pieces
            .iter()
            .any(|&(piece, _)| scene.lands(shot, piece, wide))
        {
            scene.meets(beam, true, false);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn near_is_never_too_strict() {
        let way = ([0.0, 0.0, 0.0], [10.0, 0.0, 0.0]);
        assert!(near(way, [5.0, 3.0, 0.0], 3.5));
        assert!(!near(way, [5.0, 3.0, 0.0], 2.5));
        assert!(!near(way, [14.0, 0.0, 0.0], 3.5));
        assert!(near((way.0, way.0), [1.0, 0.0, 0.0], 1.5));
    }

    #[test]
    fn the_first_ball_counts() {
        let pieces = [(([0.0; 3], [10.0, 0.0, 0.0]), 1.0)];
        let balls = [([5.0, 9.0, 0.0], 1.0), ([5.0, 1.5, 0.0], 1.0)];
        assert_eq!(touched(&pieces, &balls), Some([5.0, 1.5, 0.0]));
        assert_eq!(touched(&pieces, &balls[..1]), None);
    }
}
