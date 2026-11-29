from __future__ import annotations

import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from cqcopy.audio import Audio, prepare, rms
from cqcopy.interpretation import interpret
from cqcopy.speech import Recognition, SpeechEngine


def utc_string(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def decode(
    audio: Audio,
    engine: SpeechEngine,
    *,
    source_id: str = "wav",
    preprocessing: str = "raw",
    timestamp: datetime | None = None,
    timestamp_reference: str = "processing_start",
    frequency_hz: int | None = None,
    mode: str | None = None,
    fuzzy: bool = True,
) -> dict:
    started = time.perf_counter()
    timestamp = timestamp or datetime.now(timezone.utc)
    prepared = prepare(audio, preprocessing)
    # Inspect the raw path, so normalization cannot turn a digital-zero/silent clip
    # into a speech prompt. Nonzero radio noise still needs the engine's Silero VAD.
    result = Recognition("") if rms(audio.samples) <= 1e-5 else engine.transcribe(prepared.samples)
    candidates = interpret(result.transcript, fuzzy=fuzzy)
    return {
        "schema_version": 1,
        "event_type": "voice_decode",
        "timestamp_utc": utc_string(timestamp),
        "timestamp_reference": timestamp_reference,
        "created_utc": utc_string(datetime.now(timezone.utc)),
        "source_id": source_id,
        "frequency_hz": frequency_hz,
        "mode": mode,
        "transcript": result.transcript,
        "callsign_candidates": [asdict(candidate) for candidate in candidates],
        "engine": engine.describe(),
        "audio_segment_id": str(uuid.uuid4()),
        "audio": {
            "duration_seconds": audio.duration,
            "input_sample_rate": audio.sample_rate,
            "recognition_sample_rate": prepared.sample_rate,
            "preprocessing": preprocessing,
            "raw_rms": rms(audio.samples),
        },
        "speech_segments": [asdict(segment) for segment in result.segments],
        "speech_status": "detected" if result.transcript else "no_speech",
        "processing_ms": round((time.perf_counter() - started) * 1000, 3),
    }
