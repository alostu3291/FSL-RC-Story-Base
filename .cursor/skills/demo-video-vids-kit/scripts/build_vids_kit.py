"""Builds a Google Vids import kit from an edited video and a voiceover script.

    python build_vids_kit.py script.json

script.json (times are on the edited video, in seconds):
    {
      "title": "Verdant video",
      "video": "~/Downloads/recording - edited.mp4",
      "output": "~/Downloads/Verdant Vids kit",
      "captionColor": "1F4D3A",
      "musicBrief": "Warm, optimistic acoustic, about 100 BPM, ...",
      "beats": [
        {"start": 0, "end": 5, "caption": null, "vo": "Line to record."},
        {"start": 5, "end": 20, "caption": "The day is planned before the truck starts", "vo": "..."}
      ]
    }

Writes to "output":
    <title> - Vids import.pptx   one 16:9 slide per beat: a still from the beat, the caption as an
                                 editable text box (omitted when caption is null), the vo line as
                                 speaker notes (Vids turns notes into each scene's script)
    clips/NN - <caption>.mp4     the beat's footage, no audio
    HOW TO IMPORT INTO GOOGLE VIDS.txt

Warns when a line is longer than the beat allows at 2.5 words per second.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

WORDS_PER_SECOND = 2.5

HOW_TO = """{title}: importing into Google Vids
{rule}

What's in this folder
- {deck}: {count} slides, one per scene. Each slide shows that scene's screen, has the value
  statement as an editable caption, and carries the voiceover line in its speaker notes.
- clips/: the edited video cut into the same {count} scenes (01 to {last:02d}), no audio.

1. Upload to Google Drive
   Drag this whole folder into Google Drive. Open the .pptx with Google Slides
   (right-click > Open with > Google Slides). Vids imports from that Google Slides copy.

2. Create the Vids project from the slides
   Google Vids > New video > Import slides (or File > Import slides in an existing video).
   Pick the deck, click Select all slides, then Import slides.
   Each slide becomes a scene, and its speaker notes become that scene's script.

3. Put the real footage in each scene
   For each scene: Insert > Video > Google Drive, choose the matching clip from clips/
   (scene 4 gets "04 - ..."), fill the scene with it, send it behind the caption (or delete the
   still), and set the scene's length to the clip's length.

4. Voiceover
   Each scene's script is already filled in. Generate it with a Vids voice, or record your own.

5. Music
   Add a track from the Vids audio library. Brief: {music}
   Keep it low under the voice (roughly 15 to 20% volume), a bit louder on the title and end cards.
"""


def words(text):
    return len(text.split())


def safe(text):
    return re.sub(r"[^A-Za-z0-9 ,-]", "", text or "").strip()[:50]


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    video = Path(spec["video"]).expanduser()
    out = Path(spec["output"]).expanduser()
    (out / "clips").mkdir(parents=True, exist_ok=True)
    color = RGBColor.from_string(spec.get("captionColor", "1F4D3A"))
    beats = spec["beats"]

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    warnings = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, beat in enumerate(beats, 1):
            start, end = float(beat["start"]), float(beat["end"])
            seconds = end - start
            if words(beat["vo"]) > seconds * WORDS_PER_SECOND:
                warnings.append(f"Beat {i} ({start:g}-{end:g}s): {words(beat['vo'])} words, room for "
                                f"{int(seconds * WORDS_PER_SECOND)}")
            name = f"{i:02d} - {safe(beat.get('caption')) or safe(beat['vo'])}"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start}", "-to", f"{end}",
                            "-i", str(video), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "clips" / f"{name}.mp4")],
                           check=True)
            still = Path(tmp) / f"{i:02d}.jpg"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                            "-ss", f"{start + min(2.0, seconds / 2)}", "-i", str(video),
                            "-frames:v", "1", "-q:v", "2", str(still)], check=True)

            slide = prs.slides.add_slide(prs.slide_layouts[6])
            slide.shapes.add_picture(str(still), 0, 0, prs.slide_width, prs.slide_height)
            if beat.get("caption"):
                bar = slide.shapes.add_shape(1, Inches(0.6), Inches(6.15), Inches(5.6), Inches(0.85))
                bar.fill.solid()
                bar.fill.fore_color.rgb = color
                bar.line.fill.background()
                frame = bar.text_frame
                frame.word_wrap = True
                frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                frame.margin_left = frame.margin_right = Inches(0.2)
                para = frame.paragraphs[0]
                para.alignment = PP_ALIGN.LEFT
                run = para.add_run()
                run.text = beat["caption"]
                run.font.size, run.font.bold = Pt(20), True
                run.font.color.rgb = RGBColor(255, 255, 255)
            slide.notes_slide.notes_text_frame.text = beat["vo"]

    deck = f"{spec['title']} - Vids import.pptx"
    prs.save(out / deck)
    title = f"{spec['title']}"
    (out / "HOW TO IMPORT INTO GOOGLE VIDS.txt").write_text(HOW_TO.format(
        title=title, rule="=" * (len(title) + 30), deck=deck, count=len(beats), last=len(beats),
        music=spec.get("musicBrief", "warm, optimistic, no vocals, steady under a voiceover.")))
    print(json.dumps({"output": str(out), "deck": deck, "clips": len(beats),
                      "voiceoverWords": sum(words(b["vo"]) for b in beats), "warnings": warnings}, indent=1))


if __name__ == "__main__":
    main()
