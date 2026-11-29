"""Speech adapter boundary and explicitly provisioned faster-whisper models."""

from __future__ import annotations

import importlib.metadata
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from cqcopy.errors import CQCopyError

MODELS = {
    "tiny.en": ("Systran/faster-whisper-tiny.en", "about 75 MB"),
    "base.en": ("Systran/faster-whisper-base.en", "about 145 MB"),
    "small.en": ("Systran/faster-whisper-small.en", "about 465 MB"),
}
REQUIRED_FILES = ("model.bin", "config.json", "tokenizer.json")
MODEL_FILES = (*REQUIRED_FILES, "vocabulary.*", "README.md")
RADIO_PROMPT = "Radio voice traffic in English. Spoken letters use the phonetic alphabet."
RADIO_HOTWORDS = (
    "Alpha Alfa Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliet Juliett Kilo Lima "
    "Mike November Oscar Papa Quebec Romeo Sierra Tango Uniform Victor Whiskey Xray Yankee Zulu "
    "Zero One Two Three Four Five Six Seven Eight Nine Niner CQ QRZ QSL"
)


def cache_directory() -> Path:
    if os.environ.get("CQCOPY_MODEL_CACHE"):
        return Path(os.environ["CQCOPY_MODEL_CACHE"]).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "CQCopy" / "models"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / (
            "CQCopy/models"
        )
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "cqcopy" / "models"


def _hub():
    # Disable usage telemetry before the optional library is imported.
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        import huggingface_hub
    except ImportError as exc:
        raise CQCopyError("Install speech support: python -m pip install '.[speech]'") from exc
    return huggingface_hub


def _local_runtime():
    # ORT's API alone cannot prevent its initialization event. Its documented
    # environment switch must be set *before* the first native import.
    if "onnxruntime" in sys.modules and os.environ.get("ORT_DISABLE_TELEMETRY") != "1":
        raise CQCopyError(
            "ONNX Runtime was already imported without telemetry disabled. "
            "Restart this process with ORT_DISABLE_TELEMETRY=1 before using speech recognition."
        )
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    try:
        import onnxruntime

        onnxruntime.disable_telemetry_events()
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise CQCopyError("Install speech support: python -m pip install '.[speech]'") from exc
    return WhisperModel


def validate_model(path: Path) -> Path:
    missing = [
        name
        for name in REQUIRED_FILES
        if not (path / name).is_file() or (path / name).stat().st_size == 0
    ]
    if missing:
        raise CQCopyError(
            f"Incomplete local model at {path}; missing/empty: {', '.join(missing)}. "
            "Run 'cqcopy model download' again or select a complete --model directory."
        )
    return path.resolve()


def resolve_model(model: str, cache: Path | None = None, revision: str = "main") -> Path:
    """Never access the network, even if a model has not been provisioned."""
    if model not in MODELS:
        return validate_model(Path(model).expanduser())
    hub = _hub()
    try:
        path = hub.snapshot_download(
            repo_id=MODELS[model][0],
            cache_dir=str(cache or cache_directory()),
            revision=revision,
            local_files_only=True,
            allow_patterns=MODEL_FILES,
        )
    except Exception as exc:
        raise CQCopyError(
            f"Model '{model}' is not provisioned in {cache or cache_directory()}. "
            f"While online run: cqcopy model download --model {model} "
            "(use the same --cache-dir and --revision if set)."
        ) from exc
    return validate_model(Path(path))


def download_model(model: str, cache: Path | None = None, revision: str = "main") -> Path:
    if model not in MODELS:
        raise CQCopyError(
            f"Download supports: {', '.join(MODELS)}; use --model PATH for local models."
        )
    hub = _hub()
    try:
        path = hub.snapshot_download(
            repo_id=MODELS[model][0],
            cache_dir=str(cache or cache_directory()),
            revision=revision,
            allow_patterns=MODEL_FILES,
        )
    except Exception as exc:
        raise CQCopyError(
            f"Model download failed: {exc}. Check connectivity/disk space and repeat the same "
            "command; the Hub cache retains completed files and resumable partial data."
        ) from exc
    return validate_model(Path(path))


@dataclass(frozen=True)
class SpeechSegment:
    start_seconds: float
    end_seconds: float
    text: str
    avg_logprob: float | None = None
    no_speech_prob: float | None = None


@dataclass(frozen=True)
class Recognition:
    transcript: str
    segments: tuple[SpeechSegment, ...] = ()


class SpeechEngine(Protocol):
    def transcribe(self, samples: np.ndarray) -> Recognition: ...

    def describe(self) -> dict: ...


class FasterWhisperEngine:
    def __init__(
        self,
        model: str = "tiny.en",
        *,
        cache: Path | None = None,
        revision: str = "main",
        threads: int = 4,
        beam_size: int = 5,
        vad: bool = True,
        radio_vocabulary: bool = False,
    ):
        if threads < 1 or beam_size < 1:
            raise CQCopyError("CPU threads and beam size must be positive.")
        path = resolve_model(model, cache, revision)
        WhisperModel = _local_runtime()
        try:
            # A complete directory + local_files_only prevents model/tokenizer fetching.
            self._model = WhisperModel(
                str(path),
                device="cpu",
                compute_type="int8",
                cpu_threads=threads,
                local_files_only=True,
            )
        except Exception as exc:
            raise CQCopyError(
                f"Cannot load local model {path}: {exc}. Check the speech install "
                "and provision the model again if damaged."
            ) from exc
        self._description = {
            "name": "faster-whisper",
            "version": importlib.metadata.version("faster-whisper"),
            "model": model,
            "model_path": str(path),
            "model_revision": path.name if path.parent.name == "snapshots" else None,
            "device": "cpu",
            "compute_type": "int8",
            "threads": threads,
            "beam_size": beam_size,
            "vad": vad,
            "language": "en",
            "condition_on_previous_text": False,
            "telemetry_disabled": True,
            "radio_vocabulary": radio_vocabulary,
            "prompt": RADIO_PROMPT if radio_vocabulary else None,
            "hotwords": RADIO_HOTWORDS if radio_vocabulary else None,
        }
        self._beam_size, self._vad = beam_size, vad
        self._radio_vocabulary = radio_vocabulary

    def describe(self) -> dict:
        return self._description.copy()

    def transcribe(self, samples: np.ndarray) -> Recognition:
        try:
            segments, _ = self._model.transcribe(
                samples,
                language="en",
                beam_size=self._beam_size,
                temperature=0,
                condition_on_previous_text=False,
                vad_filter=self._vad,
                vad_parameters={"min_silence_duration_ms": 900, "speech_pad_ms": 400},
                word_timestamps=True,
                hallucination_silence_threshold=1.0,
                max_new_tokens=192,
                initial_prompt=RADIO_PROMPT if self._radio_vocabulary else None,
                hotwords=RADIO_HOTWORDS if self._radio_vocabulary else None,
            )
            # Decoding happens while iterating the lazy generator; catch those failures too.
            results = tuple(
                SpeechSegment(
                    float(s.start),
                    float(s.end),
                    s.text,
                    float(s.avg_logprob),
                    float(s.no_speech_prob),
                )
                for s in segments
            )
        except Exception as exc:
            raise CQCopyError(f"Local speech decoding failed: {exc}") from exc
        return Recognition("".join(s.text for s in results).strip(), results)
