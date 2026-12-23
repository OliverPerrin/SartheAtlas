# Trees, walls and grain

Pictures for the circuit model, rendered in Blender from [Poly Haven](https://polyhaven.com)
assets (CC0). Download these by hand into one folder, each in a folder of its own name:
`pine_tree_01`, `fir_tree_01`, `tree_small_02`, `asphalt_track`, `grass_ground`, `gravel_ground_01`
and the textures named in `facades.py`.

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P tools/scenery/trees.py -- <poly haven folder> trees.blend
$B -b --factory-startup -P tools/scenery/impostors.py -- trees.blend <EXR folder>
python tools/scenery/atlas.py <EXR folder> <PNG folder>       # numpy, Pillow, OpenEXR
$B -b --factory-startup -P tools/scenery/facades.py -- <poly haven folder> <PNG folder>
python tools/scenery/grain.py <poly haven folder> <PNG folder>
npm run twin:build -- sheets <PNG folder>
```

`trees.py` grows the broadleaved trees branch by branch and takes the conifers from Poly Haven.
Close to the road the site draws each tree as crossed pictures taken from the side; farther away
as one picture that turns with the eye. Both carry normals, so they are lit by the site's own sun.
