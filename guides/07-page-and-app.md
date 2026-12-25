# 7. Viewer and app handoff

## Interactive viewer

```
PY=$PY bash $S/tools/view/pack.sh $W/out/chara.vrm $W/out/config.json $W/out/chara.html $W/move/coffee.clip.json $W/move/carry.clip.json
node $S/tools/view/page.mjs $W/out/chara.html $W/out/page front='play=0&t=9&a=0' smile='face=Smile&view=Face' camera='play=0&t=10&cam=1'
```

The viewer is a single file that opens offline. Starting an animation runs the camera sequence defined in the script's `camera` section. Drag the view to take manual control and use the camera control to return to the scripted view. The second command opens the page and captures screenshots. It stops on page errors. Open the resulting images and inspect them.

## Lightweight app version

```
$PY $S/tools/app/light.py $W/out/chara.vrm $W/out/chara-app.vrm
for v in chara chara-app; do for k in face pose half; do $PY $S/tools/body/shots.py $W/out $W/out/$v.vrm $W/out/$v-$k.jpg $k; done; done
for k in face pose half; do $PY $S/tools/app/light.py compare $W/out/chara-$k.jpg $W/out/chara-app-$k.jpg; done
```

The first command limits the mesh to 150,000 triangles and each texture side to 1,024 pixels. It reports whether the output meets the app limits and leaves the face, eyes, and mouth intact. If the target app has different limits, append the triangle limit and texture limit in that order. The remaining commands compare the result with the full version. Deliver when both the limits and visual comparison pass. If any check fails, attach its output and stop with the original limits in place.

## App requirements table

Complete this table during stage 0, before building. If the app is unknown, fill it in once the target is chosen.

| Requirement | Skill output | What can go wrong | Target app requirement |
|---|---|---|---|
| Format | VRM 1.0, full and lightweight versions | Import fails | |
| Eye control through bones or expressions | Eye bones (`leftEye`, `rightEye`) | Eyes stay fixed | |
| Expression names | Standard VRM names (`happy`, `blink`, `blinkLeft`, `blinkRight`, `aa`, `ih`, `ou`, `ee`, `oh`, and others) and custom names (`laugh` for an open-mouth smile, `joy` for a closed-eye smile) | Brows or smiles do not appear | |
| Smile weight | `happy` keeps the eyes open and works at intermediate weights | A closed-eye smile at half strength can look like a squinting smirk | |
| Left and right winks | Separate shapes for each side | Identical shapes may be treated as a full blink | |
| Lighting | Unlit appearance preserves the illustration's colors | A lit material can shift the colors or wash out the face under strong light | |
| Triangle count | Full version about 240,000 and lightweight version up to 150,000 | Playback stutters | |
| Texture size | Full version up to 4,848 pixels per side and lightweight version up to 1,024 | App resampling can make textures blurry | |
| File size | Full version about 21 MB and lightweight version about 17 MB | Slow loading | |
| Fastest movement | Hair is the only part with secondary dynamics | Hair may flip on sudden head drops | |
| Character height and objects that must be reachable | Height from `height_m` in stage 5 | Hands cannot reach controls or characters look out of scale side by side | |

Check in the target app that the gaze moves left and right, blinks work, each wink closes only one eye, the mouth moves, and hair stays in place during the fastest motion.
