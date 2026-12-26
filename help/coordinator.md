# Coordinate and judge

For the coordinating model. Read this, [Make it look like the character](likeness.md), and [Lessons learned](lessons.md) once before the first stage.

## Before the first stage

1. Check the supported shapes in [Art](../character/01-art.md). Tell the user before starting if the hair or clothes fall outside the standard workflow.
2. Collect **everything the user has asked for** in `$W/state.md`, in their words: what to make, how, what to keep, what to leave out. Check every result against the whole list, not only against the latest remark. If your reading and their words differ, ask.
3. If the user names a method, use it first. Doing it later or replacing it is a separate, plain question.
4. Write down in `$W/state.md`, before any candidate exists:
   - what counts as passed, and by which picture,
   - a time limit for each stage,
   - when to turn back, and to which version,
   - what you will deliver if time runs out.

   Never loosen a line midway. Report what missed it.
5. Before you replace a method that produced a character the user accepted, list what that method did: parts, textures, comparison sheets, review rounds. Keep each, or say why not. One of our rebuilds lost the ear, the hair locks, and the comparison sheet this way, and nobody noticed until the user did.

## Run the work

1. Fill in one of the [worker briefs](briefs.md). Withhold reference answers and previous results. Use the guide's own wording for landmark placement.
2. Open at least one full-size result when the worker reports back and check it against the report. Compare the time of the report with the time you copied the files; a late fix is easy to leave behind.
3. Run the ladder in [Make it look like the character](likeness.md) after stages 4 and 5.
4. Send the results from stage 5 and from the chosen goal to a separate visual reviewer. For corrections and work outside the guide, use terms and measurements from the [glossary](glossary.md).
5. Take over once a problem reaches the guide's retry limit. Read [Troubleshooting](symptoms.md), check the landmark readings, then the input art and clips, then the tool. Add one row when you resolve a new problem.
6. Find out **which part** causes a defect before changing a number: render the parts one at a time on a bright background, with and without the hair.
7. Find out **which side** causes it: when a build looks worse than another, compare each with its own references first. That separates weak material from a weak tool. To tell tool, worker, and material apart, change one of them at a time against a combination that is known to work.
8. If three attempts do not visibly move the same defect, change the construction method.
9. When a check fails after a change, run it on the previous version before naming a cause.
10. Keep the first complete build as a fixed baseline. Discard a change that breaks something that already passed.
11. After every rebuild, check the exit code and the time of each output before opening it.
12. At the end of each stage, write three lines in `$W/state.md`: the best version, what was decided, and what to do next. Start the next stage in a fresh conversation from that file. Rereading a long conversation used about half of our budget.

## Judge quality

The builder's opinion that a result looks good is not evidence. Every automated check has passed on a model the user rejected at first sight.

1. **Outline first.** Run the outline gate in [Head](../character/04-head.md) over all 36 directions, and repeat it after every rebuild. While a line is broken, work on nothing else.
2. **The turntable and the drawing are the standard.** Judge the 3D directly below the matching video frames, enlarged. Before you name a defect or its cause, lay it over the source. An earlier version may stand in the same sheet to show what a change did, but "better than before" is never a pass. Another character is not a standard either.
3. **Frame the whole part.** An enlargement must contain the corrected part from end to end, on both sides, in all relevant angles. Crops that cut off the rest hid defects from us several times.
4. **Look for what was lost.** Ask the reviewer what the drawing has that the render does not: line color, softness, folds, light.
5. **Look underneath once.** Remove the hair, the jacket, or the arm and look at what it covers.
6. **Use a blind comparison.** Keep one board of a model the user accepted and one of a model the user rejected, made by `tools/view/overlay.py` with the same angles (`*_board.jpg`). Give a reviewer from another provider the new board mixed with those two under random letters, using the ranking brief in [Briefs](briefs.md).
   - If the reviewer does not put the rejected model last, the answer is void. Only then change the views or the reviewer. Do not change them because you dislike the answer.
   - The new model may be shown only if it ranks level with or above the accepted model. Fix the reviewer's listed defects otherwise.
   - Without such boards, show the user the outline boards at the end of stage 4 and keep that verdict as the first reference.
