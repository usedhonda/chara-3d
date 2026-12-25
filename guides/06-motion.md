# 6. Motion

Use a JSON script to animate handling props and walking while carrying them. The result must pass the checks on every frame.

Inputs are `$W/out/chara.vrm`, `$W/out/config.json`, and the templates in `$S/templates/`. Write only to `$W/move` and `$W/out`.

Coordinates are in meters. Positive x is the character's left, positive y is up, and positive z is forward. The floor is y = 0. The character stands at the origin facing positive z. The script's `fit` field adapts table and prop heights to the character's height. Keep the adjusted coordinates.

## A. Run the templates first

```
$PY $S/tools/move/act.py  $W/out/chara.vrm $S/templates/coffee.json $W/move/coffee.clip.json
$PY $S/tools/move/walk.py $W/out/chara.vrm $S/tools/move/data/walk.bvh $S/templates/carry.json $W/move/carry.clip.json
```

Allow each command one to two minutes to finish. The final result reports whether the numerical checks passed. If a check fails, the output lists numbered corrections. **Copy any printed replacement line into the script verbatim.** Apply one numbered correction at a time, then rerun the same command.

The checks measure all frames for at least four fingers in contact, at most 2.6 mm of finger penetration, fingers clear of vessel openings, at most 3 mm of foot sliding, at most 65° of wrist bend, sudden hand motion, at most 12 mm of arm penetration into the torso, zero collisions, and stationary props when nobody is holding them.

The templates passed on bodies 1.5, 1.6, and 1.7 m tall. If something fails, first check that `wrist` and `side` were read correctly in stage 5. If they are correct, follow the correction from the tool.

## B. Edit or write a script

Copy a template into `$W/move/` before editing it. **Specify what moves, when and where it goes, and which hand holds it.** The tool computes wrist orientation, finger curl, and the approach path from the prop shape. Leave finger angles out of the script.

| Field | Meaning |
|---|---|
| `fit` | Hip height in meters of the body used to write the script. The table, props, and camera shift vertically to account for the height difference. Leave this out when the script is fitted to a specific table in a room |
| `set` | Props, with `shape` from the table below, `pos` [x,y,z], `yaw` in degrees, and optional `on` to place a prop on another prop. In that case `pos` is relative to the supporting prop |
| `set.*.keys` | Prop keyframes as `[time in seconds, [x,y,z], yaw, tilt]`. Positive tilt lowers the spout |
| `set.*.pivot` | Point around which the prop tilts, such as `spout` |
| `set.*.lift` / `circle` | An arcing lift `[start, end, height]`, or a circular path `[start, end, radius, revolutions per second]` |
| `hands.left/right` | Entries in time order. Use `grip` (`prop.grip_name`) or a resting `spot` whose y is the tabletop height. Specify `from` and `to` for the hold, `reach` for the approach in seconds (default 0.9), and `leave` for release in seconds (default 0.7). If earlier `leave` plus later `reach` exceeds the time from the first `to` to the next `from`, increasing them will have no effect. Move the first `to` 0.3 seconds earlier. Add `"pose": "rest"` only to rest the hand in midair |
| `streams` | Poured water. Set `from` and `to` to `prop.point` and `t` to the pouring interval. Water falls vertically under gravity, so align the spout directly above the receiving opening. If it misses, the check prints the line to correct |
| `levels` | Fill level in the vessel as `[time in seconds, 0–1]` |
| `look` | Gaze target as `[time in seconds, "viewer" or "prop.point"]` |
| `lean` `turn` `tilt` `nod` | Lean the body forward, turn it sideways, tilt the head, or nod. Use `[time in seconds, degrees]` |
| `face` `blink` | Expression keyframes such as `[time in seconds, {"happy": 0–1}]` and a list of blink times. `happy` is a closed-mouth smile, `laugh` an open-mouth smile, and `joy` a closed-eye smile. Use 0.1–0.3 during work and 0.7–1 when looking at the viewer |
| `touch` | Pairs of props allowed to touch, such as a prop resting on a vessel |
| `camera` | Presentation camera. See part D |

