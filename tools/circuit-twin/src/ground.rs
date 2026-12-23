//! The ground: its height every eight metres and its photograph.
use crate::{geo::*, lap::Lap, pack::*, raster::*};
use rayon::prelude::*;
use std::{fs, io, path::Path};

pub const COLUMNS: usize = 8;
pub const ROWS: usize = 13;
pub const CELLS: usize = 64;

/// The tiles laid over the model's box.
#[derive(Clone, Copy)]
pub struct Grid {
    pub west: f64,
    pub north: f64,
    pub width: f64,
    pub depth: f64,
}
impl Grid {
    pub fn new([west, north, east, south]: [f64; 4]) -> Self {
        Grid {
            west,
            north,
            width: (east - west) / COLUMNS as f64,
            depth: (south - north) / ROWS as f64,
        }
    }
    pub fn tile(&self, [x, z]: P2) -> Option<usize> {
        let (c, r) = ((x - self.west) / self.width, (z - self.north) / self.depth);
        (c >= 0.0 && r >= 0.0 && c < COLUMNS as f64 && r < ROWS as f64)
            .then(|| r as usize * COLUMNS + c as usize)
    }
    pub fn corner(&self, tile: usize) -> P2 {
        [
            self.west + (tile % COLUMNS) as f64 * self.width,
            self.north + (tile / COLUMNS) as f64 * self.depth,
        ]
    }
}

/// Heights in steps of 4 cm. Each is what it differs from a guess made from its
/// neighbours to the west, north and north-west; see `guess`.
pub fn heights(
    grid: &Grid,
    frame: &Frame,
    terrain: &Raster<f32>,
    lap: &Lap,
    base: f64,
) -> Vec<u16> {
    let (across, down) = (COLUMNS * CELLS + 1, ROWS * CELLS + 1);
    let mut all = vec![0i32; across * down];
    all.par_chunks_mut(across).enumerate().for_each(|(r, row)| {
        for (c, cell) in row.iter_mut().enumerate() {
            let p = [
                grid.west + c as f64 * grid.width / CELLS as f64,
                grid.north + r as f64 * grid.depth / CELLS as f64,
            ];
            let mut sum = 0.0;
            for (dx, dz) in [(0.0, 0.0), (2.0, 0.0), (-2.0, 0.0), (0.0, 2.0), (0.0, -2.0)] {
                sum += terrain.smooth(frame.lambert([p[0] + dx, p[1] + dz]));
            }
            // The road strip lies here instead, so the coarse ground ducks under it.
            let duck = 1.4 * (1.0 - ((lap.distance(p) - 20.0) / 9.0).clamp(0.0, 1.0));
            *cell = ((sum / 5.0 - base - duck) * 25.0).round() as i32;
        }
    });
    let at = |i: Option<usize>| i.map_or(0, |i| all[i]);
    (0..all.len())
        .map(|i| {
            let (west, north) = (i % across > 0, i >= across);
            folded(
                all[i]
                    - guess(
                        at(west.then(|| i - 1)),
                        at(north.then(|| i - across)),
                        at((west && north).then(|| i - across - 1)),
                    ),
            ) as u16
        })
        .collect()
}

/// The plane through three neighbours, kept between the two nearest.
fn guess(west: i32, north: i32, corner: i32) -> i32 {
    (west + north - corner).clamp(west.min(north), west.max(north))
}

pub fn encode(pixels: &[[u8; 3]], width: usize, quality: f32, speed: u8) -> Vec<u8> {
    let rgb: Vec<rgb::RGB8> = pixels
        .iter()
        .map(|p| rgb::RGB8::new(p[0], p[1], p[2]))
        .collect();
    ravif::Encoder::new()
        .with_quality(quality)
        .with_speed(speed)
        .encode_rgb(imgref::Img::new(&rgb, width, rgb.len() / width))
        .expect("AVIF")
        .avif_file
}

