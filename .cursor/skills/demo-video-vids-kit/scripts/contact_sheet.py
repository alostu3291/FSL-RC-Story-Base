"""Samples a video every N seconds and tiles the frames into labelled contact sheets.

    python contact_sheet.py VIDEO --every 5 --out /tmp/sheets [--start 0 --end 60]

Prints the duration and the sheet paths. Read the sheets as images to map scenes to timestamps;
re-run with a smaller --every over a short --start/--end window to find exact cut points.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COLS, ROWS, TILE_W = 3, 4, 640


def duration(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", video],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("--every", type=float, default=5)
    parser.add_argument("--out", default="/tmp/sheets")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float)
    args = parser.parse_args()

    total = duration(args.video)
    end = min(args.end or total, total)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        t = args.start
        while t < end:
            path = Path(tmp) / f"{t:08.2f}.jpg"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t}", "-i", args.video,
                            "-frames:v", "1", "-vf", f"scale={TILE_W}:-2", str(path)], check=True)
            if path.exists():
                frames.append((t, Image.open(path).convert("RGB")))
            t += args.every

        font = ImageFont.load_default(size=26)
        per_sheet = COLS * ROWS
        sheets = []
        for s in range(0, len(frames), per_sheet):
            chunk = frames[s:s + per_sheet]
            tile_h = chunk[0][1].height
            sheet = Image.new("RGB", (COLS * TILE_W, ROWS * (tile_h + 36)), "black")
            draw = ImageDraw.Draw(sheet)
            for i, (t, img) in enumerate(chunk):
                x, y = (i % COLS) * TILE_W, (i // COLS) * (tile_h + 36)
                draw.text((x + 8, y + 4), f"{int(t // 60)}:{t % 60:05.2f}", fill="yellow", font=font)
                sheet.paste(img, (x, y + 36))
            path = out / f"sheet_{len(sheets):02d}.jpg"
            sheet.save(path, quality=75)
            sheets.append(str(path))
    print(json.dumps({"duration": round(total, 2), "frames": len(frames), "sheets": sheets}, indent=1))


if __name__ == "__main__":
    main()
