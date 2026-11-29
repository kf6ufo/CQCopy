# CQCopy

**Making amateur radio voice communications readable.**

CQCopy is an experimental receive-side companion for SSB, FM and satellite voice
operation. Its goal is to make a voice callsign as approachable as a WSJT-X decode.

The **v0.1 command-line proof of concept** processes WAV files or an audio input,
transcribes locally, and interprets phonetic callsigns. All candidates require
operator review. Radio accuracy and physical-device support are still being evaluated.
The browser interface and station integrations are later milestones.

## Available in this prototype

- Text-only interpretation: NATO, common ham variants, numbers, mixed spelled/compact
  calls, international prefixes, portable forms and token-by-token review evidence.
- WAV input, channel selection, mono conversion and anti-aliased 16 kHz resampling.
- A raw path plus optional normalization and radio bandpass comparison paths.
- Optional faster-whisper CPU/INT8 recognition with Silero speech detection.
- Explicit model downloads; normal decoding loads local files. Runtime telemetry is disabled.
- Input enumeration and live capture with pre-roll, silence segmentation, a 30-second
  memory buffer and bounded queues that report discarded audio.
- UTC decode events with original transcripts and candidate review reasons.
- Labeled-WAV benchmarks for exact callsign matches, misses, false detections,
  processing latency, CPU time and sampled process memory.

Detected callsigns do not establish the transmitting station's identity. CQCopy does
not key a radio or submit QSOs.

## Start here

Use **Python 3.12** for the first development baseline. Python 3.10+ is declared;
automated core checks target 3.10 and 3.12 on Linux, macOS and Windows. Physical
audio/USB behavior requires host testing.

The initial implementation is on `feat/v0.1-decoder` while its draft PR is reviewed.
On Jerry's Mac:

```bash
mkdir -p /Users/jerryjoplin/Documents/GitHub
cd /Users/jerryjoplin/Documents/GitHub
git clone --branch feat/v0.1-decoder https://github.com/kf6ufo/CQCopy.git
cd CQCopy
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[speech,live,benchmark]"
```

Git sets `origin` during cloning. Use GitHub Desktop, SSH or your usual Git credential
manager for pushes. See [setup instructions](docs/SETUP.md) if the folder already
exists, Python is missing, or you use Linux/Windows.

Try interpretation immediately, without a model:

```bash
cqcopy interpret "Kilo Foxtrot Six United Florida Ontario"
```

Provision a small model explicitly, then decode locally:

```bash
cqcopy model download --model tiny.en
cqcopy transcribe /path/to/received.wav --json
cqcopy devices
cqcopy listen --device 2 --channel 0
```

Replace `2` with an input index from `cqcopy devices`. `tiny.en` has about 75 MB of
weights plus tokenizer/configuration files; native inference dependencies also use
disk space. The core install (`python -m pip install -e .`) omits ML/live packages.

Compare a larger model and generic radio vocabulary hints:

```bash
cqcopy model download --model base.en
cqcopy transcribe /path/to/received.wav --model base.en --radio-vocabulary --json
```

Hints contain generic phonetics/radio vocabulary, never an expected callsign.
`--preprocess raw` is the default; `normalize` and `radio` are explicit alternatives.
No model/configuration is yet selected as the best choice for real reception.

## Evidence and next work

Read [validation results](docs/VALIDATION.md) for measurements and limitations.
Synthetic diagnostics are separate from radio reception. The next acceptance step
is an authorized labeled SSB/FM/satellite corpus and an IC-7300/IC-9100 capture test
on Jerry's Mac and Ubuntu station.

- [Setup and Git workflow](docs/SETUP.md)
- [Benchmark instructions](docs/BENCHMARK.md)
- [Architecture and decisions](docs/DESIGN.md)
- [Original handoff](docs/CQCopy_Project_Handoff.md)
- [Reference review and attribution](THIRD_PARTY.md)

## Development

```bash
python -m pip install -e ".[dev,benchmark]"
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
python -m build
```

Standard tests download no models and use no physical audio devices. Optional
local-engine tests are described in the validation notes.

Licensed under [Apache 2.0](LICENSE). Engines and weights retain their own licenses.
MyRadioLog by jsammarco provided useful reference ideas; see [THIRD_PARTY.md](THIRD_PARTY.md).
