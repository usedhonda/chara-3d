# 4c. Short hair and visible ears

Use this guide when both ears can be seen in the turntable. It rebuilds the hair, ears and neck, blends the sides of the face and adjusts the cheeks. The eyes and mouth from stage 4 stay in place.

`shell.py` lays the turntable out as one flat picture: the center column of every frame, side by side. The width is the direction around the head, the height is the height in `art.png`. The hair, the skin around the ears, and the neck are painted from this one picture, so their edges fit together. You trace the ears. The tool measures the rest.

**Directions:** 0 is the front. Positive angles are the character's left side (`L`), negative angles the right side (`R`).

## Steps

1. Finish steps 1–5 of [Head](04-head.md) first. For short hair, `hull.tip` in `$W/head/head.json` is required: the height in `art.png` where the hair ends at the nape. If the collar hides the end, use the upper edge of the collar.
2. Make the pictures for tracing:

   ```sh
   $PY $S/tools/head/shell.py $W/head open
   ```

3. Open `$W/head/ear_L.png` and `$W/head/ear_R.png`. The numbers below are angles, the numbers on the left are heights. The green shape is a rough guess. It shows the order of the points and nothing else.
4. Trace each ear along the **middle of the outer contour line**, once around, 12–20 points. Start at the top of the front edge, go over the top, down the back edge, around the lobe, and up the front edge. Read every point from the grid:
   - The top is where the ear meets the hair or the temple, not the top of a lock above it.
   - The front edge is the line where the ear grows out of the cheek. Leave the sideburn outside. If no line is drawn there, connect the front end of the top fold to the front end of the lobe with a gentle curve.
   - Follow the middle of the dark outline. Shadow or skin outside that line does not belong to the ear.
   - The lobe ends where its line meets the jaw. Leave the neck outside.
   - If a lock covers part of the ear, trace the ear as if the lock were not there, unless the lock covers it in every direction.
5. Add the points to `$W/head/head.json`. This fragment shows only the first two points on each side. Complete both contours before running the tool.

   ```json
   "shell": {"ears": {"L": [[84, 556], [88, 536]], "R": [[-79, 554], [-82, 534]]}}
   ```

   All angles of `L` are positive, all angles of `R` negative.
6. Run `shell.py … open` again and open both pictures. The red line is your trace. It must lie on the drawn outline all the way around. Move every point that is off by more than one degree or 10 in height, and look again.
7. Build:

   ```sh
   $PY $S/tools/head/shell.py $W/head
   ```

   This takes about ten seconds and changes `head.pkl`. The first head stays in `head-first.pkl`. From now on `run.sh` does this step by itself.
8. Open `$W/head/shell.jpg`. Green covers what the tool raises as hair, red shows the ears. The angles are at the top, the heights on the left. Green must cover the full hair and the sideburns. It must not cover eyebrows, eyes, or a beard. Two things are normal: thin gaps in a shaved side, because the same picture is also painted on the skin below, and green on the collar behind the neck, because the hair ends at `collar`. For anything else, correct the matching value in the table below.
9. Continue with step 6 of [Head](04-head.md): the outline gate, the nose sheet, and the eye sheet.

## Check

Open `outline.jpg` and `outline_zoom.jpg` at full size. Answer these questions in addition to those of the head guide:

| Question (all answers must be yes) |
|---|
| Do both ears start and end at the same height as in the video at ±60°, ±90°, and ±120°? |
| Is the front edge of each ear attached to the cheek, without a gap or a dark strip? |
| Seen from the front and from behind, do the ears stand out as far as in the video? |
| Do the sideburns end at the same height as in the video, on both sides? |
| Does the hairline over the forehead and the temples run as in the video at 0°, ±35°, and ±60°? |
| Is the nape closed at 135°–225°, with the same edge between hair and neck as in the video? |
| Is the skin of the cheek, the area around the ear, and the neck one continuous color? |

## Optional corrections for shaved sides, exposed ears and beards

If there are black slivers on the forehead, bands across the shaved hair, collar color on the neck or a long jaw line cutting through a beard, try **`"refine": true` inside `shell`**, alongside `ears`. Save the current settings and comparison sheets first. Repeat steps 7–9 with the same ears. Each pass starts from `head-first.pkl`.

This option measures each ear separately, limits loose tips to the dark hair, and uses side frames around the ears and jaw. It can also reshape the forehead corners and jaw. **First compare the printed `hair reaches the collar` with the rear frame.** If they disagree, set `long_hair` to `1` for hair reaching the collar or `0` for a visible gap, then rebuild.

Check the front hairline, cheeks at ±40°–60°, both ears from behind, the nape, and the underside of the chin. Watch for a thin strip behind the ear, a flat earlobe, a gray cheek patch, or hair showing through the neck from below. In two trials color improved on both heads, but the outline got worse on one. If a correction costs a good outline, restore the saved settings and repeat steps 7–9. Keep any remaining failure in the report.

| Setting in `shell` with `refine` enabled | When to change it |
|---|---|
| `ear_front`, `ear_back` | Override a misplaced edge with an unsigned angle per side, e.g. `{"R": 104}` for the back edge. The other side stays automatic. Keep signed angles in the trace itself. |
| `ear_slope`, `behind_ear` | Increase the slope length if hair forms a shelf behind the ear, decrease it if the hair thins there. The defaults are 6° for hair reaching the collar and 26° for a gap. If the texture stretches, adjust the frame offset behind the rear edge (18°). |
| `fin_fade`, `slim` | Lower `fin_fade` from 0.16 for dark rods over shaved hair. Set `slim` to 0 if the forehead becomes too narrow. |
| `cheek_light`, `jaw_snap`, `line` | Reduce `cheek_light` from 0.7 if the front cheek becomes too bright. Set `jaw_snap` to 0 if the jaw follows the wrong line. Set `line` in pixels or use 0 to skip extra outline thickness. |
| `neck_lim` | If clothing colors spill onto the neck, supply two arrays of equal length, increasing absolute angles and the lowest skin height at each angle. |

## Values

Heights grow downwards: a larger number is lower on the head.

The tool prints the values it measured as `shell values` and writes them to `shell_auto.json`. If a check fails, copy that one value into `shell` in `head.json`, correct it, and run `shell.py` again. Change one value at a time.

| Value | Meaning | Correct it when |
|---|---|---|
| `hairline` | Height of the hairline over the forehead | Skin above the forehead turns to hair, or a bald strip appears |
| `sideburn` | Height of the lower end of the sideburns | The sideburns are cut short: raise the number. A beard becomes hair: lower it |
| `collar` | Height at the nape where clothes begin | The back of the head widens above the collar: lower the number. The nape is cut too early: raise it |
| `dark` | How light a pixel may be and still count as hair: 0 is the hair color, 1 the skin color (.55) | Hair is missing from the green area: raise it in steps of .05. Skin or a beard is green: lower it |
| `neck` | `[half width, front, back]`: distances from the axis of the head | The neck is wider or thinner than in the video |
| `ear_out` | `{"L": …, "R": …}`: how far the rear edge of the ear opens. Printed as `ear L: opens …` | The ears stand out too far or lie flat |
| `front_to` | Angle where the front picture gives way to the video (41) | A line of the face is doubled at 40°–50° |
| `fin_low`, `fin_side`, `fin_front` | Lowest height of the loose tips behind, above the ear, and over the forehead | Loose tips hang over skin or the collar: lower the number, which moves their end up |
| `cheek` | How far a cheek that falls short of the video is filled out, 0 to 1 (1) | The cheek bulges at 30°–60° |

Report in at most six lines: both ear traces, the printed `shell values`, every no with its angle, and the values you corrected.
