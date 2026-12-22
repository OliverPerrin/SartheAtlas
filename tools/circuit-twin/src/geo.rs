//! Places: the site's own metres, longitude and latitude, and Lambert-93.
//!
//! The site measures x east and z south of the lap's origin, exactly as
//! `projectLngLat` in `src/data/trackGeo.ts` does.

pub type P2 = [f64; 2];

#[derive(Clone, Copy)]
pub struct Frame {
    pub longitude: f64,
    pub latitude: f64,
    east: f64,
    north: f64,
}

impl Frame {
    pub fn new(longitude: f64, latitude: f64) -> Self {
        let (a, e2) = (6378137.0, 0.00669437999014);
        let phi = latitude.to_radians();
        let w = (1.0 - e2 * phi.sin().powi(2)).sqrt();
        Frame {
            longitude,
            latitude,
            east: 1f64.to_radians() * a / w * phi.cos(),
            north: 1f64.to_radians() * a * (1.0 - e2) / w.powi(3),
        }
    }
    pub fn project(&self, longitude: f64, latitude: f64) -> P2 {
        [
            (longitude - self.longitude) * self.east,
            -(latitude - self.latitude) * self.north,
        ]
    }
    /// The site's metres to Lambert-93, in which every raster is cut.
    pub fn lambert(&self, [x, z]: P2) -> P2 {
        lambert93(
            self.longitude + x / self.east,
            self.latitude - z / self.north,
        )
    }
    /// The way back, by a few corrected guesses.
    pub fn site(&self, p: P2) -> P2 {
        let mut guess = [0.0, 0.0];
        let (o, x, z) = (
            self.lambert(guess),
            self.lambert([1.0, 0.0]),
            self.lambert([0.0, 1.0]),
        );
        let (a, b, c, d) = (x[0] - o[0], z[0] - o[0], x[1] - o[1], z[1] - o[1]);
        let det = a * d - b * c;
        for _ in 0..4 {
            let off = sub(p, self.lambert(guess));
            guess[0] += (d * off[0] - b * off[1]) / det;
            guess[1] += (a * off[1] - c * off[0]) / det;
        }
        guess
    }
}

pub fn lambert93(longitude: f64, latitude: f64) -> P2 {
    let (n, c, xs, ys, e) = (
        0.725607765053267,
        11754255.426096,
        700000.0,
        12655612.049876,
        0.0818191910428158,
    );
    let sine = latitude.to_radians().sin();
    let l = ((std::f64::consts::FRAC_PI_4 + latitude.to_radians() / 2.0).tan()
        * ((1.0 - e * sine) / (1.0 + e * sine)).powf(e / 2.0))
    .ln();
    let r = c * (-n * l).exp();
    let g = n * (longitude - 3.0).to_radians();
    [xs + r * g.sin(), ys - r * g.cos()]
}

pub fn sub(a: P2, b: P2) -> P2 {
    [a[0] - b[0], a[1] - b[1]]
}
pub fn dot(a: P2, b: P2) -> f64 {
    a[0] * b[0] + a[1] * b[1]
}
pub fn length(a: P2) -> f64 {
    a[0].hypot(a[1])
}
pub fn mix(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}

/// Even-odd test against every ring at once, so holes count as outside.
pub fn inside(rings: &[Vec<P2>], [x, y]: P2) -> bool {
    let mut odd = false;
    for ring in rings {
        for i in 0..ring.len() {
            let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
            if (a[1] > y) != (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] {
                odd = !odd;
            }
        }
    }
    odd
}

pub fn edge_distance(rings: &[Vec<P2>], p: P2) -> f64 {
    let mut best = f64::INFINITY;
    for ring in rings {
        for i in 0..ring.len() {
            let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
            let ab = sub(b, a);
            let t = (dot(sub(p, a), ab) / dot(ab, ab).max(1e-9)).clamp(0.0, 1.0);
            best = best.min(length([p[0] - a[0] - ab[0] * t, p[1] - a[1] - ab[1] * t]));
        }
    }
    best
}

pub fn area(ring: &[P2]) -> f64 {
    (0..ring.len())
        .map(|i| {
            let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
            a[0] * b[1] - b[0] * a[1]
        })
        .sum::<f64>()
        / 2.0
}

