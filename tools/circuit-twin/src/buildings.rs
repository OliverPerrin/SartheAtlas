//! Buildings: the national footprints, given the roofs the laser measured.
//!
//! A simple roof (flat, single pitch, gable, hipped) is fitted as such, so that
//! a house has a clean ridge. Where none fits, the roof is a surface drawn
//! through the measured heights. Grandstands and footbridges, which the map
//! lacks or shows as blocks, are built from what the laser saw.
use crate::{geo::*, ground::Grid, lap::Lap, pack::*, raster::*};
use rayon::prelude::*;
use spade::{
    ConstrainedDelaunayTriangulation, HasPosition, Point2, PositionInTriangulation, Triangulation,
};

/// True where something other than a plant stands.
pub type Marks = Raster<bool>;

pub const HOUSE: u8 = 0;
pub const FLATS: u8 = 1;
pub const SHED: u8 = 2;
pub const HALL: u8 = 3;
pub const STONE: u8 = 4;
pub const SEATS: u8 = 5;
pub const PITS: u8 = 6;
pub const PANEL: u8 = 7;
pub const ROOF: u8 = 15;

pub struct Footprint {
    pub rings: Vec<Vec<P2>>,
    pub usage: String,
    pub nature: String,
    pub height: f64,
}

#[derive(Default)]
pub struct Mesh {
    place: Vec<[u16; 4]>,
    uv: Vec<[u16; 2]>,
    /// How many corners each face has. All faces are flat and drawn as a fan.
    sides: Vec<u8>,
}
type P3 = [f64; 3];
/// Draws in the metres of one tile: x and z from its corner, y from the base.
struct Pen<'a> {
    mesh: &'a mut Mesh,
    corner: P2,
    style: u8,
    storeys: u8,
    tint: u8,
}
impl Pen<'_> {
    /// A flat polygon given as a fan; `uv` is in bays and storeys.
    fn face(&mut self, points: &[P3], uv: &[P2]) {
        let mut n = [0.0; 3];
        for i in 0..points.len() {
            let (a, b) = (points[i], points[(i + 1) % points.len()]);
            n[0] += (a[1] - b[1]) * (a[2] + b[2]);
            n[1] += (a[2] - b[2]) * (a[0] + b[0]);
            n[2] += (a[0] - b[0]) * (a[1] + b[1]);
        }
        let l = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]).sqrt();
        if l < 1e-6 {
            return;
        }
        self.mesh.sides.push(points.len() as u8);
        let code = self.style as u16 | (self.storeys.min(15) as u16) << 4 | (self.tint as u16) << 8;
        for (p, t) in points.iter().zip(uv) {
            self.mesh.place.push([
                ((p[0] - self.corner[0] + 128.0) * 64.0)
                    .round()
                    .clamp(0.0, 65535.0) as u16,
                ((p[1] + 100.0) * 64.0).round().clamp(0.0, 65535.0) as u16,
                ((p[2] - self.corner[1] + 128.0) * 64.0)
                    .round()
                    .clamp(0.0, 65535.0) as u16,
                code,
            ]);
            self.mesh
                .uv
                .push(t.map(|v| ((v + 16.0) * 128.0).round().clamp(0.0, 65535.0) as u16));
        }
    }
    fn wall(&mut self, a: P2, b: P2, foot: f64, tops: [f64; 2], storey: f64, bay: f64) {
        let l = length(sub(b, a));
        let bays = (l / bay).round().max(1.0);
        let bottom = foot - 1.2;
        self.face(
            &[
                [a[0], bottom, a[1]],
                [b[0], bottom, b[1]],
                [b[0], tops[1], b[1]],
                [a[0], tops[0], a[1]],
            ],
            &[
                [0.0, -1.2 / storey],
                [bays, -1.2 / storey],
                [bays, (tops[1] - foot) / storey],
                [0.0, (tops[0] - foot) / storey],
            ],
        );
    }
    /// A box standing on or floating over the ground, along `rect`.
    fn slab(
        &mut self,
        rect: &Rect,
        bottom: impl Fn(P2) -> f64,
        top: impl Fn(P2) -> f64,
        bay: f64,
        storey: f64,
    ) {
        let c: Vec<P2> = [[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]]
            .iter()
            .map(|s| [s[0] * rect.half[0], s[1] * rect.half[1]])
            .collect();
        let p = |uv: P2, y: f64| {
            let q = rect.place(uv);
            [q[0], y, q[1]]
        };
        for i in 0..4 {
            let (a, b) = (c[i], c[(i + 1) % 4]);
            let l = length(sub(b, a));
            let n = (l / bay).round().max(1.0);
            let high = (top(a) - bottom(a)) / storey;
            self.face(
                &[p(b, bottom(b)), p(a, bottom(a)), p(a, top(a)), p(b, top(b))],
                &[[n, 0.0], [0.0, 0.0], [0.0, high], [n, high]],
            );
        }
        let style = std::mem::replace(&mut self.style, ROOF);
        self.face(
            &[
                p(c[3], top(c[3])),
                p(c[2], top(c[2])),
                p(c[1], top(c[1])),
                p(c[0], top(c[0])),
            ],
            &[[0.0; 2]; 4],
        );
        self.style = PANEL;
        self.face(
            &[
                p(c[0], bottom(c[0])),
                p(c[1], bottom(c[1])),
                p(c[2], bottom(c[2])),
                p(c[3], bottom(c[3])),
            ],
            &[[0.0; 2]; 4],
        );
        self.style = style;
    }
}

