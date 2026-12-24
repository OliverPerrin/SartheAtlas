//! Air on a grid: moves itself and the water in it, and stays as dense as it was.
//!
//! Lengths are metres: x along the lap, y to the right of the road's middle, z up.
//! Speeds sit on the faces between cells, water in their middles.
use rayon::prelude::*;
use rustdct::{DctPlanner, TransformType2And3};
use std::sync::Arc;

pub struct Air {
    pub n: [usize; 3],
    pub h: f32,
    /// The corner of the first cell.
    pub at: [f32; 3],
    /// Speeds along x, y and z, then water.
    pub f: [Vec<f32>; 4],
    drift: [Vec<f32>; 3],
    spare: [Vec<f32>; 2],
    solve: Vec<f32>,
    plans: [Arc<dyn TransformType2And3<f32>>; 3],
}

/// Where the values of each field sit in a cell.
pub const SEAT: [[f32; 3]; 4] = [[0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0], [0.5, 0.5, 0.5]];

/// A pointer that threads may share: each writes its own cells only.
#[derive(Clone, Copy)]
struct Shared(*mut f32);
unsafe impl Send for Shared {}
unsafe impl Sync for Shared {}
impl Shared {
    #[inline(always)]
    fn get(self) -> *mut f32 {
        self.0
    }
}

/// Between eight neighbours, and the least and most of them.
#[inline(always)]
fn sample(f: &[f32], d: [usize; 3], top: [f32; 3], p: [f32; 3]) -> (f32, f32, f32) {
    let x = p[0].clamp(0.0, top[0]);
    let y = p[1].clamp(0.0, top[1]);
    let z = p[2].clamp(0.0, top[2]);
    let (i, j, k) = (x as usize, y as usize, z as usize);
    let (a, b, c) = (x - i as f32, y - j as f32, z - k as f32);
    let at = i + d[0] * (j + d[1] * k);
    let (up, over) = (d[0], d[0] * d[1]);
    debug_assert!(at + 1 + up + over < f.len());
    // Safe: `top` keeps i, j and k one below the last value in each direction.
    let g = |o: usize| unsafe { *f.get_unchecked(at + o) };
    let v = [g(0), g(1), g(up), g(up + 1), g(over), g(over + 1), g(over + up), g(over + up + 1)];
    let line = |p: f32, q: f32, t: f32| p + (q - p) * t;
    let low = line(line(v[0], v[1], a), line(v[2], v[3], a), b);
    let high = line(line(v[4], v[5], a), line(v[6], v[7], a), b);
    let (mut least, mut most) = (v[0], v[0]);
    for q in &v[1..] {
        least = least.min(*q);
        most = most.max(*q);
    }
    (line(low, high, c), least, most)
}

impl Air {
    pub fn new(n: [usize; 3], h: f32, at: [f32; 3]) -> Self {
        let size = (n[0] + 1) * (n[1] + 1) * (n[2] + 1);
        let zero = || vec![0.0f32; size];
        let mut p = DctPlanner::new();
        Air {
            n,
            h,
            at,
            f: [zero(), zero(), zero(), zero()],
            drift: [zero(), zero(), zero()],
            spare: [zero(), zero()],
            solve: vec![0.0; n[0] * n[1] * n[2]],
            plans: [p.plan_dct2(n[0]), p.plan_dct2(n[1]), p.plan_dct2(n[2])],
        }
    }

    pub fn dims(&self) -> [usize; 3] {
        [self.n[0] + 1, self.n[1] + 1, self.n[2] + 1]
    }

    /// How many values a field has in each direction: one more than cells across its own faces.
    fn count(&self, field: usize) -> [usize; 3] {
        std::array::from_fn(|a| self.n[a] + (a == field) as usize)
    }

    fn top(&self, field: usize) -> [f32; 3] {
        self.count(field).map(|n| n as f32 - 1.001)
    }

    /// A field's value at a place in metres.
    pub fn read(&self, field: usize, p: [f32; 3]) -> f32 {
        self.value(&self.f[field], field, p)
    }

    /// The same for any values that sit as `field` does.
    pub fn value(&self, f: &[f32], field: usize, p: [f32; 3]) -> f32 {
        let q = std::array::from_fn(|a| (p[a] - self.at[a]) / self.h - SEAT[field][a]);
        sample(f, self.dims(), self.top(field), q).0
    }

