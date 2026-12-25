# 2. Generate the turntable videos

Prepare two 12-second videos, each showing one full revolution. The **head video** (from `in/face.png`) provides depth for the face and hair. The **full-body video** (from `in/front.png`) provides side and back views of the body.

Any suitable image-to-video service can work. In December 2026, both videos passed using the free plan of Meta's Muse and one front-facing illustration. Get the user's permission before sending their artwork to an external service and show them the service's model-training settings. If a setting is changed for the video, change it back afterwards and confirm on screen. Do not automate a login; use the official command-line tool or let the user sign in.

Use the video for shape. The selected front-facing illustration supplies the facial lines and colors. Ask the video service for videos only. Independently generated side and back stills can change the body proportions.

## A. Head video

1. Attach only `in/face.png`. Submit the head prompt below once, replacing the examples in braces with the character's own clothing and hair and removing the braces.
2. Save the result as `$W/in/turn.mp4`. Use a square video at least 720 pixels across. Audio is unnecessary. A chat page can hold several videos, so confirm that the downloaded file is about 12 seconds long and starts from your illustration.
3. Run `$PY $S/tools/lib/turn.py $W/in/turn.mp4 $W/turn @0=0 @12=360`. For another duration, change the 12. Pin only the start and the end; the tool reads the angles between them from the movement in the picture. **Never pin 90° at 3 seconds because the prompt asked for it.**
4. If the final line reports a pass, open `$W/turn/turn.jpg` and check:
   - No eyes close in any frame.
   - Around 3 seconds the nose points left on screen, around 6 seconds the head faces straight back, and around 9 seconds the nose points right. Look at these four moments yourself even when `turn.py` passes. One of our clips turned right, back, and right again, and never showed the left side; `turn.py` now reports this as `reverse` with the seconds. For the opposite rotation, reverse the video in time with `ffmpeg -i input.mp4 -vf reverse -an output.mp4`.
   - The first and last frames have the same shape, and the hair length stays constant.

## If validation fails

| Symptom | Action |
|---|---|
| Blinking or moving lips | Verify the prompt includes “painted statue” and “no blink”, then regenerate. |
| Incomplete turn or a pause | Verify the prompt includes the orientation at each timestamp, then regenerate. |
| Large landmark drift | Look for swaying hair. Verify “carved solid block” and “No wind” in the prompt, then regenerate. |
| First frame differs from the artwork | The service did not receive the image as the first frame. Use its image-to-video mode. |

If the outline in the video itself deforms or jumps, replace the video. No amount of work on the 3D fixes a broken reference.

Leave minor color changes alone. Take colors from the selected illustration. Limit retries to three, then ask the user whether to try a different service.

## B. Full-body video

1. Prepare the first frame: `$PY $S/tools/body/first.py $W/in/front.png $W/in/body-first.png`. This removes adjacent fragments and centers the original figure in a portrait 9:16 frame.
2. Attach only `body-first.png` and submit the full-body prompt below once. Save the video as `$W/in/body.mp4`. 720×1280 is sufficient.
3. Validate with `$PY $S/tools/lib/turn.py $W/in/body.mp4 $W/body-turn @0=0 @12=360`. If it passes, inspect `$W/body-turn/turn.jpg`. The picture labeled 90 must be a true profile and the one labeled 180 a true rear view. In our two videos the profile came at 3.9 and 2.6 seconds, not at 3; pinning `@3=90` shifted every angle by up to 30°, so the clothes were painted from the wrong frames and the 3D was compared with the wrong view. In addition to the head-video checks, verify that the feet stay still, the arm angles stay constant, and the head remains the same size as in the first frame. Stage 5 builds from the true profile and the true rear view, then checks the finished body against the whole turn. Keep `$W/body-turn/angles.npz`. Uneven speed and a standstill of up to 1.5 seconds are harmless because the angles are read from the picture. A blink in this video is harmless too.
4. Extract the side and back views. The tool takes the frames at 90° and 180° from `$W/body-turn/angles.npz`, so run step 3 first.

   ```sh
   $PY $S/tools/body/sides.py $W/in/body.mp4 $W/in
   $PY $S/tools/body/prep.py $W/in/front.png $W/in/side.png $W/in/back.png $W/body
   ```
5. If validation passes, open `$W/body/prep.jpg` and check that all three images have the same clothing details and that the nose points left in the profile. `prep.py` compares the height of matching lines in many narrow bands and prints each band. `NOT JUDGED` means the front and the side of this outfit share too few lines. It is not a pass, and the command returns an error so that nobody mistakes it for one: compare eyes, chin, waist, hems, and soles by eye and write down the result. A failure means that the proportions differ from the front view. Append the side and rear timestamps to the `sides.py` command (for example, `3.3 6.2`), adjust in 0.1-second increments, and regenerate the video if that still fails. A slightly raised far foot can be left alone because stage 5 detects it.

