//! Places and ways in three dimensions.

pub type Point = [f64; 3];

/// What counts as nothing.
pub const TINY: f64 = 1e-5;

pub fn sub(a: Point, b: Point) -> Point {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

/// `a`, and `scale` times `b` more.
pub fn add(a: Point, b: Point, scale: f64) -> Point {
    [
        a[0] + b[0] * scale,
        a[1] + b[1] * scale,
        a[2] + b[2] * scale,
    ]
}

pub fn sum(a: Point, b: Point) -> Point {
    std::array::from_fn(|axis| a[axis] + b[axis])
}

pub fn dot(a: Point, b: Point) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

pub fn unit(a: Point) -> Point {
    let length = dot(a, a).sqrt();
    if length == 0.0 {
        return a;
    }
    [a[0] / length, a[1] / length, a[2] / length]
}

/// How long a way is, rounded once like `math.hypot` and `math.dist` of Python.
pub fn length(way: &[f64]) -> f64 {
    let (mut sum, mut lost) = (0.0_f64, 0.0_f64);
    for &gap in way {
        let square = gap * gap;
        let more = sum + square;
        // What the product and the sum leave out.
        lost += gap.mul_add(gap, -square);
        lost += if sum >= square {
            (sum - more) + square
        } else {
            (square - more) + sum
        };
        sum = more;
    }
    let root = (sum + lost).sqrt();
    if root == 0.0 || !root.is_finite() {
        return root;
    }
    let left = (-root).mul_add(root, sum) + lost;
    root + left / (2.0 * root)
}

/// How far two places are apart.
pub fn distance(a: Point, b: Point) -> f64 {
    length(&sub(a, b))
}

/// The sum of some numbers, as Python 3.12 and later add them.
pub fn total(values: impl IntoIterator<Item = f64>) -> f64 {
    let (mut sum, mut lost) = (0.0_f64, 0.0_f64);
    for value in values {
        let more = sum + value;
        lost += if sum.abs() >= value.abs() {
            (sum - more) + value
        } else {
            (value - more) + sum
        };
        sum = more;
    }
    if lost != 0.0 && lost.is_finite() {
        sum + lost
    } else {
        sum
    }
}

/// How close two lines come to each other.
pub fn apart(start: Point, end: Point, one: Point, two: Point) -> f64 {
    let (a, b, c) = (sub(end, start), sub(two, one), sub(start, one));
    let (aa, bb, ab) = (dot(a, a), dot(b, b), dot(a, b));
    let (ac, bc, det) = (dot(a, c), dot(b, c), aa * bb - ab * ab);
    let first = if det > 1e-9 {
        ((ab * bc - bb * ac) / det).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let mut best = f64::INFINITY;
    for part in [first, 0.0, 1.0] {
        let t = if bb > 1e-9 {
            ((ab * part + bc) / bb).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let part = if aa > 1e-9 {
            ((ab * t - ac) / aa).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let gap: Point = std::array::from_fn(|axis| c[axis] + a[axis] * part - b[axis] * t);
        best = best.min(dot(gap, gap).sqrt());
    }
    best
}

/// A matrix by rows; the last one is always (0, 0, 0, 1).
pub type Matrix = [[f64; 4]; 4];

pub fn product(a: &Matrix, b: &Matrix) -> Matrix {
    std::array::from_fn(|row| {
        std::array::from_fn(|column| {
            a[row][0] * b[0][column]
                + a[row][1] * b[1][column]
                + a[row][2] * b[2][column]
                + a[row][3] * b[3][column]
        })
    })
}

/// Where a matrix takes a place.
pub fn carried(a: &Matrix, [x, y, z]: Point) -> Point {
    std::array::from_fn(|row| a[row][0] * x + a[row][1] * y + a[row][2] * z + a[row][3])
}

/// A size, then a rotation, then a way.
pub fn matrix(place: Point, [x, y, z, w]: [f64; 4], [a, b, c]: Point) -> Matrix {
    [
        [
            (1.0 - 2.0 * (y * y + z * z)) * a,
            2.0 * (x * y - z * w) * b,
            2.0 * (x * z + y * w) * c,
            place[0],
        ],
        [
            2.0 * (x * y + z * w) * a,
            (1.0 - 2.0 * (x * x + z * z)) * b,
            2.0 * (y * z - x * w) * c,
            place[1],
        ],
        [
            2.0 * (x * z - y * w) * a,
            2.0 * (y * z + x * w) * b,
            (1.0 - 2.0 * (x * x + y * y)) * c,
            place[2],
        ],
        [0.0, 0.0, 0.0, 1.0],
    ]
}

/// The point of a line that is closest to another one.
pub fn nearest(point: Point, start: Point, end: Point) -> Point {
    let along = sub(end, start);
    let square = dot(along, along);
    if square <= TINY * TINY {
        return start;
    }
    let part = dot(sub(point, start), along) / square;
    if part < 0.0 {
        start
    } else if part <= 1.0 {
        add(start, along, part)
    } else {
        end
    }
}

/// Where a line goes through a plane from the front, if it does.
pub fn meets(start: Point, end: Point, origin: Point, normal: Point) -> Option<Point> {
    let height = dot(sub(start, origin), normal);
    let down = dot(sub(end, start), normal);
    if height < TINY || down.abs() < TINY {
        return None;
    }
    let part = -height / down;
    (0.0..=1.0)
        .contains(&part)
        .then(|| add(start, sub(end, start), part))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_distance_is_rounded_once() {
        assert_eq!(distance([0.0; 3], [3.0, 4.0, 0.0]), 5.0);
        // `math.dist((0.1, 0.2, 0.3), (0.7, -0.4, 1.1))`
        assert_eq!(
            distance([0.1, 0.2, 0.3], [0.7, -0.4, 1.1]),
            1.1661903789690602
        );
        assert_eq!(distance([1.5; 3], [1.5; 3]), 0.0);
    }

    #[test]
    fn a_line_has_two_ends() {
        let (start, end) = ([0.0; 3], [10.0, 0.0, 0.0]);
        assert_eq!(nearest([4.0, 7.0, 0.0], start, end), [4.0, 0.0, 0.0]);
        assert_eq!(nearest([-4.0, 7.0, 0.0], start, end), start);
        assert_eq!(nearest([14.0, 7.0, 0.0], start, end), end);
    }

    #[test]
    fn a_plane_is_met_from_the_front_only() {
        let (above, below, up) = ([1.0, 2.0, 0.0], [1.0, -2.0, 0.0], [0.0, 1.0, 0.0]);
        assert_eq!(meets(above, below, [0.0; 3], up), Some([1.0, 0.0, 0.0]));
        assert_eq!(meets(below, above, [0.0; 3], up), None);
    }
}
