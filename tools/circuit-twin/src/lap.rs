//! The road: a strip that follows the lap, 32 m to each side, with its own
//! heights, its own photograph and the rails that line it.
use crate::{geo::*, ground, pack::Builder, raster::*};
use rayon::prelude::*;
use std::{fs, io, path::Path};

pub const PARTS: usize = 16;
pub const STATIONS: usize = 200;
pub const HALF: f64 = 32.0;
pub const ACROSS: [f64; 17] = [
    -32.0, -25.0, -19.0, -14.0, -10.5, -8.0, -6.0, -3.0, 0.0, 3.0, 6.0, 8.0, 10.5, 14.0, 19.0,
    25.0, 32.0,
];

pub struct Lap {
    pub points: Vec<P2>,
    cum: Vec<f64>,
    pub length: f64,
}
impl Lap {
    pub fn new(points: Vec<P2>, cum: Vec<f64>, length: f64) -> Self {
        Lap {
            points,
            cum,
            length,
        }
    }
    /// A smooth curve through the lap's points, by distance along the lap.
    pub fn at(&self, s: f64) -> P2 {
        let s = s.rem_euclid(self.length);
        let n = self.points.len();
        let i = self
            .cum
            .partition_point(|&c| c <= s)
            .saturating_sub(1)
            .min(n - 1);
        let end = if i + 1 < n {
            self.cum[i + 1]
        } else {
            self.length
        };
        let t = (s - self.cum[i]) / (end - self.cum[i]).max(1e-9);
        let p = |k: i64| self.points[(i as i64 + k).rem_euclid(n as i64) as usize];
        let (a, b, c, d) = (p(-1), p(0), p(1), p(2));
        [0, 1].map(|k| {
            0.5 * (2.0 * b[k]
                + (c[k] - a[k]) * t
                + (2.0 * a[k] - 5.0 * b[k] + 4.0 * c[k] - d[k]) * t * t
                + (3.0 * b[k] - a[k] - 3.0 * c[k] + d[k]) * t * t * t)
        })
    }
    /// Unit vector ahead, taken over a car's length or two so it turns evenly.
    pub fn ahead(&self, s: f64) -> P2 {
        let d = sub(self.at(s + 7.0), self.at(s - 7.0));
        let l = length(d).max(1e-9);
        [d[0] / l, d[1] / l]
    }
    /// To the right of the direction of travel (z points south).
    pub fn right(&self, s: f64) -> P2 {
        let [x, z] = self.ahead(s);
        [-z, x]
    }
    /// How far the strip may reach each way before its lines would cross.
    fn reach(&self, s: f64) -> [f64; 2] {
        let (a, b) = (self.ahead(s - 6.0), self.ahead(s + 6.0));
        let bend = (a[0] * b[1] - a[1] * b[0]).asin() / 12.0;
        let limit = |inner: bool| {
            if inner {
                (0.92 / bend.abs().max(1e-6)).min(HALF)
            } else {
                HALF
            }
        };
        [limit(bend < 0.0), limit(bend > 0.0)]
    }
    pub fn distance(&self, p: P2) -> f64 {
        let n = self.points.len();
        (0..n)
            .map(|i| {
                let (a, b) = (self.points[i], self.points[(i + 1) % n]);
                if (p[0] - a[0]).abs() > 700.0 || (p[1] - a[1]).abs() > 700.0 {
                    return 700.0;
                }
                let ab = sub(b, a);
                let t = (dot(sub(p, a), ab) / dot(ab, ab).max(1e-9)).clamp(0.0, 1.0);
                length([p[0] - a[0] - ab[0] * t, p[1] - a[1] - ab[1] * t])
            })
            .fold(700.0, f64::min)
    }
    /// Distance along the lap of the point nearest to `p`, and its side offset.
    pub fn locate(&self, p: P2) -> (f64, f64) {
        let n = self.points.len();
        let mut best = (f64::INFINITY, 0.0, 0.0);
        for i in 0..n {
            let (a, b) = (self.points[i], self.points[(i + 1) % n]);
            let ab = sub(b, a);
            let t = (dot(sub(p, a), ab) / dot(ab, ab).max(1e-9)).clamp(0.0, 1.0);
            let off = [p[0] - a[0] - ab[0] * t, p[1] - a[1] - ab[1] * t];
            let d = length(off);
            if d < best.0 {
                let side = (ab[0] * off[1] - ab[1] * off[0]).signum();
                best = (d, self.cum[i] + t * length(ab), side * d);
            }
        }
        (best.1, best.2)
    }
}

