"""
Auto-clipper: finds the most interesting moments in a stream recording / VOD and turns them into
edited vertical (9:16) clips ready for YouTube Shorts, TikTok and Reels.

Signals:
  1. AUDIO – sudden loudness spikes (shouting, explosions, laughter)
  2. CHAT  – (optional) bursts of chat activity + hype emotes (KEKW, LUL, CLIP…)

Usage:
    python clipper.py stream_1763560000.webm
    python clipper.py stream_1763560000.webm --chat chat_xqc_1763559990.jsonl
    python clipper.py https://www.youtube.com/watch?v=...   --streamer "Channel"
    python clipper.py vod.mp4 --count 15 --mode crop --profile podcast
    python clipper.py vod.mp4 --dry-run          # only list the moments

Needs only Python 3.9+ and ffmpeg on PATH; optional extras in requirements.txt.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys

HYPE = re.compile(
    r"\b(kekw|lul|lulw|omegalul|lmao+|lol+|xd+|pog|poggers|pogchamp|pogu|clip|clipit|"
    r"monkas|wtf+|holy|omg|bro+|sheesh|w+|l+|deadass|icant|aware|ratjam|pepelaugh|"
    r"xqcl|gigachad|5head)\b|\?{2,}|!{2,}",
    re.I,
)


def safe_console():
    """A Windows console/redirect cannot always print ✂ 💀 – that must never crash the program."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass


# ---------------------------------------------------------------- ffmpeg helpers
def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path], capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def fix_webm(path):
    """MediaRecorder WebM has no seek index → remux to MKV (fast, no re-encoding)."""
    if not path.lower().endswith(".webm"):
        return path
    fixed = os.path.splitext(path)[0] + ".fixed.mkv"
    if os.path.exists(fixed) and os.path.getmtime(fixed) >= os.path.getmtime(path):
        return fixed
    print("[1/4] Fixing WebM (lossless remux)…")
    try:
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-fflags", "+genpts",
             "-i", path, "-c", "copy", fixed], capture_output=True)
    except subprocess.CalledProcessError:
        try:
            os.remove(fixed)
        except OSError:
            pass
        raise
    return fixed


def audio_levels(path):
    """Returns a list of RMS loudness (dB) for every second of the recording."""
    print("[2/4] Analysing audio…")
    has_audio = run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                     "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    if not has_audio:
        print("   ! No audio in the recording – using chat only (if available).")
        return []
    af = ("aresample=16000,asetnsamples=n=16000:p=0,"
          "astats=metadata=1:reset=1,"
          "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-")
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostats",
                          "-i", path, "-vn", "-ac", "1", "-af", af, "-f", "null", "-"],
                         stdout=subprocess.PIPE, text=True)
    levels = []
    for line in p.stdout:
        if "RMS_level=" in line:
            v = line.strip().split("=", 1)[1]
            try:
                f = float(v)
                levels.append(f if math.isfinite(f) else -90.0)
            except ValueError:
                levels.append(-90.0)
    p.wait()
    if not levels:
        print("   ! No audio in the recording – using chat only (if available).")
    return levels


# ---------------------------------------------------------------- signal math
def moving_avg(x, w):
    if w <= 1 or not x:
        return list(x)
    out, s, h = [], 0.0, w // 2
    pre = [0.0]
    for v in x:
        s += v
        pre.append(s)
    n = len(x)
    for i in range(n):
        a, b = max(0, i - h), min(n, i + h + 1)
        out.append((pre[b] - pre[a]) / (b - a))
    return out


