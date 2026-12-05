import json
import os

import pytest

import clip_profile


def test_every_shipped_profile_loads():
    names = [f[:-5] for f in os.listdir(clip_profile.PROFILE_DIR) if f.endswith(".json")]
    assert {"default", "gta6", "podcast"} <= set(names)
    for n in names:
        p = clip_profile.load(n)
        assert p["name"]
        assert isinstance(p["hashtags"], list) and isinstance(p["pronunciations"], dict)
        assert "{n}" in p["compilation_title"]


def test_custom_file_and_typo_detection(tmp_path):
    good = tmp_path / "mine.json"
    good.write_text(json.dumps({"name": "Mine", "title_suffix": "#cooking"}), encoding="utf-8-sig")
    p = clip_profile.load(str(good))
    assert p["title_suffix"] == "#cooking" and p["hashtags"] == ["#shorts"]  # rest from defaults

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"titel_suffix": "#x"}), encoding="utf-8")
    with pytest.raises(ValueError, match="titel_suffix"):
        clip_profile.load(str(bad))
    with pytest.raises(FileNotFoundError):
        clip_profile.load("does_not_exist")


def test_folder_with_profile_name_is_ignored(tmp_path, monkeypatch):
    (tmp_path / "podcast").mkdir()
    monkeypatch.chdir(tmp_path)
    assert clip_profile.load("podcast")["name"] == "Podcast clips"


def test_env_var_selects_profile_and_is_passed_on(monkeypatch):
    monkeypatch.setenv(clip_profile.ENV, "gta6")
    assert clip_profile.load()["title_suffix"] == "#GTA6"
    assert os.environ[clip_profile.ENV].endswith("gta6.json")  # child processes (TTS) get the same file


def test_hashtags_dedupe_and_prefix():
    clip_profile.load("gta6")
    assert clip_profile.hashtags("#GTA6", "kaicenat") == "#gta6 #gtavi #gta #shorts #kaicenat"


def test_pronunciations_are_valid_regex():
    import re
    for n in ("gta6", "default", "podcast"):
        for pat in clip_profile.load(n)["pronunciations"]:
            re.compile(pat)
