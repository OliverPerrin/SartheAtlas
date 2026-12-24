# The race film

Sixty-seven seconds of racing behind the home page's title: fifteen shots from the start at 16:00 to
the flag at 16:00, dry and wet, each at a real place on the circuit in the light of its own hours. The
film's clock drives the site's clock ([RaceFilm.tsx](../../src/components/RaceFilm.tsx)), and dragging
that clock winds the film.

| File | Does |
| --- | --- |
| `shots.py` | The fifteen shots: place, hours, cars, camera |
| `place.py` | The circuit around the camera, from the same model as the site (`public/data/twin`) |
| `dress.py` | Cars, sky, floodlights, boards, people's things |
| `drive.py` | How the cars move: line, drift, springs, wheels on the road, steering |
| `film.py` | Renders the frames of one shot |
| `grade.py` | Haze, glow, exposure and film look, from the rendered light |
| `wet.py`, `spray/` | Rain: the water cars throw up, and water on a windscreen |
| `cockpit.py`, `driver.py`, `wheel.py`, `dials.py` | The onboard shot: the 499P's cabin, the driver, the steering wheel, and what its displays, mirror and notes show |
| `people.py` | Spectators, marshals and a recovery truck |
| `sound.py` | The film's sound, made from the cars' own speeds and places |
| `graphics.py` | What the captions on the page say (`src/data/filmGraphics.json`) |
| `holes.py`, `lamps.py`, `seams.py` | Look for faults in the spray, by day and by lamplight, and take one kind out |
| `bench.py` | Which render settings save time, and whether the picture pays for it |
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

Frames are 2560 by 1440. On an M5 a dry one takes about 30 seconds and a wet one 60 to 100, so the
1,620 of them take a day and a night. Frames that exist are skipped: stop and start as you like.

`--frames 0,53,107 --scale 0.25` gives a quick look at a shot, and is worth its minute: at 200 km/h a
car fills the picture of a camera beside the road for two or three frames, and only a test shows how
empty the rest is. After changing a shot, check its still and its place in the upright picture (`STILL`
and `ACROSS` in `encode.py`), and keep the hours in `src/data/raceFilm.ts` close to those in `shots.py`.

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

## How the rain works

The spray is not painted on. [spray](spray/src/main.rs) works out the air along the stretch of road the
shot shows, in steps of a ninety-sixth of a second: each car drags air along, its wing and floor throw
it up, and the tyres put water in it. Heavy drops leave the tyres in arcs of their own. So a second car
drives through the first one's cloud, and lamps vanish and come back because there really is water
between. Two grids work together, one along the whole road (30 cm) and a fine one around each car seen
from near (10 cm). A shot takes about two minutes, once; `film.py` keeps the result in `<assets>/spray`.

```sh
cargo build --release --manifest-path tools/film/spray/Cargo.toml   # before the first wet shot
```

Five things that cost a day to find out:

- Blender 5.3 on Metal leaves wrong samples (plus or minus 60,000) in clouds, which the denoiser turns
  into green blobs. `film.py` therefore marches through volumes the older way, and `grade.py` names any
  frame that still holds light that cannot be.
- The grids fit together like bricks. Where two faces lay in exactly the same place, a ray that left one
  cloud never got into the next, and a hard-edged piece was missing. `wet.py` keeps them a few
  millimetres apart, and `holes.py` finds such frames. It takes the light to be even, so it cries wolf
  where headlights do the lighting; `lamps.py` judges those shots.
- In the dark the same clouds leave a faint upright line where a ray crosses one more of them than its
  neighbour: the light comes out a little brighter, though the water is the same. `seams.py` finds the
  line by its grain and `grade.py` takes it out of the shots that ask for it (`"seams"`).
- Rags in the cloud belong in the water's data. As noise in the material they were worked out at every
  step of every ray and made a frame a third slower.
- Fewer samples, no light tree or fewer bounces all look fine at first sight. `bench.py` measures each
  against a render with eight times the samples.

## The view from inside

The onboard shot looks out of a 499P from the place where the race's own camera sits, behind the
driver's right ear. `cockpit.py` is laid out for that one camera: its place, turn and lens stand in both
`cockpit.py` and `shots.py`. `dials.py` draws the display on the wheel for each frame from the film's own
speeds, and the mirror shows what a camera on the roof sees, which is rendered first. So after any change
to that shot:

```sh
Blender -b --factory-startup -P tools/film/film.py -- <assets> <cues> --shot screen --cues
python tools/film/dials.py <cues>/cues-screen.json <assets>
Blender -b --factory-startup -P tools/film/film.py -- <assets> <rear> --shot screen --rear --samples 24
python tools/film/dials.py --rear <rear> <assets>/dials/screen
```

Never start the Python inside Blender.app by itself. It leaves cache files in the app, its signature no
longer holds, and at its next check macOS calls Blender damaged and offers to put it in the Trash.

## The studio pictures

```sh
Blender -b --factory-startup -P tools/film/portraits.py -- <cars> <pictures> ferrari-50 --views front,side,wide
python tools/film/portraits_avif.py <pictures> public/studies
```

`<cars>` holds the cars as saved by `export-car.js`. The side view has no floor, for lists.
