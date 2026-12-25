# Fighting motions

Retarget 35 fighting animations to the finished `chara.vrm` and deliver clips, a move table, and a standard animation format. A worker model can handle part A. A two-character fight in part B requires design by the lead model. The skill includes no two-character fight program.

## A. Build motions for one character

```
$PY $S/tools/move/fight.py $W/out/chara.vrm $W/fight
$PY $S/tools/move/vrma.py  $W/out/chara.vrm $W/fight $W/fight/vrma
$PY $S/tools/move/film.py  $W/out $W/out/chara.vrm $W/fight/kick_front.clip.json $W/fight/kick_front.jpg sheet 0.1,0.3,0.5,0.7 60
$PY $S/tools/move/film.py  $W/out $W/out/chara.vrm $W/fight/kick_front.clip.json $W/fight/kick_front.mp4 show
```

The first command takes a few seconds and reports a pass or fail for each move. **Omit failed moves and substitute similar passing moves.** One or two may fail depending on the width of the arms and torso. For example, the spinning jump kick and uppercut have caused an arm to clip through the torso.

Render and inspect a `sheet` for every move you intend to use. Check whether limbs pass through clothes or the body, and whether the character sinks into the floor when falling. The apron or hem opens as a leg lifts. Keep that behavior.

| Category | Moves |
|---|---|
| Stance and movement | `stance` `stance_low` `walk_f` `walk_b` `dash` `backstep` `step_left` `step_right` |
| Punches | `jab` `cross` `hook` `upper` `punch_combo` `punch_step` `lunge` |
| Kicks | `kick_low` `kick_front` `kick_front_high` `kick_side` `kick_round_right` `kick_round_left` `kick_spin` `kick_jump` `sweep` |
| Defense | `block` `duck` |
| Reactions | `hit_head` `hit_belly` `hit_leg` `stagger` `blow` |
| Falls and recovery | `down` `swept` `getup` |
| Victory | `win` |

Outputs:

- `<move>.clip.json` holds the 60 fps animation for this skill's viewer and renderer.
- `moves.json` records `startup` (frames before the first active frame), `active` (first and last active frames), `peak` (frame at maximum extension), `recovery` (return frames), `limb` (striking limb), `hit` (contact position in m), `reach` (distance from the hips in m), `height` (contact height in m), and `travel` (distance moved in m). **Measurements are specific to this character.**
- `vrma/<move>.vrma` uses the standard VRM Animation format. A game or app with VRM 1.0 and VRM Animation support can apply it to another VRM character. The official `three-vrm-animation` loader reproduced the original motion in testing. Unity and other game engines have not been tested.

Use `moves.json` as a starting point. Set damage, hit stun, cancels, and other balance properties in the game. `active` covers the interval where the limb is at least 80% extended. A game can use a shorter window.

The motion library combines CMU motion capture and hand-keyed animations. **Include this credit when publishing material that uses the data:**

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

## B. Animate a fight between two characters

This order worked in earlier two-character demos and a rhythm fighting game:

1. **Measure starting range separately for each move.** Put the receiver in a fighting stance and use `reach` and `height` to find the farthest distance at which the attacking limb touches the face, chest, abdomen, or shin. A shared range across moves causes whiffs or clipping. Keep the body centers at least 0.76–0.78 m apart.
2. **Solve the impact pose first.** Align the striking limb with the receiver's contact point on the impact frame. Add a step driven by the hips if the limb falls short. Then ease into and out of the pose over neighboring frames. Retargeting independently every frame can cause a one-frame jump.
3. **Lock the contact position in world space.** Keep the striking limb from following an opponent during knockback.
4. **Start the receiver's reaction on the impact frame.** Choose a `hit_*` clip for the point of contact and use `blow` or `down` for a heavy strike. Give strong hits enough rotation and travel to sell the impact.
5. **Transition through the stance.** Each clip starts and ends close to `stance`. Blend for 0.1–0.2 seconds. When the hips turn close to 180°, fix the direction of rotation at the hips only. Constraining the limbs as well can make joints rotate the wrong way.
6. **Keep rhythm-game animation on the beat.** Use screen shake for impacts and reserve slow motion for one finishing hit. Hit stop can desynchronize the action and music.
7. **Move the camera.** Mix close-ups, tracking, low angles, and orbits. Keep the contact point visible at impact and limit time spent on static side views. Impact comes from continuity, not from the number of cuts: cut just before an impact and hold that direction for about 0.4 s after it, and swing widely only between moves. Film dodges from the side; from behind they look like hits. Check on every frame that both heads are in the picture.

