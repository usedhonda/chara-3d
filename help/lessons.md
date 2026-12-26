# Lessons learned

Read once before coordinating a project. These lessons come from character production. Inspect the actual frames as well as the numeric checks.

**The largest lesson: none of the four looked like the character at first.** How each one got there, and in which order to repair, is in [Make it look like the character](likeness.md).

## Face

| Feedback | Cause | What to do |
|---|---|---|
| The face looks flat | We blamed the failed three-quarter measurements on video distortion and bypassed the check. | Keep the stage 3 checks. If one fails, check your geometry first. |
| The outline is jagged, twice in a row | Only the near side of the jaw had been corrected. The report said "a small corner remains". | Near jaw and far cheek are two edges with two sheets. Enlarge both. |
| The eyes look somewhere else when she turns | Their depth was assumed from the front drawing. | Read it from the video. |
| The eyes look completely different and have lost their gentle expression | A model or artist redrew the selected face. | Project the original pixels. |
| The eyes still look wrong | The camera was below eye level and the smile was too strong. | Shoot close-ups at or slightly above eye level, near head-on. Keep `happy` at 0.5 or less for conversation. |
| A comparison sheet always shows sleepy eyes | Capturing at a fixed time froze a blink midway. | Disable automatic blinks for still comparisons and inspect blinking separately in motion. |
| The wink looks like one eye just shut | A normal blink was applied to a single eye. | Coordinate the eye, brow, cheek, and mouth. Draw the wink and have the user approve the reference before building it in 3D. |
| Pain looks like a grin, and every expression is exaggerated | One closed-eye shape was reused everywhere. | Create distinct shapes for blinking, smiling, winking, and pain. Aim for an expression between exaggerated and sleepy. |
| The smile feels off | Only the mouth moved, and a camera angle compounded the head tilt. | Animate the eyes and mouth together. Avoid high, oblique close-ups. |
| The singing mouth looks wrong | The opening was a rectangular hole. | Draw the open mouth, let the user choose, and trace it (`express.py`). Inspect the in-between shapes when blending. |
| Sideways gaze still looks toward camera | The iris did not travel far enough. | Check left, right, up, and down with `shots.py … gaze`. |
| The chin is too pointed | It was modeled from the front outline alone. | Inspect it at 45° and in profile. Show the user a few alternatives for a correction. |
| The iris appears to face the camera at a three-quarter angle | The pupil can be in the right place while the inner corner exposes too much white. | Compare the iris centre and the distance to the inner eyelash separately in the same frame. If only the second differs, check eyelid depth before moving the iris. |
| The drawing has a single dark shape across the upper lid and iris | Automatic extraction can join lashes, ink shadows and pupil. | Trace upper and lower lids and mark the iris separately on a working copy. Check the corners, highlights and exposed whites against the approved face at full size. |
| The face passes the front check but the delivered eyes have shifted | The check read an earlier head. A later profile adjustment moved the outer eye corners. | Compare the exact head used by the exporter with the same camera and expression. Then reopen each delivered file and check the eyes again. Record which file each measurement describes. |
| A revised front view no longer matches its turntable | The head tilt changed after the clip was made. | Record the source image hash per clip. Recheck frame zero against the selected input after every crop, tilt or colour change. Keep the earlier pairing separate. |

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
| Eye movement and expressions are missing in the target app | We assumed conformance to the standard was enough. | Ask for target app requirements at the start using the table in [Viewer and app](../goals/viewer.md). |
| The wrist, cuff, and shoes look crude | They were judged at full-body size through thirty versions. | Enlarge every small part next to the drawing (`close.py … body`) before the first delivery. |
| The new character floats while lying down in the game | The hip height of the old motions was corrected only vertically, and the test scene never showed this character on the floor. | See "Replacing a character in a running app" in [Viewer and app](../goals/viewer.md). |
| The character is weak | The drawing was plain, and body and motion were finished on it. | Judge the drawing beside a finished character before starting ([Art](../character/01-art.md)). |
| A swinging coat passes a walk test but flips in a combo | The spring solver takes larger steps when rendering slows down. | Replay the same transitions at several frame rates. Compare fixed simulation steps against render-time steps and check for leg penetration throughout. Validate the collision shape and limits for each outfit. |
| Collision checks pass while a knee still flashes through the garment | A joint-distance threshold misses gaps between panels and short extreme bends. | Save the frame indices with the largest bends. Replay those exact frames from several sides and check for visible skin between panels. |
| A sway check reports penetration that the picture does not show, or misses one that it does | The check read the solver's stored tip positions, which can differ from the pose that is drawn. | Measure after the final update, from the world matrices of the bones that skin the mesh. Confirm a few reported frames in close-up. Tested on one character. |
| The game model passes a file-size target but looks angular | Simplification removed the sleeve and head silhouette. | Compare close-ups in motion at each reduction, keep the last acceptable mesh and verify bones, springs and expression names. |

## Workflow

- **Fix the outline first, then get a rough pass of the complete workflow and show it early.** A seven-hour refinement of a small difference was too slow. Deliver when serious defects are resolved and report minor issues.
- **Put the user's words in the first line of the brief.** Starting with stills after the user asked for a turntable first caused rework. Use the approach the user specified.
- **Reuse existing results.** Check prior notes and outputs before starting. Repeat a test only when the result changes your next action.
- **Ask the user about preferences.** Eleven models all ranked a face first that the user did not choose. In three of three later choices, too, the user did not take the version we recommended.
- **Do not let a score choose.** Beauty and similarity scores preferred a version the user had rejected.
- **Write down when to turn back.** Without a limit, one hairstyle went through about 7,000 variants in two days and ended worse than it began.
- **Move what you learned into the tool or the guide the same day.** The second secretary failed because the ear, the lock tools, and the comparison sheet of the first had not been carried over.
- **Match the selected illustration.** An older model may be the reason a replacement was requested.
- When two minor reports point to the same area, investigate a shared cause.
- After a fix, recheck previously passing areas it could affect. Keep the previous version. A pixel-identical result suggests the fix did not take effect.
- Export one file at a time so the next step never reads a partial export.
- Spend the most reasoning on reading the artwork, choosing a construction method, and diagnosing defects. Guide worker models through the remaining stages.
- Record the skill revision, input conditions, symptom, cause, fix, before/after evidence and remaining limits in the project's production notes. Keep private assets and per-character tuning there. Follow the project's process for proposing reusable fixes and checking pending lessons.
