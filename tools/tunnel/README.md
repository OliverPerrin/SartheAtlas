# Model wind tunnel

An offline, CPU-only calculation for the study cars. The viewer fetches just the selected car’s compressed result when its tunnel opens. The smoke gives direction and relative speed. The blue and amber map compares pressure with the incoming air.

## Reproduce

From the site root, with the site’s Node dependencies installed, Rust and Cargo available, and the exterior files in place, run on macOS

```sh
/bin/bash tools/tunnel/run.sh check
nohup /bin/bash tools/tunnel/run.sh fleet > tools/tunnel/target/fleet.log 2>&1 < /dev/null &
```

Run the second command only after the checks pass. It skips completed cars. Repeating it resumes at the first missing study. The launcher checks the solver, mesh reader and reference files against the successful validation run. It tests each output against its actual GLB, sets aside failures and continues with the remaining cars. One process owns `target/work/lock`, with its PID in `target/work/pid`. After an unclean shutdown check for the job and any solver child before removing a stale lock. The per-case logs and uncompressed mean fields are in `tools/tunnel/target/work`. The repository already ignores every `tools/**/target/` directory. Run `node --test tests/tunnel.test.mjs` when the full set is present.

Repack an existing mean field after a change to the smoke seeds with

```sh
work=tools/tunnel/target/work
nice -n 15 tools/tunnel/target/release/tunnel "$work/ferrari.bin" 0.025 bake "$work/ferrari.f32" "$work/ferrari.gz"
mv "$work/ferrari.gz" public/air/ferrari.air.gz
```

A different exterior, lattice, wall rule or flow setting requires a fresh solve. Remove the affected generated air files before resuming. Do not use an old field with a new mesh.

## Calculation

* The site's GLB decoder supplies the triangles of the exterior and of the tub (the cabin file's `chassis`). The tub matters on the cars with a raised nose: the bodywork there is an open sheet underneath, and without the tub air piled up inside it and pressed on the floor from the front. Wheels and brakes are instanced at the same axles as in the scene. The front is +X, up is +Y. For straight running, solve the positive-Z half with a reflection plane at the centre. The sheets are sampled at less than a third of a cell. Fill vertically between the underside and outer shell, keeping the separate wing. Snap low floor sheets to the nearest lattice face. This seals cooling passages and simplifies wheel arches, mirrors and other overhangs.
* The computational box runs from x = −5.6 to +4 m, from road to 2.4 m high and out to z = 2.4 m. A 25 mm cell gives 384 × 96 × 96 active sites before subtracting the car. Two sets of 19 single-precision populations keep the parallel pull step simple and deterministic. There are four Rayon workers and a coordinating thread. The launcher gives the solver a niceness of 15.
* Use the incompressible D3Q19 lattice Boltzmann equilibrium, with the rest weights subtracted for precision. Reconstruct the non-equilibrium populations from the stress tensor at each collision. A local Smagorinsky correction (constant 0.19) increases the single relaxation time from its baseline of 0.528 in high shear. At 0.065 cells per step the free-stream Mach number is 0.113. The nominal Reynolds number for a 5 m car is only about 1,390. Viscosity is deliberately elevated for stability on this grid.
* The inlet supplies equilibrium populations, and the outlet extrapolates populations with weak relaxation of density towards ambient. The ceiling and side have slip. The rolling road moves with the stream. The wheels have rigid-body wall speed about the axle, with the contact patch moving with the road. Halfway bounce-back links return the wall shear, removing any net mass source from the stepped moving surface. There can still be reflections at the ends and blockage from the finite tunnel.
* Discard the first 4,400 steps (7.15 m of free-stream travel). Take every tenth state of the next 2,200 steps. Compare the two halves of the average by the RMS change of the velocity vector in the near field (|x| < 3.6, y < 1.6, z < 1.4 m), relative to the incoming speed. Reject an RMS change of 8% or more, or a mean inlet/outlet flux discrepancy of 1% or more. This is a short-window stability check. It cannot establish statistical convergence of a turbulent wake.
* The pressure coefficient uses the mean density perturbation relative to a plane near the inlet, divided by three and by the free-stream dynamic pressure. Sum exposed-face pressures for the direction of streamwise drag (−X) and the vertical loads on the wing and floor (down is −Y). Require clear suction (Cp below −0.1) on the central underside, from half a metre behind the floor's front edge, suction on the upper screen/roof and a peak positive pressure coefficient above 0.3 at the nose. These are diagnostics of the rasterised geometry. The sums omit shear and closures between parts.
* Midpoint integration follows the mean field in both directions from each seed. Sample the nose and closed inlet faces, screen, flanks, front wheels, underfloor, diffuser, wing and tip wakes. A jet may terminate near a wall or in separated flow. There is no imposed spiral. Aerials and wipers are thinner than a cell, so the bake also tests every line and its mirror image against the triangles, cuts it where they meet and keeps the longer part. A coarse steady average can lose the vortices. The client moves the texture by integrated arc length divided by speed and broadens and fades it downstream. The smoke density, playback pace, width and lighting are artistic choices.

