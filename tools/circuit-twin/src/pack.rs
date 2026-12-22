//! What the site downloads: gzipped columns of numbers, and one manifest that
//! says where each column lies. The manifest's types are written out as
//! TypeScript, so both sides agree by construction.
use flate2::{Compression, write::GzEncoder};
use serde::Serialize;
use std::{
    collections::{BTreeMap, HashMap},
    fs,
    hash::Hash,
    io,
    io::Write,
    path::Path,
};
use ts_rs::TS;

#[derive(Serialize, TS, Clone, Copy)]
#[serde(rename_all = "lowercase")]
pub enum Kind {
    U8,
    I8,
    U16,
    I16,
    F32,
}

/// One column: `count` numbers of `kind`, `offset` bytes into the file. First come
/// the low bytes of them all, then the next, because like packs well with like.
#[derive(Serialize, TS, Clone)]
pub struct Column {
    pub kind: Kind,
    #[ts(type = "number")]
    pub offset: usize,
    #[ts(type = "number")]
    pub count: usize,
    /// Above 0: differences from the number that many places before, folded so
    /// that small ones of either sign are small.
    #[ts(type = "number")]
    pub steps: usize,
}

#[derive(Serialize, TS, Clone)]
pub struct Pack {
    pub file: String,
    /// Bytes once unpacked.
    #[ts(type = "number")]
    pub bytes: usize,
    pub columns: BTreeMap<String, Column>,
}

/// A run of rows that belongs to one ground tile.
#[derive(Serialize, TS, Clone, Copy, Default)]
pub struct Run {
    #[ts(type = "number")]
    pub start: usize,
    #[ts(type = "number")]
    pub count: usize,
}

#[derive(Serialize, TS)]
pub struct Tiles {
    /// West and north edges, metres in the site's frame.
    pub west: f64,
    pub north: f64,
    /// Size of one tile.
    pub width: f64,
    pub depth: f64,
    #[ts(type = "number")]
    pub columns: usize,
    #[ts(type = "number")]
    pub rows: usize,
    /// Ground cells along one side of a tile.
    #[ts(type = "number")]
    pub cells: usize,
    /// Tiles that also have a sharp photograph.
    #[ts(type = "Array<number>")]
    pub sharp: Vec<usize>,
}

#[derive(Serialize, TS)]
pub struct Lap {
    /// The road in this many equal lengths, each with its own photograph.
    #[ts(type = "number")]
    pub parts: usize,
    #[ts(type = "number")]
    pub stations: usize,
    /// Metres round the lap.
    pub length: f64,
    /// Metres to each side of the lap, left negative, one per lateral column.
    pub across: Vec<f64>,
    /// Half the width the photograph covers.
    pub half: f64,
}

#[derive(Serialize, TS)]
pub struct Twin {
    /// The height everything is measured from, as in the lap's own profile.
    pub base: f64,
    pub tiles: Tiles,
    pub lap: Lap,
    pub tree_runs: Vec<Run>,
    /// First index and index count for each tile's buildings.
    pub building_runs: Vec<Run>,
    /// First corner and corner count for each tile's buildings.
    pub corner_runs: Vec<Run>,
    pub ground: Pack,
    pub road: Pack,
    pub trees: Pack,
    pub buildings: Pack,
}

/// A number a column can hold, as its bits.
pub trait Cell: Copy {
    const KIND: Kind;
    const BYTES: usize;
    fn bits(self) -> u32;
}
macro_rules! cell {
    ($($type:ty, $kind:expr, $bits:expr;)*) => {$(
        impl Cell for $type {
            const KIND: Kind = $kind;
            const BYTES: usize = size_of::<$type>();
            fn bits(self) -> u32 {
                $bits(self)
            }
        }
    )*};
}
cell! {
    u8, Kind::U8, u32::from;
    i8, Kind::I8, |v| v as u8 as u32;
    u16, Kind::U16, u32::from;
    f32, Kind::F32, f32::to_bits;
    i16, Kind::I16, |v| v as u16 as u32;
}

