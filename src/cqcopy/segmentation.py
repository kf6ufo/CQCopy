"""Bounded raw audio storage and a lightweight adaptive-energy segmenter.

The live energy gate is a fallback, not a speech classifier. Every queued clip
also goes through faster-whisper's bundled Silero VAD by default.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from queue import Empty, Full, Queue

import numpy as np

from cqcopy.audio import rms
from cqcopy.errors import CQCopyError


class RollingBuffer:
    def __init__(self, max_samples: int):
        if max_samples < 1:
            raise ValueError("A rolling buffer must hold at least one sample.")
        self.max_samples = max_samples
        self._blocks: deque[np.ndarray] = deque()
        self._size = 0

    def append(self, samples: np.ndarray) -> None:
        if not len(samples):
            return
        block = samples[-self.max_samples :].copy()
        self._blocks.append(block)
        self._size += len(block)
        while self._size > self.max_samples:
            excess = self._size - self.max_samples
            head = self._blocks.popleft()
            if len(head) > excess:
                self._blocks.appendleft(head[excess:])
                self._size -= excess
            else:
                self._size -= len(head)

    def samples(self) -> np.ndarray:
        return np.concatenate(tuple(self._blocks)) if self._blocks else np.empty(0, np.float32)


def offer_latest(queue: Queue, item) -> int:
    """Keep fresh work. Return a visible count of old items discarded."""
    dropped = 0
    while True:
        try:
            queue.put_nowait(item)
            return dropped
        except Full:
            try:
                queue.get_nowait()
                dropped += 1
            except Empty:
                pass


@dataclass(frozen=True)
class SegmenterConfig:
    pre_roll_seconds: float = 0.8
    end_silence_seconds: float = 0.9
    max_seconds: float = 15.0
    min_voiced_seconds: float = 0.22
    min_rms: float = 0.006
    noise_multiplier: float = 2.5

    def validate(self) -> None:
        if (
            self.pre_roll_seconds < 0
            or self.end_silence_seconds <= 0
            or self.min_voiced_seconds <= 0
            or self.min_rms <= 0
            or self.noise_multiplier <= 1
            or self.max_seconds <= self.pre_roll_seconds + self.end_silence_seconds
            or self.max_seconds < self.min_voiced_seconds
        ):
            raise CQCopyError(
                "Invalid segmentation settings: use positive thresholds, "
                "and max-seconds greater than pre-roll plus end-silence."
            )


@dataclass(frozen=True)
class Clip:
    samples: np.ndarray
    start_sample: int
    reason: str


class EnergySegmenter:
    def __init__(self, sample_rate: int, config: SegmenterConfig | None = None):
        self.config = config or SegmenterConfig()
        self.config.validate()
        if sample_rate < 1:
            raise CQCopyError("Sample rate must be positive.")
        self.rate = sample_rate
        self._pre = RollingBuffer(max(1, round(self.config.pre_roll_seconds * sample_rate)))
        self._active: list[np.ndarray] = []
        self._start = self._cursor = self._count = self._voiced = self._silent = 0
        self._noise = min(self.config.min_rms / self.config.noise_multiplier, 0.002)

    def reset(self) -> None:
        self._pre = RollingBuffer(max(1, round(self.config.pre_roll_seconds * self.rate)))
        self._active.clear()
        self._count = self._voiced = self._silent = 0

    def finish(self, reason: str = "end_of_input") -> Clip | None:
        clip = None
        if self._active and self._voiced / self.rate >= self.config.min_voiced_seconds:
            clip = Clip(np.concatenate(self._active), self._start, reason)
        self.reset()
        return clip

    def feed(self, samples: np.ndarray, start_sample: int | None = None) -> Clip | None:
        if not len(samples):
            return None
        if start_sample is not None and start_sample != self._cursor:
            self.reset()  # Never concatenate speech across lost capture blocks.
            self._cursor = start_sample
        level = rms(samples)
        voiced = level >= max(self.config.min_rms, self._noise * self.config.noise_multiplier)
        if not voiced:
            self._noise = 0.98 * self._noise + 0.02 * level
        if not self._active:
            if not voiced:
                if self.config.pre_roll_seconds:
                    self._pre.append(samples)
                self._cursor += len(samples)
                return None
            previous = self._pre.samples() if self.config.pre_roll_seconds else np.empty(0)
            self._start = self._cursor - len(previous)
            if len(previous):
                self._active.append(previous)
            self._count = len(previous)
        self._active.append(samples.copy())
        self._count += len(samples)
        self._cursor += len(samples)
        if voiced:
            self._voiced += len(samples)
            self._silent = 0
        else:
            self._silent += len(samples)
        if self._count / self.rate >= self.config.max_seconds:
            return self.finish("maximum_duration")
        if self._silent / self.rate >= self.config.end_silence_seconds:
            return self.finish("end_silence")
        return None
