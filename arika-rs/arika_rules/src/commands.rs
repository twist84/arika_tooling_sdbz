//! The commands of special moves (0x2D22E0).
//!
//! A command is a row of directions and the buttons that end it. Every
//! direction has to be exactly the one held, and there are some frames for
//! each. Nothing says when one goes wrong: the time runs out and it starts
//! over.

const LIGHT: u32 = 0x40;
const BLOWS: u32 = 0x3C0;
/// All directions.
const ALL: u32 = 0xF;

/// Kinds of commands: in one of the last direction may come after the button,
/// and one goes around in a circle.
const EARLY: u32 = 1;
const CIRCLE: u32 = 3;

/// How they are read.
const TOGETHER: u32 = 1;
const SLOWLY: u32 = 2;
const FACING: u32 = 4;
const UPRIGHT: u32 = 8;
const NEWLY: u32 = 16;
/// Of a direction: five frames more for it.
const LONGER: u32 = 0x20;

const FRAMES: u32 = 9;
const SLOW_FRAMES: u32 = 15;
const MORE: u32 = 5;
/// Up, ahead, down, back.
const AROUND: [u32; 4] = [1, 8, 2, 4];

/// What a fighter's buttons were in the last three frames.
#[derive(Clone, Debug, Default)]
pub struct Pad {
    raw: [u32; 2],
    /// As they are, by where one faces, by where up is, and by both.
    views: [[u32; 3]; 4],
}

impl Pad {
    /// 0x1D86A0: the buttons, and as four views see them.
    pub fn step(&mut self, buttons: u32, views: [u32; 4]) {
        self.raw = [buttons, self.raw[0]];
        for (view, seen) in self.views.iter_mut().zip(views) {
            *view = [seen, view[0], view[1]];
        }
    }

    /// 0x2D3B00
    fn held(&self, flags: u32) -> u32 {
        self.views[(flags & (FACING | UPRIGHT)) as usize / 4][0] & ALL
    }

    /// 0x2D39E0: the buttons that end a command, or 0.
    fn ended(&self, flags: u32, wanted: u32) -> u32 {
        let [now, before, older] = self.views[0];
        let (new, late) = if flags & NEWLY != 0 {
            (now & !before, now & !before)
        } else {
            (now ^ before, before ^ older) // also let go
        };
        if flags & TOGETHER == 0 {
            return new & wanted;
        }
        let both = new | late;
        if both & BLOWS == wanted {
            both & wanted
        } else {
            0
        }
    }

    fn pressed(&self) -> u32 {
        self.raw[0] & !self.raw[1]
    }
}

/// 0x2D22B0: light, or how heavy.
pub fn strength(buttons: u32) -> u32 {
    if buttons & 0x200 != 0 {
        3
    } else if buttons & 0x280 != 0 {
        2
    } else {
        u32::from(buttons & LIGHT != 0)
    }
}

#[derive(Clone, Debug)]
pub struct Command {
    kind: u32,
    flags: u32,
    /// The directions, and last the buttons.
    steps: Vec<u32>,
    at: usize,
    wanted: u32,
    /// Of a circle: where it is, and which way it goes.
    corner: usize,
    way: usize,
    pub time: u32,
    pub strength: u32,
    pub buttons: u32,
}

impl Command {
    /// `row` is the kind, how to read it, the directions and the buttons.
    pub fn new(row: &[u32]) -> Option<Self> {
        let [kind, flags, steps @ ..] = row else {
            return None;
        };
        Some(Self {
            kind: *kind,
            flags: *flags,
            wanted: *steps.first()?,
            steps: steps.to_vec(),
            at: 0,
            corner: 0,
            way: 0,
            time: 0,
            strength: 0,
            buttons: 0,
        })
    }

    /// 0x2D2180
    pub fn reset(&mut self) {
        (self.at, self.wanted) = (0, self.steps[0]);
    }

    /// How many steps are still to come.
    pub fn left(&self) -> usize {
        self.steps.len() - 1 - self.at
    }

    /// 0x2D2250
    fn next(&mut self) {
        self.time = if self.flags & SLOWLY != 0 {
            SLOW_FRAMES
        } else {
            FRAMES
        };
        self.at += 1;
        self.wanted = self.steps[self.at];
        if self.wanted & LONGER != 0 {
            self.wanted &= !LONGER;
            self.time += MORE;
        }
    }

