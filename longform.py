"""
Long YouTube video (16:9) from the best moments recorded by live.py.
Title, thumbnail text, description and hashtags come from the profile (--profile).

Takes the best-scored moments (from the .json next to live.py's clips), cuts them WIDER
from the raw recordings (default 50 s), horizontal with captions and the streamer's name,
joins them into one video and makes chapters for the description and a thumbnail.

Usage:
    python longform.py                                  # last 24 h, 12 moments
    python longform.py --hours 12 --count 15 --voice intro_long.m4a
    python longform.py --profile gta6
    python longform.py --title "Best Moments of the Week" --thumb-text "BEST OF THE WEEK"

Output: longform/<date>/video.mp4, description.txt (title, description with chapters), thumbnail.jpg
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

import clip_profile
import clipper
import editor

ROOT = os.path.dirname(os.path.abspath(__file__))


def find_font():
    """Debeli font za drawtext na Windowsu/Linuxu/macOS-u (ffmpeg treba putanju, ne ime)."""
    for p in ("C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Black.ttf",
              "/Library/Fonts/Arial Bold.ttf"):
        if os.path.exists(p):
            return p.replace(":", "\\:")
    return ""


FONT = find_font()


def dt_text(s):
    """Tekst za ffmpeg drawtext bez znakova koji lome filter (' : \\ %)."""
    return re.sub(r"['\\%]", "", s or "").replace(":", "\\:")
SEG = re.compile(r"^seg_(\d{14})\.ts$|^seg_(\d{10})\.webm$")


def seg_epoch(name):
    m = SEG.match(name)
    if not m:
        return None
    if m.group(2):
        return int(m.group(2))
    return int(time.mktime(time.strptime(m.group(1), "%Y%m%d%H%M%S")))


def segments(folder):
    out = []
    for f in os.listdir(folder):
        e = seg_epoch(f)
        if e is not None and os.path.getsize(os.path.join(folder, f)) > 0:
            out.append((e, os.path.join(folder, f)))
    return sorted(out)


def source_window(folder, peak_epoch, before, after, work):
    """Vrati (datoteka, start) za prozor oko vrhunca; spaja dva segmenta ako treba."""
    segs = segments(folder)
    for k, (e, p) in enumerate(segs):
        d = clipper.duration(p)
        if e <= peak_epoch < e + d:
            rel = peak_epoch - e
            if rel - before >= 0 and rel + after <= d:
                return p, rel - before
            parts = []
            if rel - before < 0 and k > 0:
                parts.append(segs[k - 1])
            parts.append((e, p))
            if rel + after > d and k + 1 < len(segs):
                parts.append(segs[k + 1])
            lst = os.path.join(work, f"cat_{peak_epoch}.txt")
            with open(lst, "w", encoding="utf-8") as f:
                for _, pp in parts:
                    f.write("file '" + os.path.abspath(pp).replace("\\", "/") + "'\n")
            out = os.path.join(work, f"cat_{peak_epoch}.mkv")
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                            "-i", lst, "-c", "copy", out], check=True)
            base = parts[0][0]
            return out, max(0.0, peak_epoch - base - before)
    return None, None


