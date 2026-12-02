"""Cuts and speeds up a screen recording from an edit plan, and maps old timestamps to new ones.

    python edit_video.py plan.json

plan.json:
    {
      "source": "~/Downloads/recording.mp4",
      "output": "~/Downloads/recording - edited.mp4",
      "keep": [
        {"start": 0, "end": 25},
        {"start": 25, "end": 95, "speed": 1.75},
        {"start": 157, "end": 304},
        {"start": 312, "end": null}
      ],
      "endHold": 2
    }

Anything between "keep" ranges is cut. "speed" > 1 speeds a range up; "end": null runs to the end of
the source; "endHold" freezes the last frame for that many seconds. The output has a silent stereo
track so it drops cleanly under a voiceover. Prints each kept range's new start and end, and the
new duration, so beat timings can be moved onto the edited video.
"""
import json
import subprocess
import sys
from pathlib import Path


def duration(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def main():
    plan = json.loads(Path(sys.argv[1]).read_text())
    source = Path(plan["source"]).expanduser()
    output = Path(plan["output"]).expanduser()
    total = duration(source)
    hold = float(plan.get("endHold", 0))

    filters, labels, mapping, cursor = [], [], [], 0.0
    for i, seg in enumerate(plan["keep"]):
        start, end = float(seg["start"]), float(seg["end"] if seg.get("end") is not None else total)
        speed = float(seg.get("speed", 1))
        last = i == len(plan["keep"]) - 1
        chain = f"[0:v]trim={start}:{end},setpts=(PTS-STARTPTS)/{speed}"
        length = (end - start) / speed
        if last and hold:
            chain += f",tpad=stop_mode=clone:stop_duration={hold}"
            length += hold
        filters.append(chain + f"[s{i}]")
        labels.append(f"[s{i}]")
        mapping.append({"source": [start, round(end, 2)], "speed": speed,
                        "edited": [round(cursor, 2), round(cursor + length, 2)]})
        cursor += length
    filters.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0,fps=30,format=yuv420p[v]")

    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex", ";".join(filters),
                    "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(output)], check=True)
    print(json.dumps({"output": str(output), "sourceDuration": round(total, 2),
                      "editedDuration": round(duration(output), 2), "ranges": mapping}, indent=1))


if __name__ == "__main__":
    main()