    /// Is the direction there that is wanted now?
    fn is_held(&mut self, pad: &Pad) -> bool {
        if self.kind != CIRCLE {
            return pad.held(self.flags) == self.wanted;
        }
        let new = pad.pressed();
        match self.at {
            0 => {
                // 0x2D2E40
                let corner = AROUND.iter().position(|&way| way == pad.raw[0] & ALL);
                self.corner = corner.unwrap_or(self.corner);
                corner.is_some()
            }
            1 => {
                // 0x2D2ED0: which way?
                for way in [1, 3] {
                    if new & AROUND[(self.corner + way) & 3] != 0 {
                        (self.way, self.corner) = (way, (self.corner + 2 * way) & 3);
                        return true;
                    }
                }
                false
            }
            _ => {
                // 0x2D2FA0
                let there = new & AROUND[self.corner] != 0;
                if there {
                    self.corner = (self.corner + self.way) & 3;
                }
                there
            }
        }
    }

    fn end(&mut self, pad: &Pad) -> u32 {
        let buttons = pad.ended(self.flags, self.wanted);
        if buttons != 0 {
            self.strength = strength(buttons);
        }
        buttons
    }

    /// The buttons in the frame in which it is complete, else 0.
    pub fn step(&mut self, pad: &Pad) -> u32 {
        if self.time == 0 {
            self.reset();
        }
        let buttons = self.read(pad);
        if self.time != 0 {
            self.time -= 1;
        } else {
            // It is over. This frame may also begin the next one, but then it
            // tells nobody of an end. The time is a byte that went below 0.
            self.reset();
            self.time = 255;
            self.read(pad);
            self.time -= 1;
        }
        if buttons != 0 {
            self.buttons = buttons;
        }
        buttons
    }

    fn read(&mut self, pad: &Pad) -> u32 {
        if self.kind == EARLY {
            self.read_early(pad)
        } else {
            self.read_plain(pad)
        }
    }

    fn read_plain(&mut self, pad: &Pad) -> u32 {
        let left = self.left();
        if left != 0 && self.is_held(pad) {
            self.next();
        }
        if left == 0 || left == 1 && self.left() == 0 {
            self.end(pad)
        } else {
            0
        }
    }

    /// 0x2D2680: the last direction may come after the button.
    fn read_early(&mut self, pad: &Pad) -> u32 {
        let left = self.left();
        if left == 0 {
            return self.end(pad);
        }
        if left >= 2 {
            let held = self.is_held(pad);
            if held {
                self.next();
            }
            if left > 2 || !held {
                return 0;
            }
        }
        self.wanted = self.steps[self.at + 1];
        let buttons = self.end(pad);
        if buttons != 0 {
            self.at += 1;
            return buttons;
        }
        self.wanted = self.steps[self.at];
        if self.is_held(pad) {
            self.next();
        }
        0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ends(row: &[u32], held: impl IntoIterator<Item = u32>) -> bool {
        let (mut command, mut pad) = (Command::new(row).unwrap(), Pad::default());
        held.into_iter().fold(false, |ended, buttons| {
            pad.step(buttons, [buttons; 4]);
            command.step(&pad) != 0 || ended
        })
    }

    #[test]
    fn directions_and_a_button_in_time() {
        let wave = [0, 0, 2, 10, 8, 320];
        assert!(ends(&wave, [2, 2, 10, 10, 8, 8 | LIGHT]));
        assert!(!ends(&wave, [2, 2, 8, 8 | LIGHT]));
        assert!(!ends(&wave, [2, 10, 8, 8, 8]));
        let slow = [2; 1].into_iter().chain([10; 20]).chain([8, 8 | LIGHT]);
        assert!(!ends(&wave, slow));
    }

    #[test]
    fn a_circle_goes_either_way_from_anywhere() {
        let circle = [CIRCLE, 0, 1, 1, 1, 1, 320];
        for start in 0..4 {
            for way in [1, 3] {
                let turns: Vec<_> = (0..4)
                    .map(|step| AROUND[(start + way * step) & 3])
                    .collect();
                let held = [0]
                    .into_iter()
                    .chain(turns.clone())
                    .chain([turns[3] | LIGHT]);
                assert!(ends(&circle, held), "{start} {way}");
            }
        }
    }

    #[test]
    fn a_row_needs_a_step() {
        assert!(Command::new(&[0, 0]).is_none());
        assert_eq!([0x40, 0x100, 0x200, 0x80].map(strength), [1, 0, 3, 2]);
    }
}
