# Support other hairstyles or clothes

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
| Handheld prop | — | `shapes.py` next to the script. See "Define a custom prop" in [Add a motion](../motions/README.md). A worker model can do this | Flat color | — |

Components use row-by-column grids. Rows track height, and column 0 is directly behind the character. Return new components in the same format to reuse the outlines, rigging, and export code.

## Characters that need this guide first

- **Upswept or tied hair.** Short hair with free ears has its own guide now: [Short hair and visible ears](../character/04c-short-hair.md). For upswept or tied hair, use that guide for the ears and the hairline, and add the raised or tied part as a separate piece on the head bone. The hairline is visible all around, so check it at every 30°. If most of the hair hangs loose and only small knots or headphones are added, see the worked example below.
- **A long open coat.** Treat it as three parts: body, two front panels that hang free, and a back panel with its slits. The lining needs its own color and its own surface. Take the slits and the hem from the turntable. Keep the legs complete underneath.
- **Scarf, tassels, necklaces.** Build them last, as separate parts on the chest bone, and paint each from the view that faces it.

These are plans from studying three such characters, not finished tools. The example below is one finished build. Record what works in your own copy.

### One worked example: two hair knots, loose spikes, and large headphones

One adult character with a chin-length bob was built this way. The head tools take the knots and headphones for part of the hair, so she was built from **two pictures and two turntables**. The parts were made by hand with scripts for this character; there is no standard tool yet.

1. **Keep the chosen picture and its turntable.** They decide how the finished head must look.
2. **Make a plain version for measuring only.** Have an image model remove the knots, flying strands, headphones, and jacket, and draw one simple bob with the same parting, bangs, and length. Ask for the same face, size, and position. Compare the face with the chosen picture at full size and paste the chosen face back if it moved. Make a second turntable from the plain picture. This is one more upload and one more video: ask the user first.
3. **Build the head from the plain pair with stages 3 and 4.** Pass the outline check against the plain turntable before adding anything.
4. **Read the extra parts from the chosen turntable.** Solve the angle of each frame, match the size to the front picture, then fit simple shapes to the tracked points or to positions read from the frames: a turned profile for each ear cup, a band across the head, a rounded solid for each knot, and a thin tube along a curve for each spike. Put them on the head bone.
5. **Press the hair in under the headphones.** The plain bob is too wide there. Ours needed about 90% of the width at the sides and 85–90% of the depth at the back, blending to the full size at the front and near the tips. Read your own values from the chosen turntable.
6. **Take the hair colors from the chosen turntable**, because the plain version has none of the colored tips.
7. **Compare all 36 directions with the chosen turntable**, in frames wide enough for the longest spike. Then enlarge the places where knots, band, and cups meet the hair.

Result: the knots, spikes, and headphones stayed connected in all 36 directions, and a separate reviewer passed the head. Limits: one character, ears hidden by the headphones, and hair tied only in two small knots. A ponytail, a fully upswept hairline, and free ears under tied hair are untested. The parts also raise the number of separate meshes.

## What worked in earlier builds

