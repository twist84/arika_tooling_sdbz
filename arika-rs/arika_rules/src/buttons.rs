//! What a fighter makes of the buttons: which way they go for it, and which
//! of them ask for a dash, a jump or a walk.

/// Directions, while facing right.
pub const UP: u32 = 1;
pub const DOWN: u32 = 2;
pub const BACK: u32 = 4;
pub const AHEAD: u32 = 8;
const DIRECTIONS: u32 = 0xF;
pub const HEAVY: u32 = 0x40;
pub const GUARD: u32 = 0x80;
pub const LIGHT: u32 = 0x100;
pub const JUMP: u32 = 0x200;
/// All that do something but the directions.
const ACTS: u32 = 0x3C0;

/// Frames to press a direction again, and for how long that counts.
const TAP_FRAMES: u32 = 14;
const TAPPED_FRAMES: u32 = 3;
/// Frames to go from back to ahead, and for how long that counts.
const CATCH_WAIT: u32 = 10;
const CATCH_HOLDS: u32 = 3;

/// The states of the dashes: back, up, down and ahead.
const DASH_AHEAD: i64 = 18;

fn dash_to(way: u32) -> Option<i64> {
    match way {
        UP => Some(20),
        DOWN => Some(21),
        AHEAD => Some(DASH_AHEAD),
        BACK => Some(19),
        _ => None,
    }
}

/// 0x1D86A0: the directions as the fighter sees them.
fn view(buttons: u32, flipped: bool, upright: bool) -> u32 {
    let turn = |buttons: u32, pair: u32| {
        if buttons & pair != 0 {
            buttons ^ pair
        } else {
            buttons
        }
    };
    match (flipped, upright) {
        (false, _) => buttons,
        (true, false) => turn(buttons, AHEAD | BACK),
        (true, true) => turn(turn(buttons, AHEAD | BACK), UP | DOWN),
    }
}

/// 0x1D8380: a direction, nothing, and the same direction again.
#[derive(Clone, Debug, Default)]
struct DoubleTap {
    phase: u32,
    age: u32,
    wanted: u32,
    way: u32,
}

impl DoubleTap {
    fn step(&mut self, held: u32, pressed: u32) {
        if self.phase == 0 {
            if dash_to(pressed).is_some() {
                (self.phase, self.age, self.wanted) = (1, 0, pressed);
            }
            return;
        }
        self.age += 1;
        let most = if self.phase == 3 {
            TAPPED_FRAMES
        } else {
            TAP_FRAMES
        };
        if self.age > most {
            *self = Self::default();
        } else if self.phase == 1 {
            if held == 0 {
                self.phase = 2;
            } else if held != self.wanted {
                *self = Self::default();
            }
        } else if self.phase == 2 && pressed != 0 {
            self.age = 0;
            if pressed == self.wanted {
                (self.phase, self.way) = (3, pressed);
            } else {
                (self.phase, self.wanted) = (1, pressed);
            }
        }
    }
}

/// 0x1D8F40: back, then ahead, with guard held by then. It catches a shot.
#[derive(Clone, Debug, Default)]
struct Catch {
    phase: u32,
    age: u32,
}

impl Catch {
    fn step(&mut self, now: u32, before: u32) {
        let way = now & DIRECTIONS;
        match self.phase {
            0 => {
                if now & !before & BACK != 0 {
                    (self.phase, self.age) = (1, 0);
                }
            }
            1 if way == 0 || way == BACK => {
                self.age += 1;
                if self.age >= CATCH_WAIT {
                    self.phase = 0;
                }
            }
            1 => {
                let given = way == AHEAD && now & before & GUARD != 0;
                (self.phase, self.age) = (if given { 2 } else { 0 }, 0);
            }
            _ => {
                self.age += 1;
                if self.age >= CATCH_HOLDS {
                    self.phase = 0;
                }
            }
        }
    }
}

/// The buttons as seen from near, where only left and right turn around, and
/// from far, where up and down do as well.
pub type Seen = (u32, u32);