/// Finds the line of rails on one side: the laser sees them only here and
/// there, so take the steadiest path through what it did see.
fn rails(lap: &Lap, frame: &Frame, above: &Raster<f32>, side: f64) -> Vec<(f64, f64)> {
    const OFFSETS: usize = 50;
    let place = |k: usize| 7.0 + k as f64 * 0.5;
    let n = PARTS * STATIONS;
    let gap = lap.length / n as f64;
    let seen: Vec<([f64; OFFSETS], [f64; OFFSETS])> = (0..n)
        .into_par_iter()
        .map(|i| {
            let (mut score, mut tall) = ([0.0; OFFSETS], [0.0f64; OFFSETS]);
            for j in 0..8 {
                let s = (i as f64 + j as f64 / 8.0) * gap;
                let (c, r) = (lap.at(s), lap.right(s));
                let h = |o: f64| {
                    above.at(frame.lambert([c[0] + r[0] * side * o, c[1] + r[1] * side * o])) as f64
                };
                for k in 0..OFFSETS {
                    let o = place(k);
                    let here = h(o);
                    let open = h(o - 1.5).min(h(o - 1.0)) < 0.35;
                    if here > 0.45 && here < 7.0 && open {
                        let thin = h(o + 1.5).min(h(o + 2.0)) < here * 0.5;
                        score[k] += if thin { 1.0 } else { 0.5 };
                        tall[k] = tall[k].max(here);
                    }
                }
            }
            (score.map(|v| (v / 4.0f64).min(1.0)), tall)
        })
        .collect();
    // Cheapest path; a step sideways costs, and so does wandering off.
    let mut cost = vec![[0.0; OFFSETS]; n];
    let mut from = vec![[0usize; OFFSETS]; n];
    let own = |i: usize, k: usize| -seen[i].0[k] + 0.012 * (place(k) - 11.0).max(0.0);
    for k in 0..OFFSETS {
        cost[0][k] = own(0, k);
    }
    for i in 1..n {
        for k in 0..OFFSETS {
            let mut best = (f64::INFINITY, k);
            for j in k.saturating_sub(4)..(k + 5).min(OFFSETS) {
                let c = cost[i - 1][j] + (j as f64 - k as f64).abs() * 0.22;
                if c < best.0 {
                    best = (c, j);
                }
            }
            cost[i][k] = best.0 + own(i, k);
            from[i][k] = best.1;
        }
    }
    let mut k = (0..OFFSETS)
        .min_by(|&a, &b| cost[n - 1][a].total_cmp(&cost[n - 1][b]))
        .unwrap();
    let mut path = vec![(0.0, 0.0); n];
    for i in (0..n).rev() {
        path[i] = (place(k), seen[i].1[k]);
        k = from[i][k];
    }
    // Even out the half-metre steps, and carry a fence's height past its gaps.
    (0..n)
        .map(|i| {
            let w = |d: i64| path[(i as i64 + d).rem_euclid(n as i64) as usize];
            let offset = (-3..=3).map(|d| w(d).0).sum::<f64>() / 7.0;
            let mut tall: Vec<f64> = (-7..=7).map(|d| w(d).1).filter(|&h| h > 0.0).collect();
            tall.sort_by(f64::total_cmp);
            (offset, tall.get(tall.len() * 2 / 3).copied().unwrap_or(0.0))
        })
        .collect()
}

