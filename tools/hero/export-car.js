// Saves the car on screen, as the page dresses it, for scene.py.
//
// Run `npm run dev`, open a car with an entry (?page=car&car=ferrari&entry=50),
// wait for it to appear, then paste this into the browser's console. It
// downloads ferrari-50.glb. Works on the dev server only: it borrows the
// page's own copies of three.js and of the car.
(async () => {
  const loaded = performance.getEntriesByType("resource").map((entry) => entry.name);
  const fiber = await import(loaded.find((url) => /deps\/@react-three_fiber\.js/.test(url)));
  const THREE = await import(loaded.find((url) => /deps\/three\.js/.test(url)));
  const { loadCarMesh } = await import("/src/three/carGlb.ts");
  const { GLTFExporter } = await import("/node_modules/three/examples/jsm/exporters/GLTFExporter.js");
  const query = new URLSearchParams(location.search);
  const car = query.get("car"),
    entry = query.get("entry");

  // Only the bodywork and the cabin: nothing underneath shows from outside.
  const names = new Map();
  for (const file of ["", ".cabin"])
    for (const [name, geometry] of Object.entries((await loadCarMesh(`/models/${car}${file}.glb`)) ?? {}))
      names.set(geometry, name);

  const { scene } = [...fiber._roots.values()][0].store.getState();
  scene.updateMatrixWorld(true);
  const out = new THREE.Scene(),
    looks = new Map();
  scene.traverse((mesh) => {
    const name = mesh.isMesh && names.get(mesh.geometry);
    if (!name) return;
    // scene.py gives each part a Blender material by this name.
    const part = name.split("/").pop(),
      from = mesh.material;
    const map = ["shell", "sidewall", "screen", "number"].includes(part) ? from.map : null;
    const key = `${part}${map?.uuid ?? ""}#${from.color.getHexString()}`;
    if (!looks.has(key))
      looks.set(
        key,
        new THREE.MeshStandardMaterial({
          name: part,
          color: from.color.clone(),
          metalness: from.metalness,
          roughness: from.roughness,
          map,
          side: THREE.DoubleSide,
        }),
      );
    const geometry = new THREE.BufferGeometry();
    for (const attribute of ["position", "normal", "uv"])
      if (mesh.geometry.getAttribute(attribute)) geometry.setAttribute(attribute, mesh.geometry.getAttribute(attribute));
    geometry.setIndex(mesh.geometry.index);
    const copy = new THREE.Mesh(geometry, looks.get(key));
    copy.name = name.replace("/", "__");
    mesh.matrixWorld.decompose(copy.position, copy.quaternion, copy.scale);
    out.add(copy);
  });
  const data = await new GLTFExporter().parseAsync(out, { binary: true, maxTextureSize: 4096 });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([data], { type: "model/gltf-binary" }));
  link.download = `${car}-${entry}.glb`;
  link.click();
  console.log(`${link.download}: ${out.children.length} parts, ${(data.byteLength / 1e6).toFixed(1)} MB`);
})();
