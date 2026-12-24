"""
Editor: turns a raw cut into an edited Short.

What it adds (real editing, not "tricks"):
  * word-by-word captions (Whisper), current word highlighted
  * hook banner at the top
  * punch-in zoom at the peak
  * progress bar at the bottom
  * credit to the creator (twitch.tv/name)
  * suggested title + description (.txt next to the clip)

Captions need: pip install faster-whisper  (everything else works without it)
"""
import json
import os
import re
import shutil
import subprocess
import tempfile

import clip_profile as profile

_model = None
_model_name = None


def _whisper(name):
    global _model, _model_name
    if _model is None or _model_name != name:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            return None
        print(f"   loading Whisper model '{name}' (first run downloads ~0.5 GB)…")
        try:
            _model = WhisperModel(name, device="cpu", compute_type="int8")
        except Exception as e:  # offline, blocked download, disk full, damaged cache
            _model = None  # not remembered: the next clip tries again
            print(f"   ! Whisper model '{name}' could not be loaded, continuing without it "
                  f"(no captions, no reaction filter): {e}")
            return None
        _model_name = name
    return _model


def transcribe(src, start, length, model_name):
    model = _whisper(model_name)
    if model is None:
        return []
    import numpy as np  # comes with faster-whisper
    # ffmpeg decodes it itself (avoids PyAV version issues)
    raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.2f}",
                          "-i", src, "-t", f"{length:.2f}", "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    if audio.size == 0:
        return []
    segs, _ = model.transcribe(audio, word_timestamps=True, vad_filter=True)
    words = []
    for s in segs:
        for w in s.words or []:
            t = w.word.strip()
            if t:
                words.append((max(0.0, w.start), max(w.start + 0.05, w.end), t))
    return words


ALERT = re.compile(
    r"thank(s| you)\b.{0,30}\b(subs?\b|subscri|gift|bits|dono|donat|prime|tier|resub|follow)|"
    r"\bsubscri|\bgift(ed|ing)?\s+(sub|\d)|\bdonat|\b\d+\s*bits\b|\bprime\b|\bresub|\btier\s*(1|2|3|one|two|three)",
    re.I,
)


