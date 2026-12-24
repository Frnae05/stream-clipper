---
name: verify
description: "Check a change to Auto Clipper end to end: run the tests, render real clips from a synthetic stream with the CLI and look at the frames. Use before saying any change to the Python scripts, profiles or .bat files is done. Not needed for README-only changes."
user-invocable: true
---

Run from the repository root. Never use `--ai` (costs money) or `--record` (needs a real stream) here.
Never write test media into the repository: everything goes into `$W`.

## 1. Tests

```bash
python -m pytest -q -rs
```

Needs `ffmpeg`, `ffprobe` and `pip install pytest anthropic`. Report skipped tests: a skip is not a pass.

## 2. Render from a synthetic stream

One block, so `$W` stays set. Two loud moments, at 40 s and 95 s.

```bash
R="$PWD"; W="$(mktemp -d)"; unset CLIPPER_PROFILE; export PYTHONIOENCODING=utf-8
ffmpeg -v error -y -f lavfi -i testsrc2=size=1280x720:rate=30:duration=150 \
  -f lavfi -i "aevalsrc='0.02*(random(0)-0.5)+if(between(t,40,43)+between(t,95,98),0.7*sin(2*PI*440*t),0)':s=48000:d=150" \
  -c:v libx264 -preset ultrafast -crf 35 -c:a aac -shortest "$W/stream_1795000000.mkv"
cd "$W"
python "$R/clipper.py" stream_1795000000.mkv --no-captions --no-filter --count 2 --min-gap 20 --length 20 --streamer Tester --out clips
python "$R/compile.py" clips --top 2 --out top.mp4
for f in clips/*.mp4 top.mp4; do
  echo "== $f"; ffprobe -v error -show_entries stream=codec_type,width,height:format=duration -of compact "$f"
  ffmpeg -v error -y -i "$f" -vf "fps=1/3,scale=270:-2,tile=4x2" -frames:v 1 "${f%.mp4}_sheet.png"
done
echo "$W"; cd "$R"
```

Expect: 2 moments, clips 1080x1920 of about 20 s with audio, and a `top.mp4`.

## 3. Look at the frames

Open every `*_sheet.png` with the Read tool. Check: 9:16 picture on a blurred background, hook banner
readable and not cut off, progress bar advancing, credit present, no black or frozen frames.
A successful exit code alone does not count.

## 4. Test the part you changed

Try to break it. Pick what applies:

- `--mode crop` and `--mode horizontal` (horizontal is 1920x1080)
- `--profile gta6` and `--profile podcast`
- a source shorter than `--length`, or with no loud moment (clear message, no traceback)
- a path with spaces and non-ASCII characters (`čćžšđ`)
- `live.py`: copy the stream to `$W/live/seg_1795000000.webm` and run `python "$R/live.py" tester --dir "$W/live" --no-chat --no-captions --no-filter`,
  stopping it with `timeout -s INT 120` (exit code 124 is expected); check `$W/live/clips`
- `.bat` files cannot run on Linux: read them and check every flag against `--help`

## Not covered here

Say so in the report when the change touches these:

- captions, smart cut and the reaction filter (need `faster-whisper` and its model download)
- the cloned voice (`voice.py`, needs the user's GPU and recordings)
- recording real streams and chat (`--record`, `chat_logger.py`)
- Windows behaviour (CI runs the tests on Windows after a push)

## Report

State what you ran, what it printed, what you saw in the frames and what you did not check.
If something failed, give the error.