7. **Test a check before trusting it.** Run a new measurement on the reference, on an accepted model, and on a rejected one. If it does not separate them, use it to find problems and never as a pass. Measure how much the references disagree with each other, and never set a limit finer than that.
8. **Cover what a check skips.** `tools/body/check.py` only reports the head, hands, and knot. The outline tools see only a level turn. Look at those areas yourself, including from above and below. Before removing a check, put another one in place that measures the same property. A check that fails is not "wrong" until you have checked your own geometry.
9. **Treat "flat" as serious every time.** If two minor remarks point at the same spot, look for one shared cause before showing the result.
10. **Judge at two sizes:** enlarged, and at the size the user will see. Pick a reviewer that notices small shifts: in our trial, Sonnet missed 6 and 12 pixel shifts and GPT found them. Test the reviewer with a pair you shifted yourself.
11. **Check in the viewer that ships.** Numbers may come from the offline renderer. Some defects show in only one of the two.
12. **Motion cannot be judged from still pictures.** Compare a changed motion on the same frames and look at the frames that differ most, not at the average. Plan a round in which the user watches it at normal speed.
13. **Freeze what the user accepted.** Record a checksum of the accepted parts and pictures, and compare them after each rebuild. A later step must not change an accepted face.

## Work with the user

- **Show something early.** As soon as a rough full character exists, send the viewer page and continue without waiting. This also tests that the file reaches the user's machine.
- **Keep four decisions separate.** In the existing stage notes in `$W/state.md`, record what improved, which agreed conditions passed or remain unmet, which version the user chose, and which version is actually in use. Keep the agreed criteria and reference until the user changes them. A version that falls short stays a candidate, even if it looks better or is already live. For example, if a wink leaves the other eye open but misses the chosen expression, record that the movement works and the expression still needs work.
- **Decide what you can.** Once the goal and the reference are fixed, judge intermediate versions yourself. Ask only about taste, adoption, cost, or publishing, and put the questions together. Do not stop with a status report while the requested fix is unfinished.
- Show pictures, not descriptions. Offer two or three options at the same scale with the difference in one line. Use the user's language for every question, option, and caption.
- **What clearly loses to the reference is the next task**, not an item on a list of leftovers. What you can only find by enlarging may go on the list.
- Report defects, not praise. Say "looks good" only as a quotation of the user or the blind reviewer.
- When the user removes something, remove it from every deliverable of the same job.
- Reproduce the exact view the user was looking at before you explain a remark.
- Ask before sending artwork or renders to another provider, including for review. Never send private photos.
- Before publishing, confirm the right to every logo, artwork, photo, and song, and set the license fields ([Body](../character/05-body.md), section C).

## Files and tools

- Never write over an earlier version. Check that the name is free, and do not rely on upper and lower case to keep names apart.
- A copied work folder can contain links to the original. Run `ls -la` first, and copy with `cp -RL` so that you get real files. We rebuilt inside a copy whose `head` was a link and overwrote the older build.
- One writer per file. If two conversations share a folder, agree on who owns which file, and look at the list of changed files before saving a version.
- After changing a tool, build one character from an empty folder with the standard script and the exact files you hand over, then build a second character. A fix that passes on one face can break another.
- **Watch the size of trial builds.** In one watercolor build, `head.pkl` took about 200 MB and `chara.pkl` about 280 MB, so each trial added about half a gigabyte, and the disk once fell to 0.7 GB. Check the free space (`df -h "$W"`) before a series of builds. After you reject a trial, keep its settings, one comparison picture, and one line in `$W/state.md` on why it failed; its `.pkl` files can go.
- **Before you clean up, follow every link one step at a time.** Links can chain: comparison → trial A → trial B. Keep the link itself, every stop in between, and the last file. `realpath` shows only the last one. This prints each step, and reads a relative target from the folder that holds the link:

  ```sh
  links() { find "$1/" -type l -exec sh -c 'for p; do n=0; while [ -L "$p" ] && [ $n -lt 20 ]; do t=$(readlink "$p"); case "$t" in /*) ;; *) t="$(dirname "$p")/$t";; esac; echo "$p -> $t"; p="$t"; n=$((n+1)); done; done' _ {} +; }
  links "FOLDER"
  ```

  1. Run it on the chosen build and on its comparison folder. If a target is a folder, run it on that folder too.
  2. Run it on the parent folder of all your projects and search the output for each name you want to remove. Another project may link to it: one of our old versions was still in use by a different character.
  3. Move the old files aside, then rebuild the chosen version and make a comparison sheet. Delete nothing until both work.
- Before deleting build folders, copy the chosen version, the baseline, and the sources aside and check the copies. Reject the whole list if any entry is empty, is `.`, contains a path separator, or lacks the expected prefix. Move first, confirm that the build still runs, then delete. An empty line in such a list once erased a whole work folder.

Deliver once serious defects such as holes, a flat face, doubled outlines, intersections, or sliding feet are gone and no rung of the ladder fails at normal size. List the remaining minor issues for the user.
