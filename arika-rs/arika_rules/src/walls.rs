//! The floors and walls of a stage, as a fighter and a shot meet them.
//!
//! A ball going from one point to another is stopped by flat polygons. From
//! 0x1A4F90 and 0x1A5FC0; see `research/NATIVE_FIGHT_MOVEMENT.md`.
use crate::space::{add, distance, dot, meets, nearest, sub, unit, Point, TINY};

/// Where a ball stops, and which way that side faces.
pub type Stop = (Point, Point);

#[derive(Clone, Debug)]
pub struct Polygon {
    pub points: Vec<Point>,
    pub normal: Point,
    /// Its left, right, back and front, seen from above.
    bounds: [f64; 4],
}

impl Polygon {
    /// `None` without a point.
    pub fn new(points: Vec<Point>, normal: Point) -> Option<Self> {
        let first = points.first()?;
        let mut bounds = [first[0], first[0], first[2], first[2]];
        for &[x, _, z] in &points {
            bounds[0] = bounds[0].min(x);
            bounds[1] = bounds[1].max(x);
            bounds[2] = bounds[2].min(z);
            bounds[3] = bounds[3].max(z);
        }
        Some(Self {
            points,
            normal,
            bounds,
        })
    }

    /// Seen from above, is it out of reach of a ball on that way?
    pub fn beside(&self, start: Point, end: Point, radius: f64) -> bool {
        let [left, right, back, front] = self.bounds;
        (start[0] < left - radius && end[0] < left - radius)
            || (start[0] > right + radius && end[0] > right + radius)
            || (start[2] < back - radius && end[2] < back - radius)
            || (start[2] > front + radius && end[2] > front + radius)
    }

    pub fn height(&self, point: Point) -> f64 {
        dot(sub(point, self.points[0]), self.normal)
    }

    /// Is a point of its plane inside of it (0x1A8FB0)?
    pub fn covers(&self, point: Point) -> bool {
        let [nx, ny, nz] = self.normal;
        let mut a = sub(self.points[self.points.len() - 1], point);
        for &corner in &self.points {
            let b = sub(corner, point);
            if (a[1] * b[2] - a[2] * b[1]) * nx
                + (a[2] * b[0] - a[0] * b[2]) * ny
                + (a[0] * b[1] - a[1] * b[0]) * nz
                < 0.0
            {
                return false;
            }
            a = b;
        }
        true
    }

