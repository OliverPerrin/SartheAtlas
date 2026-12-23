//! Every tree the laser saw, one by one: where it stands, how high and how wide
//! it is, roughly what it is, and its colour from the air.
use crate::{buildings::Marks, geo::*, ground::Grid, lap::Lap, pack::*, raster::*};
use rayon::prelude::*;
use std::collections::HashMap;

/// A mapped wood and the share of its trees that are conifers.
pub struct Wood {
    pub rings: Vec<Vec<P2>>,
    pub conifers: f64,
    pub poplars: bool,
    low: P2,
    high: P2,
}
impl Wood {
    pub fn new(rings: Vec<Vec<P2>>, name: &str) -> Self {
        let name = name.to_lowercase();
        let conifers = if name.contains("mélange") && name.contains("feuillus prépondérants") {
            0.3
        } else if name.contains("mélange") && name.contains("conifères prépondérants") {
            0.7
        } else if name.contains("pin") || name.contains("conifère") {
            0.93
        } else {
            0.03
        };
        let edge = |f: fn(f64, f64) -> f64, start: f64| {
            [0, 1].map(|k| rings.iter().flatten().map(|p| p[k]).fold(start, f))
        };
        Wood {
            conifers,
            poplars: name.contains("peupleraie"),
            low: edge(f64::min, f64::INFINITY),
            high: edge(f64::max, f64::NEG_INFINITY),
            rings,
        }
    }
    fn holds(&self, p: P2) -> bool {
        (0..2).all(|k| p[k] >= self.low[k] && p[k] <= self.high[k]) && inside(&self.rings, p)
    }
}

pub struct Tree {
    place: P2,
    foot: f64,
    high: f64,
    wide: f64,
    kind: u8,
    colour: [f64; 3],
    distance: f64,
}
pub const BROAD: u8 = 0;
pub const PINE: u8 = 1;
pub const FIR: u8 = 2;
pub const SHRUB: u8 = 3;
/// At most this many are kept; far woods give way first.
const MOST: usize = 120_000;

/// A steady stand-in for chance, so that every build gives the same wood.
pub fn chance(a: u64, b: u64) -> f64 {
    let mut h = a.wrapping_mul(0x9E3779B97F4A7C15) ^ b.wrapping_mul(0xC2B2AE3D27D4EB4F);
    h = (h ^ (h >> 31)).wrapping_mul(0xBF58476D1CE4E5B9);
    ((h ^ (h >> 29)) >> 11) as f64 / (1u64 << 53) as f64
}

/// Roofs reach a little past the outline on the map, and the sliver that sticks
/// out looks like a row of narrow trees to the laser. From the air it is pale or
/// grey, where a crown is dark and green. `away` is metres from the building.
fn eaves(away: f64, green: f64, light: f64) -> bool {
    (away <= 3.0 && light > 0.38 && green < 0.09) || (away <= 1.0 && green < 0.03)
}

/// Metres from a cell to the nearest building, if one is within three.
fn beside(marks: &Marks, c: u32, r: u32) -> f64 {
    let mut away = f64::INFINITY;
    for i in -6i64..=6 {
        for j in -6i64..=6 {
            if marks.get(c as i64 + j, r as i64 + i) {
                away = away.min((i as f64).hypot(j as f64) * marks.step);
            }
        }
    }
    away
}

