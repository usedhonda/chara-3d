# Third-party notices

The skill's original guides and tools use the [MIT License](LICENSE). The following third-party assets and dependencies retain their own terms.

| Component | Use | Terms |
|---|---|---|
| Walk output from [gait-motion-lab](https://github.com/na-bey/gait-motion-lab) | Bundled as `tools/move/data/walk.bvh` | MIT. See [the full notice](tools/move/data/LICENSE-gait-motion-lab.txt). |
| 13 motions derived from the [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/faqs.php) | Bundled in `tools/move/data/fight.json.gz`. Bone lengths and orientations were adapted. The other 22 motions are hand-animated. | Redistribution and incorporation into products are permitted. The motion data itself may not be resold, even in converted form. See the attribution below. |
| three.js | Rendering and the viewer. Installed with `npm ci` and bundled into the generated viewer. | MIT |
| @pixiv/three-vrm | VRM rendering and the generated viewer. Installed with `npm ci`. | MIT |
| esbuild | Bundles the viewer. Installed with `npm ci`. | MIT |
| meshoptimizer | Reduces polygon count for the lightweight model. Installed with `npm ci`. | MIT |
| NumPy, SciPy | Numerical processing. Installed with `pip`. | BSD-3-Clause |
| Numba | Numerical processing | BSD-2-Clause |
| OpenCV | Image processing | Apache-2.0 |
| FFmpeg, Google Chrome, Node.js | Installed separately | Their respective terms |

Rights to generated VRM files, images, and videos depend on the source illustration and the terms of any services used to produce them. Check those terms before distributing or selling your outputs.

> The data used in this project was obtained from mocap.cs.cmu.edu.
> The database was created with funding from NSF EIA-0196217.
