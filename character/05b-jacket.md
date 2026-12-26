# 5b. Body in a jacket and trousers

Use this guide **instead of sections B–C of `character/05-body.md`** when the character wears a buttoned jacket (suit, blazer) over a collared shirt, long trousers, and flat leather shoes. Sections A and D of `character/05-body.md` still apply, with the changes listed under D below.

The tool builds the jacket as one closed tube from the neck to the hem and cuts the open front below the button out of it. The shirt front and lapels are part of that tube, so they need no landmarks of their own.

## A. Align the images

Run `prep.py` as in `character/05-body.md`. For artwork on textured paper it also prints `Flattened the paper texture in the background`. Work from the images it writes to `$W/body`, never from `$W/in`.

## B. Read the landmarks

Magnify with `$PY -I $S/tools/face/zoom.py IMAGE LEFT TOP WIDTH HEIGHT output.png` at a width of 150–250 pixels. **The character's left is the right side of the image.** Read `front.png` unless the table names another image. Read the values in table order.

```text
{"outfit": "jacket", "dir": ".", "bust": "../head/art.png", "head": "../head/head.json", "height_m": 1.6,
 "colors": {"shirt": [x,y], "jacket": [x,y], "pants": [x,y], "shoe": [x,y], "skin": [x,y]},
 "collar_top": [x,y], "collar_tip": [x,y],
 "jacket_collar_top": [x,y], "jacket_collar_side": [x,y], "gorge": [x,y], "jacket_collar_tip": [x,y], "back_collar": [top_y, bottom_y],
 "side": [[x,y], …], "elbow_y": y, "cuff": [[x,y],[x,y]], "wrist": [x,y], "fingertip": [x,y],
 "button_y": y, "jacket_hem_y": y, "opening": [[x,y], …],
 "crotch_y": y, "knee_y": y, "pants_hem_y": y, "pants_hem_back_y": y,
 "shoe_top": [[x,y], …], "shoe_welt": [[x,y], …], "shoe_under": [[x,y], …],
 "bust_collar": {"shirt":  {"L": {"neck": [[x,y], …], "end": [[x,y], …], "outer": [[x,y], …]}, "R": {…}},
                 "jacket": {"L": {"neck": [[x,y], …], "end": [[x,y], …], "outer": [[x,y], …]}, "R": {…}}},
 "turn_collar": {"side": {"shirt": {"neck": […], "end": […]}, "jacket": {"neck": […], "outer": […]}, "nape": [[x,y],[x,y]], "front": […], "armhole": […]},
                 "back": {"top": [[x,y],[x,y],[x,y]], "bottom": [[x,y],[x,y],[x,y]]}},
 "head_z": number}
```