def rolling_median(x, w, step=5):
    """Slow background level (so loud scenes are not 'interesting' the whole time)."""
    n, h = len(x), w // 2
    if n == 0:
        return []
    pts = {}
    for i in list(range(0, n, step)) + [n - 1]:
        win = sorted(x[max(0, i - h):min(n, i + h + 1)])
        pts[i] = win[len(win) // 2]
    keys = sorted(pts)
    out, k = [], 0
    for i in range(n):
        while k + 1 < len(keys) and keys[k + 1] <= i:
            k += 1
        a = keys[k]
        b = keys[min(k + 1, len(keys) - 1)]
        if b == a:
            out.append(pts[a])
        else:
            t = (i - a) / (b - a)
            out.append(pts[a] * (1 - t) + pts[b] * t)
    return out


def zscore(x, min_sd=1.0):
    """min_sd: for a flat signal sd is ~0, so even tiny noise would look like a 'peak'."""
    if not x:
        return []
    m = sum(x) / len(x)
    sd = max(math.sqrt(sum((v - m) ** 2 for v in x) / len(x)), min_sd)
    return [(v - m) / sd for v in x]


def audio_score(levels):
    if not levels:
        return []
    base = rolling_median(levels, 180)
    excess = [max(0.0, a - b) for a, b in zip(levels, base)]
    return zscore(moving_avg(excess, 5), min_sd=2.0)  # 2 dB


def chat_score(chat_path, start_epoch, n, delay):
    counts = [0.0] * n
    total = 0
    with open(chat_path, encoding="utf-8") as f:
        for line in f:
            try:
                msg = json.loads(line)
                i = int(float(msg["t"]) - start_epoch - delay)  # chat reacts later → shift back
                text = str(msg.get("m", ""))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # broken line (e.g. interrupted write) – skip
            if 0 <= i < n:
                counts[i] += 1.0 + 1.5 * len(HYPE.findall(text))
                total += 1
    print(f"   chat: {total} messages within the recording")
    if total < 20:
        print("   ! Too few chat messages during the recording – check --start / when the logger was started.")
        return [0.0] * n
    sm = moving_avg(counts, 10)
    base = rolling_median(sm, 300)
    # how many times more active chat is than usual (2x → 1.0, 4x → 3.0), max 6
    rel = [min(6.0, max(0.0, a / (b + 0.3) - 1.0)) for a, b in zip(sm, base)]
    # chat doesn't always react exactly `delay` s later → take the strongest reaction in the next ~10 s
    return [max(rel[i:i + 10]) for i in range(n)]


def pick_moments(score, count, min_gap, threshold):
    order = sorted(range(len(score)), key=lambda i: score[i], reverse=True)
    chosen = []
    for i in order:
        if score[i] < threshold or len(chosen) >= count:
            break
        if all(abs(i - j) >= min_gap for j in chosen):
            chosen.append(i)
    return chosen


# ---------------------------------------------------------------- rendering
def vf_for(mode):
    import editor
    return editor.base_filter(mode)[0] + "[v]"


def render(src, start, length, out, mode):
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-ss", f"{start:.2f}", "-i", src, "-t", f"{length:.2f}",
         "-filter_complex", vf_for(mode), "-map", "[v]", "-map", "0:a?",
         *__import__("editor").video_codec(), "-pix_fmt", "yuv420p",
         "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])


def add_edit_args(ap):
    import clip_profile
    g = ap.add_argument_group("editing")
    clip_profile.add_arg(g)
    g.add_argument("--streamer", help="streamer/speaker name (for credit, title and hashtags), e.g. xQc")
    g.add_argument("--banner", help="top banner text (default: AI hook / quote / profile banner_fallback)")
    g.add_argument("--whisper-model", default="small", help="tiny/base/small/medium (default small)")
    g.add_argument("--no-captions", action="store_true", help="no captions")
    g.add_argument("--no-zoom", action="store_true", help="no punch-in zoom")
    g.add_argument("--raw", action="store_true", help="no editing at all (plain cut)")
    g.add_argument("--no-filter", action="store_true",
                   help="keep sub/donation thank-yous and moments where the streamer does not react")
    g.add_argument("--min-words", type=int, default=4,
                   help="min words spoken around the peak (default 4)")
    g.add_argument("--fixed-length", action="store_true",
                   help="no smart cut: every clip exactly --length seconds")
    g.add_argument("--ai", action="store_true",
                   help="Claude writes the hook and title, flags spoilers and skips boring clips (needs ANTHROPIC_API_KEY, ~$0.005 per clip)")
    g.add_argument("--source-url", help="link to the original for credit/description (default https://twitch.tv/<streamer>)")
    g.add_argument("--no-voice", action="store_true",
                   help="no voice hook (your cloned voice reads the AI hook at the start)")
    g.add_argument("--ai-budget", type=float, default=0.75,
                   help="max $ AI spend per run (default 0.75); after that hooks are made without AI")


def apply_edit_args(a):
    import clip_profile
    import editor
    p = clip_profile.load(a.profile)
    print(f"   profile: {p['name']}")
    editor.set_ai_budget(a.ai_budget)


def fetch(url, out_dir="downloads"):
    """Link (YouTube/Twitch VOD/Kick…) → local file via yt-dlp (pip install yt-dlp)."""
    try:
        import yt_dlp
    except ImportError:
        sys.exit("For links install yt-dlp:  pip install yt-dlp   (or download the video first)")
    os.makedirs(out_dir, exist_ok=True)
    opts = {"outtmpl": os.path.join(out_dir, "%(id)s.%(ext)s"), "format": "bv*[height<=1080]+ba/b",
            "merge_output_format": "mkv", "quiet": True, "noprogress": True}
    print(f"[0/4] Downloading {url} …")
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        path = y.prepare_filename(info)
    path = os.path.splitext(path)[0] + ".mkv" if not os.path.exists(path) else path
    return path, info.get("uploader") or info.get("channel"), info.get("webpage_url") or url


def filter_moments(a, src, candidates, want, length=None):
    """candidates: peak indices, strongest first. Returns up to `want` that pass the check."""
    if a.no_filter or want <= 0:
        return candidates[:want]
    import editor
    if editor._whisper(a.whisper_model) is None:
        return candidates[:want]
    kept = []
    for p in candidates:
        ok, why = editor.check_moment(src, p, a.whisper_model, a.min_words)
        if ok:
            kept.append(p)
            if len(kept) >= want:
                break
        else:
            print(f"   skipping {hms(p)}: {why}")
    return kept


def render_edited(a, src, start, length, out, peak_rel, score=None):
    if a.raw:
        render(src, start, length, out, a.mode)
        return "(raw)"
    import editor
    return editor.make_clip(src, start, length, out, mode=a.mode, peak_rel=peak_rel, streamer=a.streamer,
                            banner=a.banner, captions=not a.no_captions, whisper_model=a.whisper_model,
                            zoom=not a.no_zoom, smart=not a.fixed_length, ai=a.ai, score=score,
                            source_url=getattr(a, "source_url", None),
                            voice_hook=not getattr(a, "no_voice", False))


def hms(s):
    s = int(s)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


# ---------------------------------------------------------------- main
def main():
    safe_console()
    ap = argparse.ArgumentParser(description="Auto-clipper for Shorts / TikTok / Reels")
    ap.add_argument("video", help="recording (webm/mkv/mp4/ts) or a link (YouTube/Twitch VOD, needs yt-dlp)")
    ap.add_argument("--chat", help="chat .jsonl from chat_logger.py")
    ap.add_argument("--start", type=float, help="unix time the recording started (if not in the file name)")
    ap.add_argument("--chat-delay", type=float, default=6, help="how many seconds chat lags behind the stream (default 6)")
    ap.add_argument("--count", type=int, default=10, help="max number of clips (default 10)")
    ap.add_argument("--length", type=float, default=35, help="clip length in seconds (max 60 for Shorts, default 35)")
    ap.add_argument("--before", type=float, default=0.3,
                    help="share of the clip BEFORE the peak without smart cutting (default 0.3: peak early, "
                         "a late peak makes people swipe away)")
    ap.add_argument("--min-gap", type=int, default=90, help="min gap between clips in seconds (default 90)")
    ap.add_argument("--threshold", type=float, default=1.5, help="min score (lower = more clips, default 1.5)")
    ap.add_argument("--chat-weight", type=float, default=1.5, help="weight of chat vs audio (default 1.5)")
    ap.add_argument("--mode", choices=["blur", "crop", "horizontal"], default="blur",
                    help="blur = whole frame on a blurred background (default), crop = centre full screen, horizontal = 16:9")
    ap.add_argument("--out", default="clips", help="output folder (default clips)")
    ap.add_argument("--dry-run", action="store_true", help="only list the moments, do not render")
    add_edit_args(ap)
    a = ap.parse_args()
    apply_edit_args(a)

    if re.match(r"https?://", a.video):
        a.video, uploader, page = fetch(a.video)
        a.streamer = a.streamer or uploader
        a.source_url = a.source_url or page
    if not os.path.exists(a.video):
        sys.exit(f"Not found: {a.video}")
    length = min(a.length, 60)

    src = fix_webm(a.video)
    dur = duration(src)
    levels = audio_levels(src)
    n = max(len(levels), int(dur))
    if n < 10:
        sys.exit("Recording is too short (under 10 s).")
    if n < length:
        length = float(n)
        print(f"   recording is shorter than the clip – clip shortened to {n} s")
    levels += [levels[-1] if levels else -90.0] * (n - len(levels))
    score = audio_score(levels) if any(v > -89 for v in levels) else [0.0] * n

    if a.chat:
        start = a.start
        if start is None:
            m = re.search(r"(\d{10})", os.path.basename(a.video))
            if not m:
                sys.exit("Unknown recording start time – add --start <unix time> (shown on the recorder page).")
            start = float(m.group(1))
        print("[3/4] Analysing chat…")
        cs = chat_score(a.chat, start, n, a.chat_delay)
        score = [s + a.chat_weight * c for s, c in zip(score, cs)]
    else:
        print("[3/4] No chat – using audio only (--chat works much better).")

    peaks = pick_moments(score, a.count * 3, a.min_gap, a.threshold)
    if not peaks:
        sys.exit("No strong enough moments. Try a lower --threshold (e.g. 1.0).")
    if a.dry_run:
        peaks = peaks[:a.count]
    else:
        print("   checking candidates (streamer reaction, alerts)…")
        peaks = filter_moments(a, src, peaks, a.count)
        if not peaks:
            sys.exit("All candidates were rejected. Try --no-filter or a lower --min-words.")

    clips = []
    for p in peaks:
        st = max(0.0, min(p - length * a.before, dur - length))
        clips.append({"peak": p, "start": round(st, 2), "score": round(score[p], 2)})
    clips.sort(key=lambda c: c["start"])  # chronological

    print(f"\nFound {len(clips)} moments:")
    for i, c in enumerate(clips, 1):
        print(f"  #{i:02d}  {hms(c['start'])} – {hms(c['start'] + length)}   score {c['score']:.2f}")
    if a.dry_run:
        return

    os.makedirs(a.out, exist_ok=True)
    base = re.sub(r"\.fixed$", "", os.path.splitext(os.path.basename(src))[0])
    print(f"\n[4/4] Rendering to '{a.out}/' ({a.mode})…")
    for i, c in enumerate(clips, 1):
        name = f"{base}_{i:02d}_{hms(c['start']).replace(':', '-')}.mp4"
        c["file"] = name
        print(f"  [{i}/{len(clips)}] {name}")
        c["title"] = render_edited(a, src, c["start"], length, os.path.join(a.out, name),
                                   c["peak"] - c["start"], c["score"])
        if c["title"]:
            print(f"     title: {c['title']}")
    with open(os.path.join(a.out, f"{base}_clips.json"), "w", encoding="utf-8") as f:
        json.dump(clips, f, indent=2)
    print(f"\nDone! {len(clips)} clips in '{a.out}'. Watch them before uploading.")


if __name__ == "__main__":
    main()