    pub fn edges(&self) -> impl Iterator<Item = (Point, Point)> + '_ {
        let count = self.points.len();
        (0..count).map(move |index| (self.points[index], self.points[(index + 1) % count]))
    }

    /// The point of its border that is closest to another one.
    fn border(&self, point: Point) -> Point {
        let (mut best, mut least) = (self.points[0], f64::INFINITY);
        for (one, two) in self.edges() {
            let place = nearest(point, one, two);
            let far = distance(point, place);
            if far < least {
                (best, least) = (place, far);
            }
        }
        best
    }

    /// The point of it that is closest, and whether that is inside.
    pub fn closest(&self, point: Point) -> (Point, bool) {
        let spot = add(point, self.normal, -self.height(point));
        if self.covers(spot) {
            (spot, true)
        } else {
            (self.border(point), false)
        }
    }

    /// 0x1AB230: is it met on the way from a point to a ball?
    pub fn reached(&self, start: Point, middle: Point, radius: f64) -> bool {
        let near = self.height(middle);
        if near.abs() <= radius && self.covers(add(middle, self.normal, -near)) {
            return true;
        }
        let far = self.height(start);
        if near > 0.0 && far > radius || near < 0.0 && far < -radius {
            return false;
        }
        let (mut foot, mut begins) = (add(start, self.normal, -far), start);
        let same_side =
            near < 0.0 && far < 0.0 || near > 0.0 && far > 0.0 || near == 0.0 && far == 0.0;
        if !same_side {
            let along = sub(middle, start);
            let down = dot(along, self.normal);
            if down.abs() >= TINY && (0.0..=1.0).contains(&(-far / down)) {
                foot = add(start, along, -far / down);
                begins = foot;
            }
        }
        if self.covers(foot) {
            return true;
        }
        // 0x1AAD70: only where its border is closest to the beginning counts.
        let border = self.border(begins);
        distance(border, nearest(border, middle, start)) <= radius
    }

    /// How far along its way a ball first touches it, where, and whether
    /// that is inside.
    pub fn touched(
        &self,
        start: Point,
        way: Point,
        last: f64,
        radius: f64,
    ) -> Option<(f64, Point, bool)> {
        let far = |part: f64| {
            let point = add(start, way, part);
            distance(point, self.closest(point).0)
        };
        let steps = ((dot(way, way).sqrt() * last).ceil() as i64).max(2);
        let (mut before, mut found) = (0.0, None);
        for step in 0..=steps {
            let part = last * step as f64 / steps as f64;
            if far(part) <= radius {
                found = Some(part);
                break;
            }
            before = part;
        }
        let mut part = found?;
        if part == 0.0 && !self.closest(start).1 && far(last) > radius {
            return None; // it leaves an edge
        }
        if part != 0.0 {
            for _half in 0..16 {
                let middle = (before + part) / 2.0;
                if far(middle) <= radius {
                    part = middle;
                } else {
                    before = middle;
                }
            }
        }
        let (touch, inside) = self.closest(add(start, way, part));
        Some((part, touch, inside))
    }

    /// 0x1A8A00, then 0x1A86F0: a ball sits on an edge, and where that is.
    fn on_edge(
        &self,
        spot: Point,
        start: Point,
        end: Point,
        above: Point,
        radius: f64,
    ) -> Option<Stop> {
        let square = radius * radius;
        let (mut best, mut first, mut touch) = (1e7, 1e7, None);
        for (one, two) in self.edges() {
            let gap = sub(start, nearest(start, one, two));
            let far = dot(gap, gap);
            if first <= far {
                continue;
            }
            let point = nearest(spot, one, two);
            let gap = sub(point, nearest(point, start, end));
            let close = dot(gap, gap);
            if close > square {
                if best < square {
                    continue;
                }
            } else {
                first = far;
            }
            (best, touch) = (close, Some(point));
        }
        let touch = touch.filter(|_| best <= square)?;
        let (way, back) = (sub(spot, above), sub(above, touch));
        let (a, b) = (dot(way, way), 2.0 * dot(back, way));
        let inside = b * b - 4.0 * a * (dot(back, back) - square);
        if inside < 0.0 {
            return None;
        }
        let part = (-b - inside.sqrt()) / (2.0 * a);
        (0.0..=1.0)
            .contains(&part)
            .then(|| (add(above, way, part), touch))
    }

    /// Where a ball touches the plane, and up to where it went.
    fn foot(&self, start: Point, end: Point, height: f64) -> (Point, Point) {
        if height < 0.0 {
            if let Some(spot) = meets(start, end, self.points[0], self.normal) {
                return (spot, spot);
            }
        }
        (add(end, self.normal, -height), end)
    }
}

/// One thing of a stage that is made of polygons.
#[derive(Clone, Debug)]
pub struct Solid {
    pub center: Point,
    pub radius: f64,
    pub polygons: Vec<Polygon>,
}

impl Solid {
    /// The same, taken elsewhere by a matrix that keeps its shape.
    pub fn moved(&self, matrix: &[[f64; 4]; 4]) -> Self {
        let turn = |a: Point| -> Point {
            std::array::from_fn(|row| {
                a[0] * matrix[row][0] + a[1] * matrix[row][1] + a[2] * matrix[row][2]
            })
        };
        let go = |a: Point| -> Point {
            let a = turn(a);
            std::array::from_fn(|row| a[row] + matrix[row][3])
        };
        Self {
            center: go(self.center),
            radius: self.radius,
            polygons: self
                .polygons
                .iter()
                .filter_map(|one| {
                    Polygon::new(
                        one.points.iter().map(|&point| go(point)).collect(),
                        turn(one.normal),
                    )
                })
                .collect(),
        }
    }