/// Small numbers of either sign as small numbers: 0, -1, 1, -2, 2 …
pub fn folded(v: i32) -> u32 {
    ((v << 1) ^ (v >> 31)) as u32
}

/// For each key, how many places back it was last seen (0: not within reach),
/// and the places of those that were not seen.
pub fn repeats<K: Eq + Hash>(keys: impl Iterator<Item = K>) -> (Vec<u8>, Vec<usize>) {
    let (mut last, mut back, mut fresh) = (HashMap::new(), vec![], vec![]);
    for (i, key) in keys.enumerate() {
        let gone = last.insert(key, i).map_or(0, |j| i - j);
        back.push(if gone < 256 { gone as u8 } else { 0 });
        if back[i] == 0 {
            fresh.push(i);
        }
    }
    (back, fresh)
}

#[derive(Default)]
pub struct Builder {
    bytes: Vec<u8>,
    columns: BTreeMap<String, Column>,
}
impl Builder {
    pub fn put<T: Cell>(&mut self, name: &str, values: &[T]) -> &mut Self {
        self.steps(name, values, 0)
    }

    /// Stores each number as its difference from the one `steps` before it.
    pub fn steps<T: Cell>(&mut self, name: &str, values: &[T], steps: usize) -> &mut Self {
        let away = 32 - 8 * T::BYTES as u32;
        let cells: Vec<u32> = (0..values.len())
            .map(|i| match steps {
                0 => values[i].bits(),
                _ => {
                    let before = if i < steps {
                        0
                    } else {
                        values[i - steps].bits()
                    };
                    // Wraps at the width of the number, as reading it back does.
                    folded((values[i].bits().wrapping_sub(before) << away) as i32 >> away)
                }
            })
            .collect();
        self.columns.insert(
            name.into(),
            Column {
                kind: T::KIND,
                offset: self.bytes.len(),
                count: values.len(),
                steps,
            },
        );
        for byte in 0..T::BYTES {
            self.bytes
                .extend(cells.iter().map(|c| (c >> (8 * byte)) as u8));
        }
        self
    }

    pub fn write(&mut self, folder: &Path, name: &str) -> io::Result<Pack> {
        let mut gzip = GzEncoder::new(Vec::new(), Compression::best());
        gzip.write_all(&self.bytes)?;
        let packed = gzip.finish()?;
        fs::write(folder.join(name), &packed)?;
        println!(
            "{name}: {} KB, {} KB unpacked",
            packed.len() / 1000,
            self.bytes.len() / 1000
        );
        Ok(Pack {
            file: name.into(),
            bytes: self.bytes.len(),
            columns: std::mem::take(&mut self.columns),
        })
    }
}

pub fn typescript() -> String {
    let mut out = String::from("// Written by tools/circuit-twin. Do not edit by hand.\n");
    for decl in [
        Kind::decl(),
        Column::decl(),
        Pack::decl(),
        Run::decl(),
        Tiles::decl(),
        Lap::decl(),
        Twin::decl(),
    ] {
        out += &format!("export {decl}\n");
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn differences_fold_and_wrap() {
        assert_eq!([0, -1, 1, -2, 2].map(folded), [0, 1, 2, 3, 4]);
        let mut pack = Builder::default();
        pack.steps("a", &[5u8, 3, 250, 2], 1);
        // +5, -2, -9 (3 to 250 the short way), +8
        assert_eq!(pack.bytes, [10, 3, 17, 16]);
        pack.put("b", &[0x0102u16, 0x0304]);
        assert_eq!(pack.bytes[4..], [2, 4, 1, 3]);
    }

    #[test]
    fn repeats_point_back() {
        let (back, fresh) = repeats("abcab".chars());
        assert_eq!((back, fresh), (vec![0, 0, 0, 3, 3], vec![0, 1, 2]));
    }
}
