"""
Compilation: "TOP 5 MOMENTS TODAY" from the best clips + YOUR voice as the intro.
The intro title comes from the profile (compilation_title) or --title.

This is what makes the channel yours (ranking, framing, your commentary) – it matters for
YouTube's "reused content" review when you apply for monetisation.

Usage:
    python compile.py recordings/xqc/clips recordings/kai/clips --top 5 --voice intro.m4a
    python compile.py clips --top 5 --title "TOP 5 REACTIONS" --out top5.mp4

--voice: record 5-10 s on your phone (e.g. "These are today's 5 craziest reactions,
number 1 is unbelievable") – it becomes the intro over a blurred frame with the title.
Clips are ranked by the score in the .json files written by clipper.py / live.py.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import tempfile

import clip_profile
import clipper
import editor


def dur(path):
    return clipper.duration(path)


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return bool(r.stdout.strip())


def ass_file(path, W, H, events):
    """events: (start, end, style, text). Stilovi: Num (veliki broj), Title (naslov uvoda), Name."""
    hdr = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Num,Arial Black,230,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,12,4,5,40,40,0,1",
        "Style: Name,Arial Black,64,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,14,0,5,40,40,0,1",
        "Style: Title,Arial Black,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,10,4,5,60,60,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for s, e, style, text in events:
        pre = "\\N\\N\\N\\N" if style == "Name" else ""  # name below the number
        hdr.append(f"Dialogue: 5,{editor._ts(s)},{editor._ts(e)},{style},,0,0,0,,{pre}{editor._esc(text)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(hdr) + "\n")


def main():
    clipper.safe_console()
    ap = argparse.ArgumentParser(description="Top-N compilation with your own voice intro")
    ap.add_argument("folders", nargs="+", help="clip folders (clips/ from clipper.py or live.py)")
    ap.add_argument("--top", type=int, default=5)
    clip_profile.add_arg(ap)
    ap.add_argument("--title", help="intro title ({n} = number of clips); default: profile compilation_title")
    ap.add_argument("--voice", help="your recorded intro (mp3/m4a/wav) – recommended")
    ap.add_argument("--include-spoilers", action="store_true", help="include clips marked SPOILER")
    ap.add_argument("--out", default="compilation.mp4")
    ap.add_argument("--max-each", type=float, default=12,
                    help="max seconds per clip, around the peak (default 12 → Top 5 ≈ 1 min)")
    ap.add_argument("--max-per-streamer", type=int, default=2, help="max clips from the same streamer (default 2)")
    a = ap.parse_args()
    a.title = a.title or clip_profile.load(a.profile)["compilation_title"]

    items = []
    for folder in a.folders:
        for jp in glob.glob(os.path.join(folder, "*.json")):
            try:
                with open(jp, encoding="utf-8-sig") as f:
                    m = json.load(f)
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(m, dict) or "file" not in m:
                continue
            path = os.path.join(folder, m["file"])
            if not os.path.exists(path) or (m.get("spoiler") and not a.include_spoilers):
                continue
            items.append((m.get("score") or 0, path, m))
    if not items:
        sys.exit("No clips with .json data in those folders (make them with clipper.py or live.py).")
    best, per = [], {}
    for it in sorted(items, key=lambda x: x[0], reverse=True):  # at most --max-per-streamer per streamer
        who = it[2].get("streamer") or "?"
        if per.get(who, 0) < a.max_per_streamer:
            best.append(it)
            per[who] = per.get(who, 0) + 1
        if len(best) >= a.top:
            break
    best.reverse()  # #N … #1 – the best one last keeps viewers to the end
    n = len(best)
    print(f"Compilation of {n} clips:")
    for k, (sc, p, m) in enumerate(best):
        print(f"  #{n - k}  {os.path.basename(p)}  (score {sc})")

    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    work = tempfile.mkdtemp(prefix="compile_")
    inputs, events, t = [], [], 0.0
    W, H = 1080, 1920

    if a.voice:
        if not os.path.exists(a.voice):
            sys.exit(f"Not found: {a.voice}")
        frame = os.path.join(work, "bg.png")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "1", "-i", best[-1][1],
                        "-frames:v", "1", frame], check=True)
        vd = dur(a.voice) + 0.3
        ass_file(os.path.join(work, "intro.ass"), W, H,
                 [(0, vd, "Title", a.title.format(n=n))])
        intro = os.path.join(work, "intro.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", frame,
                        "-i", os.path.abspath(a.voice), "-filter_complex",
                        f"[0:v]scale={W}:{H},boxblur=20:2,eq=brightness=-0.25,fps=30,subtitles=intro.ass[v];"
                        f"[1:a]apad=pad_dur=0.3[a]",
                        "-map", "[v]", "-map", "[a]", "-t", f"{vd:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "intro.mp4"],
                       check=True, cwd=work)
        inputs.append(intro)
        t += dur(intro)
    else:
        print("  (no --voice: no intro – your own voice is what YouTube values most for monetisation)")

    trims = {}  # input index → (start, duration)
    for k, (sc, p, m) in enumerate(best):
        d = dur(p)
        if d > a.max_each:  # peak early (~35 %), the rest is reaction – a late peak = people swipe away
            pk = m.get("peak") or d * 0.4
            s0 = min(max(0.0, pk - a.max_each * 0.35), d - a.max_each)
            trims[len(inputs)] = (s0, a.max_each)
            d = a.max_each
        events.append((t, t + 1.8, "Num", f"#{n - k}"))
        if m.get("streamer"):
            events.append((t + 0.15, t + 1.8, "Name", m["streamer"].upper()))
        inputs.append(p)
        t += d
    ass_file(os.path.join(work, "nums.ass"), W, H, events)

    def trim(i, kind):
        if i not in trims:
            return ""
        s0, ln = trims[i]
        return (f"trim=start={s0:.2f}:duration={ln:.2f},setpts=PTS-STARTPTS," if kind == "v" else
                f"atrim=start={s0:.2f}:duration={ln:.2f},asetpts=PTS-STARTPTS,")

    def audio(i):
        if has_audio(inputs[i]):
            return f"[{i}:a]{trim(i, 'a')}aresample=48000,aformat=channel_layouts=stereo[a{i}];"
        d = trims[i][1] if i in trims else dur(inputs[i])  # clip without audio → silence of the same length
        return f"aevalsrc=0:d={d:.2f}:s=48000,aformat=channel_layouts=stereo[a{i}];"

    # a horizontal clip is not stretched: scale it into the frame and pad with black bars
    fc = "".join(f"[{i}:v]{trim(i, 'v')}fps=30,scale={W}:{H}:force_original_aspect_ratio=decrease,"
                 f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}];" + audio(i)
                 for i in range(len(inputs)))
    fc += "".join(f"[v{i}][a{i}]" for i in range(len(inputs)))
    fc += f"concat=n={len(inputs)}:v=1:a=1[cv][ca];[cv]subtitles=nums.ass[v]"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for p in inputs:
        cmd += ["-i", os.path.abspath(p)]
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[ca]", *editor.video_codec(),
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    print("Rendering…")
    subprocess.run(cmd, check=True, cwd=work)
    total = dur(out)
    print(f"\nDone: {out}  ({total:.0f} s)")
    if total > 180:
        print("  ! Longer than 3 min – for Shorts lower --top (or post it as a regular video).")


if __name__ == "__main__":
    main()
