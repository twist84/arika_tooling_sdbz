//! Limbs that grow in some blows: the arms of Piccolo, hands and feet of Buu.
//!
//! The hits hang on these bones, so they reach as far. From 0x31D600 and
//! 0x35BD00; see `research/NATIVE_FIGHT_MOVEMENT.md`.
use crate::space::Point;

/// From which frame on it grows, is grown, shrinks, and is as before.
pub type Frames = [f64; 4];
/// A motion and its variant.
pub type Key = (i64, i64);

#[derive(Clone, Copy, PartialEq)]
enum Limb {
    /// Longer from the upper arm on, but not the hand.
    LeftArm,
    RightArm,
    LeftHand,
    RightHand,
    LeftFoot,
}

type Row = (Key, &'static [Limb], Frames, f64);

const PICCOLO: [Row; 5] = [
    ((201, 0), &[Limb::RightArm], [11.0, 13.0, 20.0, 28.0], 5.0),
    ((216, 0), &[Limb::LeftArm], [8.0, 10.0, 17.0, 25.0], 5.0),
    (
        (216, 1),
        &[Limb::LeftArm, Limb::RightArm],
        [14.0, 16.0, 23.0, 31.0],
        5.0,
    ),
    ((800, 0), &[Limb::RightArm], [10.0, 12.0, 20.0, 26.0], 4.0),
    (
        (801, 0),
        &[Limb::LeftArm, Limb::RightArm],
        [10.0, 12.0, 20.0, 28.0],
        4.0,
    ),
];
const BUU: [Row; 7] = [
    ((201, 0), &[Limb::RightHand], [9.0, 11.0, 20.0, 30.0], 3.0),
    ((205, 0), &[Limb::LeftHand], [11.0, 13.0, 25.0, 37.0], 5.0),
    ((206, 0), &[Limb::LeftHand], [14.0, 18.0, 25.0, 37.0], 3.5),
    ((215, 2), &[Limb::LeftHand], [8.0, 11.0, 41.0, 56.0], 2.5),
    ((216, 0), &[Limb::LeftFoot], [8.0, 11.0, 25.0, 35.0], 3.0),
    ((226, 1), &[Limb::RightHand], [0.0, 45.0, 100.0, 110.0], 3.5),
    (
        (801, 0),
        &[Limb::LeftHand, Limb::RightHand],
        [2.0, 6.0, 25.0, 35.0],
        4.0,
    ),
];

/// The motions of a fighter in which limbs grow.
pub fn motions(number: i64) -> Vec<Key> {
    let (rows, same): (&[Row], &[(Key, Key)]) = match number {
        3 => (&PICCOLO, &[((501, 0), (201, 0))]),
        30 => (&PICCOLO[..3], &[((501, 0), (201, 0))]),
        26 => (
            &BUU,
            &[
                ((226, 5), (226, 1)),
                ((501, 0), (201, 0)),
                ((505, 0), (205, 0)),
                ((506, 0), (206, 0)),
                ((526, 1), (226, 1)),
                ((526, 5), (226, 1)),
            ],
        ),
        _ => (&[], &[]),
    };
    let others = same.iter().map(|&(key, _)| key);
    rows.iter().map(|row| row.0).chain(others).collect()
}

fn row(number: i64, motion: Key) -> Option<&'static Row> {
    if !motions(number).contains(&motion) {
        return None;
    }
    // In the air, and the second part of the throw, are the same.
    let plain = match motion {
        (226 | 526, 1 | 5) => (226, 1),
        (slot @ (501 | 505 | 506), part) => (slot - 300, part),
        other => other,
    };
    let rows: &[Row] = if number == 26 { &BUU } else { &PICCOLO };
    rows.iter().find(|row| row.0 == plain)
}

/// 0x31E420, 0x35C2A0: how large something is at a frame that grows to `much`.
pub fn grown([first, full, last, end]: Frames, much: f64, frame: f64) -> f64 {
    if !(first..=end).contains(&frame) {
        return 1.0;
    }
    let part = if full <= frame && frame < last {
        1.0
    } else if frame < full {
        (frame - first) / (full - first)
    } else {
        (end - frame) / (end - last)
    };
    1.0 + (much - 1.0) * part
}

/// How long, high and wide bones are, where it is not 1.
pub fn limbs(number: i64, motion: Key, frame: f64) -> Vec<(&'static str, Point)> {
    let Some(&(_, limbs, frames, much)) = row(number, motion) else {
        return Vec::new();
    };
    let size = grown(frames, much, frame);
    if size == 1.0 {
        return Vec::new();
    }
    let arm = |upper, hand| vec![(upper, [size, 1.0, 1.0]), (hand, [1.0 / size, 1.0, 1.0])];
    limbs
        .iter()
        .flat_map(|limb| match limb {
            Limb::LeftArm => arm("LBicep", "LHand"),
            Limb::RightArm => arm("RBicep", "RHand"),
            Limb::LeftHand => vec![("LHand", [size; 3])],
            Limb::RightHand => vec![("RHand", [size; 3])],
            Limb::LeftFoot => vec![("LFoot", [size; 3])],
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_grows_and_shrinks() {
        let sizes = [9, 10, 12, 14, 19, 20, 22, 24, 25]
            .map(|frame| grown([10.0, 14.0, 20.0, 24.0], 5.0, f64::from(frame)));
        assert_eq!(sizes, [1.0, 1.0, 3.0, 5.0, 5.0, 5.0, 3.0, 1.0, 1.0]);
    }

    #[test]
    fn the_hand_at_the_end_of_an_arm_keeps_its_size() {
        let long = [("RBicep", [5.0, 1.0, 1.0]), ("RHand", [0.2, 1.0, 1.0])];
        assert_eq!(limbs(3, (201, 0), 15.0), long);
        assert_eq!(limbs(30, (501, 0), 15.0), long);
        assert_eq!(limbs(26, (505, 0), 20.0), [("LHand", [5.0; 3])]);
        for (number, motion) in [(1, (201, 0)), (3, (200, 0)), (30, (800, 0))] {
            assert!(limbs(number, motion, 15.0).is_empty());
        }
    }

    #[test]
    fn each_motion_has_its_row() {
        for number in [3, 26, 30] {
            for motion in motions(number) {
                assert!(row(number, motion).is_some(), "{number} {motion:?}");
            }
        }
    }
}
