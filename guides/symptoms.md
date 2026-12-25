# Troubleshooting

Look up a defect here before adjusting parameters. The causes below were observed in prior builds.

## Face and hair

| Symptom | Observed cause | Correction |
|---|---|---|
| The face looks flat | The fit used the silhouette alone. | Check that stage 3 validation ran. Reread the outer eye and mouth corner landmarks. |
| The nose looks wrong as the head rotates | The nose was measured from the front illustration. | Read the nose tip from each 30° and 45° frame on both sides (stage 3, step 3). |
| The far cheek is off on one side | The face in the illustration is slightly tilted. | Try `straighten.py` if validation fails. |
| The nose looks doubled at an angle | The original nose outline is still on the skin texture. | Check `paint.jpg` for remaining nose lines. |
| The nose looks sharp as a blade, or the mouth has a step | The nose strength or hardness was changed. | Restore defaults and reread the landmarks. |
| Only the eyebrow outlines remain, or the brows are offset | `browL` or `browR` was omitted, or a hidden brow was measured under the fringe. | Read the visible brow (stage 4, step 2). |
| The background shows through gaps in the hair | The preview came from `look.py`. | Check a rendered VRM view. Gaps that persist may come from hair movement in the turntable (stage 2). |
| The irises shift upward or become solid black | A bright lower iris was classified as skin. | This is handled by the tools. If it recurs, check whether the lower iris edge is lighter than the skin. |
| One eyelid outline is smaller | Hair covers one eye. | The tool uses the opposite eye. Choose a reference with visible eyes if both are obscured. |
| Skin-colored patches or holes appear in the hair or crown | Highlights were classified as skin. | This is handled by the tools. Escalate if the defect remains in `hair.jpg`. |
| Hair merges with a collar or necklace | Both are dark. | Set `"hull": {"tip": y}` in `head.json`, with the y-coordinate of the hair tip (stage 4, step 5). |
| A vertical line appears on the nose or cheek at 45° | The surface recedes too suddenly. | Check at 45° and in a full turn. It may be invisible head-on and at 30°. Escalate if present. |
| The eye opens during a smile-to-wink transition | VRM `overrideBlink` suppresses the blink. | Use `none` for app-controlled layering and resolve overlaps in the app. |
| A straight line appears beneath the lashes at strong downward gaze | There is too little room for the eye artwork to move. | Reduce downward gaze and tilt the head down. |
| A thin fragment appears on the cheek | It is a trace from a strand across the face. | The tool removes thin strands. Escalate for remaining thick strands. |
| A black line or triangle appears under the chin | The outline wraps under the chin. | This is handled by the tools. Check that `jaw_rise` was not set to zero if it recurs. |
| The smile looks unnatural | The mouth moved without the eyes, or the corners were pulled too far. | Coordinate the lower lids, brows, and mouth. Use a drawn reference to guide custom shapes. Escalate changes to the default `happy`, `laugh`, or `joy` presets. |
| An outline remains as the mouth opens | Skin and outline move separately. | The tool handles this. Escalate if it recurs. |
| The character still looks at the camera when looking sideways | There is too little iris travel. | Escalate to the coordinating model. |

## Body and clothes

