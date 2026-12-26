# Viewer and app handoff

Part 1 makes a page to rotate and inspect the character. The rest hands the character to another app. Leave out the two motion files when no motion has been made.

## Interactive viewer

```
PY=$PY bash $S/tools/view/pack.sh $W/out/chara.vrm $W/out/config.json $W/out/chara.html $W/move/coffee.clip.json $W/move/carry.clip.json
node $S/tools/view/page.mjs $W/out/chara.html $W/out/page front='play=0&t=9&a=0' smile='face=Smile&view=Face' camera='play=0&t=10&cam=1'
```

The viewer is a single file that opens offline. Starting an animation runs the camera sequence defined in the script's `camera` section. Drag the view to take manual control and use the camera control to return to the scripted view. The second command opens the page and captures screenshots. It stops on page errors. Open the resulting images and inspect them. Then press every button in the browser on the machine the user will use; captures made here can miss defects. Turn off "eyes follow the camera" before judging where the character looks.

## Lightweight app version

```
$PY $S/tools/app/light.py $W/out/chara.vrm $W/out/chara-app.vrm
for v in chara chara-app; do for k in face pose half; do $PY $S/tools/body/shots.py $W/out $W/out/$v.vrm $W/out/$v-$k.jpg $k; done; done
for k in face pose half; do $PY $S/tools/app/light.py compare $W/out/chara-$k.jpg $W/out/chara-app-$k.jpg; done
```

Optional, before `light.py`, in this order: `$PY $S/tools/app/figure.py in.vrm out.vrm figure.json` makes the figure slimmer or fuller, and `$PY $S/tools/app/soft.py in.vrm out.vrm soft.json` adds soft movement to the chest or to ribbons. Neither overwrites its input; the settings are described at the top of each script. `light.py --lit 0.4` is for apps that light the character themselves, and `--names names.json` gives the meshes the names an app expects. Run the comparison on a build without `--lit`.

Known limits: the light version still shows a slightly wavy apron seam and small dark spots at the armpit in the elbow picture, and a slightly rough edge on a neck ribbon. After `figure.py`, look at the armpits with the arms raised. These tools were tried on one character and not yet inside a real app.

The first command limits the mesh to 150,000 triangles and each texture side to 1,024 pixels. It reports whether the output meets the app limits and leaves the face, eyes, and mouth intact. If the target app has different limits, append the triangle limit and texture limit in that order. The remaining commands compare the result with the full version. Also open the pairs side by side with the mouth open and the elbow and knee bent, and look for bright dots that the full version does not have; the average difference hides them. Deliver when both the limits and visual comparison pass. If any check fails, attach its output and stop with the original limits in place.

## App requirements table

Complete this table during stage 0, before building. If the app is unknown, fill it in once the target is chosen.

| Requirement | Skill output | What can go wrong | Target app requirement |
|---|---|---|---|
| Format | VRM 1.0, full and lightweight versions | Import fails | |
| Eye control through bones or expressions | Eye bones (`leftEye`, `rightEye`) | Eyes stay fixed | |
| Expression names | Standard VRM names (`happy`, `blink`, `blinkLeft`, `blinkRight`, `aa`, `ih`, `ou`, `ee`, `oh`, and others) and custom names (`laugh` for an open-mouth smile, `joy` for a closed-eye smile) | Brows or smiles do not appear | |
| Smile weight | `happy` keeps the eyes open and works at intermediate weights | A closed-eye smile at half strength can look like a squinting smirk | |
| Left and right winks | `blinkLeft` and `blinkRight` are winks and include the mouth. `closeLeft` and `closeRight` close one eyelid only | Identical shapes may be treated as a full blink; a blink on one side also moves the mouth | |
| How the app addresses expressions | By name | An app that counts by position needs the same order on every mesh | |
| Lighting | Unlit appearance preserves the illustration's colors | A lit material can shift the colors or wash out the face under strong light | |
| Triangle count | Full version about 240,000 and lightweight version up to 150,000 | Playback stutters | |
| Texture size | Full version up to 4,848 pixels per side and lightweight version up to 1,024 | App resampling can make textures blurry | |
| File size | Full version about 21 MB and lightweight version about 17 MB | Slow loading | |
| Fastest movement | Hair is the only part with secondary dynamics | Hair may flip on sudden head drops | |
| Finger length | Grips and gestures use the finger bones | Some apps take contact points from the thumb bones, so a new length moves them | |
| Character height and objects that must be reachable | Height from `height_m` in stage 5 | Hands cannot reach controls or characters look out of scale side by side | |

Check in the target app that the gaze moves left and right, blinks work, each wink closes only one eye, the mouth moves, and hair stays in place during the fastest motion. Step through the fastest head movement frame by frame. The hair must not flip or show its inside.

