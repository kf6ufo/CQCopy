from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from cqcopy import __version__
from cqcopy.errors import CQCopyError
from cqcopy.interpretation import interpret


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cqcopy",
        description=("Local receive-side radio speech and phonetic callsign proof of concept."),
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    interpreter = commands.add_parser(
        "interpret", help="Interpret text without installing an ASR engine"
    )
    interpreter.add_argument("text", nargs="?", help="Text to interpret (otherwise read stdin)")
    interpreter.add_argument("--no-fuzzy", action="store_true")
    interpreter.add_argument("--json", action="store_true")

    devices = commands.add_parser("devices", help="List available receive audio input devices")
    devices.add_argument("--json", action="store_true")

    model = commands.add_parser("model", help="Explicit model download or local-only status")
    model.add_argument("action", choices=["download", "status"])
    _model_arguments(model)

    wav = commands.add_parser("transcribe", help="Decode a WAV file locally")
    wav.add_argument("path", type=Path)
    _decode_arguments(wav)
    wav.add_argument("--json", action="store_true", help="Emit one structured JSON decode event")

    live = commands.add_parser("listen", help="Capture receive audio and decode bounded clips")
    _decode_arguments(live)
    live.add_argument(
        "--device", help="Input device index or unambiguous name; defaults to OS input"
    )
    live.add_argument(
        "--sample-rate", type=int, help="Defaults to the input device's actual native rate"
    )
    live.add_argument("--seconds", type=float, help="Stop after this capture duration")
    live.add_argument("--pre-roll", type=float, default=0.8)
    live.add_argument("--end-silence", type=float, default=0.9)
    live.add_argument("--max-seconds", type=float, default=15.0)
    live.add_argument("--min-rms", type=float, default=0.006)
    live.add_argument(
        "--save-last", type=Path, help="On stop, save the last 30s of raw audio to this WAV"
    )
    live.add_argument(
        "--json", action="store_true", help="Emit JSON lines; diagnostics stay on stderr"
    )

    benchmark = commands.add_parser(
        "benchmark", help="Score explicitly supplied labeled WAV recordings"
    )
    benchmark.add_argument("manifest", type=Path)
    benchmark.add_argument("--output", type=Path, help="Also save the complete JSON report here")
    _decode_arguments(benchmark)
    return parser


def _model_arguments(parser):
    parser.add_argument(
        "--model", default="tiny.en", help="tiny.en (default), base.en, small.en, or local path"
    )
    parser.add_argument("--cache-dir", type=Path, help="CQCopy model cache directory")
    parser.add_argument(
        "--revision", default="main", help="Model Hub revision (recorded resolved SHA)"
    )
    parser.add_argument("--threads", type=int, default=4, help="CPU inference threads (default: 4)")


def _decode_arguments(parser):
    _model_arguments(parser)
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument(
        "--no-vad", action="store_true", help="Disable Silero VAD for explicit comparison"
    )
    parser.add_argument("--preprocess", choices=["raw", "normalize", "radio"], default="raw")
    parser.add_argument(
        "--channel", type=int, help="Zero-based input channel; WAV default averages channels"
    )
    parser.add_argument("--frequency-hz", type=int)
    parser.add_argument("--mode", help="Optional receive mode metadata, e.g. USB or FM")
    parser.add_argument("--no-fuzzy", action="store_true")
    parser.add_argument(
        "--radio-vocabulary",
        action="store_true",
        help="Compare generic radio/phonetic hints (no target callsigns)",
    )


def _engine(args):
    from cqcopy.speech import FasterWhisperEngine

    return FasterWhisperEngine(
        args.model,
        cache=args.cache_dir,
        revision=args.revision,
        threads=args.threads,
        beam_size=args.beam_size,
        vad=not args.no_vad,
        radio_vocabulary=args.radio_vocabulary,
    )


