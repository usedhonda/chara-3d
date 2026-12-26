# 5. Build the body and assemble the VRM

Build the body from three full-body views, attach the head, and validate the assembled VRM.

**Jacket and trousers?** If the character wears a buttoned jacket, replace sections B and C with [05b-jacket.md](05b-jacket.md).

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
 "bow": [[x,y], …],
 "apron_open": [[x,y], …], "apron_hem_mid_y": y, "arm_side": [[y,front_x,back_x], …],
 "bib_side": [[x,y], …], "ribbon": [[x,y], …]}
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
| `bow` | Trace just outside the drawn outline of the front knot, including loops and tails, with 20–30 points clockwise. Omit the field if there is no knot. |
| `apron_open` | In **`back.png`**: the edge of the apron on the right side of the picture, where it opens over the trousers. 6–8 points from the waist tie to the hem. Required when apron and trousers have nearly the same color. |
| `apron_hem_mid_y` | Height of the apron hem in the middle of `front.png`, when it hangs lower than the corners. |
| `arm_side` | In **`side.png`**: front and back edge of the near arm at 6–8 heights, from the top of the sleeve to just above the wrist, as `[y, front x, back x]`. Without it the depth of the arm is a guess. |
| `bib_side` | In **`side.png`**: the side edge of the bib, 5 points from its upper corner to the waist tie. |
| `ribbon` | In **`head/art.png`**: the outline of a ribbon or tie at the collar, 25–35 points clockwise, just outside the drawn line. It becomes a separate part instead of paint on the shirt. Omit it if there is none. |

`marks.py` does not check the last five. Look at each on an enlarged picture.

Run `$PY $S/tools/body/marks.py $W/body/marks.json $W/body/marks.jpg`. Reread any reported landmarks that fail. Once they pass, open `marks.jpg` and check that every red cross and blue line lands where the table specifies. Correct offsets of 2 pixels or greater.

## C. Assemble the model

Write `{"title": "Character name"}` to `$W/body/app.json`. Ask the user who may use the finished model and add the terms, for example `"meta": {"commercialUsage": "personalNonProfit", "avatarPermission": "onlyAuthor"}`. Those two values are the default.

The clothes are painted from the drawings and from the frames of the full-body turntable, which show the sides and the cloth under the arms. If `draft.py` warns that it found no turntable, check `$W/in/body.mp4` and `$W/body-turn/angles.npz` before building.

```sh
$PY $S/tools/body/draft.py $W/body/marks.json $W/body/body.json
$PY $S/tools/body/build.py $W/body/body.json $W/head/head.pkl $W/body/chara.vrm $W/body/app.json
```

The second command also creates `config.json` in the same directory, containing dimensions and a standing pose for the capture tools.

If the whole arm hangs a little too far forward or back in the side view while the front view is right, correct the standing pose, not the model. In `stand` in `config.json`, change the **second** number (y) of both `UpperArm` entries by 2–3°. To move the arms forward, lower the left value and raise the right one by the same amount; do the opposite to move them back. The first number (x) twists the arm and hardly moves it, and the third (z) opens it sideways. Compare the side and front views with the drawing again. The build command writes a new `config.json`, so repeat the change after every rebuild. For more than about 5°, recheck the shoulder and arm landmarks first.

## D. Validate the model

All five checks must pass. Afterwards the coordinator runs all rungs of [Make it look like the character](../help/likeness.md). Start with check 0, then the full-body turn. If the outline is broken, fix it before looking at anything else.

0. Outline of the assembled character: `$PY $S/tools/view/overlay.py $W $W/body/chara.vrm $W/body/config.json $W/body/overlay.jpg 0,30,45,60,90,135,180,225,270,300,315,330`. It writes the overlay, `overlay_edge.jpg` with close-ups of four three-quarter views, and `overlay_board.jpg` for the blind ranking in [Briefs](../help/briefs.md). Ask the eight outline questions from [Head](04-head.md) again, and two more: Do the collar and shoulders follow the video, without corners or raised edges? Does the neck join the collar without a gap or tear?
   Full-body turn: `$PY $S/tools/view/bodyturn.py $W/in/body.mp4 $W/body-turn/angles.npz $W/body/chara.vrm $W/body/config.json $W/body/bodyturn.jpg`. It overlays twelve directions and enlarges shoulders to hips in `bodyturn_mid.jpg`. Front, side, and back can match while every three-quarter view is wrong.
   - The tool prints how far the head sits from the body in depth. If it is more than 3 pixels, add that number to `z` in the `head` section of `body.json` (create it if missing), rebuild, and run it again. This is the only value to edit in `body.json`. A head set too far back opens a gap at the throat and pushes the chin into the collar.
   - Red on both edges on one half of the turn, blue on both edges at 90°, and a clean match at the mirrored angles means the video angle is slightly off there, not that the body is too thick. Judge the thickness from the clean half.
   - Look at the enlarged pairs. Do the shoulder point, sleeve, waist, seat, and hem follow the video in all twelve directions? Do the neck length, shoulder height, and thigh depth match? Is every cloth the same color from all twelve directions? Do straps, seams, buttons, and pockets sit where the video shows them, once each? Are line color and line width the same as in the drawing?