    /// Could a ball on that way meet it at all?
    pub fn near(&self, start: Point, end: Point, radius: f64) -> bool {
        let gap = sub(self.center, nearest(self.center, start, end));
        dot(gap, gap) <= (2.0 * radius + self.radius).powi(2)
    }

    /// 0x1AB230: is it in the way from a point to a ball?
    pub fn hides(&self, start: Point, middle: Point, radius: f64) -> bool {
        self.near(start, middle, radius)
            && self
                .polygons
                .iter()
                .any(|polygon| polygon.reached(start, middle, radius))
    }

    /// 0x1A5FC0 for floors: where a ball sits on top.
    pub fn rest(&self, start: Point, mut end: Point, radius: f64) -> Option<Stop> {
        let (mut found, mut touch) = (None, None::<Stop>);
        for polygon in &self.polygons {
            let (mut normal, origin) = (polygon.normal, polygon.points[0]);
            if polygon.beside(start, end, radius + 0.01) || polygon.height(start) < 0.0 {
                continue;
            }
            let height = polygon.height(end);
            if height > radius {
                continue;
            }
            let spot = if height < 0.0 {
                match meets(start, end, origin, normal) {
                    Some(spot) => spot,
                    None => continue,
                }
            } else {
                // Straight up or down to it.
                meets(
                    add(end, [0.0, radius, 0.0], 1.0),
                    add(end, [0.0, -radius, 0.0], 1.0),
                    origin,
                    normal,
                )
                .unwrap_or([end[0], end[1] - radius, end[2]])
            };
            let above = add(spot, [0.0, 100.0, 0.0], 1.0);
            let on_face = meets(above, spot, add(origin, normal, radius), normal)
                .map(|middle| (middle, add(middle, normal, -radius)))
                .filter(|&(_, foot)| polygon.covers(foot));
            let stop = on_face.or_else(|| {
                let stop = polygon.on_edge(spot, start, end, above, radius)?;
                // Two faces that meet there count as one.
                if let Some((before, facing)) = touch {
                    let gap = sub(stop.1, before);
                    if dot(gap, gap) < TINY {
                        normal = unit(add(facing, normal, 1.0));
                    }
                }
                Some(stop)
            });
            if let Some((middle, foot)) = stop {
                end = middle;
                touch = Some((foot, normal));
                found = Some((middle, normal));
            }
        }
        found
    }

    /// 0x1A9DC0: where a ball meets it, and which way that faces.
    ///
    /// Each polygon that is touched ends the way earlier.
    pub fn touched(&self, start: Point, end: Point, radius: f64) -> Option<Stop> {
        if !self.near(start, end, radius) {
            return None;
        }
        let (way, mut last, mut found) = (sub(end, start), 1.0, None::<Stop>);
        for polygon in &self.polygons {
            let (one, two) = (polygon.height(start), polygon.height(end));
            if one.min(two) > radius || one.max(two) < -radius {
                continue;
            }
            let Some((part, touch, inside)) = polygon.touched(start, way, last, radius) else {
                continue;
            };
            last = part;
            let normal = match found {
                Some((spot, normal)) if !inside && distance(touch, spot) < TINY.sqrt() => {
                    unit(add(normal, polygon.normal, 1.0))
                }
                _ => polygon.normal,
            };
            found = Some((touch, normal));
        }
        found
    }

    /// 0x3D1450: a shot comes from behind a face, or moves against it.
    pub fn struck(&self, start: Point, end: Point, radius: f64) -> Option<Point> {
        let (spot, normal) = self.touched(start, end, radius)?;
        (dot(normal, sub(start, spot)) < 0.0 || dot(normal, sub(end, start)) < 0.0).then_some(spot)
    }