/// The survey flew at noon in a dry August and looks grey and blue from the air.
/// Take off that haze, lift the shadows, and give the parched verges back some of
/// the green they have in June, when the race is run. Gravel is lighter than any
/// verge and keeps its colour.
pub fn grade(p: [f32; 3]) -> [u8; 3] {
    let mut c =
        [p[0] * 1.03 - 9.0, p[1] * 1.01 - 9.0, p[2] * 0.95 - 13.0].map(|v| v.max(0.0) / 255.0);
    let light = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2];
    let warm = ((c[0] - c[2]) / (c[0] + c[2] + 0.05) * 6.0 - 0.45).clamp(0.0, 1.0);
    let verge = warm
        * ((light - 0.16) * 9.0).clamp(0.0, 1.0)
        * ((0.60 - light) * 8.0).clamp(0.0, 1.0)
        * (1.0 - ((c[0] - c[1]) * 7.0).clamp(0.0, 1.0) * 0.7);
    c[0] *= 1.0 - 0.24 * verge;
    c[1] *= 1.0 + 0.02 * verge;
    c[2] *= 1.0 - 0.18 * verge;
    let light = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2];
    let gain = 1.0 + 0.9 * (1.0 - light).powi(5) + 0.12 * (1.0 - light) - 0.06 * light;
    c.map(|v| {
        ((light + (v - light) * 1.18) * gain * 255.0)
            .round()
            .clamp(0.0, 255.0) as u8
    })
}

fn picture(
    frame: &Frame,
    photo: &Raster<Rgb>,
    from: P2,
    size: P2,
    width: usize,
    height: usize,
) -> Vec<[u8; 3]> {
    let (sx, sz) = (size[0] / width as f64, size[1] / height as f64);
    let many = (sx / photo.step).round().max(1.0) as usize;
    let mut out = vec![[0u8; 3]; width * height];
    out.par_chunks_mut(width).enumerate().for_each(|(r, row)| {
        for (c, pixel) in row.iter_mut().enumerate() {
            let mut sum = [0f32; 3];
            for i in 0..many * many {
                let u = ((i % many) as f64 + 0.5) / many as f64;
                let v = ((i / many) as f64 + 0.5) / many as f64;
                let p = photo.smooth(
                    frame.lambert([from[0] + (c as f64 + u) * sx, from[1] + (r as f64 + v) * sz]),
                );
                for k in 0..3 {
                    sum[k] += p[k] / (many * many) as f32;
                }
            }
            *pixel = grade(sum);
        }
    });
    out
}

/// Half the side of the coarse picture of the country around, in metres.
pub const AROUND: f64 = 11_000.0;

/// The country around the circuit. The coarse photograph is an older, greyer
/// one, so its colours are first fitted to the sharp one where both exist.
pub fn around(
    grid: &Grid,
    frame: &Frame,
    photo: &Raster<Rgb>,
    coarse: &Raster<Rgb>,
    folder: &Path,
) -> io::Result<()> {
    let size = [grid.width * COLUMNS as f64, grid.depth * ROWS as f64];
    // Least squares: each sharp channel from the three coarse ones and a constant.
    let mut squares = [[0f64; 4]; 4];
    let mut sums = [[0f64; 4]; 3];
    for i in 0..220 * 360 {
        let (u, v) = (
            ((i % 220) as f64 + 0.5) / 220.0,
            ((i / 220) as f64 + 0.5) / 360.0,
        );
        let at = [grid.west + u * size[0], grid.north + v * size[1]];
        let mut sharp = [0f64; 3];
        for k in 0..25 {
            let p = photo.smooth(frame.lambert([
                at[0] + (k % 5) as f64 * 3.0 - 6.0,
                at[1] + (k / 5) as f64 * 3.0 - 6.0,
            ]));
            (0..3).for_each(|c| sharp[c] += p[c] as f64 / 25.0);
        }
        let c = coarse.smooth(frame.lambert(at));
        let x = [c[0] as f64, c[1] as f64, c[2] as f64, 60.0];
        for a in 0..4 {
            (0..4).for_each(|b| squares[a][b] += x[a] * x[b]);
            (0..3).for_each(|c| sums[c][a] += x[a] * sharp[c]);
        }
    }
    let fit = sums.map(|right| solve(squares, right));
    const SIDE: usize = 1536;
    let mut out = vec![[0u8; 3]; SIDE * SIDE];
    let middle = [grid.west + size[0] / 2.0, grid.north + size[1] / 2.0];
    out.par_chunks_mut(SIDE).enumerate().for_each(|(r, row)| {
        for (c, pixel) in row.iter_mut().enumerate() {
            let along = |i: usize| ((i as f64 + 0.5) / SIDE as f64 * 2.0 - 1.0) * AROUND;
            let p = coarse.smooth(frame.lambert([middle[0] + along(c), middle[1] + along(r)]));
            *pixel = grade(fit.map(|f| {
                (f[0] * p[0] as f64 + f[1] * p[1] as f64 + f[2] * p[2] as f64 + f[3] * 60.0) as f32
            }));
        }
    });
    let bytes = encode(&out, SIDE, 52.0, 4);
    println!("around.avif: {} KB", bytes.len() / 1000);
    fs::write(folder.join("around.avif"), bytes)
}

