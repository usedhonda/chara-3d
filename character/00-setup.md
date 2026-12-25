# 0. Setup

Do this once. `$S` is the skill directory containing `SKILL.md`.

1. Install Python 3.12 (3.11–3.13 are supported), FFmpeg, Node.js 22 or newer, and Google Chrome. On a Mac, run `brew install python@3.12 ffmpeg node`. The Python bundled with macOS is too old. The capture tools use Chrome in headless mode.
2. Create a dedicated Python environment.
   ```sh
   python3.12 -m venv ~/.chara-3d
   ~/.chara-3d/bin/pip install -r "$S/tools/requirements.txt"
   export PY=~/.chara-3d/bin/python
   ```
3. Run `(cd "$S/tools/view" && npm ci)`.
4. Run `PY=$PY bash "$S/tools/check-env.sh"` and confirm it passes.

## Working directory layout

Create one directory per character. The remaining guides call it `$W`.

```
$W/in/     face.png (square head crop), turn.mp4 (head turntable)
           front.png (full-body front view), body.mp4 (full-body turntable)
           side.png and back.png (frames extracted from the full-body video)
$W/face/   Stage 3: face geometry    $W/head/   Stage 4: head
$W/body/   Stage 5: body and assembly
$W/move/   motions and films        $W/fight/, $W/game/   fighting moves and the game page
$W/out/    deliverables
```

Keep the received inputs in `$W/in/` intact while working.

The workflow has been tested on Apple silicon macOS with Python 3.12, Node 26, and Chrome. Linux and Windows are untested.

Use paths without spaces for `$S`, `$W`, and `$PY`. The commands in the guides assume this. If your shell environment resets variables between commands, export them at the start of each command.