| Landmark | Where to read it |
|---|---|
| `colors` | The flattest area of each fabric, clear of outlines and creases. Watercolor grain is fine. Sample `shirt` between the lapels, `jacket` below the pocket, `pants` on the thigh, `shoe` on the side of the shoe away from the highlight, and `skin` on the back of the hand. |
| `collar_top` | Where the shirt collar meets the side of the neck. If hair covers it, use the highest visible point of the collar's inner edge. |
| `collar_tip` | Pointed tip of the shirt collar. |
| `jacket_collar_top` | Highest visible point of the jacket collar, beside the shirt collar. |
| `jacket_collar_side` | Where the outer edge of the jacket collar meets the shoulder line. |
| `gorge` | Inner end of the seam between the jacket collar and the lapel, on the edge next to the shirt. |
| `jacket_collar_tip` | Outer corner of the jacket collar, at the notch above the lapel. |
| `back_collar` | In **`back.png`**, on the center line: y of the jacket collar's top edge, then y of its bottom edge. |
| `side` | The jacket's outer edge, 10–14 points from top to bottom. Start at the top of the shoulder seam, follow the armhole seam to the underarm, then follow the outline between body and sleeve past the waist. **The last point is the hem corner.** |
| `elbow_y` | Height of the sleeve creases at the elbow. |
| `cuff` | Center of the jacket sleeve's bottom edge, then center of the shirt cuff's bottom edge. The sleeve end is slanted: average its inner and outer corners. |
| `wrist` | Center of the wrist where the hand leaves the shirt cuff, at least 3 pixels below the second `cuff` point. |
| `fingertip` | Lowest point of the hand. |
| `button_y` | Center of the lowest fastened button. |
| `jacket_hem_y` | Hem height at the side corners. |
| `opening` | The gap where the front edges part below the button, 13–17 points. Start at its top point, go down the edge on the left of the image, continue about 20 pixels below the hem, cross over, and come back up the other edge. Follow the inner side of the dark outline. |
| `crotch_y` | Height at which the legs separate in **`back.png`**. |
| `knee_y` | Height of the knee creases, or 40 pixels above the midpoint between `crotch_y` and 1508. |
| `pants_hem_y` | Hem height at the front of the leg, where the laces emerge. |
| `pants_hem_back_y` | In **`side.png`**: hem height at the heel. |
| `shoe_top` | In **`side.png`**, on the **near shoe** (the lower one, if two are visible): 7–9 points along its upper outline, from the toe to the trouser hem. |
| `shoe_welt` | In `side.png`: 7–9 points along the line between the shoe and its sole, from toe to heel. |
| `shoe_under` | In `side.png`: 9–12 points along the bottom of the sole, from toe to heel. Include the arch and the front edge of the heel block. |
| `jacket_hem_dip` (optional) | How many pixels lower the hem is at the center front and back than at the sides. Read it in `front.png`. Without it the hem is a straight ring. |
| `stand_hand` (optional) | Turns the hands of the standing pose. The model stands with the thumbs forward. If the drawing shows the backs of the hands, start with `[36, 22, -11, 0.6]`: twist of the forearm, twist of the hand, sideways bend of the wrist, and a factor for the finger bend. Only the pose in `config.json` changes, not the model. |
| `hand_slim` (optional; start at 1) | Thins the base of the thumb and the palm. Use it after `stand_hand` if the hand looks wider than the drawing from the front (compare with `close.py … front:x0,y0,x1,y1`). No bone moves, so finished grips and motions stay valid. Turning the thumb does not help: the width comes from the flesh, not from the angle. |

### `bust_collar`: trace both collars

Read these lines in the **bust image** (`head/art.png`), not in `front.png`. The full-body drawing is too small to give the collar its shape, and a collar built without these lines comes out as a generic one. Trace each side separately, because the drawn collar is not symmetrical. `L` is the character's left, on the **right** side of the image. List points from top to bottom, except for `end`.

| Line | Shirt collar | Jacket collar |
|---|---|---|
| `neck` (4–6 points) | The edge against the throat, from the highest visible point down to where the collar opens. | The edge against the shirt collar, from the highest visible point down. |
| `end` (4–7 points) | The bottom edge, from the opening at the throat out to the tip. **The last point is the pointed tip.** | The bottom edge (the seam with the lapel), from the shirt outwards. **The last point is the corner at the notch.** |
| `outer` (3 points) | The outer edge, from the shoulder side down towards the tip. | The outer edge, from the shoulder down towards the notch. |

Where hair covers an edge, continue the visible part in a smooth line.

### `turn_collar`: read the depth from the turntable

The front drawing says nothing about depth. With guessed depth the front view matches, and the collar collapses and the shoulders bulge from every other direction. Write the two frames with `$PY $S/tools/view/collar.py frames $W/head $W/body` and read these lines in `turn90.png` and `turn180.png`. Both use the pixel coordinates of the bust image.

| Line | Where to read it |
|---|---|
| `side.shirt.neck`, `side.jacket.neck` | In `turn90.png`: the edge nearest the neck, from the hair at the nape to the front end. 6–7 points each. |
| `side.shirt.end` | Front edge of the shirt collar, from the throat down to where the jacket covers it. |
| `side.jacket.outer` | Bottom edge of the jacket collar, from the nape to **the notch corner**. |
| `side.nape` | On the outline at the back: top of the jacket collar, then its bottom edge. |
| `side.front` | Front outline of the chest, 4 points from the throat down. |
| `side.armhole` | The shoulder seam, 11–13 points from the lower front, over the top, to the lower back. Read at least 5 points on the flat top. |
| `back.top`, `back.bottom` | In `turn180.png`: left end, center, right end of the jacket collar's top and bottom edge. |

`head_z` is the head depth printed by `bodyturn.py` (stage 5, check 0). Use 0 for the first build, then enter the printed value and build again.

