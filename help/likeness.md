# Make it look like the character

**The first build will not look like the character.** None of our four did, not even when every automated check passed. This guide is what fixed them. Run it after stage 4, again after stage 5, and whenever someone says "that is not her".

The coordinator owns this guide. A worker can make the sheets and apply one fix at a time.

## The method in five lines

1. Put the 3D **directly below the turntable frame of the same angle, at the same size**, all the way around. Nothing else shows why it looks wrong.
2. Go through the ladder below **from rung 0 upward in number**. Fix the lowest-numbered rung that fails. Leave the higher numbers alone until it passes.
3. If a line is off, **trace that line from the frames and fit the surface to it.** Do not tune numbers.
4. After each fix, make the same sheet again and check that the lower-numbered rungs still pass.
5. If three attempts do not visibly change the defect, stop tuning and change how the part is built.

## What happened with four characters

| Character | What did not match at first | What fixed it, largest effect first | What wasted the most time |
|---|---|---|---|
| **Secretary** (built twice) | The front matched. From the side the face was flat. In the rebuild the hair split in two, the ear was missing, the jaw was wavy, and the collar was a flat board. | Laying the 3D over the turntable at every angle. Then tracing the near jaw, then the far cheek. Then side locks in one piece, a collar shaped from the drawn line plus the side and rear frames, and eye depth read from the video. | Treating a failed three-quarter check as "distortion in the video" and switching it off. Seven hours on decimals nobody could see. Comparing with another character instead of her own turntable. |
| **Cafe clerk** | The front matched. The three-quarter outline had holes and pinches, the eyes looked the wrong way when turning, and the sides and back of the clothes were plain. | Redrawing the art first, because the first costume was too plain to carry a character. Then the overlay in 36 directions, then the whole body stacked under the video, which exposed more than ten defects at once. | Finishing body and motion on weak art. Declaring "no defects" after looking at three angles; the 36-direction sheet disproved it within the hour. |
| **Fighter** (fastest) | Hair like a helmet, a pale plate under the ear, broken strand tips. The face matched from the start. | Settling face and costume in 2D. Using the chosen drawing's own pixels for the front. Ranking the references. About 19 internal versions compared with the video at 12–24 angles before the user saw one. Hair color taken from the center strip of every frame. | One redraw of the approved face "with cleaner lines". Positions matched to a few pixels, and the user still saw another person. |
| **DJ** (first, slowest) | Everything: outline, eyes, hair, head size. | References with the hair removed, from all directions, so that the face outline could be measured. Aligning by the body instead of the eyes. Redrawing the hair lock by lock. | Choosing by beauty and similarity scores, which preferred the version the user rejected. About 7,000 hair variants, each compared only with the one before. |

Three causes explain nearly all of it, in this order:

1. **Looking the wrong way.** The 3D was judged alone, from the front, against an older version, or against another character. Most breakthroughs came right after someone laid it over its own reference.
2. **Weak or altered references.** An approved face was redrawn, the art was too plain, or no picture showed the part being built.
3. **Untraced parts.** Eyes, nose, and mouth were traced and matched from the start. Hair outline, ear, collar, and shoulders were estimated and did not.

We found no sign that the model doing the work was a cause: with the same art and tools, a larger and a smaller model produced nearly the same head.

## Settle this in 2D first

3D cannot repair these. Check them before stage 3, and return here if rung 0 fails.

- **The user has approved the look**, in this drawing, at this size. Put the drawing beside a finished character you admire. Fewer folds, lines, accessories, or colors? Improve the drawing now. A plain drawing gives a plain model, however exact the copy.
- **The front face uses the pixels of the approved drawing.** Never redraw, sharpen, or "clean" it. Rotating, scaling, and painting below the neck are fine. If you must paint near it, compare line darkness and line color as well as position.
- **The turntable exists before any shaping.** Separate still images from several directions do not agree with one solid object.
- **The references are ranked:** approved front for the face and all colors, head turntable for the head shape, full-body drawing for proportions, full-body turntable for the body shape. Name the pictures that must not be used.
- **Every view has the same proportions.** Measure heads tall, eye height, chin, shoulder, and hem in each. Reject a view that disagrees.
- **Each part you will shape is visible somewhere.** If hair covers the outline of the face, get the same view with the hair tied back or removed.

## Make the sheets