def _print_event(event: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(event, ensure_ascii=False, allow_nan=False), flush=True)
        return
    print(f"[{event['timestamp_utc']}] {event['speech_status'].upper()}")
    print(f"RAW TRANSCRIPT: {event['transcript'] or '(no speech detected)'}")
    candidates = event["callsign_candidates"]
    print("CALLSIGN CANDIDATES: " + (", ".join(c["callsign"] for c in candidates) or "none"))
    for candidate in candidates:
        reasons = "; ".join(candidate["reasons"]) or "exact text/phonetics"
        print(f"  {candidate['callsign']} — review required ({reasons})")
        for mapping in candidate["mapping"]:
            print(f"    {mapping['token']:<15} -> {mapping['characters']} [{mapping['strategy']}]")
    print(flush=True)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "interpret":
            text = args.text if args.text is not None else sys.stdin.read()
            candidates = [asdict(c) for c in interpret(text, fuzzy=not args.no_fuzzy)]
            if args.json:
                print(
                    json.dumps(
                        {"transcript": text, "callsign_candidates": candidates},
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                )
            else:
                _print_event(
                    {
                        "timestamp_utc": "text",
                        "speech_status": "text_input",
                        "transcript": text,
                        "callsign_candidates": candidates,
                    },
                    False,
                )
        elif args.command == "devices":
            from cqcopy.live import input_devices

            devices = input_devices()
            if not devices:
                raise CQCopyError(
                    "No audio input devices found. Connect the radio/interface and "
                    "check OS audio permissions; WAV decoding remains available."
                )
            if args.json:
                print(json.dumps(devices))
            else:
                for d in devices:
                    print(
                        f"{d['index']:3} {'*' if d['default'] else ' '} {d['name']} "
                        f"({d['input_channels']} inputs, {d['default_sample_rate']:g} Hz, "
                        f"{d['host_api']})"
                    )
        elif args.command == "model":
            from cqcopy.speech import MODELS, FasterWhisperEngine, download_model, resolve_model

            if args.action == "download":
                size = MODELS.get(args.model, (None, "unknown size"))[1]
                print(
                    f"Provisioning {args.model} ({size}); progress follows on stderr.",
                    file=sys.stderr,
                )
                path = download_model(args.model, args.cache_dir, args.revision)
                # Validate native runtime and model immediately while setup is explicit.
                engine = FasterWhisperEngine(str(path), threads=args.threads)
                print(
                    json.dumps({"status": "ready", "path": str(path), "engine": engine.describe()})
                )
            else:
                path = resolve_model(args.model, args.cache_dir, args.revision)
                print(
                    json.dumps(
                        {
                            "status": "local_files_present",
                            "path": str(path),
                            "bytes": sum(p.stat().st_size for p in path.iterdir() if p.is_file()),
                        }
                    )
                )
        elif args.command == "transcribe":
            from cqcopy.audio import read_wav
            from cqcopy.pipeline import decode

            audio = read_wav(args.path, args.channel)
            event = decode(
                audio,
                _engine(args),
                source_id=str(args.path),
                preprocessing=args.preprocess,
                frequency_hz=args.frequency_hz,
                mode=args.mode,
                fuzzy=not args.no_fuzzy,
            )
            _print_event(event, args.json)
        elif args.command == "listen":
            from cqcopy.live import listen
            from cqcopy.segmentation import SegmenterConfig

            device = int(args.device) if args.device and args.device.isdecimal() else args.device
            config = SegmenterConfig(
                pre_roll_seconds=args.pre_roll,
                end_silence_seconds=args.end_silence,
                max_seconds=args.max_seconds,
                min_rms=args.min_rms,
            )
            config.validate()
            listen(
                _engine(args),
                emit=lambda e: _print_event(e, args.json),
                diagnostic=lambda s: print(s, file=sys.stderr, flush=True),
                device=device,
                sample_rate=args.sample_rate,
                channel=args.channel or 0,
                seconds=args.seconds,
                config=config,
                preprocessing=args.preprocess,
                save_last=args.save_last,
                frequency_hz=args.frequency_hz,
                mode=args.mode,
                fuzzy=not args.no_fuzzy,
            )
        elif args.command == "benchmark":
            from cqcopy.benchmark import run_benchmark

            report = run_benchmark(
                args.manifest,
                lambda: _engine(args),
                preprocessing=args.preprocess,
                channel=args.channel,
                fuzzy=not args.no_fuzzy,
            )
            rendered = json.dumps(report, indent=2, allow_nan=False) + "\n"
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(rendered, encoding="utf-8")
            print(rendered, end="")
    except (CQCopyError, OSError, ValueError) as exc:
        print(f"cqcopy: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("cqcopy: interrupted", file=sys.stderr)
        return 130
    return 0