Run `$PY $S/tools/body/marks.py $W/body/marks.json $W/body/marks.jpg` and fix every reported line. Then open `marks.jpg`. Every cross must sit on its line, the magenta shape must cover the gap below the button and nothing of the jacket, and the green line must follow the edge between body and sleeve. Correct offsets of 2 pixels or greater.

## C. Assemble the model

Use the commands in section C of `character/05-body.md` unchanged.

## D. Validate the model

Use section D of `character/05-body.md`, replacing two of its questions:

| View | Question (must be yes) |
|---|---|
| `half` | Do the lapels, shirt, shoulder seams, and jacket collar match the drawing, with no holes, no ragged edges, and no patches of a different color? |
| `pose` | With the arms lifted, do the shoulders stay round and closed? With a leg raised or the character seated, does the jacket stay in front of the trousers? |

**Required: lay the collar over the drawing.** Run `$PY $S/tools/view/collar.py $W/body/marks.json $W/body/body.json $W/body/chara.vrm $W/body/config.json $W/body/collar.jpg` and open the image.

1. Top left shows your traced lines on the drawing. Do they lie on the drawn edges? If not, correct `bust_collar` and build again before judging anything else.
2. The left image in the second row shows the edges of the model in green on the drawing. Do both collar tips, the opening at the throat, and the notch lie on the drawn lines?
3. In the views at 30°, 330°, and 60°, does the collar rest on the cloth, without floating, sinking in, or showing its outline a second time on the jacket?

**Required: lay the collar and shoulders next to the turntable.** The same command writes `collar_turn.jpg`: ten directions, each with the video frame on top, the model in the middle, and the model's outline in green on the frame below. Compare the model with **its own turntable frames**, never with another character. For every direction, answer: Does the jacket collar run at the same slope and end at the same height? Does the shoulder seam form the same round arc, as a single line? Does the far shoulder stay inside or on the drawn outline? Is the cloth equally dark? One direction that fails sends you back to the lines of `turn_collar`.

Also capture `neck` and `hand`, and check that the throat is skin-colored, the shirt cuff is a clean white band, and the trousers have no pale streaks at the hip.

**Required: enlarge the small parts next to the drawings.** Wrists, cuffs, hems, and shoes looked fine at full-body size on our character and were wrong when enlarged: a lump at the wrist, a cuff cut square, a toe cap with trouser color on it.

```sh
$PY $S/tools/view/close.py $W $W/body/chara.vrm $W/body/config.json $W/body/close-body.jpg body
```

The drawing is on top, the model below. Does the wrist leave the cuff in one smooth line? Does the sleeve end slope like the drawn one, lower at the back? Is the band of shirt equally wide? Is the sole one even strip, without trouser color on the shoe? `draft.py` reads the slope of the sleeve end from the front and rear drawings and prints it; `The sleeve is cut square` means it could not, so check `cuff` and `wrist`.

Stop for these: holes or tears, the trousers in front of the jacket, a wrong color patch larger than a jacket button, or a part missing from any view. Report these without stopping, because they are known limits: a slight bulge at the armpit with the arms raised, a rounded wrist below the cuff, a faint seam on the trousers behind the hand, and small upward gaze movement.