```sh
$PY $S/tools/head/outline.py $W/head $W/head/outline.jpg          # head, 36 directions, after stage 4
$PY $S/tools/head/look.py $W/head $W/head/eyes.jpg eyes            # both eyes, 14 directions
$PY $S/tools/head/look.py $W/head $W/head/nose.jpg nose            # nose, 20 directions
$PY $S/tools/view/overlay.py $W $W/body/chara.vrm $W/body/config.json $W/body/overlay.jpg 0,30,45,60,90,135,180,225,270,300,315,330
$PY $S/tools/view/bodyturn.py $W/in/body.mp4 $W/body-turn/angles.npz $W/body/chara.vrm $W/body/config.json $W/body/bodyturn.jpg
for k in head body skin; do $PY $S/tools/view/close.py $W $W/body/chara.vrm $W/body/config.json $W/body/close-$k.jpg $k; done   # enlarged: head at 8 angles; cuffs, hands, shoes; blush
$PY $S/tools/view/close.py $W $W/body/chara.vrm $W/body/config.json $W/body/close-face.jpg face=joy face=laugh:.5:30 face=blinkRight   # expressions: name[:strength[:angle]]
```

`close.py` also takes any rectangle: `45:90,30,630,560` is that part of the video frame at 45°, and `front:660,680,740,870` is that part of `front.png`. Use it whenever you are about to write "looks the same".

Rules for looking:

- Same angle, same size, same crop, video on top, with the angle written on each picture. Give the reviewer the approved drawing together with the sheet; rung 0 cannot be judged without it.
- **First confirm that the angles are true.** In the column labeled 90 the video must show an exact profile. If it shows a three-quarter view, the turntable angles are wrong and every comparison misleads; redo [Turntables](../character/02-turntable.md), part B, step 3.
- Check the file time before you open a sheet; after a failed build the old picture is still there.
- **Align the head by the outline or by everything below the neck, never by the eyes.** Matching the eyes hides a head that is too large.
- Look at all directions, then enlarge. Angles we missed by sampling: 25°, 40°, 57°, 300°, looking down 25°, looking up 15°.
- Look once with textures off or in plain gray. Painted shading hides a flat face.
- Run the sheet on the reference and on a rejected build too. A measurement that cannot tell them apart is not a check.

## The ladder

Start at rung 0. Write each "no" with its angle, then fix the lowest-numbered rung that has one. When a sheet shows only the head, judge rung 1 by the height of eyes and chin and leave the rest of it for stage 5b. The last column names the table with the detailed fixes.

| Rung | Ask | If not, do this | Do not | Details |
|---|---|---|---|---|
| **0. Reference** | Do the drawing and the first video frame show the same person, with the same proportions? | Go back to [Art](../character/01-art.md) or [Turntables](../character/02-turntable.md). | Compensate in 3D for a wrong reference. | [Art](../character/01-art.md) |
| **1. Size** | With the bodies aligned from the neck down, is the head the same size and at the same height and depth? | Scale or move the whole head. `bodyturn.py` prints the depth offset. | Shift the chin, neck, or eyes one by one. | [Head: neck](symptoms-head.md) |
| **2. Outer shape of the hair** | Does the hair have the full width of the video at every height and angle, as one smooth curve? | Overall volume first (`hair.table`), then the ends. A pale rim that belongs to the mass of hair counts as hair; a single loose strand with background behind it does not. | Start with single strands. | [Head: hair shape](symptoms-head.md) |
| **3. Face outline** | Is the line from cheek to chin one smooth curve on the **near** side and on the **far** side, at every angle? Is the ear where the video shows it? | Look at `jaw.jpg` for the near line and `far.jpg` for the far edge. They are separate edges and need separate fixes. Trace the line, then fit the surface to it in one smooth change. | Move rows of points one after another; it leaves steps. Report "a small corner remains". That small corner is what the user sees. | [Head: face outline](symptoms-head.md) |
| **4. Inside the hair** | Is the area between front lock, ear, and back hair filled? Do the locks run in one piece from root to tip? | Build complete locks, give them thickness, close the back. Take hair color from the video frames all around. | Cut or patch single faces. Count holes and strands instead of looking. | [Head: hair shape](symptoms-head.md) |
| **5. Face depth** | Measure it as described under this table. Does the nose project at least 93% as far as in the video? | Use the corners of eyes and mouth and the traced lines for the fit, not the silhouette alone. Reread the nose tip in each frame. | Trust the outline score: a flat face passes it. Answer from an overall impression. Blame the video. | [Head: nose and flatness](symptoms-head.md) |
| **6. Eyes when turned** | At 45°–90°, does she look in the same direction as in the video, with the far eye visible as long as in the video? | Read the depth of eye rims, brows, and irises from the video (`depth.jpg`). Turn off camera-following eyes while you check. | Assume a depth from the front drawing. | [Head: eyes](symptoms-head.md) |
| **7. Collar and shoulders** | Do collar edges, notch, shoulder point, and sleeve seam follow the drawing in front and the video from the side and back? | Lines from the drawing for the front, frames at 90° and 180° for the depth. Lower the cloth underneath. | Push the collar outward to clear the cloth. It leaves its line. | [Body](symptoms-body.md), [Jacket](../character/05b-jacket.md) |
| **8. Rest of the body** | Do waist, hips, thigh depth, hem, and shoes follow the video? Do hidden sides show real cloth? | Fill hidden sides from the turntable frames first. Repaint only what no frame shows. | Judge the body from the front view alone. | [Body](symptoms-body.md) |
| **8b. Small parts** | On `close-body.jpg`, do wrists, cuffs, hems, and shoes match the drawing at five times the size? | Correct the landmark, then the shape. Paint last. | Pass them from the full-body picture. Ours hid a lump at the wrist and a square cuff through thirty versions. | [Jacket](../character/05b-jacket.md) |
| **9. Lines and light** | Same line color, darkness, and width? Same shadow of the hair on the skin? Same size and softness of the blush? Same light edge on the hair? Same cloth color from all sides? | Compare enlarged crops side by side. Light that depends on the view cannot be painted into a texture; use the hair rim. Match cloth colors between references. | Start here because it is easy. | [Head: hair surface](symptoms-head.md) |
| **10. Expressions** | Do half, full, and mixed expressions look like the chosen drawings, from the front and at 30° and 45°? | Have each expression drawn and chosen first, then trace it (`express.py`, stage 4, step 7). | Build a wink from half a blink, or a smile from the mouth alone. | [Head: expressions](symptoms-head.md) |

