# chara-3d

**A Claude Code skill for turning one front-facing illustration into an animated 3D character (VRM) with Muse.**

The standard full-body workflow supports loose, chin-to-shoulder-length hair, a collared shirt, a bib apron, trousers, and flat shoes. We verified the full-body VRM and animations step by step with a café character, one illustration, and two Muse clips. A single fresh Sonnet session has yet to run the entire workflow from illustration to finished character.

You can rotate the result in a browser, change its expression, animate it handling props and walking, or give it fighting moves. The model uses VRM 1.0 so you can take it into other compatible apps and games.

## Requirements

- One front-facing illustration suitable for extracting a close-up of the face and a full-body view.
- Muse from Meta, or another image-to-video service. Make one turntable clip of the head and one of the full body. Muse's free tier was enough for the trials.
- Claude Code. The workflow uses a higher-capability model (Opus) to coordinate and a worker model (Sonnet) to carry out the stages.
- Python 3.12, Node.js 22 or later, FFmpeg, and Google Chrome.

The workflow runs without Blender or a paid 3D generation service.

## Quick start

1. Install with `git clone https://github.com/usedhonda/chara-3d.git ~/.claude/skills/chara-3d`.
2. Give Claude Code your illustration and ask, “Turn this illustration into a 3D character.”
3. Be ready to choose the reference, approve any upload to an external service, and specify where the character will be used.

## See it in a game

[Play Stairwell Battle](https://usedhonda.github.io/uchikaidan-battle/), a browser game using the characters and fighting motions that informed this skill.

## What you get

Claude first asks what the character is for, builds the character, then follows the matching guide.

| Goal | Result |
|---|---|
| Game | `play.html`, an offline page where the player walks, guards, ducks, and attacks with a keyboard, mouse, or touch, plus `fighter.js` for your own web game |
| Video | A filmed scene with props and a moving camera. Two sample scripts are included: brewing coffee and carrying a tray. |
| Either, or not decided yet | `chara.vrm` (rigged VRM 1.0 with body, finger, and eye bones, expressions, and vowel shapes), `chara-app.vrm` (lower-polygon version), and `chara.html` (viewer) |

The first build of a character usually does not look like the drawing. The skill treats that as the main work, not as an accident: [Make it look like the character](help/likeness.md) describes what was wrong with the first builds of four of our characters, what fixed them, and in which order to repair.

35 fighting moves come with hit timing, reach measurements, and VRM Animation (`.vrma`) export.

## How it is organized

| Folder | Contents |
|---|---|
| [`SKILL.md`](SKILL.md) | The entry point: the question, the stages, and the ground rules |
| [`character/`](character/) | From the illustration to the finished VRM |
| [`goals/`](goals/) | What to do with the character: game, video, viewer and app |
| [`kits/`](kits/) | Ready-made parts to build on. Currently the game page. |
| [`motions/`](motions/) | Sample scripts, fighting moves, and [how to add your own motion](motions/README.md) |
| [`help/`](help/) | [Making it look like the character](help/likeness.md), coordination and judging, troubleshooting tables, lessons, and extending the skill |
| [`tools/`](tools/) | The programs the guides call |

## Supported workflows

- The front-facing texture uses the pixels from the selected illustration.
- The standard full-body workflow supports the hair and clothes listed above, and there are guides for a buttoned jacket and for [short hair with visible ears](character/04c-short-hair.md). For other styles, a higher-capability model can extend the tools using [the extension guide](help/extend.md). You can build the head independently of the outfit.
- Fighting motions cover one character. [The fighting guide](motions/fighting.md) explains how to stage a two-character fight.
- The skill is intended for illustrated characters. Photographic portraits and standalone 3D backgrounds are outside its scope.

## Verification

| Verified | Still unverified |
|---|---|
| Built a full-body model, coffee-brewing motion, and fighting animations from one front-facing illustration and two Muse clips. The café character went through the stages separately. | A single Sonnet session completing the entire workflow from illustration to finished character |
| Sonnet 5.6 at medium effort completed stages 3–7 independently using the guide and separately prepared side and rear illustrations. | Sonnet completing stage 5 with side and rear views extracted from the turntable |
| Both turntable clips passed validation using the free tier of Muse. | Other video services |
| Retargeted 35 fighting motions to four body shapes. Two body shapes each failed validation on two of the motions. | Playback in Unity or other game engines |
| The official VRM Animation loader played the exported `.vrma` files consistently with the source motions. | Platforms other than macOS on Apple silicon |

As of December 2026, two characters, one in an apron and one in a buttoned jacket, have been rebuilt with the current tools from their prepared drawings and videos through full-body assembly. Known gaps:

- The apron character still fails the automatic outline check on the shoes and the upper chest.
- The way turntable angles are read was corrected last. The angles were checked on both full-body videos, but the bodies have not been rebuilt with them yet.
- Short hair with visible ears is new. It has been tried on two characters. A fresh Sonnet worker traced all four ears from the guide without a correction, but the look of the finished heads has not been approved yet.
- The `getup` fighting move fails its check.

## License

The original guides and tools are available under the [MIT License](LICENSE). See [THIRD-PARTY.md](THIRD-PARTY.md) for the terms that apply to bundled motion data and dependencies. Supply your own character illustration.
