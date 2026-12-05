"""
LIVE clipper – radi montirane Shorts clipove DOK STREAM JOŠ TRAJE.

Najlakše (izravno snimanje, čeka da stream krene):
    python live.py kaicenat --dir D:\\gta\\kai --record --streamer "Kai Cenat"
    python live.py speed --dir D:\\gta\\speed --record --url https://www.youtube.com/@IShowSpeed/live

Ili preko recorder.html (snima Chrome tab): način "LIVE – segmenti u mapu", ista mapa,
pa   python live.py xqc --dir D:\\gta\\xqc --streamer xQc

Svakih ~10 min (kad se zatvori segment) dobiješ nove clipove u <dir>\\clips

live.py sam snima Twitch chat (ne treba posebno pokretati chat_logger.py).
Zaustavi s Ctrl+C (može i nakon streama – prvo pričeka da obradi zadnji segment).
"""
import argparse
import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime

import chat_logger
import clipper
import editor

SEG = re.compile(r"^seg_(\d{10})\.webm$|^seg_(\d{14})\.ts$")


def seg_epoch(m):
    if m.group(1):
        return int(m.group(1))
    return int(time.mktime(time.strptime(m.group(2), "%Y%m%d%H%M%S")))


def ready(path, sizes, newer_exists):
    """Segment je gotov kad se zatvori: nema .crswap, ima sadržaj, veličina se ne mijenja.
    .ts segment (izravno snimanje) je gotov tek kad postoji noviji ili kad 60 s ne raste
    (stream može na par sekundi zastati usred segmenta)."""
    if os.path.exists(path + ".crswap"):
        return False
    try:
        size = os.path.getsize(path)
    except OSError:
        return False
    prev = sizes.get(path)
    sizes[path] = size
    idle = time.time() - os.path.getmtime(path)
    if path.endswith(".ts") and not newer_exists and idle < 60:
        return False
    return size > 0 and prev == size and idle > 3


_procs = []