    /// Is any of it so close?
    pub fn crowds(&self, place: Point, radius: f64) -> bool {
        self.polygons
            .iter()
            .any(|polygon| distance(place, polygon.closest(place).0) <= radius)
    }

    /// 0x1A79D0: the edges of those polygons that are `left`.
    fn corners(
        &self,
        left: &[bool],
        start: Point,
        mut end: Point,
        radius: f64,
    ) -> Option<(Point, Point, Point)> {
        let mut found: Option<(Point, Point, Point)> = None;
        for (polygon, _) in self.polygons.iter().zip(left).filter(|(_, left)| **left) {
            let height = polygon.height(end);
            if height > radius {
                continue;
            }
            let (spot, reach) = polygon.foot(start, end, height);
            let (mut best, mut point) = (1e7, spot);
            for (one, two) in polygon.edges() {
                let place = nearest(spot, one, two);
                let gap = sub(spot, place);
                if dot(gap, gap) < best {
                    (best, point) = (dot(gap, gap), place);
                }
            }
            let mut way = sub(nearest(point, start, reach), point);
            if dot(way, way) > radius * radius {
                continue;
            }
            way = if dot(way, way) > TINY {
                unit(way)
            } else {
                polygon.normal
            };
            let normal = match found {
                Some((touch, _, normal))
                    if (0..3).all(|axis| (touch[axis] - point[axis]).abs() <= TINY) =>
                {
                    unit(add(normal, polygon.normal, 1.0))
                }
                _ => polygon.normal,
            };
            end = add(point, way, radius);
            found = Some((point, end, normal));
        }
        found
    }
}

/// Where a ball comes to rest on top of `solids`: the last one that stops it,
/// by its number.
pub fn floor(
    solids: &[&Solid],
    start: Point,
    mut end: Point,
    radius: f64,
) -> Option<(Stop, usize)> {
    let mut found = None;
    for (index, solid) in solids.iter().enumerate() {
        if !solid.near(start, end, radius) {
            continue;
        }
        if let Some(stop) = solid.rest(start, end, radius) {
            end = stop.0;
            found = Some((stop, index));
        }
    }
    found
}

/// A ball is pushed out sideways, and so slides along `solids`.
///
/// Up to three passes: faces, faces again, then edges alone.
pub fn wall(solids: &[&Solid], start: Point, mut end: Point, radius: f64) -> Option<(Stop, usize)> {
    let goal = end;
    let (mut hit, mut touch, mut normal) = (None, end, [0.0; 3]);
    let mut left: Vec<Vec<bool>> = solids
        .iter()
        .map(|solid| vec![true; solid.polygons.len()])
        .collect();
    let (mut edges, mut corner, mut by) = (Vec::new(), false, 0);
    for turn in 0..2 {
        for (number, solid) in solids.iter().enumerate() {
            let mut missed = false;
            for (index, polygon) in solid.polygons.iter().enumerate() {
                if !left[number][index] {
                    continue;
                }
                let behind = turn == 0 && polygon.height(start) < 0.0;
                let height = polygon.height(end);
                if behind || height > radius {
                    left[number][index] = false;
                    continue;
                }
                let spot = polygon.foot(start, end, height).0;
                if !polygon.covers(spot) {
                    missed = true;
                    continue;
                }
                (touch, normal, by) = (spot, polygon.normal, number);
                end = add(spot, normal, radius);
                hit = Some(end);
                left[number][index] = false;
            }
            if turn == 1 && missed {
                edges.push(number);
            }
        }
    }
    if hit.is_none() {
        for number in edges {
            let Some((point, stop, side)) =
                solids[number].corners(&left[number], start, end, radius)
            else {
                continue;
            };
            end = stop;
            let gap = sub(touch, point);
            normal = if corner && dot(gap, gap) < TINY {
                unit(add(normal, side, 1.0))
            } else {
                side
            };
            (touch, hit, corner, by) = (point, Some(stop), true, number);
        }
    }
    let mut hit = hit?;
    if corner {
        let way = unit(add(unit(sub(goal, start)), normal, 1.0));
        let gap = sub(hit, goal);
        let out = add(hit, way, radius.min(dot(gap, gap).sqrt()));
        hit = add(touch, unit(sub(out, touch)), radius + 0.1);
    }
    Some(((hit, normal), by))
}