| Symptom | Cause | Action |
|---|---|---|
| A lump sits on the wrist just below the cuff | The width there was read on the shirt cuff, not on the wrist. | The tool now takes the width from the hand. If a lump remains, move `wrist` down until it lies on bare skin. |
| The palm looks like the back of the hand | Both had the same color. | The tool shades the palm with `colors.palm` in `body.json` (default [.875, .875, .955], a factor for blue, green, red). |
| The sleeve end or shirt cuff looks torn, or a cuff row fails | The cuff landmarks are off the center of the arm. | Reread `cuff` and `wrist`. The points must lie on the arm's center line, not on its outer edge. |
| The jacket has brown stains, pale streaks, or a color seam between front and side | The front drawing has warm backlight that the side drawing lacks. | The tool matches the front and back cloth to `side.png`, so read `jacket` in `colors` on plain cloth and make sure the side drawing has no colored light. |
| The shoulders slope or look narrower than in the drawing | The shoulder landmarks sit too low or too far in. | The first `side` point must sit at the top of the shoulder seam and `jacket_collar_side` on the outer edge of the collar. |
| A step or corner sticks out at the shoulder | The first `side` point is not at the top of the shoulder seam. | Reread it. |
| The sleeve head puffs up above the shoulder line, or the shoulder is rounder than in the drawing | `body.json` was written before `draft.py` recorded the shoulder line. | Run `draft.py` again. `body.json` must contain `shoulder_line` and `armhole`; `build.py` trims the jacket and sleeve to the drawn line. If the far shoulder still shows a dent at 30°, raise `shoulder_fall` in `body.json` (default 5). |
| The sleeve seam at the shoulder is missing or in the wrong place | The seam is drawn along the upper `side` points. It fades out below the shoulder joint on purpose, because a longer line looks like a patch when the arm is raised. | Correct the upper `side` points and run `draft.py` again. |
| The collar has a generic shape, or its tips miss the drawing | `bust_collar` is missing or was read in `front.png`. | Trace it in the bust image and run `draft.py` again. |
| The collar lies flat, or the lapel sits too far forward at 60–90° | The depth lines are wrong. | Reread `turn_collar.side`. The red lines in `collar_turn.jpg` must lie on the drawn edges. |
| Two lines run around the top of the sleeve, or its arc is square or pointed | `side.armhole` is missing points at the top. | Reread it, with at least 5 points on the flat top. |
| The far shoulder or chest bulges past the green outline at 60° or 300° | The jacket's cross-section is too square at shoulder height. | Run `draft.py` again so that `torso` in `body.json` contains `top_n` (`[roundness, y where it starts, y where it ends]`). If it still bulges, lower the first number slightly (default 1.7; 2 is an ellipse) and compare all ten directions again. |
| Thin brown streaks on the collar or shoulder, or cloth poking through the collar | The jacket under the collar is not sunk far enough. | The traced collar never moves: `sink` in `shape.py` lowers the jacket under it. Raise the gap in the `sink` call by 0.5 and compare all ten directions. Do not push the collar outward; that moves its lines off the video. |
| The front of the neck sits too far forward at 60–90°, or the chin shadow ends in a straight horizontal cut | The default neck depth does not fit, or the drawn neck is used only just below the chin. | In `head.json`, set `"neck": {"rz": …, "cz": …, "skin_to": …}` and rebuild the head. `cz - rz` is the front of the neck: its x in `turn90.png` minus 720. Keep `cz + rz` (the nape) near 144. `skin_to` is the y in the bust image where the shirt opens. |
| One direction still misses the outline by 10–30 px after the lines are right | The video itself is inconsistent. | Compare the opposite frame (θ and θ+180): its outline must be the mirror image. If the model is outside in one and inside in the other, it already sits between them. Stop there. |
| The back is lighter than in the video | The back drawing is lighter than the turntable. | `draft.py` records `back_cloth` from the 180° frame. Check that `frames.npz` is next to `head.json`. |
| A strip of plain color shows between hem and shoe | The hem landmarks sit too high. | Reread `pants_hem_y` and `pants_hem_back_y`. |
| The toe curls up, or the sole is a slab | `shoe_top` was read on the far shoe, or `shoe_welt` and `shoe_under` are swapped. | Reread them on the near shoe. |
| Front edges below the button look jagged, or a plain wedge remains | The traced opening is off the drawn edges. | Reread `opening`. |
| Drafting reports no gap between sleeve and jacket | The arms touch the body in the drawing. | Return to stage 1. |
| Dark blue flakes float near the shoulders or hair | The jacket was read as hair in stage 4. | Set `hull.tip` in `head.json` (stage 4, step 5) and rebuild the head. |
| The lapel notch sits higher than in the video at 60°–90° although the front matches | The notch height came from the drawing, and its depth line was not reread. | Reread `turn_collar.side` down to the notch corner, rebuild, and compare all ten directions. |
| A corner of the collar sticks out past the video at an angle | The back corner is rounded too far from the cloth. | Flatten the corner. Do not move the traced lines off the drawing. |
| A short brown line or a faint double arc shows at the tip of the shoulder | The outline of one part shows along another, or two seam lines overlap. | Render jacket, collar, and sleeve one at a time to find the part. Sink or trim only that part. |
| The edge line of the collar breaks into short pieces at some angles | The thin collar outline dips into the cloth beneath it. | Lower the cloth under the collar, never raise the collar, and check all ten directions. |

Edit only `marks.json`. Limit retries to four. Copy the results and report as in `character/05-body.md`.
