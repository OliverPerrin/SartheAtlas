//! What the site downloads: gzipped columns of numbers, and one manifest that
//! says where each column lies. The manifest's types are written out as
//! TypeScript, so both sides agree by construction.
use flate2::{Compression, write::GzEncoder};
use serde::Serialize;
use std::{collections::BTreeMap, fs, io, io::Write, path::Path};
use ts_rs::TS;

#[derive(Serialize, TS, Clone, Copy)]
#[serde(rename_all = "lowercase")]
pub enum Kind {
    U8,
    I8,
    U16,
    I16,
    U32,
    F32,
}

/// One column: `count` numbers of `kind`, `offset` bytes into the file.
#[derive(Serialize, TS, Clone)]
pub struct Column {
    pub kind: Kind,
    #[ts(type = "number")]
    pub offset: usize,
    #[ts(type = "number")]
    pub count: usize,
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

#[derive(Default)]
pub struct Builder {
    bytes: Vec<u8>,
    columns: BTreeMap<String, Column>,
}
macro_rules! column {
    ($name:ident, $type:ty, $kind:expr) => {
        pub fn $name(&mut self, name: &str, values: &[$type]) -> &mut Self {
            self.push(
                name,
                $kind,
                values.len(),
                values.iter().flat_map(|v| v.to_le_bytes()),
            )
        }
    };
}
impl Builder {
    fn push(
        &mut self,
        name: &str,
        kind: Kind,
        count: usize,
        bytes: impl Iterator<Item = u8>,
    ) -> &mut Self {
        while self.bytes.len() % 4 != 0 {
            self.bytes.push(0);
        }
        self.columns.insert(
            name.into(),
            Column {
                kind,
                offset: self.bytes.len(),
                count,
            },
        );
        self.bytes.extend(bytes);
        self
    }
    column!(u8, u8, Kind::U8);
    column!(i8, i8, Kind::I8);
    column!(u16, u16, Kind::U16);
    column!(i16, i16, Kind::I16);
    column!(u32, u32, Kind::U32);
    column!(f32, f32, Kind::F32);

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