/// Where the asphalt of the track ends on one side, and how much of a kerb lies
/// beyond, read from the photograph: a white line with road inside it.
fn edges(lap: &Lap, frame: &Frame, close: &Raster<Rgb>, side: f64) -> Vec<(f64, f64)> {
    const OFFSETS: usize = 58;
    let place = |k: usize| 3.6 + k as f64 * 0.125;
    let n = PARTS * STATIONS;
    let gap = lap.length / n as f64;
    let seen: Vec<([f64; OFFSETS], [f64; OFFSETS])> = (0..n)
        .into_par_iter()
        .map(|i| {
            let (mut score, mut kerb) = ([0.0; OFFSETS], [0.0f64; OFFSETS]);
            const LONG: usize = 6;
            for j in 0..LONG {
                let s = (i as f64 + j as f64 / LONG as f64) * gap;
                let (c, r) = (lap.at(s), lap.right(s));
                // Brightness and colour on a line across, every 12.5 cm from 1 m out.
                let row: Vec<(f64, f64)> = (0..100)
                    .map(|k| {
                        let o = (1.0 + k as f64 * 0.125) * side;
                        let p = close
                            .smooth(frame.lambert([c[0] + r[0] * o, c[1] + r[1] * o]))
                            .map(|v| v as f64 / 255.0);
                        let (high, low) = (p[0].max(p[1]).max(p[2]), p[0].min(p[1]).min(p[2]));
                        ((p[0] + p[1] + p[2]) / 3.0, (high - low) / (high + 0.02))
                    })
                    .collect();
                let mut road: Vec<f64> = row[..16].iter().map(|v| v.0).collect();
                road.sort_by(f64::total_cmp);
                let tar = road[8];
                for k in 0..OFFSETS {
                    let q = 21 + k;
                    let mean = |a: usize, b: usize| {
                        let m = b - a;
                        let t = row[a..b]
                            .iter()
                            .fold((0.0, 0.0), |t, v| (t.0 + v.0, t.1 + v.1));
                        (t.0 / m as f64, t.1 / m as f64)
                    };
                    let line = mean(q - 1, q + 2).0 - tar;
                    let within = mean(q - 14, q - 4);
                    let beyond = mean(q + 4, q + 12);
                    let road_like = (1.0 - (within.0 - tar).abs() * 9.0).max(0.0)
                        * (1.0 - within.1 * 2.0).max(0.0);
                    let changed = ((beyond.0 - tar).abs() * 6.0
                        + (beyond.1 - within.1).max(0.0) * 3.0)
                        .min(1.0);
                    score[k] += ((line * 5.0).clamp(0.0, 1.2) + road_like * 0.7 + changed * 0.45)
                        / LONG as f64;
                    let strip = mean(q + 2, q + 9);
                    kerb[k] += (((strip.0 - tar - 0.16) * 8.0).clamp(0.0, 1.0)) / LONG as f64;
                }
            }
            (score, kerb)
        })
        .collect();
    let mut cost = vec![[0.0; OFFSETS]; n];
    let mut from = vec![[0usize; OFFSETS]; n];
    let own = |i: usize, k: usize| -seen[i].0[k] + 0.03 * (place(k) - 6.0).abs();
    for k in 0..OFFSETS {
        cost[0][k] = own(0, k);
    }
    for i in 1..n {
        for k in 0..OFFSETS {
            let mut best = (f64::INFINITY, k);
            for j in k.saturating_sub(5)..(k + 6).min(OFFSETS) {
                let c = cost[i - 1][j] + (j as f64 - k as f64).abs() * 0.16;
                if c < best.0 {
                    best = (c, j);
                }
            }
            cost[i][k] = best.0 + own(i, k);
            from[i][k] = best.1;
        }
    }
    let mut k = (0..OFFSETS)
        .min_by(|&a, &b| cost[n - 1][a].total_cmp(&cost[n - 1][b]))
        .unwrap();
    let mut path = vec![(0.0, 0.0); n];
    for i in (0..n).rev() {
        path[i] = (place(k), seen[i].1[k]);
        k = from[i][k];
    }
    (0..n)
        .map(|i| {
            let w = |d: i64| path[(i as i64 + d).rem_euclid(n as i64) as usize];
            let offset = (-2..=2)
                .map(|d| w(d).0 * [3.0, 2.0, 1.0][d.unsigned_abs() as usize])
                .sum::<f64>()
                / 9.0;
            // A kerb runs for a while; a bright patch does not.
            let run = (-3..=3).map(|d| w(d).1).sum::<f64>() / 7.0;
            (offset, run)
        })
        .collect()
}

