"""WAV ingestion and comparable, explicitly selected preprocessing paths."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

from cqcopy.errors import CQCopyError

SPEECH_RATE = 16_000


@dataclass(frozen=True)
class Audio:
    samples: np.ndarray
    sample_rate: int

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate


def mono(samples: np.ndarray, channel: int | None = None) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32)
    if samples.ndim not in (1, 2):
        raise CQCopyError("Audio must have one sample axis and an optional channel axis.")
    if not np.isfinite(samples).all():
        raise CQCopyError("Audio contains NaN or infinite samples; check the source file/device.")
    if samples.ndim == 2:
        if channel is not None:
            if not 0 <= channel < samples.shape[1]:
                raise CQCopyError(
                    f"Channel {channel} unavailable; file has {samples.shape[1]} channels."
                )
            samples = samples[:, channel]
        else:
            samples = samples.mean(axis=1)
    elif channel not in (None, 0):
        raise CQCopyError("Mono audio has only channel 0.")
    return np.ascontiguousarray(np.clip(samples, -1, 1), dtype=np.float32)


def read_wav(path: Path, channel: int | None = None) -> Audio:
    import soundfile as sf

    try:
        with sf.SoundFile(path) as source:
            if source.format not in {"WAV", "WAVEX", "RF64"}:
                raise CQCopyError(f"Expected a WAV file, got {source.format}: {path}")
            samples = source.read(dtype="float32", always_2d=True)
            sample_rate = source.samplerate
    except (OSError, RuntimeError) as exc:
        raise CQCopyError(f"Cannot read WAV {path}: {exc}") from exc
    if not len(samples):
        raise CQCopyError(f"WAV file has no audio frames: {path}")
    return Audio(mono(samples, channel), sample_rate)


def resample(samples: np.ndarray, sample_rate: int, target: int = SPEECH_RATE) -> np.ndarray:
    if sample_rate <= 0 or target <= 0:
        raise CQCopyError("Sample rates must be positive integers.")
    samples = mono(samples)
    if sample_rate == target or not len(samples):
        return samples.copy()
    divisor = math.gcd(sample_rate, target)
    result = resample_poly(samples, target // divisor, sample_rate // divisor)
    return np.ascontiguousarray(np.clip(result, -1, 1), dtype=np.float32)


def rms(samples: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64)))) if len(samples) else 0.0


def prepare(audio: Audio, preprocessing: str = "raw") -> Audio:
    """Raw means mono + anti-aliased resampling only; never amplify silence."""
    samples = resample(audio.samples, audio.sample_rate)
    if preprocessing == "radio" and len(samples) > 64:
        sos = butter(4, [250, 3000], btype="bandpass", fs=SPEECH_RATE, output="sos")
        samples = sosfiltfilt(sos, samples).astype(np.float32)
    elif preprocessing not in {"raw", "normalize", "radio"}:
        raise CQCopyError(f"Unknown preprocessing mode: {preprocessing}")
    if preprocessing in {"normalize", "radio"}:
        level = rms(samples)
        if level > 1e-5:
            gain = min(10 ** (12 / 20), 10 ** (-20 / 20) / level)
            peak = float(np.max(np.abs(samples)))
            gain = min(gain, 0.98 / peak) if peak else gain
            samples = np.asarray(samples * gain, dtype=np.float32)
    return Audio(np.ascontiguousarray(samples, dtype=np.float32), SPEECH_RATE)
