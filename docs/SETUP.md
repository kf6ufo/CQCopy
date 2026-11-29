# Setup and Git workflow

## macOS

The requested parent is `/Users/jerryjoplin/Documents/GitHub`, giving a checkout at
`/Users/jerryjoplin/Documents/GitHub/CQCopy`. This development session runs on Linux
and cannot create a folder on the Mac. The README's clone commands establish that
checkout and `origin` on the Mac.

Install Python 3.12 if necessary. With existing Homebrew, use `brew install python@3.12`.
Create/activate `.venv` and install extras as shown in the README. sounddevice wheels
normally provide PortAudio on macOS. Allow microphone access for Terminal/the launching
app under System Settings → Privacy & Security → Microphone. Select the radio USB
receive input. CPU INT8 is used; the adapter does not use Apple Metal. Apple Silicon
device behavior and performance need host testing.

## Existing checkout and later pushes

If the directory already exists, preserve its changes and fetch the implementation:

```bash
cd /Users/jerryjoplin/Documents/GitHub/CQCopy
git status
git remote -v
git fetch origin
git switch --track origin/feat/v0.1-decoder
```

If the branch is already local, use `git switch feat/v0.1-decoder`. Commit or resolve
existing changes before switching if Git reports a conflict; do not reset user work.

```bash
git add src tests docs README.md pyproject.toml
git commit -m "Describe the decoder improvement"
git push
```

HTTPS uses the usual Git credential manager. GitHub Desktop can manage authentication.
Do not place tokens in source. After configuring a GitHub SSH key, an alternative is:

```bash
git remote set-url origin git@github.com:kf6ufo/CQCopy.git
```

## Ubuntu/Linux

Use Python 3.10+ and a virtual environment; 3.12 is the initial baseline. Live capture
requires PortAudio (`libportaudio2` on Ubuntu). A system Python may need `python3-venv`.
If the soundfile wheel lacks libsndfile, install the distribution's `libsndfile1`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[speech,live,benchmark]"
```

Confirm the radio input is visible to the logged-in desktop with `cqcopy devices`.

## Windows

Use 64-bit Python 3.12, clone with Git/GitHub Desktop, then run PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[speech,live,benchmark]"
.\.venv\Scripts\cqcopy.exe interpret "Kilo Foxtrot Six Uniform Foxtrot Oscar"
.\.venv\Scripts\cqcopy.exe model download --model tiny.en
.\.venv\Scripts\cqcopy.exe devices
```

Direct `.venv` executables avoid changing PowerShell's execution policy. Check Windows
microphone/app access. Host APIs can expose a radio more than once; choose its input index.

## Provision once, decode offline

`cqcopy model download --model tiny.en` is the explicit network step. The Hub cache
downloads weights/tokenizer/configuration and CQCopy loads the native CPU runtime to
validate readiness. Repeat an interrupted command with the same cache/revision; the
Hub manages completed-file reuse and partial downloads. CQCopy checks required files
and native loading; it does not implement a separate checksum/download protocol.

`cqcopy model status --model tiny.en` checks local files only. Normal decoding requests
local files only. A complete local directory is accepted as `--model /path/to/model`.
ONNX Runtime telemetry is disabled before importing its native runtime; the API switch
is also applied. If another application imported ONNX first without that protection,
restart with `ORT_DISABLE_TELEMETRY=1`. Hub telemetry is disabled before importing it.

| Platform | Default model cache |
| --- | --- |
| macOS | `~/Library/Caches/CQCopy/models` |
| Linux | `${XDG_CACHE_HOME:-~/.cache}/cqcopy/models` |
| Windows | `%LOCALAPPDATA%\CQCopy\models` |

`--cache-dir PATH` or `CQCOPY_MODEL_CACHE` overrides the cache. Use the same location
during provisioning and decoding. `--revision SHA` pins a Hub model revision. JSON
events record resolved snapshot SHAs; external directories have an unknown revision.

| Model | Approximate weights | Purpose |
| --- | --- | --- |
| `tiny.en` | 75 MB | Small initial diagnostic baseline |
| `base.en` | 145 MB | Accuracy/speed comparison |
| `small.en` | 465 MB | Optional comparison; not validated yet |

Dependencies take additional disk space. No GPU, PyTorch, Cactus, DeepFilterNet or
cloud API key is required. If a SOCKS proxy reports missing `socksio`, install it
with `python -m pip install socksio` and retry; the development proxy required it.

## Audio, retention and diagnostics

Channels are zero-based. WAVs average channels unless `--channel` is supplied; choose
one channel if stereo signals cancel. Live input defaults to channel 0 and the device's
reported sample rate. `--sample-rate` selects another supported rate.

The listener holds 30 seconds of raw audio in memory. Save it on stop only by supplying
`--save-last recordings/last30.wav`. No archive is written by default. Direct JSON
output to a file only when desired. Runtime recordings/logs/models are ignored by Git.

Diagnostics use stderr; `--json` events use stdout. Missing models/devices, malformed
WAVs and permission failures return exit code 2. Capture warnings, lost blocks and
skipped waiting clips are counted/reported. Tune the energy gate using `--min-rms`,
`--pre-roll`, `--end-silence` and `--max-seconds`; see design notes for its limitations.
