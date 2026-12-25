# Goal: a game

Turn the finished character into a page where the player walks, guards, ducks, and attacks in an open space. The page runs offline and works with a keyboard, mouse, or touch. Use it as delivered, or take `kits/game/fighter.js` into a web game.

A worker model does part A. Part B is for the person or model writing the game.

**Inputs:** `$W/out/chara.vrm` and `$W/out/config.json` from stage 5. If [Viewer and app](viewer.md) made `$W/out/chara-app.vrm`, use it in place of `chara.vrm` in every command below.
**Writable paths:** `$W/fight/`, `$W/game/`. The tools and `kits/` stay unchanged.

## A. Build the page

### 1. Make the moves

```
mkdir -p $W/game
$PY $S/tools/move/fight.py $W/out/chara.vrm $W/fight | tee $W/game/fight.log
```

This takes a few seconds. The last line may read `FAIL: 1 moves` or `FAIL: 2 moves`. Continue: step 3 leaves the failed moves out. Stop and report if more than five moves fail, or if `stance`, `walk_f`, or `walk_b` is among them.

### 2. Choose the buttons

```
cp $S/kits/game/game.json $W/game/game.json
```

The standard file has five attack buttons. Keep it as it is unless the brief asks for a change. One line in `attacks` is one button:

| Field | Meaning |
|---|---|
| `id` | A short unique name |
| `key` | One capital letter. W A S D G B are taken. |
| `label`, `ja` | Button text in English and Japanese. `ja` is optional. |
| `power` | Strength passed to the game. Punch 1, kick 1.8, high kick 2.2, jump kick 2.6. |
| `moves` | One move, or several that follow each other when the button is pressed repeatedly |

Usable moves: `jab` `cross` `hook` `upper` `punch_combo` `punch_step` `lunge` `kick_low` `kick_front` `kick_front_high` `kick_side` `kick_round_right` `kick_round_left` `kick_spin` `kick_jump` `sweep`.

`timing` sets how many frames (at 60 fps) play before and after full extension. Smaller numbers feel faster. A move without an entry uses `[24, 36]`, which suits most kicks.

### 3. Build and test

```
bash $S/kits/game/pack.sh $W/out/chara.vrm $W/out/config.json $W/fight $W/game/game.json $W/game/play.html "Character name"
node $S/kits/game/check.mjs $W/game/play.html $W/game/check
```

The first command prints any move it left out. If the button still has another move, accept it, report it, and leave `game.json` as it is. Find a replacement only when the button has no move left. The second plays every attack, presses every attack key and button on a desktop and a phone screen, and finishes in under ten seconds. The last line must be `PASS`.

| Message | What to do |
|---|---|
| `no move named …` | Correct the spelling in `game.json` |
| `no passing move left` | Replace that button's move with another of the same kind, such as `kick_round_left` for `kick_spin` |
| `Each attack needs its own key` or `its own id` | Change the duplicate in `game.json` |
| `strikes … degrees off`, `body jumps`, `foot sinks` | Replace that move with another of the same kind. Report the original line. |
| `combo` | Lower the second number of that move in `timing` by 6. Try once. |
| `buttons: no response` | Too many buttons cover each other. Use at most seven. |
| `page did not load` | Report the message and stop |

Change `game.json` at most three times. If the check still fails, stop and report the lines that start with `FAIL`.

### 4. Look at the result

Open `$W/game/check/moves.jpg`, `desktop.png`, and `phone.png` at full size and answer:

1. In every frame of `moves.jpg`, does the striking hand or foot point to the right side of the picture? In `sweep` the leg swings across the front, so anywhere on the right half is fine.
2. Are arms, legs, and clothes free of holes and of parts that pass through the body? An apron or sash that lifts with the leg is expected.
3. Do the feet that carry the weight touch the floor? In `jump` both feet are in the air.
4. Can you see the whole character and read every button in both screenshots?

For a "no", replace the move and return to step 3. It counts toward the three changes.

### 5. Report

At most eight lines: the location of `play.html`, the last line of the check, the moves left out, any change to `game.json`, a "no" from step 4, and any instruction in this guide that was unclear.

## Controls

| Key | Action |
|---|---|
| → ← or D A | Walk forward and back |
| ↓ or S, G | Duck, guard (hold) |
| Space, B | Dash forward, hop back |
| J K L I U | Punch, kick, jump kick, sweep, step in |
| Enter | Victory pose |
| Drag, scroll | Orbit, zoom |

The page plays a demo until someone presses a key or button.

## B. Use the character in a web game

`play.js` is a complete example. The core is short:

```js
const me = new Fighter(vrm, config, clips, moves, game);   // vrm from loadVRM() in tools/view/src/core.js
scene.add(me.root);
// every frame
me.update(dt, { x, down, guard, press });                  // x: 1 forward, -1 back; press: an attack id, 'dash', 'backstep', 'win', or null
```

- `me.pos` is the position on the floor in meters. Forward is +z. `me.min` and `me.max` limit z, for example at a wall or in front of an opponent.
- `me.strike` is `null` except while an attack can hit. Then it is `{ move, kind, limb, points, power }`, with `points` in world space. Test the points against the opponent's body and apply damage once per attack.
- Damage, opponents, and sound belong to the game. For two characters that exchange blows, read part B of [Fighting](../motions/fighting.md).

For Unity or another engine, export standard animation files with `vrma.py` as described in part A of [Fighting](../motions/fighting.md). Those engines have not been tested.

Include the motion capture credit from [Fighting](../motions/fighting.md) when publishing.

### Lessons from a finished browser game

We built a two-character rhythm fighting game from these parts. These points cost the most time.

| Topic | Rule |
|---|---|
| Response | The pose must start to move on the frame of the input, and contact must land within two frames. Measure the frames that reach the screen with the browser's tracing tool. Prepare large overlay pictures and render each scene once before play. |
| Time | Drive animation, chart, and sound from one clock: the position of the song. Measure the beats of each bar in the recording; a single tempo drifted by 0.14 s. Do not stop the clock for an impact. |
| Sound | When the reported `outputLatency` is above 0.06 s (wireless earphones), schedule hit sounds on the song clock. "Remove the vocals" means every other instrument stays; look for silent beats afterwards. |
| Expressions | Write the weight of every expression you have used on every frame, including zero. Otherwise the last match shows on the next face. |
| Screen | An invisible title screen can catch the taps: give hidden layers `pointer-events: none` and test with real clicks. Keep the lanes from covering the characters and run them to the bottom edge. |
| Notes | A falling note and its target share one outline, and the inside of the target stays empty. |
| Result | Do not let the last input alone decide the match. |
| Swapping characters | Moves, chart, and camera belong to the role. Model, skeleton, and face belong to the body. Connect them in one place. |
| Measuring | Close the test browser when a run is interrupted, and look for leftovers before timing anything. |
| Publishing | Keep licensed art and private names out of anything sent to outside services or published. Build a public version with original art and ask the user again before publishing. |