| Prop | Grip points | Landmarks |
|---|---|---|
| kettle | handle | spout, center |
| server | handle | spout, top, center, bottom |
| dripper | handle | bed, hole, center |
| mug | handle, side | top, bed, center |
| tray | left, right | top, center |
| stand (raised holder for a used dripper), dish, table | None | top |

Rules:

- Assign only one prop to each hand at a time. Leave at least one second between the previous `to` and the next `from` when switching props.
- Keep prop motion within its hold interval, with 0.05 seconds of margin at each end.
- Place a prop on the side of the hand that uses it. The right hand uses negative x. The easiest reach is 25–32 cm forward along z and no more than 27 cm sideways.
- For a right-hand pour, use a `yaw` of around 30° and angle the spout toward the body. Reverse it for the left hand. This lets the character pour with a simple wrist turn.
- When resting a hand on the table, place it at least 4 cm inside the edge and at least 13 cm from the center of other props.
- For a different table height, give `table` an `"opt": {"h": height}` entry and shift y for all props on top by the same amount. If the table is too high, add a footstool with negative y in its `pos` and subtract the footstool height from all y coordinates.
- Make one change at a time and use the commands in part A to check it.

### Define a custom prop

Create `shapes.py` next to the script and add `"shapes": "shapes.py"` to the script. Follow `mug` in `$S/tools/move/props.py`. Start with `from props import *` and end with `SHAPES = dict(name=builder_function)`.

| Grip `pose` | Use | `at` (grip center) | Geometry |
|---|---|---|---|
| `bar` | Handle or rod | Center of the straight vertical section | Radius 6–9 mm. Leave at least 26 mm between the handle and the vessel, and at least 13 mm from the lower end to the base |
| `side` | Cup, can, or bottle | `[radius, grip_height, 0]` | Radius up to 45 mm |
| `tray` | Tray or plate | Bottom face, 30 mm inside the rim | Use `rim` to define the upper ring of the rim |

For an open vessel, set `lid=(opening_radius, opening_height)` so fingers stay clear of the opening.

### Place the scene in a room

Use `"room": {"file": "room.glb", "pos": [x,y,z], "yaw": degrees, "scale": factor, "bg": "#hex"}`. Place it in the script's coordinate system. The room appears only in the presentation video. When the room already contains the table, set `"room": true` on the script's `table` entry. This keeps that table available for hand placement and leaves it out of the render. Replace only `file` to switch rooms. GLBs compressed with Draco or meshopt are unsupported.

## C. Walking

`walk.bvh` is one cycle of walking in place. In `carry.json`, adjust `stride` (stride scale), `width` (distance between the feet, in meters), `toe_out` (outward toe angle), and `lean`. A planted foot stays on one point on the floor. The hands use the same grip calculation as in part A.

## D. Camerawork

The presentation video uses a perspective camera that orbits the character. List shots in order in the script's `camera` field. Keep the template shots when they suit the brief.

```
"camera": {"mm": 50, "shots": [
  {"t": [0, 3.6], "yaw": [-115, -60, -28], "up": [24, 14, 9], "see": [2.6, 1.9, 1.35], "at": ["hips", "chest", [-0.05, 1.12, 0.2]], "mm": 35}, …
```

| Field | Meaning |
|---|---|
| `t` | `[start, end]` in seconds. Start where the previous shot ends. Use at least 1.2 seconds |
| `yaw` `up` | Camera yaw and downward viewing angle in degrees. Yaw 0 is in front and 90 is on the character's left |
| `see` | Height of the visible area at the target, in meters. Use at least 1.8 for wide shots, 1.0–1.5 for waist-up shots, and at most 0.7 for close-ups |
| `at` | Framing target. Use `head`, `chest`, `hips`, `hands`, `feet`, or `[x,y,z]` |
| `mm` | Focal length. Use 28–35 for wide shots, 45–50 for hands, and 60–70 for faces |

