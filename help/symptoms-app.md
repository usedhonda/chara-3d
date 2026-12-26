# Troubleshooting: light version, viewer, and target app

Causes observed in real builds.

| Symptom | Observed cause | Correction |
|---|---|---|
| Elbows or knees are jagged when bent, only in the light version | The mesh was simplified in the standing pose. | Compare both versions with a bent elbow (`shots.py … elbow`) and a bent knee. Raise the triangle limit if the app allows it. |
| White dots or a dotted line appear, only in the light version | Points along a seam drifted apart, or a lining was simplified more coarsely than its distance to the outer cloth. An average difference hides this. | Look for bright pixels that the full version does not have. Raise the triangle limit or attach both pictures. |
| Light appears in the valleys of the hair, only in the light version | Simplifying bent the surface directions. | Keep more triangles in the hair. |
| Background-colored dots appear where layers of hair overlap | The smoothing of transparent edges (alpha to coverage) in the viewer. | Compare with the same view rendered by `shots.py`. If the dots are only on the page, switch that setting off. |
| Blinking with one eye also moves the mouth | `blinkLeft` and `blinkRight` are winks and include the mouth. | For independent eyelids, connect the app to `closeLeft` and `closeRight`. Use `blinkLeft` and `blinkRight` for a wink only. |
| Brows or mouth corners do not move although the names exist | The app uses its own names, or addresses the shapes by number. | Read how the app loads them. Add the names it expects, in the same order on every mesh. |
| Blinking stops after an expression | A tiny remaining weight of an expression that blocks blinking. | Set weights below 0.01 to exactly zero. |
| The expression of the previous scene stays | Weights are written only when they change. | Once an expression has been used, write its weight on every frame, including zero. |
| The character ignores the lighting of the app, or washes out when it reacts to it | The material is fully unlit, or fully lit. | Mix both. Divide the lit share by the normal light color of the app so that normal light shows the drawing's colors. Compare a sequence with changing light, not one picture. |
| Hands cannot reach the controls | The body is smaller than the app assumes. | Scale the whole body evenly, with bones, shapes, and colliders. Do not lengthen the arms. Show several sizes in the app's camera and let the user choose. |
| The test passed but the app shows a defect | The test used another role, position, size, or a stand-in character. | Test in a copy of the current app, in the same role, place, and screen size. |
| Shoulders or wrists look pinched, only in the app | The app never updates the helper bones. | Call `nodeConstraintManager.update()` every frame; see "Your own render loop" in [Viewer and app](../goals/viewer.md). |
| The character floats or sinks only while lying or upside down | The hip offset between two bodies was corrected without turning it. | Same guide, "Replacing a character in a running app". |
| The app still shows the old character | The model is cached. | Reload every page that shows it, then look at the screen. |