/// The smallest rectangle round a set of points.
#[derive(Clone, Copy, Debug)]
pub struct Rect {
    pub centre: P2,
    /// Unit vector along the long side.
    pub along: P2,
    pub half: P2,
}
impl Rect {
    pub fn across(&self) -> P2 {
        [-self.along[1], self.along[0]]
    }
    pub fn local(&self, p: P2) -> P2 {
        let d = sub(p, self.centre);
        [dot(d, self.along), dot(d, self.across())]
    }
    pub fn place(&self, [u, v]: P2) -> P2 {
        let w = self.across();
        [
            self.centre[0] + self.along[0] * u + w[0] * v,
            self.centre[1] + self.along[1] * u + w[1] * v,
        ]
    }
}
pub fn rectangle(points: &[P2], directions: &[P2]) -> Rect {
    let mut best: Option<(f64, Rect)> = None;
    for &d in directions {
        let l = length(d);
        if l < 0.3 {
            continue;
        }
        let u = [d[0] / l, d[1] / l];
        let w = [-u[1], u[0]];
        let (mut lo, mut hi) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
        for &p in points {
            for (k, axis) in [u, w].into_iter().enumerate() {
                lo[k] = lo[k].min(dot(p, axis));
                hi[k] = hi[k].max(dot(p, axis));
            }
        }
        let size = [hi[0] - lo[0], hi[1] - lo[1]];
        if best.is_none_or(|(a, _)| size[0] * size[1] < a) {
            let c = [(lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0];
            let centre = [u[0] * c[0] + w[0] * c[1], u[1] * c[0] + w[1] * c[1]];
            let rect = if size[0] >= size[1] {
                Rect {
                    centre,
                    along: u,
                    half: [size[0] / 2.0, size[1] / 2.0],
                }
            } else {
                Rect {
                    centre,
                    along: w,
                    half: [size[1] / 2.0, size[0] / 2.0],
                }
            };
            best = Some((size[0] * size[1], rect));
        }
    }
    best.map(|b| b.1).unwrap_or(Rect {
        centre: points[0],
        along: [1.0, 0.0],
        half: [0.5, 0.5],
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lambert_matches_the_national_example() {
        // Paris, Notre-Dame: 2.3499 E, 48.8530 N.
        let [x, y] = lambert93(2.3499, 48.8530);
        assert!(
            (x - 652303.0).abs() < 15.0 && (y - 6861685.0).abs() < 60.0,
            "{x} {y}"
        );
    }

    #[test]
    fn the_way_back_leads_back() {
        let frame = Frame::new(0.2218916, 47.9408187);
        let [x, z] = frame.site(frame.lambert([2100.0, -2800.0]));
        assert!((x - 2100.0).abs() < 1e-3 && (z + 2800.0).abs() < 1e-3);
    }

    #[test]
    fn a_turned_rectangle_is_found_again() {
        let turn = |[u, v]: P2| [u * 0.8 - v * 0.6 + 9.0, u * 0.6 + v * 0.8 - 4.0];
        let ring = [[-6.0, -2.0], [6.0, -2.0], [6.0, 2.0], [-6.0, 2.0]].map(turn);
        let sides: Vec<P2> = (0..4).map(|i| sub(ring[(i + 1) % 4], ring[i])).collect();
        let r = rectangle(&ring, &sides);
        assert!((r.half[0] - 6.0).abs() < 1e-9 && (r.half[1] - 2.0).abs() < 1e-9);
        assert!((r.centre[0] - 9.0).abs() < 1e-9 && (r.centre[1] + 4.0).abs() < 1e-9);
    }

    #[test]
    fn a_courtyard_is_outside() {
        let square = |r: f64| vec![[-r, -r], [r, -r], [r, r], [-r, r]];
        let rings = [square(10.0), square(4.0)];
        assert!(!inside(&rings, [0.0, 0.0]));
        assert!(inside(&rings, [7.0, 0.0]));
        assert!((edge_distance(&rings, [7.0, 0.0]) - 3.0).abs() < 1e-9);
    }
}