1. Silhouette: `$PY $S/tools/body/check.py $W/body/chara.vrm $W/body/body.json $W/body/check`.
2. Front face: run `$PY $S/tools/body/shots.py $W/body $W/body/chara.vrm $W/body/front.jpg front`, then `$PY $S/tools/body/front.py $W/head/art.png $W/body/front.jpg $W/head $W/body/front-check.jpg $W/body/body.json`. Mean error must be at most 2 pixels.
3. Use `shots.py` to capture the ten views below. Open each one and answer yes or no. Enlarge anything ambiguous. Use the full-size views for the decision.

| View | Question (all answers must be yes) |
|---|---|
| `turn` | Does the same person appear in all eight directions, with consistent clothing details? |
| `head36` | Is the hair free of holes exposing skin or background from every angle? |
| `nose` | At 30°, 45°, 60°, and 90° on both sides, does one nose clearly project from the face, with visible depth across the face? |
| `face` | Are the eyes and mouth free of stray lines, holes, and ridges during blinks, winks, smiles, and the five Japanese vowels (a, i, u, e, o)? |
| `smile` | In order from the left, check gentle, strong, and closed-eye smiles, an open-mouth smile, and strong and intermediate closed-eye smiles. Do both the eyes and mouth smile? Do both mouth corners curve upward to the same height, with no narrow gaps showing red alone? |
| `gaze` | Do the eyes look forward, to the character's left, right, down, and up in that order? The final three views in the lower row show forward, left, and right from an oblique angle. Do the irises stay within the whites of the eyes? If two characters will face each other, look at left and right gaze in profile too. |
| `turn36`, `elbow` | Use these when an in-between direction or a bent arm is in doubt: Does every layer stay inside the one above it? |
| `mix` | In half-closed eyes, half smiles, half winks, and mixed mouth shapes, does each eye keep one clean lid line? Is each mouth either closed or clearly open, without a sliver of teeth? |
| `half` | Are the collar, shoulder straps, cuffs, underarms, and waist tie free of holes, white gaps, and doubled lines? |
| `arms` | With the arms out and raised, seen from all sides: Is each shoulder one smooth shape, without a cut or a dent at the armpit? Is the fabric under the arm painted like the rest, without smears or flat color? Do shirt and trousers stay inside the jacket or apron? |
| `pose` | With the arms lifted sideways and overhead, do the shoulders remain intact and the legs stay behind the apron? |

Also run `$PY $S/tools/view/holes.py $W/body/chara.vrm $W/body/config.json $W/body/holes-body.jpg` and open the image. It circles loose pieces and holes from the side, above, and below. The gap between arm and body is normal. The counts did not separate good and bad models, so decide from the picture.

If the body looks heavy, or neck length or shoulder height looks wrong, show the user two to four alternatives standing and moving. Compare at the same scale, aligned from the neck down.

## If validation fails

| Symptom | Action |
|---|---|
| Silhouette failure at the sleeve, cuff, or forearm | Reread `cuff`, `wrist`, and `side`. |
| Silhouette failure at the torso or skirt section | Reread `side` and `belt`. |
| Silhouette failure at the legs or shoes | Reread `apron_hem_y`, `pants_hem_y`, and `knee_y`. If only `Side Shoes` fails and the drawing shows the far foot above the near one, compare the near shoe by eye and report it. |
| Silhouette failure at the seat, front torso, or back torso | The side pose differs from the front. Return to stage 2B. |
| Drafting reports head alignment failure | Check the `bust` and `head` paths. If the full-body view and head crop show different faces, return to stage 1. |
| Mottled or incorrect fabric color | Resample `colors` from flat areas. |
| Draft or build exits with an error | Review `apron_hem_y`, `pants_hem_y`, and `cuff` on `marks.jpg`. |
| Areas hidden in the art (under the arms, sides, back) look smeared or blank | The three views do not show them. Escalate to the coordinator, who follows "Repaint hidden areas" in [Extend](../help/extend.md). |
| No matching symptom | Consult `help/symptoms-body.md`. If it does not cover the issue, stop and attach the image. |

Edit only `marks.json`, apart from the head depth above. Leave the rest of `body.json` and the tool constants intact. Limit retries to four, including repeats after an interrupted command. Always place landmarks on the actual lines in the artwork.

Copy the finished VRM to `$W/out/chara.vrm` and copy `$W/body/config.json` to `$W/out/`.

Report in at most ten lines: the answers to check 0 with the angle of every no, the final lines of checks 1 and 2, the ten answers from check 3, the head depth before and after, the number of retries, changed landmarks, and remaining concerns.
