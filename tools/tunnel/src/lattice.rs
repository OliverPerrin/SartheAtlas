// Incompressible D3Q19. Store f_i - w_i, so a resting fluid is exactly zero.
// Direction pairs are adjacent. X runs along the car, +X is the nose.
use crate::grid::{Grid, Vec3};
use rayon::prelude::*;
use std::array;
const C: [[i32; 3]; 19] = [
    [0, 0, 0],
    [1, 0, 0],
    [-1, 0, 0],
    [0, 1, 0],
    [0, -1, 0],
    [0, 0, 1],
    [0, 0, -1],
    [1, 1, 0],
    [-1, -1, 0],
    [1, -1, 0],
    [-1, 1, 0],
    [1, 0, 1],
    [-1, 0, -1],
    [1, 0, -1],
    [-1, 0, 1],
    [0, 1, 1],
    [0, -1, -1],
    [0, 1, -1],
    [0, -1, 1],
];
fn w(d: usize) -> f32 {
    match d {
        0 => 1. / 3.,
        1..=6 => 1. / 18.,
        _ => 1. / 36.,
    }
}
fn dot(c: [i32; 3], u: Vec3) -> f32 {
    c[0] as f32 * u[0] + c[1] as f32 * u[1] + c[2] as f32 * u[2]
}
type Pop = [f32; 19];
pub type Sample = [f32; 4];

#[inline(always)]
fn moments(f: Pop) -> Sample {
    let [a, b, c, d, e, f1, g, h, i] = array::from_fn(|j| f[2 * j + 1] - f[2 * j + 2]);
    [a + d + e + f1 + g, b + d - e + h + i, c + f1 - g + h - i, f.iter().sum()]
}

#[inline(always)]
fn collide(f: Pop, tau: f32, cs: f32) -> Pop {
    let [u, v, t, rho] = moments(f);
    let [a, b, c, d, e, k, l, m, n] = array::from_fn(|j| f[2 * j + 1] + f[2 * j + 2]);
    let xx = a + d + e + k + l - rho / 3. - u * u;
    let yy = b + d + e + m + n - rho / 3. - v * v;
    let zz = c + k + l + m + n - rho / 3. - t * t;
    let xy = d - e - u * v;
    let xz = k - l - u * t;
    let yz = m - n - v * t;
    let norm = (xx * xx + yy * yy + zz * zz + 2. * (xy * xy + xz * xz + yz * yz)).sqrt();
    let keep = 1. - 2. / (tau + (tau * tau + 18. * 2f32.sqrt() * cs * cs * norm).sqrt());
    // Project the non-equilibrium part back onto the second Hermite modes.
    let base = rho - 1.5 * (u * u + v * v + t * t + keep * (xx + yy + zz));
    let stress = [
        0.,
        xx,
        yy,
        zz,
        xx + yy + 2. * xy,
        xx + yy - 2. * xy,
        xx + zz + 2. * xz,
        xx + zz - 2. * xz,
        yy + zz + 2. * yz,
        yy + zz - 2. * yz,
    ];
    let mut next = [0.; 19];
    next[0] = base / 3.;
    for j in 1..=9 {
        let s = dot(C[2 * j - 1], [u, v, t]);
        let even = base + 4.5 * (s * s + keep * stress[j]);
        next[2 * j - 1] = w(2 * j) * (even + 3. * s);
        next[2 * j] = w(2 * j) * (even - 3. * s);
    }
    next
}

struct Link {
    dst: usize,
    src: usize,
    delta: f32,
}

