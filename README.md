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

## Outputs

| Output | Use |
|---|---|
| `chara.vrm` | Rigged VRM 1.0 character with body, finger, and eye bones, facial expressions, and vowel shapes |
| `chara-app.vrm` | Lower-polygon version for apps and games |
| `chara.html` | Browser viewer for rotating and inspecting the character |
| Motions and videos | Brew coffee, carry a tray while walking, or script a new action |
| 35 fighting motions | Strikes, kicks, blocks, hit reactions, falls, and get-ups, with hit timing, reach measurements, and VRM Animation (`.vrma`) export |

## Supported workflows

- The front-facing texture uses the pixels from the selected illustration.
- The standard full-body workflow supports the hair and clothes listed above. For other styles, a higher-capability model can extend the tools using [the extension guide](guides/08-extend.md). You can build the head independently of the outfit.
- Fighting motions cover one character. [The fighting guide](guides/09-fight.md) explains how to stage a two-character fight.
- [The DJ guide](guides/10-dj.md) covers the method and measurements for animating DJ performance.
- The skill is intended for illustrated characters. Photographic portraits and standalone 3D backgrounds are outside its scope.

## Verification

| Verified | Still unverified |
|---|---|
| Built a full-body model, coffee-brewing motion, and fighting animations from one front-facing illustration and two Muse clips. The café character went through the stages separately. | A single Sonnet session completing the entire workflow from illustration to finished character |
| Sonnet 5.6 at medium effort completed stages 3–7 independently using the guide and separately prepared side and rear illustrations. | Sonnet completing stage 5 with side and rear views extracted from the turntable |
| Both turntable clips passed validation using the free tier of Muse. | Other video services |
| Retargeted 35 fighting motions to four body shapes. Two body shapes each failed validation on two of the motions. | Playback in Unity or other game engines |
| The official VRM Animation loader played the exported `.vrma` files consistently with the source motions. | Platforms other than macOS on Apple silicon |

As of December 2026, one character has been verified through full-body assembly. A second character was verified through the face and hair stages.

## License

The original guides and tools are available under the [MIT License](LICENSE). See [THIRD-PARTY.md](THIRD-PARTY.md) for the terms that apply to bundled motion data and dependencies. Supply your own character illustration.
