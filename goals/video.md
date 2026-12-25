# Goal: a video

Animate the finished character handling props or walking, then film it with a moving camera. The result must pass the checks on every frame.

Inputs are `$W/out/chara.vrm`, `$W/out/config.json`, and the sample scripts in `$S/motions/`. Write only to `$W/move` and `$W/out`.

## A. Run the samples

```
$PY $S/tools/move/act.py  $W/out/chara.vrm $S/motions/coffee.json $W/move/coffee.clip.json
$PY $S/tools/move/walk.py $W/out/chara.vrm $S/tools/move/data/walk.bvh $S/motions/carry.json $W/move/carry.clip.json
```

Allow each command one to two minutes to finish. The final result reports whether the numerical checks passed. If a check fails, the output lists numbered corrections. **Copy any printed replacement line into the script verbatim.** Apply one numbered correction at a time, then rerun the same command.

The checks measure all frames for at least four fingers in contact, at most 2.6 mm of finger penetration, fingers clear of vessel openings, at most 3 mm of foot sliding, at most 65° of wrist bend, sudden hand motion, at most 12 mm of arm penetration into the torso, elbows no more than 45° behind the shoulder, zero collisions, and stationary props when nobody is holding them.

The samples passed on bodies 1.5, 1.6, and 1.7 m tall. If something fails, first check that `wrist` and `side` were read correctly in stage 5. If they are correct, follow the correction from the tool.

## B. Make the scene

Change a sample or write a new script as described in [Add a motion](../motions/README.md). Keep the first version short: one place, one or two props, under 30 seconds.

## C. Camerawork

The presentation video uses a perspective camera that orbits the character. List shots in order in the script's `camera` field. Keep the sample shots when they suit the brief.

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
- Frame a face close-up near the front, at most 38° to the side and 18° up or down, measured from the direction the **head** faces. `act.py` measures this from the head bone and fails a shot outside it. A turned or tilted head uses up part of that range. For eye contact while `look` is `viewer`, keep yaw within ±15°.

- If a railing, post, or wall hides the character, fade the whole object or move the camera. Never remove it from the set or cut a hole around the body.

`act.py` and `walk.py` also check the camera. If only the camerawork changes, use `$PY $S/tools/move/camera.py script.json motion.clip.json`.

## D. Render and review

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

Watch the entire video at normal speed. If the reviewer cannot watch video, render large images every 0.5 seconds over the entire sequence using `sheet` for questions 1–5 and `show` with comma-separated timestamps for questions 6–8. All answers must be yes.

1. In every row of `hands`, do four fingers wrap around the prop with the thumb on the opposite side or on top of the handle? Does the thumb wrap too, instead of standing up? Is the wrist nearly straight, with a natural forearm? Aim for 20° or less even though the check allows 65°. Are heavy objects supported from below, and do soft objects dent under the fingers? Are fingers free from penetration, floating, and extending above the vessel opening?
2. Does the water fall straight down into the vessel? Does the lower stream stay in place as the spout turns? Does the liquid inside the vessel stay level while pouring?
3. Do the props stay put when unattended and remain clear of the tabletop surface?
4. Do the feet stay planted without sliding? Use the side-view video.
5. Is the character looking at what they are doing?
6. Do the eyes and mouth both contribute to the smile? Does the smile stay natural when combined with a head tilt?
7. Do clothes and hair stay out of the legs, body, and face through the whole clip? Do the hips and head move without a one-frame jump?
8. Does the camera stay clear of the body and props? Are important hand actions in frame and visible? Does the shot convey depth?

## If a check fails

1. Apply the replacement line verbatim if the first numbered issue provides one.
2. If the issue is only described in words, change just the item it identifies.
3. If the same prop causes excessive wrist bend twice in a row, move its `pos` and `keys` 3 cm toward the reaching hand and place it 25–32 cm in front of the body.
4. If an allowed contact such as a prop resting on a vessel is reported as an overlap, add the pair to `touch`.
5. For a camera issue, change only the named field in the specified shot.

If the same issue for the same hand and prop occurs after three consecutive fixes, stop and attach the script and full check output. The initial failure does not count toward the three attempts.

For any other defect, see [Motion troubleshooting](../help/symptoms-motion.md).

**Before delivery the user watches the film once at normal speed.** Neither a model nor a sheet of stills can judge motion.

### Repairing one hand

When a hand still looks wrong after the checks pass: capture that view, have an image model redraw only the arm, let the user choose, then correct finger shape, path of the arm, dents and shadows, in that order.

Report in at most 12 lines. Include the check result, number of corrections and changed lines, answers to all eight questions, and the timestamps and locations of remaining concerns. Save full check output in `$W/move/*.log`.
