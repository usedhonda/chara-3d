# Add a motion

A motion is one JSON script. State where the props go and when, and which hand holds them. The tools compute the body, check every frame, and print the correction when something fails. A worker model can do this.

| File here | What it shows |
|---|---|
| `coffee.json` | Handling several props at a table: lifting, pouring, handing over. Checked by `act.py`. |
| `carry.json` | Walking while holding a prop with both hands. Checked by `walk.py`. |
| [Fighting](fighting.md) | 35 ready-made moves with hit timing. These come from a data file, so there is no script to write. |

The two samples are starting points. Copy the closer one and replace the props and times with those of the new scene.

```
$PY $S/tools/move/act.py  $W/out/chara.vrm $W/move/scene.json $W/move/scene.clip.json
$PY $S/tools/move/walk.py $W/out/chara.vrm $S/tools/move/data/walk.bvh $W/move/walk.json $W/move/walk.clip.json
```

Use `act.py` when the character stands and handles things, and `walk.py` when they walk. Film and review the result with [Video](../goals/video.md).

Coordinates are in meters. Positive x is the character's left, positive y is up, and positive z is forward. The floor is y = 0. The character stands at the origin facing positive z. The script's `fit` field adapts table and prop heights to the character's height. Keep the adjusted coordinates.

## Write a script

Copy a sample into `$W/move/` before editing it. **Specify what moves, when and where it goes, and which hand holds it.** The tool computes wrist orientation, finger curl, and the approach path from the prop shape. Leave finger angles out of the script.

| Field | Meaning |
|---|---|
| `fit` | Hip height in meters of the body used to write the script. The table, props, and camera shift vertically to account for the height difference. Leave this out when the script is fitted to a specific table in a room |
| `set` | Props, with `shape` from the table below, `pos` [x,y,z], `yaw` in degrees, and optional `on` to place a prop on another prop. In that case `pos` is relative to the supporting prop |
| `set.*.keys` | Prop keyframes as `[time in seconds, [x,y,z], yaw, tilt]`. Positive tilt lowers the spout |
| `set.*.pivot` | Point around which the prop tilts, such as `spout` |
| `set.*.pitch` | Forward or backward slant as `[time in seconds, degrees]`. Negative leans the top toward the character's back. Slant a phone handset about -42 at the ear so the forearm comes up from below |
| `set.*.lift` / `circle` | An arcing lift `[start, end, height]`, or a circular path `[start, end, radius, revolutions per second]` |
| `hands.left/right` | Entries in time order. Use `grip` (`prop.grip_name`) or a resting `spot` whose y is the tabletop height. Specify `from` and `to` for the hold (`from` 0 starts with the prop already in hand), `reach` for the approach in seconds (default 0.9), and `leave` for release in seconds (default 0.7). If earlier `leave` plus later `reach` exceeds the time from the first `to` to the next `from`, increasing them will have no effect. Move the first `to` 0.3 seconds earlier. Add `"pose": "rest"` only to rest the hand in midair |
| `streams` | Poured water. Set `from` and `to` to `prop.point` and `t` to the pouring interval. Water falls vertically under gravity, so align the spout directly above the receiving opening. If it misses, the check prints the line to correct |
| `levels` | Fill level in the vessel as `[time in seconds, 0–1]` |
| `look` | Gaze target as `[time in seconds, "viewer" or "prop.point"]` |
| `lean` `turn` `tilt` `nod` | Lean the body forward, turn it sideways, tilt the head, or nod. Use `[time in seconds, degrees]` |
| `face` `blink` | Expression keyframes such as `[time in seconds, {"happy": 0–1}]` and a list of blink times. `happy` is a closed-mouth smile, `laugh` an open-mouth smile, and `joy` a closed-eye smile. Use 0.1–0.3 during work, up to 0.5 in conversation, and above 0.5 only for a brief laugh. Either close the mouth or open it clearly. A half-open mouth turns to noise at small sizes |
| `touch` | Pairs of props allowed to touch, such as a prop resting on a vessel. Hands and props must also stay out of the head and hair; for a prop meant to rest there, add `["prop", "head"]` |
| `camera` | Presentation camera. See Camerawork in [Video](../goals/video.md) |

| Prop | Grip points | Landmarks |
|---|---|---|
| kettle | handle | spout, center |
| server | handle | spout, top, center, bottom |
| dripper | handle | bed, hole, center |
| mug | handle, side | top, bed, center |
| tray | left, right | top, center |
| stand (raised holder for a used dripper), dish, table | None | top |

Rules:

- Assign only one prop to each hand at a time. Leave at least one second between the previous `to` and the next `from` when switching props.
- Keep prop motion within its hold interval, with 0.05 seconds of margin at each end.
- Place a prop on the side of the hand that uses it. The right hand uses negative x. The easiest reach is 25–32 cm forward along z and no more than 27 cm sideways.
- For a right-hand pour, use a `yaw` of around 30° and angle the spout toward the body. Reverse it for the left hand. This lets the character pour with a simple wrist turn.
- When resting a hand on the table, place it at least 4 cm inside the edge and at least 13 cm from the center of other props.
- For a different table height, give `table` an `"opt": {"h": height}` entry and shift y for all props on top by the same amount. If the table is too high, add a footstool with negative y in its `pos` and subtract the footstool height from all y coordinates.
- Make one change at a time and use the two commands above to check it.
- No limb or head joint may turn more than 25° in one frame, and `happy` above 0.5 prints a warning because it changes the eyes.
- Look at hands and props whenever they pass near the head: hair, face, and hats are easy to cut through. Give a hand that rests near the face a target that follows the head.
- In a hold that looks right to the check but not to you, set `"turn"` and `"tilt"` in that entry of `hands` to turn the hand around the prop.

### Define a custom prop

Create `shapes.py` next to the script and add `"shapes": "shapes.py"` to the script. Follow `mug` in `$S/tools/move/props.py`. Start with `from props import *` and end with `SHAPES = dict(name=builder_function)`.

| Grip `pose` | Use | `at` (grip center) | Geometry |
|---|---|---|---|
| `bar` | Handle or rod | Center of the straight vertical section | Radius 6–9 mm. Leave at least 26 mm between the handle and the vessel, and at least 13 mm from the lower end to the base |
| `side` | Cup, can, or bottle | `[radius, grip_height, 0]` | Radius up to 45 mm |
| `tray` | Tray or plate | Bottom face, 30 mm inside the rim | Use `rim` to define the upper ring of the rim |

For an open vessel, set `lid=(opening_radius, opening_height)` so fingers stay clear of the opening.

### Place the scene in a room

Use `"room": {"file": "room.glb", "pos": [x,y,z], "yaw": degrees, "scale": factor, "bg": "#hex"}`. Place it in the script's coordinate system. The room appears only in the presentation video. When the room already contains the table, set `"room": true` on the script's `table` entry. This keeps that table available for hand placement and leaves it out of the render. Replace only `file` to switch rooms. Build the room from measurements or photos, and compare the first wide shot with the photo before filming. GLBs compressed with Draco or meshopt are unsupported.

## Walking

`walk.bvh` is one cycle of walking in place. In `carry.json`, adjust `stride` (stride scale), `width` (distance between the feet, in meters), `toe_out` (outward toe angle), and `lean`. A planted foot stays on one point on the floor. The hands use the same grip calculation as in `act.py`.
