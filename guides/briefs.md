# Brief templates

The lead model fills in the placeholders and sends the brief to the worker or reviewer. Keep it short. Landmark placement was more accurate with compact instructions. Add detail when it addresses a known error. Use the terms in `glossary.md` and include numerical targets and acceptance criteria.

## Build brief

Use a worker model for a single stage or for consecutive stages through delivery.

```text
Build stage {number}, "{title}", for the 3D character {character name}.
Guide: read all of {$S}/guides/{number and name}.md first and follow its steps in order.
Paths: S={skill directory} W={working directory} PY={Python executable}
Inputs: {paths to outputs that passed the previous stage}
Writable paths: {only the paths named in the guide}. Leave the tools and guides untouched. Stay within the specified folders. Work without Git, subagents, or external services.
Finish: stop when all of the guide's checks pass.
Retries: stay within the limits in the guide and spend at most {30} minutes. If you cannot pass, stop with the measurements, image locations, and likely cause.
Report: follow the guide's report format. Add one line on what failed and one line on any unclear instruction.
```

## Request a correction

Use the correction template in `glossary.md`. Ask for one correction at a time. Translate the reviewer's observations into timestamps, viewing directions, and component names.

## Request work beyond the guides

Use this for a new motion, camerawork, or a similar addition.

```text
Create {deliverable} for {purpose and audience}.
Format: {file type and field meanings. Include the relevant guide section}.
Constraints: {3–5 lines from glossary.md, with measurable criteria}.
Check: {command}. Stop when it passes.
Writable paths: {paths}.
```

## Review brief

Use a reviewer who did not build the result, preferably a model from another provider.

```text
Look at the attached images or video. Answer each question with Yes, No, or Unclear.
For No, give the viewing direction, timestamp where applicable, and screen location. You can omit suggestions for a fix.
Reference: {selected illustration}   Review material: {paths to images or video}
Questions: {the guide's checklist, one question per line}
Finally, list up to three immediately noticeable issues outside the checklist, in order of severity.
```

Keep numerical results and prior corrections out of the review brief.

## Illustration brief

Use the prompt in `01-art.md`. Attach the references and tell the creator to open and inspect the result and retry up to three times if needed.
