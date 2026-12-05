"""Content profiles: everything that is specific to one niche (a game, a podcast, sports…)
lives in a small JSON file in profiles/, so the clipper itself stays generic.

    python clipper.py vod.mp4 --profile gta6
    python clipper.py vod.mp4 --profile profiles/my_podcast.json

Pick the profile with --profile, or set the CLIPPER_PROFILE environment variable.
Only stdlib here: voice.py (separate TTS venv) imports this module too.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(HERE, "profiles")
ENV = "CLIPPER_PROFILE"

DEFAULTS = {
    "name": "Generic livestream clips",
    # what the clips are cut from / what the people in them are doing (goes into the AI prompt)
    "content": "livestreams",
    "subject": "",
    "language": "English",
    # packaging
    "title_suffix": "#shorts",
    "hashtags": ["#shorts"],
    "banner_fallback": "{streamer}",
    "credit": "🎥 Original stream: {url}\nAll credit to {streamer}.",
    "disclaimer": "",
    "title_examples": [
        "Streamer can't believe what chat just did 😭",
        "He was NOT ready for this 💀",
    ],
    # AI scoring: what makes a moment clickable in this niche
    "topic_guide": (
        "HIGH (8-10): a strong genuine reaction to something concrete (a surprise, a fail, a win, "
        "a funny line, drama, a big reveal). MEDIUM (4-7): normal talk or play with a decent moment. "
        "LOW (1-3): filler, reading chat, menus, nothing happening."),
    # when set, the AI flags clips that are not about this (e.g. "playing GTA VI") and they are skipped
    "on_topic": "",
    # TTS pronunciation fixes for the cloned voice: regex -> replacement
    "pronunciations": {},
    # compilations / long video
    "compilation_title": "TOP {n} MOMENTS",
    "longform_title": "Best Stream Moments",
    "longform_thumbnail": "BEST MOMENTS",
    "longform_description": "The best moments – all in one video.",
    "longform_hashtags": ["#highlights"],
}

P = dict(DEFAULTS)
_loaded = {"path": None}


def path_for(name):
    if not name:
        return None
    if os.path.isfile(name):  # a folder called e.g. "podcast" in the cwd is not a profile
        return name
    cand = os.path.join(PROFILE_DIR, name if name.endswith(".json") else name + ".json")
    if os.path.exists(cand):
        return cand
    raise FileNotFoundError(f"profile '{name}' not found (looked in {PROFILE_DIR})")


def load(name=None):
    """Loads a profile over the defaults. Unknown keys are an error (catches typos)."""
    name = name or os.environ.get(ENV) or "default"
    path = path_for(name)
    data = {}
    if path:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    bad = sorted(set(data) - set(DEFAULTS) - {"_comment"})
    if bad:
        raise ValueError(f"unknown key(s) in profile {path}: {', '.join(bad)}")
    P.clear()
    P.update(DEFAULTS)
    P.update({k: v for k, v in data.items() if k != "_comment"})
    _loaded["path"] = path
    os.environ[ENV] = os.path.abspath(path) if path else "default"  # child processes (TTS) use the same one
    return P


def hashtags(*extra):
    tags = list(P["hashtags"]) + [t for t in extra if t]
    seen, out = set(), []
    for t in tags:
        t = t if t.startswith("#") else "#" + t
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return " ".join(out)


def add_arg(ap):
    ap.add_argument("--profile", default=None,
                    help=f"content profile: name in profiles/ or a .json path (default: ${ENV} or 'default')")


try:  # a broken CLIPPER_PROFILE must not make "import profile" crash
    load()
except Exception:
    P.update(DEFAULTS)
