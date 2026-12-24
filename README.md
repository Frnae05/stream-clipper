# Auto Clipper

Turns long streams, VODs and podcasts into ready-to-post **Shorts / TikToks / Reels** – automatically,
even **while the stream is still live**.

It finds the moments worth clipping (audio spikes + chat hype), cuts them so the payoff comes early,
and edits them: vertical 9:16 with blurred background, word-by-word captions, hook banner, punch-in zoom,
progress bar and credit. Optionally an AI writes the hook and title, and your own cloned voice reads the hook.

Built for one niche (streamers playing GTA VI), now generic: everything niche-specific lives in a
**profile** (`profiles/*.json`).

```
stream / VOD / podcast ──► moments (audio + chat) ──► filter (alerts, no reaction, black screens)
        ──► smart cut (peak in first ~12 s) ──► edit (captions, hook, zoom) ──► .mp4 + title/description
```

## Quick start

Needs **Python 3.9+** and **ffmpeg** (with `ffprobe`) on PATH.

macOS: Homebrew's regular `ffmpeg` lacks libass/freetype, so captions fail. Use `brew install ffmpeg-full` and
`export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"`. When recording live, keep the MacBook's lid open.

```bash
pip install -r requirements.txt          # all optional, see below
python clipper.py my_stream.mp4          # → clips/ with .mp4 + .txt (title, description) + .json
python clipper.py https://www.youtube.com/watch?v=...  --streamer "Channel Name"
python clipper.py vod.mkv --profile podcast --mode crop --count 5
python clipper.py vod.mkv --dry-run      # only list the moments it found
```

| Optional package | What you get |
|---|---|
| `faster-whisper` | captions, smart cutting on sentence boundaries, filters (donation alerts, "streamer doesn't react") |
| `anthropic` + `ANTHROPIC_API_KEY` | `--ai`: hook, title, topic score 1-10, spoiler / boring / off-topic flags (~$0.005 per clip, capped with `--ai-budget`) |
| `streamlink` | `live.py --record`: records Twitch / YouTube / Kick directly, no ads |
| `yt-dlp` | pass a URL instead of a file |
| F5-TTS (`requirements-voice.txt`, separate venv) | your cloned voice reads the hook (`add_voice.py`, `voice.py`) |

Without any of them it still works: audio-based moment detection, cutting and the vertical edit.

## Live: clips while the stream runs

```bash
python live.py kaicenat --dir recordings/kai --record --ai --streamer "Kai Cenat"
python live.py speed --dir recordings/speed --record --url https://www.youtube.com/@IShowSpeed/live
```

Records 10-minute segments, logs Twitch chat, and every segment produces up to `--per-segment` finished clips in
`<dir>/clips`. Waits if the stream is offline, keeps the PC awake, one process per folder.

## More tools

| Script | Does |
|---|---|
| `compile.py clips/ --top 5 --voice intro.m4a` | "TOP 5" vertical compilation, countdown numbers, your voice intro |
| `longform.py --hours 12 --count 12` | 16:9 long video from the best live moments + chapters + thumbnail |
| `upload_prep.py upload/ clip.mp4` | re-encodes under ~9.5 MB (for upload tools with size limits) |
| `add_voice.py clip.mp4` | adds your cloned-voice hook to an existing clip |
| `chat_logger.py` / `recorder.html` | standalone Twitch chat logger / record a browser tab |

## Profiles

A profile is a small JSON file; only the keys you set override the defaults in `clip_profile.py`.

```json
{
  "name": "Cooking stream clips",
  "content": "livestreams of a chef",
  "subject": "cooking live",
  "title_suffix": "#cooking",
  "hashtags": ["#cooking", "#food", "#shorts"],
  "title_examples": ["Chef nearly burns the kitchen down 😭"],
  "topic_guide": "HIGH (8-10): disasters, plating reveals, taste-test reactions. LOW (1-3): waiting, shopping lists.",
  "on_topic": "cooking",
  "disclaimer": "Fan channel."
}
```

Use it with `--profile cooking` (file in `profiles/`) or `--profile path/to/file.json`, or set `CLIPPER_PROFILE`.
Shipped: `default`, `gta6`, `podcast`. Typos in keys are reported instead of silently ignored.

Key fields: `content`/`subject` (what the AI is told the clips are), `title_suffix`, `hashtags`, `credit`,
`disclaimer`, `title_examples`, `topic_guide` (what counts as clickable), `on_topic` (AI skips clips that are not
about this), `pronunciations` (fixes for the cloned voice), `compilation_title`, `longform_*`.

## What makes the clips work (learned from real analytics)

* **Peak early.** Clips with the peak at second 20-26 of 30 lost ~70 % of viewers to swiping. The smart cut now
  starts at most 12 s before the peak (`LEAD_MAX` in `editor.py`) and fills the rest with the reaction.
* **Concrete topic in the title** ("got BRICKED after Lucia changed her outfit") beats "can't believe this moment".
  The AI gives every clip a `topic` score so you post the strongest ones.
* **Not every loud moment is a moment:** donation/sub alerts, BRB/loading screens and music without a reaction are
  filtered out; profanity is masked in titles/hooks (captions stay verbatim).
* **Copyright:** in-game radio/music can trigger Content ID. Upload as private, let the platform's checks finish,
  then schedule.

## Tests

```bash
pip install pytest
python -m pytest -q
```

Unit tests (moment detection, chat scoring, smart cut, captions, filters, profiles, AI packaging with a fake client,
live segment handling) plus an end-to-end test that renders clips and a compilation from a synthetic stream with
ffmpeg. CI runs them on Linux and Windows.

## Notes

* Clip responsibly: credit creators (done automatically), respect platform rules and creators' clipping policies.
  Real editing, commentary and your own voice are what make a channel more than a reupload.
* `voice/` (your voice samples) is in `.gitignore` – never commit it.
* Croatian readme: [README.hr.md](README.hr.md).
* License: MIT (see [LICENSE](LICENSE)).
