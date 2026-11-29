import json
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

from cqcopy.benchmark import load_manifest, run_benchmark, score
from cqcopy.cli import main
from cqcopy.errors import CQCopyError
from cqcopy.speech import Recognition


def test_text_only_command_is_usable_without_loading_optional_engines():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from cqcopy.cli import main; "
                "assert main(['interpret', "
                "'Kilo Foxtrot Six Uniform Foxtrot Oscar', '--json']) == 0; "
                "assert 'faster_whisper' not in sys.modules; "
                "assert 'sounddevice' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["callsign_candidates"][0]["callsign"] == "KF6UFO"


def test_missing_wav_returns_clear_error_without_traceback(tmp_path, capsys):
    assert main(["transcribe", str(tmp_path / "absent.wav")]) == 2
    assert "Cannot read WAV" in capsys.readouterr().err


def test_benchmark_counts_wrong_calls_as_miss_and_false_detection():
    result = score(["KF6UFO"], ["KF6UFP"])
    assert result["matched"] == []
    assert result["missed"] == ["KF6UFO"]
    assert result["false_detections"] == ["KF6UFP"]
    assert not result["exact_clip_match"]


def test_benchmark_records_negatives_and_measures_resources(tmp_path):
    pytest.importorskip("psutil")

    class Engine:
        def describe(self):
            return {"name": "test-double"}

        def transcribe(self, samples):
            return Recognition("W1AW")

    sf.write(tmp_path / "positive.wav", np.ones(1600) * 0.1, 16000)
    sf.write(tmp_path / "silence.wav", np.zeros(1600), 16000)
    manifest = {
        "schema_version": 1,
        "clips": [
            {"id": "positive", "path": "positive.wav", "callsigns": ["W1AW"], "provenance": "test"},
            {"id": "negative", "path": "silence.wav", "callsigns": [], "provenance": "test"},
        ],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    report = run_benchmark(path, Engine)
    assert report["summary"]["exact_callsign_recall"] == 1
    assert report["summary"]["exact_clip_match_rate"] == 1
    assert report["summary"]["false_detections"] == 0
    assert report["peak_process_rss_mb_sampled"] > 0
    assert len(report["clips"][0]["sha256"]) == 64
    assert report["model_load_seconds"] >= 0


@pytest.mark.parametrize(
    "manifest",
    [
        {},
        {"schema_version": 1, "clips": []},
        {"schema_version": 1, "clips": [{"id": "x", "path": "clip.wav", "callsigns": []}]},
        {
            "schema_version": 1,
            "clips": [
                {"id": "x", "path": "clip.wav", "callsigns": ["not a call"], "provenance": "test"}
            ],
        },
    ],
)
def test_malformed_benchmark_inputs_are_rejected(tmp_path, manifest):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(manifest))
    with pytest.raises(CQCopyError):
        load_manifest(path)