#[derive(Clone, Copy)]
struct Spot {
    at: Point2<f64>,
    y: f64,
}
impl HasPosition for Spot {
    type Scalar = f64;
    fn position(&self) -> Point2<f64> {
        self.at
    }
}

type Net = ConstrainedDelaunayTriangulation<Spot>;
fn height_on(net: &Net, p: P2) -> Option<f64> {
    let PositionInTriangulation::OnFace(face) = net.locate(Point2::new(p[0], p[1])) else {
        return None;
    };
    let [a, b, c] = net.face(face).vertices().map(|v| *v.data());
    let d = (b.at.y - c.at.y) * (a.at.x - c.at.x) + (c.at.x - b.at.x) * (a.at.y - c.at.y);
    let u = ((b.at.y - c.at.y) * (p[0] - c.at.x) + (c.at.x - b.at.x) * (p[1] - c.at.y)) / d;
    let v = ((c.at.y - a.at.y) * (p[0] - c.at.x) + (a.at.x - c.at.x) * (p[1] - c.at.y)) / d;
    Some(u * a.y + v * b.y + (1.0 - u - v) * c.y)
}

/// Triangles over a footprint, with `folds` kept as edges.
fn cover(
    rings: &[Vec<P2>],
    folds: &[(P2, P2)],
    y: impl Fn(P2) -> f64,
    extra: &[(P2, f64)],
    tolerance: f64,
) -> Vec<[P3; 3]> {
    let mut net = Net::new();
    let spot = |p: P2, y: f64| Spot {
        at: Point2::new(p[0], p[1]),
        y,
    };
    for ring in rings {
        let handles: Vec<_> = ring
            .iter()
            .filter_map(|&p| net.insert(spot(p, y(p))).ok())
            .collect();
        for i in 0..handles.len() {
            let (a, b) = (handles[i], handles[(i + 1) % handles.len()]);
            if a != b && net.can_add_constraint(a, b) {
                net.add_constraint(a, b);
            }
        }
    }
    for &(a, b) in folds {
        if let (Ok(a), Ok(b)) = (net.insert(spot(a, y(a))), net.insert(spot(b, y(b)))) {
            if a != b && net.can_add_constraint(a, b) {
                net.add_constraint(a, b);
            }
        }
    }
    // Put a point where the surface is farthest off, until it is close enough.
    let mut left: Vec<(P2, f64)> = extra.to_vec();
    for _ in 0..60 {
        let mut worst: Option<(usize, f64)> = None;
        for (i, &(p, h)) in left.iter().enumerate() {
            if let Some(now) = height_on(&net, p) {
                let off = (now - h).abs();
                if off > tolerance && worst.is_none_or(|w| off > w.1) {
                    worst = Some((i, off));
                }
            }
        }
        let Some((i, _)) = worst else { break };
        let (p, h) = left.swap_remove(i);
        if net.insert(spot(p, h)).is_err() {
            break;
        }
    }
    net.inner_faces()
        .filter_map(|f| {
            let v = f.vertices().map(|v| *v.data());
            let middle = [0, 1].map(|k| {
                v.iter()
                    .map(|s| if k == 0 { s.at.x } else { s.at.y })
                    .sum::<f64>()
                    / 3.0
            });
            inside(rings, middle).then(|| [v[2], v[1], v[0]].map(|s| [s.at.x, s.y, s.at.y]))
        })
        .collect()
}

