//! Water behind racing cars, for one shot of the film.
//!
//!   spray <plan.json> <folder>
//!
//! `wet.py` writes the plan: where each car is at every step, its shape, and where its
//! tyres and floor throw water. Two grids work together. A wide one lies along the
//! whole stretch of road; a fine one rides with each car that is seen from near.
//! Every frame is saved as blocks of 32 x 32 x 32 values on a grid that lines up with
//! the world, one file for each grid.
mod air;
mod drops;
mod rags;
use air::{Air, SEAT};
use drops::Drops;
use rayon::prelude::*;
use serde::Deserialize;
use std::collections::HashSet;
use std::io::Write;

/// How a box of air near a car is pushed: towards a part of the car's speed.
#[derive(Deserialize)]
struct Fan {
    /// Back, front, left, right, bottom, top, from the middle between the axles.
    room: [f32; 6],
    push: [f32; 3],
    /// How soon the air follows, per second.
    rate: f32,
    /// Its gusts, as a part of the car's speed.
    gust: f32,
}

#[derive(Deserialize)]
struct Jet {
    room: [f32; 6],
    /// How much a metre of road gives, as the area it would hide.
    water: f32,
}

/// Where a tyre throws heavy drops from, and how: the least and the most, as parts of the car's speed.
#[derive(Deserialize)]
struct Tail {
    room: [f32; 6],
    ahead: [f32; 2],
    right: [f32; 2],
    up: [f32; 2],
    water: f32,
}

#[derive(Deserialize)]
struct Car {
    fine: bool,
    s: Vec<f32>,
    o: Vec<f32>,
    v: Vec<f32>,
    /// How far the nose points right of the road.
    yaw: Vec<f32>,
    body: Vec<[f32; 6]>,
    fans: Vec<Fan>,
    jets: Vec<Jet>,
    tails: Vec<Tail>,
}

#[derive(Deserialize)]
struct Plan {
    cell: f32,
    steps: usize,
    frames: usize,
    lead: usize,
    fps: f32,
    wind: [f32; 2],
    /// Metres along the lap, metres either side of the middle, metres up.
    wide: [[f32; 2]; 3],
    fine: [[f32; 2]; 3],
    /// Seconds until most of the water has gone, and how quickly thick water thins.
    fade: f32,
    merge: f32,
    /// How ragged the cloud is, from 0 to 1.
    torn: f32,
    curl: f32,
    spread: f32,
    road_start: f32,
    road_step: f32,
    /// x, y, z of the road's middle, the way to its right, and how it leans that way.
    road: Vec<[f32; 6]>,
    cars: Vec<Car>,
}

fn chance(a: i32, b: i32, c: i32, d: u32) -> f32 {
    let mut h =
        (a as u32).wrapping_mul(0x9E37_79B1) ^ (b as u32).wrapping_mul(0x85EB_CA77) ^ (c as u32).wrapping_mul(0xC2B2_AE3D) ^ d.wrapping_mul(0x27D4_EB2F);
    h ^= h >> 15;
    h = h.wrapping_mul(0x2C1B_3C6D);
    h ^= h >> 12;
    h = h.wrapping_mul(0x297A_2D39);
    h ^= h >> 15;
    h as f32 / u32::MAX as f32 * 2.0 - 1.0
}

/// How much water the road holds from place to place, round about a half.
fn patches(s: f32, side: i32) -> f32 {
    let wave = |long: f32, seed: u32| {
        let q = s / long;
        let t = q.fract();
        let (a, b) = (chance(q as i32, side, 0, seed), chance(q as i32 + 1, side, 0, seed));
        a + (b - a) * t * t * (3.0 - 2.0 * t)
    };
    (0.46 + 0.40 * wave(9.0, 21) + 0.55 * wave(2.6, 22) + 0.45 * wave(0.9, 23)).max(0.0)
}