#[derive(Clone, Debug, Default)]
pub struct Buttons {
    /// By where the camera stands, in the last three frames, newest first.
    pub seen: [Seen; 3],
    /// By where the opponent is, seen from near and from far.
    pub near: u32,
    pub far: u32,
    /// For how many frames only ahead was held.
    pub forward: u32,
    /// How many were pressed, to get free: a direction out of nothing is two.
    pub mashed: i64,
    tap: DoubleTap,
    catch: Catch,
}

impl Buttons {
    /// `mirrored`: the camera is behind; `away`: so is the opponent.
    pub fn read(&mut self, buttons: u32, mirrored: bool, away: bool) {
        let (near, held) = (
            view(buttons, mirrored, false),
            view(buttons, mirrored, true),
        );
        self.seen = [(near, held), self.seen[0], self.seen[1]];
        (self.near, self.far) = (view(buttons, away, false), view(buttons, away, true));
        let (near_before, before) = self.seen[1];
        let new = held & !before; // 0x2D3860
        self.tap.step(held & DIRECTIONS, new & DIRECTIONS);
        self.catch.step(near, near_before);
        let ahead = near & DIRECTIONS == AHEAD;
        self.forward = if ahead { self.forward + 1 } else { 0 };
        self.mashed += i64::from(new & ACTS != 0);
        if new & DIRECTIONS != 0 {
            self.mashed += if before & DIRECTIONS != 0 { 1 } else { 2 };
        }
    }

    /// Newly pressed of these, as far as left and right go.
    pub fn pressed(&self, buttons: u32) -> u32 {
        self.seen[0].0 & !self.seen[1].0 & buttons
    }

    /// 0x1D8310: both pressed, at most a frame apart.
    pub fn both(&self, buttons: u32) -> bool {
        let [now, before, older] = self.seen.map(|(near, _)| near & buttons);
        let late = before & !older;
        late != now && now & (late | now & !before) == buttons
    }

    /// Whether back, then ahead and guard were just given.
    pub fn catches(&self) -> bool {
        self.catch.phase == 2
    }

    pub fn forget_taps(&mut self) {
        self.tap = DoubleTap::default();
    }

    /// 0x1DC530: a direction twice, or jump and guard; the state of a dash.
    pub fn dash(&self) -> Option<i64> {
        let ((_, held), (_, before)) = (self.seen[0], self.seen[1]);
        if let Some(state) = dash_to(self.tap.way) {
            return (held & GUARD == 0).then_some(state); // 0x1D8D10: no corners
        }
        let guards = held & JUMP != 0 && held & !before & GUARD != 0;
        if !guards && !self.both(GUARD | JUMP) {
            return None;
        }
        [UP, DOWN, AHEAD, BACK]
            .into_iter()
            .find(|way| held & way != 0)
            .map_or(Some(DASH_AHEAD), dash_to)
    }

    /// 0x1E2810: the state before a jump of who stands on the ground.
    pub fn jump(&self) -> Option<i64> {
        if self.pressed(JUMP) == 0 {
            return None;
        }
        let (held, _) = self.seen[0];
        let [ahead, back, up] = if held & UP != 0 {
            [67, 70, 73]
        } else {
            [9, 12, 15]
        };
        Some(if held & AHEAD != 0 {
            ahead
        } else if held & BACK != 0 {
            back
        } else {
            up
        })
    }

    /// 0x1E3D00: the state of a walk, to an opponent who is `far` or not.
    pub fn walk(&self, far: bool) -> Option<i64> {
        let (near, held) = self.seen[0];
        let mut way = if far { held } else { near } & DIRECTIONS;
        if way & AHEAD != 0 {
            way &= !BACK; // opposites: one wins
        }
        if way & UP != 0 {
            way &= !DOWN;
        }
        const AHEAD_UP: u32 = AHEAD | UP;
        const AHEAD_DOWN: u32 = AHEAD | DOWN;
        const BACK_UP: u32 = BACK | UP;
        const BACK_DOWN: u32 = BACK | DOWN;
        match way {
            AHEAD => Some(1),
            BACK => Some(2),
            UP => Some(3),
            DOWN => Some(4),
            AHEAD_UP => Some(5),
            AHEAD_DOWN => Some(6),
            BACK_UP => Some(7),
            BACK_DOWN => Some(8),
            _ => None,
        }
    }
}

