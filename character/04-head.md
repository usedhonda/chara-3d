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
   **Older, broader, or short-haired characters: set these in `$W/head/head.json` before step 3.** The defaults assume a young face with few lines, framed by locks of hair.

   | The character has | Set | Then check |
   |---|---|---|
   | Wrinkles, lines beside the mouth, bags under the eyes, a drawn nose bridge | `"paint": {"face_lines": true}` | The middle panel of `paint.jpg` still shows every line. Without this setting, lines near the hair are erased as hair shadows. Lines thicker than 20 units still count as hair; raise `"line_w"` inside `paint` for heavier ink |
   | A high forehead or very short hair | `"paint": {"hair_at": [x0, y0, x1, y1]}`, a box in `art.png` that contains only hair | The log prints `hair color` as blue, green, red. It must match the drawing |
   | Short hair, or a dark collar or jacket | `"hull": {"tip": Y}`, the height in `art.png` where the hair ends at the nape | The log prints `top and bottom of hair`. A bottom near 1439 means the clothes were taken as hair. Setting this moved the worst outline error from 66 to about 6 px |
   | A broad face: cyan in `trace.jpg` runs inside the cheek, or the log says `cheek … followed up to` far below the eyes | `"face_line": {"L": [[x, y], …], "R": […]}`: at least five points per side along the drawn edge, from beside the chin tip up to eye height | Cyan lies on the drawn edge on both sides |
   | A beard | `"beard": true` under `marks`. The chin line is then searched as one smooth line instead of the first dark mark below the mouth | Cyan in `trace.jpg` runs along the chin, not through the beard. If it does not, use `face_line` |
   | Heavy shading and many lines all over the face | `"paint": {"keep_art": true}` instead of `face_lines`. The drawn skin is used as it is; only eyes, lashes, and skin under the hair are filled | At 30°–60°, the drawn nose line now stays on the skin and can look doubled |
   | Both brows fully visible, and not mirror images | Five points for `browL` **and** five for `browR` | Each brow is read and painted on its own |
   | A jaw line the tool cannot find (`JAW LINE NOT FOUND`) | `jaw_line` (table in step 6) | `far.py` no longer prints `NOT JUDGED` |

   `L` is the character's left, on the right of the picture. `ear: no ear found` is correct when hair covers the ears. If both ears can be seen in the turntable, finish steps 3–5 here, then build the hair, the ears, and the neck with [Short hair and visible ears](04c-short-hair.md) before the outline gate in step 6.
3. Run `PY=$PY bash $S/tools/head/run.sh $W/head` (about two minutes). Confirm that it finishes and creates `head.pkl`.
4. Open `$W/head/trace.jpg` and check that the traces follow the lines in the source image. Green marks the eye rim, pink the upper lash line, blue the iris, orange the brow, red the mouth, and cyan the chin.
   - If orange misses the more visible brow, reread step 2. A few pixels of horizontal offset on the hidden brow are acceptable because the tool mirrors it.
   - If green, pink, or blue miss, reread `iris`, `eyeIn`, and `eyeOut` under `marks` in `head.json` using `art.png`. These are in pixels at twice the stage 3 scale. Repeat step 3. If the same trace misses twice, consult `help/symptoms-head.md` for a cause other than landmark placement. Stop if it has no matching guidance.
   - If cyan falls onto the neck, reread `chin_y`.
   Then open `$W/head/jaw.jpg`. It shows eight video frames with the inner jawline traced in red and the solved 3D line in green. Both must lie on the drawn line from the chin to where it goes under the hair. If either leaves it, use `help/symptoms-head.md`.
   Then open `$W/head/far.jpg` (required). It shows the far side of the face, from cheek to chin, in ten video frames: ±20° to ±60°. Red is the edge read from the video. Green is the edge of the 3D face. `jaw.jpg` only covers the near side, so a good `jaw.jpg` says nothing about this edge. Green must lie on the drawn line without waves or corners. Near the nose at ±60°, and in the last few pixels at the chin tip, red may jump to another line; judge green against the drawing there.