    /// Carries every field along for `dt` seconds. `wind` blows over it all.
    pub fn carry(&mut self, dt: f32, wind: [f32; 2]) {
        let (n, d, k) = (self.n, self.dims(), dt / self.h);
        let plane = d[0] * d[1];
        let tops = [self.top(0), self.top(1), self.top(2)];
        // How far, in cells, the air in each cell has come.
        {
            let [u, v, w, _] = &self.f;
            let [a, b, c] = &mut self.drift;
            a.par_chunks_mut(plane).zip(b.par_chunks_mut(plane)).zip(c.par_chunks_mut(plane)).enumerate().take(n[2]).for_each(|(z, ((a, b), c))| {
                for y in 0..n[1] {
                    for x in 0..n[0] {
                        let i = x + d[0] * y;
                        let g = i + plane * z;
                        let here = [(u[g] + u[g + 1]) * 0.5 + wind[0], (v[g] + v[g + d[0]]) * 0.5 + wind[1], (w[g] + w[g + plane]) * 0.5];
                        let half = [x as f32 + 0.5 - here[0] * k * 0.5, y as f32 + 0.5 - here[1] * k * 0.5, z as f32 + 0.5 - here[2] * k * 0.5];
                        let go = |f: &[f32], q: usize| sample(f, d, tops[q], [half[0] - SEAT[q][0], half[1] - SEAT[q][1], half[2] - SEAT[q][2]]).0;
                        a[i] = (go(u, 0) + wind[0]) * k;
                        b[i] = (go(v, 1) + wind[1]) * k;
                        c[i] = go(w, 2) * k;
                    }
                }
            });
        }
        for field in 0..4 {
            let count = self.count(field);
            let top = self.top(field);
            let step = [1, d[0], plane];
            let [first, last] = &mut self.spare;
            let drift = &self.drift;
            // Faces take the mean of the cells on either side.
            let moved = |x: usize, y: usize, z: usize| -> [f32; 3] {
                let c = [x, y, z];
                let i = c[0].min(n[0] - 1) + d[0] * c[1].min(n[1] - 1) + plane * c[2].min(n[2] - 1);
                if field < 3 && c[field] > 0 && c[field] < n[field] {
                    let j = i - step[field];
                    std::array::from_fn(|q| (drift[q][i] + drift[q][j]) * 0.5)
                } else {
                    std::array::from_fn(|q| drift[q][i])
                }
            };
            let old = &self.f[field];
            first.par_chunks_mut(plane).enumerate().take(count[2]).for_each(|(z, out)| {
                for y in 0..count[1] {
                    for x in 0..count[0] {
                        let m = moved(x, y, z);
                        out[x + d[0] * y] = sample(old, d, top, [x as f32 - m[0], y as f32 - m[1], z as f32 - m[2]]).0;
                    }
                }
            });
            // There and back again: what a round trip changes is what the trip blurred.
            let once = &*first;
            last.par_chunks_mut(plane).enumerate().take(count[2]).for_each(|(z, out)| {
                for y in 0..count[1] {
                    for x in 0..count[0] {
                        let m = moved(x, y, z);
                        let i = x + d[0] * y;
                        let back = sample(once, d, top, [x as f32 + m[0], y as f32 + m[1], z as f32 + m[2]]).0;
                        let (_, least, most) = sample(old, d, top, [x as f32 - m[0], y as f32 - m[1], z as f32 - m[2]]);
                        out[i] = (once[i + plane * z] + 0.5 * (old[i + plane * z] - back)).clamp(least, most);
                    }
                }
            });
            std::mem::swap(&mut self.f[field], &mut self.spare[1]);
        }
    }

