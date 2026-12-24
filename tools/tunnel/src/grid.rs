use std::{array, fs};

pub type Vec3 = [f32; 3];

pub struct Grid {
    pub nx: usize,
    pub ny: usize,
    pub nz: usize,
    pub h: f32,
    pub x0: f32,
    pub solid: Vec<u8>,
    pub axles: [f32; 2],
    pub radius: f32,
    pub wheel_z: f32,
    pub length: f32,
    pub sphere: bool,
}

impl Grid {
    fn new(nx: usize, ny: usize, nz: usize, h: f32, x0: f32) -> Self {
        // Two distributions and two averaging windows fit in the memory budget.
        assert!(nx * ny * nz < 5_400_000);
        Self {
            nx,
            ny,
            nz,
            h,
            x0,
            solid: vec![0; nx * ny * nz],
            axles: [0.; 2],
            radius: 0.,
            wheel_z: 0.,
            length: 1.,
            sphere: false,
        }
    }
    pub fn at(&self, x: usize, y: usize, z: usize) -> usize {
        (z * self.ny + y) * self.nx + x
    }
    pub fn pos(&self, i: usize) -> Vec3 {
        let x = i % self.nx;
        let y = i / self.nx % self.ny;
        let z = i / self.nx / self.ny;
        [self.x0 + (x as f32 - 0.5) * self.h, (y as f32 - 0.5) * self.h, (z as f32 - 0.5) * self.h]
    }
    pub fn sphere(d: usize) -> Self {
        // Quarter domain, symmetry across both meridional planes.
        let mut g = Self::new(12 * d + 2, 4 * d + 2, 4 * d + 2, 1. / d as f32, -8.);
        g.sphere = true;
        for i in 0..g.solid.len() {
            let [x, y, z] = g.pos(i);
            if x * x + y * y + z * z < 0.25 {
                g.solid[i] = 1;
            }
        }
        g
    }
    pub fn car(path: &str, h: f32) -> Self {
        let b = fs::read(path).unwrap();
        let v: Vec<_> = b.chunks_exact(4).map(|a| f32::from_le_bytes(a.try_into().unwrap())).collect();
        let cells = |l: f32| (l / h).round() as usize + 2;
        let mut g = Self::new(cells(9.6), cells(2.4), cells(2.4), h, -5.6);
        g.axles = [v[0], v[1]];
        g.radius = v[2];
        g.wheel_z = v[3];
        g.length = v[4];
        assert_eq!((v.len() - 5) % 10, 0);
        for t in v[5..].chunks_exact(10) {
            let p: [Vec3; 3] = array::from_fn(|j| [t[1 + 3 * j] - g.x0, t[2 + 3 * j], t[3 + 3 * j]]);
            if p.iter().all(|q| q[2] < 0.) {
                continue;
            }
            // Subdivide the longest edge until the samples are within a fraction of a cell.
            g.triangle(p, t[0] as u8);
        }
        // The art is made of sheets, with seams. Seal the cabin between the
        // belly and the shell, keeping the air gap beneath the wing open.
        for z in 1..g.nz - 1 {
            for x in 1..g.nx - 1 {
                let base = g.at(x, 0, z);
                let skin = |y: &usize| matches!(g.solid[base + y * g.nx], 1 | 2 | 4);
                let mut ys = (1..g.ny - 1).filter(skin);
                if let (Some(lo), Some(hi)) = (ys.next(), ys.next_back()) {
                    for y in lo + 1..hi {
                        let k = base + y * g.nx;
                        if g.solid[k] == 0 {
                            g.solid[k] = 1;
                        }
                    }
                }
            }
        }
        g
    }
    fn triangle(&mut self, mut p: [Vec3; 3], kind: u8) {
        let mut longest = (0, 0.);
        for j in 0..3 {
            let d = (0..3).map(|a| (p[j][a] - p[(j + 1) % 3][a]).powi(2)).sum::<f32>();
            if d > longest.1 {
                longest = (j, d);
            }
        }
        if longest.1 > (self.h * 0.32).powi(2) {
            let a = longest.0;
            let b = (a + 1) % 3;
            let mid = array::from_fn(|i| 0.5 * (p[a][i] + p[b][i]));
            let mut q = p;
            q[a] = mid;
            p[b] = mid;
            self.triangle(p, kind);
            self.triangle(q, kind);
        } else {
            for pt in p {
                if pt[2] < 0. {
                    continue;
                }
                let [x, mut y, z] = pt.map(|a| (a / self.h).floor() as usize + 1);
                if kind == 2 && pt[1] < 0.08 {
                    y = (pt[1] / self.h).round() as usize + 1;
                }
                let k = self.at(x, y, z);
                self.solid[k] = self.solid[k].max(kind);
            }
        }
    }
}