Look at the character in the role, position, and size the app will use. A pass with another character or a test scene does not count. If something is wrong, see [App troubleshooting](../help/symptoms-app.md).

## Your own render loop

The model has helper bones that keep shoulders, elbows, and wrists round. They are driven by VRM node constraints. `vrm.update(dt)` in three-vrm runs them. If your app updates the parts one by one, add this line every frame, after the pose and before the springs, or shoulders and wrists collapse when the arm turns:

```js
vrm.humanoid.update(); vrm.expressionManager?.update(); vrm.nodeConstraintManager?.update(); vrm.scene.updateMatrixWorld(true); vrm.springBoneManager?.update(dt);
```

For a browser app, `$PY $S/tools/app/webp.py in.vrm out.vrm` stores the pictures as WebP. Our file went from 43 MB to 10 MB (the size after `light.py` with 2,048-pixel textures). Use it only where `EXT_texture_webp` is supported, as in three.js.

### Making a file smaller without changing the picture

Some savings change nothing that is drawn: 16-bit triangle indices where a mesh has fewer than 65,535 points, dropping points that no triangle uses, storing identical data once, and repacking PNG pictures without loss. Two characters became 27–28% smaller this way. What was confirmed is the smaller file. The triangle count, draw calls, and picture memory stay the same. Do not promise faster loading or playback unless you measured it.

The skill has no tool for this step. If you write or use one, run it last, write to a new file, and check the result before replacing anything:

1. Compare the data, not the stored bytes, because the layout is meant to change. For every triangle corner compare position, normal, texture coordinate, joints, weights, and every expression shape. Compare the decoded pixels of every picture, including the color under transparent areas. Compare all remaining settings: nodes, bones, materials, expressions, and springs, with their names and order. The number of differences must be 0.
2. Render both files with the same views, expressions, and motion frames. If a pixel differs, render that view again on its own for both files before drawing a conclusion. In one comparison of 27 views, a single pixel differed by one level and the repeated pair was identical.
3. If a shared motion fails, check whether the bones that `clip.sash` refers to exist in that body. Only if they are missing, remove `clip.sash` from a copy made for the check. Leave the original clip alone.

Lossy WebP and fewer triangles are different changes. Judge those by eye at the closest view the app offers.

## Things that should sway

Only the hair has springs. For a chest, a necklace, a hat tip, or a long ribbon, the lead model adds them:

1. Add one bone per side or per link. A chain needs at least two links.
2. Let every layer at that place (skin, cloth, outline, straps) follow the bone by position only, so that no layer comes through another.
3. Set the stiffness from the speed of the motion and the size of the swing separately. A pendulum that hangs from the neck needs no gravity and a collider like a wall.
4. Render three strengths moving, side by side, and let the user choose. Users have chosen both a smaller and a larger swing than we recommended. If the user says that even the strongest one is not enough, compare further candidates above it. If the user has settled on one, stop there.
5. Check every file you deliver, not only the one you worked on. The step that adds sway may run for one export and not for the lit, unlit, full, or game version. Reopen each file and compare its bone names and spring count with the version the user chose. If a file is meant to stay without the sway, tell the user which one and why. In one build only one of four files had it, and we had reported otherwise.

## Replacing a character in a running app

1. Keep a copy of the current model and settings, and write down their checksums.
2. Do a dry run in a copy of the app. Do not open test screens on a machine that is broadcasting.
3. Switch, reload every page that shows the character, and look at the screen.
4. Know the command that switches back before you start.
5. Check that nobody else's change was lost.

**Motions made for the old body do not fit the new one.** Measure both skeletons first: total height with hair, height of the hip bone, distance from the hip bone to the top of the leg, arm length, shoulder width, hand size.

| What differs | What to do |
|---|---|
| Leg length | Scale the hip height and the steps by the ratio of the leg lengths. |
| The hip bone sits higher or lower above the legs | Subtract the old offset and add the new one, **both turned with the hip rotation**: `h' = (h − R·old)·k + R·new`. With a vertical shift alone, standing looks right, and a character that lies on the floor floats by several centimeters. |
| Arm length or shoulder width | Hands no longer meet props, fists, or the other character. Solve those moments again from the target point, or rerun `act.py` with the props moved closer. |
| Hand size and finger bones | Check every grip at large size. |
| Total height | Agree on whether it includes the hair, and scale the whole model, not the legs. |

Then look at the moments that a standing test never shows: lying down, a handstand, hands on a prop, a close-up in fast motion, and the final pose. Test **both** roles: in our game only one of the two characters ever fell in the test scene, and the floating one was the other.

## Before publishing

Confirm the right to every logo, artwork, photo, and song on the page and in the file. Keep private names and licensed art out of the public version. Set the license fields of the VRM ([Body](../character/05-body.md), section C); the default allows only the author.