def keep_awake():
    """Dok live.py radi, Windows ne smije u sleep (inače snimanje stane). Kao video player – ništa se ne mijenja trajno."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        # niži prioritet (i za ffmpeg/streamlink koje pokrene): Chrome i ostatak PC-a ostaju glatki
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception:
        pass


def pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(int(pid), 0)
            return True
        except (OSError, ValueError):
            return False
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    except Exception:
        return False


def take_lock(d):
    """Samo jedan live.py po mapi (npr. ako se START skripta pokrene dvaput)."""
    lock = os.path.join(d, ".lock")
    try:
        with open(lock, encoding="utf-8") as f:
            old = f.read().strip()
        if old and old != str(os.getpid()) and pid_alive(old):
            return False
    except OSError:
        pass
    with open(lock, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    return True


def record_loop(url, quality, seg_len, out_dir, stop):
    """Snima stream izravno (streamlink → ffmpeg) u segmente seg_YYYYmmddHHMMSS.ts.
    Ako stream nije live, čeka i pokušava ponovno – može se pokrenuti prije početka streama."""
    import sys
    while not stop.is_set():
        sl = subprocess.Popen([sys.executable, "-m", "streamlink", "--twitch-disable-ads",
                               "--retry-streams", "30", "--retry-max", "0", "--loglevel", "error",
                               url, quality, "-O"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", "pipe:0",
                               "-map", "0:v:0?", "-map", "0:a:0?", "-c", "copy",
                               "-f", "segment", "-segment_time", str(seg_len), "-reset_timestamps", "1",
                               "-strftime", "1", "seg_%Y%m%d%H%M%S.ts"],
                              stdin=sl.stdout, cwd=out_dir,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sl.stdout.close()
        _procs[:] = [sl, ff]
        print(f"[rec] čekam/snimam {url} …")
        while ff.poll() is None and not stop.is_set():
            time.sleep(1)
        for p in (sl, ff):
            if p.poll() is None:
                p.terminate()
        if not stop.is_set():
            print("[rec] stream je stao – pokušavam ponovno za 30 s")
            stop.wait(30)


def concat(a, b, out):
    lst = out + ".txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in (a, b):
            f.write("file '" + os.path.abspath(p).replace("\\", "/").replace("'", "'\\''") + "'\n")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", out], check=True)
    os.remove(lst)
    return out


def main():
    clipper.safe_console()
    ap = argparse.ArgumentParser(description="LIVE auto-clipper")
    ap.add_argument("channel", help="Twitch kanal (npr. xqc) ili bilo koje ime ako snimaš s --url")
    ap.add_argument("--dir", required=True, help="mapa u koju recorder.html sprema segmente")
    ap.add_argument("--out", help="mapa za clipove (default <dir>/clips)")
    ap.add_argument("--per-segment", type=int, default=2, help="max clipova po segmentu (default 2)")
    ap.add_argument("--length", type=float, default=35)
    ap.add_argument("--before", type=float, default=0.3, help="udio clipa prije vrhunca bez pametnog rezanja")
    ap.add_argument("--min-gap", type=int, default=90)
    ap.add_argument("--threshold", type=float, default=2.0, help="min score (default 2.0; niže = više clipova)")
    ap.add_argument("--chat-delay", type=float, default=6)
    ap.add_argument("--chat-weight", type=float, default=1.5)
    ap.add_argument("--no-chat", action="store_true", help="ne snimaj chat")
    ap.add_argument("--delete-segments", action="store_true", help="briši stare segmente nakon obrade (štedi disk)")
    ap.add_argument("--mode", choices=["blur", "crop", "horizontal"], default="blur")
    ap.add_argument("--record", action="store_true",
                    help="snimaj stream izravno (bez recorder.html i bez reklama); čeka da stream krene")
    ap.add_argument("--url", help="izvor za --record ako nije Twitch, npr. https://www.youtube.com/@IShowSpeed/live "
                                  "ili https://kick.com/ddg (default twitch.tv/<channel>)")
    ap.add_argument("--quality", default="1080p60,1080p,720p60,720p,best", help="kvaliteta za --record")
    ap.add_argument("--segment", type=int, default=600, help="duljina segmenta u s za --record (default 600)")
    clipper.add_edit_args(ap)
    a = ap.parse_args()
    clipper.apply_edit_args(a)
    a.streamer = a.streamer or a.channel
    if a.url and "twitch.tv" not in a.url and not a.no_chat:
        print("[live] chat se snima samo za Twitch – za ovaj izvor koristim samo zvuk")
        a.no_chat = True

    os.makedirs(a.dir, exist_ok=True)
    if not take_lock(a.dir):
        print(f"[live] {a.channel} se već snima/obrađuje u drugom prozoru – ovaj se gasi.")
        return
    keep_awake()
    out_dir = a.out or os.path.join(a.dir, "clips")
    os.makedirs(out_dir, exist_ok=True)
    chat_path = os.path.join(a.dir, f"chat_{a.channel.lower()}.jsonl")
    state_path = os.path.join(a.dir, ".live_state.json")
    state = {"done": [], "peaks": []}
    if os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)

    if not a.no_chat:
        threading.Thread(target=chat_logger.run, args=(a.channel, chat_path, True), daemon=True).start()
    stop = threading.Event()
    if a.record:
        url = a.url or f"https://twitch.tv/{a.channel}"
        threading.Thread(target=record_loop, args=(url, a.quality, a.segment, a.dir, stop), daemon=True).start()
    if not a.no_captions:
        editor._whisper(a.whisper_model)  # učitaj odmah, ne usred prvog clipa

    print(f"[live] čekam segmente u {a.dir}  (Ctrl+C za kraj)")
    sizes, cache, prev = {}, {}, None
    length = min(a.length, 60)
    try:
        while True:
            segs = sorted((seg_epoch(m), os.path.join(a.dir, f))
                          for f in os.listdir(a.dir) if (m := SEG.match(f)))
            for k, (epoch, path) in enumerate(segs):
                name = os.path.basename(path)
                if name in state["done"]:
                    prev = None if name in state.setdefault("bad", []) else (epoch, path)
                    continue
                if not ready(path, sizes, newer_exists=k + 1 < len(segs)):
                    break  # obrađujemo redom
                print(f"\n[live] obrađujem {name} ({datetime.fromtimestamp(epoch):%H:%M:%S})")
                ok = True
                try:
                    process(a, epoch, path, prev, cache, state, chat_path, out_dir, length)
                except subprocess.CalledProcessError:
                    ok = False
                    print(f"   ! {name} je oštećen (ffmpeg ga ne može pročitati) – preskačem i nastavljam")
                except Exception as e:  # ništa ne smije ugasiti cijeli live
                    ok = False
                    print(f"   ! greška u {name}: {e} – preskačem i nastavljam")
                state["done"].append(name)
                if not ok:
                    state.setdefault("bad", []).append(name)
                with open(state_path, "w", encoding="utf-8") as f:
                    json.dump(state, f)
                # prošli segment više ne treba: makni njegovu privremenu .fixed.mkv kopiju (štedi disk)
                if prev:
                    cache.pop(prev[1], None)
                    junk = [os.path.splitext(prev[1])[0] + ".fixed.mkv"]
                    if a.delete_segments:
                        junk.append(prev[1])
                    for p in junk:
                        try:
                            os.remove(p)
                        except OSError:
                            pass
                if not ok:
                    cache.pop(path, None)
                    for p in (os.path.splitext(path)[0] + ".fixed.mkv",):
                        try:
                            os.remove(p)
                        except OSError:
                            pass
                prev = (epoch, path) if ok else None  # oštećen segment se ne koristi kao kontekst
            time.sleep(5)
    except KeyboardInterrupt:
        stop.set()
        for p in _procs:  # ne ostavljaj streamlink/ffmpeg da snimaju u pozadini
            if p.poll() is None:
                p.terminate()
        for p in os.listdir(a.dir):  # pospremi privremene kopije
            if p.endswith(".fixed.mkv") or p == "_window.mkv":
                try:
                    os.remove(os.path.join(a.dir, p))
                except OSError:
                    pass
        print(f"\n[live] kraj. Clipovi su u {out_dir}")


def segment_data(path, cache):
    if path not in cache:
        fixed = clipper.fix_webm(path)
        lv = clipper.audio_levels(fixed)
        d = clipper.duration(fixed)
        lv += [lv[-1] if lv else -90.0] * max(0, int(d) - len(lv))
        cache[path] = (fixed, lv)
    return cache[path]


def process(a, epoch, path, prev, cache, state, chat_path, out_dir, length):
    cur_fixed, cur_lv = segment_data(path, cache)
    prev_fixed, prev_lv, win_epoch = None, [], epoch
    if prev and os.path.exists(prev[1]):
        try:
            prev_fixed, prev_lv = segment_data(prev[1], cache)
            win_epoch = prev[0]
        except subprocess.CalledProcessError:
            pass  # prošli segment oštećen → radimo bez konteksta
    offset = len(prev_lv)
    levels = prev_lv + cur_lv
    n = len(levels)
    if len(cur_lv) < 5:
        print("   segment prekratak, preskačem")
        return

    # kontekst = prošli + ovaj segment, ali biramo samo vrhunce u OVOM segmentu
    score = clipper.audio_score(levels) if any(v > -89 for v in levels) else [0.0] * n
    if os.path.exists(chat_path):
        cs = clipper.chat_score(chat_path, win_epoch, n, a.chat_delay)
        score = [s + a.chat_weight * c for s, c in zip(score, cs)]

    def to_epoch(i):
        return win_epoch + i if i < offset else epoch + (i - offset)

    cands = []
    # vrhunac mora imati ~20 s reakcije nakon sebe (clip počinje blizu vrhunca) → ne uzimaj zadnjih 20 s
    tail = 20 if n - offset > 120 else 0
    for i in sorted(range(offset, n - tail), key=lambda i: score[i], reverse=True):
        if score[i] < a.threshold or len(cands) >= a.per_segment * 3:
            break
        e = to_epoch(i)
        if all(abs(e - p) >= a.min_gap for p in state["peaks"] + [to_epoch(c) for c in cands]):
            cands.append(i)
    # provjera reakcije/alerta radi se na trenutnom segmentu (vrhunci su uvijek u njemu)
    shifted = clipper.filter_moments(a, cur_fixed, [i - offset for i in cands], a.per_segment)
    chosen = [i + offset for i in shifted]
    if not chosen:
        print("   nema dovoljno jakih trenutaka u ovom segmentu")
        return

    for i in sorted(chosen):
        start = max(0.0, min(i - length * a.before, n - length))
        # pametno rezanje može ići do ~34 s prije vrhunca → blizu početka segmenta treba i prošli
        if prev_fixed and (start < offset or i - offset < 36):
            src, s = concat(prev_fixed, cur_fixed, os.path.join(a.dir, "_window.mkv")), start
        else:
            src, s = cur_fixed, max(0.0, start - offset)
        pe = to_epoch(i)
        fname = f"{a.channel.lower()}_{datetime.fromtimestamp(pe):%Y%m%d_%H-%M-%S}.mp4"
        print(f"   ✂ {fname}  (score {score[i]:.2f})")
        title = editor.make_clip(src, s, length, os.path.join(out_dir, fname), mode=a.mode,
                                 peak_rel=(i - start) if src != cur_fixed or start >= offset else i - offset,
                                 streamer=a.streamer, banner=a.banner,
                                 captions=not a.no_captions, whisper_model=a.whisper_model,
                                 zoom=not a.no_zoom, smart=not a.fixed_length, ai=a.ai,
                                 score=round(score[i], 2), extra={"peak_epoch": pe},
                                 source_url=a.source_url or a.url or f"https://twitch.tv/{a.channel.lower()}",
                                 voice_hook=not a.no_voice)
        if title:
            print(f"     naslov: {title}")
        state["peaks"].append(pe)
    try:
        os.remove(os.path.join(a.dir, "_window.mkv"))
    except OSError:
        pass


if __name__ == "__main__":
    main()
