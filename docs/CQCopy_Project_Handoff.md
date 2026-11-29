# CQCopy — Project Handoff

**Date:** November 28, 2026  
**Proposed repository:** `kf6ufo/CQCopy`  
**Project status:** Initial planning; implementation and platform testing have not begun.  
**Tagline:** Making amateur radio voice communications readable.

## 1. Project vision

CQCopy is an open-source, cross-platform, AI-assisted operating companion for amateur radio voice communications. It brings the interactive operating experience of WSJT-X to SSB phone, FM and satellite voice communications by converting received audio into readable text, interpreting spoken phonetics, identifying callsigns and helping the operator manage contacts.

The primary motivation is to make phone operation more approachable for operators who find it difficult to interpret rapidly spoken phonetic callsigns, particularly in weak-signal conditions or during short satellite passes. KF6UFO would like to select a decoded transmission or callsign in much the same way as selecting a decode in WSJT-X, then use existing station software for station information and QSO logging.

**Guiding principle: CQCopy assists the operator. It does not replace the operator.**

CQCopy is not intended to become another full-featured logging application, an autonomous voice QSO system, or a replacement for WSJT-X. Receive-side assistance is the initial scope. No automatic PTT, voice synthesis, radio control or unattended QSO logging is needed for the initial implementation.

## 2. GitHub repository setup

| Setting | Recommended value |
| --- | --- |
| Repository name | `CQCopy` |
| Owner | `kf6ufo` (proposed) |
| Visibility | Public (recommended for open-source development) |
| Add README | Yes |
| `.gitignore` template | Python |
| License | Apache License 2.0 |
| Default branch | `main` |

The project name was reported available on GitHub by the operator. Repository creation and trademark clearance have not been verified.

### GitHub description (350-character maximum)

> CQCopy is a cross-platform, AI-powered amateur radio voice assistant that converts live radio audio into readable text, interprets phonetic alphabets, and identifies callsigns. Inspired by the WSJT-X operating experience, it provides interactive voice decodes, operating assistance, and integration with amateur radio logging tools.

### Suggested README opening

```markdown
# CQCopy

**Making amateur radio voice communications readable.**

An open-source, cross-platform operating assistant bringing the interactive
experience of WSJT-X to amateur radio voice communications.
```

The README should eventually include the project vision, screenshots, operating instructions, platform-specific installation, supported speech engines, integration documentation, roadmap, acknowledgments and third-party attribution. Do not advertise unimplemented features as available.

### Additional `.gitignore` entries

Append appropriate entries to GitHub's standard Python template. The following is a starting point; adjust the runtime directories to match the actual implementation.

```gitignore
# macOS filesystem artifacts
.DS_Store
.AppleDouble
.LSOverride
._*
.Spotlight-V100
.Trashes
.fseventsd
__MACOSX/

# Windows filesystem artifacts
Thumbs.db
Desktop.ini

# Local IDE settings (retain useful shared settings if needed)
.vscode/
.idea/

# CQCopy local runtime files
/models/
/recordings/
/transcripts/
/logs/
/data/
/config.local.json
*.db
*.db-shm
*.db-wal
*.sqlite
*.sqlite3

# Downloaded AI model weights
*.cact
*.onnx
*.safetensors

# Local credentials
.env
.env.*
!.env.example
```

Do not ignore all WAV files: small, licensed or operator-provided audio fixtures should be versionable for repeatable decoder testing. Keep runtime model downloads, private recordings, logs, credentials and secrets outside the repository. If a fixture matches an ignore rule, add a narrow exception rather than broadly allowing runtime data.

## 3. MyRadioLog: reference implementation

