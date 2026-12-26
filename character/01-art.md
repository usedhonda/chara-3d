# 1. Prepare the artwork

Choose one front-facing illustration as the source for the 3D character. Preserve the selected face throughout the workflow. The user provides the illustration or chooses one made by an image-generation tool. Wait for their choice before proceeding.

**One illustration is enough.** Stage 2 extracts the side and back views from the turntable video.

## Supported designs

The standard workflow supports loose, chin- to shoulder-length hair with one of two outfits: a collared shirt with a bib apron, trousers, and flat shoes, or a buttoned jacket over a collared shirt with long trousers and flat leather shoes. Short hair with both ears visible has a separate, newer path ([Short hair and visible ears](04c-short-hair.md)). Glasses, hats, long tied-up hair, animal ears, skirts without trousers, tails, and other outfits require additional tooling. Tell the user before starting. If they want to extend the workflow, see `help/extend.md`; assign that work to the lead model.

For a head-only result, run stages 2–4. Any outfit works if the hairstyle is supported.

## Inputs to prepare

| Image | Requirements |
|---|---|
| Selected illustration | An exact front view. Ideally it includes a large chest-up close-up and a full-body standing pose side by side. If it only shows the full body, aim for at least 600 pixels of head height to keep the facial texture sharp. |
| `in/front.png` | A vertical 1024×1536 full-body front view, from the top of the head to the soles. The character stands upright with arms hanging slightly away from their body and hands empty. |
| `in/face.png` | Crop the selected close-up with `crop.py`. Preserve the original facial artwork. |

Stage 2 creates `in/side.png` and `in/back.png`.

## Is this drawing strong enough?

The 3D can only be as rich as the drawing. One of our characters was finished, animated, and then rejected as "weak", because the drawing had a plain shirt and a plain apron. Redrawing the costume fixed what no 3D work could.

Put the drawing beside a finished character you admire, at the same size, and compare: number of colors, folds and seams, accessories, line quality, hair strands. If it is clearly plainer, improve the drawing first and let the user choose again.

## Changing the look of an existing character

When the user asks for a new look ("change the character", "make it flashy"), keep the face and the hairstyle unless they say otherwise. Change outfit, colors, accessories, and pose.

1. Read the user's existing artwork and the prompts behind it before drawing. Words such as "flashy" or "sexy" mean what those pictures show.
2. Attach the approved face as the only face reference, and write into the prompt what stays and what changes. Without that reference, all six of our first drafts were other people.
3. Judge each draft beside the approved face at the same eye distance, beside the user's other characters, and in the framing where it will be seen.
4. Keep what the user liked and change one thing per round. Offer one or two options.

## Black-and-white or manga artwork

- **Never let an image model color the face.** Asked only to add color, it redrew the face, and the user saw another person. Lay color over the original lines instead (multiply a color layer onto the drawing). An image model may color the clothes; put the original head back on top afterwards.
- Leave the pupils and their highlights as they are. Coloring or moving them changed the person.
- Vary the color by area so that the picture does not look flat: warmer on cheeks, nose, and ears, cooler under the chin; hair not pure black. Avoid strong painted light, because it ends up on the surface of the 3D.
- If the comic has no color setting, offer two palettes and let the user choose.
- A comic panel is often drawn from above or below. Straighten the head only; do not redraw it. Do not take body proportions from such a panel.
- **Finish the drawing before you make the videos.** If you straighten, resize, or repaint the face afterwards, the drawing and the videos no longer match. Straightening alone lowered the agreement in stage 4 from 0.998 to 0.898, and 0.97 is needed. Make new videos from the final drawing.
- **A front view made from three-quarter panels tends to get a short nose and a younger face.** Take the distance from the eyes to the bottom of the nose, divided by the distance between the centers of the eyes, in the approved panels and in the new drawing. In one case it fell from 0.87–0.91 to 0.71–0.77, and those drawings were rejected. The number finds the error; the user decides on the likeness.
- Go back to the original panels for every new attempt. Using your last result as the next reference adds up the errors.
- Characters based on real people need that person's consent. Send only the drawing to outside services, never the photographs, and ask first.

## Procedure

1. If the user already has an illustration, go to step 2. Otherwise, create three or four candidates. Include all of these requirements in the prompt:
   - Exact front view, head and neck upright, both eyes at the same height and looking at the viewer, gentle closed-mouth smile.
   - For the full-body pose, feet shoulder-width apart, arms hanging slightly away from the torso, hands empty.
   - Flat, even lighting with no strong shadows and a plain pale cream background.
   - No text, logos, borders, props, or other people.
   - Describe each clothing detail by position, count, and side.
   - Ask for a natural action, not a list of shapes: "winking while talking", not "close one eye".