fn blurred(source: &Raster<f32>, marks: &Marks) -> Raster<f32> {
    let kernel = [0.06f32, 0.24, 0.40, 0.24, 0.06];
    let (w, h) = (source.width, source.height);
    let mut first = Raster::<f32>::empty(source.west, source.north, source.step, w, h);
    first
        .data
        .par_chunks_mut(w)
        .enumerate()
        .for_each(|(r, row)| {
            for (c, out) in row.iter_mut().enumerate() {
                *out = (0..5)
                    .map(|k| {
                        let c = (c + k).saturating_sub(2).min(w - 1);
                        if marks.data[r * w + c] {
                            0.0
                        } else {
                            source.data[r * w + c] * kernel[k]
                        }
                    })
                    .sum();
            }
        });
    let mut second = Raster::<f32>::empty(source.west, source.north, source.step, w, h);
    second
        .data
        .par_chunks_mut(w)
        .enumerate()
        .for_each(|(r, row)| {
            for (c, out) in row.iter_mut().enumerate() {
                *out = (0..5)
                    .map(|k| first.data[(r + k).saturating_sub(2).min(h - 1) * w + c] * kernel[k])
                    .sum();
            }
        });
    second
}

#[allow(clippy::too_many_arguments)]
pub fn find(
    grid: &Grid,
    frame: &Frame,
    lambert_to_site: &dyn Fn(P2) -> P2,
    above: &Raster<f32>,
    terrain: &Raster<f32>,
    photo: &Raster<Rgb>,
    marks: &Marks,
    woods: &[Wood],
    lap: &Lap,
    base: f64,
) -> Vec<Tree> {
    let _ = frame;
    let soft = blurred(above, marks);
    let w = soft.width;
    // Peaks of the smoothed canopy.
    let mut peaks: Vec<(f32, u32, u32)> = (2..soft.height - 2)
        .into_par_iter()
        .flat_map_iter(|r| {
            let soft = &soft;
            (2..w - 2).filter_map(move |c| {
                let v = soft.data[r * w + c];
                let top = v > 1.1
                    && (-1i64..=1).all(|i| {
                        (-1i64..=1).all(|j| {
                            let o =
                                soft.data[(r as i64 + i) as usize * w + (c as i64 + j) as usize];
                            (i, j) == (0, 0) || o < v || (o == v && (i, j) > (0, 0))
                        })
                    });
                top.then_some((v, c as u32, r as u32))
            })
        })
        .collect();
    peaks.par_sort_by(|a, b| b.0.total_cmp(&a.0).then((a.1, a.2).cmp(&(b.1, b.2))));
    // The highest first; a lower peak inside a higher tree's crown is a branch.
    let mut taken: HashMap<(i32, i32), Vec<(f32, f32, f32)>> = HashMap::new();
    let mut kept: Vec<(f32, u32, u32)> = Vec::new();
    for (v, c, r) in peaks {
        let (x, y) = (c as f32 * 0.5, r as f32 * 0.5);
        let own = 1.1 + 0.115 * v;
        let cell = ((x / 8.0) as i32, (y / 8.0) as i32);
        let crowded = (-1..=1).any(|i| {
            (-1..=1).any(|j| {
                taken.get(&(cell.0 + i, cell.1 + j)).is_some_and(|list| {
                    list.iter()
                        .any(|&(a, b, reach)| (a - x).hypot(b - y) < reach.max(own))
                })
            })
        });
        if !crowded {
            taken.entry(cell).or_default().push((x, y, own));
            kept.push((v, c, r));
        }
    }
    println!("{} peaks", kept.len());
    let found: Vec<Tree> = {
        let near: Vec<(P2, f32, u32, u32)> = kept
            .iter()
            .map(|&(v, c, r)| {
                (
                    lambert_to_site(soft.centre(c as usize, r as usize)),
                    v,
                    c,
                    r,
                )
            })
            .collect();
        near.into_par_iter()
            .filter_map(|(place, v, c, r)| {
                grid.tile(place)?;
                let centre = soft.centre(c as usize, r as usize);
                let high = above.get(c as i64, r as i64).max(v) as f64;
                // Walk out eight ways until the crown ends or the next begins.
                let mut reach = 0.0;
                for k in 0..8 {
                    let (s, q) = (k as f64 * std::f64::consts::FRAC_PI_4).sin_cos();
                    let (mut d, mut low) = (0.5, v as f64);
                    while d < 8.0 {
                        let h = soft.at([centre[0] + q * d, centre[1] + s * d]) as f64;
                        if h < v as f64 * 0.55 || h > low + 0.35 {
                            break;
                        }
                        low = low.min(h);
                        d += 0.5;
                    }
                    reach += d / 8.0;
                }
                let mut colour = [0.0; 3];
                let mut count = 0.0;
                let n = (reach * 1.4) as i64;
                let (pc, pr) = photo.cell(centre);
                for i in -n..=n {
                    for j in -n..=n {
                        let p = photo.get(pc + i, pr + j);
                        for k in 0..3 {
                            colour[k] += p[k] as f64;
                        }
                        count += 1.0;
                    }
                }
                let colour = colour.map(|v| v / count);
                let sum: f64 = colour.iter().sum::<f64>().max(1.0);
                let green = (2.0 * colour[1] - colour[0] - colour[2]) / sum;
                let light = sum / 765.0;
                // Lamp posts, lorries and tents are neither green nor dark.
                if (green < 0.012 && light > 0.36)
                    || (high < 3.0 && green < 0.02)
                    || (high > 3.0 && reach < 0.9)
                    || high > 45.0
                {
                    return None;
                }
                if green < 0.09 && eaves(beside(marks, c, r), green, light) {
                    return None;
                }
                // Beside the road stand gantries, masts and fences: only what is
                // clearly a plant may grow there, and nothing on the road.
                let distance = lap.distance(place);
                if distance < 9.5 || (distance < 22.0 && green < 0.045) {
                    return None;
                }
                let seed = (c as u64) << 32 | r as u64;
                let wood = woods.iter().find(|w| w.holds(place));
                // Conifers look bluer and darker from the air than oaks do.
                let blue = colour[2] / colour[1].max(1.0);
                let share = match wood {
                    Some(w) => w.conifers + if blue > 0.86 { 0.06 } else { -0.03 },
                    None => {
                        if blue > 0.9 && light < 0.3 {
                            0.3
                        } else {
                            0.06
                        }
                    }
                };
                let conifer = chance(seed, 1) < share;
                let kind = if high < 3.2 {
                    SHRUB
                } else if conifer {
                    if chance(seed, 2) < if wood.is_some() { 0.06 } else { 0.5 } {
                        FIR
                    } else {
                        PINE
                    }
                } else {
                    BROAD
                };
                let wide = match kind {
                    SHRUB => reach.clamp(0.8, 3.0),
                    FIR => reach.clamp(high * 0.12, high * 0.24),
                    _ if wood.is_some_and(|w| w.poplars) => reach.clamp(high * 0.12, high * 0.2),
                    _ => reach.clamp(high * 0.18, high * 0.42),
                };
                Some(Tree {
                    place,
                    foot: terrain.smooth(centre) - base,
                    high,
                    wide,
                    kind,
                    colour,
                    distance,
                })
            })
            .collect()
    };
    println!("{} trees and shrubs", found.len());
    thin(found)
}

