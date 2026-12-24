import json
import os
import re
import time
import types

import pytest

import clip_profile
import editor
import live


# ---------------------------------------------------------------- AI packaging (no network)
class FakeClient:
    def __init__(self, payload, stop="end_turn"):
        self.calls = []
        self.payload, self.stop = payload, stop
        self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        return types.SimpleNamespace(
            usage=types.SimpleNamespace(input_tokens=600, output_tokens=80),
            stop_reason=self.stop,
            content=[types.SimpleNamespace(type="text", text=json.dumps(self.payload))])


@pytest.fixture
def fake_ai(monkeypatch):
    pytest.importorskip("anthropic")
    state = {"client": None, "off": False, "spent": 0.0, "budget": None, "calls": 0}
    monkeypatch.setattr(editor, "_ai", state)

    def install(payload, **kw):
        state["client"] = FakeClient(payload, **kw)
        return state["client"]
    return install


WORDS = [(0.0, 0.3, "bro"), (2.0, 2.3, "she"), (2.3, 2.6, "changed"), (2.6, 3.0, "outfit"), (3.1, 3.4, "WOW")]


def test_ai_meta_marks_peak_and_tracks_cost(fake_ai):
    c = fake_ai({"hook": "  He was NOT ready  ", "title": "x" * 150, "spoiler": False, "boring": False, "topic": 9})
    m = editor.ai_meta("Kai", WORDS, 2.0)
    assert m["hook"] == "He was NOT ready" and len(m["title"]) == 100
    sent = c.calls[0]["messages"][0]["content"]
    assert ">>> she" in sent and "Streamer: Kai" in sent
    assert editor._ai["spent"] == pytest.approx((600 * 4 + 80 * 20) / 1e6)


def test_ai_budget_stops_calls(fake_ai):
    c = fake_ai({"hook": "h", "title": "t", "spoiler": False, "boring": False, "topic": 5})
    editor.set_ai_budget(0.004)
    assert editor.ai_meta("Kai", WORDS, 2.0) is not None
    assert editor.ai_meta("Kai", WORDS, 2.0) is None  # 0.004 spent → off
    assert len(c.calls) == 1


def test_ai_truncated_answer_is_ignored(fake_ai):
    fake_ai({"hook": "h"}, stop="max_tokens")
    assert editor.ai_meta("Kai", WORDS, 2.0) is None


def test_ai_uses_profile_schema(fake_ai):
    clip_profile.load("gta6")
    c = fake_ai({"hook": "h", "title": "t", "spoiler": False, "boring": False, "topic": 2, "off_topic": True})
    editor.ai_meta("Kai", WORDS, 2.0)
    sch = c.calls[0]["output_config"]["format"]["schema"]
    assert "off_topic" in sch["properties"]
    assert "GTA VI" in c.calls[0]["system"]


# ---------------------------------------------------------------- live helpers
def test_segment_names():
    m = live.SEG.match("seg_20261119015837.ts")
    assert live.seg_epoch(m) == int(time.mktime(time.strptime("20261119015837", "%Y%m%d%H%M%S")))
    assert live.seg_epoch(live.SEG.match("seg_1795000000.webm")) == 1795000000
    assert live.SEG.match("seg_2026.ts") is None and live.SEG.match("seg_20261119015837.ts.part") is None


def test_ready_waits_for_stable_size(tmp_path):
    p = tmp_path / "seg_1795000000.webm"
    p.write_bytes(b"x" * 100)
    old = time.time() - 30
    os.utime(p, (old, old))
    sizes = {}
    assert not live.ready(str(p), sizes, True)  # first look: size unknown
    assert live.ready(str(p), sizes, True)      # same size, idle → ready
    (tmp_path / "seg_1795000000.webm.crswap").write_bytes(b"")
    assert not live.ready(str(p), sizes, True)  # Chrome still writing


def test_ts_segment_not_ready_while_newest(tmp_path):
    p = tmp_path / "seg_20261119015837.ts"
    p.write_bytes(b"x" * 100)
    sizes = {str(p): 100}
    assert not live.ready(str(p), sizes, newer_exists=False)


def test_lock_is_per_folder(tmp_path):
    assert live.take_lock(str(tmp_path))
    assert live.take_lock(str(tmp_path))  # same process may re-take it
    (tmp_path / ".lock").write_text("999999999", encoding="utf-8")  # dead pid
    assert live.take_lock(str(tmp_path))
    (tmp_path / ".lock").write_text(str(os.getppid()), encoding="utf-8")  # a live other process
    assert not live.take_lock(str(tmp_path))


def test_keep_awake_on_macos_uses_caffeinate(monkeypatch):
    calls = []
    monkeypatch.setattr(live.sys, "platform", "darwin")
    monkeypatch.setattr(live.os, "nice", lambda n: n, raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", lambda cmd, **k: calls.append(cmd))
    live.keep_awake()
    assert calls == [["caffeinate", "-i", "-w", str(live.os.getpid())]]