- **Use the turntable and front illustration for different jobs.** Take depth and the back view from the video, and derive color and contours from the illustration.
- **Texture the backing with hair or fabric, too.** A flat backing can look like a black panel through gaps.
- **Investigate gaps when specks appear at clothing edges.** Switch to a bright background and hide components one by one. Fill the gap with a backing panel in the same color just inside the edge.
- **Fix the shape before painting.** Paint on a wrong shape (a boxy shoe, a flat collar) never looks right and is lost when the shape changes.
- **Slimmer or fuller figure:** apply one table of height and width after shape, bones, and paint are finished, and move bones and colliders with it. Offer three or four strengths side by side. To enlarge the chest, push the shape out after painting so that seams and buttons stay in place, shade the slopes above and below so it reads from the front, and check the arms in every motion.
- **Cutting skin under clothes:** move grid points onto the cut line first. Keeping or dropping whole points leaves a sawtooth.
- **Bend buckles, badges, and buttons along the surface** instead of floating a flat plate, and paint each from the one view that faces it.
- **When you move the axis of a twist, measure the reach of the hands in the same run.** The best-looking axis can put controls out of reach.
- **Do not take depth from a single-picture depth estimator.** In one test it was off by about 1 cm around the head. Use the turntable.
- **A new accessory:** paint options onto a real render, let the user choose, and fit the model to that picture. Keep seasonal items as a separate version of the character.
- **Precompute the movement of long sashes or hanging fabric for each animation.** Collision spheres on the hips and legs alone can let the sash sink into the legs. Limit the bend between adjacent bones to 45° and smooth it across frames.
- **Bows and knots: build them as solids.** A bow painted on a flat plate looks like a blade from the side. Make each loop a tube with a visible hole, close the inside of the loop with a dark sheet so that nothing shows through, and add two tails and a separate knot. Trace the lines from the front picture. The thickness of the loops decides how the bow looks in profile: on our café apron 19 picture pixels looked thin and 32 looked right.
- **Sleeves and gathers: paste the video frames.** Take the 0°, 45°, 90°, 135°, and 180° frames of the full-body clip, and paint each part of the sleeve from the frame that faces it most directly. Match the *visible* width in the frame to the visible width of the sleeve, row by row, and mirror the result for the other arm. Small gathers stretched over a wide area turn into oval stains, so enlarge the shoulder and the back after pasting.
- **A seated body.** Do not bend a standing body into the seat. We tried it: holes opened where the thighs meet the hips, the hem did not rest on the knees, and the shoes twisted. Build the lower body in the seated shape from seated turntables. The picture is also wider than tall, so the 1024-pixel frame of the body tools is too narrow.
- **Use two longer spring bones for hair.** A chain of short bones can flip when the head drops abruptly.
- **Measure side-view thickness when the body looks bulky.** Check it before changing leg width.
- **Keep asymmetric clothes asymmetric.** Preserve the side of a sash or knot.
- **Spread torso twist from above the sash to below the chest** when the torso bends sharply while turning sideways.
- **Measure clipping and foot sliding on every frame.** Sparse sampling can miss both.

- **Treat the paper as background first.** Skin on cream paper cannot be separated by color alone. Flood-fill from the picture edge, then classify what is left.
- **Check the silhouette before the depth.** Wavy hair looked like bad depth readings. The cause was a hull carved too deep. Print radii for each stage and compare them with a build that worked.
- **Keep garments in one closed tube.** The jacket is one tube with a cut-out opening. Separate front panels need more parts and leave gaps.

## Repaint hidden areas

The three views never show the sides, the underside of the arms, or the inside of the hair. Stretching nearby colors leaves smears that no number reveals. **Try the turntable first.** The three-quarter frames show most of these areas, and `project.py` paints clothes from them. Repaint only what no frame shows.

Do not repaint the visible hair. Pasted hair gave stripes and spiky tips in every trial, and the colors taken from the turntable looked better.

1. Export a flat picture of the area from the model: a view with the arm removed, or the unwrapped surface, with the known artwork in place and the missing area marked. Record the pixel position of every edge.
2. Give an image model that picture and the selected illustration. Ask it to fill only the marked area in the same line weight, colors, and paper grain, and to keep everything else in place.
3. Check that known lines moved by no more than 2 pixels. Regenerate if they did.
4. Paste back only the marked area at the recorded position, blend a few pixels at the edge, and rebuild. Align by shifting a few pixels only, never by scaling or rotating. Fill bright background pixels on the cut edge with the color inside, and leave areas alone that the tools already draw well.
5. Run the full-body turn and `arms` views again.

Never do this to the face. The face keeps the pixels of the illustration the user chose. Ask before sending the picture to an external service.

## After adding support

Rebuild from an empty work folder with the standard scripts only, and list every value set by hand. Run the stage 5 checks on both the original and the new outfit. Update the landmark table in `character/05-body.md` and the [troubleshooting](symptoms.md) tables. Have a fresh worker model build the new shape without showing it a completed example. If it fails the first attempt, move the judgment that caused the failure into the tool so the next worker can apply it consistently.
