# Third-party reference and dependencies

## MyRadioLog

- Repository: https://github.com/jsammarco/MyRadioLog
- Author: Joseph Sammarco / jsammarco
- Revision reviewed: `3fc5fbb39c9ea60d30b6be6bc2ce28c3ccb065f3`
- Review date: November 28, 2026
- License: Apache 2.0, as identified in that revision's `LICENSE`.
- Inspected: `README.md`, `requirements.txt`, `cactus_speech.py`, `LICENSE`, and
  `radiodictator.py` configuration, phonetic/callsign section and audio/worker
  organization. The root tree had no NOTICE file.

This reference informed pre-roll, bounded queues, rolling raw audio, local speech
and an independent phonetic layer. CQCopy is newly authored: no upstream source
files/excerpts, native binaries, installers, weights or audio clips are vendored.
NATO/number words are standard alphabet data. Acknowledgment does not imply endorsement.

The US-shaped regex/broad substring extraction were not carried over. CQCopy tests
international forms, retains token evidence and marks alternative station boundaries.
Windows UI/PTT/TTS, speaker recognition, logging and neural denoisers are outside v0.1.

If source is adapted later, record exact revision/files, retain applicable notices
and attribution, mark modifications, and preserve applicable upstream NOTICE material.

## Separately installed components

CQCopy's Apache 2.0 license covers this project's code. Packages/models retain
their own terms. No model weights are distributed with the repository.

| Component | Primary source | Use |
| --- | --- | --- |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | Optional CPU recognizer; MIT |
| CTranslate2 | https://github.com/OpenNMT/CTranslate2 | Native inference; MIT |
| Whisper / converted models | https://github.com/openai/whisper and https://huggingface.co/Systran | Explicit model downloads; reviewed tiny.en/base.en cards identify MIT |
| Silero VAD | https://github.com/snakers4/silero-vad | Packaged speech detector; MIT |
| ONNX Runtime | https://onnxruntime.ai/ | VAD inference; telemetry disabled before import |
| Hugging Face Hub | https://huggingface.co/docs/huggingface_hub/guides/download | Model/cache management |
| NumPy / SciPy | https://numpy.org/ and https://scipy.org/ | Arrays, resampling and filtering |
| soundfile | https://python-soundfile.readthedocs.io/ | WAV I/O |
| sounddevice / PortAudio | https://python-sounddevice.readthedocs.io/ | Optional receive capture |
| psutil | https://psutil.readthedocs.io/ | Optional resource measurement |
| FFmpeg / Flite | https://ffmpeg.org/ and https://github.com/festvox/flite | Optional synthetic diagnostics only |

Installed distributions supply their license files and transitive dependencies.
Cactus/Needle is a future candidate, not an installed/tested v0.1 adapter. Review
actual chosen versions/models when preparing distribution packages.