/// Calls `f` for each of a field's places in a box fixed to the car, with how much of the place the box covers.
fn within(a: &mut Air, field: usize, car: [f32; 3], room: &[f32; 6], mut f: impl FnMut(&mut f32, f32, [f32; 3])) {
    let (d, h) = (a.dims(), a.h);
    let (sin, cos) = car[2].sin_cos();
    let reach = room[0].abs().max(room[1].abs()) * sin.abs() + room[2].abs().max(room[3].abs());
    let span = |axis: usize, low: f32, high: f32| {
        let at = |v: f32| (v - a.at[axis]) / h - SEAT[field][axis];
        ((at(low).floor() - 1.0).max(0.0) as usize, ((at(high).ceil() + 1.0).max(0.0) as usize).min(d[axis] - 1))
    };
    let x = span(0, car[0] + room[0] - reach * sin.abs(), car[0] + room[1] + reach * sin.abs());
    let y = span(1, car[1] - reach, car[1] + reach);
    let z = span(2, room[4], room[5]);
    let inside = |v: f32, low: f32, high: f32| (((high - low) * 0.5 + h * 0.5 - (v - (low + high) * 0.5).abs()) / h).clamp(0.0, 1.0).min((high - low) / h);
    for k in z.0..=z.1 {
        let up = a.at[2] + (k as f32 + SEAT[field][2]) * h;
        let c = inside(up, room[4], room[5]);
        if c <= 0.0 {
            continue;
        }
        for j in y.0..=y.1 {
            for i in x.0..=x.1 {
                let dx = a.at[0] + (i as f32 + SEAT[field][0]) * h - car[0];
                let dy = a.at[1] + (j as f32 + SEAT[field][1]) * h - car[1];
                let (ahead, right) = (dx * cos + dy * sin, dy * cos - dx * sin);
                let part = c * inside(ahead, room[0], room[1]) * inside(right, room[2], room[3]);
                if part > 0.0 {
                    f(&mut a.f[field][i + d[0] * (j + d[1] * k)], part, [ahead, right, up]);
                }
            }
        }
    }
}

/// A car's body moves the air it is in; its wing and wheels throw the air behind it.
fn push(a: &mut Air, car: &Car, k: usize, dt: f32) {
    let (at, v) = ([car.s[k], car.o[k], car.yaw[k]], car.v[k]);
    let way = [at[2].cos() * v, at[2].sin() * v, 0.0];
    for fan in &car.fans {
        let much = 1.0 - (-fan.rate * dt).exp();
        let aim = [way[0] * fan.push[0] - way[1] * fan.push[1], way[1] * fan.push[0] + way[0] * fan.push[1], v * fan.push[2]];
        for field in 0..3 {
            within(a, field, at, &fan.room, |q, part, p| {
                // Gusts a hand and an arm wide, new ones all the time.
                let cell = |w: f32| p.map(|x| (x / w).floor() as i32);
                let (big, small) = (cell(0.45), cell(0.18));
                let seed = (k * 4 + field) as u32;
                let gust = chance(big[0], big[1], big[2], seed / 2) + 0.7 * chance(small[0], small[1], small[2], seed + 77);
                *q += (aim[field] + gust * fan.gust * v - *q) * much * part;
            });
        }
    }
    for room in &car.body {
        for field in 0..3 {
            within(a, field, at, room, |q, part, _| *q += (way[field] - *q) * part);
        }
    }
}

fn soak(a: &mut Air, car: &Car, k: usize, dt: f32) {
    let v = car.v[k];
    let parts = (v * dt / a.h).ceil().max(1.0) as usize;
    for jet in &car.jets {
        let r = &jet.room;
        let much = jet.water * v * dt / ((r[1] - r[0]) * (r[3] - r[2]) * (r[5] - r[4])) / parts as f32;
        for q in 0..parts {
            let back = v * dt * q as f32 / parts as f32;
            // Water leaves a tyre in clots, not as a stream, and lies deeper here than there.
            let side = (r[2] * 50.0) as i32;
            let clot = 1.0 + 0.9 * chance(k as i32, q as i32, side, 5);
            let clot = clot * (0.25 + 1.5 * patches(car.s[k] - back, side));
            within(a, 3, [car.s[k] - back, car.o[k], car.yaw[k]], r, |w, part, _| *w += much * part * clot);
        }
    }
}

fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// How much a window counts at a place: all in its middle, nothing at its rim.
fn weight(a: &Air, p: [f32; 3]) -> f32 {
    let r: [f32; 3] = std::array::from_fn(|q| p[q] - a.at[q]);
    let long: [f32; 3] = std::array::from_fn(|q| a.n[q] as f32 * a.h);
    smooth(0.4, 6.0, r[0]) * smooth(0.3, 1.3, long[0] - r[0]) * smooth(0.3, 1.5, r[1]) * smooth(0.3, 1.5, long[1] - r[1]) * smooth(0.6, 1.6, long[2] - r[2])
}

/// No water inside a car: its cabin is dry, and a camera may sit there.
fn within_car(car: &Car, k: usize, p: [f32; 3]) -> bool {
    let (dx, dy) = (p[0] - car.s[k], p[1] - car.o[k]);
    if dx.abs() > 4.0 || dy.abs() > 4.0 || p[2] > 1.6 {
        return false;
    }
    let (sin, cos) = car.yaw[k].sin_cos();
    let (ahead, right) = (dx * cos + dy * sin, dy * cos - dx * sin);
    car.body.iter().any(|r| ahead > r[0] && ahead < r[1] && right > r[2] && right < r[3] && p[2] > r[4] && p[2] < r[5])
}

impl Plan {
    fn road_at(&self, s: f32) -> [f32; 6] {
        let q = ((s - self.road_start) / self.road_step).clamp(0.0, self.road.len() as f32 - 1.001);
        let (i, t) = (q as usize, q.fract());
        std::array::from_fn(|k| self.road[i][k] * (1.0 - t) + self.road[i + 1][k] * t)
    }

    /// A place in the world as metres along, across and above the road.
    fn on_road(&self, x: f32, y: f32, guess: f32) -> ([f32; 2], f32) {
        let mut s = guess;
        let mut r = self.road_at(s);
        for _ in 0..4 {
            s += -(x - r[0]) * r[4] + (y - r[1]) * r[3];
            r = self.road_at(s);
        }
        let o = (x - r[0]) * r[3] + (y - r[1]) * r[4];
        ([s, o], r[2] + r[5] * o)
    }

