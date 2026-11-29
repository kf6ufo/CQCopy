from types import SimpleNamespace

import numpy as np

from cqcopy.live import listen
from cqcopy.segmentation import SegmenterConfig
from cqcopy.speech import Recognition


def test_live_capture_to_decode_and_explicit_replay_export(monkeypatch, tmp_path):
    # Simulates the public PortAudio callback interface; no physical audio device.
    class Stream:
        active = True

        def __init__(self, **kwargs):
            self.callback = kwargs["callback"]

        def __enter__(self):
            for level in [0] * 3 + [0.1] * 4 + [0] * 3:
                self.callback(
                    np.full((100, 1), level, np.float32),
                    100,
                    SimpleNamespace(currentTime=1.1, inputBufferAdcTime=1),
                    False,
                )
            return self

        def __exit__(self, *args):
            pass

    fake_device = SimpleNamespace(
        query_devices=lambda *args: {"name": "test input", "default_samplerate": 1000},
        check_input_settings=lambda **kwargs: None,
        InputStream=Stream,
    )
    monkeypatch.setattr("cqcopy.live._sounddevice", lambda: fake_device)

    class Engine:
        def describe(self):
            return {"name": "test-double"}

        def transcribe(self, samples):
            return Recognition("W1AW")

    events, diagnostics = [], []
    saved = tmp_path / "last.wav"
    stats = listen(
        Engine(),
        emit=events.append,
        diagnostic=diagnostics.append,
        seconds=0.02,
        config=SegmenterConfig(pre_roll_seconds=0.2, end_silence_seconds=0.3),
        save_last=saved,
    )
    assert stats["decoded_clips"] == 1
    assert events[0]["callsign_candidates"][0]["callsign"] == "W1AW"
    assert events[0]["timestamp_reference"] == "capture_start"
    assert saved.is_file()
