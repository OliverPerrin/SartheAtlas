# The home page's picture

One frame of a made-up piece of track, rendered once for every light in it: each
position of the sun, the sky from three sides, the floodlights, the cars' lamps. The
page adds them up in a shader for whatever hour it is
([HeroScene.tsx](../../src/components/HeroScene.tsx)), so the light moves smoothly
through the 24 hours without any 3D on the home page.

The sky, sun, moon and stars are not in the renders. The page draws them, from
[sky.ts](../../src/data/sky.ts).

To make the files in `public/hero` again, with Blender 5.3:

1. Save the three cars, `ferrari-50`, `oreca-25` and `mclaren-10`, into one folder with
   [export-car.js](export-car.js).
2. Render every light, once for wide screens and once for upright ones:
   ```sh
   Blender -b -P tools/hero/scene.py -- <cars> <renders> --frame wide --font Saira.ttf
   Blender -b -P tools/hero/scene.py -- <cars> <renders> --frame tall --font Saira.ttf
   ```
   The font is [Saira](https://fonts.google.com/specimen/Saira) (SIL Open Font
   License), for the lettering on the bridge.
3. Pack them and save them as AVIF. Quality 66 is enough, 80 for the matte:
   ```sh
   Blender -b -P tools/hero/pack.py -- <renders> <png> wide tall
   ```
4. The moon comes from NASA's maps, linked in [moon.py](moon.py).

The four stills per frame (`wide-day.avif` and so on) are pictures of the finished scene
taken from the page. They show first, and stay when WebGL is not available.