/// Gaussian elimination with pivoting.
fn solve(mut a: [[f64; 4]; 4], mut b: [f64; 4]) -> [f64; 4] {
    for i in 0..4 {
        let best = (i..4)
            .max_by(|&p, &q| a[p][i].abs().total_cmp(&a[q][i].abs()))
            .unwrap();
        a.swap(i, best);
        b.swap(i, best);
        for r in 0..4 {
            if r != i {
                let k = a[r][i] / a[i][i];
                (i..4).for_each(|c| a[r][c] -= k * a[i][c]);
                b[r] -= k * b[i];
            }
        }
    }
    std::array::from_fn(|i| b[i] / a[i][i])
}

/// One picture of everything, and a sharp one for each tile the lap comes near.
pub fn photographs(
    grid: &Grid,
    frame: &Frame,
    photo: &Raster<Rgb>,
    lap: &Lap,
    folder: &Path,
) -> io::Result<Vec<usize>> {
    let size = [grid.width * COLUMNS as f64, grid.depth * ROWS as f64];
    let (w, h) = (1536, 2560);
    let all = picture(frame, photo, [grid.west, grid.north], size, w, h);
    let bytes = encode(&all, w, 72.0, 4);
    println!("ground.avif: {} KB", bytes.len() / 1000);
    fs::write(folder.join("ground.avif"), bytes)?;
    let sharp: Vec<usize> = (0..COLUMNS * ROWS)
        .filter(|&t| {
            let [x, z] = grid.corner(t);
            lap.points.iter().any(|p| {
                let dx = (x - p[0]).max(p[0] - x - grid.width).max(0.0);
                let dz = (z - p[1]).max(p[1] - z - grid.depth).max(0.0);
                dx.hypot(dz) < 170.0
            })
        })
        .collect();
    let total: usize = sharp
        .par_iter()
        .map(|&t| -> io::Result<usize> {
            let tile = picture(
                frame,
                photo,
                grid.corner(t),
                [grid.width, grid.depth],
                896,
                896,
            );
            let bytes = encode(&tile, 896, 66.0, 4);
            fs::write(folder.join(format!("ground-{t}.avif")), &bytes)?;
            Ok(bytes.len())
        })
        .sum::<io::Result<usize>>()?;
    println!("{} sharp tiles: {} KB", sharp.len(), total / 1000);
    Ok(sharp)
}

pub fn tiles(grid: &Grid, sharp: Vec<usize>) -> Tiles {
    Tiles {
        west: grid.west,
        north: grid.north,
        width: grid.width,
        depth: grid.depth,
        columns: COLUMNS,
        rows: ROWS,
        cells: CELLS,
        sharp,
    }
}

#[cfg(test)]
mod solving {
    #[test]
    fn four_unknowns() {
        let a = [
            [0.0, 2.0, 0.0, 1.0],
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 3.0, 0.0],
            [0.0, 0.0, 1.0, 1.0],
        ];
        let x = [4.0, -1.0, 2.0, 5.0];
        let b = a.map(|row: [f64; 4]| (0..4).map(|i| row[i] * x[i]).sum());
        super::solve(a, b)
            .iter()
            .zip(x)
            .for_each(|(got, want)| assert!((got - want).abs() < 1e-9));
    }
}
