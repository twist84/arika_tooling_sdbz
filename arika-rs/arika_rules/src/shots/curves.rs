//! Numbers and colours that change by key frames, for shots that stay, with
//! the tables of the EU-beta ELF by their place.

/// What of a key is taken.
const VALUE: u32 = 2;
const SPEED: u32 = 4;
const MORE: u32 = 8;
const LAST: u32 = 1;
const AGAIN: u32 = 16;

/// The value, its change in a frame, the change of that, from when, and what
/// of them to take.
pub type Key = (f64, f64, f64, f64, u32);
/// Red, green, blue and how strong, their change in a frame, and from when.
pub type HueKey = ([f64; 4], [f64; 4], f64);

/// 0x3A4660: a number that changes by key frames.
#[derive(Clone, Debug)]
pub struct Curve {
    keys: &'static [Key],
    next: usize,
    time: i64,
    pub value: f64,
    speed: f64,
    more: f64,
}

impl Curve {
    pub fn new(place: i64) -> Self {
        let found = CURVES.iter().find(|(at, _)| *at == place);
        Self {
            keys: found.map_or(&[], |(_, keys)| keys),
            next: 0,
            time: 0,
            value: 0.0,
            speed: 0.0,
            more: 0.0,
        }
    }

    pub fn step(&mut self) {
        if let Some(&(value, speed, more, since, flags)) = self.keys.get(self.next) {
            if self.time as f64 >= since {
                if flags & VALUE != 0 {
                    self.value = value;
                }
                if flags & SPEED != 0 {
                    self.speed = speed;
                }
                if flags & MORE != 0 {
                    self.more = more;
                }
                self.next += 1;
                if flags & LAST != 0 && flags & AGAIN != 0 {
                    (self.next, self.time) = (0, 0);
                }
            }
        }
        self.value += self.speed;
        self.speed += self.more;
        self.time += 1;
    }
}

/// 0x3D3408: a colour that changes by key frames, and then is gone.
#[derive(Clone, Debug)]
pub struct Hue {
    keys: &'static [HueKey],
    next: usize,
    time: i64,
    pub value: [f64; 4],
    speed: [f64; 4],
    pub over: bool,
}

impl Hue {
    pub fn new(place: i64) -> Self {
        let found = HUES.iter().find(|(at, _)| *at == place);
        Self {
            keys: found.map_or(&[], |(_, keys)| keys),
            next: 0,
            time: 0,
            value: [0.0; 4],
            speed: [0.0; 4],
            over: found.is_none(),
        }
    }

    pub fn step(&mut self) {
        if self.over {
            return;
        }
        let (value, speed, since) = self.keys[self.next];
        if self.time as f64 >= since {
            (self.value, self.speed) = (value, speed);
            self.next += 1;
            self.over = self.next == self.keys.len();
        } else {
            for (one, more) in self.value.iter_mut().zip(self.speed) {
                *one += more;
            }
        }
        self.time += 1;
    }
}

