---
name: chara-3d
description: Build and animate a rigged VRM 1.0 from a front-facing character illustration and image-to-video turntables. Use when asked to turn an illustrated character into 3D, make a VRM, or create a playable or animated character for a game, app, or video. Covers face, hair, body, expressions, a browser game page, 35 fighting moves, prop handling, walking, and a browser viewer. Intended for illustrated characters.
metadata:
  short-description: Build an animated VRM from one character illustration
---

# Build an animated 3D character from an illustration

## 1. Ask one question

What will the character be used for? Skip the question if the request already says. Ask in the user's language and offer only these choices.

> **What will you use this character for?**
> 1. **A game:** walks and fights with a keyboard or touch
> 2. **A video:** performs a scene with props and camera moves
> 3. **Not sure yet:** just the 3D character, ready for either later

In Japanese:

> **このキャラを何に使いますか？**
> 1. **ゲーム**：キーやタッチで歩き、技を出します
> 2. **動画**：小物を使った演技を、カメラワーク付きで作ります
> 3. **まだ決めていない**：3Dキャラだけ作ります。後からどちらにも使えます

If the user names another use, say plainly that it has no ready-made kit. Offer to build the character and hand over the VRM file.

## 2. Build the character

The steps are the same for every answer, so the user can change their mind later. A higher-capability model coordinates. A worker model (Sonnet 5.6 at medium effort in our trials) follows one guide at a time. No paid 3D generation service is needed.

The user supplies a **front-facing illustration with a usable head close-up and full-body view**, and access to a service such as Muse that generates video from an image. If both turntable clips already exist, begin at stage 3.

**Check the character against this table before you promise anything**, and tell the user which parts need new tools.

| The character has | State of the tools |
|---|---|
| Loose hair between chin and shoulder; a shirt with an apron, or a buttoned jacket; trousers; flat shoes; standing | Built and tested, two characters |
| A black-and-white drawing | Works after coloring it without redrawing it: [Art](character/01-art.md), "Black-and-white or manga artwork" |
| Wrinkles, bags under the eyes, an older face | Set `"paint": {"face_lines": true}`, or the tools erase these lines as hair shadows. Tested on lines added to one of our own drawings; not yet on a finished older character. [Head](character/04-head.md), "Older, broader, or short-haired characters" |
| A broad face or a broad nose | Broad face: give the edge by hand (`face_line`). Broad nose: `nose_width` with `tip_views` ([Face](character/03-face.md), step 4). The nose passed the face checks in one trial. |
| A beard | Started. One bearded face passed the face checks with `bg_edge`; the chin line needs `beard`. The finished head has not been approved yet. |
| Short hair with both ears visible | Hair, both ears, and neck are built from the turntable after a worker traces the ears: [Short hair and visible ears](character/04c-short-hair.md). Tried on two characters; the look of the finished heads has not been approved yet. |
| Upswept or tied hair | No standard tool. The ears can be built as above; the hair needs a new part. One loose bob with two small knots and headphones was built with hand-made parts: [Extend](help/extend.md) |
| A long open coat, scarf, necklaces, wide sleeves, skirt | Turntables work. Stage 5 needs new parts, one at a time: [Extend](help/extend.md) |
| Seated or in another fixed pose | Turntables work. Stage 5 builds a standing body only, and bending the finished legs into a cross-legged seat tore the hips and twisted the shoes. Ask for a standing drawing, or build the head alone. |

