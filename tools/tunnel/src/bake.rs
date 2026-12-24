// Trace through the mean velocity, with neither prescribed ramps nor synthetic swirls.
use crate::{
    grid::{Grid, Vec3},
    lattice::Sample,
};
use flate2::{Compression, write::GzEncoder};
use std::{array, collections::HashMap, fs, io::Write};

struct Field<'a> {
    g: &'a Grid,
    avg: &'a [Sample],
}
fn speed([x, y, z, _]: Sample) -> f32 {
    (x * x + y * y + z * z).sqrt()
}

impl Field<'_> {
    fn cell(&self, [x, y, z]: Vec3) -> usize {
        let g = self.g;
        let [i, j, k] = [x - g.x0, y, z.abs()].map(|a| (a / g.h) as usize + 1);
        g.at(i, j, k)
    }
    fn clear(&self, p: Vec3) -> bool {
        let [x, y, z] = p;
        if !(-5.1..3.86).contains(&x) || !(0.009..2.22).contains(&y) || z.abs() > 2.2 {
            return false;
        }
        for d in 0..3 {
            for s in [-0.006, 0.006] {
                let mut q = p;
                q[d] += s;
                if self.g.solid[self.cell(q)] != 0 {
                    return false;
                }
            }
        }
        true
    }
    fn sample(&self, [x, y, z]: Vec3) -> Sample {
        let g = self.g;
        let loc = [x - g.x0, y, z.abs()].map(|v| v / g.h + 0.5);
        let [i, j, k] = loc.map(|v| v.floor() as usize);
        let [a, b, c] = loc.map(f32::fract);
        let mut out = [0.; 4];
        for dz in 0..=1 {
            for dy in 0..=1 {
                for dx in 0..=1 {
                    let index = g.at(i + dx, (j + dy).max(1), (k + dz).max(1));
                    if g.solid[index] != 0 {
                        continue;
                    }
                    let weight = [1. - a, a][dx] * [1. - b, b][dy] * [1. - c, c][dz];
                    let mut m = self.avg[index];
                    if k + dz == 0 {
                        m[2] *= -1.;
                    }
                    if j + dy == 0 {
                        m[0] = -2. - m[0];
                        m[1] *= -1.;
                        m[2] *= -1.;
                    }
                    for axis in 0..4 {
                        out[axis] += weight * m[axis];
                    }
                }
            }
        }
        if z == 0. {
            out[2] = 0.;
        } else if z < 0. {
            out[2] *= -1.;
        }
        out
    }
    fn trace(&self, mut p: Vec3, direction: f32) -> Vec<Sample> {
        let mut path: Vec<Sample> = Vec::new();
        let advance = |p: Vec3, v: Sample, step: f32| -> Vec3 {
            let d = step * direction / speed(v).max(0.025);
            array::from_fn(|i| p[i] + v[i] * d)
        };
        for i in 0..1600 {
            if !self.clear(p) || p[2] < 0. {
                break;
            }
            let v = self.sample(p);
            let s = speed(v);
            if !(0.06..2.55).contains(&s) {
                break;
            }
            if i % 8 == 0 {
                let q = p.map(|a| (1000. * a).round() / 1000.);
                if let Some(prev) = path.last() {
                    if (1..=12)
                        .any(|j| !self.clear(array::from_fn(|k| prev[k] + (q[k] - prev[k]) * j as f32 / 12.)))
                    {
                        break;
                    }
                }
                path.push([q[0], q[1], q[2], s]);
            }
            let mid = advance(p, v, 0.004);
            if !self.clear(mid) {
                break;
            }
            p = advance(p, self.sample(mid), 0.008);
        }
        path
    }

    fn paths(&self) -> Vec<(u8, Vec<Sample>)> {
        let mut lines = Vec::new();
        let mut seed = |kind, p: Vec3| {
            let mut back = self.trace(p, -1.);
            back.reverse();
            back.pop();
            back.extend(self.trace(p, 1.));
            if back.len() >= 12 {
                lines.push((kind, back));
            }
        };
        // Upstream rake. Lower jets find the nose and cooling mouths.
        for z in [0., 0.16, 0.32, 0.48, 0.65, 0.82] {
            for y in [0.32, 0.48, 0.65, 0.85, 1.09, 1.32] {
                seed(0, [3.8, y, z]);
            }
        }
        for z in [0.12, 0.36, 0.6, 0.83] {
            for y in [0.115, 0.205] {
                seed(5, [3.8, y, z]);
            }
        }
        for z in [0.91, 1.07, 1.24] {
            for y in [0.15, 0.39, 0.63, 0.88] {
                seed(1, [3.8, y, z]);
            }
        }
        for z in [0., 0.13, 0.26, 0.39, 0.52, 0.65] {
            seed(2, [0., 0.018, z]);
        }
        let g = self.g;
        for dy in [0.14, 0.3, 0.48] {
            for offset in [0.26, 0.36] {
                seed(6, [g.axles[0] - g.radius, dy, g.wheel_z + offset]);
            }
        }
        // Locate the actual trailing edge and span in the rasterised mesh.
        let mut edge = [0.; 3];
        for (i, &tag) in g.solid.iter().enumerate() {
            let [x, y, z] = g.pos(i);
            if tag == 3 && z > 0.55 && z < 0.74 && x < edge[0] && y > 0.7 {
                edge = [x, y, z];
            }
        }
        if edge[0] < 0. {
            let span =
                g.solid.iter().enumerate().filter(|(_, s)| **s == 3).map(|(i, _)| g.pos(i)[2]).fold(0., f32::max);
            for z in [0.16, 0.31, 0.56, 0.75] {
                seed(3, [edge[0], edge[1] + 0.095, z]);
            }
            for dz in [-0.07, 0., 0.07] {
                for dy in [-0.075, 0.015, 0.105] {
                    seed(4, [edge[0] - 0.2, edge[1] + dy, span + dz]);
                }
            }
        }
        lines
    }
    fn pressure(&self) -> Vec<u8> {
        // Area average near each texel. Extend just inside the skin so
        // trilinear filtering doesn't mix in a fictitious interior pressure.
        let mut out = Vec::new();
        let g = self.g;
        for z in 0..25 {
            for y in 0..32 {
                for x in 0..110 {
                    let p = [(x as f32 - 54.5) * 0.05, (y as f32 + 0.5) * 0.05, (z as f32 + 0.5) * 0.05];
                    let i = self.cell(p);
                    let mut sum = 0.;
                    let mut count = 0.;
                    for r in [1isize, 3] {
                        for dz in -r..=r {
                            for dy in -r..=r {
                                for dx in -r..=r {
                                    let j = i.wrapping_add_signed(dx + g.nx as isize * (dy + dz * g.ny as isize));
                                    if j >= g.solid.len()
                                        || g.solid[j] != 0
                                        || j / g.nx % g.ny == 0
                                        || j / (g.nx * g.ny) == 0
                                    {
                                        continue;
                                    }
                                    let q = g.pos(j);
                                    let d = (0..3).map(|a| (q[a] - p[a]).powi(2)).sum::<f32>();
                                    if d > 0.009 {
                                        continue;
                                    }
                                    let weight = 1. / (0.0003 + d);
                                    sum += weight * self.avg[j][3];
                                    count += weight;
                                }
                            }
                        }
                        if count > 0. {
                            break;
                        }
                    }
                    out.push((128. + (sum / count.max(1.)) * 80.).round() as u8);
                }
            }
        }
        out
    }
}
/// Where the segment from `a` to `b` passes through a triangle, if it does (Möller and Trumbore).
fn pierces(a: Vec3, b: Vec3, t: &[Vec3; 3]) -> bool {
    let sub = |p: Vec3, q: Vec3| -> Vec3 { array::from_fn(|i| p[i] - q[i]) };
    let dot = |p: Vec3, q: Vec3| p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
    let cross =
        |p: Vec3, q: Vec3| [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
    let (way, e1, e2) = (sub(b, a), sub(t[1], t[0]), sub(t[2], t[0]));
    let n = cross(way, e2);
    let det = dot(e1, n);
    if det.abs() < 1e-12 {
        return false;
    }
    let from = sub(a, t[0]);
    let u = dot(from, n) / det;
    let m = cross(from, e1);
    let v = dot(way, m) / det;
    let along = dot(e2, m) / det;
    let slack = 1e-4;
    u >= -slack && v >= -slack && u + v <= 1. + slack && (-slack..=1. + slack).contains(&along)
}

/// Aerials, wipers and the like are thinner than a cell, so the grid lets smoke
/// through them. Cut a line where it, or its mirror image, meets the mesh, and
/// keep the longer part.
fn cut(lines: &mut Vec<(u8, Vec<Sample>)>, mesh: &str) {
    let bytes = fs::read(mesh).unwrap();
    let v: Vec<_> = bytes.chunks_exact(4).map(|a| f32::from_le_bytes(a.try_into().unwrap())).collect();
    let size = 0.1;
    let span = |values: [f32; 3]| {
        let low = values.iter().copied().fold(f32::MAX, f32::min);
        let high = values.iter().copied().fold(f32::MIN, f32::max);
        (low / size).floor() as i32..=(high / size).floor() as i32
    };
    let mut near: HashMap<[i32; 3], Vec<(usize, usize, f32)>> = HashMap::new();
    for (l, (_, line)) in lines.iter().enumerate() {
        for k in 1..line.len() {
            for side in [1., -1.] {
                let (a, b) = (line[k - 1], line[k]);
                for x in span([a[0], b[0], b[0]]) {
                    for y in span([a[1], b[1], b[1]]) {
                        for z in span([side * a[2], side * b[2], side * b[2]]) {
                            near.entry([x, y, z]).or_default().push((l, k, side));
                        }
                    }
                }
            }
        }
    }
    let mut hits = vec![Vec::new(); lines.len()];
    for t in v[5..].chunks_exact(10) {
        let p: [Vec3; 3] = array::from_fn(|j| [t[1 + 3 * j], t[2 + 3 * j], t[3 + 3 * j]]);
        for x in span([p[0][0], p[1][0], p[2][0]]) {
            for y in span([p[0][1], p[1][1], p[2][1]]) {
                for z in span([p[0][2], p[1][2], p[2][2]]) {
                    for &(l, k, side) in near.get(&[x, y, z]).into_iter().flatten() {
                        let at = |s: Sample| [s[0], s[1], side * s[2]];
                        if pierces(at(lines[l].1[k - 1]), at(lines[l].1[k]), &p) {
                            hits[l].push(k);
                        }
                    }
                }
            }
        }
    }
    for ((_, line), mut stops) in lines.iter_mut().zip(hits) {
        stops.extend([0, line.len()]);
        stops.sort_unstable();
        // The pieces between two cuts; a segment that meets the mesh is dropped.
        let longest = stops.windows(2).map(|w| (w[0], w[1])).max_by_key(|(a, b)| b - a).unwrap();
        *line = line[longest.0..longest.1].to_vec();
    }
    lines.retain(|(_, line)| line.len() >= 12);
}

/// A mean field as the solver stored it.
pub fn field(g: &Grid, input: &str) -> Vec<Sample> {
    let raw = fs::read(input).unwrap();
    assert_eq!(raw.len(), 16 * g.solid.len());
    raw.chunks_exact(16)
        .map(|a| array::from_fn(|i| f32::from_le_bytes(a[i * 4..i * 4 + 4].try_into().unwrap())))
        .collect()
}

pub fn save(g: &Grid, mesh: &str, input: &str, path: &str) {
    let avg = field(g, input);
    let field = Field { g, avg: &avg };
    let mut paths = field.paths();
    cut(&mut paths, mesh);
    let mut out = b"AER1".to_vec();
    out.extend((paths.len() as u16).to_le_bytes());
    let mut counts = [0; 7];
    for (kind, line) in paths {
        counts[kind as usize] += 1;
        out.push(kind);
        out.extend((line.len() as u16).to_le_bytes());
        for p in line {
            for v in &p[..3] {
                out.extend(((v * 1000.).round() as i16).to_le_bytes());
            }
            out.push((p[3] * 100.).round() as u8);
        }
    }
    out.extend(field.pressure());
    let mut encoder = GzEncoder::new(Vec::new(), Compression::best());
    encoder.write_all(&out).unwrap();
    let bytes = encoder.finish().unwrap();
    println!("paths={counts:?} {} bytes", bytes.len());
    assert!(counts.iter().all(|n| *n > 0) && bytes.len() < 150000);
    fs::write(path, bytes).unwrap();
}
