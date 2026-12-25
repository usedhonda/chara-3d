# Lessons learned

Read once before coordinating a project. These lessons came from building three characters for one user. Every problem below was spotted by a person after the numeric checks had passed.

## Face

| Feedback | Cause | What to do |
|---|---|---|
| The face looks flat | We blamed the failed three-quarter measurements on video distortion and bypassed the check. | Keep the stage 3 checks. If one fails, check your geometry first. |
| The eyes look completely different and have lost their gentle expression | A model or artist redrew the selected face. | Project the original pixels. |
| The eyes still look wrong | The camera was below eye level and the smile was too strong. | Shoot close-ups at or slightly above eye level, near head-on. Keep `happy` at 0.5 or less for conversation. |
| The wink looks like one eye just shut | A normal blink was applied to a single eye. | Coordinate the eye, brow, cheek, and mouth. Draw the wink and have the user approve the reference before building it in 3D. |
| Pain looks like a grin, and every expression is exaggerated | One closed-eye shape was reused everywhere. | Create distinct shapes for blinking, smiling, winking, and pain. Aim for an expression between exaggerated and sleepy. |
| The smile feels off | Only the mouth moved, and a camera angle compounded the head tilt. | Animate the eyes and mouth together. Avoid high, oblique close-ups. |
| The singing mouth looks wrong | The opening was a rectangular hole. | For a custom singing shape, first draw the open mouth and trace its contour. Inspect the in-between shapes when blending. |
| Sideways gaze still looks toward camera | The iris did not travel far enough. | Check left, right, up, and down with `shots.py … gaze`. |
| The chin is too pointed | It was modeled from the front outline alone. | Inspect it at 45° and in profile. Show the user a few alternatives for a correction. |

## Body and motion

| Feedback | Cause | What to do |
|---|---|---|
| Shoulders are cut off in the T-pose | Review used only a small contact sheet. | Take large shots of the shoulders and waist immediately after rigging. |
| The lower body looks too heavy | The depth in profile was too large. | Measure depth in the side view. Show the user two or three alternatives. |
| The neck looks too long or the height difference looks wrong | The characters were inspected separately. | Stand them side by side and measure head and shoulder heights. |
| The wrist and arm look awkward, or the object looks unheld | The check measured only finger contact. | Assess contact and wrist bend separately. Support heavy objects from below. Simplify difficult eating motions to holding the object when needed. |
| The water falls at an angle | It was drawn as a line from spout to vessel. | Check the physical behavior of water and cloth separately. Water falls under gravity and its surface stays level. |
| Every shot is from the side | The camera was stationary. | Include orbiting, close-ups, and low angles in the shot plan. |
| It falls far short of the request | A numeric pass was mistaken for a satisfactory result. | Watch the video at normal speed and assess the result visually. |
| The lighter model looks different | Only average image differences were checked. | Count white specks and inspect the upper body in close-up. |
| Eye movement and expressions are missing in the target app | We assumed conformance to the standard was enough. | Ask for target app requirements at the start using the stage 7 checklist. |

## Workflow

- **Get a rough pass of the complete workflow and show it early.** A seven-hour refinement of a small difference was too slow. Deliver when serious defects are resolved and report minor issues.
- **Put the user's words in the first line of the brief.** Starting with stills after the user asked for a turntable first caused rework. Use the approach the user specified.
- **Reuse existing results.** Check prior notes and outputs before starting. Repeat a test only when the result changes your next action.
- **Ask the user about preferences.** Eleven models all ranked a face first that the user did not choose.
- **Match the selected illustration.** An older model may be the reason a replacement was requested.
- When two minor reports point to the same area, investigate a shared cause.
- After a fix, recheck previously passing areas it could affect. Keep the previous version. A pixel-identical result suggests the fix did not take effect.
- Export one file at a time so the next step never reads a partial export.
- Spend the most reasoning on reading the artwork, choosing a construction method, and diagnosing defects. Guide worker models through the remaining stages.