| Stage | Guide | Assigned to | Output | Done when | Time |
|---|---|---|---|---|---|
| 0. Setup | [Setup](character/00-setup.md) and the requirements table in [Viewer and app](goals/viewer.md) | Coordinator | Environment, app requirements | `check-env.sh` passes | First run only |
| 1. Art | [Art](character/01-art.md) | User or an image model | Front-facing head and full-body image | The user selects the reference | — |
| 2. Turntables | [Turntables](character/02-turntable.md) | Video service | `turn.mp4`, `body.mp4`, side and rear views | Both videos pass `turn.py`, the subject never blinks, and `prep.py` passes | — |
| 3. Face geometry | [Face](character/03-face.md) | Worker | `out/` or `out2/` | Validation passes | 3–10 min |
| 4. Head | [Head](character/04-head.md) | Worker | `head.pkl` | The outline gate passes in all 36 directions, from above, and from below | 5–10 min |
| 4a. Short hair and ears (only if both ears are visible; between steps 5 and 6 of stage 4) | [Short hair and visible ears](character/04c-short-hair.md) | Worker | `head.pkl`, `shell.jpg` | Both ear traces lie on the drawn outline, and every question in the guide is a yes | 10 min |
| 4b. Likeness, head | [Make it look like the character](help/likeness.md), rungs 0–6 | Coordinator | `outline.jpg`, `eyes.jpg`, `nose.jpg` | No rung fails | Until it passes; three attempts per defect |
| 5. Body and assembly | [Body](character/05-body.md); for a suit jacket, also [Jacket](character/05b-jacket.md) | Worker | `chara.vrm` | Head and full-body overlays pass first, then the silhouette, front view, and all ten visual checks | 15–30 min |
| 5b. Likeness, whole body | The same guide, all rungs | Coordinator, then a separate reviewer | `overlay.jpg`, `bodyturn.jpg` | No rung fails, and the blind ranking passes | Same |

One worker may do stages 3–5 in sequence.

### The first build will not look like the character

None of ours did, not even when every check passed. This is the main work of the skill, and it has its own guide: **[Make it look like the character](help/likeness.md)**. The coordinator runs it after stage 4, again after stage 5, and whenever someone says "that is not her". In short:

1. Put the 3D directly below the turntable frame of the same angle and size, all the way around.
2. Repair in this order: reference → head size → hair shape → jaw and far cheek → inside of the hair → face depth → eyes when turned → collar and shoulders → body → lines and light → expressions. Fix the first one that fails before touching the next.
3. Where a line is off, trace it from the frames and fit the surface to it. Do not tune numbers.
4. After three attempts without a visible change, change how the part is built.

As soon as a rough full character exists, send the user the viewer page and continue without waiting.

## 3. Follow the goal

| Answer | Guide | Result |
|---|---|---|
| Game | [Game](goals/game.md) | A page where the player walks, guards, and attacks, and a character module for a web game |
| Video | [Video](goals/video.md) | A filmed scene with props and a moving camera |
| Not sure yet | [Viewer and app](goals/viewer.md) | A page to rotate and inspect the character, and a lightweight VRM. Tell the user that both options remain open. |

To go further: [add a motion](motions/README.md), use the [35 fighting moves](motions/fighting.md) in another engine or a two-character fight, or [support other hair or clothes](help/extend.md).

## Ground rules

`$S` is this directory, `$W` is the work directory, and `$PY` is the Python interpreter selected in [Setup](character/00-setup.md). The coordinating model reads [Coordinate and judge](help/coordinator.md), [Make it look like the character](help/likeness.md), and [Lessons learned](help/lessons.md) before starting.

1. **Outline first.** Check the outline in all directions against the turntable before touching the face or the clothes, and again after every rebuild.
2. **Keep the selected front-facing face intact.** Project the pixels from that illustration onto the front of the model.
3. **Compare only with the source.** Place the 3D next to the selected illustration and the turntable frame from the same angle. Never use your own render as a reference. When a pose or angle has no reference, write "not checked against a reference". Build parts that no picture shows (palms, soles, inside of the hair) in a simple shape and list them the same way.
4. **Do not call your own work good.** Report defects. A numeric pass alone is insufficient for delivery, and a separate model inspects the full-size visuals.
5. **The user chooses the reference.** Ask before uploading the illustration to an external service or incurring a charge.
6. **Settle conflicts between references before building.** Priority: the selected front illustration for the face and all colors, the head turntable for head shape from other angles, the full-body illustration for proportions, the full-body turntable for body shape from other angles. Write any known conflict in `$W/state.md`.
7. **Stop a stage when it passes.** Further parameter tuning risks breaking the result.
8. Workers keep the tools and thresholds fixed and edit the inputs specified by the guide.

When something fails, look it up in [Troubleshooting](help/symptoms.md). Use the [briefs](help/briefs.md) and the [glossary](help/glossary.md) to instruct workers. See [Third-party notices](THIRD-PARTY.md) for bundled data and dependency terms.
