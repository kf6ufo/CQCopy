"""Repeatable labeled-WAV scoring; no audio corpus is downloaded implicitly."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import statistics
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from cqcopy import __version__
from cqcopy.audio import read_wav
from cqcopy.errors import CQCopyError
from cqcopy.interpretation import plausible_callsign
from cqcopy.pipeline import decode, utc_string
from cqcopy.speech import SpeechEngine


def load_manifest(path: Path) -> list[dict]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CQCopyError(f"Cannot read benchmark manifest {path}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise CQCopyError("Benchmark manifest needs schema_version=1 and a nonempty clips array.")
    clips = manifest.get("clips")
    if not isinstance(clips, list) or not clips:
        raise CQCopyError("Benchmark needs at least one labeled clip; see docs/BENCHMARK.md.")
    ids = set()
    for clip in clips:
        if not isinstance(clip, dict) or not all(
            isinstance(clip.get(k), str) and clip[k].strip() for k in ("id", "path", "provenance")
        ):
            raise CQCopyError("Every benchmark clip needs a nonempty id, path and provenance.")
        if clip["id"] in ids:
            raise CQCopyError(f"Duplicate benchmark clip id: {clip['id']}")
        ids.add(clip["id"])
        if not isinstance(clip.get("callsigns"), list) or not all(
            isinstance(c, str) and plausible_callsign(c) for c in clip["callsigns"]
        ):
            raise CQCopyError(
                f"Clip {clip['id']} needs callsigns as a list (use [] for negatives)."
            )
    return clips


def score(expected: list[str], detected: list[str]) -> dict:
    truth, actual = set(c.upper() for c in expected), set(detected)
    return {
        "expected": sorted(truth),
        "detected": sorted(actual),
        "matched": sorted(truth & actual),
        "missed": sorted(truth - actual),
        "false_detections": sorted(actual - truth),
        "exact_clip_match": truth == actual,
    }


def run_benchmark(
    manifest_path: Path,
    engine_factory: Callable[[], SpeechEngine],
    *,
    preprocessing: str = "raw",
    channel: int | None = None,
    fuzzy: bool = True,
) -> dict:
    clips = load_manifest(manifest_path)
    try:
        import psutil
    except ImportError as exc:
        raise CQCopyError(
            "Install resource measurement: python -m pip install '.[benchmark]'"
        ) from exc
    process = psutil.Process()
    done = threading.Event()
    peak = [process.memory_info().rss]

    def sample_memory():
        while not done.wait(0.02):
            peak[0] = max(peak[0], process.memory_info().rss)

    sampler = threading.Thread(target=sample_memory, name="cqcopy-memory", daemon=True)
    sampler.start()
    rows = []
    cpu_before = process.cpu_times()
    run_started = time.perf_counter()
    try:
        started = time.perf_counter()
        engine = engine_factory()
        model_load_seconds = time.perf_counter() - started
        for clip in clips:
            path = manifest_path.parent / clip["path"]
            started = time.perf_counter()
            cpu_start = process.cpu_times()
            audio = read_wav(path, channel)
            event = decode(
                audio, engine, source_id=clip["id"], preprocessing=preprocessing, fuzzy=fuzzy
            )
            display_ms = (time.perf_counter() - started) * 1000
            cpu_end = process.cpu_times()
            row = score(clip["callsigns"], [c["callsign"] for c in event["callsign_candidates"]])
            row.update(
                id=clip["id"],
                path=clip["path"],
                provenance=clip["provenance"],
                kind=clip.get("kind", "unspecified"),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                transcript=event["transcript"],
                audio_seconds=audio.duration,
                time_to_display_ms=round(display_ms, 3),
                cpu_seconds=round(
                    cpu_end.user + cpu_end.system - cpu_start.user - cpu_start.system, 4
                ),
                real_time_factor=round(display_ms / 1000 / audio.duration, 4),
            )
            rows.append(row)
        peak[0] = max(peak[0], process.memory_info().rss)
    finally:
        done.set()
        sampler.join()
    cpu_after = process.cpu_times()
    matched = sum(len(row["matched"]) for row in rows)
    missed = sum(len(row["missed"]) for row in rows)
    false = sum(len(row["false_detections"]) for row in rows)
    dependencies = {}
    for package in (
        "numpy",
        "scipy",
        "soundfile",
        "faster-whisper",
        "ctranslate2",
        "onnxruntime",
        "psutil",
    ):
        try:
            dependencies[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            dependencies[package] = None
    return {
        "schema_version": 1,
        "timestamp_utc": utc_string(datetime.now(timezone.utc)),
        "cqcopy_version": __version__,
        "platform": platform.platform(),
        "python": sys.version,
        "processor": platform.processor(),
        "dependencies": dependencies,
        "engine": engine.describe(),
        "configuration": {"preprocessing": preprocessing, "channel": channel, "fuzzy": fuzzy},
        "model_load_seconds": round(model_load_seconds, 4),
        "wall_seconds": round(time.perf_counter() - run_started, 4),
        "cpu_seconds": round(
            cpu_after.user + cpu_after.system - cpu_before.user - cpu_before.system, 4
        ),
        "peak_process_rss_mb_sampled": round(peak[0] / 1024**2, 2),
        "summary": {
            "clips": len(rows),
            "matched_callsigns": matched,
            "missed_callsigns": missed,
            "false_detections": false,
            "exact_callsign_recall": matched / (matched + missed) if matched + missed else None,
            "callsign_precision": matched / (matched + false) if matched + false else None,
            "exact_clip_match_rate": statistics.mean(r["exact_clip_match"] for r in rows),
            "median_time_to_display_ms": statistics.median(
                row["time_to_display_ms"] for row in rows
            ),
        },
        "clips": rows,
    }
