# Reproducible recognition benchmark

Use authorized WAVs and label every callsign actually spoken, including addressed
stations. Keep synthetic and radio results separate. Include ordinary speech,
incomplete calls, silence and noise to measure false detections.

Create an ignored directory, for example `recordings/ssb-baseline/`, containing
WAVs and this manifest. Paths are relative to the manifest:

```json
{
  "schema_version": 1,
  "description": "Operator-authorized SSB baseline",
  "clips": [
    {
      "id": "cq-kf6ufo",
      "path": "cq-kf6ufo.wav",
      "callsigns": ["KF6UFO"],
      "kind": "ssb",
      "provenance": "Operator recording; permission and sharing scope recorded locally"
    },
    {
      "id": "noise-only",
      "path": "noise.wav",
      "callsigns": [],
      "kind": "noise",
      "provenance": "Operator recording; no intelligible callsign"
    }
  ]
}
```

These filenames/labels are examples, not bundled radio recordings. `provenance`
is required. Empty/invalid manifests fail visibly. A repeated call counts once per
clip. A decoded call does not establish the transmitter's identity.

```bash
cqcopy benchmark recordings/ssb-baseline/manifest.json \
  --model tiny.en --preprocess raw --output logs/tiny-raw.json
cqcopy benchmark recordings/ssb-baseline/manifest.json \
  --model base.en --radio-vocabulary --preprocess raw --output logs/base-hints.json
cqcopy benchmark recordings/ssb-baseline/manifest.json \
  --model base.en --radio-vocabulary --preprocess radio --output logs/base-radio.json
```

Provision models first. Keep revision/thread count/beam size fixed for DSP comparisons.
`--channel` selects a zero-based channel; WAV default is averaging. `--no-vad` and
`--no-fuzzy` enable explicit comparisons. Decoding needs no network once provisioned.

| Metric | Meaning |
| --- | --- |
| Matched callsigns | Exact expected/detected string equality |
| Missed callsigns | Expected string absent from the detected set |
| False detections | Detected string absent from the expected set |
| Exact callsign recall | Matched / (matched + missed); null without positives |
| Callsign precision | Matched / (matched + false); null without detections |
| Exact clip match rate | Fraction of clips with exactly the expected detected set |
| Time to display | Wall time to read WAV, prepare, recognize and interpret |
| Real-time factor | Time to display / audio duration, excluding model load |
| CPU seconds | Process user + system CPU time, including native inference threads |
| Peak process RSS | Whole-process memory sampled every 20 ms; short peaks can be missed |

A wrong call contributes a miss and a false detection. Model loading is timed
separately; overall CPU/memory includes it. Reports contain transcripts, per-clip
scores, WAV SHA256, model snapshot/configuration, dependencies, OS and Python.
Batch latency excludes on-air duration and live end-silence wait. It does not prove
USB/driver behavior.

## Optional synthetic diagnostics

With FFmpeg built with the Flite filter:

```bash
python scripts/generate_smoke_corpus.py
cqcopy benchmark recordings/synthetic-smoke/manifest.json \
  --model tiny.en --output logs/synthetic-tiny.json
```

The generator uses project-authored phonetic sentences, ordinary speech, silence
and NumPy RNG seed 42 for white/bandlimited noise. It does not simulate actual
SSB fading or establish reception accuracy. Generated WAVs stay in an ignored
runtime directory. Flite is a development-only synthesis tool, not a CQCopy receive
feature or runtime dependency. Synthesis can vary between versions: compare hashes.

No MyRadioLog radio clips were copied or used; their recording provenance is not
established for CQCopy. A real-radio acceptance benchmark remains pending.