    /// Saves one grid's water as the world sees it. `part` says how much of it counts.
    fn save(&self, a: &Air, water: &[f32], path: &str, part: impl Fn([f32; 3]) -> f32 + Sync) -> std::io::Result<usize> {
        const B: i32 = 32;
        const LEAST: f32 = 0.0015;
        let (d, h) = (a.dims(), a.h);
        let blocks: HashSet<[i32; 3]> = (0..a.n[2].div_ceil(4))
            .into_par_iter()
            .flat_map_iter(|k| {
                let mut found = HashSet::new();
                for j in 0..a.n[1].div_ceil(4) {
                    for i in 0..a.n[0].div_ceil(4) {
                        let mut most = 0.0f32;
                        for z in k * 4..(k * 4 + 4).min(a.n[2]) {
                            for y in j * 4..(j * 4 + 4).min(a.n[1]) {
                                let g = d[0] * (y + d[1] * z);
                                for w in &water[g + i * 4..g + (i * 4 + 4).min(a.n[0])] {
                                    most = most.max(*w);
                                }
                            }
                        }
                        let p = [i, j, k].map(|q| (q as f32 * 4.0 + 2.0) * h);
                        let p = [p[0] + a.at[0], p[1] + a.at[1], p[2] + a.at[2]];
                        if most < LEAST || part(p) <= 0.0 && part([p[0] + 2.0 * h, p[1], p[2]]) <= 0.0 && part([p[0] - 2.0 * h, p[1], p[2]]) <= 0.0 {
                            continue;
                        }
                        let r = self.road_at(p[0]);
                        let c = [r[0] + r[3] * p[1], r[1] + r[4] * p[1], r[2] + r[5] * p[1] + p[2]];
                        for q in 0..8 {
                            found.insert(std::array::from_fn(|x| ((c[x] / h + if q >> x & 1 == 1 { 3.5 } else { -3.5 }).floor() as i32).div_euclid(B)));
                        }
                    }
                }
                found.into_iter()
            })
            .collect();
        let made: Vec<Vec<u8>> = blocks
            .into_par_iter()
            .filter_map(|b| {
                let middle = [(b[0] * B + B / 2) as f32 * h, (b[1] * B + B / 2) as f32 * h];
                // The nearest of the road's points, looked up coarsely.
                let near = (0..self.road.len()).step_by(4).min_by(|&i, &j| {
                    let far = |r: &[f32; 6]| (r[0] - middle[0]).powi(2) + (r[1] - middle[1]).powi(2);
                    far(&self.road[i]).total_cmp(&far(&self.road[j]))
                })?;
                let guess = self.road_start + near as f32 * self.road_step;
                let mut out = Vec::with_capacity(12 + 2 * (B * B * B) as usize);
                for q in b {
                    out.extend((q * B).to_le_bytes());
                }
                let mut any = false;
                for i in 0..B {
                    for j in 0..B {
                        let (at, ground) = self.on_road((b[0] * B + i) as f32 * h, (b[1] * B + j) as f32 * h, guess);
                        for k in 0..B {
                            let p = [at[0], at[1], (b[2] * B + k) as f32 * h - ground];
                            let inside = p[2] > -0.6 * h && (0..3).all(|q| p[q] > a.at[q] - h && p[q] < a.at[q] + (a.n[q] as f32 + 1.0) * h);
                            let w = if inside { a.value(water, 3, p) } else { 0.0 };
                            let w = if w > 0.0 {
                                // The cloud all but stands still in the world, so its rags may stand still with it.
                                let rag = if self.torn > 0.0 {
                                    rags::rag([(b[0] * B + i) as f32 * h, (b[1] * B + j) as f32 * h, (b[2] * B + k) as f32 * h], self.torn, h)
                                } else {
                                    1.0
                                };
                                w * part(p) * rag
                            } else {
                                0.0
                            };
                            any |= w > LEAST;
                            out.extend(((w / 8.0).min(1.0) * 65535.0).to_le_bytes_u16());
                        }
                    }
                }
                any.then_some(out)
            })
            .collect();
        let mut f = std::io::BufWriter::new(std::fs::File::create(path)?);
        f.write_all(&(made.len() as u32).to_le_bytes())?;
        f.write_all(&h.to_le_bytes())?;
        for m in &made {
            f.write_all(m)?;
        }
        Ok(made.len())
    }
}

trait Short {
    fn to_le_bytes_u16(self) -> [u8; 2];
}
impl Short for f32 {
    fn to_le_bytes_u16(self) -> [u8; 2] {
        (self as u16).to_le_bytes()
    }
}

