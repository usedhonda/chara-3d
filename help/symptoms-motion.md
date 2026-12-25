# Troubleshooting: motion and camera

Causes observed in real builds. For fights, see also the table in [Fighting](../motions/fighting.md).

| Symptom | Observed cause | Correction |
|---|---|---|
| A sample motion fails with another body | Arm length differs. | Start with the most distant prop and move props 2 cm at a time toward the body. |
| The elbow passes into the torso | The prop sits too close. | Move it 2 cm forward and 3 cm outward. |
| The hand leaves the object | `from` and `to` do not match the object's motion. | Fit the moving interval inside `from` through `to`. |
| Fingers float or pass through a prop | Angles were specified manually. | Put only the object name in `grip` and let the solver calculate angles. |
| Fewer than four fingers make contact | The handle opening is narrow or nearby objects obstruct the grip. | Follow the validator's advice. For new props, use the grip dimensions in [Add a motion](../motions/README.md). |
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
| Striking, blocking, or falling looks wrong | — | See the [fighting guide](../motions/fighting.md). |
| The thumb stands up beside a cup or handle although the check passes | The check is satisfied once four other fingers touch. | In that entry under `hands` set `"turn"` and `"tilt"` (start at 15 and 0) so that the thumb wraps around. Judge from the `hands` sheet. |
| Grips or gestures break after a change of thumb length | Grips, and some apps, take contact points from the thumb bones. | Run every motion again. In the target app compare thumbs-up, victory sign, two-hand heart, and pinch before accepting a length. |
| The thumb looks too long in a gesture | An older `body.json` still has the long thumb. | Run `draft.py` again. Compare the visible thumb with the middle finger in several gestures. |
| The hips look sunken while walking | The stride is too long. | Lower `stride`, for example from 0.86 to 0.76, and watch from the side. |
| Hair flips inside out when the head drops quickly | The springs of the side and back hair are soft. | Raise `hair.side` in `body.json` in small steps (1.5 is the default; `draft.py` resets it), rebuild, and step through the fastest head movement. Some sway must remain. |
| Hair crosses the neck, collar, or face, only while moving | Only still turns were checked. | Play the same frames before and after every change to hair or motion. Count the frames in which hair covers the face. |
| Hair flies sideways for a few frames after a cut or a change of place | The springs kept the old position. | Reset the springs whenever a character is moved to a new place. |
| A hand held near the face slides over the eyes or hair | Its target was set from the shoulder while the head nods. | Set the target from the position and direction of the head. |
| A hand or prop cuts through hair, a hat, or another character | Only the torso was checked. | Play the motion with the check on every frame and look at hands and props near the head. |
| The irises leave the eye when seen from the side | Gaze was checked from the front. | Check left and right gaze in profile as well, above all when two characters face each other. |
| A face close-up shows only white in the far eye although the camera passed | The angle was measured from the body or the room while the head was turned. | Measure yaw and pitch from the head itself. Keep winks and eye contact within about 38°. |
| Someone leaves the frame between two actions, or a jump cuts off the head | Only the key moments were inspected. | Check on every frame that each head is inside the picture. Pull back and tilt up when it nears the edge. |
| A railing or wall seems to pass through the body | A hole was cut into it around the character. | Fade the whole object or move the camera. Never cut a hole in the shape of the body. |
| The room looks wrong or parts of it float | Areas without a photo were invented, or the floor was hidden for the camera. | Measure from photos, keep an edge of the floor visible, and compare the first wide shot with a photo before anything else. |
| A first-person shot shows a headless body or turns black | The head was hidden by part name, or the camera pulled back. | Hide the faces that follow the head bone, and never pull back while the head is hidden. |
| Slow motion stutters | Frames made for 60 fps are held longer. | Interpolate between poses at the slower speed. |
| A new film shows the old motion | A file with the same name was used. | Keep one output folder, move old clips aside, and compare the new film with the old one. |
