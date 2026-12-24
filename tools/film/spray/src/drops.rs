//! Drops too heavy to float: they leave the tyre in an arc, slow down, and fall back on the road.
//! Each one here stands for very many, and hides as much as all of them would.
use crate::{Tail, air::Air, chance};
use rayon::prelude::*;

struct Drop {
    at: [f32; 3],
    v: [f32; 3],
    /// How fast it falls through still air.
    falls: f32,
    hides: f32,
    age: f32,
}

#[derive(Default)]
pub struct Drops(Vec<Drop>);

const G: f32 = 9.81;
/// Drops a tyre throws in one step.
const MANY: usize = 220;

impl Drops {
    pub fn len(&self) -> usize {
        self.0.len()
    }

    pub fn throw(&mut self, car: [f32; 3], speed: f32, dt: f32, tail: &Tail, water: f32, seed: u32) {
        let (sin, cos) = car[2].sin_cos();
        // Drops come in strings: a few neighbours share most of their way.
        for n in 0..MANY as i32 {
            let own = |q: i32| chance(n, q, 3, seed) * 0.5 + 0.5;
            let string = |q: i32| chance(n / 11, q, 9, seed) * 0.5 + 0.5;
            let mixed = |q: i32| string(q) * 0.8 + own(q) * 0.2;
            let r = &tail.room;
            let ahead = r[0] + (r[1] - r[0]) * own(0) - speed * dt * own(1);
            let right = r[2] + (r[3] - r[2]) * mixed(2);
            // Few fly high.
            let high = mixed(3).powf(1.7);
            let up = r[4] + (r[5] - r[4]) * high;
            let go = |of: [f32; 2], t: f32| (of[0] + (of[1] - of[0]) * t) * speed;
            let (f, s) = (go(tail.ahead, mixed(4)), go(tail.right, mixed(5)));
            self.0.push(Drop {
                at: [car[0] + ahead * cos - right * sin, car[1] + ahead * sin + right * cos, up],
                v: [f * cos - s * sin, f * sin + s * cos, go(tail.up, high)],
                falls: 3.0 + 5.0 * own(6) * own(7),
                hides: water / MANY as f32 * (0.4 + 1.2 * string(8)),
                age: 0.0,
            });
        }
    }

    pub fn fly(&mut self, dt: f32, air: impl Fn([f32; 3]) -> [f32; 3] + Sync) {
        self.0.par_iter_mut().for_each(|d| {
            let a = air(d.at);
            let past: [f32; 3] = std::array::from_fn(|q| d.v[q] - a[q]);
            let fast = past.iter().map(|q| q * q).sum::<f32>().sqrt();
            // Taken at the end of the step, or quick drops would bounce off the air.
            let drag = 1.0 / (1.0 + dt * G * fast / (d.falls * d.falls));
            for q in 0..3 {
                d.v[q] = a[q] + past[q] * drag;
            }
            d.v[2] -= G * dt;
            for q in 0..3 {
                d.at[q] += d.v[q] * dt;
            }
            d.age += dt;
        });
        self.0.retain(|d| d.at[2] > 0.0 && d.age < 3.0);
    }

    /// The water of a grid, with the drops in it, drawn out over `open` seconds of their way.
    pub fn soak(&self, a: &Air, open: f32) -> Vec<f32> {
        let mut f = a.f[3].clone();
        let d = a.dims();
        for drop in &self.0 {
            let long = drop.v.iter().map(|q| q * q).sum::<f32>().sqrt() * open;
            let parts = (long / a.h).ceil().clamp(1.0, 12.0) as usize;
            let much = drop.hides / (a.h * a.h * a.h) / parts as f32;
            for k in 0..parts {
                let t = ((k as f32 + 0.5) / parts as f32 - 0.5) * open;
                let p: [f32; 3] = std::array::from_fn(|q| (drop.at[q] + drop.v[q] * t - a.at[q]) / a.h - 0.5);
                if (0..3).any(|q| p[q] < 0.0 || p[q] >= (a.n[q] - 1) as f32) {
                    continue;
                }
                let c = p.map(|q| q as usize);
                for o in 0..8usize {
                    let e = [o & 1, o >> 1 & 1, o >> 2];
                    let w: f32 = (0..3).map(|q| if e[q] == 1 { p[q].fract() } else { 1.0 - p[q].fract() }).product();
                    f[c[0] + e[0] + d[0] * (c[1] + e[1] + d[1] * (c[2] + e[2]))] += much * w;
                }
            }
        }
        f
    }
}