/// Lays the road back over what passes beneath it. The survey's terrain leaves
/// bridges out, so where the lap crosses an underpass it falls to the road
/// below. `row` runs once round the lap, in centimetres, 4 m apart: any gap
/// shorter than 45 m and deeper than half a metre is a deck, not a dip.
fn decks(row: &mut [f64]) -> usize {
    let n = row.len() as i64;
    let at = |i: i64| i.rem_euclid(n) as usize;
    let missing: Vec<bool> = (0..n)
        .map(|i| {
            (1..=9).any(|a| {
                (1..=10 - a).any(|b| {
                    let (l, r) = (row[at(i - a)], row[at(i + b)]);
                    l + (r - l) * a as f64 / (a + b) as f64 - row[at(i)] > 50.0
                })
            })
        })
        .collect();
    let mut found = 0;
    for start in 0..n {
        if !missing[at(start)] || missing[at(start - 1)] {
            continue;
        }
        found += 1;
        let mut end = start;
        while missing[at(end)] {
            end += 1;
        }
        // From sound road on both sides, at the slope it has there.
        let (a, b) = (start - 2, end + 1);
        let (from, to) = (row[at(a)], row[at(b)]);
        let long = (b - a) as f64;
        let into = (from - row[at(a - 4)]) / 4.0 * long;
        let out = (row[at(b + 4)] - to) / 4.0 * long;
        for i in a + 1..b {
            let t = (i - a) as f64 / long;
            let (t2, t3) = (t * t, t * t * t);
            row[at(i)] = from * (2.0 * t3 - 3.0 * t2 + 1.0)
                + into * (t3 - 2.0 * t2 + t)
                + to * (3.0 * t2 - 2.0 * t3)
                + out * (t3 - t2);
        }
    }
    found
}

pub fn build(
    lap: &Lap,
    frame: &Frame,
    terrain: &Raster<f32>,
    above: &Raster<f32>,
    close: &Raster<Rgb>,
    base: f64,
    pack: &mut Builder,
) {
    let n = PARTS * STATIONS;
    let gap = lap.length / n as f64;
    let mut place = Vec::with_capacity(n * 4);
    let mut heights = vec![0i16; n * ACROSS.len()];
    let mut reach = Vec::with_capacity(n * 2);
    for i in 0..n {
        let s = i as f64 * gap;
        let (c, r) = (lap.at(s), lap.right(s));
        place.extend([c[0] as f32, c[1] as f32, r[0] as f32, r[1] as f32]);
        reach.extend(lap.reach(s).map(|v| (v * 7.0).round() as u8));
    }
    heights
        .par_chunks_mut(ACROSS.len())
        .enumerate()
        .for_each(|(i, row)| {
            let s = i as f64 * gap;
            let limit = lap.reach(s);
            for (k, &o) in ACROSS.iter().enumerate() {
                let o = o.clamp(-limit[0], limit[1]);
                let (mut sum, mut weight) = (0.0, 0.0);
                for j in -3i32..=3 {
                    let t = s + j as f64 * 2.0;
                    let (c, r) = (lap.at(t), lap.right(t));
                    let w = (-(j * j) as f64 / 5.0).exp();
                    for d in [-0.6, 0.0, 0.6] {
                        sum += w * terrain
                            .smooth(frame.lambert([c[0] + r[0] * (o + d), c[1] + r[1] * (o + d)]));
                        weight += w;
                    }
                }
                row[k] = ((sum / weight - base) * 100.0).round() as i16;
            }
        });
    let mut most = 0;
    for (k, o) in ACROSS.iter().enumerate().filter(|(_, o)| o.abs() <= 14.0) {
        let wide = ACROSS.len();
        let mut row: Vec<f64> = (0..n).map(|i| heights[i * wide + k] as f64).collect();
        let found = decks(&mut row);
        if *o == 0.0 {
            most = found;
        }
        for (i, h) in row.iter().enumerate() {
            heights[i * wide + k] = h.round() as i16;
        }
    }
    println!("road: carried over {most} underpasses");
    let sides = [-1.0, 1.0].map(|side| rails(lap, frame, above, side));
    let mut offsets = Vec::with_capacity(n * 2);
    let mut fences = Vec::with_capacity(n * 2);
    for i in 0..n {
        for side in &sides {
            offsets.push((side[i].0 * 6.0).round() as u8);
            fences.push((side[i].1 * 30.0).round().min(255.0) as u8);
        }
    }
    let high = sides.iter().flatten().filter(|r| r.1 > 1.8).count();
    println!("road: {n} stations, fence seen beside {} %", high * 50 / n);
    let borders = [-1.0, 1.0].map(|side| edges(lap, frame, close, side));
    let (mut edge, mut kerb) = (Vec::with_capacity(n * 2), Vec::with_capacity(n * 2));
    for i in 0..n {
        for side in &borders {
            edge.push((side[i].0 * 20.0).round() as u8);
            kerb.push((side[i].1 * 255.0).round().clamp(0.0, 255.0) as u8);
        }
    }
    let mut widths: Vec<f64> = (0..n).map(|i| borders[0][i].0 + borders[1][i].0).collect();
    widths.sort_by(f64::total_cmp);
    let kerbs = borders.iter().flatten().filter(|b| b.1 > 0.5).count();
    println!(
        "track {:.1} to {:.1} m wide, middling {:.1}; kerb on {} %",
        widths[n / 20],
        widths[n * 19 / 20],
        widths[n / 2],
        kerbs * 50 / n
    );
    pack.steps("edge", &edge, 2).steps("kerb", &kerb, 2);
    pack.put("place", &place)
        .steps("height", &heights, 1)
        .put("reach", &reach)
        .steps("rail", &offsets, 2)
        .steps("fence", &fences, 2);
}