    /// Small eddies the grid would lose get a push back.
    pub fn curl(&mut self, dt: f32, amount: f32) {
        let (n, d) = (self.n, self.dims());
        let plane = d[0] * d[1];
        let k = 1.0 / self.h;
        let [u, v, w, _] = &self.f;
        let [a, b, c] = &mut self.drift;
        a.par_chunks_mut(plane).zip(b.par_chunks_mut(plane)).zip(c.par_chunks_mut(plane)).enumerate().take(n[2]).for_each(|(z, ((a, b), c))| {
            a.fill(0.0);
            b.fill(0.0);
            c.fill(0.0);
            if z == 0 || z + 1 >= n[2] {
                return;
            }
            for y in 1..n[1] - 1 {
                for x in 1..n[0] - 1 {
                    let i = x + d[0] * y;
                    let g = i + plane * z;
                    let mid = |f: &[f32], s: usize, t: usize| (f[g + t] + f[g + t + s] - f[g - t] - f[g - t + s]) * 0.25 * k;
                    a[i] = mid(w, plane, d[0]) - mid(v, d[0], plane);
                    b[i] = mid(u, 1, plane) - mid(w, plane, 1);
                    c[i] = mid(v, d[0], 1) - mid(u, 1, d[0]);
                }
            }
        });
        let size = &mut self.spare[0];
        let [a, b, c] = &self.drift;
        size.par_iter_mut().enumerate().for_each(|(i, s)| *s = (a[i] * a[i] + b[i] * b[i] + c[i] * c[i]).sqrt());
        let size = &self.spare[0];
        let [u, v, w, _] = &mut self.f;
        let push = amount * dt * self.h;
        u.par_chunks_mut(plane).zip(v.par_chunks_mut(plane)).zip(w.par_chunks_mut(plane)).enumerate().take(n[2] - 1).skip(1).for_each(|(z, ((u, v), w))| {
            for y in 1..n[1] - 1 {
                for x in 1..n[0] - 1 {
                    let i = x + d[0] * y;
                    let g = i + plane * z;
                    if size[g] < 1.0 {
                        continue;
                    }
                    let e = [size[g + 1] - size[g - 1], size[g + d[0]] - size[g - d[0]], size[g + plane] - size[g - plane]];
                    let long = (e[0] * e[0] + e[1] * e[1] + e[2] * e[2]).sqrt() + 1e-3;
                    let e = e.map(|q| q / long * push);
                    u[i] += e[1] * c[g] - e[2] * b[g];
                    v[i] += e[2] * a[g] - e[0] * c[g];
                    w[i] += e[0] * b[g] - e[1] * a[g];
                }
            }
        });
    }

    /// Takes out whatever would squeeze the air. The outermost faces keep the speeds they have.
    pub fn settle(&mut self) {
        let (n, d) = (self.n, self.dims());
        let plane = d[0] * d[1];
        {
            let [u, v, w, _] = &self.f;
            self.solve.par_chunks_mut(n[0]).enumerate().for_each(|(row, out)| {
                let (y, z) = (row % n[1], row / n[1]);
                let g = d[0] * y + plane * z;
                for (x, o) in out.iter_mut().enumerate() {
                    let i = g + x;
                    *o = u[i + 1] - u[i] + v[i + d[0]] - v[i] + w[i + plane] - w[i];
                }
            });
        }
        for axis in 0..3 {
            self.waves(axis, true);
        }
        let turn: [Vec<f32>; 3] = std::array::from_fn(|a| (0..n[a]).map(|i| 2.0 * (std::f32::consts::PI * i as f32 / n[a] as f32).cos() - 2.0).collect());
        let scale = 8.0 / (n[0] * n[1] * n[2]) as f32;
        self.solve.par_chunks_mut(n[0]).enumerate().for_each(|(row, out)| {
            let side = turn[1][row % n[1]] + turn[2][row / n[1]];
            for (x, o) in out.iter_mut().enumerate() {
                let k = turn[0][x] + side;
                *o = if k > -1e-9 { 0.0 } else { *o / k * scale };
            }
        });
        for axis in 0..3 {
            self.waves(axis, false);
        }
        let p = &self.solve;
        let [u, v, w, _] = &mut self.f;
        u.par_chunks_mut(plane).zip(v.par_chunks_mut(plane)).zip(w.par_chunks_mut(plane)).enumerate().take(n[2]).for_each(|(z, ((u, v), w))| {
            for y in 0..n[1] {
                for x in 0..n[0] {
                    let i = x + d[0] * y;
                    let g = x + n[0] * (y + n[1] * z);
                    if x > 0 {
                        u[i] -= p[g] - p[g - 1];
                    }
                    if y > 0 {
                        v[i] -= p[g] - p[g - n[0]];
                    }
                    if z > 0 {
                        w[i] -= p[g] - p[g - n[0] * n[1]];
                    }
                }
            }
        });
    }