**How large a difference is a "no".** Judge at the size the user will see, with the head about 450 pixels high. For rungs 2, 3, and 7, an outline or line that is off by more than about 5 pixels over a stretch, or that has any step, corner, or gap, is a "no". An even shift of the ear by a few pixels is not. These limits tell you where to look; the user still decides.

**Rung 5: measure the flatness.** This is the rung that is easiest to miss. A reviewer who went through this ladder on our flat first build called this rung "mostly yes", because hair and lines were distracting. The front is a copy of the drawing and always looks right. At 30° and again at 60°, on enlarged pictures of the same size:

1. Measure sideways from the inner corner of the **near** eye to the tip of the nose, in the video and in the 3D. Do the same from the near corner of the mouth to the tip of the nose.
2. Divide 3D by video. Below 0.93 is a "no". Our flat build measured 0.76–0.81. The rebuilt head looked right at about 1.
3. At 60°, look at the far eye. If the video hides most of it behind the bridge of the nose and the 3D still shows the whole iris, the bridge is too flat.
4. At 30°, look at the line of the nose. If it runs up to the brow in the video but is a short, separate mark in the 3D, the bridge is too flat.

After rung 3, freeze the face outline. After rung 6, freeze the face. A later change that moves a frozen part is a defect, even if the new part looks better.

## What the user says, and what it turned out to be

Reproduce the exact view the user was looking at before you explain anything.

| Remark | Look first at |
|---|---|
| "The face is flat" | Rung 5. The front is a photograph of the drawing, so the front view proves nothing. |
| "The outline is jagged", "the jaw is wrong" | Rung 3, both edges, enlarged. If you already fixed one edge, it is the other one. |
| "The face is somehow different" | Rung 0. Was the approved face redrawn? Then line darkness, line color, and brows that a cleanup step removed. |
| "The face looks pasted on", "pale" | Rung 9: the hair casts no shadow on the forehead and temples (`hair_shade`), the blush ends too early (`skin_match`). |
| "Like a helmet" | Rungs 2 and 4: one shell instead of locks, buried ears, no light edge. |
| "The eyes are odd when she turns" | Rung 6, and whether the viewer makes the eyes follow the camera. |
| "She looks weak", "cheap", "simple" | Rung 0. The drawing lacks detail. More 3D work will not help. |
| "Heavy", "not delicate" | Thigh and hip depth against the chest. Offer three or four versions side by side, made with one height-to-width table. Our own favorite was not chosen in three of three cases. |
| "The smile is creepy" | A closed-eye smile stopped halfway, or a camera above and to the side. Rung 10, and [Video](../goals/video.md). |
| "The neck is long", "the body is twisted" | Turned and moving views in the target app, not the standing pose. |
| "It got worse" | Go back to the version before the change. Do not repair the repair. |

## Turn back in time

Write these in `$W/state.md` before the first fix:

- **A fixed starting version.** Compare each candidate with the reference, this version, and the best so far. Comparing only with the previous attempt let one hairstyle go from 0 to 326 loose fragments without anyone noticing.
- **A limit:** three attempts per defect, and a time for the whole ladder.
- **A fallback:** the version you will show if the limit is reached.

A number may tell you where to look. It never decides that the character looks right. In our builds, numbers ranked a rejected head above an accepted one, twice, with different measures.

Do not polish forever either. Once no rung shows a defect at the size the user will see, show the sheet to the user and list what is left. A defect you can see at that size at a glance is not "left over": fix it first.

## Before you show it

1. The sheets above, with no "no" on rungs 0–7.
2. A reviewer who did not build it, with the ranking brief in [Briefs](briefs.md).
3. The character moving in the target app: turned head, turned body, half-strength expressions, camera from above.
4. The message to the user contains the sheet and the remaining defects. It does not contain your opinion that it looks good.
