//! Turns the national laser scan, photographs and maps of the circuit into the
//! files the site draws it from.
//!
//!   node tools/circuit-twin/fetch.mjs     # once, about 1.6 GB into cache/
//!   cargo run --release --manifest-path tools/circuit-twin/Cargo.toml
mod buildings;
mod geo;
mod ground;
mod lap;
mod pack;
mod raster;
mod trees;

use geo::*;
use raster::*;
use serde::Deserialize;
use serde_json::Value;
use std::{error::Error, fs, path::Path, time::Instant};

#[derive(Deserialize)]
struct Track {
    origin: [f64; 2],
    points: Vec<P2>,
    cum: Vec<f64>,
    length: f64,
    base: f64,
    #[serde(rename = "box")]
    bounds: [f64; 4],
}

/// Every polygon of a GeoJSON file, in the site's metres.
fn polygons(path: &Path, frame: &Frame) -> Result<Vec<(Vec<Vec<P2>>, Value)>, Box<dyn Error>> {
    let mut data: Value = serde_json::from_slice(&fs::read(path)?)?;
    let mut out = Vec::new();
    for feature in data["features"].as_array_mut().ok_or("no features")? {
        let shape = feature["geometry"]["coordinates"].take();
        let many = if feature["geometry"]["type"] == "MultiPolygon" {
            shape
        } else {
            Value::Array(vec![shape])
        };
        for polygon in many.as_array().into_iter().flatten() {
            let rings: Vec<Vec<P2>> = polygon
                .as_array()
                .into_iter()
                .flatten()
                .map(|ring| {
                    let mut ring: Vec<P2> = ring
                        .as_array()
                        .into_iter()
                        .flatten()
                        .filter_map(|p| Some(frame.project(p[0].as_f64()?, p[1].as_f64()?)))
                        .collect();
                    ring.pop();
                    ring
                })
                .filter(|r| r.len() > 2)
                .collect();
            if !rings.is_empty() {
                out.push((rings, feature["properties"].clone()));
            }
        }
    }
    Ok(out)
}

