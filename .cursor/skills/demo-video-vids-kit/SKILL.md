---
name: demo-video-vids-kit
description: Turns a demo screen recording into a value-led marketing video ready to finish in Google Vids - reviews the footage, trims and speeds it up with ffmpeg, writes a timed voiceover talk track (canvas), and outputs a Vids import kit (a .pptx with one slide per scene, the caption on each slide and the voiceover as speaker notes, plus one clip per scene) with the steps to finish it in Vids. Use when the user shares a demo video or .mp4 and asks for a voiceover, talk track, script, edit, marketing video, or to push it into Google Vids.
---

# Demo Video to Google Vids Kit

Google Vids gives the best voices and music, but it has no API. Its **Import slides** feature
turns each slide into a scene and each slide's speaker notes into that scene's script. So the
deliverable is a folder the user drags into Drive and imports, not a finished render.

## Quick Rules

1. Look at the footage before writing a word: contact sheets every 5 seconds, then 1-second
   sheets around each cut point.
2. Lead every beat with a value statement (the on-screen caption), then the line to record.
   Products are the engine; the customer outcome is the headline.
3. Budget 2.5 words per second of the beat. Lines over budget get trimmed, not sped up.
4. Edit before scripting the final timings: beat times are on the edited video.
5. Say only what the footage shows. If a capability isn't on screen, word it as a capability
   or ask for a re-record.
6. Hand over the kit with the Vids steps (step 6 below), and name the one manual part:
   inserting each clip into its scene.

## DO NOT

- **DO NOT** install unofficial browser extensions or third-party services that act in the
  user's Google account (for example "Vids Studio" or useapi.net) on a company Workspace.
- **DO NOT** use voices or music whose free tier forbids commercial use (ElevenLabs free).
- **DO NOT** overwrite the user's original recording; write `<name> - edited.mp4` next to it.

## Setup (once per machine)

```bash
brew install ffmpeg                       # free; the Homebrew build has no drawtext filter
python3 -m venv /tmp/vidkit-venv && /tmp/vidkit-venv/bin/pip install python-pptx pillow
```

Scripts are in this skill's `scripts/` folder; run them with `/tmp/vidkit-venv/bin/python`.

## Workflow

```
- [ ] 1. Review the footage (contact sheets)
- [ ] 2. Propose the title card and the edit
- [ ] 3. Edit the video (edit_video.py)
- [ ] 4. Write the talk track (script.json + canvas)
- [ ] 5. Build the Vids kit (build_vids_kit.py)
- [ ] 6. Hand over with the Vids steps
```

**1. Review the footage**

```bash
python scripts/contact_sheet.py "<video>" --every 5 --out /tmp/sheets
python scripts/contact_sheet.py "<video>" --every 1 --start 145 --end 165 --out /tmp/cut1
```

Read every sheet. List the scenes with their source times and what each shows. Note dead
time: typing, spinners, navigation, repeated screens.

**2. Propose the title and the edit**

Title: the business outcome in under eight words, the product line as a one-line subtitle.
Edit: speed typing and scrolling 1.5x to 2x, navigation 3x, cut spinners to a second, drop
repeated screens, hold the end card 6 to 7 seconds for the closing line. Estimate the new
length from the plan, not from 5-second samples.

**3. Edit**

Write a plan like `examples/verdant-pest-control.plan.json` and run:

```bash
python scripts/edit_video.py plan.json
```

It prints each range's new start and end. Use those to place beats on the edited video, then
check the result with a contact sheet.

**4. Talk track**

Write `script.json` like `examples/verdant-pest-control.script.json`: one beat per scene with
`start`, `end` (edited video), `caption` (the value statement, `null` on title and end cards)
and `vo`. Group beats under four or five value pillars. Present it as a canvas (timeline with
value, line, on-screen notes, word count against budget, and a read-through view for
recording); the canvas reads from the same beats.

**5. Build the kit**

```bash
python scripts/build_vids_kit.py script.json
```

Fix any over-budget warnings and rebuild. Output: `<title> - Vids import.pptx`, `clips/`,
`HOW TO IMPORT INTO GOOGLE VIDS.txt`. Open the folder in Finder (`open "<output>"`).

**6. Hand over (tell the user)**

1. Drag the kit folder into Google Drive; open the .pptx with Google Slides.
2. Google Vids > New video > **Import slides** > select all. Scenes arrive with scripts.
3. In each scene: Insert > Video > Google Drive > the matching clip; fill the frame, send it
   behind the caption, match the scene length to the clip.
4. Generate each scene's voiceover with a Vids voice; add music from the Vids library using
   the brief in the how-to file, about 15 to 20% volume under the voice.

## Additional resources

- What was tried and what worked (voices, music, mixing levels, shell pitfalls):
  [reference.md](reference.md)
- Worked example (Verdant pest control, 5:17 recording to a 4:02 edit, 16 beats):
  `examples/verdant-pest-control.plan.json`, `examples/verdant-pest-control.script.json`
