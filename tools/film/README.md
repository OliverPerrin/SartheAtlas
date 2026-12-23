# The race film

Forty seconds of racing behind the home page's title: nine shots from the start at 16:00 to the
flag at 16:00, each at a real place on the circuit in the light of its own hours. The film's clock
drives the site's clock ([RaceFilm.tsx](../../src/components/RaceFilm.tsx)), and dragging that
clock winds the film.

| File | Does |
| --- | --- |
| `shots.py` | The nine shots: place, hours, cars, camera |
| `place.py` | The circuit around the camera, from the same model as the site (`public/data/twin`) |
| `dress.py` | Cars, sky, floodlights, boards, people's things |
| `drive.py` | How the cars move: line, drift, springs, wheels on the road, steering |
| `film.py` | Renders the frames of one shot |
| `grade.py` | Haze, glow, exposure and film look, from the rendered light |
| `encode.py` | The film as AV1, HEVC and H.264, wide and upright, and a still of each shot |
| `portraits.py`, `portraits_avif.py` | The studio pictures of all 62 entries (`public/studies`) |
| `laps.mjs`, `boards.py`, `export-car.js` | Make the assets below |
| `moon.py` | The site's moon, from NASA's maps |

## Assets

`film.py` wants a folder with these. None of it is in the repository.

- `laps.json`: `node tools/film/laps.mjs laps.json`, the cars' speeds from the site's lap model.
- `cars/`: the cars named in `shots.py`, such as `ferrari-50.glb`, saved from the browser with
  [export-car.js](export-car.js).
- `photo/`: every picture in `public/data/twin` as JPEG, because Blender does not read AVIF.
- `tex/`: `asphalt_track`, `grass_ground` and `gravel_ground_01` from
  [Poly Haven](https://polyhaven.com) (CC0).
- `trees.blend`: from [tools/scenery](../scenery/README.md).
- `font.ttf`: [Saira](https://fonts.google.com/specimen/Saira) (SIL Open Font License), and
  `boards.png`: `python tools/film/boards.py font.ttf boards.png`.

## Making it

```sh
Blender -b --factory-startup -P tools/film/film.py -- <assets> <light> --shot sunset --samples 36
python tools/film/grade.py <light> <pictures>
python tools/film/encode.py <pictures> public/film
```

Frames are 2560 by 1440 and take about 22 seconds on an M5, so the 972 of them take some six hours.
Frames that exist are skipped: stop and start as you like. `--frames 0,53,107 --scale 0.25` gives a
quick look at a shot. After changing a shot, check its still and its place in the upright picture
(`STILL` and `ACROSS` in `encode.py`), and keep the hours in `src/data/raceFilm.ts` the same as in
`shots.py` (the start is lit as at 16:20, though its clock begins at 16:00).

## How the cars move

The path of a car is its line round the lap at the lap model's speed. `drive.py` puts the car on it
the way a car sits on a road:

- The nose points a little into the corner, by what the tyres need for the cornering force.
- The body rolls outwards, squats and dives on springs. The road moves the wheels, and little of
  that reaches the body.
- Each wheel stands on the road under it, turns by the distance it covers, and the front pair
  steers by the radius of the corner.
- Cameras that ride along follow the path and not the springs, so the car moves in the picture.

The road itself is the laser scan with the gaps under its bridges closed (`decks` in
`tools/circuit-twin/src/lap.rs`).

## The studio pictures

```sh
Blender -b --factory-startup -P tools/film/portraits.py -- <cars> <pictures> ferrari-50 --views front,side,wide
python tools/film/portraits_avif.py <pictures> public/studies
```

`<cars>` holds the cars as saved by `export-car.js`. The side view has no floor, for lists.