#[cfg(test)]
mod tests {
    use super::*;

    const UP: Point = [0.0, 1.0, 0.0];

    fn ground() -> Solid {
        Solid {
            center: [0.0; 3],
            radius: 15.0,
            polygons: vec![Polygon::new(
                vec![
                    [-10.0, 0.0, -10.0],
                    [-10.0, 0.0, 10.0],
                    [10.0, 0.0, 10.0],
                    [10.0, 0.0, -10.0],
                ],
                UP,
            )
            .unwrap()],
        }
    }

    fn side() -> Solid {
        Solid {
            center: [10.0, 10.0, 0.0],
            radius: 15.0,
            polygons: vec![Polygon::new(
                vec![
                    [10.0, 0.0, 10.0],
                    [10.0, 20.0, 10.0],
                    [10.0, 20.0, -10.0],
                    [10.0, 0.0, -10.0],
                ],
                [-1.0, 0.0, 0.0],
            )
            .unwrap()],
        }
    }

    #[test]
    fn a_ball_sits_on_the_ground() {
        let (stop, by) = floor(&[&ground()], [0.0, 5.0, 0.0], [0.0, -5.0, 0.0], 1.5).unwrap();
        assert_eq!((stop, by), (([0.0, 1.5, 0.0], UP), 0));
        assert!(floor(&[&ground()], [30.0, 5.0, 0.0], [30.0, -5.0, 0.0], 1.5).is_none());
        assert!(floor(&[&ground()], [0.0, -5.0, 0.0], [0.0, 5.0, 0.0], 1.5).is_none());
    }

    #[test]
    fn a_ball_slides_along_a_wall() {
        let (stop, _) = wall(&[&side()], [0.0, 5.0, 0.0], [9.0, 5.0, 4.0], 3.5).unwrap();
        assert_eq!(stop, ([6.5, 5.0, 4.0], [-1.0, 0.0, 0.0]));
        assert!(wall(&[&side()], [0.0, 5.0, 0.0], [5.0, 5.0, 4.0], 3.5).is_none());
    }

    #[test]
    fn a_shot_stops_where_it_first_touches() {
        let spot = side()
            .struck([0.0, 5.0, 0.0], [20.0, 5.0, 0.0], 1.0)
            .unwrap();
        assert!(distance(spot, [10.0, 5.0, 0.0]) < 1e-3);
        assert!(side()
            .struck([0.0, 5.0, 0.0], [5.0, 5.0, 0.0], 1.0)
            .is_none());
    }

    #[test]
    fn a_board_hides_what_is_behind_it() {
        assert!(side().hides([0.0, 5.0, 0.0], [20.0, 5.0, 0.0], 1.0));
        assert!(!side().hides([0.0, 5.0, 0.0], [5.0, 5.0, 0.0], 1.0));
    }

    #[test]
    fn a_turned_floor_is_a_wall() {
        let matrix = [
            [0.0, -1.0, 0.0, 5.0],
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ];
        let moved = ground().moved(&matrix);
        assert_eq!(moved.polygons[0].normal, [-1.0, 0.0, 0.0]);
        assert_eq!(moved.center, [5.0, 0.0, 0.0]);
    }

    #[test]
    fn nothing_is_made_of_no_points() {
        assert!(Polygon::new(Vec::new(), UP).is_none());
    }
}