Reference: [MyRadioLog by jsammarco](https://github.com/jsammarco/MyRadioLog).

The operator attempted to install MyRadioLog but experienced intermittent download failures and was unable to get it running. Its documented installer and several features are Windows-specific. CQCopy should learn from its useful audio and transcription techniques while avoiding its platform-specific application architecture and heavy mandatory installation path. The exact cause of the installation failure is not established.

The repository review identified a Python audio-processing and recognition pipeline with local Cactus Whistle and faster-whisper engines, speech detection, radio-specific vocabulary, fuzzy phonetic matching, and noise reduction. Its core concepts are relevant to CQCopy; the complete logging application is not necessary.

| MyRadioLog technique | CQCopy direction |
| --- | --- |
| SoundDevice audio capture; mono 48 kHz input resampled to 16 kHz | Use as a starting point; support actual device sample rates |
| Silero VAD and adaptive energy fallback | Evaluate for segmenting noisy radio transmissions |
| 0.8-second pre-roll | Start here to avoid clipping opening phonetics; tune with recordings |
| Silence-based segmentation | Tune for pauses between letters, quick handoffs and weak speech |
| Cactus Whistle (documented ~17 MB weights) | Benchmark as a lightweight local recognition candidate |
| faster-whisper | Benchmark as an alternate recognition engine |
| Radio-specific prompts and hotwords | Adapt for callsigns, phonetics, reports, CQ and satellite terminology |
| Phonetic aliases and fuzzy token matching | Develop a separate, testable callsign interpretation layer |
| Spectral gating and DeepFilterNet3 | Optional preprocessing; compare against raw audio to avoid speech distortion |
| Rolling 30-second audio buffer | Adopt for replay and diagnostic clip capture |
| Bounded transcription queue | Prevent runaway latency; visibly report skipped audio |
| Speaker grouping/recognition | Defer until core recognition is reliable |
| Windows installer, AIOC PTT, TTS and full logger | Do not port in the initial scope |

### Relevant source files

- [`README.md`](https://github.com/jsammarco/MyRadioLog/blob/main/README.md): features, installation, model descriptions and operational limitations.
- [`radiodictator.py`](https://github.com/jsammarco/MyRadioLog/blob/main/radiodictator.py): audio capture, preprocessing, VAD, queues and recognition pipeline.
- [`radiodictator.py`, phonetic decoding section](https://github.com/jsammarco/MyRadioLog/blob/main/radiodictator.py#L175-L513): phonetic dictionaries, aliases, fuzzy matching and callsign extraction.
- [`cactus_speech.py`](https://github.com/jsammarco/MyRadioLog/blob/main/cactus_speech.py): Cactus Whistle integration and model preparation.
- [`requirements.txt`](https://github.com/jsammarco/MyRadioLog/blob/main/requirements.txt): dependency reference, not a dependency list to copy wholesale.
- [`installer.py`](https://github.com/jsammarco/MyRadioLog/blob/main/installer.py): Windows-specific installer; useful for understanding the installation approach, not a cross-platform foundation.
- [`radio_clips/`](https://github.com/jsammarco/MyRadioLog/tree/main/radio_clips): potential test material, subject to verifying recording provenance and redistribution permissions.
- [`LICENSE`](https://github.com/jsammarco/MyRadioLog/blob/main/LICENSE): Apache License 2.0.

These links reference the upstream `main` branch as reviewed during planning. Before adapting actual code, record the exact upstream commit and source files used.

### Licensing and attribution

MyRadioLog is licensed under Apache 2.0. CQCopy should use Apache 2.0 as well, rather than MIT, to simplify potential reuse of source code and retain an explicit patent license. MIT would remain an option for independently authored components, but it would not remove obligations for reused Apache-licensed material.

When copying or modifying upstream code:

- Retain applicable copyright, patent, trademark and attribution notices and provide a copy of Apache 2.0.
- Add prominent notices to modified upstream files indicating changes.
- Preserve applicable upstream NOTICE material if present, as required by the license.
- Maintain a third-party attribution record identifying upstream repository, commit, files and relevant licenses.
- Review the separate licensing and distribution terms of recognition engines, model weights, audio samples and other dependencies. The application license does not automatically cover them.

Credit MyRadioLog for relevant ideas and any adapted implementation. Do not imply endorsement by its author.

## 4. Proposed operating experience

1. Select a receive audio device, such as the USB audio from an IC-9100 or IC-7300.
2. Begin listening to an SSB, FM or satellite voice frequency. Initially the frequency and mode may be entered manually.
3. CQCopy segments incoming radio speech, transcribes it locally and interprets spoken callsigns.
4. Display recent transmissions in a live, time-ordered interface with UTC timestamps, detected callsigns, original recognized text and review indicators.
5. Click a callsign or transmission to copy it, look it up in QRZ, or eventually send the selected station to WSJTX-Dashboard.
6. Replay a recent audio segment when the decode is uncertain, and allow manual callsign correction.
7. Optionally associate received transmissions with an active QSO session.
8. At the end of a QSO, present a review dialog and send a confirmed contact to Wavelog only after operator approval.

### Example decoded traffic (illustrative, not real reception)

| UTC | Detected callsign(s) | Transcript |
| --- | --- | --- |
| 21:14:02 | W1AW | CQ CQ, Whiskey One Alpha Whiskey, calling CQ. |
| 21:14:08 | W1AW, K7ABC | Whiskey One Alpha Whiskey, Kilo Seven Alpha Bravo Charlie. |
| 21:14:15 | K7ABC | K7ABC, you're five nine into Connecticut. |
| 21:14:23 | — | Roger, five seven into Arizona. QSL. |
| 21:14:46 | VK3ABC | Victor Kilo Three America Boston Canada. |

Detected callsigns are not necessarily the identity of the transmitting station. Preserve this distinction, particularly when a station addresses another station. Do not manufacture a callsign for transmissions that contain none. Inferred speaker identity, if implemented later, must remain separate and explicitly uncertain.

### Interface priorities

- A WSJT-X-inspired decode list with clickable callsigns and visually distinguishable tentative results.
- Selectable input devices, receive status, UTC timestamps and an audio level meter.
- Raw transcription retained alongside interpreted callsign candidates.
- Replay of recent received audio, easy corrections and keyboard-friendly operation.
- Clear recognition engine, model download and processing/backlog status.
- Optional filtering and QSO session selection, later.
- A training mode, later, that highlights the spoken phonetics and corresponding callsign characters during audio replay.

## 5. Proposed technical architecture

Favor a Python backend with a locally hosted browser interface, following the successful WSJTX-Dashboard pattern. The browser is the interface, not the audio processing engine. A local service captures radio audio directly from the operating system and performs recognition on the host.

```mermaid
flowchart TD
    A[Radio USB audio or WAV file] --> B[Audio capture and rolling buffer]
    B --> C[Resampling, optional DSP and VAD]
    C --> D[Pluggable local speech recognition engine]
    D --> E[Phonetic and callsign interpretation]
    E --> F[Structured decode events]
    F --> G[FastAPI and WebSocket interface]
    G --> H[Interactive browser UI]
    H --> I[Optional WSJTX-Dashboard integration]
    H --> J[Operator-confirmed Wavelog integration]
```

| Component | Initial proposal |
| --- | --- |
| Language | Python; select a version after checking dependencies on all three OS families |
| Audio I/O | `sounddevice` / PortAudio |
| DSP | NumPy, SciPy |
| VAD | Silero VAD with a lightweight fallback, subject to testing |
| Recognition | Pluggable adapters for local speech engines |
| Engine candidates | Cactus Whistle and faster-whisper; consider whisper.cpp or another local backend if useful for Apple Silicon |
| Callsign interpretation | Independent Python module with deterministic tests |
| Web backend (later) | FastAPI |
| Live UI updates (later) | WebSockets |
| Frontend (later) | HTML, CSS and JavaScript; keep dependencies modest |
| Persistence (later) | SQLite for preferences, session data and optional transcription history |
| Station integration (later) | UDP and/or a documented event API; Wavelog API for confirmed contacts |
| Platforms | Windows, macOS (including Apple Silicon) and Linux (Ubuntu initially) |

These are proposed choices, not proven platform compatibility or final dependency commitments. GPU acceleration should be optional; CPU operation should be evaluated on representative hardware. faster-whisper's CUDA path is not an Apple Metal backend. Verify the availability of native runtimes and model licenses on each supported platform before committing to an engine.

### Suggested source organization

```text
CQCopy/
  README.md
  LICENSE
  pyproject.toml
  .gitignore
  src/
    cqcopy/
      __init__.py
      cli.py
      audio/
      speech/
      interpretation/
      events/
      integrations/      # later
      web/               # later
  tests/
    fixtures/
  docs/
```

Keep modules separate so audio capture, speech recognition, phonetic interpretation and integration can be developed and tested independently. Use only the directories needed for the current milestone; do not scaffold a large empty application unnecessarily.

### Decode event concept

Use a structured internal representation that can eventually be shared by the CLI, browser and integration adapters. A possible event includes:

```json
{
  "schema_version": 1,
  "event_type": "voice_decode",
  "timestamp_utc": "2026-11-28T21:14:02Z",
  "source_id": "radio-1",
  "frequency_hz": 14250000,
  "mode": "USB",
  "transcript": "CQ CQ, Whiskey One Alpha Whiskey, calling CQ.",
  "callsign_candidates": [
    {"callsign": "W1AW", "review_required": false}
  ],
  "engine": "example-engine",
  "audio_segment_id": "example-001"
}
```

This is an illustrative schema, not an existing protocol. Allow unknown frequency/mode, multiple candidates and no callsign. Keep engine confidence separate from callsign interpretation confidence; do not treat arbitrary scores from different recognition engines as calibrated probabilities. Preserve raw recognized text even when a candidate is corrected or rejected.

## 6. First milestone: CLI proof of concept (v0.1)

**Start with the decoder, not the web interface.** Recognition on actual amateur radio audio is the central technical risk. Establish a small reproducible baseline before investing in GUI design, packaging or integration.

### Development directions

1. Inspect MyRadioLog's relevant routines and dependencies. Decide which ideas to implement independently and which, if any, to adapt with attribution.
2. Establish the Python package and a minimal CLI with clear setup instructions. Keep the first installation lightweight; avoid requiring every optional ML package.
3. Implement WAV-file ingestion first so recognition can be reproduced and benchmarked without a connected radio.
4. Implement audio normalization and resampling suitable for the selected speech engine. Preserve an unprocessed audio path for comparison.
5. Implement one local recognition adapter, with a second engine adapter as a follow-up comparison. Support explicit model provisioning and useful errors when models are missing.
6. Create a small independent phonetic interpreter and unit tests, including standard and nonstandard phonetics, spoken numbers and uncertain candidates. Basic interpretation may begin in v0.1 to validate the core idea; fuller interpretation belongs to v0.2.
7. Add live audio device enumeration and capture. Add VAD, configurable pre-roll and silence thresholds, plus a bounded queue and clear diagnostic output.
8. Run the same recordings through each available engine and preprocessing option. Document recognition accuracy, latency and resource use; test live capture on available Windows, macOS and Linux hosts.
9. Record findings and only then choose the default engine and proceed toward the interactive UI.

### Illustrative CLI output

```text
[21:14:02 UTC] RX AUDIO DETECTED

RAW TRANSCRIPT:
Kilo Foxtrot Six United Florida Ontario

INTERPRETED CALLSIGN:
KF6UFO

PHONETIC MAPPING:
KILO       -> K
FOXTROT    -> F
SIX        -> 6
UNITED     -> U
FLORIDA    -> F
ONTARIO    -> O
```

### Phonetic interpretation requirements

- Recognize standard NATO phonetics, common ham variants and numbers such as niner.
- Support plain letters, mixed compact/spelled callsigns, and international callsign structures including digit-leading prefixes and portable suffixes where appropriate.
- Treat nonstandard words as phonetic evidence only in plausible callsign contexts; ordinary conversation must not be converted indiscriminately into callsigns.
- Use exact matches before fuzzy matching, and require stronger context for ambiguous substitutions. Return alternatives or a review flag rather than confidently guessing.
- Do not blindly reuse MyRadioLog's simplified US-style callsign regular expression for international DX.
- Optional callsign-directory validation can help rank results later, but a missing lookup must not automatically invalidate a real callsign.

### Initial acceptance criteria

- The CLI can list audio devices, select an input and process a WAV file or live audio on a supported development host.
- At least one local recognition engine works after an explicit setup/download step without needing internet access for normal decoding.
- The CLI emits UTC timestamps, raw transcripts and candidate callsigns where available, and does not fabricate candidates on silence.
- Tests cover `KF6UFO`, `W1AW`, digit-leading international callsigns, nonstandard phonetics, multiple callsigns in one transmission, ordinary speech, incomplete callsigns and silence/noise cases.
- Decoder errors, missing audio devices, model provisioning failures and queue overload are visible and actionable rather than silently ignored.
- A repeatable benchmark uses a small labeled collection of authorized amateur radio recordings and reports exact callsign match rate, missed callsigns, false detections, time to display and CPU/RAM usage. Record the engine, model, platform and preprocessing configuration for each run.
- Document what has actually been tested on each operating system. Unsupported or untested configurations must be identified as such.
- No automatic transmissions, QSO logging or external station software changes occur in this milestone.

Do not set a numeric accuracy or latency guarantee until baseline measurements exist. The aim is a useful, fast, trustworthy operating aid, not perfect transcription under every signal condition.

## 7. Installation and reliability principles

The installation experience is a major reason for creating CQCopy. Avoid treating a long chain of large downloads as an opaque mandatory step.

- Use a minimal core install and optional extras or separately installed adapters for speech engines and enhanced DSP.
- Provide clear platform-specific instructions, including system audio dependencies and microphone permissions where applicable.
- Separate software installation from model provisioning; identify model size, download progress, cache location and status.
- Support retry/resume where the upstream download mechanism permits, verify downloaded files where checksums are available, and avoid replacing working cached models with partial downloads.
- Once dependencies and models are provisioned, normal recognition should operate offline. Internet-connected QRZ or other integrations remain optional.
- Keep the default listener local-only (loopback), with no cloud audio upload and no credentials in source control. If remote access is added later, design appropriate authentication and transport protection.
- Keep recordings and transcript retention under operator control. A rolling in-memory buffer need not become a permanent archive.
- Later, test installers or distribution packages on Windows, Linux and macOS through a build/test matrix. Do not promise native support before validation.

## 8. Integration direction (later milestones)

### WSJTX-Dashboard

Existing project: [WSJTX-Dashboard](https://github.com/kf6ufo/WSJTX-Dashboard) (repository path to verify before integration).

The desired behavior is to click a decoded callsign in CQCopy and have the existing dashboard show station information, QRZ biography and worked-before/QSO history where available. This is particularly useful for SSB DX and short satellite passes.

Investigate WSJT-X UDP compatibility and the dashboard's existing event handling before choosing the transport. A dedicated voice-decode event or a small extension to the dashboard may be preferable to emulating a WSJT-X digital decode. Do not mislabel SSB/FM speech as FT8 or use packets that unintentionally trigger digital transmit/control behavior. Preserve frequency, mode, source identity, timestamps and candidate uncertainty. Keep interoperability optional and configurable.

### Wavelog

Reference: [Wavelog](https://github.com/wavelog/wavelog).

Wavelog remains the authoritative QSO log. CQCopy should not replicate it. Later, support a manually selected QSO session, editable station information and a confirmation dialog before submitting a contact via an appropriate documented Wavelog interface. The final ADIF mode should reflect actual operation (e.g. SSB or FM), not the speech recognition mechanism. Satellite contacts may require additional satellite-specific metadata. Validate the current API and station configuration when implementing this feature. Avoid duplicate submissions and keep credentials local.

## 9. Provisional development roadmap

| Milestone | Scope |
| --- | --- |
| v0.1 | Minimal CLI, WAV and live audio capture, local transcription and basic decoding benchmark |
| v0.2 | More robust phonetic interpretation, international callsigns and candidate ranking |
| v0.3 | WSJT-X-inspired interactive local browser interface |
| v0.4 | Audio replay, processing refinements and confidence/review improvements |
| v0.5 | Optional WSJTX-Dashboard integration |
| v0.6 | QSO session management and operator-confirmed Wavelog integration |
| v0.7 | Phonetic alphabet training and replay assistance |
| v0.8 | Cross-platform packaging and installation improvements |
| v1.0 | First stable public release, after validation |

This roadmap is flexible. Basic cross-platform tests, licensing and reliable model setup begin early, not at v0.8. Prioritize the core recognition risk over adding features.

## 10. Initial instructions for the project assistant

Use this handoff as the starting context for CQCopy. First, inspect the newly created repository and its existing README, license and ignore rules if access is available. Preserve existing user work. Review the relevant MyRadioLog techniques and record the upstream revision before reusing source code.

Prepare a focused plan for v0.1 and implement the smallest testable proof of concept when instructed. Begin with reproducible WAV input, a local speech recognition adapter, and a simple testable phonetic decoder; then add live capture and benchmark the pipeline. Prefer incremental changes and meaningful tests over broad scaffolding. Maintain a short record of design decisions, test results and open issues in the repository documentation.

Do not create a new logger, prematurely build a complex GUI, add automatic radio transmission, introduce mandatory cloud services, or modify WSJTX-Dashboard or Wavelog without a separate request. Do not claim the engines, packages or integrations work until tested.

### Open decisions to resolve through evidence

- Which recognition engine and model provides the best callsign accuracy and speed on actual weak/noisy SSB and satellite audio?
- Which preprocessing and VAD settings help without removing quiet speech or splitting phonetic sequences?
- Which Python version and native runtime combination is practical across Windows, Linux and Apple Silicon macOS?
- What callsign confidence/review strategy best balances missed calls and false positives?
- Which optional integration event protocol will best fit the existing dashboard without confusing analog and digital traffic?
- What audio fixtures can be collected, shared and used for regression testing with appropriate rights?

The first four are immediate prototype questions. Integration protocol and feature expansion can wait until there is a reliable recognition baseline.

---

**Core idea:** WSJT-X makes digital signals readable. CQCopy makes voice signals readable.