/// Cells that the cosine waves like: a product of small primes.
fn easy(n: f32, k: usize) -> usize {
    let mut n = (n.ceil() as usize).div_ceil(k) * k;
    loop {
        let mut m = n;
        for p in [2, 3, 5] {
            while m % p == 0 {
                m /= p;
            }
        }
        if m == 1 {
            return n;
        }
        n += k;
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    let plan: Plan = serde_json::from_slice(&std::fs::read(&args[1])?)?;
    let folder = &args[2];
    const K: usize = 3;
    let (h, big) = (plan.cell, plan.cell * K as f32);
    let size = |r: &[[f32; 2]; 3], h: f32, k: usize| -> [usize; 3] { std::array::from_fn(|a| easy((r[a][1] - r[a][0]) / h, k)) };
    let mut wide = Air::new(size(&plan.wide, big, 1), big, [plan.wide[0][0], plan.wide[1][0], 0.0]);
    let snap = |v: f32, from: f32| from + ((v - from) / big).round() * big;
    let mut fine: Vec<(usize, Air)> = plan
        .cars
        .iter()
        .enumerate()
        .filter(|(_, c)| c.fine)
        .map(|(i, c)| (i, Air::new(size(&plan.fine, h, K), h, [snap(c.s[0] + plan.fine[0][0], wide.at[0]), snap(c.o[0] + plan.fine[1][0], wide.at[1]), 0.0])))
        .collect();
    println!("GRID wide {:?} fine {:?} x {}", wide.n, fine.first().map(|f| f.1.n), fine.len());
    let dt = 1.0 / (plan.fps * plan.steps as f32);
    let total = plan.lead + (plan.frames - 1) * plan.steps + 1;
    let started = std::time::Instant::now();
    let mut drops = Drops::default();
    let dry = |a: &mut Air| {
        a.spread(dt, plan.spread);
        let keep = (-dt / plan.fade).exp();
        a.f[3].par_iter_mut().for_each(|w| *w = *w * keep / (1.0 + *w * plan.merge * dt));
    };
    for k in 0..total {
        wide.carry(dt, plan.wind);
        for car in &plan.cars {
            push(&mut wide, car, k, dt);
        }
        wide.settle();
        for car in &plan.cars {
            soak(&mut wide, car, k, dt);
        }
        dry(&mut wide);
        for (i, a) in &mut fine {
            let car = &plan.cars[*i];
            let by = [snap(car.s[k] + plan.fine[0][0], wide.at[0]) - a.at[0], snap(car.o[k] + plan.fine[1][0], wide.at[1]) - a.at[1]];
            a.shift(by.map(|b| (b / h).round() as isize), &wide);
            a.carry(dt, plan.wind);
            a.curl(dt, plan.curl);
            for car in &plan.cars {
                push(a, car, k, dt);
            }
            a.rim(&wide);
            a.settle();
            for car in &plan.cars {
                soak(a, car, k, dt);
            }
            dry(a);
            a.teach(&mut wide, K);
        }
        drops.fly(dt, |p| {
            // The air as the finest grid there knows it.
            let a = fine.iter().map(|f| &f.1).find(|a| weight(a, p) > 0.5).unwrap_or(&wide);
            std::array::from_fn(|q| a.read(q, p) + if q < 2 { plan.wind[q] } else { 0.0 })
        });
        for (i, car) in plan.cars.iter().enumerate() {
            for (j, tail) in car.tails.iter().enumerate() {
                let side = (tail.room[2] * 50.0) as i32;
                let much = tail.water * car.v[k] * dt * (0.25 + 1.5 * patches(car.s[k], side));
                drops.throw([car.s[k], car.o[k], car.yaw[k]], car.v[k], dt, tail, much, (k * 64 + i * 8 + j) as u32);
            }
        }
        if k >= plan.lead && (k - plan.lead) % plan.steps == 0 {
            let frame = (k - plan.lead) / plan.steps;
            let others = |p: [f32; 3], n: usize| fine[..n].iter().map(|(_, a)| 1.0 - weight(a, p)).product::<f32>();
            let open = 0.5 / plan.fps;
            let out = |p: [f32; 3]| if plan.cars.iter().any(|c| within_car(c, k, p)) { 0.0 } else { 1.0 };
            let mut blocks = vec![plan.save(&wide, &drops.soak(&wide, open), &format!("{folder}/{frame:04}-wide.blocks"), |p| others(p, fine.len()) * out(p))?];
            for (n, (_, a)) in fine.iter().enumerate() {
                blocks.push(plan.save(a, &drops.soak(a, open), &format!("{folder}/{frame:04}-{n}.blocks"), |p| weight(a, p) * others(p, n) * out(p))?);
            }
            println!("FRAME {frame} blocks {blocks:?} drops {} {:.0}s", drops.len(), started.elapsed().as_secs_f32());
        }
    }
    Ok(())
}
