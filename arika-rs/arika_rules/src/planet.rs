//! Stage 12 is a small planet that rolls below the fighters (0x29F0D0,
//! 0x29F350): its ground goes as far aside as the point the camera looks at,
//! and the ball in it turns against that, so that what is underfoot stays
//! there. Nobody comes to an edge.
use crate::space::length;

/// The middle of the ball, and how large it is.
pub const MIDDLE: [f64; 3] = [0.0, -150.0, 0.0];
pub const RADIUS: f64 = 300.0;

pub type Turn = [[f64; 3]; 3];

const SAME: Turn = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];

/// Turns about x (0) or z (2) by the angle of a sine.
pub fn turned(axis: usize, sine: f64) -> Turn {
    let (one, two) = ((axis + 1) % 3, (axis + 2) % 3);
    let (mut out, cosine) = (SAME, 0f64.max(1.0 - sine * sine).sqrt());
    (out[one][one], out[two][two]) = (cosine, cosine);
    (out[one][two], out[two][one]) = (-sine, sine);
    out
}

fn times(a: &Turn, b: &Turn) -> Turn {
    std::array::from_fn(|row| {
        std::array::from_fn(|column| {
            a[row][0] * b[0][column] + a[row][1] * b[1][column] + a[row][2] * b[2][column]
        })
    })
}

#[derive(Clone, Debug, PartialEq)]
pub struct Planet {
    /// What the camera looked at, how far the ground went aside, and how the
    /// ball is turned.
    pub target: [f64; 3],
    pub place: [f64; 2],
    pub turn: Turn,
}

impl Planet {
    /// 0x29F0D0: as in the file.
    pub fn new(target: [f64; 3]) -> Self {
        Planet {
            target,
            place: [0.0; 2],
            turn: SAME,
        }
    }

    /// 0x29F350: the camera looks at `target` now.
    pub fn step(&mut self, target: [f64; 3]) {
        let (x, z) = (target[0] - self.target[0], target[2] - self.target[2]);
        self.target = target;
        self.place[0] += x;
        self.place[1] += z;
        let long = length(&[x, RADIUS, z]);
        self.turn = times(
            &times(&turned(0, -z / long), &turned(2, x / long)),
            &self.turn,
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_underfoot_stays_there() {
        let mut planet = Planet::new([0.0; 3]);
        planet.step([30.0, 5.0, 0.0]);
        assert_eq!(planet.place, [30.0, 0.0]);
        let sine = 30.0 / 30f64.hypot(RADIUS);
        assert!(
            (planet.turn[1][0] - sine).abs() < 1e-12 && (planet.turn[0][1] + sine).abs() < 1e-12
        );
        planet.step([30.0, 5.0, 0.0]);
        assert_eq!(planet.place, [30.0, 0.0]);
    }
}
