from datetime import datetime, timezone

import numpy as np

from cqcopy.audio import Audio
from cqcopy.pipeline import decode
from cqcopy.speech import Recognition, SpeechSegment


class FakeEngine:
    def __init__(self, text="CQ, Whiskey One Alpha Whiskey"):
        self.text = text
        self.calls = 0

    def describe(self):
        return {"name": "test-double"}

    def transcribe(self, samples):
        self.calls += 1
        assert samples.dtype == np.float32
        return Recognition(self.text, (SpeechSegment(0, 1, self.text, -0.4, 0.1),))


def test_silence_bypasses_engine_and_cannot_fabricate_callsigns():
    engine = FakeEngine("KF6UFO")
    event = decode(Audio(np.zeros(48000), 48000), engine, preprocessing="normalize")
    assert engine.calls == 0
    assert event["transcript"] == ""
    assert event["callsign_candidates"] == []
    assert event["speech_status"] == "no_speech"


def test_decode_preserves_raw_text_and_separates_engine_from_candidate_evidence():
    text = "W1AW, Kilo Foxtrot Six United Florida Ontario"
    engine = FakeEngine(text)
    event = decode(
        Audio(np.ones(8000) * 0.1, 8000),
        engine,
        timestamp=datetime(2026, 11, 28, tzinfo=timezone.utc),
    )
    assert event["transcript"] == text
    assert [c["callsign"] for c in event["callsign_candidates"]] == ["W1AW", "KF6UFO"]
    assert event["speech_segments"][0]["avg_logprob"] == -0.4
    assert "confidence" not in event["callsign_candidates"][0]
    assert event["timestamp_utc"] == "2026-11-28T00:00:00.000Z"
    assert event["audio"]["recognition_sample_rate"] == 16000


def test_engine_rejected_noise_has_no_callsign():
    engine = FakeEngine("")
    event = decode(Audio(np.random.default_rng(1).normal(0, 0.01, 16000), 16000), engine)
    assert engine.calls == 1
    assert event["callsign_candidates"] == []
