"""End to end on a synthetic 'stream': quiet noise with two loud moments at known times.
Runs the real CLI (clipper.py → compile.py) with ffmpeg; no Whisper / AI needed."""
import glob
import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT, needs_ffmpeg

PEAKS = (40, 95)


def probe(path, entries):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entries, "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.fixture(scope="module")
def stream(tmp_path_factory):
    d = tmp_path_factory.mktemp("e2e")
    path = str(d / "stream_1795000000.mkv")
    loud = "+".join(f"between(t,{p},{p + 3})" for p in PEAKS)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=150",
                    "-f", "lavfi", "-i",
                    f"aevalsrc='0.02*(random(0)-0.5)+if({loud},0.7*sin(2*PI*440*t),0)':s=48000:d=150",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "35", "-c:a", "aac", "-shortest", path],
                   check=True)
    return d, path


def run_cli(*args, cwd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("CLIPPER_PROFILE", None)
    r = subprocess.run([sys.executable, os.path.join(ROOT, args[0]), *args[1:]], cwd=cwd, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return r.stdout


@needs_ffmpeg
def test_dry_run_finds_the_loud_moments(stream):
    d, path = stream
    out = run_cli("clipper.py", path, "--dry-run", "--count", "5", "--min-gap", "20", cwd=d)
    assert "Found 2 moments" in out


@needs_ffmpeg
@pytest.mark.parametrize("mode,size", [("blur", (1080, 1920)), ("horizontal", (1920, 1080))])
def test_full_pipeline_renders_clips(stream, mode, size):
    d, path = stream
    outdir = d / f"clips_{mode}"
    run_cli("clipper.py", path, "--no-captions", "--no-filter", "--count", "2", "--min-gap", "20",
            "--length", "20", "--mode", mode, "--streamer", "Tester", "--out", str(outdir), cwd=d)
    clips = json.loads((outdir / "stream_1795000000_clips.json").read_text(encoding="utf-8"))
    assert len(clips) == 2
    for c, want in zip(clips, PEAKS):
        assert abs(c["peak"] - want) <= 4, c
        # the peak must come early in the clip (default --before 0.3)
        assert c["peak"] - c["start"] <= 20 * 0.35
        mp4 = outdir / c["file"]
        info = probe(str(mp4), "stream=codec_type,width,height:format=duration")
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        assert (v["width"], v["height"]) == size
        assert any(s["codec_type"] == "audio" for s in info["streams"])
        assert abs(float(info["format"]["duration"]) - 20) < 1.0
        meta = json.loads(mp4.with_suffix(".json").read_text(encoding="utf-8"))
        assert meta["streamer"] == "Tester" and "#tester" in meta["description"]
        assert "GTA" not in meta["title"] + meta["description"]


@needs_ffmpeg
def test_compilation_from_clips(stream):
    d, _ = stream
    folder = d / "clips_blur"
    if not glob.glob(str(folder / "*.mp4")):
        pytest.skip("needs test_full_pipeline_renders_clips[blur]")
    out = d / "top.mp4"
    run_cli("compile.py", str(folder), "--top", "2", "--max-each", "8", "--out", str(out), cwd=d)
    info = probe(str(out), "stream=width,height:format=duration")
    assert (info["streams"][0]["width"], info["streams"][0]["height"]) == (1080, 1920)
    assert 15 <= float(info["format"]["duration"]) <= 17.5