## Validation

For a sphere at Reynolds number 100 the [MFIX-Exa benchmark](https://mfix.netl.doe.gov/doc/mfix-exa/guide/latest/tutorials/fluid/steady-flow-around-sphere.html) gives a recirculation length of 0.88–0.89 diameters, measured from the back of the sphere. Here the diameter is 14 cells, the cross-section is 8 by 8 diameters, and two symmetry planes reduce the computation to a quarter. Disable the subgrid viscosity and set the relaxation time from the specified Reynolds number. Interpolate the first axial velocity reversal downstream of the rear surface on the nearest line to the axis. The two 600-step windows after step 2,400 gave 0.9362 and 0.9421 diameters, with a combined mean of **0.9392**, about 6% long relative to 0.884. Flux differed by −0.001% and the velocity RMS change was 0.16%. The automated tolerance is ±0.09 diameters. This checks a laminar wake. It cannot validate a high-speed car.

### Car checks

These are the results of the 24 December 2026 bake. The two Ferrari grids use the same nominal physical viscosity and approximately the same free-stream travel. The coarser run uses 5,400 steps. The RMS column compares successive averages and the flux column gives 100 × (outlet / inlet − 1). The pressure coefficients below are diagnostics of the unsmoothed field.

| Model | Grid | RMS | Flux | Central underside Cp | Upper screen/roof Cp | Peak nose Cp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ferrari 499P | 32 mm | 2.81% | −0.151% | −0.848 | −0.640 | 2.766 |
| Ferrari 499P | 25 mm | 2.73% | −0.107% | −0.401 | −0.603 | 2.178 |
| Porsche 911 GT3 R | 25 mm | 3.88% | −0.004% | −0.531 | −0.592 | 2.283 |

The force directions agreed across both Ferrari grids. The streamwise pressure sum changed by 6%, the wing sum by 9% and the floor sum by **66%**. The floor is especially sensitive to the number of cells between the road and the underside. This comparison shows that the loads have not converged. Local pressure peaks are also exaggerated. The highest single nose sample was Cp 6.693 on the Oreca. Treat the positive sign as evidence of stagnation and ignore its magnitude. The display clips extreme values at about ±1.6.

All 18 production runs had the expected pressure signs. The largest absolute flux discrepancy was 0.177% (Genesis). The largest window-to-window velocity change was 6.83% (Mercedes). Each 25 mm solve took 163–169 seconds and used at most 716,144,640 bytes of resident memory on the build Mac. The 18 solves took 49.4 minutes in total, excluding validation, decoding and packing. The compressed files range from 84,983 to 99,972 bytes.

## Limits

The cars are original visual models. Ride height, incidence and small features are approximate. The road gap has about two cells. Neither boundary layers nor the design of the radiator ducts are resolved. Yaw, crosswinds, pitch, internal airflow, deformation and the asymmetric unsteady wake are excluded. The much lower Reynolds number, blockage, staircase walls and short average preclude team-level predictions or ranking cars by load. No force numbers are displayed on the site.

## File layout

Gzip wraps `AER1`, a little-endian u16 path count, then each path (u8 family, u16 count, repeated i16 xyz in millimetres and u8 speed in hundredths of free-stream speed). The final 88,000 bytes are a 110 × 32 × 25 R8 pressure volume with x fastest, centred in 50 mm cells. Encode as clamp(round(128 + 80 Cp), 0, 255). The shader samples just outside the mesh along its normal. The decoder mirrors paths and the material samples absolute z. The mesh test uses the original triangles and both sides of the car.