/// Least squares for y = a + b·p + c·q, with the worst fifth ignored.
fn plane(samples: &[(f64, f64, f64)]) -> ([f64; 3], f64) {
    let mut keep: Vec<&(f64, f64, f64)> = samples.iter().collect();
    let mut fit = [0.0; 3];
    let mut error = f64::INFINITY;
    for _ in 0..3 {
        let mut m = [[0.0; 4]; 3];
        for &&(p, q, y) in &keep {
            let row = [1.0, p, q];
            for i in 0..3 {
                for j in 0..3 {
                    m[i][j] += row[i] * row[j];
                }
                m[i][3] += row[i] * y;
            }
        }
        for i in 0..3 {
            m[i][i] += 1e-6;
            let pivot = m[i][i];
            for j in 0..4 {
                m[i][j] /= pivot;
            }
            for k in 0..3 {
                if k != i {
                    let f = m[k][i];
                    for j in 0..4 {
                        m[k][j] -= f * m[i][j];
                    }
                }
            }
        }
        fit = [m[0][3], m[1][3], m[2][3]];
        let off = |s: &(f64, f64, f64)| (fit[0] + fit[1] * s.0 + fit[2] * s.1 - s.2).abs();
        let mut all: Vec<&(f64, f64, f64)> = samples.iter().collect();
        all.sort_by(|a, b| off(a).total_cmp(&off(b)));
        all.truncate((samples.len() * 4 / 5).max(4.min(samples.len())));
        error = all.iter().map(|s| off(s)).sum::<f64>() / all.len() as f64;
        keep = all;
    }
    (fit, error)
}

fn clean(ring: &[P2]) -> Vec<P2> {
    let mut out: Vec<P2> = Vec::new();
    for &p in ring {
        if out.last().is_none_or(|&q| length(sub(p, q)) > 0.15) {
            out.push(p);
        }
    }
    while out.len() > 1 && length(sub(out[0], out[out.len() - 1])) < 0.15 {
        out.pop();
    }
    out
}

struct Site<'a> {
    frame: &'a Frame,
    surface: &'a Raster<f32>,
    terrain: &'a Raster<f32>,
    lap: &'a Lap,
    base: f64,
}
impl Site<'_> {
    fn top(&self, p: P2) -> f64 {
        self.surface.at(self.frame.lambert(p)) as f64 - self.base
    }
    fn ground(&self, p: P2) -> f64 {
        self.terrain.smooth(self.frame.lambert(p)) - self.base
    }
}

