# 5. Build the body and assemble the VRM

Build the body from three full-body views, attach the head, and validate the assembled VRM.

Inputs are `$W/in/front.png`, `$W/in/side.png`, `$W/in/back.png`, and `$W/head/` from stage 4. Write only to `$W/body` and `$W/out`.

## A. Align the images

Run `$PY $S/tools/body/prep.py $W/in/front.png $W/in/side.png $W/in/back.png $W/body` and check that it passes.

## B. Read the landmarks

Magnify `$W/body/front.png` (1024×1536). **The character's left is the right side of the image.** Place points directly on the lines in the artwork.

Use `$PY -I $S/tools/face/zoom.py $W/body/front.png LEFT TOP WIDTH HEIGHT output.png`. A width of 150–250 pixels keeps the coordinate scale legible.

Fragments of neighboring drawings in the corners can be left alone if they do not connect to the figure.

Fill in `$W/body/marks.json`:

```text
{"dir": ".", "bust": "../head/art.png", "head": "../head/head.json", "height_m": 1.6,
 "colors": {"shirt": [x,y], "apron": [x,y], "pants": [x,y], "shoe": [x,y], "skin": [x,y]},
 "collar_top": [x,y], "collar_tip": [x,y], "bib_corner": [x,y],
 "side": [[x,y],[x,y],[x,y]], "elbow_y": y, "cuff": [[x,y],[x,y]], "wrist": [x,y], "fingertip": [x,y],
 "belt": [top_y, bottom_y], "apron_hem_y": y, "crotch_y": y, "knee_y": y, "pants_hem_y": y,
 "bow": [[x,y], …]}
```

| Landmark | Where to read it |
|---|---|
| `colors` | A flat area of each fabric, clear of outlines, creases, highlights, and shadows. Sample skin from the forearm. Choose a point with the same color throughout the surrounding 9×9 pixels. |
| `collar_top` | Where the side of the neck meets the top of the shirt collar. |
| `collar_tip` | The pointed tip of the collar. |
| `bib_corner` | The upper corner of the bib where the top and side edges meet. |
| `side` | Three points on the dark outline of the side edge of the bib, in descending order: about 15 pixels below the upper corner, mid-chest, and just above the waist tie. |
| `elbow_y` | Elbow height. If the sleeve is rolled at the elbow, start where the sleeve narrows at the upper edge of the roll and move down one third of the roll's height, measured from its upper edge to the cuff opening. |
| `cuff` | Midpoint of the top edge of the rolled cuff, then midpoint of the bottom edge. |
| `wrist` | Center of the narrowest part of the wrist. |
| `fingertip` | Lowest point of the hand, at the tip of the longest finger. |
| `belt` | Y coordinates of the top and bottom of the waist tie at its side edge. |
| `apron_hem_y` | Height of the left and right apron corners where the sides meet the hem. Use the corners even if the hem sags in the middle. |
| `crotch_y` | The height at which the legs begin to separate in **`back.png`**. |
| `knee_y` | The height at which the inner trouser outline is farthest outward. If magnification cannot narrow it down to within 20 pixels vertically, use about 40 pixels above the midpoint between `crotch_y` and the floor at y=1508. |
| `pants_hem_y` | The boundary between the trouser hem and shoe. |
| `bow` | Trace the outside of the front knot, including loops and tails, with 20–30 points clockwise. Omit the field if there is no knot. |

Run `$PY $S/tools/body/marks.py $W/body/marks.json $W/body/marks.jpg`. Reread any reported landmarks that fail. Once they pass, open `marks.jpg` and check that every red cross and blue line lands where the table specifies. Correct offsets of 2 pixels or greater.

## C. Assemble the model

Write `{"title": "Character name"}` to `$W/body/app.json`.

```sh
$PY $S/tools/body/draft.py $W/body/marks.json $W/body/body.json
$PY $S/tools/body/build.py $W/body/body.json $W/head/head.pkl $W/body/chara.vrm $W/body/app.json
```

The second command also creates `config.json` in the same directory, containing dimensions and a standing pose for the capture tools.

## D. Validate the model

All three checks must pass.

1. Silhouette: `$PY $S/tools/body/check.py $W/body/chara.vrm $W/body/body.json $W/body/check`.
2. Front face: run `$PY $S/tools/body/shots.py $W/body $W/body/chara.vrm $W/body/front.jpg front`, then `$PY $S/tools/body/front.py $W/head/art.png $W/body/front.jpg $W/head $W/body/front-check.jpg $W/body/body.json`. Mean error must be at most 2 pixels.
3. Use `shots.py` to capture the eight views below. Open each one and answer yes or no. Enlarge anything ambiguous. Use the full-size views for the decision.

| View | Question (all answers must be yes) |
|---|---|
| `turn` | Does the same person appear in all eight directions, with consistent clothing details? |
| `head36` | Is the hair free of holes exposing skin or background from every angle? |
| `nose` | At 30°, 45°, 60°, and 90° on both sides, does one nose clearly project from the face, with visible depth across the face? |
| `face` | Are the eyes and mouth free of stray lines, holes, and ridges during blinks, winks, smiles, and the five Japanese vowels (a, i, u, e, o)? |
| `smile` | In order from the left, check gentle, strong, and closed-eye smiles, an open-mouth smile, and strong and intermediate closed-eye smiles. Do both the eyes and mouth smile? Do both mouth corners curve upward to the same height, with no narrow gaps showing red alone? |
| `gaze` | Do the eyes look forward, to the character's left, right, down, and up in that order? The final three views in the lower row show forward, left, and right from an oblique angle. Do the irises stay within the whites of the eyes? |
| `half` | Are the collar, shoulder straps, cuffs, underarms, and waist tie free of holes, white gaps, and doubled lines? |
| `pose` | With the arms lifted sideways and overhead, do the shoulders remain intact and the legs stay behind the apron? |

## If validation fails

| Symptom | Action |
|---|---|
| Silhouette failure at the sleeve, cuff, or forearm | Reread `cuff`, `wrist`, and `side`. |
| Silhouette failure at the torso or skirt section | Reread `side` and `belt`. |
| Silhouette failure at the legs or shoes | Reread `apron_hem_y`, `pants_hem_y`, and `knee_y`. |
| Silhouette failure at the seat, front torso, or back torso | The side pose differs from the front. Return to stage 2B. |
| Drafting reports head alignment failure | Check the `bust` and `head` paths. If the full-body view and head crop show different faces, return to stage 1. |
| Mottled or incorrect fabric color | Resample `colors` from flat areas. |
| Draft or build exits with an error | Review `apron_hem_y`, `pants_hem_y`, and `cuff` on `marks.jpg`. |
| No matching symptom | Consult `symptoms.md`. If it does not cover the issue, stop and attach the image. |

Edit only `marks.json`. Leave `body.json` and the tool constants intact. Limit retries to four, including repeats after an interrupted command. Always place landmarks on the actual lines in the artwork.

Copy the finished VRM to `$W/out/chara.vrm` and copy `$W/body/config.json` to `$W/out/`.

Report in at most ten lines: the final lines of checks 1 and 2, the eight answers from check 3, the number of retries, changed landmarks, and remaining concerns.
