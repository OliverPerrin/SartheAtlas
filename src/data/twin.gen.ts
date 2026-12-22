// Written by tools/circuit-twin. Do not edit by hand.
export type Kind = "u8" | "i8" | "u16" | "i16" | "f32";
export type Column = { kind: Kind, offset: number, count: number, 
/**
 * Above 0: differences from the number that many places before, folded so
 * that small ones of either sign are small.
 */
steps: number, };
export type Pack = { file: string, 
/**
 * Bytes once unpacked.
 */
bytes: number, columns: { [key in string]?: Column }, };
export type Run = { start: number, count: number, };
export type Tiles = { 
/**
 * West and north edges, metres in the site's frame.
 */
west: number, north: number, 
/**
 * Size of one tile.
 */
width: number, depth: number, columns: number, rows: number, 
/**
 * Ground cells along one side of a tile.
 */
cells: number, 
/**
 * Tiles that also have a sharp photograph.
 */
sharp: Array<number>, };
export type Lap = { 
/**
 * The road in this many equal lengths, each with its own photograph.
 */
parts: number, stations: number, 
/**
 * Metres round the lap.
 */
length: number, 
/**
 * Metres to each side of the lap, left negative, one per lateral column.
 */
across: Array<number>, 
/**
 * Half the width the photograph covers.
 */
half: number, };
export type Twin = { 
/**
 * The height everything is measured from, as in the lap's own profile.
 */
base: number, tiles: Tiles, lap: Lap, tree_runs: Array<Run>, 
/**
 * First index and index count for each tile's buildings.
 */
building_runs: Array<Run>, 
/**
 * First corner and corner count for each tile's buildings.
 */
corner_runs: Array<Run>, ground: Pack, road: Pack, trees: Pack, buildings: Pack, };