def black_seconds(src, start, length):
    """How many seconds the picture is (almost) black – scene changes, BRB screens, loading."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{start:.2f}", "-i", src,
                        "-t", f"{length:.2f}", "-an", "-vf", "fps=5,blackdetect=d=0.4:pic_th=0.85:pix_th=0.10",
                        "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    return sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", r.stderr))


def check_moment(src, peak, model_name, min_words=4):
    """Quick check of a candidate before cutting. Returns (ok, reason).
    Rejects: thank-yous for subs/donations (a loud alert ≠ an interesting moment)
             and peaks without a streamer reaction (only game noise/music)."""
    black = black_seconds(src, max(0.0, peak - 6), 14)
    if black >= 5:
        return False, f"black screen {black:.0f}/14 s (scene change / BRB / loading)"
    words = transcribe(src, max(0.0, peak - 6), 14, model_name)
    if _model is None:  # no Whisper → can't check, let it through
        return True, ""
    text = " ".join(w[2] for w in words)
    if ALERT.search(text):
        return False, f'thank-you/alert: "{text[:60]}"'
    # "thank you" right at the peak = almost always a reaction to a donation/sub alert
    at_peak = " ".join(w[2] for w in words if 4 <= w[0] <= 11).lower()
    if "thank" in at_peak:
        return False, f'thank-you at the peak: "{at_peak[:50]}"'
    if len(words) < min_words:
        return False, f"streamer does not react ({len(words)} words around the peak)"
    return True, ""


# ---------------------------------------------------------------- ASS subtitles
def _ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t // 60 % 60):02d}:{t % 60:05.2f}"


def _esc(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass(path, words, W, H, length, banner, credit, video_bottom):
    cap_y = video_bottom - 230 if H > W else 120  # right below the gameplay (vertical) / bottom (horizontal)
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,Arial Black,{int(W * 0.085)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,2,40,40,{max(40, cap_y)},1",
        f"Style: Banner,Arial Black,{int(W * 0.06)},&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,18,0,8,60,60,{int(H * 0.11) if H > W else 40},1",
        f"Style: Credit,Arial,{int(W * 0.032)},&H00DDDDDD,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3,0,2,40,40,{60 if H > W else 30},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if banner:
        lines.append(f"Dialogue: 1,{_ts(0)},{_ts(length)},Banner,,0,0,0,,{_esc(banner.upper())}")
    if credit:
        lines.append(f"Dialogue: 1,{_ts(0)},{_ts(length)},Credit,,0,0,0,,{_esc(credit)}")
    # groups of 3 words, the active word yellow + slightly bigger
    for g in range(0, len(words), 3):
        grp = words[g:g + 3]
        for k, (ws, we, _) in enumerate(grp):
            end = grp[k + 1][0] if k + 1 < len(grp) else we + 0.15
            nxt = g + k + 1  # never past the next word → never two caption lines at once
            if nxt < len(words):
                end = min(end, words[nxt][0])
            end = min(end, ws + 1.0)  # Whisper sometimes "stretches" a word over music/silence
            end = max(end, ws + 0.05)
            parts = []
            for j, (_, _, txt) in enumerate(grp):
                t = _esc(txt.upper())
                parts.append("{\\c&H0000FFFF&\\fscx110\\fscy110}" + t + "{\\r}" if j == k else t)
            lines.append(f"Dialogue: 2,{_ts(ws)},{_ts(min(end, length))},Cap,,0,0,0,,{' '.join(parts)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- video filters
def base_filter(mode):
    """Returns (filter, W, H, y of the bottom of the gameplay strip)."""
    # fps=30 on input: a tab recording has a variable frame rate (VFR) and zoompan counts frames
    # → without this, video and audio would drift apart
    if mode == "blur":
        vf = ("[0:v]fps=30,split=2[a][b];"
              "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "boxblur=25:2,eq=brightness=-0.08[bg];"
              "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")
        return vf, 1080, 1920, (1920 - 608) // 2  # 16:9 at 1080 wide = 608 high
    if mode == "crop":
        return "[0:v]fps=30,scale=-2:1920,crop=1080:1920,setsar=1", 1080, 1920, 420
    return "[0:v]fps=30,scale=-2:1080,crop=1920:1080,setsar=1", 1920, 1080, 0


def quote_near(words, peak_rel, n=8, max_len=45):
    if not words:
        return ""
    near = sorted(sorted(words, key=lambda w: abs(w[0] - peak_rel))[:n])
    quote = " ".join(w[2] for w in near).strip(" ,.")
    if len(quote) > max_len:
        quote = quote[:max_len].rsplit(" ", 1)[0] + "…"
    return quote


def hook_quote(words, peak_rel, max_words=7, max_len=40):
    """Best streamer sentence near the peak for the hook: prefers exclamations (!) and short sentences.
    Merges repeated sentences ("COME ON! COME ON!")."""
    sents, cur = [], []
    for w in words:
        cur.append(w)
        if w[2].endswith((".", "!", "?")):
            sents.append(cur)
            cur = []
    if cur:
        sents.append(cur)
    best, best_score = None, -1e9
    for i, s in enumerate(sents):
        t0 = s[0][0]
        if not (peak_rel - 1 <= t0 <= peak_rel + 8):
            continue
        text = " ".join(w[2] for w in s)
        j = i + 1  # merge repeats
        while j < len(sents) and " ".join(w[2] for w in sents[j]).lower() == text.lower() and len(text) < max_len:
            text += " " + " ".join(w[2] for w in sents[j])
            j += 1
        n = len(text.split())
        score = ((3 if "!" in text else 0)
                 + (1 if 3 <= n <= max_words else -abs(n - max_words) * 0.5 if n > max_words else 0)
                 + (1 if t0 >= peak_rel else 0)  # the reaction comes after the peak
                 - abs(t0 - peak_rel) * 0.15)
        if score > best_score:
            best, best_score = text, score
    if not best:
        return quote_near(words, peak_rel, n=5, max_len=max_len)
    best = best.strip(" ,")
    if len(best) > max_len:
        best = best[:max_len].rsplit(" ", 1)[0] + "…"
    return best


PROFANITY = re.compile(r"\b(f+u+c+k\w*|sh+i+t+\w*|bitch\w*|n+i+g+g+\w*|motherf\w*|dick|pussy|cunt|ass(hole)?)\b", re.I)


def clean(text):
    """Titles/hooks without swearing (YouTube limits ads for profanity in the title and first seconds).
    The first letter stays, the rest become asterisks: 'shit' → 's***'."""
    return PROFANITY.sub(lambda m: m.group(0)[0] + "*" * (len(m.group(0)) - 1), text or "")


def description(streamer, source_url):
    """Upload description from the profile: credit + (disclaimer) + hashtags (+ #streamername)."""
    P = profile.P
    name = streamer or "the creator"
    tag = re.sub(r"\W", "", (streamer or "").lower())
    parts = [P["credit"].format(url=source_url or "", streamer=name).strip()]
    if P["disclaimer"]:
        parts.append(P["disclaimer"])
    return "\n".join(parts) + "\n\n" + profile.hashtags("#" + tag if tag else "")


def suggest_meta(words, peak_rel, streamer, source_url):
    """Title without AI: the best quote around the peak."""
    quote = clean(hook_quote(words, peak_rel, max_words=8, max_len=45))
    name = streamer or "Streamer"
    suffix = (" " + profile.P["title_suffix"]) if profile.P["title_suffix"] else ""
    title = f'{name}: "{quote.upper()}" 💀{suffix}' if quote else f"{name} moment 💀{suffix}"
    return title, description(streamer, source_url)


# ---------------------------------------------------------------- smart cut
LEAD_MAX = 12.0    # at most this many s before the peak
LEAD_AFTER = 22.0  # up to this many s of reaction after the peak


def smart_window(words, peak, min_len=30.0, max_len=40.0):
    """words: (start, end, text) in absolute seconds. Returns the clip's (start, end):
    starts at the beginning of the sentence/conversation before the peak, ends when the reaction dies down (payoff)."""
    if len(words) < 3:
        return None
    # end: first pause ≥1.2 s in speech after the peak (+2 s), with a little "air"
    end = None
    after = [w for w in words if w[1] >= peak + 2]
    for a, b in zip(after, after[1:] + [None]):
        end = a[1]
        if b is None or b[0] - a[1] >= 1.2:
            break
    end = peak + 4 if end is None else end
    end = min(max(end + 0.8, peak + 3), peak + LEAD_AFTER)
    # start: go back until a pause ≥2 s (a whole thought), but at most LEAD_MAX s before the peak.
    # Analytics: with the peak at second 20-26, ~70 % of viewers swiped away – the peak must come early.
    before = [w for w in words if w[0] < peak]
    start = peak - 6
    if before:
        i = len(before) - 1
        start = before[i][0]
        while i > 0 and before[i][0] - before[i - 1][1] < 2.0 and before[i - 1][0] >= peak - LEAD_MAX:
            i -= 1
            start = before[i][0]
    start = max(start - 0.4, peak - LEAD_MAX)
    if end - start < min_len:  # first extend the reaction after the peak, only then start earlier
        end = min(start + min_len, peak + LEAD_AFTER + 4)
    if end - start < min_len:
        start = end - min_len
    if end - start > max_len:
        start = end - max_len
    return max(0.0, start), end


# ---------------------------------------------------------------- AI hook / title (optional)
_ai = {"client": None, "off": False, "spent": 0.0, "budget": None, "calls": 0}
AI_MODEL = "claude-opus-5-5"
AI_PRICE = (4.0, 20.0)  # $ per million tokens (input, output) for claude-opus-5-5


def set_ai_budget(dollars):
    """At most this many $ of AI cost per program run; after that hooks are made without AI."""
    _ai["budget"] = dollars
def ai_schema():
    props = {"hook": {"type": "string"}, "title": {"type": "string"}, "spoiler": {"type": "boolean"},
             "boring": {"type": "boolean"}, "topic": {"type": "integer"}}
    if profile.P["on_topic"]:
        props["off_topic"] = {"type": "boolean"}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def ai_system():
    """System prompt built from the profile (niche, title examples, what is clickable)."""
    P = profile.P
    who = f"{P['content']} {P['subject']}".strip()
    suffix = f", ends with {P['title_suffix']}" if P["title_suffix"] else ""
    examples = " or ".join(f"'{e}'" for e in P["title_examples"][:3])
    s = (
        f"You write packaging for YouTube Shorts / TikTok clips cut from {who}. "
        "You get the speaker's name and a transcript of what they say in the clip; the line marked >>> is "
        "the peak moment. The clip was picked because the audio and/or chat spiked there, so something likely happens "
        "on screen even if the words alone look ordinary (callouts, short reactions); you cannot see the video, so "
        "write hooks around the reaction and what the words suggest, without inventing specific events. "
        "Return JSON with:\n"
        f"- hook: on-screen text shown for the whole clip, max 6 words, makes people keep watching, "
        f"written in {P['language']}, describes what actually happens (never promise something the clip does not "
        "show), no emojis, no hashtags, never imply the clip is official content of a brand or company.\n"
        f"- title: upload title in {P['language']}, max 70 characters, includes the speaker's name{suffix}, "
        "may use one emoji. Best titles name the concrete thing the person reacts to plus the reaction, in casual "
        f"slang, e.g. {examples}. Prefer something specific over a vague 'this moment'.\n"
        f"- topic: 1-10, how clickable the subject is for this audience. {P['topic_guide']}\n"
        "- spoiler: true if the transcript reveals story plot, a major outcome, a character's fate or an ending.\n"
        "- boring: true ONLY if the clip is mostly a thank-you for subs/donations/bits, an ad or sponsor read, "
        "the person being away (BRB), or reading out settings/menus. Ordinary talk is NOT boring."
    )
    if P["on_topic"]:
        s += (f"\n- off_topic: true if the transcript clearly shows the person is NOT {P['on_topic']} "
              "right now (e.g. a different activity altogether).")
    return s


def ai_meta(streamer, words, peak_rel):
    """Claude writes the hook + title and flags spoiler/boring. Returns a dict or None (no key / error)."""
    if _ai["off"] or not words:
        return None
    if _ai["budget"] is not None and _ai["spent"] >= _ai["budget"]:
        print(f"   (AI budget ${_ai['budget']:.3f} used up – hooks continue without AI; raise it with --ai-budget)")
        _ai["off"] = True
        return None
    try:
        import anthropic
    except ImportError:
        print("   (AI off: run 'pip install anthropic' and set ANTHROPIC_API_KEY)")
        _ai["off"] = True
        return None
    if _ai["client"] is None:
        _ai["client"] = anthropic.Anthropic()
    lines, cur, marked = [], [], False
    for s, _, t in words:
        if not marked and s >= peak_rel:
            if cur:
                lines.append(" ".join(cur))
                cur = []
            cur.append(">>> " + t)
            marked = True
        else:
            cur.append(t)
    lines.append(" ".join(cur))
    try:
        r = _ai["client"].beta.messages.create(
            model=AI_MODEL,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": ai_schema()}},
            system=ai_system(),
            messages=[{"role": "user", "content": f"Streamer: {streamer}\nTranscript:\n" + "\n".join(lines)}],
        )
    except anthropic.AuthenticationError:
        print("   (AI off: no ANTHROPIC_API_KEY – using a quote from the clip)")
        _ai["off"] = True
        return None
    except anthropic.APIError as e:
        msg = str(getattr(e, "message", e))
        if "credit" in msg.lower() or "billing" in msg.lower():
            print("   (AI off: no credits left on the Anthropic account – hooks continue without AI)")
            _ai["off"] = True
        else:
            print(f"   (AI error, skipping AI for this clip: {msg[:120]})")
        return None
    except Exception as e:  # e.g. no credentials at all
        print(f"   (AI off: {e})")
        _ai["off"] = True
        return None
    u = r.usage
    cost = (u.input_tokens * AI_PRICE[0] + u.output_tokens * AI_PRICE[1]) / 1e6
    _ai["spent"] += cost
    _ai["calls"] += 1
    print(f"   AI: ${cost:.4f} (this run: ${_ai['spent']:.3f}, {_ai['calls']} calls)")
    if r.stop_reason != "end_turn":
        return None
    text = next((b.text for b in r.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    data["hook"] = data["hook"].strip()[:60]
    data["title"] = data["title"].strip()[:100]
    return data


_enc = []


def video_codec():
    """NVIDIA GPU (NVENC) if it works – takes load off the CPU when recording several streamers; otherwise x264."""
    if not _enc:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                            "color=s=256x256:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"],
                           capture_output=True)
        _enc[:] = (["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21", "-b:v", "0"]
                   if r.returncode == 0 else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"])
    return list(_enc)


HERE = os.path.dirname(os.path.abspath(__file__))
TTS_PY = (os.path.join(HERE, "tts_env", "Scripts", "python.exe") if os.name == "nt"
          else os.path.join(HERE, "tts_env", "bin", "python"))


def voice_line(text, out):
    """Your cloned voice speaks the text (voice.py in tts_env). Returns the path or None."""
    if not (text and os.path.exists(TTS_PY) and os.path.exists(os.path.join(HERE, "voice", "ref.wav"))):
        return None
    env = dict(os.environ, PYTHONIOENCODING="utf-8", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
    try:
        subprocess.run([TTS_PY, os.path.join(HERE, "voice.py"), text, out], cwd=HERE, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=400)
    except Exception:
        return None
    return out if os.path.exists(out) and os.path.getsize(out) > 1000 else None


def make_clip(src, start, length, out_path, mode="blur", peak_rel=None, streamer=None,
              banner=None, captions=True, whisper_model="small", zoom=True, progress=True,
              smart=True, ai=False, score=None, source_url=None, credit=None, extra=None,
              voice_hook=False):
    """Returns the title, or None if the AI rated the clip as boring (then it is not rendered)."""
    out_dir, out_name = os.path.split(os.path.abspath(out_path))
    stem = os.path.splitext(out_name)[0]
    vf, W, H, bottom = base_filter(mode)
    peak_rel = length * 0.7 if peak_rel is None else peak_rel
    source_url = source_url or (f"https://twitch.tv/{streamer.lower().replace(' ', '')}" if streamer else "")

    words = []
    if captions:
        peak_abs = start + peak_rel
        if smart:  # one transcription of a wider window → both cutting and captions
            w0 = max(0.0, peak_abs - LEAD_MAX - 2)
            wide = [(s + w0, e + w0, t) for s, e, t in transcribe(src, w0, LEAD_MAX + LEAD_AFTER + 8, whisper_model)]
            win = smart_window(wide, peak_abs)
            if win:
                start, end = win
                length = end - start
                peak_rel = peak_abs - start
            words = [(s - start, e - start, t) for s, e, t in wide if s >= start - 0.05 and s < start + length]
        else:
            words = transcribe(src, start, length, whisper_model)
        if not words:
            print("   (no captions – no speech, or Whisper is not available)")

    black = black_seconds(src, start, length)
    if black > 0.35 * length:
        print(f"   black screen {black:.0f}/{length:.0f} s in the clip (scene change/BRB) – skipping")
        return None

    meta = ai_meta(streamer or "Streamer", words, peak_rel) if ai else None
    if meta and meta.get("boring"):
        print("   AI: boring moment (thank-you/ad/nothing happens) – skipping")
        return None
    if meta and meta.get("off_topic"):
        print(f"   AI: off topic (not {profile.P['on_topic']}) – skipping")
        return None
    if meta and meta.get("spoiler"):
        stem = "SPOILER_" + stem
        out_name = stem + ".mp4"
        print("   AI: SPOILER – file marked, do not post without a warning")

    chain = vf
    if zoom:  # punch-in 1.15x from ~0.3 s before the peak, for 3 s
        P = peak_rel
        z = f"1+0.15*clip((it-{P - 0.3:.2f})/0.25,0,1)*clip(({P + 3:.2f}-it)/0.3,0,1)"
        chain += f",zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={W}x{H}:fps=30"
    if progress:  # progress bar: a red strip slides in from the left (newer ffmpeg rejects drawbox with w=iw*t/L because w=0 at t=0)
        chain += (f"[pre];color=c=0xFF2D55:s={W}x16:r=30[pb];"
                  f"[pre][pb]overlay=x='-w+w*t/{length:.2f}':y=main_h-16:shortest=1")

    # the .ass goes into a short temp folder: the subtitles filter dislikes "C:" in paths, and deep folders
    # can exceed the Windows 260-character limit
    tmp = tempfile.mkdtemp(prefix="clip_")
    ass = "subs.ass"
    if credit is None and source_url:
        credit = re.sub(r"^https?://(www\.)?", "", source_url).rstrip("/").removesuffix("/live")
    # hook banner on top: --banner > AI hook > streamer quote > banner_fallback from the profile
    if banner is None:
        if meta:
            banner = meta["hook"]
        else:
            q = clean(hook_quote(words, peak_rel))
            fb =profile.P["banner_fallback"].format(streamer=streamer).strip(" ·") if streamer else None
            banner = f'"{q}"' if q else fb
    build_ass(os.path.join(tmp, ass), words, W, H, length, banner, credit, bottom)
    chain += f",subtitles={ass}[v]"

    # voice hook (your voice) in the first seconds; the stream is ducked to 30 % meanwhile.
    # Only the AI hook – a streamer quote is never read in your voice.
    hook_in, amap, voiced = [], ["-map", "0:a?"], False
    if voice_hook and meta and meta.get("hook"):
        print("   voice hook…")
        hv = voice_line(meta["hook"], os.path.join(tmp, "hook.wav"))
        if hv:
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                      "-of", "csv=p=0", hv], capture_output=True, text=True).stdout or 0)
            if 0.3 < d < 6:
                hook_in = ["-i", hv]
                chain += (f";[0:a]volume='if(lt(t,{d + 0.35:.2f}),0.3,1)':eval=frame[a0]"
                          f";[1:a]adelay=150|150,volume=1.1[h]"
                          f";[a0][h]amix=inputs=2:duration=first:normalize=0[a]")
                amap, voiced = ["-map", "[a]"], True

    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                            "-ss", f"{start:.2f}", "-i", os.path.abspath(src), *hook_in, "-t", f"{length:.2f}",
                            "-filter_complex", chain, "-map", "[v]", *amap,
                            *video_codec(), "-pix_fmt", "yuv420p",
                            "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                            os.path.join(out_dir, out_name)],
                           cwd=tmp, capture_output=True, text=True, errors="replace")  # cwd → subtitles only sees "subs.ass"
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg failed to render {out_name}:\n{r.stderr.strip()[-1500:]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    title, desc = suggest_meta(words, peak_rel, streamer, source_url)
    if meta:
        title = meta["title"]
    with open(os.path.join(out_dir, stem + ".txt"), "w", encoding="utf-8") as f:
        f.write(f"TITLE:\n{title}\n\nDESCRIPTION:\n{desc}\n")
    with open(os.path.join(out_dir, stem + ".json"), "w", encoding="utf-8") as f:
        json.dump({"file": out_name, "title": title, "hook": banner, "description": desc,
                   "score": score, "streamer": streamer, "spoiler": bool(meta and meta.get("spoiler")),
                   "length": round(length, 1), "peak": round(peak_rel, 1),
                   "ai_voice": voiced, "topic": (meta or {}).get("topic"), **(extra or {})},
                  f, ensure_ascii=False, indent=2)
    return title