def hms(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def main():
    clipper.safe_console()
    ap = argparse.ArgumentParser(description="Long 16:9 video from the best live moments")
    ap.add_argument("--recordings", "--snimke", dest="snimke", default=os.path.join(ROOT, "snimke"),
                    help="folder with one subfolder per streamer (live.py --dir), default snimke/")
    ap.add_argument("--hours", type=float, default=24, help="moments from the last N hours (default 24)")
    ap.add_argument("--count", type=int, default=12, help="number of moments (default 12 ≈ 10 min)")
    ap.add_argument("--each", type=float, default=50, help="seconds per moment (default 50)")
    ap.add_argument("--max-per-streamer", type=int, default=5)
    ap.add_argument("--order", choices=["time", "countdown"], default="time",
                    help="time = chronological (the story of the night), countdown = #N … #1")
    clip_profile.add_arg(ap)
    ap.add_argument("--title", help="video title (default: profile longform_title)")
    ap.add_argument("--thumb-text", help="big thumbnail text (default: profile longform_thumbnail)")
    ap.add_argument("--voice", help="your recorded intro (mp3/m4a/wav)")
    ap.add_argument("--whisper-model", default="small")
    ap.add_argument("--out", default=os.path.join(ROOT, "longform"))
    a = ap.parse_args()
    P = clip_profile.load(a.profile)
    a.title = a.title or P["longform_title"]
    a.thumb_text = a.thumb_text or P["longform_thumbnail"]

    since = time.time() - a.hours * 3600
    items = []
    for jp in glob.glob(os.path.join(a.snimke, "*", "clips", "*.json")):
        try:
            with open(jp, encoding="utf-8-sig") as f:
                m = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(m, dict) or not m.get("peak_epoch") or m.get("spoiler"):
            continue
        if m["peak_epoch"] < since:
            continue
        m["_dir"] = os.path.dirname(os.path.dirname(jp))
        items.append(m)
    if not items:
        sys.exit("No moments with 'peak_epoch' in that period (they are recorded by live.py).")

    chosen, per = [], {}
    for m in sorted(items, key=lambda x: x.get("score") or 0, reverse=True):
        who = m.get("streamer") or "?"
        if per.get(who, 0) >= a.max_per_streamer:
            continue
        if any(c["_dir"] == m["_dir"] and abs(c["peak_epoch"] - m["peak_epoch"]) < a.each for c in chosen):
            continue
        chosen.append(m)
        per[who] = per.get(who, 0) + 1
        if len(chosen) >= a.count:
            break
    if a.order == "time":
        chosen.sort(key=lambda m: m["peak_epoch"])
    else:
        chosen.sort(key=lambda m: m.get("score") or 0)

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    out_dir = os.path.join(a.out, stamp)
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="longform_")
    print(f"Long video from {len(chosen)} moments → {out_dir}")

    parts, chapters, t = [], [], 0.0
    before, after = a.each * 0.65, a.each * 0.35
    if a.voice:
        # uvod: najbolji kadar, zamućen, naslov preko, tvoj glas
        best = max(chosen, key=lambda m: m.get("score") or 0)
        src, s0 = source_window(best["_dir"], best["peak_epoch"], 1, 1, work)
        frame = os.path.join(work, "intro.png")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{s0:.2f}", "-i", src,
                        "-frames:v", "1", "-vf", "scale=1920:1080", frame], check=True)
        vd = clipper.duration(a.voice) + 0.3
        title = dt_text(a.title)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", frame,
                        "-i", os.path.abspath(a.voice), "-filter_complex",
                        "[0:v]boxblur=20:2,eq=brightness=-0.3,fps=30,"
                        f"drawtext=fontfile='{FONT}':text='{title}':fontsize=84:fontcolor=white:borderw=8:"
                        "bordercolor=black:x=(w-text_w)/2:y=(h-text_h)/2[v];[1:a]apad=pad_dur=0.3[a]",
                        "-map", "[v]", "-map", "[a]", "-t", f"{vd:.2f}", *editor.video_codec(), "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", os.path.join(work, "000_intro.mp4")],
                       check=True)
        parts.append(os.path.join(work, "000_intro.mp4"))
        chapters.append((0, "Intro"))
        t += clipper.duration(parts[-1])

    for k, m in enumerate(chosen, 1):
        who = m.get("streamer") or "Streamer"
        src, s0 = source_window(m["_dir"], m["peak_epoch"], before, after, work)
        if not src:
            print(f"  ! no raw recording for {m['file']} – skipping")
            continue
        label = (m.get("hook") or "").strip('"')
        channel = os.path.basename(m["_dir"])
        # "Kai Cenat: Kai Cenat did…" → bez ponavljanja imena
        named = label.lower().startswith(who.lower().split()[0]) or label.lower().startswith(channel)
        banner = label if (label and named) else (f"{who}: {label}" if label else who)
        if a.order == "countdown":
            banner = f"#{len(chosen) - k + 1}  {banner}"
        out = os.path.join(work, f"{k:03d}.mp4")
        print(f"  [{k}/{len(chosen)}] {who} – {label}")
        editor.make_clip(src, s0, a.each, out, mode="horizontal", peak_rel=before, streamer=who,
                         banner=banner, captions=True, whisper_model=a.whisper_model, zoom=True,
                         smart=False, ai=False, score=m.get("score"),
                         source_url=f"https://twitch.tv/{channel}")
        if not os.path.exists(out):
            continue
        chapters.append((t, banner))
        parts.append(out)
        t += clipper.duration(out)

    if not parts:
        sys.exit("Nothing was cut.")
    # spajanje (ponovno kodiranje radi sigurnog spoja različitih izvora)
    n = len(parts)
    fc = "".join(f"[{i}:v]fps=30,scale=1920:1080,setsar=1[v{i}];[{i}:a]aresample=48000,"
                 f"aformat=channel_layouts=stereo[a{i}];" for i in range(n))
    fc += "".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for p in parts:
        cmd += ["-i", p]
    video = os.path.join(out_dir, "video.mp4")
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", *editor.video_codec(), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", video]
    print("Joining…")
    subprocess.run(cmd, check=True)

    # thumbnail: kadar najboljeg trenutka + veliki tekst
    best = max(chosen, key=lambda m: m.get("score") or 0)
    src, s0 = source_window(best["_dir"], best["peak_epoch"], 0.5, 1, work)
    names = " • ".join(dict.fromkeys(m.get("streamer") or "" for m in chosen))[:60].upper()
    thumb = os.path.join(out_dir, "thumbnail.jpg")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{s0:.2f}", "-i", src,
                    "-frames:v", "1", "-vf",
                    "scale=1280:720,eq=saturation=1.3:contrast=1.1,"
                    "drawbox=x=0:y=ih-230:w=iw:h=230:color=black@0.55:t=fill,"
                    f"drawtext=fontfile='{FONT}':text='{dt_text(a.thumb_text.upper())}':fontsize=96:"
                    "fontcolor=0xFFE600:borderw=8:bordercolor=black:x=(w-text_w)/2:y=h-215,"
                    f"drawtext=fontfile='{FONT}':text='{dt_text(names)}':fontsize=40:fontcolor=white:"
                    "borderw=4:bordercolor=black:x=(w-text_w)/2:y=h-90",
                    "-q:v", "2", thumb], check=True)

    streamers = list(dict.fromkeys(m.get("streamer") or "" for m in chosen))
    chans = {m.get("streamer") or "": os.path.basename(m["_dir"]) for m in chosen}
    links = "\n".join(f"{s} – https://twitch.tv/{chans[s]}" for s in streamers)
    chap = "\n".join(f"{hms(ts)} {txt}" for ts, txt in chapters)
    if not chapters or chapters[0][0] != 0:
        chap = "0:00 Start\n" + chap
    title = f"{a.title} ({', '.join(streamers[:3])})"[:100]
    desc = (f"{P['longform_description']}\n\n"
            f"⏱️ Chapters\n{chap}\n\n🎥 Streams (go follow them!):\n{links}\n\n"
            f"All credit to the streamers. {P['disclaimer']}".strip() + "\n"
            + " ".join(P["longform_hashtags"]))
    with open(os.path.join(out_dir, "description.txt"), "w", encoding="utf-8") as f:
        f.write(f"TITLE:\n{title}\n\nDESCRIPTION:\n{desc}\n")
    shutil.rmtree(work, ignore_errors=True)
    print(f"\nDone ({hms(clipper.duration(video))}):\n  {video}\n  {thumb}\n  {os.path.join(out_dir, 'description.txt')}")


if __name__ == "__main__":
    main()