fn raise(site: &Site, print: &Footprint, corner: P2, seed: u64, mesh: &mut Mesh) -> &'static str {
    let mut rings: Vec<Vec<P2>> = print
        .rings
        .iter()
        .map(|r| clean(r))
        .filter(|r| r.len() > 2)
        .collect();
    if rings.is_empty() || area(&rings[0]).abs() < 5.0 {
        return "too small";
    }
    // Outer ring one way round, courtyards the other, so walls face outwards.
    for (i, ring) in rings.iter_mut().enumerate() {
        if (area(ring) > 0.0) != (i == 0) {
            ring.reverse();
        }
    }
    let size = rings.iter().map(|r| area(r)).sum::<f64>();
    let sides: Vec<P2> = (0..rings[0].len())
        .map(|i| sub(rings[0][(i + 1) % rings[0].len()], rings[0][i]))
        .collect();
    let rect = rectangle(&rings[0], &sides);
    let foot = rings[0].iter().map(|&p| site.ground(p)).sum::<f64>() / rings[0].len() as f64;
    let step = (size.sqrt() / 24.0).clamp(0.5, 2.0);
    let mut samples = Vec::new();
    let (nu, nv) = ((rect.half[0] / step) as i64, (rect.half[1] / step) as i64);
    for i in -nu..=nu {
        for j in -nv..=nv {
            let q = [i as f64 * step, j as f64 * step];
            let p = rect.place(q);
            if inside(&rings, p) && edge_distance(&rings, p) > 0.6 {
                let y = site.top(p);
                if y - foot > 1.2 {
                    samples.push((q[0], q[1], y));
                }
            }
        }
    }
    let known = print.height.clamp(2.2, 60.0);
    if samples.len() < 4 {
        samples = vec![(0.0, 0.0, foot + known); 4];
    }
    let (s, mut tint) = (&samples, (crate::trees::chance(seed, 3) * 255.0) as u8);
    let nearest = site.lap.distance(rect.centre);
    let (along, offset) = if nearest < 400.0 {
        site.lap.locate(rect.centre)
    } else {
        (0.0, 400.0)
    };

    let pits =
        offset > 0.0 && nearest < 75.0 && size > 1500.0 && !(500.0..13_000.0).contains(&along);
    // The long stand over the pits is the pits' own roof.
    let stand = print.nature == "Tribune" && !pits;
    if stand && rect.half[1] > 2.5 {
        let (fit, _) = plane(s);
        let mut r = rect;
        // The seats look at the road.
        let look = r.local(site.lap.at(along))[1];
        let front = if look >= 0.0 { 1.0 } else { -1.0 };
        let roof = |[u, v]: P2| fit[0] + fit[1] * u + fit[2] * v;
        let mean = fit[0] - foot;
        let mut pen = Pen {
            mesh,
            corner,
            style: PANEL,
            storeys: 1,
            tint,
        };
        let covered = mean > 6.0 && (fit[2] * front) > -0.22;
        let back = if covered {
            mean * 0.62
        } else {
            (mean * 1.75)
                .min(roof([0.0, -front * r.half[1]]) - foot)
                .max(2.5)
        };
        let (hu, hv) = (r.half[0], r.half[1]);
        let p = |u: f64, v: f64, y: f64| {
            let q = rect.place([u, v * front]);
            [q[0], y, q[1]]
        };
        let turn = |pen: &mut Pen, mut f: Vec<P3>, mut t: Vec<P2>| {
            if front < 0.0 {
                f.reverse();
                t.reverse();
            }
            pen.face(&f, &t);
        };
        let (low, high) = (foot + 1.4, foot + back);
        pen.style = SEATS;
        let long = hu * 2.0 / 0.55;
        let rows = (hv * 2.0 / 0.8).round();
        turn(
            &mut pen,
            vec![
                p(-hu, hv, low),
                p(hu, hv, low),
                p(hu, -hv, high),
                p(-hu, -hv, high),
            ],
            vec![
                [0.0, 0.0],
                [long.min(480.0), 0.0],
                [long.min(480.0), rows],
                [0.0, rows],
            ],
        );
        pen.style = PANEL;
        let top = if covered {
            roof([0.0, -front * hv])
        } else {
            high + 1.0
        };
        turn(
            &mut pen,
            vec![
                p(hu, hv, foot - 1.0),
                p(-hu, hv, foot - 1.0),
                p(-hu, hv, low),
                p(hu, hv, low),
            ]
            .into_iter()
            .rev()
            .collect(),
            vec![[hu / 2.0, 1.0], [0.0, 1.0], [0.0, 0.0], [hu / 2.0, 0.0]],
        );
        turn(
            &mut pen,
            vec![
                p(-hu, -hv, foot - 1.0),
                p(hu, -hv, foot - 1.0),
                p(hu, -hv, top),
                p(-hu, -hv, top),
            ]
            .into_iter()
            .rev()
            .collect(),
            vec![[0.0, 3.0], [hu / 2.0, 3.0], [hu / 2.0, 0.0], [0.0, 0.0]],
        );
        for e in [-1.0, 1.0] {
            let mut f = vec![
                p(e * hu, hv, foot - 1.0),
                p(e * hu, hv, low),
                p(e * hu, -hv, high),
                p(e * hu, -hv, foot - 1.0),
            ];
            if e > 0.0 {
                f.reverse();
            }
            turn(&mut pen, f, vec![[0.0; 2]; 4]);
        }
        if covered {
            r.half = [hu + 0.5, hv + 0.8];
            pen.slab(&r, |q| roof(q) - 0.7, roof, 6.0, 1.0);
            let posts = (hu / 9.0).ceil().max(1.0);
            for i in 0..=(posts as i64 * 2) {
                let u = (i as f64 / posts - 1.0) * (hu - 0.4);
                let post = Rect {
                    centre: rect.place([u, -front * hv * 0.25]),
                    along: rect.along,
                    half: [0.18, 0.18],
                };
                pen.slab(
                    &post,
                    |_| foot + back * 0.4,
                    |_| roof([u, -front * hv * 0.25]) - 0.6,
                    1.0,
                    20.0,
                );
            }
        }
        return "stand";
    }

    // Which simple roof comes closest?
    let mut heights: Vec<f64> = s.iter().map(|v| v.2).collect();
    heights.sort_by(f64::total_cmp);
    let middle = heights[heights.len() / 2];
    let mut off: Vec<f64> = heights.iter().map(|h| (h - middle).abs()).collect();
    off.sort_by(f64::total_cmp);
    let keep = (off.len() * 4 / 5).max(1);
    let flat = off[..keep].iter().sum::<f64>() / keep as f64;
    #[derive(Clone, Copy)]
    enum Roof {
        Flat(f64),
        Pitch([f64; 3]),
        /// Ridge along the rectangle (false) or across it (true), its offset, eaves and slope.
        Gable(bool, f64, f64, f64),
        Hip(f64, f64),
    }
    let mut best = (Roof::Flat(middle), flat - 0.05);
    let (fit, error) = plane(s);
    if error + 0.06 < best.1 && fit[1].hypot(fit[2]) < 1.2 {
        best = (Roof::Pitch(fit), error + 0.06);
    }
    for turned in [false, true] {
        for k in -4..=4 {
            let half = if turned { rect.half[0] } else { rect.half[1] };
            let shift = k as f64 * 0.1 * half;
            let folded: Vec<_> = s
                .iter()
                .map(|&(u, v, y)| (half - ((if turned { u } else { v }) - shift).abs(), 0.0, y))
                .collect();
            let (fit, error) = plane(&folded);
            let error = error + 0.05 + 0.01 * (k as f64).abs();
            if error < best.1 && fit[1] > 0.12 && fit[1] < 2.2 {
                best = (Roof::Gable(turned, shift, fit[0], fit[1]), error);
            }
        }
    }
    let filled = size / (4.0 * rect.half[0] * rect.half[1]);
    if filled > 0.88 && rings.len() == 1 {
        let folded: Vec<_> = s
            .iter()
            .map(|&(u, v, y)| ((rect.half[0] - u.abs()).min(rect.half[1] - v.abs()), 0.0, y))
            .collect();
        let (fit, error) = plane(&folded);
        if error + 0.05 < best.1 && fit[1] > 0.15 && fit[1] < 2.2 {
            best = (Roof::Hip(fit[0], fit[1]), error + 0.05);
        }
    }
    let uneven = best.1 > 0.42 && size > 70.0 && (nearest < 1200.0 || size > 400.0);
    let floor = foot + 2.0;
    let measured = |p: P2| -> f64 {
        // The nearest measured height inside the walls.
        let q = rect.local(p);
        let mut near: Vec<(f64, f64)> = s
            .iter()
            .map(|v| ((v.0 - q[0]).hypot(v.1 - q[1]), v.2))
            .collect();
        near.sort_by(|a, b| a.0.total_cmp(&b.0));
        near.truncate(5);
        near.sort_by(|a, b| a.1.total_cmp(&b.1));
        near[near.len() / 2].1.max(floor)
    };
    let analytic = |p: P2| -> f64 {
        let [u, v] = rect.local(p);
        match best.0 {
            Roof::Flat(y) => y,
            Roof::Pitch(f) => f[0] + f[1] * u + f[2] * v,
            Roof::Gable(t, shift, eaves, slope) => {
                let half = if t { rect.half[0] } else { rect.half[1] };
                eaves + slope * (half - ((if t { u } else { v }) - shift).abs())
            }
            Roof::Hip(eaves, slope) => {
                eaves
                    + slope
                        * (rect.half[0] - u.abs())
                            .min(rect.half[1] - v.abs())
                            .max(0.0)
            }
        }
        .max(floor)
    };
    let mut folds: Vec<(P2, P2)> = Vec::new();
    if !uneven {
        if let Roof::Gable(turned, shift, ..) = best.0 {
            // Cut the walls where the ridge meets them, so that they rise to it.
            let axis = if turned { 0 } else { 1 };
            let mut cuts: Vec<(f64, P2)> = Vec::new();
            for ring in rings.iter_mut() {
                let mut cut = Vec::with_capacity(ring.len() + 2);
                for i in 0..ring.len() {
                    let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
                    cut.push(a);
                    let (da, db) = (rect.local(a)[axis] - shift, rect.local(b)[axis] - shift);
                    if da * db < 0.0 {
                        let t = da / (da - db);
                        let p = [mix(a[0], b[0], t), mix(a[1], b[1], t)];
                        cut.push(p);
                        cuts.push((rect.local(p)[1 - axis], p));
                    }
                }
                *ring = cut;
            }
            cuts.sort_by(|a, b| a.0.total_cmp(&b.0));
            for pair in cuts.windows(2) {
                let m = [
                    (pair[0].1[0] + pair[1].1[0]) / 2.0,
                    (pair[0].1[1] + pair[1].1[1]) / 2.0,
                ];
                if inside(&rings, m) {
                    folds.push((pair[0].1, pair[1].1));
                }
            }
        }
        if let Roof::Hip(..) = best.0 {
            let e = rect.half[0] - rect.half[1];
            let ends = [rect.place([-e, 0.0]), rect.place([e, 0.0])];
            folds.push((ends[0], ends[1]));
            for (i, end) in ends.iter().enumerate() {
                for v in [-1.0, 1.0] {
                    let c = rect.place([
                        if i == 0 { -1.0 } else { 1.0 } * rect.half[0],
                        v * rect.half[1],
                    ]);
                    let near = rings[0]
                        .iter()
                        .min_by(|a, b| length(sub(**a, c)).total_cmp(&length(sub(**b, c))))
                        .unwrap();
                    folds.push((*end, *near));
                }
            }
        }
    }
    let y = |p: P2| if uneven { measured(p) } else { analytic(p) };
    let eaves = rings
        .iter()
        .flatten()
        .map(|&p| y(p))
        .fold(f64::INFINITY, f64::min)
        - foot;
    let (style, bay, storey) = if pits {
        (PITS, 5.6, 4.0)
    } else {
        match print.usage.as_str() {
            _ if print.nature == "Eglise"
                || print.nature == "Chapelle"
                || print.nature.starts_with("Tour") =>
            {
                (STONE, 4.5, 4.5)
            }
            "Religieux" => (STONE, 4.5, 4.5),
            "Résidentiel" if size > 380.0 && eaves > 7.0 => (FLATS, 3.4, 2.8),
            "Résidentiel" => (HOUSE, 3.3, 2.7),
            "Annexe" => (SHED, 3.4, 2.6),
            "structure" => (PANEL, 5.0, 3.0),
            "Indifférencié" if size < 260.0 => {
                if eaves > 3.4 {
                    (HOUSE, 3.3, 2.7)
                } else {
                    (SHED, 3.4, 2.6)
                }
            }
            _ => (HALL, 6.0, 4.6),
        }
    };
    if style == PITS {
        tint = 128;
    }
    let storeys = (eaves / storey).round().clamp(1.0, 15.0);
    let storey = (eaves / storeys).max(1.6);
    let mut pen = Pen {
        mesh,
        corner,
        style,
        storeys: storeys as u8,
        tint,
    };
    for ring in &rings {
        for i in 0..ring.len() {
            let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
            pen.wall(b, a, foot, [y(b), y(a)], storey, bay);
        }
    }
    pen.style = ROOF;
    let extra: Vec<(P2, f64)> = if uneven {
        s.iter().map(|&(u, v, h)| (rect.place([u, v]), h)).collect()
    } else {
        vec![]
    };
    for t in cover(&rings, &folds, y, &extra, 0.45) {
        pen.face(&t, &[[0.0; 2]; 3]);
    }
    if uneven {
        "surface"
    } else {
        match best.0 {
            Roof::Flat(_) => "flat",
            Roof::Pitch(_) => "pitched",
            Roof::Gable(..) => "gable",
            Roof::Hip(..) => "hipped",
        }
    }
}

