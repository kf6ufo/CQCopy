"""Generate optional local synthetic diagnostics; these are not radio benchmarks.

Needs FFmpeg built with the Flite filter. No recordings, model weights or cloud
speech service are downloaded. Generated WAVs remain in ignored recordings/.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SPEECH = [
    ("kf6ufo-nato", "CQ CQ. Kilo Foxtrot Six Uniform Foxtrot Oscar. Calling CQ.", ["KF6UFO"]),
    ("w1aw", "CQ. Whiskey One Alpha Whiskey. Whiskey One Alpha Whiskey.", ["W1AW"]),
    (
        "3d2usu",
        "CQ. Three Delta Two Uniform Sierra Uniform. Three Delta Two Uniform Sierra Uniform.",
        ["3D2USU"],
    ),
    (
        "vk3abc-variants",
        "CQ. Victor Kilo Three America Boston Canada. Victor Kilo Three America Boston Canada.",
        ["VK3ABC"],
    ),
    (
        "two-stations",
        "Whiskey One Alpha Whiskey. This is Kilo Seven Alpha Bravo Charlie.",
        ["W1AW", "K7ABC"],
    ),
    ("kf6ufo-variants", "CQ. Kilo Foxtrot Six United Florida Ontario.", ["KF6UFO"]),
    (
        "ordinary-speech",
        "The weather is clear today. Thank you for the report. You are five nine into Colorado.",
        [],
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("recordings/synthetic-smoke"))
    parser.add_argument("--voice", default="slt", choices=["slt", "kal"])
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        parser.error("Needs FFmpeg with its Flite filter; real WAV input does not need this tool.")
    args.output.mkdir(parents=True, exist_ok=True)
    clips = []
    for name, text, calls in SPEECH:
        with tempfile.TemporaryDirectory(prefix="cqcopy-flite-") as temporary:
            text_path = Path(temporary) / "speech.txt"
            wave_path = Path(temporary) / "speech.wav"
            text_path.write_text(text, encoding="utf-8")
            subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"flite=textfile='{text_path.as_posix()}':voice={args.voice}",
                    "-ar",
                    "48000",
                    str(wave_path),
                ],
                check=True,
            )
            samples, rate = sf.read(wave_path, dtype="float32")
        samples = np.concatenate([np.zeros(round(rate * 0.4)), samples, np.zeros(rate)])
        sf.write(args.output / f"{name}.wav", samples, rate, subtype="PCM_16")
        clips.append(
            {
                "id": name,
                "path": f"{name}.wav",
                "callsigns": calls,
                "reference_transcript": text,
                "kind": "synthetic_speech",
                "provenance": f"Locally synthesized project test text; FFmpeg/Flite {args.voice}.",
            }
        )
    rng, rate = np.random.default_rng(42), 48000
    noise = rng.normal(0, 0.02, rate * 5)
    negatives = {
        "silence": np.zeros(rate * 5),
        "white-noise": noise,
        "bandlimited-noise": sosfilt(
            butter(4, [250, 3000], btype="bandpass", fs=rate, output="sos"), noise
        ),
    }
    for name, samples in negatives.items():
        sf.write(args.output / f"{name}.wav", samples, rate, subtype="PCM_16")
        clips.append(
            {
                "id": name,
                "path": f"{name}.wav",
                "callsigns": [],
                "kind": "synthetic_negative",
                "provenance": "Generated zeros/NumPy RNG seed 42.",
            }
        )
    manifest = {
        "schema_version": 1,
        "description": "Synthetic smoke test; not radio reception.",
        "clips": clips,
    }
    path = args.output / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