/// `sheets <folder>`: the tree and wall sheets made by tools/scenery, as AVIF.
fn sheets(from: &Path, folder: &Path) -> Result<(), Box<dyn Error>> {
    for (name, quality, halve) in [
        ("trees-far-colour", 78.0, false),
        ("trees-far-shape", 84.0, false),
        ("trees-side-colour", 74.0, true),
        ("trees-side-shape", 80.0, true),
        ("facades-colour", 80.0, false),
        ("facades-glow", 70.0, false),
        ("grain", 60.0, false),
    ] {
        let (pixels, width) = raster::read_picture(&from.join(format!("{name}.png")))?;
        let bytes = ground::encode(&pixels, width, quality, 4);
        println!("{name}: {} KB", bytes.len() / 1000);
        fs::write(folder.join(format!("{name}.avif")), bytes)?;
        if halve {
            let small: Vec<[u8; 3]> = (0..pixels.len() / width / 2)
                .flat_map(|r| (0..width / 2).map(move |c| (r, c)))
                .map(|(r, c)| {
                    [0, 1, 2].map(|k| {
                        let at =
                            |i: usize, j: usize| pixels[(r * 2 + i) * width + c * 2 + j][k] as u16;
                        ((at(0, 0) + at(0, 1) + at(1, 0) + at(1, 1) + 2) / 4) as u8
                    })
                })
                .collect();
            let bytes = ground::encode(&small, width / 2, quality, 4);
            println!("{name}-small: {} KB", bytes.len() / 1000);
            fs::write(folder.join(format!("{name}-small.avif")), bytes)?;
        }
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let tool = Path::new(env!("CARGO_MANIFEST_DIR"));
    let (cache, site) = (tool.join("cache"), tool.join("../.."));
    let folder = site.join("public/data/twin");
    fs::create_dir_all(&folder)?;
    let only: Vec<String> = std::env::args().skip(1).collect();
    if let [command, from] = &only[..]
        && command == "sheets"
    {
        return sheets(Path::new(from), &folder);
    }
    let wants = |name: &str| only.is_empty() || only.iter().any(|o| o == name);
    let clock = Instant::now();
    let step = |what: &str| println!("[{:5.1} s] {what}", clock.elapsed().as_secs_f64());

    let index: Index = serde_json::from_slice(&fs::read(cache.join("index.json"))?)?;
    let track: Track = serde_json::from_slice(&fs::read(cache.join("track.json"))?)?;
    let frame = Frame::new(track.origin[0], track.origin[1]);
    let base = track.base;
    let grid = ground::Grid::new(track.bounds);
    let lap = lap::Lap::new(track.points, track.cum, track.length);
    let site_of = |p: P2| frame.site(p);

    let above = Raster::heights(&cache, index, "mnh", 1000)?;
    let surface = Raster::heights(&cache, index, "mns", 1000)?;
    let terrain = Raster::heights(&cache, index, "mnt", 500)?;
    let photo = Raster::photo(&cache, index, false)?;
    let close = Raster::photo(&cache, index, true)?;
    step("rasters read");

    let prints: Vec<buildings::Footprint> = polygons(&cache.join("buildings.geojson"), &frame)?
        .into_iter()
        .filter(|(rings, _)| grid.tile(rings[0][0]).is_some())
        .map(|(rings, p)| buildings::Footprint {
            rings,
            usage: p["usage"].as_str().unwrap_or("").into(),
            nature: p["type"].as_str().unwrap_or("").into(),
            height: p["height"].as_f64().unwrap_or(3.0),
        })
        .collect();
    let woods: Vec<trees::Wood> = polygons(&cache.join("woods.geojson"), &frame)?
        .into_iter()
        .map(|(rings, p)| trees::Wood::new(rings, p["tfv"].as_str().unwrap_or("")))
        .collect();
    let (marks, found) = buildings::mark(
        &prints, &frame, &site_of, &above, &surface, &photo, &lap, base,
    );
    step("buildings marked");

    let mut pack = pack::Builder::default();
    pack.i16(
        "height",
        &ground::heights(&grid, &frame, &terrain, &lap, base),
    );
    let ground = pack.write(&folder, "ground.bin")?;
    let mut pack = pack::Builder::default();
    lap::build(&lap, &frame, &terrain, &above, &close, base, &mut pack);
    let road = pack.write(&folder, "road.bin")?;
    step("ground and road");

    let wood = trees::find(
        &grid, &frame, &site_of, &above, &terrain, &photo, &marks, &woods, &lap, base,
    );
    let mut pack = pack::Builder::default();
    let tree_runs = trees::pack(&grid, &wood, &mut pack);
    let trees = pack.write(&folder, "trees.bin")?;
    step("trees");

    let mut pack = pack::Builder::default();
    let (building_runs, corner_runs) = buildings::build(
        &grid, &frame, &surface, &terrain, &lap, &prints, &found, base, &mut pack,
    );
    let buildings = pack.write(&folder, "buildings.bin")?;
    step("buildings");

    let sharp = if wants("photographs") {
        lap::photographs(&lap, &frame, &close, &photo, &folder)?;
        ground::around(
            &grid,
            &frame,
            &photo,
            &Raster::around(&cache, index, 24_000.0)?,
            &folder,
        )?;
        ground::photographs(&grid, &frame, &photo, &lap, &folder)?
    } else {
        let old: Value = serde_json::from_slice(&fs::read(folder.join("twin.json"))?)?;
        serde_json::from_value(old["tiles"]["sharp"].clone())?
    };
    step("photographs");

    let twin = pack::Twin {
        base,
        tiles: ground::tiles(&grid, sharp),
        lap: pack::Lap {
            parts: lap::PARTS,
            stations: lap::STATIONS,
            length: lap.length,
            across: lap::ACROSS.to_vec(),
            half: lap::HALF,
        },
        tree_runs,
        building_runs,
        corner_runs,
        ground,
        road,
        trees,
        buildings,
    };
    fs::write(folder.join("twin.json"), serde_json::to_string(&twin)?)?;
    fs::write(site.join("src/data/twin.gen.ts"), pack::typescript())?;
    step("done");
    Ok(())
}
