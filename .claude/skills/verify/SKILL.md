---
name: verify
description: "Check a change to Auto Clipper end to end: run the tests, render real clips from a synthetic stream with the CLI and look at the frames. Use before saying any change to the Python scripts, profiles or .bat files is done. Not needed for README-only changes."
user-invocable: true
---

Run from the repository root. Never use `--ai` (costs money) or `--record` (needs a real stream) here.
Never write test media into the repository: everything goes into `$W`.
Activate the project's venv first if there is one. Each block is self-contained: run it whole, because
shell variables do not carry over to the next command. On Windows use Git Bash.

## 1. Tests

```bash
PY="$(command -v python || command -v python3)"; "$PY" -m pytest -q -rs
```

Needs `ffmpeg`, `ffprobe` and `pip install pytest anthropic`. Report skipped tests: a skip is not a pass.

## 2. Render from a synthetic stream

Two loud moments, at 40 s and 95 s. `set -e` makes any failed step fail the block.

```bash
(
set -e
R="$PWD"; W="$(mktemp -d)"; PY="$(command -v python || command -v python3)"
unset CLIPPER_PROFILE; export PYTHONIOENCODING=utf-8
echo "$W"
ffmpeg -v error -y -f lavfi -i testsrc2=size=1280x720:rate=30:duration=150 \
  -f lavfi -i "aevalsrc='0.02*(random(0)-0.5)+if(between(t,40,43)+between(t,95,98),0.7*sin(2*PI*440*t),0)':s=48000:d=150" \
  -c:v libx264 -preset ultrafast -crf 35 -c:a aac -shortest "$W/stream_1795000000.mkv"
cd "$W"
"$PY" "$R/clipper.py" stream_1795000000.mkv --no-captions --no-filter --count 2 --min-gap 20 --length 20 --streamer Tester --out clips
"$PY" "$R/compile.py" clips --top 2 --out top.mp4
for f in clips/*.mp4 top.mp4; do
  echo "== $f"; ffprobe -v error -show_entries stream=codec_type,width,height:format=duration -of compact "$f"
  ffmpeg -v error -y -i "$f" -vf "fps=1/3,scale=270:-2,tile=4x2" -frames:v 1 "${f%.mp4}_sheet.png"
done
)
```

Expect: 2 moments, clips 1080x1920 of about 20 s with audio, and a `top.mp4`.

## 3. Look at the frames

Open every `*_sheet.png` with the Read tool. Check: 9:16 picture on a blurred background, hook banner
readable and not cut off, progress bar advancing, credit present, no black or frozen frames.
A successful exit code alone does not count.

## 4. Test the part you changed

Try to break it. Pick what applies (edit the block in step 2 and give each run its own `--out`):

- `--mode crop` and `--mode horizontal` (horizontal is 1920x1080)
- `--profile gta6` and `--profile podcast`
- a source shorter than `--length`, or with no loud moment (clear message, no traceback)
- a path with spaces and non-ASCII characters (`čćžšđ`)
- `.bat` files cannot run on Linux: read them and check every flag against `--help`

### live.py, longform.py, upload_prep.py

Run this when you touch any of them, or code they share (`clipper.py`, `editor.py`, `clip_profile.py`).
`live.py` never exits by itself, so the helper stops it once the segment is processed.

```bash
(
set -e
R="$PWD"; W="$(mktemp -d)"; PY="$(command -v python || command -v python3)"
unset CLIPPER_PROFILE; export PYTHONIOENCODING=utf-8
echo "$W"; mkdir -p "$W/rec/tester"
ffmpeg -v error -y -f lavfi -i testsrc2=size=1280x720:rate=30:duration=150 \
  -f lavfi -i "aevalsrc='0.02*(random(0)-0.5)+if(between(t,40,43),0.7*sin(2*PI*440*t),0)':s=48000:d=150" \
  -c:v libx264 -preset ultrafast -crf 35 -c:a aac -shortest "$W/source.mkv"
cp "$W/source.mkv" "$W/rec/tester/seg_$(($(date +%s) - 600)).webm"
"$PY" - "$R" "$W/rec/tester" <<'PYEOF'
import glob, json, os, signal, subprocess, sys, time
root, d = sys.argv[1:]
seg = os.path.basename(glob.glob(os.path.join(d, "seg_*.webm"))[0])
p = subprocess.Popen([sys.executable, "-u", os.path.join(root, "live.py"), "tester", "--dir", d,
                      "--no-chat", "--no-captions", "--no-filter"])
state, deadline = {}, time.time() + 300
try:
    while seg not in state.get("done", []) and p.poll() is None and time.time() < deadline:
        time.sleep(2)
        try:
            with open(os.path.join(d, ".live_state.json")) as f:
                state = json.load(f)
        except (OSError, ValueError):
            pass
finally:
    if p.poll() is None:
        p.terminate() if os.name == "nt" else p.send_signal(signal.SIGINT)
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()
if seg not in state.get("done", []) or seg in state.get("bad", []):
    sys.exit("live.py did not process the segment")
if not glob.glob(os.path.join(d, "clips", "*.mp4")):
    sys.exit("live.py made no clip")
PYEOF
# longform.py always asks for captions: hide faster-whisper so it needs no model download
mkdir "$W/nowhisper"; echo "raise ImportError" > "$W/nowhisper/faster_whisper.py"
PYTHONPATH="$W/nowhisper" "$PY" "$R/longform.py" --recordings "$W/rec" --count 1 --each 20 --out "$W/longform"
"$PY" "$R/upload_prep.py" "$W/upload" "$(ls "$W"/rec/tester/clips/*.mp4 | head -1)@720"
ls "$W"/longform/*/video.mp4 "$W"/longform/*/thumbnail.jpg "$W"/longform/*/description.txt "$W"/upload/*.mp4
)
```

Then open the `thumbnail.jpg` and check the text on it.

## Not covered here

Say so in the report when the change touches these:

- captions, smart cut and the reaction filter (need `faster-whisper` and its model download)
- the cloned voice (`voice.py`, `add_voice.py`, needs the user's GPU and recordings)
- recording real streams and chat (`--record`, `chat_logger.py`)
- Windows behaviour (CI runs the tests on Windows after a push)

## Report

State what you ran, what it printed, what you saw in the frames and what you did not check.
If something failed, give the error.