/// 0x2D3730: how many buttons of a list were pressed, in their order.
#[derive(Clone, Debug)]
pub struct Presses {
    pub buttons: Vec<u32>,
    /// Whether directions count as seen from far.
    pub far: bool,
    pub count: usize,
}

impl Presses {
    pub fn step(&mut self, seen: &[Seen; 3]) {
        let of = |(near, far): Seen| if self.far { far } else { near };
        let new = of(seen[0]) & !of(seen[1]);
        if self
            .buttons
            .get(self.count)
            .is_some_and(|wanted| new & wanted != 0)
        {
            self.count += 1;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn after(held: &[u32]) -> Buttons {
        held.iter().fold(Buttons::default(), |mut out, &buttons| {
            out.read(buttons, false, false);
            out
        })
    }

    #[test]
    fn a_direction_twice_is_a_dash() {
        assert_eq!(after(&[AHEAD, 0, AHEAD]).dash(), Some(18));
        assert_eq!(after(&[BACK, BACK, 0, 0, BACK]).dash(), Some(19));
        assert_eq!(after(&[AHEAD, 0, BACK]).dash(), None);
        let slow = [[AHEAD].as_slice(), &[0; 15], &[AHEAD]].concat();
        assert_eq!(after(&slow).dash(), None);
        assert_eq!(after(&[UP, 0, UP | GUARD]).dash(), None);
    }

    #[test]
    fn jump_and_guard_are_a_dash_as_well() {
        assert_eq!(after(&[0, JUMP | GUARD]).dash(), Some(18));
        assert_eq!(after(&[0, JUMP, JUMP | GUARD | DOWN]).dash(), Some(21));
        assert_eq!(after(&[0, GUARD]).dash(), None);
    }

    #[test]
    fn buttons_may_come_a_frame_apart() {
        let both = LIGHT | HEAVY;
        assert!(after(&[0, both]).both(both));
        assert!(after(&[0, LIGHT, both]).both(both));
        assert!(!after(&[0, LIGHT, LIGHT, both]).both(both));
        assert!(!after(&[0, both, both]).both(both));
    }

    #[test]
    fn back_and_then_ahead_with_guard_catches() {
        assert!(after(&[BACK, BACK | GUARD, AHEAD | GUARD]).catches());
        assert!(!after(&[BACK, BACK, AHEAD | GUARD]).catches());
        let old = [[BACK].as_slice(), &[GUARD; 10], &[AHEAD | GUARD]].concat();
        assert!(!after(&old).catches());
    }

    #[test]
    fn the_camera_may_be_behind() {
        let mut one = Buttons::default();
        one.read(AHEAD | UP, true, false);
        assert_eq!(one.seen[0], (BACK | UP, BACK | DOWN));
        assert_eq!((one.near, one.far), (AHEAD | UP, AHEAD | UP));
        assert_eq!((one.walk(false), one.walk(true)), (Some(7), Some(8)));
    }

    #[test]
    fn a_walk_or_a_jump_goes_where_the_buttons_say() {
        assert_eq!(after(&[AHEAD | BACK]).walk(true), Some(1));
        assert_eq!(after(&[0]).walk(true), None);
        assert_eq!(after(&[JUMP]).jump(), Some(15));
        assert_eq!(after(&[JUMP | UP | BACK]).jump(), Some(70));
        assert_eq!(after(&[JUMP, JUMP | AHEAD]).jump(), None);
    }

    #[test]
    fn what_is_mashed_counts() {
        assert_eq!(after(&[LIGHT, 0, LIGHT | HEAVY]).mashed, 2);
        assert_eq!(after(&[UP, UP | AHEAD]).mashed, 3);
    }

    #[test]
    fn a_list_of_buttons_is_pressed_in_its_order() {
        let mut list = Presses {
            buttons: vec![LIGHT, HEAVY],
            far: false,
            count: 0,
        };
        let mut one = Buttons::default();
        for buttons in [HEAVY, LIGHT, LIGHT, HEAVY, 0, LIGHT] {
            one.read(buttons, false, false);
            list.step(&one.seen);
        }
        assert_eq!(list.count, 2);
    }
}
