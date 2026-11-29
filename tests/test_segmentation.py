from queue import Queue

import numpy as np
import pytest

from cqcopy.errors import CQCopyError
from cqcopy.segmentation import EnergySegmenter, RollingBuffer, SegmenterConfig, offer_latest


def config(**kwargs):
    return SegmenterConfig(
        pre_roll_seconds=0.2,
        end_silence_seconds=0.3,
        min_voiced_seconds=0.2,
        max_seconds=1.5,
        **kwargs,
    )


def test_exact_rolling_buffer_limit():
    buffer = RollingBuffer(5)
    for block in [np.arange(4), np.arange(4, 7), np.arange(7, 10)]:
        buffer.append(block)
    assert buffer.samples().tolist() == [5, 6, 7, 8, 9]
    buffer.append(np.arange(20, 30))
    assert buffer.samples().tolist() == [25, 26, 27, 28, 29]


def test_pre_roll_and_silence_do_not_clip_the_opening():
    segmenter = EnergySegmenter(1000, config())
    silent, speech = np.zeros(100, np.float32), np.ones(100, np.float32) * 0.1
    clips = [
        clip
        for block in [silent] * 3 + [speech] * 3 + [silent] * 3
        if (clip := segmenter.feed(block)) is not None
    ]
    (clip,) = clips
    assert clip.start_sample == 100
    assert len(clip.samples) == 800
    assert np.array_equal(clip.samples[:200], np.zeros(200))
    assert clip.samples[200] == pytest.approx(0.1)
    assert clip.reason == "end_silence"


def test_clicks_and_silence_do_not_become_speech_clips():
    segmenter = EnergySegmenter(1000, config())
    for block in [np.zeros(100)] * 5 + [np.ones(100) * 0.1] + [np.zeros(100)] * 5:
        assert segmenter.feed(block) is None
    assert segmenter.finish() is None


def test_continuous_audio_is_bounded_and_last_clip_flushes():
    segmenter = EnergySegmenter(1000, config())
    clips = []
    for _ in range(20):
        clip = segmenter.feed(np.ones(100) * 0.1)
        if clip:
            clips.append(clip)
    clips.append(segmenter.finish())
    assert [len(c.samples) for c in clips] == [1500, 500]
    assert clips[0].reason == "maximum_duration"


def test_lost_blocks_reset_pending_audio():
    segmenter = EnergySegmenter(1000, config())
    for offset in [0, 100, 200]:
        segmenter.feed(np.ones(100) * 0.1, offset)
    segmenter.feed(np.zeros(100), 900)
    assert segmenter.finish() is None


def test_latest_pending_work_replaces_stale_work_with_count():
    queue = Queue(maxsize=1)
    assert offer_latest(queue, "old") == 0
    assert offer_latest(queue, "new") == 1
    assert queue.get_nowait() == "new"


def test_invalid_settings_are_rejected():
    with pytest.raises(CQCopyError, match="Invalid segmentation"):
        EnergySegmenter(16000, SegmenterConfig(max_seconds=0.1))