/// Keeps every tree by the road. Farther out some stand down and their
/// neighbours spread a little, so the wood stays as full.
fn thin(found: Vec<Tree>) -> Vec<Tree> {
    let share = |t: &Tree, reach: f64| {
        let small = if t.high < 3.2 {
            0.35
        } else if t.high < 6.0 {
            0.7
        } else {
            1.0
        };
        (small * (1.0 - (t.distance - 130.0) / reach))
            .clamp(if t.high < 3.2 { 0.02 } else { 0.12 }, 1.0)
    };
    let (mut low, mut high) = (100.0, 40_000.0);
    for _ in 0..30 {
        let middle: f64 = (low * high as f64).sqrt();
        if found.iter().map(|t| share(t, middle)).sum::<f64>() > MOST as f64 {
            high = middle
        } else {
            low = middle
        }
    }
    println!("woods thin out over {low:.0} m");
    found
        .into_iter()
        .enumerate()
        .filter_map(|(i, mut t)| {
            let p = share(&t, low);
            (chance(i as u64, 5) < p).then(|| {
                t.wide *= (1.0 / p.sqrt()).min(1.55);
                t
            })
        })
        .collect()
}

/// Columns for the site, tile by tile. Within a tile the order is a draw in
/// which big trees tend to come first: showing the first half shows a thinner
/// wood, not half a wood.
pub fn pack(grid: &Grid, trees: &[Tree], pack: &mut Builder) -> Vec<Run> {
    let mut mean = [[0.0; 4]; 4];
    for t in trees {
        let m = &mut mean[t.kind as usize];
        for k in 0..3 {
            m[k] += t.colour[k];
        }
        m[3] += 1.0;
    }
    println!(
        "broad {}, pine {}, fir {}, shrub {}",
        mean[0][3], mean[1][3], mean[2][3], mean[3][3]
    );
    let mut order: Vec<(usize, f64, &Tree)> = trees
        .iter()
        .enumerate()
        .filter_map(|(i, t)| {
            let size = t.high * t.wide;
            Some((
                grid.tile(t.place)?,
                -chance(i as u64, 9).powf(20.0 / size.max(1.0)),
                t,
            ))
        })
        .collect();
    order.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)));
    let mut runs = vec![Run::default(); crate::ground::COLUMNS * crate::ground::ROWS];
    let (mut x, mut z, mut y) = (vec![], vec![], vec![]);
    let (mut high, mut wide, mut kind) = (vec![], vec![], vec![]);
    // Red and blue as what they differ from green.
    let (mut red, mut green, mut blue) = (vec![], vec![], vec![]);
    for (i, (tile, _, t)) in order.iter().enumerate() {
        if runs[*tile].count == 0 {
            runs[*tile].start = i;
        }
        runs[*tile].count += 1;
        let corner = grid.corner(*tile);
        // Steps of 16 cm: finer than the scan, and coarse enough to pack.
        x.push(((t.place[0] - corner[0]) * 6.25) as u16);
        z.push(((t.place[1] - corner[1]) * 6.25) as u16);
        y.push(((t.foot + 100.0) * 6.25) as u16);
        high.push((t.high * 2.5).round().min(127.0) as u8);
        wide.push((t.wide * 10.0).round().min(127.0) as u8);
        kind.push(t.kind);
        let m = mean[t.kind as usize];
        let shade = [0, 1, 2].map(|k| {
            // 64 is the kind's own average.
            let ratio = t.colour[k] / (m[k] / m[3]);
            (64.0 * ratio.powf(0.8)).round().clamp(30.0, 115.0) as i8
        });
        green.push(shade[1] as u8);
        red.push(shade[0] - shade[1]);
        blue.push(shade[2] - shade[1]);
    }
    pack.put("x", &x).put("z", &z).put("y", &y);
    pack.put("high", &high)
        .put("wide", &wide)
        .put("kind", &kind);
    pack.put("red", &red)
        .put("green", &green)
        .put("blue", &blue);
    runs
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_roofs_edge_is_no_tree() {
        // Beside the pit straight's stand, as measured; then trees by a house.
        assert!(eaves(0.5, 0.042, 0.66));
        assert!(eaves(2.0, 0.019, 0.50));
        assert!(!eaves(1.5, 0.045, 0.28));
        assert!(!eaves(0.5, 0.060, 0.30));
        assert!(!eaves(f64::INFINITY, 0.02, 0.50));
    }

    #[test]
    fn the_nearest_building_is_measured() {
        let mut marks: Marks = Raster::empty(0.0, 0.0, 0.5, 20, 20);
        marks.data[10 * 20 + 14] = true;
        assert_eq!(beside(&marks, 10, 10), 2.0);
        assert_eq!(beside(&marks, 0, 0), f64::INFINITY);
    }
}
