# v0.1 validation record

Initial baseline: November 28, 2026 (America/Denver). This is an experimental
decoder foundation; real-radio acceptance is still open.

## Automated and local checks

- Core suite: 105 tests pass; two real-engine tests skip unless a model/fixture
  is explicitly provided. These checks do not download anything.
- Optional real-engine suite: local tiny.en recognizes a synthetic W1AW recording
  and rejects digital silence/seeded white noise with Python socket connections
  replaced by errors. Cached decoding also succeeds with `HF_HUB_OFFLINE=1`.
- Ruff lint/format, source distribution and wheel builds pass on Linux/Python 3.12.
- A fresh core-only wheel installation interprets KF6UFO without faster-whisper,
  sounddevice or their optional runtimes installed.
- WAV tests cover native 8/16/44.1/48/96 kHz input, anti-alias filtering, stereo
  selection, silent input, normalization and malformed files.
- Interpreter tests include KF6UFO, W1AW, 3D2USU, 4U1UN, 3DA0RU, variants, joined
  phonetics/digits, portable forms, multiple stations, ambiguous boundaries,
  ordinary speech and incomplete calls.
- Live callback/segmentation/queue/replay behavior is simulated in tests. PortAudio
  is absent on this Linux host; `cqcopy devices` reports an actionable installation
  error. No physical input or USB radio capture was tested.

Runtime privacy: an early benchmark attempt was stopped by automatic approval
review when ONNX Runtime attempted telemetry. The implementation now sets its
documented `ORT_DISABLE_TELEMETRY=1` **before native import**, also calls the API
disable function, and rejects an unsafe preimport. Fresh-process inference tests
and the benchmark below then completed with those controls. Unit tests enforce
the import order. Python connection blocking does not audit native socket calls;
system-call tracing was unavailable because this environment denies ptrace.

## Synthetic comparison

Corpus: ten locally generated WAVs, including six callsign clips containing seven
distinct per-clip expected calls, ordinary speech, five seconds of silence, white
noise and bandlimited noise. Generated with FFmpeg/Flite `slt`, NumPy RNG seed 42.
No upstream radio clips or externally sourced recordings were used.

Each configuration ran sequentially in a fresh process, CPU INT8, four threads,
beam size five, English, Silero VAD enabled, previous-text conditioning disabled.
The same source hashes/labels were used. Full reports record dependency versions,
model revisions, CPU time, memory, individual latencies and transcripts.

| Model / configuration | Exact calls matched | Missed | False detections | Exact clips | Median processing, all clips | Peak process RSS |
| --- | --- | --- | --- | --- | --- | --- |
| tiny.en, raw | 4/7 | 3 | 1 | 7/10 | 388 ms | 358 MB |
| base.en, raw | 3/7 | 4 | 1 | 6/10 | 585 ms | 438 MB |
| tiny.en, raw + radio hints | 6/7 | 1 | 1 | 9/10 | 846 ms | 360 MB |
| base.en, raw + radio hints | 5/7 | 2 | 1 | 8/10 | 1,983 ms | 483 MB |
| base.en, radio DSP + hints | 6/7 | 1 | 0 | 9/10 | 2,132 ms | 489 MB |

The four negative controls produced no callsign in all five configurations. Wrong
strings in positive clips account for the false detections. Medians include fast
negative clips; positive-only medians were 425, 622, 887, 2,452 and 2,368 ms respectively.
This small corpus does not justify a numeric accuracy or latency guarantee.

Observed limitations are substantive: tiny.en sometimes heard “Foxtrot” as
“Fokstrid”; base.en sometimes heard “Kilo” as “Kylo.” Some resulting partial
sequences still resemble another valid callsign. With hints, base.en also generated
repeated vocabulary/number tails after real speech. Raw transcripts are retained,
inference output is bounded, and every candidate requires review. Hints remain an
opt-in experiment. Larger models were not tested and are not assumed to solve this.

These results establish reproducible local execution, expose recognition risks,
and provide a comparison harness. They do **not** measure SSB/FM/satellite reception,
fading, real squelch, overlapping speech or operator hardware.

Reports:

- [tiny.en raw](benchmarks/synthetic-tiny-raw.json)
- [base.en raw](benchmarks/synthetic-base-raw.json)
- [tiny.en with hints](benchmarks/synthetic-tiny-hints.json)
- [base.en with hints](benchmarks/synthetic-base-hints.json)
- [base.en with radio DSP and hints](benchmarks/synthetic-base-radio-hints.json)

Model revisions:

- tiny.en: `0d3d19a32d3338f10357c0889762bd8d64bbdeba`
- base.en: `3d3d5dee26484f91867d81cb899cfcf72b96be6c`

## Platform status

| Environment | Core code/tests | Local speech | Physical capture |
| --- | --- | --- | --- |
| Development Linux x86_64 / Python 3.12.14 | Passed | tiny.en/base.en exercised | Untested; PortAudio absent |
| GitHub Linux/macOS/Windows / Python 3.10 and 3.12 | CI configured; check workflow results | Separate Linux import check only | Untested |
| Jerry's Mac, including Apple Silicon | Host test pending | Host test pending | Host test pending |
| Ubuntu station with IC-7300/IC-9100 | Host test pending | Host test pending | Host test pending |

## Repeat optional engine checks

After explicitly downloading a model and generating the optional synthetic corpus,
substitute the actual local snapshot directory:

```bash
ORT_DISABLE_TELEMETRY=1 HF_HUB_OFFLINE=1 \
  CQCOPY_TEST_MODEL=/absolute/path/to/local/model \
  CQCOPY_TEST_WAV=recordings/synthetic-smoke/w1aw.wav \
  python -m pytest tests/test_local_engine_integration.py -q
```

For the full suite with these two tests enabled, omit the test filename. Model
downloads and synthetic generation are separate steps; the tests never fetch them.

## Acceptance work remaining before UI

1. Acquire an authorized labeled real-radio corpus with positive and negative clips.
2. Test physical capture, onset/pre-roll, weak-speech thresholds and queue loss on
   the Mac and Ubuntu station, and later Windows.
3. Compare raw/DSP, hints, VAD and engines on a held-out corpus. Revisit false
   partial calls and prompt repetition before selecting the operating baseline.
4. Record actual on-air-to-display timing, CPU/RAM and user corrections.
