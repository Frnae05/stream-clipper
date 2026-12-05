"""Moment detection: audio/chat scoring and peak picking."""
import json
import random

import clipper


def test_moving_avg_and_zscore_floor():
    assert clipper.moving_avg([1, 2, 3, 4, 5], 3) == [1.5, 2.0, 3.0, 4.0, 4.5]
    # a perfectly flat signal must not produce huge z-scores from rounding noise
    z = clipper.zscore([-30.0] * 50 + [-29.9], min_sd=2.0)
    assert max(z) < 0.1


def test_audio_score_finds_loud_spikes():
    random.seed(1)
    levels = [-35 + random.uniform(-1.5, 1.5) for _ in range(600)]
    for t in (120, 121, 122, 430, 431):
        levels[t] = -8.0
    score = clipper.audio_score(levels)
    peaks = clipper.pick_moments(score, count=5, min_gap=60, threshold=2.0)
    assert len(peaks) == 2
    assert any(abs(p - 121) <= 3 for p in peaks)
    assert any(abs(p - 430) <= 3 for p in peaks)


def test_loud_scene_is_not_interesting_all_the_time():
    """A long loud section raises the baseline: only its start may stand out, not all of it."""
    levels = [-35.0] * 300 + [-12.0] * 400 + [-35.0] * 300
    score = clipper.audio_score(levels)
    above = sum(1 for s in score if s > 2.0)
    assert above < 120


def test_pick_moments_respects_gap_threshold_and_count():
    score = [0.0] * 100
    score[10], score[12], score[50], score[90] = 5.0, 4.9, 3.0, 1.0
    assert clipper.pick_moments(score, 10, 20, 2.0) == [10, 50]
    assert clipper.pick_moments(score, 1, 20, 2.0) == [10]
    assert clipper.pick_moments(score, 10, 20, 0.5) == [10, 50, 90]


def test_chat_score_burst_with_delay_and_bad_lines(tmp_path):
    start = 1_700_000_000
    p = tmp_path / "chat.jsonl"
    rows = []
    for s in range(0, 600, 4):  # calm chat
        rows.append(json.dumps({"t": start + s, "u": "a", "m": "hello"}))
    for k in range(60):  # hype burst 300-306 s (chat reacts ~6 s after the moment at ~294 s)
        rows.append(json.dumps({"t": start + 300 + k * 0.1, "u": f"u{k}", "m": "KEKW KEKW clip it"}))
    rows += ["{broken", json.dumps({"no_t": 1}), ""]
    p.write_text("\n".join(rows), encoding="utf-8")
    cs = clipper.chat_score(str(p), start, 600, delay=6)
    best = max(range(600), key=lambda i: cs[i])
    assert 280 <= best <= 300
    assert cs[best] > 2.0
    assert max(cs[:200]) < 1.0


def test_chat_score_too_few_messages_is_zero(tmp_path):
    p = tmp_path / "chat.jsonl"
    p.write_text(json.dumps({"t": 5, "m": "hi"}), encoding="utf-8")
    assert clipper.chat_score(str(p), 0, 100, 6) == [0.0] * 100


def test_hype_regex():
    assert clipper.HYPE.findall("KEKW that was insane LUL")
    assert not clipper.HYPE.findall("good morning everyone")