pub struct Lattice<'a> {
    g: &'a Grid,
    links: Vec<Link>,
    read: Vec<f32>,
    write: Vec<f32>,
    shifts: [isize; 19],
    eq: Pop,
    tau: f32,
    cs: f32,
}
impl<'a> Lattice<'a> {
    pub fn new(g: &'a Grid, speed: f32, tau: f32, cs: f32) -> Self {
        let n = g.solid.len();
        let nx = g.nx;
        let plane = nx * g.ny;
        let offsets = C.map(|[x, y, z]| x as isize + y as isize * nx as isize + z as isize * plane as isize);
        let shifts = array::from_fn(|d| d as isize * n as isize - offsets[d]);
        let eq: Pop = array::from_fn(|d| {
            let s = -speed * C[d][0] as f32;
            w(d) * (3. * s + 4.5 * s * s - 1.5 * speed * speed)
        });
        let mut read = vec![0.; n * 19];
        let mut links = Vec::new();
        for (d, a) in read.chunks_mut(n).enumerate() {
            a.fill(eq[d]);
        }
        for z in 1..g.nz - 1 {
            for y in 1..g.ny - 1 {
                for x in 1..nx - 1 {
                    let i = g.at(x, y, z);
                    if g.solid[i] != 0 {
                        continue;
                    }
                    let begin = links.len();
                    for d in 1..19 {
                        let j = i.wrapping_add_signed(-offsets[d]);
                        // A diagonal across a symmetry plane may hit the mirrored solid.
                        let mirror = if j / plane == 0 { j + plane } else { j };
                        let kind = g.solid[if g.sphere && mirror / nx % g.ny == 0 { mirror + nx } else { mirror }];
                        let floor = j / nx % g.ny == 0;
                        let slip_y = j / nx % g.ny == g.ny - 1 || (floor && g.sphere);
                        let slip_z = j / plane == 0 || j / plane == g.nz - 1;
                        if kind == 0 && !floor && !slip_y && !slip_z {
                            continue;
                        }
                        let [cx, cy, cz] = C[d];
                        let dst = j + d * n;
                        if kind == 0 && !(floor && !g.sphere) {
                            // Specular reflection: keep both tangential components.
                            let dir = [cx, if slip_y { -cy } else { cy }, if slip_z { -cz } else { cz }];
                            let r = C.iter().position(|c| *c == dir).unwrap();
                            let k = j
                                .wrapping_add_signed(if slip_y { cy as isize * nx as isize } else { 0 })
                                .wrapping_add_signed(if slip_z { cz as isize * plane as isize } else { 0 });
                            links.push(Link { dst, src: k + n * r, delta: 0. });
                        } else {
                            let wall = if floor {
                                [-speed, 0., 0.]
                            } else if kind == 4 {
                                let [x, y, _] = g.pos(j);
                                let axle = g.axles[usize::from(x < 0.)];
                                [speed * (y - g.radius) / g.radius, -speed * (x - axle) / g.radius, 0.]
                            } else {
                                [0.; 3]
                            };
                            let opposite = if d % 2 == 0 { d - 1 } else { d + 1 };
                            links.push(Link { dst, src: i + opposite * n, delta: 6. * w(d) * dot(C[d], wall) });
                        }
                    }
                    // A staircase moving wall must not pump fluid into a
                    // closed pocket. Remove the normal flux of the wall
                    // correction, keeping the shear between returning links.
                    let moving = &mut links[begin..];
                    let excess: f32 = moving.iter().map(|l| l.delta).sum();
                    if excess.abs() > 1e-8 {
                        let weight: f32 = moving.iter().filter(|l| l.src % n == i).map(|l| w(l.dst / n)).sum();
                        for l in moving.iter_mut().filter(|l| l.src % n == i) {
                            l.delta -= excess * w(l.dst / n) / weight;
                        }
                    }
                }
            }
        }
        Self { g, read, write: vec![0.; n * 19], links, shifts, eq, tau, cs }
    }
    fn boundaries(&mut self) {
        let g = self.g;
        let n = g.solid.len();
        for l in &self.links {
            self.read[l.dst] = self.read[l.src] + l.delta;
        }
        for z in 0..g.nz {
            for y in 0..g.ny {
                let i = g.at(0, y, z);
                // At an edge the adjacent halo has only some populations.
                // Extrapolate from a complete fluid node instead.
                let inner = g.at(1, y.clamp(1, g.ny - 2), z.clamp(1, g.nz - 2));
                let r: f32 = (0..19).map(|d| self.read[inner + d * n]).sum();
                for d in 0..19 {
                    // Zero x-gradient with weak relaxation to ambient pressure.
                    self.read[i + d * n] = self.read[inner + d * n] - w(d) * 0.35 * r;
                    self.read[i + g.nx - 1 + d * n] = self.eq[d];
                }
            }
        }
    }
    pub fn step(&mut self) {
        self.boundaries();
        let g = self.g;
        let n = g.solid.len();
        let width = g.nx;
        let input = &self.read;
        let mut rows: Vec<_> = self.write.chunks_mut(n).collect();
        // Split all populations at the same row so the inner loop is contiguous.
        let pieces = 16;
        let mut batches = Vec::new();
        let plane = width * g.ny;
        let mut start = plane;
        for row in &mut rows {
            *row = std::mem::take(row).split_at_mut(plane).1;
        }
        for group in 1..=pieces {
            let end = (1 + (g.nz - 2) * group / pieces) * plane;
            let out: [&mut [f32]; 19] = array::from_fn(|d| {
                let (a, b) = std::mem::take(&mut rows[d]).split_at_mut(end - start);
                rows[d] = b;
                a
            });
            batches.push((start, out));
            start = end;
        }
        let shifts = self.shifts;
        let tau = self.tau;
        let cs = self.cs;
        batches.into_par_iter().for_each(|(start, out)| {
            let len = out[0].len();
            let src = shifts.map(|off| &input[start.wrapping_add_signed(off)..][..len]);
            for line in (0..len).step_by(width) {
                let y = (line / width) % g.ny;
                if y == 0 || y == g.ny - 1 {
                    continue;
                }
                for x in 1..width - 1 {
                    let i = line + x;
                    if g.solid[start + i] != 0 {
                        continue;
                    }
                    let f = array::from_fn(|d| src[d][i]);
                    let post = collide(f, tau, cs);
                    for d in 0..19 {
                        out[d][i] = post[d];
                    }
                }
            }
        });
        std::mem::swap(&mut self.read, &mut self.write);
    }
    pub fn accumulate(&self, avg: &mut [Sample], weight: f32) {
        let n = avg.len();
        avg.par_iter_mut().enumerate().for_each(|(i, a)| {
            if self.g.solid[i] != 0 {
                return;
            }
            let m = moments(array::from_fn(|d| self.read[i + d * n]));
            for j in 0..4 {
                a[j] += weight * m[j];
            }
        });
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn collision_conserves_mass_and_momentum() {
        let f = array::from_fn(|i| 0.001 * (i as f32 - 9.));
        let m = moments(f);
        let a = moments(collide(f, 0.52, 0.16));
        for i in 0..4 {
            assert!((m[i] - a[i]).abs() < 1e-6);
        }
    }

    #[test]
    fn empty_tunnel_preserves_the_free_stream() {
        let mut g = Grid::sphere(4);
        g.sphere = false;
        g.solid.fill(0);
        let mut flow = Lattice::new(&g, 0.065, 0.528, 0.19);
        for _ in 0..16 {
            flow.step();
        }
        let mut avg = vec![[0.; 4]; g.solid.len()];
        flow.accumulate(&mut avg, 1.);
        for z in 1..g.nz - 1 {
            for y in 1..g.ny - 1 {
                for x in 1..g.nx - 1 {
                    let [u, v, w, p] = avg[g.at(x, y, z)];
                    assert!((u + 0.065).abs() + v.abs() + w.abs() + p.abs() < 1e-5, "{x} {y} {z} {u} {v} {w} {p}");
                }
            }
        }
    }
    #[test]
    fn wheel_shear_does_not_inject_mass() {
        let mut g = Grid::sphere(4);
        g.sphere = false;
        g.solid.fill(0);
        g.radius = 0.5;
        let hub = g.at(33, 2, 2);
        g.solid[hub] = 4;
        let flow = Lattice::new(&g, 0.065, 0.528, 0.19);
        let mut mass = vec![0.; g.solid.len()];
        let mut moving = false;
        for l in flow.links {
            let i = l.src % mass.len();
            if i / g.nx % g.ny > 1 && l.delta.abs() > 0. {
                moving = true;
            }
            mass[i] += l.delta;
        }
        assert!(moving);
        assert!(mass.iter().all(|a| a.abs() < 1e-7));
    }
}
