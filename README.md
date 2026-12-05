# Stream Clipper

Automatically finds the best moments in long stream recordings and turns them into edited vertical clips (1080×1920) for YouTube Shorts, TikTok and Reels. It can also work **while a stream is still live**.

Built for the GTA VI launch week (November 2026), but it works with any stream or gameplay recording.

> 🇭🇷 Croatian documentation: [README.hr.md](README.hr.md)

## Features

- **Highlight detection**: finds moments using audio spikes (shouting, laughter, explosions) and Twitch chat activity (message bursts, `KEKW`, `LUL`, `CLIP`, `???`).
- **Smart cutting**: each clip starts at the beginning of the thought and ends on the reaction. Dead air is removed, giving clips of 12–40 s.
- **Automatic editing**: word-by-word subtitles (Whisper), zoom on the peak, progress bar, hook text on top and a credit line for the creator.
- **Filtering**: skips sub/donation alerts and moments without a real reaction.
- **Live mode**: records a stream and produces clips about 10 minutes after each moment happens.
- **Compilations**: combines the best clips into a "Top 5" video with an optional voice-over intro.
- **Long-form**: builds a longer highlights video from the last N hours of recordings.
- **Optional AI (`--ai`)**: Claude writes hooks and titles, flags story spoilers and drops boring clips. Costs about 1–2 cents per clip, with a configurable budget.

## Requirements

- Python 3.9+
- [ffmpeg](https://ffmpeg.org/) in your `PATH`

```
pip install -r requirements.txt
```

`anthropic` is only needed for `--ai`. Set your API key as an environment variable, never in the code:

```
setx ANTHROPIC_API_KEY "your-key"
```

## Usage

**Clip an existing recording:**
```
python clipper.py recording.mp4
python clipper.py recording.mp4 --count 15 --mode crop
python clipper.py recording.mp4 --dry-run        # only list candidate moments
```

**Live mode (record and clip a Twitch stream):**
```
python live.py <channel> --dir recordings/<channel> --record --streamer "<Display Name>"
```
For YouTube or Kick, add `--url <stream url>`. On those platforms only audio is used for detection, because chat is Twitch-only.

**Top 5 compilation:**
```
python compile.py recordings/a/clips recordings/b/clips --top 5 --voice intro.m4a --out top5.mp4
```

**Long-form highlights:**
```
python longform.py --hours 12 --count 15
```

Run any script with `--help` to see all options.

## Project structure

| File | Purpose |
|---|---|
| `clipper.py` | highlight detection and clip rendering for a single recording |
| `live.py` | records a live stream in segments and clips it as it goes |
| `chat_logger.py` | logs Twitch chat (anonymous, read-only) |
| `editor.py` | editing: smart cuts, subtitles, zoom, hooks, AI |
| `compile.py` | "Top N" compilations |
| `longform.py` | long highlights video |
| `recorder.html` | older way to record a browser tab |
| `*.bat` | Windows one-click shortcuts |

Code comments and console output are currently in Croatian.

## Responsible use

This tool processes video. It does not give you rights to it.
- Clip only your own content, or creators who allow clipping (many run official clipping programs). Always credit the creator.
- In-game radio music is licensed and will trigger Content ID claims.
- Don't use this to hide reuploads from Content ID or to break platform rules.

## About

Built by Fran with the help of [Claude](https://claude.ai) (Anthropic), which wrote much of the code from my ideas and testing.

## License

[MIT](LICENSE)
