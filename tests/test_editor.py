"""Editing logic that does not need ffmpeg: smart cut, captions, filters, packaging."""
import re
import sys
import types

import clip_profile
import editor


def words_every(step, until, start=0.0):
    t, out = start, []
    while t < until:
        out.append((t, t + 0.4, "word"))
        t += step
    return out


def test_smart_window_puts_peak_early():
    """Analytics showed late peaks make people swipe away: the peak must be in the first ~12 s."""
    for peak in (30.0, 45.0, 80.0):
        s, e = editor.smart_window(words_every(0.5, 200), peak)
        assert peak - s <= editor.LEAD_MAX + 0.01
        assert 30.0 - 0.01 <= e - s <= 40.0 + 0.01
        assert s <= peak <= e


def test_smart_window_ends_on_pause_after_reaction():
    words = words_every(0.5, 52, start=20) + words_every(0.5, 120, start=58)  # silence 52-58
    s, e = editor.smart_window(words, 40.0)
    assert e - s >= 30.0
    assert s >= 40.0 - editor.LEAD_MAX - 0.01


def test_smart_window_needs_speech():
    assert editor.smart_window([(1, 2, "hi")], 5.0) is None


def test_alert_filter():
    for t in ["thank you so much for the 5 gifted subs", "thanks for the 500 bits",
              "resub for 12 months", "tier 3 sub", "thanks for the donation"]:
        assert editor.ALERT.search(t), t
    for t in ["thank you very much for bringing that up", "no way bro he just did that",
              "subway is closed"]:
        assert not editor.ALERT.search(t), t


def test_hook_quote_prefers_exclamation_after_peak():
    words = [(0.0, 0.3, "we"), (0.3, 0.6, "go"), (0.6, 1.0, "here."),
             (5.0, 5.3, "NO"), (5.3, 5.6, "WAY!"), (9.0, 9.3, "okay"), (9.3, 9.6, "whatever.")]
    assert editor.hook_quote(words, 4.8) == "NO WAY!"


def test_build_ass_never_overlaps_and_stays_in_clip(tmp_path):
    words = [(0.0, 0.3, "a"), (0.2, 3.5, "b{c}"), (0.5, 0.6, "c"), (10.0, 14.0, "d"), (29.5, 31.0, "e")]
    path = tmp_path / "s.ass"
    editor.build_ass(str(path), words, 1080, 1920, 30.0, "HOOK", "twitch.tv/x", 656)
    caps = [l for l in path.read_text(encoding="utf-8").splitlines() if ",Cap," in l]

    def sec(ts):
        h, m, s = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    spans = [(sec(l.split(",")[1]), sec(l.split(",")[2])) for l in caps]
    assert len(spans) == len(words)
    for (s1, e1), (s2, _) in zip(spans, spans[1:]):
        assert e1 <= s2 + 1e-6, "two caption lines on screen at once"
    for s, e in spans:
        assert e > s and e - s <= 1.0 + 1e-6 and e <= 30.0
    assert "{c}" not in path.read_text(encoding="utf-8")  # braces would be parsed as ASS tags


def test_packaging_follows_profile():
    words = [(0.0, 0.3, "NO"), (0.3, 0.6, "WAY!")]
    title, desc = editor.suggest_meta(words, 0.1, "Kai Cenat", "https://twitch.tv/kaicenat")
    assert "GTA" not in title + desc
    assert "#kaicenat" in desc and "twitch.tv/kaicenat" in desc

    clip_profile.load("gta6")
    title, desc = editor.suggest_meta(words, 0.1, "Kai Cenat", "https://twitch.tv/kaicenat")
    assert title.endswith("#GTA6")
    assert "#gta6" in desc and "Rockstar" in desc
    assert desc.count("#shorts") == 1


def test_profanity_is_masked_in_titles_not_words():
    assert editor.clean("You better blip SHIT like Lucia") == "You better blip S*** like Lucia"
    assert editor.clean("what the fuck bro") == "what the f*** bro"
    assert editor.clean("class assignment, Dickens") == "class assignment, Dickens"
    title, _ = editor.suggest_meta([(0.0, 0.3, "oh"), (0.3, 0.6, "shit!")], 0.1, "Kai", "u")
    assert "shit" not in title.lower()


def test_ai_prompt_and_schema_follow_profile():
    assert "GTA" not in editor.ai_system()
    assert "off_topic" not in editor.ai_schema()["properties"]
    clip_profile.load("gta6")
    assert "GTA VI" in editor.ai_system()
    sch = editor.ai_schema()
    assert "off_topic" in sch["properties"] and set(sch["required"]) == set(sch["properties"])


def test_base_filter_sizes():
    assert editor.base_filter("blur")[1:3] == (1080, 1920)
    assert editor.base_filter("crop")[1:3] == (1080, 1920)
    assert editor.base_filter("horizontal")[1:3] == (1920, 1080)
    for m in ("blur", "crop", "horizontal"):
        assert re.search(r"fps=30", editor.base_filter(m)[0]), "VFR input must be normalised"


def test_model_that_cannot_load_means_no_captions_not_a_crash(monkeypatch, capsys):
    """faster-whisper is installed but the model cannot be downloaded (offline, blocked, disk full)."""
    def broken(*args, **kwargs):
        raise OSError("cannot reach the model server")

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=broken))
    monkeypatch.setattr(editor, "_model", None)

    assert editor._whisper("small") is None
    assert editor.transcribe("unused.mp4", 0, 10, "small") == []
    assert editor.check_moment("unused.mp4", 30, "small") == (True, "")
    assert "cannot reach the model server" in capsys.readouterr().out