    /// Turns the lines along one axis into cosine waves, or back.
    fn waves(&mut self, axis: usize, there: bool) {
        const SIDE: usize = 16;
        let n = self.n;
        let plan = &self.plans[axis];
        let turn = |line: &mut [f32], scratch: &mut [f32]| {
            if there { plan.process_dct2_with_scratch(line, scratch) } else { plan.process_dct3_with_scratch(line, scratch) }
        };
        let room = plan.get_scratch_len();
        if axis == 0 {
            self.solve.par_chunks_mut(n[0] * 8).for_each_init(|| vec![0.0; room], |scratch, lines| lines.chunks_mut(n[0]).for_each(|line| turn(line, scratch)));
            return;
        }
        let long = n[axis];
        let (step, others, jump) = if axis == 1 { (n[0], n[2], n[0] * n[1]) } else { (n[0] * n[1], n[1], n[0]) };
        let all = Shared(self.solve.as_mut_ptr());
        let jobs: Vec<(usize, usize)> = (0..others).flat_map(|o| (0..n[0]).step_by(SIDE).map(move |x| (o, x))).collect();
        jobs.par_iter().for_each_init(
            || (vec![0.0f32; long * SIDE], vec![0.0f32; room]),
            |(lines, scratch), &(o, x0)| {
                let wide = SIDE.min(n[0] - x0);
                let base = o * jump + x0;
                // Safe: every job has columns of its own.
                let p = all.get();
                for k in 0..long {
                    for x in 0..wide {
                        lines[x * long + k] = unsafe { *p.add(base + k * step + x) };
                    }
                }
                for line in lines.chunks_mut(long).take(wide) {
                    turn(line, scratch);
                }
                for k in 0..long {
                    for x in 0..wide {
                        unsafe { *p.add(base + k * step + x) = lines[x * long + k] };
                    }
                }
            },
        );
    }

    /// Eddies smaller than a cell spread the water: `much` square metres a second.
    pub fn spread(&mut self, dt: f32, much: f32) {
        let (n, d) = (self.n, self.dims());
        let plane = d[0] * d[1];
        let k = much * dt / (self.h * self.h);
        // More than a sixth at once and it would ring.
        let times = (k / 0.16).ceil().max(1.0);
        let k = k / times;
        for _ in 0..times as usize {
            let old = &self.f[3];
            self.spare[0].par_chunks_mut(plane).enumerate().take(n[2]).for_each(|(z, out)| {
                for y in 0..n[1] {
                    for x in 0..n[0] {
                        let i = x + d[0] * y;
                        let g = i + plane * z;
                        let next = |q: usize, most: usize, step: usize| {
                            (if q > 0 { old[g - step] } else { old[g] }) + if q + 1 < most { old[g + step] } else { old[g] }
                        };
                        out[i] = old[g] + k * (next(x, n[0], 1) + next(y, n[1], d[0]) + next(z, n[2], plane) - 6.0 * old[g]);
                    }
                }
            });
            std::mem::swap(&mut self.f[3], &mut self.spare[0]);
        }
    }

    /// Moves the window by whole cells. What comes into it is read from `wide`.
    pub fn shift(&mut self, by: [isize; 2], wide: &Air) {
        if by == [0, 0] {
            return;
        }
        let d = self.dims();
        let plane = d[0] * d[1];
        let at = [self.at[0] + by[0] as f32 * self.h, self.at[1] + by[1] as f32 * self.h, self.at[2]];
        for field in 0..4 {
            let count = self.count(field);
            let old = &self.f[field];
            self.spare[0].par_chunks_mut(plane).enumerate().take(count[2]).for_each(|(z, out)| {
                for y in 0..count[1] {
                    let from = y as isize + by[1];
                    for x in 0..count[0] {
                        let q = x as isize + by[0];
                        out[x + d[0] * y] = if q >= 0 && q < count[0] as isize && from >= 0 && from < count[1] as isize {
                            old[q as usize + d[0] * from as usize + plane * z]
                        } else {
                            let p = [x, y, z];
                            wide.read(field, std::array::from_fn(|a| at[a] + (p[a] as f32 + SEAT[field][a]) * self.h))
                        };
                    }
                }
            });
            std::mem::swap(&mut self.f[field], &mut self.spare[0]);
        }
        self.at = at;
    }

    /// Takes the speeds along the window's rim from the wide grid.
    pub fn rim(&mut self, wide: &Air) {
        let d = self.dims();
        let plane = d[0] * d[1];
        let (n, h, at) = (self.n, self.h, self.at);
        for field in 0..3 {
            let count = self.count(field);
            self.f[field].par_chunks_mut(plane).enumerate().take(count[2]).for_each(|(z, out)| {
                for y in 0..count[1] {
                    let edge = y < 2 || y + 2 >= count[1] || z + 2 >= n[2];
                    let mut x = 0;
                    while x < count[0] {
                        if !edge && x == 2 {
                            x = count[0] - 2;
                        }
                        let p = [x, y, z];
                        out[x + d[0] * y] = wide.read(field, std::array::from_fn(|a| at[a] + (p[a] as f32 + SEAT[field][a]) * h));
                        x += 1;
                    }
                }
            });
            if field == 2 {
                self.f[2][..plane].fill(0.0);
            }
        }
    }

