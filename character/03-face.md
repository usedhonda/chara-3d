# 3. Reconstruct the face geometry

Build the character's face geometry from the head turntable and validate it.

- `$V` = `$W/in/turn.mp4`. The first frame is the front view.
- `$F` = `$W/face`. Write only here during this stage.
- `$T` = `$S/tools/face`. Keep these tools intact.

Run `export PY=…` before starting because the scripts read this environment variable. Stay within the specified directories and work without Git or subagents. To magnify an image, use `$PY -I $T/zoom.py IMAGE LEFT TOP WIDTH HEIGHT output.png`. Its scale displays coordinates from the original image.

1. Extract frames by angle with `$PY -I $T/views.py $V $F/views 0 30 45 -30 -45 85 -85`.
2. Read the following landmarks from the 0° frame. L means the character's left (the right side of the image).
   - `irisL`, `irisR`: Center of each iris, treating it as a circle.
   - `eyeInL/R`: Inner corners of the eyes. `eyeOutL/R`: Outer corners where the lids meet, excluding lash tips.
   - `mouthL/R`: Endpoints of the mouth line. `chin_y`: The height of the chin outline.
3. Measure the nose from angled views. The illustrated nose line switches sides when the head turns, so it cannot be tracked as one point from the front.
   - In each of the four ±30° and ±45° frames, read the outermost point of the nose outline on the side it faces. Record `[frame_number, x, y]` in `nose_views`. Ignore the shadow and nostril beneath the nose. If the illustration splits the line into two strokes, read the bend between them at the nose tip.
   - Set `nose_y` to the mean y coordinate of those four points.
   - In each ±85° frame, read y at the foremost point of the nose in profile. Average the two y values for `nose_tip_y`.
   - Check symmetry. Let `m` be the midpoint of the iris x coordinates read from the 0° frame. The 30° pair should sit on opposite sides of `m`, with their distances to it differing by at most 12 pixels. Apply the same check to the 45° pair. Reread the landmarks if this fails.
4. Fill in `$F/marks.json` using the schema below. Use an absolute path for `video`.

   ```text
   {"video":"$V","irisL":[x,y],"irisR":[x,y],"eyeInL":[x,y],"eyeInR":[x,y],"eyeOutL":[x,y],"eyeOutR":[x,y],"nose_y":y,"nose_views":[[frame,x,y],[frame,x,y],[frame,x,y],[frame,x,y]],"nose_tip_y":y,"mouthL":[x,y],"mouthR":[x,y],"chin_y":y}
   ```
   Add these to `marks.json` only when the character needs them. Our own characters use none of them.

   | The character has | Add to `marks.json` |
   |---|---|
   | A broad nose | `"nose_width": pixels`, the distance between the outer edges of the nostril wings in the 0° frame, **and** `"tip_views": [[frame,x,y],[frame,x,y]]`, a copy of only the two 45° entries of `nose_views`. At 30° a broad nostril sticks out farther than the tip and spoils the reading. Together they took one face from five failed checks to one, with every nose row passing; the width alone still failed at 45° and 60° |
   | A beard or dark shading on the cheek, in a video with a flat background | `"bg_edge": true`. The far cheek is read from the edge against the background instead of the skin color. One bearded face passed with it. On a clean-shaven face it made the cheek rows worse, so leave it out there |
   | Nostril wings that still look flat after that | `"wings": [[x,y,z], …]`, points the surface must pass through: x from the face center, y the height, z the depth (negative = forward) |
   Leave out `skin_rb`. The setup script measures the cheeks and prints the threshold it chose.
5. Run `$PY -I $T/setup.py $F/marks.json $F/config.json && bash $T/run.sh $F/config.json $F/out` (about a minute). Read the validation section and check that the final line reports a pass with no failing rows. The nose must project at least 85% of the reference in each view and 90–112% when averaged across left and right. The average deviation of the far cheek must be at most 3 pixels. In `$F/out/relief.jpg`, the top shows the video and the bottom shows the reconstruction. Green crosses mark the reference and red crosses mark the reconstructed features.
6. **If it passes, skip to step 9. Leave the tilt and parameters as they are.**
   **If a script stops before the validation section,** open `$F/out/read.jpg`. The blue dots must follow the far cheek. If they sit on hair or paper, the skin was not separated: set `"skin_rb"` in `marks.json` to the printed threshold minus 5, then once more minus 5. If both fail, stop and report the printed coverage line and `read.jpg`.
7. If validation fails, correct head tilt first. This does not count as a retry in step 8. A symmetric reconstruction cannot align properly if the illustrated face is tilted even slightly.

   ```sh
   $PY -I $T/straighten.py $V $F/out/read2.npz $F/straight.mp4 $F/marks.json $F/marks2.json
   ```

   Repeat step 5 with `marks2.json`, writing `$F/config2.json` and `$F/out2`. The landmarks were recalculated during straightening. Proceed to step 9 if it passes.
8. If it still fails, continue from the configuration for whichever of `out` and `out2` has fewer failing rows. Take at most three retries in total.
   - Magnify the failing views in `relief.jpg` and check whether the green marks actually land on the nose, eyes, and mouth. If a mark is off, correct it and repeat from step 5.
   - If only the nose fails and the landmarks are correct, adjust only `nose_take` in the `one` and `two` sections of the config. This controls nose-tip projection. Use increments of 0.2.
   - Leave the other values intact. Changing the nose width or stiffness to pass the checks can produce a blade-like nose or ridges around the mouth.
   - If three retries still fail, stop and report the measurements, `relief.jpg`, and the likely cause.
9. Magnify `relief.jpg` and check for a straight horizontal ledge or a flat, slab-like nose. In the grayscale geometry for this art style, a narrow, pointed nose bridge is normal.

10. **Flatness gate (required).** Shading and line art hide a flat face, so judge the gray geometry before adding any artwork. Send `relief.jpg` at full size to a reviewer that did not build it, preferably from another provider, and ask first: "The bottom row is a face without artwork. Does it look flat, from any angle?" Continue only on a clear no.
   At 60°, also compare the far eye with the video. It should be a narrow sliver, never wider than in the video. A wide far eye is the plainest sign of a flat face.

Keep the validation tools and thresholds intact. Pass the successful pair to the next stage: `marks.json` and `out`, or `marks2.json` and `out2`.

Report in at most six lines: pass or fail, the successful pair, retry count and changes, failing rows, and any concerns seen in `relief.jpg`. Keep the complete validation output in `$F/check.log`.