### Asymmetric outfits

For a sash or accessory on only one side, specify which side and the times when each item is visible. Otherwise the service may duplicate it or drop it mid-turn. For example: `The red sash hangs only on her left hip: visible from 0 s to 5 s, hidden behind the body from 7 s to 11 s.`

If the service accepts keyframes, you can supply side and rear stills at 3, 6, and 9 seconds for the full-body video only. Avoid locking intermediate frames in the head video because individually generated views can disagree in 3D and cause an abrupt change in shape.

Request one clip at a time. Some services stall when asked to make both together.

## Head prompt

```
Make exactly one video from the attached picture. Use the attached picture itself as the first frame. Do not redraw or restyle it, and do not make any still images.
Length 12 seconds, 720p, square 1:1 (if square is not possible, use the closest ratio and keep the whole head and hair in frame). No sound.

Prompt:
Turntable reference for 3D modelling, hand-drawn anime style, close-up of the head. A perfectly still, rigid painted statue of a young adult woman stands on a motorised turntable. The motor turns the statue one full 360-degree revolution at one constant speed, 30 degrees every second, always in the same direction: no easing in, no easing out, no pause. 0 s: exact front. 3 s: exact profile, nose pointing to the left edge. 6 s: exact back, no face visible. 9 s: exact profile, nose pointing to the right edge. 12 s: exact front again, identical to the first frame.
Her eyes are painted open on the statue: both eyes stay wide open in every frame. No blink, no change of gaze, the closed gentle smile never changes.
The camera is locked off: no zoom, no pan, no tilt, no cut. Extreme telephoto, orthographic view. The vertical axis of the turntable is the centre line of the picture. The top of the head, the eyes, the chin and the hair tips stay at exactly the same height in every frame.
Head, hair, neck, {collar, apron straps} and shoulders turn together as one solid object. The {black bob} hair is one carved solid block: strand lines, parting, bangs and tips are fixed to the head and only move because the block rotates. No wind.
Behind: {the hair has the same length and roundness; the white collar goes round the neck; two green apron straps run straight down the back over the white shirt}.
Same outlines, same shading, same colours, flat even light that never changes, no moving highlights, no shadows. Plain flat cream background. No text.

After the video is made, stop. Do not make a second one, do not buy or upgrade anything, and do not send it anywhere else.
```

## Full-body prompt

```
Make exactly one video from the attached picture. Use the attached picture itself as the first frame. Do not redraw or restyle it, and do not make any still images.
Length 12 seconds, 720p, portrait 9:16 (720x1280). No sound.

Prompt:
Turntable reference for 3D modelling, hand-drawn anime style, full body from the top of the hair to the soles of the shoes. A perfectly still, rigid painted statue of a young adult woman stands on a motorised turntable. The motor turns the statue one full 360-degree revolution at one constant speed, 30 degrees every second, always in the same direction: no easing in, no easing out, no pause. 0 s: exact front. 3 s: exact profile, nose and toes pointing to the left edge. 6 s: exact back, no face visible. 9 s: exact profile, nose and toes pointing to the right edge. 12 s: exact front again, identical to the first frame.
The statue never moves by itself: no steps, no weight shift, no swinging arms, no blink, no change of expression. Both arms keep exactly the same angle to the body, both feet keep exactly the same position on the turntable. Her body proportions never change: the head stays exactly as small as in the first frame, the legs stay exactly as long.
The camera is locked off at waist height: no zoom, no pan, no tilt, no cut. Extreme telephoto, orthographic view, no perspective. The vertical axis of the turntable is the centre line of the picture. The top of the head, the chin, {the waist tie, the apron hem} and the soles stay at exactly the same height in every frame. The whole figure stays inside the frame in every frame.
Hair and clothes are one carved solid block with the body: {the black bob hair, the apron and the trousers} do not sway. No wind.
Behind: {the hair has the same length and roundness; the white collar goes round the neck; two green apron straps run straight down the back over the white shirt to the waist tie; no bow and no knot at the back; the apron is open at the back and the black trousers show through the opening}.
Same outlines, same shading, same colours, flat even light that never changes, no moving highlights, no shadows, no visible turntable, no floor line. Plain flat cream background. No text.

After the video is made, stop. Do not make a second one, do not buy or upgrade anything, and do not send it anywhere else.
```
