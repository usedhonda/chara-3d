# Troubleshooting: the work itself

Wrong pictures, misleading checks, and lost changes.

| Symptom | Observed cause | Correction |
|---|---|---|
| Each fix breaks an area that already passed | Tuning continued past the pass threshold. | Stop when the stage passes, and keep the previous version. |
| The numbers pass but the result looks wrong | The check does not measure that property. | Inspect full-size output and record the issue here. |
| The rendered image is entirely white | The framing range was supplied in meters. | Supply the range in pixels from the full-body image. |
| A command fails with “file not found” | A previous command changed the working directory. | Include the full paths or explicitly set the working directory for each command. |
| Everything passes and the user says "that is not her" | The checks measure holes and offsets, not likeness. | Start [Make it look like the character](likeness.md) at rung 0. |
| The picture has not changed after a fix | The build failed and the old picture is still there, or an older file was opened. | Check the exit code and the time of every output before opening it. Join commands with `&&`, not `;`. |
| A defect stays, or a new gap appears, although the build succeeds and the picture is new | An edit dropped a whole part without an error. In one build a comment was added in the middle of a line that held several commands, so the rest of the line never ran. | Compare the parts and their triangle counts before and after the edit: `$PY -c "import pickle,sys;[print(p['name'],len(p['T'])) for p in pickle.load(open(sys.argv[1],'rb'))['parts']]" "$W/head/head.pkl"`. Explain every missing name before you tune anything. |
| A check that used to pass now fails | Unknown until tested. | Run it on the previous version before naming a cause. |
| A local fix disappears after the tools were updated | The working copy was replaced as a whole. | Keep the original copy, merge file by file, and take only versions marked as ready. |
| The same spot is corrected twice and overshoots | A newer tool now fixes what a local patch also fixes. | Compare the video, the tool alone, and both. Remove the patch if the tool alone is enough. |
| A check reports a large error on a face that did not change | The head was moved or the model was scaled, but the check assumes the old height. | Update the reference height. Run checks on the unscaled build. |
| A value was measured correctly and is wrong later | It was measured on a shape that later steps moved. | Measure on the finished, assembled shape. |
| Tiny differences between two renders lead nowhere | Two captures of the same version already differ. | Capture the same version twice and ignore anything smaller than that difference. Use the same pose, time, and order, and a lossless format. |
| It is unclear whether something is a hole, skin, or an accessory | They have similar colors. | Render with and without the hair from the same camera, on a loud background. |
| A better outline number, but the hair looks thinner | Hair now sits inside the face, where the outline cannot see it. | Look at the enlarged picture. Undo the change. |
| Loose pieces or surfaces seen from behind are noticed late | They look like shading in a normal picture. | Render from all directions, from above, and from below on a loud background, with the back of every surface in another loud color. |
| Captures fail or overwrite each other | Too many ran at once, or two names differ only in upper and lower case. | Run two or three at a time. Keep names different without relying on case. |
| The next measurement is slow or hangs | A browser from an interrupted run is still open. | Close it on interruption, and look for leftovers before timing anything. |
| A tool update breaks another character | It was tested on one character. | Build a second character before keeping a change to a tool. |
| The disk is almost full after a series of builds | Every trial left its `.pkl` files behind. | Check the free space before building. See "Files and tools" in [Coordinate and judge](coordinator.md#files-and-tools) before you delete anything. |
