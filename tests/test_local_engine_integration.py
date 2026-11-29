"""Opt-in real-engine tests. No test downloads a model or audio fixture."""

import os
import socket
from pathlib import Path

import numpy as np
import pytest

from cqcopy.audio import read_wav
from cqcopy.pipeline import decode
from cqcopy.speech import FasterWhisperEngine

MODEL = os.environ.get("CQCOPY_TEST_MODEL")
WAV = os.environ.get("CQCOPY_TEST_WAV")


@pytest.fixture
def local_engine(monkeypatch):
    if not MODEL:
        pytest.skip("Set CQCOPY_TEST_MODEL to an explicitly provisioned local model directory")

    def reject_network(*args, **kwargs):
        raise AssertionError("Recognition attempted a Python network connection")

    monkeypatch.setattr(socket.socket, "connect", reject_network)
    monkeypatch.setattr(socket.socket, "connect_ex", reject_network)
    monkeypatch.setattr(socket, "create_connection", reject_network)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    return FasterWhisperEngine(MODEL)


def test_real_engine_vad_rejects_silence_and_noise_without_network(local_engine):
    assert local_engine.transcribe(np.zeros(16000, np.float32)).transcript == ""
    noise = np.random.default_rng(42).normal(0, 0.02, 16000 * 3).astype(np.float32)
    assert local_engine.transcribe(noise).transcript == ""


def test_real_w1aw_speech_fixture_without_network(local_engine):
    if not WAV:
        pytest.skip("Set CQCOPY_TEST_WAV to an authorized/synthetic W1AW WAV fixture")
    event = decode(read_wav(Path(WAV)), local_engine)
    assert event["transcript"]
    assert "W1AW" in [c["callsign"] for c in event["callsign_candidates"]]