5. Open `$W/head/paint.jpg`. The middle of the three panels shows the bare face with the hair and lashes removed. Check for black hair lines or black specks under the brows. A pale pink eyelid crease and tiny dots on the lower lid are acceptable. If a black speck remains below a brow, move the nearest endpoint of the five-point trace farther outward to include the whole brow tip. If another line remains, reread the closest landmark (`browL`/`browR` for brows and `eyeIn`/`eyeOut` for eyes) and repeat step 3. If one correction does not remove it, stop and attach the image.
   **Also inspect the hair.** Open `$W/head/hair.jpg`. The top panel must show unbroken hair around the whole head: no holes in the highlights or crown, no thin diagonal cuts across the back, and two straight side locks. A hole that survives a rebuild is a tool problem. Stop and attach the image. If the character wears a dark collar, jacket, or necklace, it can join the hair and extend it downwards. Then add `"hull": {"tip": HAIR_TIP_Y}` to `head.json` and repeat step 3. Use the y coordinate of the lowest hair tip in `face.png`.
6. **Outline gate (required). Leave the face, colors, and expressions alone until this passes.** A face cannot look right inside a broken outline.

   ```sh
   $PY $S/tools/head/outline.py $W/head $W/head/outline.jpg
   ```

   Then make the nose sheet:

   ```sh
   $PY $S/tools/head/look.py $W/head $W/head/nose.jpg nose
   ```

   `nose.jpg` follows the nose tip and enlarges it four times at 20 directions from 0° to ±90°. In each pair the video is on top and the 3D below. Do not crop the nose by hand: a crop that misses the tip hides exactly the faults this sheet is for.

   And the eye sheet, which follows both eyes at 14 directions in the same way:

   ```sh
   $PY $S/tools/head/look.py $W/head $W/head/eyes.jpg eyes
   ```

   Before you open `outline.jpg`, look at `trace.jpg` once more: the cheek line must stay on the drawn line all the way up to eye height.

   The tool overlays the head on the turntable in all 36 directions, every 10°. Red is extra 3D, blue is missing 3D. `outline_zoom.jpg` enlarges eight three-quarter views, with the video above and the 3D below. Open both at full size. Look at the whole head in all 36 directions first, including steps in the outer hair, and only then at the close-ups. Always enlarge the front (0° and ±15°) as well, because it is not among the close-ups. In every direction, follow each line with your eye from one end to the other, then answer every question:

   | Question (all answers must be yes, in all 36 directions) |
   |---|
   | Does the cheek-to-jaw line run as one smooth curve on both the near and far side, without a bulge, dent, or corner the video lacks? |
   | Does the jawline reach the ear or disappear under the hair, instead of stopping on the cheek or hooking at the throat? |
   | Does the jawline inside the face, from the chin to where it goes under the hair, follow the same path as in the video at 25°, 35°, 45°, and 55° on both sides? The silhouette does not show this line. |
   | Do the eyes, nose, and mouth sit at the same place as in the video at three-quarter angles, with lines of the same weight and color? |
   | Does the line beside the nose start at the same height as in the video at 45°? And does the line from the eye down to the nose tip run unbroken at 57°, 60°, 65°, 70°, 80°, and 90° on both sides? Answer from `nose.jpg` (below), not from `outline.jpg`; at normal size a missing piece of this line looks like bright skin. |
   | In `nose.jpg`, is the line beside the nose one single line in every column, without a second line, a row of dots, or a short thick bar under the nose tip? |
   | In `eyes.jpg`, does she look in the same direction as in the video in every column? Compare the white on the nose side of the iris with the white on the ear side. At 75° and 90° the iris sits near the front edge of the eye, with most of the white behind it. |
   | In `eyes.jpg`, is the far eye visible at 45° and 60° on both sides wherever the video shows it, instead of sinking behind the hair? |
   | Is the underside of the fringe, seen at ±75° and ±90°, made of tapering strands, without a dark plate that ends in a straight horizontal cut? |
   | Is there exactly one eyebrow on each side at 35°–60° and 300°–325°, without a second brow painted on the fringe? |
   | Does the outline run unbroken from the fringe over the forehead to the nose at 70°–90° and 270°–290°, without a line floating on the forehead? |
   | In `eyes.jpg`, do the upper lashes touch the eye without a pale line between them? |
   | Is the outside of the hair a smooth curve, without steps or flat facets? |
   | Does the hair keep the full roundness of the video at the height of the highlight band, instead of narrowing into a bell shape? |
   | Does the hair get lighter toward its outer edge as in the video, on both sides and behind, so that the head looks round instead of flat black? |
   | Do strands taper to clean points as in the video, without stair-stepped edges, blunt cuts, or loose specks? |
   | Is the area between the front locks, ear, and back hair filled with hair or skin as in the video, without a black cavity? |
   | Is the ear where the video shows it, with the same visible area? |

   The printed numbers only tell you where to look first. They have ranked a good head below a rejected one, so never report them as a pass. Write down each no with its angle and location. Correct them, rebuild, and inspect **all 36 directions again**, because fixing one side often breaks another. Some answers can be corrected with values in `head.json`:

   | Value | What it changes |
   |---|---|
   | `ear_part` (`cut`, `tip`, `root`, `lean`, `notch`) | How the front lock separates from the ear |
   | `jaw_line`, `{"L": [[x, y, z], …], "R": …, "tip": [x, y, z]}` | The jawline inside the face. `jaw.py` traces it by itself; write it by hand only when `jaw.jpg` shows a wrong line. Copy `jawline` from `curves.json` and correct the wrong points. `false` turns the trace off |
   | `jaw_keep`, a number (default 40) | How firmly the near jawline keeps the path from `jaw.py` while `far.py` fits the far edge. Raise it if the near jawline bends into an S at 40°–50°; lower it if the far edge misses the drawing at the chin tip |
   | `nose_top`, a height | Where the line beside the nose starts at an angle. Leave it out when the drawn line runs up beside the eye. Set it when the drawing has only a short line near the nose tip: find that start in the frame nearest 45° on the `ruler.py` sheet and multiply its height by `scale` from `head.json`. The profile line from the forehead to the nose stays complete either way |
   | `depth` (normally absent) | The depth of the eyes and brows. `depth.py` reads it from the video by itself and writes `depth.json`. If the eyes look wrong, open `depth.jpg` first: green points were followed, red points were lost. `false` turns the reading off |
   | `nose_shade`, 0 to 1 (default 1) | How much of the shading painted beside the nose stays. See the symptom table before changing it; rerun from `paint.py` |
   | `nose_card` (off by default; start at 72), with `nose_shade` 0 | Puts the color painted beside the nose on thin tilted strips instead of the skin, so it shows near the front and disappears when the head turns the other way. The number is the tilt in degrees; a smaller one keeps the color visible longer. Rerun from `paint.py` |
   | `nose_line` (default 1) | Thickness factor for the line along the nose. Raise it (1.35 is a good first try) when the line on the `look.py nose` sheet is thinner than in the video. A value above 1 also raises the line beside the nose earlier on both sides |
   | `nose_round` (default 1) | How far the nose tip is rounded. Lower it (.45) when the tip is blunter than in the video at 25°–90° |
   | `nose_keep` (default 15) | The angle in degrees at which the front nose line disappears when the head turns to the other side. Raise it (30) when the nose has no line at all at one small angle, such as -15°, between the front line and the side line. Check every 5° from -45° to 45° for a doubled line |
   | `jaw_corner`, `[[height, angle], …]` | Where the jaw turns towards the ear, used when no line could be traced. Read it with `$PY $S/tools/head/ruler.py $W/head $W/head/ruler.jpg` |
   | `hair.rim` (default `true`) | The light at the outer edge of the hair, read from the turntable. `false` removes it, for drawings whose hair has no such light. To adjust it, write only the values to change: `gain` (pairs of [distance from the center of the matcap, factor]), `top` (factor on upward surfaces), `strand` (how much dark strands stay dark), `fill` (factor where the video gave no reading), `even` |
   | `hair.rim.read` (off by default; start at 1.7) | Use when the turntable has a bright cream edge on the hair. Reads the brightness of that edge directly, including pixels as bright as the background, and lights only the outer silhouette, not the overlaps between locks. Set with it: `tint` (blue, green, red, linear light; start at [.4, .58, 1]), `span` (lowest and highest strand factor, [.22, 1.25]), `strand` 2, `fill` 1, `streak` ([height of the highlight band, half its height, reach upward, strength], for example [330, 30, 230, .75]), `warm` (.08; larger values turn the hair red-brown). When the light looks like a wide soft halo instead of a thin edge, add `edge` [.45, .95] (light below the first share of the peak is removed, full light above the second) with `read` 2.1, `tint` [.42, .57, 1], `core` [.54, .71, 1] (a paler color for the brightest part), and `span` [.6, 1.25]. If `core` is closer to white than that, the light turns gray-green. If the light turns brown or the crown shines as one flat patch, lower `read` first: a black bob with a pale pink edge needed `read` 1.15, `tint` [.58, .66, 1], and `warm` 0. The build log must show `covered` well above 0; at 0 the strands have no variation |
   | `hair.rim.low` (off by default; start at `[.68, .945]`; needs `hair.rim.read`) | `[strength, start radius]` of a thin light along the lower half of the silhouette. Use when the turntable has the light down to the hair tips but the model has it only above eye level. A start radius of .84 gives a wide milky band; raise it in steps of about .02 before lowering the strength. Valid range: strength 0 to 1, start radius at least 0 and **below .985** (the light peaks there); other values stop the build with an error. Changing `hair.line.color` alone does not replace this light. Compare 0°, 45°, 90°, and 180° |
   | `hair.fringe` (off by default; start at 16) | Gives the bangs a thickness, in picture pixels, along the narrow gaps between locks. Use when thin slits of background show through the bangs at 270°–285° or 75°–90°. At the tips the thickness narrows to a wedge inside the lock. Compare 0°, 30° and 45° with the turntable: a blunt or doubled tip means the value is too large. On one of our two characters it filled the gaps between the upper locks and left small scraps under the chin at 285°; if that happens, remove it |
   | `hair.rear_wall` (off by default; start at .8) | A hair-colored wall behind each ear, reaching toward the neck. Use when background shows between the ear, the neck, and the back hair as the head nods. Check the area under the chin at 285° for scraps, and remove the setting if they appear |
   | `hair.see_brow` (off by default; start at .9) | Puts the brow that shines through the bangs in the picture back onto the hair. Check 30°–60° on both sides for a doubled brow, and lower it or remove it if there is one |
   | `hair.tidy` (off by default; start at 58) | Redraws the lower ends of the side and back locks. Use when the ends look torn, stepped, or cut into scraps at 115°–135° and 225°–245°. Each lock is followed upward from its end, its two edges become smooth curves that meet in one point, and loose scraps are dropped. The number is the height, in picture pixels, over which an end is redrawn. It also smooths the inner walls, gives the lining and the bang thickness one quiet color, and thins the outline before the tips. Compare the ends with the same turntable frames: if locks merge or lose their taper, lower the number |
   | `hair.drape` (off by default; start at .78) | Use with `hair.tidy` when the side lock and the back hair are separated by a deep dent at 115°–135°. Fills the dent and keeps this share of the inward curl of the ends. At .5 the hem fell straight down on our character |
   | `hair.tuck` (off by default; start at 16) | Moves the tips of the bangs toward the forehead by up to this many picture pixels. Use when a gap shows between the bang tips and the forehead at 90° and 270°. At 32 the tips lost their shape on our character |
   | `hair.ear_tuft` (off by default; written as [top, tip], for example [-34, 54]) | For a bob that shows the ear between a side lock and the back hair, when the top of that opening is a ragged horizontal cut. Draws one pointed lock coming down in front of the ear, lets the hair rise above the ear, and covers the rear edge of the ear. Both numbers are heights below eye level in picture pixels (negative is above the eyes). Needs `hair.rear_wall`. The opening is searched for at 52°–98° from the front, and the position was tuned on one character: compare 45°, 60°, 90°, 270° and 300° with the turntable, and look for background behind the ear in a 45° nod |
   | `hair.ear_clear` (off by default; start at 10) | Leads `hair.rear_wall` around the back of the ear. Without it the wall runs straight from the hair edge to the neck and crosses **in front of** the earlobe: from 20° to 60° the ear looks half buried in wavy strands. Use it whenever `rear_wall` is on and the drawing shows the ear. The number is the gap behind the ear in picture pixels |
   | `hair.ear_open` (off by default; start at 36) | For a side lock in front of a visible ear. Presses the rear edge of the lock towards the face by this many picture pixels and smooths the front edge of the back hair. Use it when the ear shows in the turntable at 0°–30° but not in the model. The front edge of the lock must not move; if black scraps appear on the cheek, check the `ear_open … opening` line in the log |
   | `hair.lock_front` (off by default; start at 30) | Moves the lower part of each side lock forward by this many picture pixels. Use when the lock tapers to a thin tip at 90° and 270° but stays wide in the turntable: its lower end drifts backwards behind the back hair. The front view does not change, because only depth moves |
   | `neck.front` (off by default) | The front line of the neck as `[[height, depth], …]` in picture pixels, negative towards the viewer. Read it from the 90° and 270° frames, from under the chin to the collar. Without it the neck is a straight tube that meets the underside of the chin at a right angle, and the shadow under the chin ends in a level line. Check 45°, 60°, 90°, 270°, 300°, and 315° |
   | `hair.line`, `hair.wisps`, `hair.wisp_color` (off by default) | A thin outline around the hair ({"w": 2.6, "color": [blue, green, red]}), and loose hairs outside it: a list of [angle, top height, bottom height, bulge, thickness]. Leave `wisp_color` out to get a tone darker than the hair. A lighter or brown one shows as a scratch when it crosses the hair at the side and back |
   | `hair.nape_trim` (off by default; start at 30) | Shortens only the hidden tips at the back of the hair, in picture pixels. Use when spikes stick out beside the neck as the head nods. Compare the back view before and after |
   | `hair_shade` (off by default; start at 1) | Brings back the shadow that the hair casts on the forehead, temples, and cheeks. The shadow is lost when the bare face is made, and the face then looks pale and pasted on. Its shape and color are read from the front picture (`hair shade color` in the log). Add `cheek_shade` (.8) for the strip of cheek beside the side lock, and `ear_shade` (.8) for the front of the ear; without it the earlobes shine white from the front. `cheek_at` (default 86) is the angle where the cheek strip starts. If a diagonal streak crosses the cheek at 30°–45°, it starts too far inside: raise it |
   | `skin_match` (off by default; start at 1) | Fits the color of the skin below the eyes to the turntable at 0°, 15°, 30°, and 45°. Use it when the blush is smaller than in the video or ends in a hard edge at an angle. Judge with `close.py … skin` (below) |
   | `cheek_light` (off by default; `[[x, y, radius], …]`) | Copies small drawn lights on the cheeks from `art.png`. They are lost with the hair shadows |
   | `outline_w` (default 2.6), `outline_color` (`[blue, green, red]`, default [48, 58, 92]) | Width and color of the line around the face, jaw, nose, and neck. Compare with the video at 45° at the same enlargement. A dark, slightly wider line suited our watercolor character (3.8, [32, 44, 84]) |
   | `hair.temple` (off by default; `{"L": [[x, y], …], "R": […]}`) | The inner edge of the side lock from the bangs down, traced by hand in `art.png`. Use it when the skin at the temple ends in a corner or a brown smear where the bangs meet the side lock. Follow the drawn edge from the lower edge of the bangs down to the end of the lock, 15–30 points, out and back around thin strand tips. Finding this edge automatically failed three times: it picked up the outline of the ear or of the face. The outer side of the lock keeps its shape. Check 0°, 20°, and 45° for a thin strip of skin or a square step at the lower end |
   | `hair.line.soft` (off by default; start at .8) | Gives the hair outline beside the face the shadow color of the hair. When the hair swings, that surface turns over and becomes visible, and an outline in a brown tone then looks like bare scalp |
   | `forms` (off by default) | Adds expressions for moving scenes: `gyu` (only the eyes smile), `worry`, `mad` (angry without the mouth), `kiai` (a shout). Example: `"forms": ["worry", "kiai"]` |
   | `eye_tilt`, 0 to 1 (default 1) | How far the iris follows the up-and-down slope of the face. Lower it (.25) if the iris leans at an angle although it is upright in the video |
   | `hair.hairline_gap` (default 1.7 degrees), `hair.bangs` (default `true`) | Widest gap that is closed between a side lock and a single hair beside it; the lining behind the fringe. See `hair.tipease` for pointed locks beside the cheek |
   | `hair.tipease` (default `true`) | Smooths small steps along the edge of the side lock. If the drawing has a pointed lock running down beside the cheek and it turns into a square step at 45°–60°, set `"tipease": false` and `"hairline_gap": 0` |
   | `hair.table` and `hair.table_y` | Replaces the measured hair width where the hair is too narrow or too wide. `"hair": {"table": {"40": [210, 214, 205], "90": [200, 208, 198]}, "table_y": [500, 700, 900]}`: each key is an angle (positive = the character's left), each list gives the distance from the head axis at the heights in `table_y`, and a larger number is wider. Start from the values printed as `side hair` and stored in `$W/head/sides.json`, and change them by a few units at a time |
   | `hair.tip_side`, `hair.edge_min` | Shape of the side tips, and the smallest hair edge that is kept |
   | `hull.firm` | `false` stops the tool from tightening the hair to the video silhouette |

   Change one value at a time and rebuild. If a no comes from a tool and not a landmark or one of these values, stop and attach both images.
   Then look from above and below. After stage 5 assembles the character, run `$PY $S/tools/view/holes.py $W/body/chara.vrm $W/body/config.json $W/body/holes.jpg head`. Is the crown covered with hair strands, without a flat disc or lines meeting at one point? Are the areas behind the ears, under the chin, and at the nape closed? Does the hair look thick from behind, not like paper?
   Then tilt the head: `$PY $S/tools/body/shots.py $W/body $W/body/chara.vrm $W/body/nod.jpg nod`. Each row is one direction (0°, 30°, 315°), with the head down 12°, 25°, and 45°, then up 15°. An upright turn never shows these defects. Does the jawline stay one unbroken line beside the chin? Does the crown show hair flowing from the parting, without a pale fan, a pale scrap, or a flat disc? Do the dark strokes around the parting taper to points instead of ending in square bars? Do the hair ends stay outside the collar and shoulders?
   If you changed any hair width, enlarge the area beside both ears at 20–60° and 300–340° again. The gap between the front lock, ear, and back hair must not open or turn gray.
   If the outline misses the video at θ while the opposite frame (θ+180) misses on the other side, the video contradicts itself there. Keep the shape between the two, write the angle down as a limit of the video, and go on. Make sure of this before you blame the video: a failing three-quarter check was once dismissed as distortion, and the face was simply flat.
7. **Expressions from drawings.** The built-in blink, smile, and vowels are generic shapes. For a wink, a singing mouth, or a pained face, have the expression drawn first with the selected face as the reference, let the user choose, then trace that drawing. Do not build a wink from a blink.

   **Have each expression drawn twice: from the front and at three-quarter view.** With a front drawing alone, nobody has decided what the expression looks like from the side, and faults there surface only after the build. Use the selected front picture as the base for the first drawing and the turntable frame near 35° for the second. Show both views of all expressions on one numbered sheet and let the user choose before you trace. `express.py` reads the front drawing; the three-quarter drawing is what you compare the 3D with.

   When you write the request for a drawing:
   - Say which picture is the base (face, hair, line, framing stay as they are) and what to take from each other picture, such as only the mouth.
   - Name the mood and the strength in plain words. Stacked strong words ("shouting", "deep wrinkles") gave a mask. "Round lips pushed forward" for `ou` and `oh` gave a kiss. "Mouth pulled to one side" for thinking gave a sly look.
   - Say what must not appear, for example "surprised, not angry: the brows go up and do not draw together".

   Put the chosen pictures into `$W/head/` and write `$W/head/expressions.json`. Coordinates are pixels of each picture. L is the character's left, on the right of the picture.

   ```text
   {"blinkRight": {"image": "wink.png",
                   "lid":  {"R": [[x,y], …]},
                   "brow": {"R": [[x,y],[x,y]]},
                   "mouth": {"upper": [[x,y], …], "lower": [[x,y], …]}},
    "aa": {"image": "a.png", "mouth": {"upper": […], "lower": […], "teeth": […], "tongue": […]}}}
   ```

   | Field | What to trace |
   |---|---|
   | `lid` | Center of the line of the closed eye, 7–11 points, without the lashes that stick out |
   | `brow` | Two points on the center line of the brow: inner end, outer end |
   | `mouth.upper`, `mouth.lower` | Upper and lower edge of the opening, corner to corner, 7–11 points each. For a closed mouth, enter the same line twice |
   | `teeth`, `tongue` | Lower edge of the teeth and upper edge of the tongue, if they are drawn |

   Names: `blinkLeft`, `blinkRight` (winks), `aa`, `ih`, `ou`, `ee`, `oh`, `happy`, `joy`, `laugh`. Fields you leave out keep the built-in shape. Any other name, such as `pain`, creates a new expression. An entry with only `brow` moves nothing but the brows, which is what a worried or angry look needs when it is combined with speech.

   ```sh
   $PY $S/tools/head/express.py $W/head
   $PY $S/tools/head/build.py $W/head
   ```

   The first command aligns each picture with the selected face, checks the traces, and writes `expressions.jpg`. Every colored line must lie on the drawn line. The second rebuilds the head. After stage 5, look at each expression at 0.3, 0.5, 0.7, 0.85, and 1.0, from 0°, 30°, and 45° on both sides. A half-closed eye must keep one clean lid line. Then put the 3D under the two chosen drawings, at the same size and angle, and compare the eyes, the creases, the mouth, and how far the chin drops. If possible, let someone who did not build it name the differences without telling them the weak spots.

   Give blinking, smiling, winking, and pain separate shapes, and keep them understated: between exaggerated and sleepy.
8. Judge the final appearance on the assembled character in stage 5, using the `nose`, `face`, and `head36` views from `shots.py`. Gaps seen in `look.py` are artifacts of its simplified local renderer and require no correction.
   **Then enlarge the head next to the video.** After stage 5, run these and open both at full size. They show what the outline sheets do not: skin shadow, blush, temples, line weight, and the edge of the hair.

   ```sh
   $PY $S/tools/view/close.py $W $W/body/chara.vrm $W/body/config.json $W/body/close-head.jpg head
   $PY $S/tools/view/close.py $W $W/body/chara.vrm $W/body/config.json $W/body/close-skin.jpg skin
   ```

   Look at the hair in motion as well: take four or five frames of a fast turn or a kick at large size. Hair that lies still never shows its inside.

**When this stage is done, the coordinator runs rungs 0–6 of [Make it look like the character](../help/likeness.md).**

Limit retries to three, then stop and attach `trace.jpg` and the landmark coordinates if the traces still do not align. Leave tool constants intact.

Report in at most eight lines: pass or fail, the agreement score, the five brow points, the result of inspecting `trace.jpg`, the eighteen outline answers with the angle of every no, and the number of retries. Attach `outline.jpg`, `outline_zoom.jpg`, `nose.jpg`, and `eyes.jpg`.