/// The road as photographed, unrolled: along the lap by across it.
pub fn photographs(
    lap: &Lap,
    frame: &Frame,
    close: &Raster<Rgb>,
    photo: &Raster<Rgb>,
    folder: &Path,
) -> io::Result<()> {
    let (w, h) = (4096usize, 320usize);
    let long = lap.length / PARTS as f64;
    let sizes: Vec<usize> = (0..PARTS)
        .into_par_iter()
        .map(|part| -> io::Result<usize> {
            let mut out = vec![[0u8; 3]; w * h];
            for c in 0..w {
                let s = (part as f64 + (c as f64 + 0.5) / w as f64) * long;
                let (p, r) = (lap.at(s), lap.right(s));
                for q in 0..h {
                    let o = ((q as f64 + 0.5) / h as f64 * 2.0 - 1.0) * HALF;
                    let at = frame.lambert([p[0] + r[0] * o, p[1] + r[1] * o]);
                    let mut colour = close.smooth(at);
                    if colour.iter().sum::<f32>() < 6.0 {
                        colour = photo.smooth(at);
                    }
                    out[q * w + c] = ground::grade(colour);
                }
            }
            let bytes = ground::encode(&out, w, 76.0, 4);
            fs::write(folder.join(format!("road-{part}.avif")), &bytes)?;
            Ok(bytes.len())
        })
        .collect::<io::Result<_>>()?;
    println!(
        "{PARTS} road pictures: {} KB",
        sizes.iter().sum::<usize>() / 1000
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn circle(radius: f64) -> Lap {
        let n = 400;
        // Clockwise seen from above, with z south: turning right.
        let points: Vec<P2> = (0..n)
            .map(|i| {
                let a = i as f64 / n as f64 * std::f64::consts::TAU;
                [radius * a.cos(), radius * a.sin()]
            })
            .collect();
        let step = length(sub(points[1], points[0]));
        Lap::new(
            points,
            (0..n).map(|i| i as f64 * step).collect(),
            n as f64 * step,
        )
    }

    #[test]
    fn right_points_into_a_right_hand_bend() {
        let lap = circle(100.0);
        let (c, r) = (lap.at(50.0), lap.right(50.0));
        assert!((length([c[0] + r[0] * 100.0, c[1] + r[1] * 100.0])) < 0.5);
    }

    #[test]
    fn the_strip_stops_short_of_a_tight_bends_centre() {
        let [left, right] = circle(20.0).reach(30.0);
        assert!(
            left == HALF && right < 20.0 && right > 15.0,
            "{left} {right}"
        );
    }

    #[test]
    fn a_deck_is_laid_over_an_underpass_and_a_dip_is_left() {
        let hill = |i: usize| 1500.0 - i as f64 * 6.0;
        let mut row: Vec<f64> = (0..200).map(hill).collect();
        for (i, deep) in [(0, 180.0), (1, 480.0), (2, 560.0), (3, 510.0), (4, 220.0)] {
            row[100 + i] -= deep;
        }
        assert_eq!(decks(&mut row), 1 + 1); // the row's two ends do not meet: that step counts too
        for (i, h) in row.iter().enumerate().take(140).skip(60) {
            assert!((h - hill(i)).abs() < 1.0, "{i}: {h}");
        }
        let valley = |i: usize| (i as f64 / 200.0 * std::f64::consts::TAU).cos() * 600.0;
        let mut row: Vec<f64> = (0..200).map(valley).collect();
        assert_eq!(decks(&mut row), 0);
    }

    #[test]
    fn a_place_beside_the_lap_is_located() {
        let lap = circle(200.0);
        let (c, r) = (lap.at(300.0), lap.right(300.0));
        let (s, o) = lap.locate([c[0] + r[0] * 9.0, c[1] + r[1] * 9.0]);
        assert!((s - 300.0).abs() < 1.5 && (o - 9.0).abs() < 0.1, "{s} {o}");
    }
}