2. Show the candidates to the user and ask them to choose one. Ask at the same time which expressions the character will need, and have a drawing of each chosen now ([Head](04-head.md), step 7). If the user requests a revision, make it and let them choose again.
3. Crop the head: `$PY $S/tools/head/crop.py selected.png LEFT TOP SIZE $W/in/face.png`.
   - In the 1440×1440 output, aim for the top of the hair at 3–5% of the image height and the chin around 68%. **The midpoint between the eyes should be horizontally centered at 720±10.** The distance between the eyes should be about 20% of the width. Include the neck, collar, and part of the shoulders.
   - Measure the original with `$PY -I $S/tools/face/zoom.py IMAGE LEFT TOP WIDTH HEIGHT output.png`. Read the y coordinates of the highest hair point and lowest chin outline, and the left and right edges of each iris. The midpoint of each pair of iris edges is its center. Avoid automated circle detection because it can pick up bangs or lashes instead.
     Set `SIZE = (chin_y - hair_top_y) / 0.64`, `LEFT = eye_midpoint_x - SIZE / 2`, and `TOP = hair_top_y - SIZE * 0.04`.
   - Pixels outside the image are filled by reflection. If the drawing has less than `SIZE * 0.04` of space above the hair, the crop shows an upside-down strip of hair along its top edge and `crop.py` still passes. Extend the selected image upward with its own background first. If it includes part of an adjacent drawing, reduce the crop size slightly. Open the crop and inspect it.
4. Put the full-body front view at `$W/in/front.png`. If the selected illustration contains it, crop that region. Stage 2's `first.py` can remove stray fragments from an adjacent drawing.
5. If there is no full-body view, generate one with the front-view prompt below and have the user choose it. Check the proportions: divide the distance from the top of the hair to the soles by the distance from the top of the hair to the chin. Adult proportions should be six to seven heads tall. Regenerate a five-head-tall result.
6. **After the choice, the face is closed.** Do not redraw, sharpen, or restyle it. If another picture of the character is generated later, compare line darkness, line color, hair brightness, paper grain, eye height, and cloth color with the chosen drawing, not only positions. A redraw "with cleaner lines" matched to a few pixels, and the user still saw another person.
   To change only the eyes, cut them out, put skin underneath, and put the resized eyes back. Do not scale the area around them; locks and brows bend.

## Full-body generation prompts

Use the front-view prompt when there is no full-body reference. Use the side and back prompts **only when a turntable video is unavailable**. Video frames give more consistent proportions across the three views. For stills, use an image tool that accepts references. In testing, supplying only a close-up produced a figure five heads tall even when the prompt specified numerical proportions.

To get a chest-up close-up and a full-body view in one image, ask for a landscape 1536×1024 picture and say: "Left half: one large chest-up portrait. Right half: the same character standing, head to soles. Same face, same clothes, same drawing style in both." The two halves must not overlap.

Fill in the braces and submit only the fenced text. Inspect the reference at full size and describe each clothing detail by position, count, and side. **Describe only what's visible from that angle.** Mentioning front buttons or a front knot in the back-view prompt can make them appear on the back.

Front (reference: the selected illustration)
```
Draw one single full-body standing picture of the character in the attached picture. Draw only ONE figure, from the top of the head to the soles of the shoes, all inside the frame with a small margin. Do not draw a close-up.
Same character, same face, same hair with the same bangs and parting, same outfit, same proportions. Exact front view, orthographic view, no perspective, standing perfectly upright, head and neck not tilted, both eyes at the same height, eyes open looking at the viewer, closed mouth with a gentle smile. Feet flat, about shoulder-width apart. Both arms straight down slightly away from the body, relaxed open hands with five fingers, hands empty.
{Clothing details visible from the front}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text, no logo, no frame, no props, no other people. 1024x1536.
```

Profile (reference: the full-body front view)
```
Full side profile of the same character, showing her LEFT side, nose pointing to the LEFT edge of the picture. Same outfit, same proportions, same height in the frame. Orthographic view, no perspective, standing perfectly upright, both feet flat, one exactly behind the other, near arm hanging straight down at her side, relaxed open hand, hands empty. The front and back outlines of the torso, the hem and the heel and toe of the shoe are clearly visible.
{Clothing details visible from the side}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text. 1024x1536.
```

Back (reference: the full-body front view)
```
Exact back view of the same character. Same outfit, same proportions, same height in the frame. Orthographic view, no perspective, standing perfectly upright, feet flat, the same stance as the front view, both arms straight down slightly away from the body, relaxed open hands, hands empty.
{Clothing details visible from the back. Apron example: two narrow straps run straight down the back to the waist tie, no bow and no knot at the back, the apron is open at the back and the trousers show through the opening}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text. 1024x1536.
```

Adjust the pronouns in the prompts to match the character.