/// Things that stand but are not on the map: flat-topped, not green, off any
/// footprint. Mostly stands, bridges over the road, tents and gantries.
pub struct Found {
    pub rect: Rect,
    pub top: f64,
    pub bridge: bool,
}
pub fn mark(
    prints: &[Footprint],
    frame: &Frame,
    site_of: &dyn Fn(P2) -> P2,
    above: &Raster<f32>,
    surface: &Raster<f32>,
    photo: &Raster<Rgb>,
    lap: &Lap,
    base: f64,
) -> (Marks, Vec<Found>) {
    let mut marks: Marks = Raster::empty(
        above.west,
        above.north,
        above.step,
        above.width,
        above.height,
    );
    for print in prints {
        let ring: Vec<P2> = print.rings[0].iter().map(|&p| frame.lambert(p)).collect();
        let cells: Vec<(i64, i64)> = ring.iter().map(|&p| marks.cell(p)).collect();
        let (c0, c1) = (
            cells.iter().map(|c| c.0).min().unwrap() - 3,
            cells.iter().map(|c| c.0).max().unwrap() + 3,
        );
        let (r0, r1) = (
            cells.iter().map(|c| c.1).min().unwrap() - 3,
            cells.iter().map(|c| c.1).max().unwrap() + 3,
        );
        let rings = [ring];
        for r in r0.max(0)..=r1.min(marks.height as i64 - 1) {
            for c in c0.max(0)..=c1.min(marks.width as i64 - 1) {
                let p = marks.centre(c as usize, r as usize);
                if inside(&rings, p) || edge_distance(&rings, p) < 1.2 {
                    let w = marks.width;
                    marks.data[r as usize * w + c as usize] = true;
                }
            }
        }
    }
    // Flat, high and not a plant, one flag for each square metre.
    let (w, h) = (above.width / 2, above.height / 2);
    let mut flags = vec![0u8; w * h];
    flags.par_chunks_mut(w).enumerate().for_each(|(r, row)| {
        for (c, flag) in row.iter_mut().enumerate() {
            let (i, j) = (c as i64 * 2, r as i64 * 2);
            let high = above.get(i, j);
            if !(2.4..30.0).contains(&high) || marks.get(i, j) {
                continue;
            }
            let g = |a: i64, b: i64| surface.get(i + a, j + b);
            let bend = (g(-2, 0) + g(2, 0) - 2.0 * g(0, 0))
                .abs()
                .max((g(0, -2) + g(0, 2) - 2.0 * g(0, 0)).abs());
            let p = photo.get(i, j);
            let sum = p.iter().map(|&v| v as f32).sum::<f32>().max(1.0);
            let green = (2.0 * p[1] as f32 - p[0] as f32 - p[2] as f32) / sum;
            *flag = if bend < 0.3 && green < 0.05 { 2 } else { 1 };
        }
    });
    let mut found = Vec::new();
    let mut stack = Vec::new();
    for start in 0..w * h {
        if flags[start] == 0 {
            continue;
        }
        let mut cells = Vec::new();
        let mut even = 0;
        stack.push(start);
        let first = std::mem::replace(&mut flags[start], 0);
        even += (first == 2) as usize;
        while let Some(i) = stack.pop() {
            cells.push(i);
            let (c, r) = ((i % w) as i64, (i / w) as i64);
            for (dc, dr) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                let (c, r) = (c + dc, r + dr);
                if c < 0 || r < 0 || c >= w as i64 || r >= h as i64 {
                    continue;
                }
                let k = r as usize * w + c as usize;
                if flags[k] != 0 {
                    even += (flags[k] == 2) as usize;
                    flags[k] = 0;
                    stack.push(k);
                }
            }
        }
        if cells.len() < 24 || cells.len() > 9000 || even * 100 < cells.len() * 52 {
            continue;
        }
        let points: Vec<P2> = cells
            .iter()
            .map(|&i| {
                site_of([
                    above.west + (i % w) as f64 + 0.5,
                    above.north - (i / w) as f64 - 0.5,
                ])
            })
            .collect();
        let turns: Vec<P2> = (0..45)
            .map(|k| (k as f64 * 2f64.to_radians()).sin_cos())
            .map(|(s, c)| [c, s])
            .collect();
        let rect = rectangle(&points, &turns);
        if (cells.len() as f64) < rect.half[0] * rect.half[1] * 4.0 * 0.6 || rect.half[1] < 1.2 {
            continue;
        }
        let mut tops: Vec<f64> = cells
            .iter()
            .map(|&i| surface.get((i % w) as i64 * 2, (i / w) as i64 * 2) as f64 - base)
            .collect();
        tops.sort_by(f64::total_cmp);
        let bridge = points.iter().any(|&p| lap.distance(p) < 5.0);
        for &i in &cells {
            for (dc, dr) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
                let k = ((i / w) * 2 + dr) * marks.width + (i % w) * 2 + dc;
                marks.data[k] = true;
            }
        }
        found.push(Found {
            rect,
            top: tops[tops.len() * 7 / 10],
            bridge,
        });
    }
    println!(
        "{} things off the map, {} of them over the road",
        found.len(),
        found.iter().filter(|f| f.bridge).count()
    );
    (marks, found)
}