| Symptom | Observed cause | Correction |
|---|---|---|
| The body looks bulky | Thigh or chest depth is too large. | Revisit the side view from the stage 2 full-body turntable. |
| The toes of the shoes point up | The camera was slightly elevated and caught the far shoe above the near one. | If `draft.py` detects a visible far foot, try a different source frame using `sides.py`. |
| A dark spot appears behind the apron, or the lower body looks flat | The apron wraps around the back and overlaps the legs. | The tool detects and handles a wraparound apron. |
| The head is oversized and the figure is five heads tall | The full-body, side, and rear views came from a head close-up. | Make the full-body turntable from the full-body front reference (stage 2, part B). |
| A one-sided accessory appears on both sides | The turntable prompt did not specify when it should be visible. | See stage 2 on asymmetric clothing. |
| A skin-colored spot appears in the cuff with a deeply bent elbow | The arm emerges through the sleeve. | Reduce the elbow bend. |
| The wrist or cuff splits when the arm bends | `cuff` or `wrist` was misread. | Reread both landmarks. |
| The collar has a double outline | `collar_tip` is off the tip in the illustration. | Place the landmark directly on the tip. |
| The bib corner has a white notch or green bleed | `bib_corner` or `side` is offset. | Read directly on the bib outline. |
| The leg pokes through the apron when raised | The knee height or hem height was misread. | Reread `knee_y` and `apron_hem_y`. |
| White gaps appear at the ends of the waist tie | The lowest `side` point is outside the tie. | Read the edge just above the tie. |
| A shoulder strap is cut off, or a line crosses the sleeve | Parts overlap in the wrong order or their outlines show through. | The tool handles this. Escalate if it recurs. |
| Hair ends look cut straight across | The strands were trimmed at one height. | The tool cuts each strand to its own length. |
| Fingers look short, thick, or fused at the base | The hands were modeled too thick. | Compare the source hand with the `hand` render. |
| Brown or white dots line an edge of clothing | Colors were sampled from wrinkles or outlines. | Sample `colors` from flat areas. |

## Motion

| Symptom | Observed cause | Correction |
|---|---|---|
| A template fails with another body | Arm length differs. | Start with the most distant prop and move props 2 cm at a time toward the body. |
| The elbow passes into the torso | The prop sits too close. | Move it 2 cm forward and 3 cm outward. |
| The hand leaves the object | `from` and `to` do not match the object's motion. | Fit the moving interval inside `from` through `to`. |
| Fingers float or pass through a prop | Angles were specified manually. | Put only the object name in `grip` and let the solver calculate angles. |
| Fewer than four fingers make contact | The handle opening is narrow or nearby objects obstruct the grip. | Follow the validator's advice. For new props, use the stage 6 dimensions for unlisted objects. |
| The wrist bends awkwardly during a pour | The spout points directly sideways. | Adjust `yaw` during the pour to around 30°. The check reports where. |
| The eyes do not move | Gaze is configured without eye bones. | Check the bone-driven gaze line from `light.py` and render left, right, up, and down with `shots.py … gaze`. |
| A prop floats before the hand reaches it | It starts moving before `from`. | Advance `from` by at least 0.05 seconds. |
| The hand passes through another prop | Something blocks the reach path. | Extend `reach` by 0.3 seconds and move the prop 4 cm aside. |
| Hot water falls diagonally or sways with the spout | The stream was drawn from the spout to the container as a straight line. | The tool drops each particle under gravity from its release point. If the water misses, move the spout over the opening. Limit spout rotation to half a turn per second. |
| The liquid surface tips with its container | Its surface is attached to the container. | The tool keeps the surface horizontal. |
| The feet appear to slip when walking | A following camera makes the floor appear to move. | Capture a test with a fixed camera using `FOLLOW=0`. |
| The scene looks flat | The shot is orthographic or entirely in profile. | Use perspective via `film.py … show`. Add a shot that orbits at least 90°. |
| A prop jumps for one frame | Body and props use different loop counts. | The tools use `lap` for both. |
| A face close-up differs from the source | The camera is high and oblique or too close with a wide lens. | Shoot near head-on with a 60–70 mm lens. |
| The character leaves the frame in a side shot | The shot runs too long. | Reduce `SECONDS_`. |
| Striking, blocking, or falling looks wrong | — | See the [fighting guide](09-fight.md). |
| A hand pose looks wrong on DJ gear | — | See the [DJ guide](10-dj.md). |

## Workflow

| Symptom | Observed cause | Correction |
|---|---|---|
| Each fix breaks an area that already passed | Tuning continued past the pass threshold. | Stop when the stage passes, and keep the previous version. |
| The numbers pass but the result looks wrong | The check does not measure that property. | Inspect full-size output and record the issue here. |
| The rendered image is entirely white | The framing range was supplied in meters. | Supply the range in pixels from the full-body image. |
| A command fails with “file not found” | A previous command changed the working directory. | Include the full paths or explicitly set the working directory for each command. |

Add one row when you fix a previously undocumented defect.
