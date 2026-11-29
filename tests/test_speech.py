import sys
from types import SimpleNamespace

import numpy as np
import pytest

from cqcopy.errors import CQCopyError
from cqcopy.speech import FasterWhisperEngine, resolve_model, validate_model


def local_model(tmp_path):
    for name in ["config.json", "tokenizer.json", "model.bin"]:
        (tmp_path / name).write_text("fixture")
    return tmp_path


def test_model_resolution_is_strictly_local(monkeypatch, tmp_path):
    path = local_model(tmp_path)
    received = {}

    def snapshot(**kwargs):
        received.update(kwargs)
        return str(path)

    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=snapshot))
    assert resolve_model("tiny.en", cache=tmp_path) == path
    assert received["local_files_only"] is True


def test_partial_or_missing_model_is_actionable(tmp_path):
    with pytest.raises(CQCopyError, match="Incomplete local model"):
        validate_model(tmp_path)


def test_missing_cache_does_not_trigger_download(monkeypatch, tmp_path):
    def snapshot(**kwargs):
        assert kwargs["local_files_only"] is True
        raise FileNotFoundError("not cached")

    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=snapshot))
    with pytest.raises(CQCopyError, match="cqcopy model download"):
        resolve_model("tiny.en", cache=tmp_path)


def test_adapter_loads_local_cpu_model_and_catches_lazy_decode_failures(monkeypatch, tmp_path):
    received = {}
    disabled = []
    monkeypatch.setenv("ORT_DISABLE_TELEMETRY", "1")
    monkeypatch.setitem(
        sys.modules,
        "onnxruntime",
        SimpleNamespace(disable_telemetry_events=lambda: disabled.append(True)),
    )

    class Model:
        def __init__(self, path, **kwargs):
            assert disabled == [True]
            received.update(kwargs)

        def transcribe(self, audio, **kwargs):
            assert kwargs["vad_filter"] is True
            assert kwargs["condition_on_previous_text"] is False

            def broken_generator():
                raise RuntimeError("decode failed while iterating")
                yield  # pragma: no cover

            return broken_generator(), None

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    monkeypatch.setattr("importlib.metadata.version", lambda _: "test")
    engine = FasterWhisperEngine(str(local_model(tmp_path)))
    assert received["device"] == "cpu"
    assert received["local_files_only"] is True
    with pytest.raises(CQCopyError, match="decode failed while iterating"):
        engine.transcribe(np.ones(16000, np.float32))


def test_preimported_runtime_without_telemetry_protection_requires_restart(monkeypatch, tmp_path):
    monkeypatch.delenv("ORT_DISABLE_TELEMETRY", raising=False)
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace())
    with pytest.raises(CQCopyError, match="Restart this process"):
        FasterWhisperEngine(str(local_model(tmp_path)))


def test_telemetry_is_disabled_before_first_native_import(monkeypatch):
    import builtins
    import os

    from cqcopy.speech import _local_runtime

    monkeypatch.delitem(sys.modules, "onnxruntime", raising=False)
    monkeypatch.delenv("ORT_DISABLE_TELEMETRY", raising=False)
    original_import = builtins.__import__
    order = []

    def import_stub(name, *args, **kwargs):
        if name == "onnxruntime":
            assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"
            order.append("import")
            return SimpleNamespace(disable_telemetry_events=lambda: order.append("disable"))
        if name == "faster_whisper":
            assert order == ["import", "disable"]
            return SimpleNamespace(WhisperModel="test-model")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_stub)
    assert _local_runtime() == "test-model"
    # Restore the variable set by the implementation after this isolated test.
    monkeypatch.delenv("ORT_DISABLE_TELEMETRY")
