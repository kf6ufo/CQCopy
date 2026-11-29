import numpy as np
import pytest
import soundfile as sf

from cqcopy.audio import Audio, mono, prepare, read_wav, resample, rms
from cqcopy.errors import CQCopyError


@pytest.mark.parametrize("rate", [8000, 16000, 44100, 48000, 96000])
def test_resampling_preserves_duration_and_speech_band_tone(rate):
    samples = 0.25 * np.sin(2 * np.pi * 1000 * np.arange(rate) / rate)
    result = resample(samples, rate)
    assert len(result) == 16000
    assert result.dtype == np.float32
    assert 0.17 < rms(result[100:-100]) < 0.18


def test_resampling_suppresses_aliasing():
    samples = 0.5 * np.sin(2 * np.pi * 12000 * np.arange(48000) / 48000)
    assert rms(resample(samples, 48000)[100:-100]) < 0.005


def test_stereo_average_and_channel_selection(tmp_path):
    path = tmp_path / "stereo.wav"
    sf.write(path, np.column_stack([np.ones(4410) * 0.2, np.ones(4410) * -0.2]), 44100)
    assert rms(read_wav(path).samples) < 1e-4
    assert rms(read_wav(path, channel=0).samples) == pytest.approx(0.2, abs=1e-4)
    with pytest.raises(CQCopyError, match="Channel"):
        read_wav(path, channel=2)


@pytest.mark.parametrize("preprocessing", ["raw", "normalize", "radio"])
def test_silence_stays_silent(preprocessing):
    audio = prepare(Audio(np.zeros(4800, np.float32), 48000), preprocessing)
    assert not audio.samples.any()


def test_raw_is_an_unmodified_copy_at_engine_rate():
    samples = np.linspace(-0.5, 0.5, 16000, dtype=np.float32)
    raw = prepare(Audio(samples, 16000))
    assert np.array_equal(raw.samples, samples)
    assert raw.samples is not samples


def test_normalization_limits_gain_and_clipping():
    samples = np.ones(16000, np.float32) * 0.001
    normalized = prepare(Audio(samples, 16000), "normalize").samples
    assert 0.0039 < rms(normalized) < 0.0040
    loud = prepare(Audio(samples * 1000, 16000), "normalize").samples
    assert np.abs(loud).max() <= 0.98


@pytest.mark.parametrize("invalid", [float("nan"), float("inf")])
def test_bad_samples_report_errors(invalid):
    with pytest.raises(CQCopyError, match="NaN or infinite"):
        mono(np.array([invalid]))


def test_missing_and_empty_wav_report_actionable_errors(tmp_path):
    with pytest.raises(CQCopyError, match="Cannot read WAV"):
        read_wav(tmp_path / "missing.wav")
    path = tmp_path / "empty.wav"
    sf.write(path, np.zeros(0), 16000)
    with pytest.raises(CQCopyError, match="no audio frames"):
        read_wav(path)


def test_non_wav_is_rejected(tmp_path):
    path = tmp_path / "test.flac"
    sf.write(path, np.zeros(100), 16000)
    with pytest.raises(CQCopyError, match="Expected a WAV"):
        read_wav(path)