#[allow(clippy::approx_constant)]
pub const CURVES: &[(i64, &[Key])] = &[
    (
        0x4AB5E0,
        &[(0.0, 0.2, 0.0, 0.0, 0xE), (1.0, 0.05, -0.01, 5.0, 0xF)],
    ),
    (
        0x4AB660,
        &[(0.0, 0.2, 0.0, 0.0, 0xE), (1.0, 0.03, -0.01, 5.0, 0xF)],
    ),
    (
        0x4AB6E0,
        &[
            (0.501961, 0.0, 0.0, 0.0, 0xE),
            (0.501961, -0.033529, 0.0, 5.0, 0x7),
        ],
    ),
    (0x4AB8B0, &[(0.0, 0.349066, 0.0, 0.0, 0xF)]),
    (
        0x4AB8F0,
        &[
            (0.0, 0.3, 0.0, 0.0, 0xE),
            (0.0, -0.1, 0.0, 4.0, 0x4),
            (1.0, 0.0, 0.0, 6.0, 0x7),
        ],
    ),
    (
        0x4AB9B0,
        &[(0.0, 0.1, 0.0, 0.0, 0xE), (1.0, 0.0, 0.0, 10.0, 0x7)],
    ),
    (
        0x4ABA30,
        &[
            (0.501961, -0.002049, 0.0, 0.0, 0xE),
            (0.0, 0.0, 0.0, 245.0, 0xF),
        ],
    ),
    (
        0x4ABA60,
        &[
            (0.25098, 29.999487, 0.0, 0.0, 0xE),
            (0.12549, -0.004183, 0.0, 215.0, 0xF),
        ],
    ),
    (
        0x4ABA90,
        &[
            (0.501961, -0.001968, 0.0, 0.0, 0xE),
            (0.0, 0.0, 0.0, 255.0, 0xF),
        ],
    ),
    (
        0x4ABAC0,
        &[
            (0.25098, 29.999508, 0.0, 0.0, 0xE),
            (0.12549, -0.004183, 0.0, 225.0, 0xF),
        ],
    ),
    (
        0x4AD050,
        &[
            (0.0, 0.2, 0.0, 0.0, 0xE),
            (0.0, -0.08, 0.0, 6.0, 0x4),
            (1.0, 0.0, 0.0, 10.0, 0x7),
        ],
    ),
    (
        0x4AD110,
        &[(0.0, 0.05, 0.0, 0.0, 0xE), (1.0, 0.0, 0.0, 20.0, 0x7)],
    ),
    (
        0x4AD190,
        &[
            (0.501961, -0.001673, 0.0, 0.0, 0xE),
            (0.0, 0.0, 0.0, 300.0, 0xF),
        ],
    ),
    (0x4AD1C0, &[(0.376471, 0.0, 0.0, 0.0, 0xF)]),
    (
        0x4B0CB0,
        &[(0.1, 0.3, 0.0, 0.0, 0xE), (6.0, 0.0, 0.0, 20.0, 0xF)],
    ),
    (
        0x4B0D30,
        &[
            (0.25098, -0.012549, 0.0, 0.0, 0xE),
            (0.0, 0.0, 0.0, 20.0, 0xF),
        ],
    ),
    (
        0x4B0D60,
        &[(0.08, 0.24, 0.0, 0.0, 0xE), (6.0, 0.0, 0.0, 20.0, 0xF)],
    ),
    (0x4B2090, &[(0.0, 0.0, -0.029671, 0.0, 0x9)]),
    (
        0x4B20D0,
        &[(1.0, 0.0, 0.0012, 0.0, 0xE), (0.0, 0.0, 0.0, 15.0, 0xF)],
    ),
    (0x4B2150, &[(1.0, 0.0, -0.0012, 0.0, 0xF)]),
    (0x4B2190, &[(0.12549, -0.008369, 0.0, 0.0, 0xF)]),
];

pub const HUES: &[(i64, &[HueKey])] = &[
    (
        0x4B0E30,
        &[
            ([1.0, 0.784314, 0.0, 1.0], [0.0, 0.0, 0.0, -0.049804], 0.0),
            (
                [1.0, 0.784314, 0.0, 0.501961],
                [0.0, -0.078431, 0.0, 0.0],
                10.0,
            ),
            (
                [1.0, 0.392157, 0.0, 0.501961],
                [0.0, 0.121569, 0.2, -0.100392],
                15.0,
            ),
            ([1.0, 1.0, 1.0, 0.0], [0.0, 0.0, 0.0, 0.0], 20.0),
        ],
    ),
    (
        0x4B0F30,
        &[
            ([0.0, 1.0, 1.0, 1.0], [0.0, 0.0, 0.0, -0.049804], 0.0),
            (
                [0.0, 1.0, 1.0, 0.501961],
                [0.023529, -0.082353, 0.0, 0.0],
                10.0,
            ),
            (
                [0.117647, 0.588235, 1.0, 0.501961],
                [0.176471, 0.082353, 0.0, -0.100392],
                15.0,
            ),
            ([1.0, 1.0, 1.0, 0.0], [0.0, 0.0, 0.0, 0.0], 20.0),
        ],
    ),
];

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_colour_by_key_frames() {
        let (mut hue, mut seen) = (Hue::new(0x4B0E30), Vec::new());
        while !hue.over {
            hue.step();
            seen.push(hue.value);
        }
        assert_eq!(seen.len(), 21);
        assert_eq!(seen[0], [1.0, 0.784314, 0.0, 1.0]);
        assert!((seen[9][3] - (1.0 - 9.0 * 0.049804)).abs() < 1e-5);
        assert_eq!(seen[10], [1.0, 0.784314, 0.0, 0.501961]);
        assert_eq!(seen[15][1], 0.392157);
    }

    #[test]
    fn a_curve_goes_on_from_its_last_key() {
        let mut curve = Curve::new(0x4AB6E0);
        for _ in 0..7 {
            curve.step();
        }
        assert!((curve.value - (0.501961 - 2.0 * 0.033529)).abs() < 1e-12);
    }
}
