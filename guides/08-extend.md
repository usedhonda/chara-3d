# 8. Extend support to other hairstyles or clothes

The lead model handles extensions. Read this guide when the image cannot be built with the standard workflow.

## Decide before extending

1. Check whether a head-only model will meet the brief. Stages 2–4 work regardless of clothing when the hair is worn down.
2. Ask the user whether a similar, supported shape would work. This takes less time than adding support.
3. Add one component at a time. After each addition, check that the original café outfit still passes.

## Where to make changes

| Addition | Landmarks | Geometry | Textures | Bone attachment |
|---|---|---|---|---|
| Clothing component | `tools/body/marks.py` and `draft.py`, which builds the configuration from landmarks | Add a component to `build()` in `shape.py`. Follow `torso` for the body, `limb` for tubes, and `skirt` for a hem open at the back | `bake()` in `bake.py` | `W.of()` in `weights.py` |
| Hairstyle | — | `tools/head/hull.py` for the outer shape and `hair.py` for the hair textures and overlapping panels | Same files | `head()` in `tools/body/build.py` |
| Head accessory | `marks` in `head.json` | Add a function returning a component in `tools/head/build.py` | Project the source pixels onto a panel, following `nosepart` | Head bone only |
| Handheld prop | — | `shapes.py` next to the script. See the custom-prop section in stage 6. A worker model can do this | Flat color | — |

Components use row-by-column grids. Rows track height, and column 0 is directly behind the character. Return new components in the same format to reuse the outlines, rigging, and export code.

## What worked in earlier builds

- **Use the turntable and front illustration for different jobs.** Take depth and the back view from the video, and derive color and contours from the illustration.
- **Texture the backing with hair or fabric, too.** A flat backing can look like a black panel through gaps.
- **Investigate gaps when specks appear at clothing edges.** Switch to a bright background and hide components one by one. Fill the gap with a backing panel in the same color just inside the edge.
- **Precompute the movement of long sashes or hanging fabric for each animation.** Collision spheres on the hips and legs alone can let the sash sink into the legs. Limit the bend between adjacent bones to 45° and smooth it across frames.
- **Use two longer spring bones for hair.** A chain of short bones can flip when the head drops abruptly.
- **Measure side-view thickness when the body looks bulky.** Check it before changing leg width.
- **Keep asymmetric clothes asymmetric.** Preserve the side of a sash or knot.
- **Spread torso twist from above the sash to below the chest** when the torso bends sharply while turning sideways.
- **Measure clipping and foot sliding on every frame.** Sparse sampling can miss both.

## After adding support

Run the stage 5 checks on both the original and the new outfit. Update the landmark table in `05-body.md` and the troubleshooting table. Have a fresh worker model build the new shape without showing it a completed example. If it fails the first attempt, move the judgment that caused the failure into the tool so the next worker can apply it consistently.
