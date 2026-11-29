"""PortAudio capture, bounded work queues, and explicit overload diagnostics."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from queue import Empty, Queue

from cqcopy.audio import Audio
from cqcopy.errors import CQCopyError
from cqcopy.pipeline import decode
from cqcopy.segmentation import EnergySegmenter, RollingBuffer, SegmenterConfig, offer_latest
from cqcopy.speech import SpeechEngine


def _sounddevice():
    try:
        import sounddevice
    except ImportError as exc:
        raise CQCopyError("Install live support: python -m pip install '.[live]'") from exc
    except OSError as exc:
        raise CQCopyError(
            "PortAudio is unavailable. On Ubuntu install libportaudio2; "
            "see docs/SETUP.md for other platforms."
        ) from exc
    return sounddevice


def input_devices() -> list[dict]:
    sd = _sounddevice()
    try:
        devices = sd.query_devices()
        hosts = sd.query_hostapis()
        default = sd.default.device[0]
        return [
            {
                "index": i,
                "name": d["name"],
                "host_api": hosts[d["hostapi"]]["name"],
                "input_channels": d["max_input_channels"],
                "default_sample_rate": d["default_samplerate"],
                "default": i == default,
            }
            for i, d in enumerate(devices)
            if d["max_input_channels"] > 0
        ]
    except Exception as exc:
        raise CQCopyError(
            f"Cannot enumerate audio inputs: {exc}. Check PortAudio/device access."
        ) from exc


def listen(
    engine: SpeechEngine,
    *,
    emit: Callable[[dict], None],
    diagnostic: Callable[[str], None],
    device: str | int | None = None,
    sample_rate: int | None = None,
    channel: int = 0,
    seconds: float | None = None,
    config: SegmenterConfig | None = None,
    preprocessing: str = "raw",
    save_last: Path | None = None,
    frequency_hz: int | None = None,
    mode: str | None = None,
    fuzzy: bool = True,
) -> dict:
    sd = _sounddevice()
    if channel < 0 or (seconds is not None and seconds <= 0):
        raise CQCopyError("Channel must be nonnegative and --seconds must be positive.")
    try:
        device_info = sd.query_devices(device, "input")
        rate = sample_rate or round(device_info["default_samplerate"])
        sd.check_input_settings(
            device=device, channels=channel + 1, samplerate=rate, dtype="float32"
        )
    except Exception as exc:
        raise CQCopyError(
            f"Cannot open input {device!r}: {exc}. Run 'cqcopy devices', select "
            "an input/channel, and check microphone permissions/sample rate."
        ) from exc

    segmenter = EnergySegmenter(rate, config)
    rolling = RollingBuffer(rate * 30)
    capture: Queue = Queue(maxsize=100)  # About 3.2 seconds at the requested 32 ms blocks.
    pending: Queue = Queue(maxsize=1)
    failure: Queue = Queue(maxsize=1)
    stop = threading.Event()
    stats = {
        "capture_blocks_dropped": 0,
        "clips_dropped": 0,
        "portaudio_warnings": 0,
        "decoded_clips": 0,
    }
    captured_samples = 0
    clock_origin: datetime | None = None

    def callback(indata, frames, time_info, status):
        nonlocal captured_samples, clock_origin
        if clock_origin is None:
            # ADC/host timing aligns sample 0 with its capture time, not decode completion.
            age = max(0, time_info.currentTime - time_info.inputBufferAdcTime)
            clock_origin = datetime.now(timezone.utc) - timedelta(seconds=age)
        if status:
            stats["portaudio_warnings"] += 1
        stats["capture_blocks_dropped"] += offer_latest(
            capture, (captured_samples, indata[:, channel].copy())
        )
        captured_samples += frames

    def enqueue(clip):
        if clip is not None:
            stats["clips_dropped"] += offer_latest(pending, clip)

    def worker():
        while not stop.is_set() or not pending.empty():
            try:
                clip = pending.get(timeout=0.1)
            except Empty:
                continue
            try:
                timestamp = (clock_origin or datetime.now(timezone.utc)) + timedelta(
                    seconds=clip.start_sample / rate
                )
                event = decode(
                    Audio(clip.samples, rate),
                    engine,
                    source_id=f"input:{device_info['name']}",
                    preprocessing=preprocessing,
                    timestamp=timestamp,
                    timestamp_reference="capture_start",
                    frequency_hz=frequency_hz,
                    mode=mode,
                    fuzzy=fuzzy,
                )
                event["audio"]["segmentation_end_reason"] = clip.reason
                event["live"] = dict(stats)
                emit(event)
                stats["decoded_clips"] += 1
            except Exception as exc:
                failure.put(exc)
                return

    decoder = threading.Thread(target=worker, name="cqcopy-decode")
    decoder.start()
    diagnostic(
        f"Listening to {device_info['name']} at {rate} Hz, channel {channel}. "
        "Ctrl+C stops; 30 seconds of raw audio retained in memory."
    )
    last_warning = (0, 0, 0)
    last_warning_time = 0.0
    started = time.monotonic()
    try:
        try:
            with sd.InputStream(
                device=device,
                samplerate=rate,
                channels=channel + 1,
                blocksize=max(1, round(rate * 0.032)),
                dtype="float32",
                callback=callback,
            ) as stream:
                while seconds is None or time.monotonic() - started < seconds:
                    if not failure.empty():
                        raise failure.get_nowait()
                    try:
                        offset, block = capture.get(timeout=0.1)
                    except Empty:
                        if not stream.active:
                            raise CQCopyError(
                                "Audio input stopped unexpectedly; reconnect/select "
                                "the device and restart listening."
                            ) from None
                        continue
                    rolling.append(block)
                    enqueue(segmenter.feed(block, offset))
                    warning = tuple(
                        stats[k]
                        for k in ("capture_blocks_dropped", "clips_dropped", "portaudio_warnings")
                    )
                    if warning != last_warning and time.monotonic() - last_warning_time >= 1.0:
                        diagnostic(
                            f"Audio/backlog warning: capture blocks dropped={warning[0]}, "
                            f"waiting clips skipped={warning[1]}, "
                            f"PortAudio status warnings={warning[2]}. "
                            "Try a smaller model/fewer CPU threads or check the input."
                        )
                        last_warning = warning
                        last_warning_time = time.monotonic()
        except KeyboardInterrupt:
            diagnostic("Stopping capture; finishing queued decoding.")
        while not capture.empty():
            offset, block = capture.get_nowait()
            rolling.append(block)
            enqueue(segmenter.feed(block, offset))
        enqueue(segmenter.finish())
    except CQCopyError:
        raise
    except Exception as exc:
        raise CQCopyError(f"Live audio failed: {exc}") from exc
    finally:
        stop.set()
        # Join in short intervals so the console remains interruptible while ASR finishes.
        while decoder.is_alive():
            decoder.join(timeout=0.2)
        if save_last is not None:
            import soundfile as sf

            samples = rolling.samples()
            if len(samples):
                save_last.parent.mkdir(parents=True, exist_ok=True)
                try:
                    sf.write(save_last, samples, rate, subtype="PCM_16")
                except (OSError, RuntimeError) as exc:
                    raise CQCopyError(f"Cannot save raw audio to {save_last}: {exc}") from exc
                diagnostic(
                    f"Saved {len(samples) / rate:.2f}s of raw captured audio to {save_last}."
                )
    if not failure.empty():
        raise CQCopyError(f"Live decoder failed: {failure.get_nowait()}")
    diagnostic(f"Stopped. {stats}")
    return stats