A single value stays fixed. An array gives waypoints that the camera visits in order, easing at the beginning and end.

- Cut between actions. Move in for important hand movements such as pouring or lifting, then pull out on a broad orbit.
- Include at least one orbit of 90° or more. Avoid consecutive static side views.
- Frame a face close-up near the front, with yaw within ±40° and `up` no more than 18°. For eye contact while `look` is `viewer`, keep yaw within ±15°.

`act.py` and `walk.py` also check the camera. If only the camerawork changes, use `$PY $S/tools/move/camera.py script.json motion.clip.json`.

## E. Render and review

```
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/coffee.clip.json $W/move/coffee.jpg sheet 1,3,5,8,11,15,17,19,21,24,26 25 -250,150,1250,1100
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/coffee.clip.json $W/move/coffee-cam.jpg show 1,3,5,7,9,11,13,16,19,22,24,26
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/coffee.clip.json $W/out/coffee.mp4 show
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/carry.clip.json $W/move/carry.jpg sheet 0,0.17,0.34,0.51,0.68,0.85 60
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/carry.clip.json $W/out/carry.mp4 show
SIZE=960,720 FOLLOW=0 SECONDS_=2 $PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/carry.clip.json $W/out/carry-side.mp4 video 90 -1660,-215,820,1645
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/coffee.clip.json $W/move/coffee-hands.jpg hands
$PY $S/tools/move/film.py $W/out $W/out/chara.vrm $W/move/carry.clip.json $W/move/carry-hands.jpg hands
```

`show` renders the perspective presentation view with the scripted camera. `sheet` and `video` use a fixed orthographic camera for inspection. `hands` creates one row per grip with five views from left to right: finger side, back of the hand, thumb side, just before grasping, and just after letting go. For many grips, append a comma-separated selection such as `1,2,3`. Foreground props can be clipped for inspection, which can leave apparent floating fragments. Separate videos can render in parallel.

The extra arguments for `sheet` and `video` are viewing direction in degrees (0 is in front and 90 is on the character's left) and the crop in full-body illustration pixels (`left,top,right,bottom`).

Watch the entire video at normal speed. If the reviewer cannot watch video, render large images every 0.5 seconds over the entire sequence using `sheet` for questions 1–5 and `show` with comma-separated timestamps for questions 6–7. All answers must be yes.

1. In every row of `hands`, do four fingers wrap around the prop with the thumb on the opposite side or on top of the handle? Are fingers free from penetration, floating, and extending above the vessel opening?
2. Does the water fall straight down into the vessel? Does the lower stream stay in place as the spout turns? Does the liquid inside the vessel stay level while pouring?
3. Do the props stay put when unattended and remain clear of the tabletop surface?
4. Do the feet stay planted without sliding? Use the side-view video.
5. Is the character looking at what they are doing?
6. Do the eyes and mouth both contribute to the smile? Does the smile stay natural when combined with a head tilt?
7. Does the camera stay clear of the body and props? Are important hand actions in frame and visible? Does the shot convey depth?

## If a check fails

1. Apply the replacement line verbatim if the first numbered issue provides one.
2. If the issue is only described in words, change just the item it identifies.
3. If the same prop causes excessive wrist bend twice in a row, move its `pos` and `keys` 3 cm toward the reaching hand and place it 25–32 cm in front of the body.
4. If an allowed contact such as a prop resting on a vessel is reported as an overlap, add the pair to `touch`.
5. For a camera issue, change only the named field in the specified shot.

If the same issue for the same hand and prop occurs after three consecutive fixes, stop and attach the script and full check output. The initial failure does not count toward the three attempts.

Report in at most 12 lines. Include the check result, number of corrections and changed lines, answers to all seven questions, and the timestamps and locations of remaining concerns. Save full check output in `$W/move/*.log`.
