# Troubleshooting: body and clothes

Causes observed in real builds. If the whole character looks wrong, start with [Make it look like the character](likeness.md) instead. For jackets, see also the table in [Jacket](../character/05b-jacket.md).

| Symptom | Observed cause | Correction |
|---|---|---|
| The body looks bulky | Thigh or chest depth is too large. | Revisit the side view from the stage 2 full-body turntable. |
| The toes of the shoes point up | The camera was slightly elevated and caught the far shoe above the near one. | If `draft.py` detects a visible far foot, try a different source frame using `sides.py`. |
| A dark spot appears behind the apron, or the lower body looks flat | The apron wraps around the back and overlaps the legs. | The tool detects and handles a wraparound apron. |
| The head is oversized and the figure is five heads tall | The full-body, side, and rear views came from a head close-up. | Make the full-body turntable from the full-body front reference (stage 2, part B). |
| A one-sided accessory appears on both sides | The turntable prompt did not specify when it should be visible. | See stage 2 on asymmetric clothing. |
| A skin-colored spot appears in the cuff with a deeply bent elbow | The arm emerges through the sleeve. | Reduce the elbow bend. |
| The wrist or cuff splits when the arm bends | `cuff` or `wrist` was misread. | Reread both landmarks. |
| The wrist gets thin like a wrung cloth while the character walks or turns the palm | Half of the twist of the hand arrives at the wrist at once. | Add `"fore_twist": 0.82` to the landmarks. The forearm then takes most of the twist. The default is 0.5. Enlarge both wrists in a walk and with the palm turned up |
| The hand looks broad and the thumb base sticks out when the back of the hand faces forward | The hand is a fixed shape made for a side-on palm. | Set `hand_slim` to 1 in the landmarks ([Jacket](../character/05b-jacket.md)). Do not move the finger joints: every grip would have to be made again. |
| The collar has a double outline | `collar_tip` is off the tip in the illustration. | Place the landmark directly on the tip. |
| The bib corner has a white notch or green bleed | `bib_corner` or `side` is offset. | Read directly on the bib outline. |
| The leg pokes through the apron when raised | The knee height or hem height was misread. | Reread `knee_y` and `apron_hem_y`. |
| White gaps appear at the ends of the waist tie | The lowest `side` point is outside the tie. | Read the edge just above the tie. |
| A shoulder strap is cut off, or a line crosses the sleeve | Parts overlap in the wrong order or their outlines show through. | The tool handles this. Escalate if it recurs. |
| Hair ends look cut straight across | The strands were trimmed at one height. | The tool cuts each strand to its own length. |
| Fingers look short, thick, or fused at the base | The hands were modeled too thick. | Compare the source hand with the `hand` render. |
| Brown or white dots line an edge of clothing | Colors were sampled from wrinkles or outlines. | Sample `colors` from flat areas. |
| The same cloth has different colors from the front, side, and back | The drawings and the video have different light. | `draft.py` and `project.py` match the cloth colors to the front drawing. Read `colors` on plain cloth, and add the turntable so the match has frames to work with. |
| The collar or the shirt around a ribbon is stained with the ribbon color | The ribbon was painted onto the cloth behind it. | Trace `ribbon` in `marks.json`. It becomes a separate part. |
| Under the arms and on the sides the cloth is one flat color | No drawing shows it, and the full-body turntable was not found. | Check that `in/body.mp4` and `body-turn/angles.npz` exist and rebuild. The tool takes these areas from the three-quarter frames. |
| The arm is too thick or too thin from the side | Its depth was guessed. | Add `arm_side` to `marks.json`. |
| From the side the whole arm hangs in front of or behind its place in the drawing, although the front view is right | The upper arm of the standing pose points slightly forward or back. | Change the y value of both `UpperArm` entries of `stand` in `config.json` ([Body](../character/05-body.md), section C). The x value only twists the arm. |
| The apron and the trousers melt into each other at the back | Both have nearly the same color. | Add `apron_open` and `apron_hem_mid_y`. |
| The collar reads as a round neck | Its upper edge has the same height all around. | Compare the front opening with the drawing. For a jacket, trace `bust_collar`. For a shirt under an apron, report it; the opening is a fixed shape. |
| The waist and the tie look like one straight box | The cloth has no bulge above the tie and does not narrow inside it. | Report it to the coordinator. No landmark controls it yet. |
| The edge of a knot is clipped or blurred | The outline was traced on the inside of the drawn line. | Trace `bow` just outside the drawn outline. |
| Buttons look stretched at an angle, or show twice | The button was painted from the front onto a slanted surface, or from two views. | Paint each small detail from one view only: the one that faces it. |
| The forearm separates from the cuff when the elbow bends | Sleeve and arm bend at different heights. | Check `elbow_y` against `cuff`, then look at `shots.py … elbow`. |
| The apron bends with the leg like a tube when the character sits or lifts a knee high | The apron follows the leg bones. | Known limit. Avoid deep sitting and high knee raises, or give the apron its own bones ([Extend](extend.md)). Report it. |
| Shoes look large and boxy | The apron outfit uses a generic shoe. | Compare toe height, sole, and length with the side frame. Correct the shape before painting it. The jacket outfit traces the shoe (`shoe_top`, `shoe_welt`, `shoe_under`). |
| The neck looks too long | The extra length is often between collar and shoulder, not between chin and collar. | Measure both spans against the drawing. Lower head and collar together and keep the shoulders. |
| At three-quarter angles both legs merge into one | The feet stand exactly side by side. | In the standing pose turn the toes about 8° outward and set one foot slightly ahead of the other, about 1.4° at the hip. |
| The side and back of the trousers are one flat surface | The frames used there show the legs overlapping. | Report it to the coordinator. Paint each leg from the turntable frames in which the two legs are apart, using the frame closest to that direction. |
| The shoulders look like a box | The upper torso is too wide and the top of the sleeve too deep from front to back. | Narrow the torso above the armpit and slim the top of the sleeve in depth (`arm_side`). Compare at 30°–60° and from behind with the frame of the same angle. |
| The sleeve seam or the hem line wanders away from the drawing | The line follows the edge of the mesh. | Draw the seam and the hem in the picture on the cloth, where the reference has them, instead of taking them from the edge of a part. |
| With the arms raised the shoulder looks cut off, or a deep notch opens under the arm | The side of the torso does not follow the upper arm. | At armpit height let the side of the torso follow the arm about halfway, and the outer shoulder fully. Do not widen this to the front; it stretches pockets. |
| Shoulder skin comes out above the clothes when the arms rise | The shoulder bone moves skin that the cloth does not follow. | Do not raise the shoulder bones in the motion, or give skin and cloth the same weights there. Do not copy an angle from another character. |
| With one arm raised halfway sideways the shoulder looks detached from the sleeve | Known limit of the shoulder cap. | In held poses keep the elbow low. Look at the `arms` sheet at that angle before choosing the pose. |
| Trousers poke out past the hem of the jacket or apron at an angle | The two layers were compared only in front, side, and back views. | Compare the thickness of the layers with `shots.py … turn36`. |
| The torso breaks or clothes cut into each other in a bow | No check bends the torso far forward. | Pose a deep bow and look from 0°, 45°, and 90° before using it. |
| Background shows through a small gap at the crotch, or a pale strip runs along the hip | Two parts stop short of each other, or a highlight in the side drawing was painted there. | Run `holes.py`. Fill the gap with a backing in the same color just inside the edge, or reread the nearest landmark. |
| The chest stays rigid, or a necklace or hat tip does not move | Only the hair has springs. | See "Things that should sway" in [Viewer and app](../goals/viewer.md). |
| Hair tips or a chain sink into the body, or stop at the same place whatever their length | A collider or gravity decides where they rest, not their shape. | Check collider size and gravity before reshaping. |
| `check.py` fails only for the shoes in the side view | The far foot is visible above the near shoe, because the drawing looks slightly down. | Compare the near shoe by eye. If its outline fits, report the line and continue. |
| The bow or the knot looks like a flat plate from the side | It is a painted plate. | Build loops, tails, and knot as solids. See `help/extend.md`. |
| Body and video seem to disagree at the same angle | The head clip and the full-body clip turn at different speeds. Using the angles of one for the other was up to 15° off. | Run `turn.py` on each clip and use its own `angles.npz`. |
| Oval stains on the shoulder or back after pasting video frames | Small gathers were stretched. | Leave those areas out of the paste, or paste them at their own size. |
| A shine map read from the video gives dark horizontal bands and a green tint | Reading the brightness by surface direction mixes in the drawn strokes. We tried it four times. | Do not use it. Brighten and widen only the strokes of the highlight band. |
