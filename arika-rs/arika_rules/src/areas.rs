//! Stages with two areas, after the EU-beta ELF: the blow that throws the
//! opponent out of the area (0x252BC0, 0x279850), and whether both follow
//! (0x2AD780). What the scenes of it show is not here.

/// Kinds of hits that throw one far, and one that throws high.
const KNOCKED: [i64; 2] = [6, 7];
const LAUNCHED_HIGH: i64 = 12;
/// A floor that one falls through.
pub const OPEN: i64 = 0x8;
/// Degrees.
const STEEP: f64 = 45.0;
/// Of stage 3: how far out one has to be, how far the blow reaches, and
/// where the sea begins.
const FAR_OUT: f64 = 300.0;
const REACH: f64 = 60.0;
const OUTSIDE: f64 = 345.0;
/// States of who strikes.
pub const ATTACK: i64 = 53;
pub const HOMES_HARD: i64 = 27;
/// The stages whose blows send both away.
pub const SENDS: [i64; 2] = [3, 4];

/// What counts of who is struck.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Struck {
    pub carried: bool,
    pub slammed: bool,
    pub combo: i64,
    pub position: [f64; 3],
}

/// A hit, as far as it throws.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Throw {
    pub kind: i64,
    /// How steep it goes, and how it turns, in degrees.
    pub rise: f64,
    pub turn: f64,
}

/// 0x252BC0: does the stage let a blow of one, who faces `angle`, throw the
/// other out? `open(is_struck)` tells whether the ground below the struck
/// one, or below the other, is open. The hit counts for the combo already.
pub fn sends_away(
    stage: i64,
    area: i64,
    hit: Throw,
    two: Struck,
    angle: f64,
    mut open: impl FnMut(bool) -> bool,
) -> bool {
    if !SENDS.contains(&stage) || two.carried || two.slammed || two.combo != 1 {
        return false; // only a first hit
    }
    if stage == 3 {
        // 0x279850
        return area == 0
            && KNOCKED.contains(&hit.kind)
            && over_the_edge(two.position, angle - hit.turn.to_radians());
    }
    if area == 0 {
        return KNOCKED.contains(&hit.kind) && hit.rise < 1.0 - STEEP && open(true) && open(false);
    }
    (KNOCKED.contains(&hit.kind) || hit.kind == LAUNCHED_HIGH) && hit.rise >= STEEP
}

/// At the edge of stage 3, and the blow goes further out.
pub fn over_the_edge(place: [f64; 3], angle: f64) -> bool {
    let [x, _, z] = place;
    x.hypot(z) > FAR_OUT && (x + REACH * angle.sin()).hypot(z + REACH * angle.cos()) > OUTSIDE
}

/// Who may follow after a blow sent the other away.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Follows {
    pub beaten: [bool; 2],
    /// The armour of the struck one, and whether it gets up again.
    pub armour: i64,
    pub revives: bool,
    /// The state of who struck, and whether it dashed.
    pub state: i64,
    pub dashed: bool,
}

/// 0x2AD780: only after a blow out of a dash, or the heavy homing one.
pub fn may_follow(it: Follows) -> bool {
    if it.beaten[0] || it.beaten[1] || it.armour & 3 != 0 || it.revives {
        return false;
    }
    it.state == HOMES_HARD || it.state == ATTACK && it.dashed
}

#[cfg(test)]
mod tests {
    use super::*;

    fn asks(area: i64, kind: i64, rise: f64, open: [bool; 2]) -> bool {
        let two = Struck {
            combo: 1,
            ..Struck::default()
        };
        sends_away(
            4,
            area,
            Throw {
                kind,
                rise,
                turn: 0.0,
            },
            two,
            0.0,
            |struck| open[struck as usize],
        )
    }

    #[test]
    fn down_through_the_open_ground_and_up_again() {
        assert!(asks(0, 6, -90.0, [true; 2]) && asks(0, 7, -45.0, [true; 2]));
        assert!(!asks(0, 6, -44.0, [true; 2]) && !asks(0, 6, -90.0, [true, false]));
        assert!(asks(1, 12, 45.0, [false; 2]) && !asks(1, 6, 44.0, [true; 2]));
    }

    #[test]
    fn over_the_edge_of_stage_3() {
        let two = Struck {
            combo: 1,
            position: [310.0, 40.0, 0.0],
            ..Struck::default()
        };
        let hit = Throw {
            kind: 6,
            ..Throw::default()
        };
        assert!(sends_away(
            3,
            0,
            hit,
            two,
            std::f64::consts::FRAC_PI_2,
            |_| false
        ));
        assert!(!sends_away(
            3,
            0,
            hit,
            two,
            -std::f64::consts::FRAC_PI_2,
            |_| false
        ));
        assert!(!sends_away(
            3,
            1,
            hit,
            two,
            std::f64::consts::FRAC_PI_2,
            |_| false
        ));
    }

    #[test]
    fn which_blows() {
        let it = Follows {
            state: ATTACK,
            dashed: true,
            ..Follows::default()
        };
        assert!(
            may_follow(it)
                && may_follow(Follows {
                    state: HOMES_HARD,
                    dashed: false,
                    ..it
                })
        );
        assert!(
            !may_follow(Follows {
                dashed: false,
                ..it
            }) && !may_follow(Follows { armour: 2, ..it })
        );
        assert!(
            !may_follow(Follows {
                revives: true,
                ..it
            }) && !may_follow(Follows {
                beaten: [false, true],
                ..it
            })
        );
    }
}
