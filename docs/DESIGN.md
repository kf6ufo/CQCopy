# v0.1 architecture and decisions

Date: November 28, 2026. Foundation: [project handoff](CQCopy_Project_Handoff.md).

| Module | Responsibility |
| --- | --- |
| `audio.py` | WAV/channel input, float mono, anti-aliased resampling and selectable DSP |
| `speech.py` | Engine protocol, explicit provisioning, local model lookup and recognition |
| `interpretation.py` | International structures, exact/variant/fuzzy phonetic evidence |
| `pipeline.py` | Audio → recognition → interpretation → structured event |
| `segmentation.py` | Rolling buffer, adaptive-energy segmentation and queue replacement |
| `live.py` | PortAudio callback, main segmentation loop and serial inference thread |
| `benchmark.py` | Labeled WAV scoring, processing latency and CPU/memory measurement |
| `cli.py` | Commands and human/JSON output |

The event dictionary and `SpeechEngine` protocol support future adapters/UI without
adding empty web or integration scaffolding.

## Recognition baseline

The first adapter uses faster-whisper, English CPU INT8, four threads and beam size
five. `tiny.en` is the smallest setup baseline, not an accuracy recommendation.
`base.en`/`small.en` can be provisioned separately. ML/live dependencies are extras.

Silero VAD uses faster-whisper's packaged ONNX asset. Normal recognition loads a
complete model directory with `local_files_only=True`. Download and offline lookup
use identical filters, avoiding newer Hub versions requiring ancillary repository
files that the application does not need. No model/tokenizer fetch occurs in decoding.

ONNX telemetry is disabled with `ORT_DISABLE_TELEMETRY=1` before native import and
with `disable_telemetry_events()` afterward. The early environment setting matters:
the API alone can be too late for initialization telemetry. If an unsafe preimport
is detected, CQCopy requests a fresh process. See ONNX Runtime's distributed
`Privacy.md` and [upstream privacy documentation](https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md).
Hub usage telemetry is disabled before Hub import.

Previous-transcript conditioning is disabled to limit accumulated repetition.
`--radio-vocabulary` compares a generic radio prompt and phonetic hotwords; it never
includes expected callsigns. Native log-probability/no-speech scores remain separate
from interpretation evidence. Neither becomes a calibrated callsign probability.

Cactus Whistle remains a later comparison candidate; its native provisioning path
has not been ported or benchmarked. PyTorch, neural denoisers and speaker recognition
are not needed for this baseline.

## Interpretation

Exact standard phonetics and numbers precede variants/fuzzy matching. Fuzzy tokens
must be alphabetic and at least four letters, meet similarity >= 0.86 and a distinct
character margin >= 0.07, and appear in strong phonetic/callsign context. At most one
fuzzy token and one ambiguous number are allowed per candidate. These are heuristics.
Variants need an explicit callsign cue or at least two standard phonetic words.
Joined standard forms such as `Delta2` preserve every digit.

Parsing consumes complete mapped runs, covers common digit-leading and portable
forms, and does not scan arbitrary character substrings for shorter calls. Multiple
calls are ordered as heard. Undelimited sequences can have several valid station
boundaries; common short prefixes rank first and alternative splits appear in review
reasons. No allocation directory is consulted and no transmitter identity is inferred.

Explicit compact calls are retained even amid unparsed prose. Original transcript,
token offsets and mappings remain available. All candidates require operator review,
including exact text/phonetic mappings. An incomplete transmission can resemble a
shorter real call; replay and review remain necessary.

## Audio and live behavior

`raw` performs mono/channel selection, float clamping and anti-aliased 16 kHz
resampling. `normalize` caps added gain at 12 dB. `radio` additionally applies a
250–3000 Hz fourth-order bandpass. Digital silence is never amplified into speech.
Neither DSP path is assumed superior; compare identical source WAVs.

The callback copies audio into a bounded capture queue. The main loop segments it;
one inference thread has a current clip and at most one waiting clip. New work
replaces the oldest waiting clip and reports the skip. Capture gaps reset segmentation
so unrelated audio is not joined. A 30-second raw memory buffer is saved only on request.

Starting settings: 0.8 s pre-roll, 0.9 s silence, 0.22 s voiced-energy minimum,
15 s maximum clip, RMS threshold 0.006. The adaptive-energy gate is a fallback,
not a trained speech classifier. Noise can trigger bounded clips and weak voice can
fall below threshold. Silero subsequently gates recognition. Real reception must guide
thresholds and a possible streaming VAD upgrade.

WAV event timestamps explicitly refer to processing start; live timestamps refer to
sample capture. ASR offsets are relative to the clip. Benchmark time to display
excludes on-air duration, live end-silence delay and model startup.

## Next acceptance work

1. Collect authorized labeled SSB/FM/satellite clips with weak speech, quick handoffs,
   squelch tails, incomplete phonetics, overlapping stations and ordinary speech.
2. Test USB device selection/capture on the Mac and Ubuntu station.
3. Compare models, hints, DSP and VAD on a held-out set, including audio loss/latency.
4. Choose the first operating configuration from that evidence before UI work.
