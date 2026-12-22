//! The downloaded tiles, laid side by side in Lambert-93.
use crate::geo::P2;
use rayon::prelude::*;
use serde::Deserialize;
use std::{fs, io, path::Path};

#[derive(Deserialize, Clone, Copy)]
pub struct Index {
    pub x0: i64,
    pub y0: i64,
    pub x1: i64,
    pub y1: i64,
    pub tile: i64,
    pub close: i64,
}

/// Row 0 is the north edge. `step` is the size of a pixel in metres.
pub struct Raster<T> {
    pub data: Vec<T>,
    pub width: usize,
    pub height: usize,
    pub west: f64,
    pub north: f64,
    pub step: f64,
}
impl<T: Copy + Send + Sync + Default> Raster<T> {
    pub fn empty(west: f64, north: f64, step: f64, width: usize, height: usize) -> Self {
        Raster {
            data: vec![T::default(); width * height],
            width,
            height,
            west,
            north,
            step,
        }
    }
    pub fn cell(&self, [x, y]: P2) -> (i64, i64) {
        (
            ((x - self.west) / self.step).floor() as i64,
            ((self.north - y) / self.step).floor() as i64,
        )
    }
    pub fn centre(&self, column: usize, row: usize) -> P2 {
        [
            self.west + (column as f64 + 0.5) * self.step,
            self.north - (row as f64 + 0.5) * self.step,
        ]
    }
    pub fn get(&self, column: i64, row: i64) -> T {
        let c = column.clamp(0, self.width as i64 - 1) as usize;
        let r = row.clamp(0, self.height as i64 - 1) as usize;
        self.data[r * self.width + c]
    }
    pub fn at(&self, p: P2) -> T {
        let (c, r) = self.cell(p);
        self.get(c, r)
    }
    fn mosaic(
        root: &Path,
        index: Index,
        kind: &str,
        size: i64,
        pixels: usize,
        load: impl Fn(&Path) -> io::Result<Vec<T>> + Sync,
    ) -> io::Result<Self> {
        // Tiles are counted from the south-west corner; the last may stick out.
        let across = ((index.x1 - index.x0 + size - 1) / size) as usize;
        let down = ((index.y1 - index.y0 + size - 1) / size) as usize;
        let north = index.y0 + down as i64 * size;
        let mut all = Raster::empty(
            index.x0 as f64,
            north as f64,
            size as f64 / pixels as f64,
            across * pixels,
            down * pixels,
        );
        let width = all.width;
        all.data
            .par_chunks_mut(width * pixels)
            .enumerate()
            .try_for_each(|(row, band)| {
                for column in 0..across {
                    let x = index.x0 + column as i64 * size;
                    let y = north - (row as i64 + 1) * size;
                    let extension = if kind == "photo" || kind == "close" {
                        "png"
                    } else {
                        "f32"
                    };
                    let path = root.join(format!("{kind}-{x}-{y}.{extension}"));
                    if !path.exists() {
                        continue;
                    }
                    let tile = load(&path)?;
                    if tile.len() != pixels * pixels {
                        return Err(io::Error::other(format!("{path:?}: {} pixels", tile.len())));
                    }
                    for r in 0..pixels {
                        band[r * width + column * pixels..][..pixels]
                            .copy_from_slice(&tile[r * pixels..][..pixels]);
                    }
                }
                Ok(())
            })?;
        Ok(all)
    }
}
impl Raster<f32> {
    pub fn heights(root: &Path, index: Index, kind: &str, pixels: usize) -> io::Result<Self> {
        Raster::mosaic(root, index, kind, index.tile, pixels, |path| {
            Ok(fs::read(path)?
                .chunks_exact(4)
                .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]]))
                .map(|v| if v.is_finite() && v > -100.0 { v } else { 0.0 })
                .collect())
        })
    }
    pub fn smooth(&self, [x, y]: P2) -> f64 {
        let c = (x - self.west) / self.step - 0.5;
        let r = (self.north - y) / self.step - 0.5;
        let (ci, ri) = (c.floor(), r.floor());
        let (u, v) = (c - ci, r - ri);
        let g = |i: i64, j: i64| self.get(ci as i64 + i, ri as i64 + j) as f64;
        (g(0, 0) * (1.0 - u) + g(1, 0) * u) * (1.0 - v) + (g(0, 1) * (1.0 - u) + g(1, 1) * u) * v
    }
}
pub type Rgb = [u8; 3];
impl Raster<Rgb> {
    pub fn photo(root: &Path, index: Index, close: bool) -> io::Result<Self> {
        let (kind, size) = if close {
            ("close", index.close)
        } else {
            ("photo", index.tile)
        };
        Raster::mosaic(root, index, kind, size, 1000, read_png)
    }
    /// The one coarse picture of everything around, `side` metres square.
    pub fn around(root: &Path, index: Index, side: f64) -> io::Result<Self> {
        let (data, width) = read_picture(&root.join("around.png"))?;
        let west = (index.x0 + index.x1) as f64 / 2.0 - side / 2.0;
        let north = (index.y0 + index.y1) as f64 / 2.0 + side / 2.0;
        Ok(Raster {
            height: data.len() / width,
            data,
            width,
            west,
            north,
            step: side / width as f64,
        })
    }
    /// Linear light would be right; the difference is invisible here.
    pub fn smooth(&self, [x, y]: P2) -> [f32; 3] {
        let c = (x - self.west) / self.step - 0.5;
        let r = (self.north - y) / self.step - 0.5;
        let (ci, ri) = (c.floor(), r.floor());
        let (u, v) = ((c - ci) as f32, (r - ri) as f32);
        let mut out = [0f32; 3];
        for (i, j, w) in [
            (0, 0, (1.0 - u) * (1.0 - v)),
            (1, 0, u * (1.0 - v)),
            (0, 1, (1.0 - u) * v),
            (1, 1, u * v),
        ] {
            let p = self.get(ci as i64 + i, ri as i64 + j);
            for k in 0..3 {
                out[k] += p[k] as f32 * w;
            }
        }
        out
    }
}

fn read_png(path: &Path) -> io::Result<Vec<Rgb>> {
    Ok(read_picture(path)?.0)
}

/// The pixels and the width of a picture.
pub fn read_picture(path: &Path) -> io::Result<(Vec<Rgb>, usize)> {
    let mut decoder = png::Decoder::new(io::BufReader::new(fs::File::open(path)?));
    decoder.set_transformations(png::Transformations::normalize_to_color8());
    let mut reader = decoder.read_info()?;
    let mut buffer = vec![0; reader.output_buffer_size()];
    let info = reader.next_frame(&mut buffer)?;
    let channels = info.color_type.samples();
    let pixels = buffer[..info.buffer_size()]
        .chunks_exact(channels)
        .map(|p| {
            if channels >= 3 {
                [p[0], p[1], p[2]]
            } else {
                [p[0]; 3]
            }
        })
        .collect();
    Ok((pixels, info.width as usize))
}
