# Vocabulary for giving clear instructions

Pair each technical term with the relevant measurement, tool, and acceptance threshold. Replace vague requests such as “smoother,” “a little,” or “bolder” with the vocabulary below. Give numeric targets for shapes and positions. For visual direction, such as cinematography, describe the effect you want and let validation enforce technical limits. Use up to three terms relevant to the stage, and avoid repeating the guide.

## Artwork and turntables

| Term | Meaning | Example instruction |
|---|---|---|
| A-pose | Standing with the arms lowered and held slightly away from the body | Use an A-pose, with empty hands and feet shoulder-width apart. |
| Three-view reference | Front, side, and rear views aligned to the same heights | Use front, exact subject-left profile, and exact rear views. Align the crown, waist, and floor across all three. Check with `prep.py`. |
| Orthographic projection | A view without perspective distortion | Use orthographic projection for measurement and comparison. |
| Turntable | A subject rotating at a defined rate on a platform | Hold the camera fixed and rotate the subject and platform through 360° in 12 seconds, at a constant 30° per second. Check with `turn.py`. |

## Face and head

| Term | Meaning | Example instruction |
|---|---|---|
| Landmark | A reference point such as the iris center, inner eye corner, or mouth corner | Read the named landmark in the named image to within 2 pixels on the enlarged reference grid. |
| Texture projection | Mapping the source image onto the model | Project the front view orthographically. Preserve the original pixels and colors. |
| Unlit | A material whose appearance is independent of lighting | Use an unlit material with tone mapping disabled. |
| Alpha mask | A hard cutout based on texture transparency | Use an alpha mask along hair edges and knots, with no layered translucency. |
| Blend shape | A shape difference weighted between 0 and 1 | Use blend shapes for `happy`, `laugh`, `joy`, `blink`, `blinkLeft`, `blinkRight`, `aa`, `ih`, `ou`, `ee`, and `oh`. Check the front view and both 45° views. |

## Body and assembly

| Term | Meaning | Example instruction |
|---|---|---|
| Silhouette | The outer contour | Measure the mean contour error in pixels against the source. Run `check.py`. |
| Rig, humanoid | A skeleton with standardized bone names | Use a VRM 1.0 humanoid rig with finger and eye bones. |
| Skin weights | The influence each bone has over each vertex | Raise the knee and check that the leg stays clear of the apron. |
| Inverted-hull outline | An outline drawn with a slightly expanded, back-facing mesh | Use inverted hulls, and tuck the outline inside at part seams. |
| Spring bone | A bone that follows motion with a delay | Use spring bones for the hair. Keep it outside the colliders. |
| Z-fighting | Flicker or stripes caused by coincident surfaces | Remove one of the overlapping surfaces or give them the same solid color. |

## Motion

| Term | Meaning | Example instruction |
|---|---|---|
| IK | Inverse kinematics, solving elbows and shoulders from the desired hand position | Animate the object first and attach the hand to the grip point. Keep the reach shortfall at or below 3 mm. |
| Grip | The point on the object and the kind of hold | Specify only the object and grip point, such as `kettle.handle`. Require contact with at least four fingers and at most 2.6 mm of penetration. |
| Keyframe, easing | A pose at a specific time, and how motion changes between poses | Place keys at directional changes and ease in and out. |
| Anticipation | Eyes, head, and hands leading each other into an action | Look at the next object 0.5–1 second before moving the hand. |
| Foot planting | A planted foot staying at a fixed spot on the floor | Limit slip to 3 mm. Check a side view from a fixed camera. |
| Loop | Motion whose end flows into its start | Keep the body and props from popping at the loop seam. |

## Cinematography

| Term | Meaning | Example instruction |
|---|---|---|
| Perspective projection, focal length | Nearer things look larger. A shorter focal length emphasizes perspective. | Use perspective. Use 28–35 mm for wide shots, 45–50 mm for hands, and 60–70 mm for faces. |
| Orbit | A camera move around the subject | Use broad orbits that move behind or over the character's shoulder. Let validation check speed. |
| Shot size | Wide for body and room, medium from the waist up, close for hands or face | Alternate wide, medium, and close shots. Move close on the pour. Specify corrections as the height in meters covered by the frame. |
| High angle, low angle | The camera looking down or up | Choose high and low angles to suit the action. |
| Cut | A transition between continuous shots | Cut at a natural break in the action. Let validation detect shots that are too short. |

## Request a correction

```text
In {motion or part}, at {time and viewing angle}, {part} has {problem}.
Change only {field in the guide or motion script}. Stop when {validator} passes.
```

Example. At 18.1 seconds in `coffee`, viewed from the front, the character's right elbow penetrates the torso by 15 mm. Move the `server` `keys` forward by 2 cm along z. Leave the other fields alone and stop after `act.py` passes.

## Coordinate conventions

| Term | Convention |
|---|---|
| Left and right | Write both perspectives, for example “subject's left, on the right of the image.” |
| Viewing angle | 0° faces the subject and 90° shows the subject's left. Looking down is positive elevation. |
| Forward | Positive z in the motion script |
| Distance | Always specify pixels or meters |