    /// Gives the wide grid the means of what this finer window has worked out. One wide cell is `k` fine ones across.
    pub fn teach(&self, wide: &mut Air, k: usize) {
        let from: [usize; 3] = std::array::from_fn(|a| ((self.at[a] - wide.at[a]) / wide.h).round().max(0.0) as usize);
        let skip = [2usize, 2, 0];
        let (d, w) = (self.dims(), wide.dims());
        let (plane, wplane) = (d[0] * d[1], w[0] * w[1]);
        for field in 0..4 {
            let old = &self.f[field];
            wide.f[field].par_chunks_mut(wplane).enumerate().for_each(|(z, out)| {
                if z < from[2] || z >= from[2] + self.n[2] / k - 2 {
                    return;
                }
                for y in from[1] + skip[1]..(from[1] + self.n[1] / k - skip[1]).min(wide.n[1]) {
                    for x in from[0] + skip[0]..(from[0] + self.n[0] / k - skip[0]).min(wide.n[0]) {
                        let p = [(x - from[0]) * k, (y - from[1]) * k, (z - from[2]) * k];
                        let span: [usize; 3] = std::array::from_fn(|a| if a == field { 1 } else { k });
                        let mut sum = 0.0;
                        for c in 0..span[2] {
                            for b in 0..span[1] {
                                let i = p[0] + d[0] * (p[1] + b) + plane * (p[2] + c);
                                sum += old[i..i + span[0]].iter().sum::<f32>();
                            }
                        }
                        out[x + w[0] * y] = sum / (span[0] * span[1] * span[2]) as f32;
                    }
                }
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The most air any cell gains or loses, in cells a second.
    fn squeeze(a: &Air) -> f32 {
        let (n, d) = (a.n, a.dims());
        let mut most = 0.0f32;
        for z in 0..n[2] {
            for y in 0..n[1] {
                for x in 0..n[0] {
                    let i = x + d[0] * (y + d[1] * z);
                    let [u, v, w, _] = &a.f;
                    most = most.max((u[i + 1] - u[i] + v[i + d[0]] - v[i] + w[i + d[0] * d[1]] - w[i]).abs());
                }
            }
        }
        most
    }

    #[test]
    fn settled_air_is_not_squeezed() {
        let mut a = Air::new([30, 24, 18], 0.1, [0.0; 3]);
        let d = a.dims();
        for i in 0..400usize {
            let (x, y, z) = (4 + i * 7 % 22, 4 + i * 5 % 16, 3 + i * 3 % 12);
            a.f[i % 3][x + d[0] * (y + d[1] * z)] = (i as f32).sin() * 20.0;
        }
        assert!(squeeze(&a) > 5.0);
        a.settle();
        assert!(squeeze(&a) < 1e-2, "{}", squeeze(&a));
    }

    #[test]
    fn water_travels_with_the_air() {
        let mut a = Air::new([60, 16, 16], 0.1, [0.0; 3]);
        let d = a.dims();
        a.f[0].fill(5.0);
        for z in 6..10 {
            for y in 6..10 {
                for x in 10..14 {
                    a.f[3][x + d[0] * (y + d[1] * z)] = 1.0;
                }
            }
        }
        for _ in 0..20 {
            a.carry(0.02, [0.0, 0.0]);
        }
        let (mut sum, mut at) = (0.0, 0.0);
        // Past the last cell of a row lies room that only faces use.
        for (i, w) in a.f[3].iter().enumerate().filter(|(i, _)| i % d[0] < 60 && i / d[0] % d[1] < 16 && i / d[0] / d[1] < 16) {
            sum += w;
            at += w * ((i % d[0]) as f32 + 0.5) * 0.1;
        }
        assert!((sum - 64.0).abs() < 2.0, "{sum}");
        // Two metres on from 1.2.
        assert!((at / sum - 3.2).abs() < 0.03, "{}", at / sum);
    }

    #[test]
    fn a_window_keeps_its_place_when_it_moves() {
        let wide = Air::new([40, 20, 10], 0.3, [0.0; 3]);
        let mut a = Air::new([30, 30, 12], 0.1, [3.0, 1.5, 0.0]);
        let d = a.dims();
        a.f[3][12 + d[0] * (15 + d[1] * 4)] = 1.0;
        let spot = [3.0 + 1.25, 1.5 + 1.55, 0.45];
        assert!((a.read(3, spot) - 1.0).abs() < 1e-3);
        a.shift([6, -3], &wide);
        assert!((a.read(3, spot) - 1.0).abs() < 1e-3);
    }
}
