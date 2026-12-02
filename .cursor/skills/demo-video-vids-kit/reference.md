# Demo video findings

From producing the Verdant pest control video (Field Service mobile and Revenue Cloud, December
2026). Read this before trying a local voiceover or music render, or when a step misbehaves.

## Where each piece is best made

| Piece | Best | Why |
|-------|------|-----|
| Footage review, trims, speed-ups, clips | ffmpeg (local) | Exact, repeatable, free |
| Talk track | Canvas from `script.json` | Timing, value statements and word budgets in one view |
| Voiceover | Google Vids voices | Clearly better than free offline voices |
| Music | Google Vids audio library | A produced track beats anything composed in code |
| Final assembly | Google Vids via Import slides | Stays editable; the user finishes it |

## Google Vids

- No public API to create or edit a Vids project. **Import slides** is the official path:
  each slide becomes a scene, speaker notes become the scene's script.
- Slides import doesn't carry video embedded in a .pptx (Google Slides drops it), so the kit
  ships stills on the slides plus `clips/` to insert per scene.
- Background colour per scene: select the scene, click empty canvas, Background > Color >
  Custom hex. If missing, a full-bleed rectangle sent to the back does the same.
- "Vids Studio" (GitHub, unofficial) drives the Vids editor through Chrome extensions and a
  local bridge for Codex or Claude Code; useapi.net wraps Vids generation with your Google
  account. Neither is appropriate for a company Workspace without IT approval.

## Local voiceover (preview only)

Useful to hear the pacing before going to Vids. Both are free for commercial use and offline.

- **Piper** (`pip install piper-tts`, voices via `python -m piper.download_voices en_US-ryan-high`):
  fast, clear, noticeably synthetic. Ryan (male) fit every beat at natural speed.
- **Kokoro** (`pip install kokoro-onnx soundfile`; model files `kokoro-v1.0.onnx` and
  `voices-v1.0.bin` from the thewh1teagle/kokoro-onnx GitHub release `model-files-v1.0`):
  more natural, reads about 8% slower than Piper. Best voices: `af_heart` (warm female),
  `af_bella`, `am_michael` (warm male). `kokoro.create(text, voice=..., speed=..., lang="en-us")`
  returns 24 kHz samples.
- Write "AI" as "A.I." so it's spoken as letters.
- Place each line 0.4 s after its beat starts; if a line overflows, let it push the next line
  rather than speeding past 8%. Start the closing line about a second before the end card.

## Local music (preview only)

A procedural bed (numpy and scipy: Karplus-Strong plucked guitar, sine keys, detuned pad,
synthesized kick, shaker and clap, FFT reverb) is possible in about 200 lines and renders in
seconds, but it sounds like a simple loop. Use Vids' library for anything shared.

Brief that matched this kind of story: warm, optimistic acoustic, 95 to 105 BPM, major key,
plucked guitar and soft keys, light percussion, sparse intro, fuller through the close, a lift
for the upsell section, a resolved ending, no vocals.

## Mixing levels (ffmpeg)

- Voice: highpass 80 Hz, gentle compressor, gain to about -20 dB mean in a speech window.
  Measure each voice; levels differ by up to 9 dB between voices. Don't rely on `loudnorm`
  for the voice alone.
- Music ducked under the voice with `sidechaincompress` (threshold 0.02, ratio 8, attack 15 ms,
  release 600 ms) lands about 13 dB under the voice; it rises in pauses.
- Final `loudnorm=I=-16:TP=-1.5` for web video.
- Check by rendering the processed voice and ducked music as separate files and comparing
  `volumedetect` mean volume over the same window.

## Shell and tool pitfalls

- The Homebrew ffmpeg has no `drawtext`; label frames with Pillow (`contact_sheet.py` does).
- zsh doesn't word-split `$var` in `for` loops (`set -- $r` gets one argument); use
  `for a b in 0 25 30 60; do ... done`.
- zsh treats `$2:r` as a path modifier, which breaks ffmpeg options like
  `threshold=$2:ratio=...`; write `${2}`.
- Without ffmpeg, macOS can extract frames through AVFoundation (a short Swift script with
  `AVAssetImageGenerator`).
- Screen recordings often carry a silent audio track; check with `volumedetect` before
  worrying about retiming audio.
