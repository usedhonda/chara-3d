---
name: chara-3d
description: Build and animate a rigged VRM 1.0 from a front-facing character illustration and image-to-video turntables. Use when asked to turn an illustrated character into 3D, make a VRM, or create character animation for an app or fighting game. Covers face, hair, body, expressions, prop handling, walking, 35 fighting motions, and a browser viewer. Intended for illustrated characters.
metadata:
  short-description: Build an animated VRM from one character illustration
---

# Build an animated 3D character from an illustration

A higher-capability model coordinates the work. A worker model follows the guides and uses the tools to measure, render, and assemble the results. Sonnet 5.6 at medium effort was used for the worker trials. The workflow runs without a paid 3D generation service.

Start with a **front-facing illustration with a usable head close-up and full-body view**, and a service such as Muse that can generate video from an image. In stage 2, make one turntable clip of the head and one of the full body. Use them to recover depth and extract the side and back views. If you already have both turntables, you can begin at stage 3.

The coordinating model reads [Lessons learned](guides/lessons.md) once before starting.

`$S` is the skill directory, `$W` is the work directory, and `$PY` is the Python interpreter selected in [Setup](guides/00-setup.md).

## Ground rules

1. **Keep the selected front-facing face intact.** Project the pixels from that illustration onto the front of the model.
2. **The user chooses the reference.** Ask before uploading the illustration to an external service or incurring a charge.
3. **Stop a stage when it passes.** Further parameter tuning risks breaking the result.
4. Workers keep the tools and thresholds fixed and edit the inputs specified by the guide.
5. Use a separate model to inspect the full-size visuals for checks that require judgment. A numeric pass alone is insufficient for delivery.

## Stages

Read the guide for the current stage.

| Stage | Guide | Assigned to | Output | Completion check | Estimated time |
|---|---|---|---|---|---|
| 0. Setup | [Setup](guides/00-setup.md), requirements table in [Stage 7](guides/07-page-and-app.md) | Coordinator | Environment and requirements | `check-env.sh` passes | First run only |
| 1. Art | [Art](guides/01-art.md) | User-supplied art or an image model, selected by the user | Front-facing head and full-body image | User selects the reference | — |
| 2. Turntables | [Turntables](guides/02-turntable.md) | Video service | `turn.mp4`, `body.mp4`, side and rear views | Both videos pass `turn.py`, the subject never blinks, and `prep.py` passes | — |
| 3. Face geometry | [Face](guides/03-face.md) | Worker | `out/` or `out2/` | Validation passes | 3–10 min |
| 4. Head | [Head](guides/04-head.md) | Worker | `head.pkl` | Traced lines align with the illustration | 5–10 min |
| 5. Body and assembly | [Body](guides/05-body.md) | Worker | `chara.vrm` | Silhouette and front view pass. All eight visual checks pass. | 15–30 min |
| 6. Motion | [Motion](guides/06-motion.md) | Worker | Motion and video | All-frame checks and all seven visual checks pass | 10–20 min |
| 7. Viewer and app | [Viewer and app](guides/07-page-and-app.md) | Worker | `chara.html` and a lightweight model | Viewer opens without errors and the lightweight model passes | 5 min |

One worker may do stages 3–5 in sequence.

| Optional workflow | Guide | Assigned to |
|---|---|---|
| Fighting motions and game export | [Fighting](guides/09-fight.md) | Worker for one character, coordinator for a two-character fight |
| DJ performance | [DJ performance](guides/10-dj.md) describes the method and measurements | Coordinator |
| New hairstyles or clothes | [Extend the skill](guides/08-extend.md) | Coordinator |

## Coordinate the work

1. Check the supported shapes in [Art](guides/01-art.md). Tell the user before starting if the hair or clothes fall outside the standard workflow.
2. Fill in one of the [worker briefs](guides/briefs.md). Withhold reference answers and previous results. Use the guide's own wording for landmark placement.
3. Open at least one full-size result when the worker reports back and check it against the pass/fail report.
4. Send the results from stages 5 and 6 to a separate visual reviewer. For corrections and work outside the guide, use terms and measurements from the [glossary](guides/glossary.md).
5. Take over once a problem reaches the guide's retry limit. Read [Troubleshooting](guides/symptoms.md), check the landmark readings, then the input art and clips, then the tool. Add one row to the troubleshooting guide when you resolve a new problem.
6. At the end of each stage, write three lines in `$W/state.md`: the best version, what was decided, and what to do next.

Deliver once serious defects such as holes, a flat face, doubled outlines, intersections, or sliding feet are gone. Summarize remaining minor issues for the user.

See [Third-party notices](THIRD-PARTY.md) for bundled data and dependency terms.
