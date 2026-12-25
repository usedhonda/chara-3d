# 4. Build the head, eyes, mouth, hair, and expressions

Apply the selected front illustration to the geometry and build `head.pkl` with blinking, mouth movement, and smiling.

Inputs are `$W/in/face.png` and the successful pair from stage 3: `marks2.json` and `out2`, or `marks.json` and `out`. Write only to `$W/head`.

1. Run `$PY $S/tools/head/prep.py $W/in/face.png $W/face/marks2.json $W/face/out2 $W/head`. Use `marks.json` and `out` if the first reconstruction passed. Image agreement must be at least 0.97. If it fails, the first video frame does not match the selected image. Return to stage 2.
2. Trace the eyebrow that is most visible through the bangs on the 1440×1440 `$W/head/art.png`.

   ```sh
   $PY -I $S/tools/face/zoom.py $W/head/art.png LEFT TOP WIDTH HEIGHT $W/head/brow.png
   ```

   A width near 200 works well. The scale displays pixels in `art.png`.
   - Read five points along the center of the brow from the inner end nearest the nose to the outer end.
   - Add them under `marks` in `$W/head/head.json`. Use `"browL": [[x,y],…]` for the character's left eyebrow, on the right of the image, or `"browR"` for the other. Leave all other values intact.
   - If part of the opposite brow is visible, read two points along its visible center, closest to the nose first, under the opposite key (for example, `"browR": [[x,y],[x,y]]`). The tool uses these to align the brow height.
   - If bangs cover both brows, choose the one with the longer visible segment and extend the hidden portion smoothly to make five points.
3. Run `PY=$PY bash $S/tools/head/run.sh $W/head` (about a minute). Confirm that it finishes and creates `head.pkl`.
4. Open `$W/head/trace.jpg` and check that the traces follow the lines in the source image. Green marks the eye rim, pink the upper lash line, blue the iris, orange the brow, red the mouth, and cyan the chin.
   - If orange misses the more visible brow, reread step 2. A few pixels of horizontal offset on the hidden brow are acceptable because the tool mirrors it.
   - If green, pink, or blue miss, reread `iris`, `eyeIn`, and `eyeOut` under `marks` in `head.json` using `art.png`. These are in pixels at twice the stage 3 scale. Repeat step 3. If the same trace misses twice, consult `symptoms.md` for a cause other than landmark placement. Stop if it has no matching guidance.
   - If cyan falls onto the neck, reread `chin_y`.
5. Open `$W/head/paint.jpg`. The middle of the three panels shows the bare face with the hair and lashes removed. Check for black hair lines or black specks under the brows. A pale pink eyelid crease and tiny dots on the lower lid are acceptable. If a black speck remains below a brow, move the nearest endpoint of the five-point trace farther outward to include the whole brow tip. If another line remains, reread the closest landmark (`browL`/`browR` for brows and `eyeIn`/`eyeOut` for eyes) and repeat step 3. If one correction does not remove it, stop and attach the image.
   **Also inspect the hair.** Open `$W/head/hair.jpg` and check whether bright highlights or the crown have turned into skin-colored areas or holes. If a dark collar or necklace is joined to the hair and extends it downwards, add `"hull": {"tip": HAIR_TIP_Y}` to `head.json` and repeat step 3. Use the y coordinate of the lowest hair tip in `face.png`.
6. Judge the final appearance on the assembled character in stage 5, using the `nose`, `face`, and `head36` views from `shots.py`. Gaps seen in `look.py` are artifacts of its simplified local renderer and require no correction.

Limit retries to three, then stop and attach `trace.jpg` and the landmark coordinates if the traces still do not align. Leave tool constants intact.

Report in at most six lines: pass or fail, the agreement score, the five brow points, the result of inspecting `trace.jpg`, and the number of retries.
