use crate::{grid::Grid, lattice::Sample};
#[derive(Default, Debug)]
pub struct Report {
    pub imbalance: f64,
    pub wake: f32,
    pub drag: f32,
    pub wing: f32,
    pub floor: f32,
    pub belly: f32,
    pub roof: f32,
    pub nose: f32,
}
impl Report {
    pub fn measure(g: &Grid, avg: &[Sample]) -> Self {
        let flux = |x| {
            (1..g.nz - 1).map(|z| (1..g.ny - 1).map(|y| -avg[g.at(x, y, z)][0] as f64).sum::<f64>()).sum::<f64>()
        };
        let imbalance = (flux(2) / flux(g.nx - 3) - 1.) * 100.;
        let mut r = Self { imbalance, ..Self::default() };
        if g.sphere {
            for x in 1..g.nx - 1 {
                let i = g.at(x, 1, 1);
                if avg[i][0] > 0. && g.pos(i)[0] < -0.5 {
                    let ratio = avg[i][0] / (avg[i][0] - avg[i - 1][0]);
                    r.wake = -g.pos(i)[0] - 0.5 + ratio * g.h;
                    break;
                }
            }
            return r;
        }
        let mut floor = 0;
        let mut roof = 0;
        // The floors start up to a metre apart. At its front edge every one of
        // them takes the oncoming air, so look for suction from half a metre behind it.
        let edge = (0..g.solid.len())
            .filter(|&i| g.solid[i] == 2 && g.pos(i)[1] < 0.09 && g.pos(i)[2] < 0.3)
            .map(|i| g.pos(i)[0])
            .fold(f32::MIN, f32::max);
        let front = (edge - 0.5).min(1.5);
        for (i, &s) in g.solid.iter().enumerate() {
            if s == 0 {
                continue;
            }
            let [x, y, z] = g.pos(i);
            let above = i + g.nx;
            let below = i - g.nx;
            let cp = |j: usize| if g.solid[j] == 0 && j / g.nx % g.ny > 0 { avg[j][3] } else { 0. };
            r.drag += cp(i + 1) - cp(i - 1);
            if s == 3 {
                r.wing += cp(above) - cp(below);
            }
            if s == 2 {
                r.floor += cp(above) - cp(below);
            }
            if y < 0.13 && y > g.h && z < 0.6 && x > -1.5 && x < front && g.solid[below] == 0 {
                r.belly += cp(below);
                floor += 1;
            }
            if y > 0.78 && z < 0.35 && x > 0. && x < 1. && g.solid[above] == 0 {
                r.roof += cp(above);
                roof += 1;
            }
            if x > g.length * 0.4 && z < 0.65 {
                r.nose = r.nose.max(cp(i + 1));
            }
        }
        r.belly /= floor as f32;
        r.roof /= roof as f32;
        for force in [&mut r.drag, &mut r.wing, &mut r.floor] {
            *force *= 2. * g.h * g.h;
        }
        r
    }
    pub fn signs(&self) -> bool {
        self.drag > 0.
            && self.wing > 0.
            && self.floor > 0.
            && self.belly < -0.1
            && self.roof < 0.
            && self.nose > 0.3
    }
    pub fn print(&self) {
        println!(
            "imbalance={:.3}% wake={:.4} drag={:.3} wing={:.3} floor={:.3} belly={:.3} roof={:.3} nose={:.3} signs={}",
            self.imbalance,
            self.wake,
            self.drag,
            self.wing,
            self.floor,
            self.belly,
            self.roof,
            self.nose,
            self.signs()
        );
    }
}
pub fn normalize(g: &Grid, a: &mut [Sample], speed: f32) {
    let mut p = 0.;
    let mut count = 0;
    for z in 1..g.nz - 1 {
        for y in 1..g.ny - 1 {
            p += a[g.at(g.nx - 6, y, z)][3];
            count += 1;
        }
    }
    p /= count as f32;
    for (i, m) in a.iter_mut().enumerate() {
        for u in &mut m[..3] {
            *u /= speed;
        }
        m[3] = (m[3] - p) * (2. / (3. * speed * speed));
        assert!(m.iter().all(|v| v.is_finite()) && m[0].abs() < 5., "divergent solution {:?} {m:?}", g.pos(i));
    }
}
