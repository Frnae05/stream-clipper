"""Text -> your own cloned voice (F5-TTS, local, free).

  tts_env\\Scripts\\python voice.py "Text to speak" voice\\intro.wav
  tts_env\\Scripts\\python voice.py --file text.txt voice\\long_intro.wav

Reference: voice\\ref.wav + voice\\ref.txt (~10 s of you reading, and what you read).
"""
import argparse, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REF_WAV = os.path.join(HERE, "voice", "ref.wav")
REF_TXT = os.path.join(HERE, "voice", "ref.txt")


def _patch_torchaudio():
    # torchaudio 2.9+ needs torchcodec + ffmpeg DLLs; read WAV via soundfile instead.
    import soundfile as sf, torch, torchaudio

    def load(path, *a, **k):
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), sr

    torchaudio.load = load

    # GTX 16xx (Turing without tensor cores) outputs noise in fp16 -> fp32. Force with CLIPPER_TTS_FP32=1.
    name = torch.cuda.get_device_name() if torch.cuda.is_available() else ""
    if "GTX 16" in name or os.environ.get("CLIPPER_TTS_FP32") == "1":
        import f5_tts.infer.utils_infer as ui
        orig = ui.load_checkpoint
        ui.load_checkpoint = lambda model, ckpt_path, device, dtype=None, use_ema=True: \
            orig(model, ckpt_path, device, dtype=torch.float32, use_ema=use_ema)


# always: hashtags and emoji are not spoken
CLEANUP = [(r"#\w+", ""), (r"[^\w\s.,!?'\-:;]", "")]


def normalize(text):
    """Name pronunciations from the profile (pronunciations), then cleanup."""
    import re
    import clip_profile
    for pat, rep in list(clip_profile.P["pronunciations"].items()) + CLEANUP:
        text = re.sub(pat, rep, text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def _gpu_lock(timeout=300):
    """Only one process on the GPU at a time (3 recorders may ask for the voice at once)."""
    import time
    path = os.path.join(tempfile.gettempdir(), "clipper_tts.lock")
    t0 = time.time()
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode()); os.close(fd)
            return path
        except FileExistsError:
            if time.time() - os.path.getmtime(path) > 600:  # stale lock
                try: os.remove(path)
                except OSError: pass
            elif time.time() - t0 > timeout:
                return None
            time.sleep(2)


def speak(text, out, speed=1.0, seed=7):
    lock = _gpu_lock()
    try:
        return _speak(normalize(text), out, speed, seed)
    finally:
        if lock:
            try: os.remove(lock)
            except OSError: pass


def _speak(text, out, speed=1.0, seed=7):
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    _patch_torchaudio()
    from f5_tts.api import F5TTS
    tts = F5TTS()
    ref_text = open(REF_TXT, encoding="utf-8-sig").read().strip()
    tmp = os.path.join(tempfile.mkdtemp(), "raw.wav")
    tts.infer(ref_file=REF_WAV, ref_text=ref_text + " ", gen_text=text,
              file_wave=tmp, speed=speed, nfe_step=64, cfg_strength=1.5, seed=seed,
              remove_silence=False)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    # light cleanup + loudness for YouTube
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af",
                    # silence is trimmed only at the end (at the start it cut off the first word)
                    "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.1,areverse,"
                    "dynaudnorm=f=500:g=31:p=0.9:m=4,volume=5dB,alimiter=limit=0.9", "-ar", "48000", out], check=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("out")
    ap.add_argument("--file")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--profile", help="profile with name pronunciations (default $CLIPPER_PROFILE)")
    a = ap.parse_args()
    if a.profile:
        import clip_profile
        clip_profile.load(a.profile)
    text = open(a.file, encoding="utf-8-sig").read() if a.file else a.text
    if not text:
        sys.exit("No text.")
    print(speak(text.strip(), a.out, a.speed, a.seed))