### Measure every frame

| Check | Limit |
|---|---|
| Planted-foot sliding | Up to 1.5 cm |
| Penetration of the body, floor, or walls | Up to 1 cm |
| Overlap between bodies | Zero frames over 3 cm |
| Backward elbow or knee bending | Up to 10° |
| Limb or head travel per frame outside the fastest part of a move | Zero frames over 15 cm |
| Contact with set pieces such as railings or columns | Zero unless contact is intended. **Repeat the check whenever a move changes.** |

Use normal-speed viewing for the final quality decision. An earlier version passed the measurements and still fell far short of the brief. Show a separate reviewer before-and-after videos without identifying the newer version. Ask for separate judgments of naturalness and visual impact, and include the original direction, such as how dramatic the motion should feel. This can reveal changes that make the animation worse.

### Common problems

| Symptom | Cause | Fix |
|---|---|---|
| A limb jumps on one frame | The contact constraint only applies on the impact frame | Solve the impact pose first and approach it gradually |
| The feet float | Hip height correction runs twice | Apply it in one place and align using the lowest point on the sole |
| Knockback begins without contact | The distance comes from another move | Measure each move separately |
| A head clips into the opponent's foot | The receiver lurches forward | Arch the chest back after a face hit |
| The body sinks into the floor during a fall | The whole body moves as a single point | Plant the arms first |
| A foot clips through a stair | Foot travel timing assumes a flat floor | Allow more time according to step height and narrow the stance |
| A flip or large move does not fit the space | The move ignored the dimensions of the set | Measure clearance to ceilings, railings, and walls before choosing it |
| The moves look alike | They share the same direction and height | Mix high, low, spinning, and stepping moves |
| Hands stay in fists on the floor during a cartwheel or handspring | The move keeps the fighting fist | Open the hands on the frames in which they carry the body, and check that the palms touch the floor |
| The hips or face jump on the frame of a hit | The contact pose was solved on that frame only, or the reaction started there | Solve it in advance, approach it over the remaining frames, and start the reaction on the next frame. Count the travel per frame of both hips and head |
| `getup` fails the check | A thigh flips over in one frame at 0.25 s. The tool fails any joint that turns more than 125° in one frame. This move is not repaired yet. | Leave it out, or cut from the lying pose to standing |
| A joint spins very fast at a transition | Nothing limits its speed | Limit the rotation per frame of feet and arms after blending, relax the limit only at impact, then push limbs out of the body. In this order: limit first, push out second |
| The spacing changes after the reach was tuned | Measuring the range and posing during the fight share one function | Measure on the unmodified pose. Solve the attacker after the receiver |
| On stairs or slopes the hips jump, the character half kneels, or a foot finds a hidden step | The step ignored the height, the stance stayed wide, or the floor was sampled under a landing | Time each step by distance and height, narrow the stance on slopes, and use the topmost visible surface |
| A fallen body floats above the floor or a step | The whole body was lifted to keep elbows and hands out of the floor | Rest back and hips on the surface first, then turn the arms along it |
| A limb passes through a railing or wall | It was looked for by eye, or both characters were moved together into another obstacle | Measure the distance on every frame after every change of move, place, or set. Move one character at a time |
| Cloth passes through a leg | Only arms and floor were measured | Look at every frame of the move with the largest leg movement, from the front and the side |
| Hair flies sideways after a cut | The springs kept the old position | Reset the springs whenever a character is moved |

Report in at most eight lines. Include the clip count, failed moves, visual issues, and the location of `moves.json`.
