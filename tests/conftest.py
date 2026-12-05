import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not on PATH")


@pytest.fixture(autouse=True)
def default_profile(monkeypatch):
    """Every test starts from the generic profile, whatever CLIPPER_PROFILE says on this machine."""
    monkeypatch.delenv("CLIPPER_PROFILE", raising=False)
    import clip_profile
    clip_profile.load("default")
    yield
    clip_profile.load("default")