#[allow(clippy::too_many_arguments)]
pub fn build(
    grid: &Grid,
    frame: &Frame,
    surface: &Raster<f32>,
    terrain: &Raster<f32>,
    lap: &Lap,
    prints: &[Footprint],
    found: &[Found],
    base: f64,
    pack: &mut Builder,
) -> (Vec<Run>, Vec<Run>) {
    let site = Site {
        frame,
        surface,
        terrain,
        lap,
        base,
    };
    let mut by_tile: Vec<Vec<usize>> = vec![vec![]; crate::ground::COLUMNS * crate::ground::ROWS];
    for (i, print) in prints.iter().enumerate() {
        let n = print.rings[0].len() as f64;
        let c = [0, 1].map(|k| print.rings[0].iter().map(|p| p[k]).sum::<f64>() / n);
        if let Some(t) = grid.tile(c) {
            by_tile[t].push(i);
        }
    }
    let meshes: Vec<(Mesh, Vec<&'static str>)> = by_tile
        .par_iter()
        .enumerate()
        .map(|(t, list)| {
            let (mut mesh, corner) = (Mesh::default(), grid.corner(t));
            let kinds = list
                .iter()
                .map(|&i| raise(&site, &prints[i], corner, i as u64, &mut mesh))
                .collect();
            for f in found.iter().filter(|f| grid.tile(f.rect.centre) == Some(t)) {
                bridge_or_block(&site, f, corner, &mut mesh);
            }
            (mesh, kinds)
        })
        .collect();
    let mut kinds = std::collections::BTreeMap::new();
    for k in meshes.iter().flat_map(|m| &m.1) {
        *kinds.entry(*k).or_insert(0) += 1;
    }
    println!("roofs: {kinds:?}");
    let (mut faces, mut corners) = (vec![], vec![]);
    let mut all = Mesh::default();
    let mut drawn = 0;
    for (mesh, _) in meshes {
        let count = mesh.sides.iter().map(|&n| (n as usize - 2) * 3).sum();
        faces.push(Run {
            start: drawn,
            count,
        });
        drawn += count;
        corners.push(Run {
            start: all.place.len(),
            count: mesh.place.len(),
        });
        all.sides.extend(mesh.sides);
        all.place.extend(mesh.place);
        all.uv.extend(mesh.uv);
    }
    println!("{} corners, {} triangles", all.place.len(), drawn / 3);
    // Most corners repeat one just before them: say how far back that was. The
    // rest are points, and most of those stand over or beside an earlier one.
    let mut first = 0;
    let code: Vec<u16> = all
        .sides
        .iter()
        .map(|&n| {
            first += n as usize;
            all.place[first - 1][3]
        })
        .collect();
    let (same, fresh) = repeats(all.place.iter().map(|p| [p[0], p[1], p[2]]));
    let points: Vec<[u16; 4]> = fresh.iter().map(|&i| all.place[i]).collect();
    let (under, spots) = repeats(points.iter().map(|p| [p[0], p[2]]));
    let (level, levels) = repeats(points.iter().map(|p| p[1]));
    let (storey, storeys) = repeats(all.uv.iter().map(|t| t[1]));
    let pick = |from: &[usize], k: usize| from.iter().map(|&i| points[i][k]).collect::<Vec<_>>();
    pack.put("sides", &all.sides).put("code", &code);
    pack.put("same", &same)
        .put("under", &under)
        .put("level", &level);
    pack.steps("x", &pick(&spots, 0), 1)
        .steps("z", &pick(&spots, 2), 1)
        .steps("y", &pick(&levels, 1), 1);
    let bays: Vec<u16> = all.uv.iter().map(|t| t[0]).collect();
    let tops: Vec<u16> = storeys.iter().map(|&i| all.uv[i][1]).collect();
    pack.put("bay", &bays)
        .put("storey", &storey)
        .put("top", &tops);
    (faces, corners)
}

fn bridge_or_block(site: &Site, f: &Found, corner: P2, mesh: &mut Mesh) {
    let mut pen = Pen {
        mesh,
        corner,
        style: PANEL,
        storeys: 1,
        tint: 230,
    };
    if f.bridge {
        let deep = (f.rect.half[1] * 0.9).clamp(1.0, 3.2);
        pen.slab(&f.rect, |_| f.top - deep, |_| f.top, 4.0, deep);
        for e in [-1.0, 1.0] {
            let end = f.rect.place([e * (f.rect.half[0] - 0.8), 0.0]);
            let tower = Rect {
                centre: end,
                along: f.rect.along,
                half: [0.8, f.rect.half[1] * 0.9],
            };
            if site.lap.distance(end) > 9.0 {
                let ground = site.ground(end) - 0.6;
                pen.slab(&tower, |_| ground, |_| f.top - 0.05, 4.0, 3.0);
            }
        }
    } else {
        let ground = site.ground(f.rect.centre) - 0.8;
        pen.slab(&f.rect, |_| ground, |_| f.top, 5.0, 3.0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_plane_survives_a_chimney() {
        let mut s: Vec<(f64, f64, f64)> = (0..100)
            .map(|i| ((i % 10) as f64, (i / 10) as f64, 0.0))
            .collect();
        for v in &mut s {
            v.2 = 3.0 + 0.4 * v.0 - 0.1 * v.1;
        }
        s[37].2 += 4.0;
        s[38].2 += 4.0;
        let (fit, error) = plane(&s);
        assert!(
            (fit[0] - 3.0).abs() < 0.02 && (fit[1] - 0.4).abs() < 0.01 && error < 0.02,
            "{fit:?} {error}"
        );
    }

    #[test]
    fn a_gabled_square_is_covered_once() {
        let ring = vec![
            [-4.0, -3.0],
            [-4.0, 0.0],
            [-4.0, 3.0],
            [4.0, 3.0],
            [4.0, 0.0],
            [4.0, -3.0],
        ];
        let faces = cover(
            &[ring],
            &[([-4.0, 0.0], [4.0, 0.0])],
            |p| 5.0 - p[1].abs(),
            &[],
            0.1,
        );
        let covered: f64 = faces
            .iter()
            .map(|t| area(&t.map(|p| [p[0], p[2]])).abs())
            .sum();
        assert!((covered - 48.0).abs() < 1e-9);
        // No triangle may cross the ridge.
        assert!(
            faces
                .iter()
                .all(|t| t.iter().all(|p| p[2] >= 0.0) || t.iter().all(|p| p[2] <= 0.0))
        );
    }
}
