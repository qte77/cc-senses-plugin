"""STT engine abstraction and implementations."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Protocol

# Progress rows moonshine-voice prints while a line is still changing (without --quiet).
_MOONSHINE_PROGRESS = ("Line started:", "Line text changed:", "Line speakers changed:")
# Messages moonshine-voice itself writes to the same stream as the transcript; prefixes as
# printed by moonshine-voice 0.1.6 (not pinned, so a later release may word them differently).
_MOONSHINE_MESSAGES = (
    "Warning: failed to download alphanumeric spelling model:",
    "Exception in TranscriberEventListener:",
)


class STTEngine(Protocol):
    """Protocol for speech-to-text engines."""

    def transcribe(self, audio_path: str) -> str: ...

    def available(self) -> bool: ...

    @property
    def name(self) -> str: ...


class MoonshineEngine:
    """Moonshine STT engine — 27M params, ~400ms latency, on-device."""

    @property
    def name(self) -> str:
        return "moonshine"

    def available(self) -> bool:
        return shutil.which("moonshine") is not None

    def transcribe(self, audio_path: str) -> str:
        # moonshine-voice prints each finished line to stderr, not stdout (#172). Model download
        # bars (tqdm, with \r) and per-chunk progress rows can share that stream; skip them.
        # Finished lines are bare text, so they cannot be told apart from other output by format:
        # Python warnings are switched off at the source, known messages are skipped by prefix
        # and repeated on our stderr, so a short or empty transcript leaves a trace.
        result = subprocess.run(
            ["moonshine", "transcribe", "--wav-path", audio_path, "--quiet"],
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONWARNINGS": "ignore"},
        )
        # A trailing \r is part of a CRLF line ending; one inside the line marks a progress bar.
        rows = (row.removesuffix("\r") for row in result.stderr.decode().split("\n"))
        lines = [row.strip() for row in rows if "\r" not in row]
        for line in lines:
            if line.startswith(_MOONSHINE_MESSAGES):
                print(f"moonshine: {line}", file=sys.stderr)
        skip = _MOONSHINE_PROGRESS + _MOONSHINE_MESSAGES
        return " ".join(line for line in lines if line and not line.startswith(skip))


class VoskEngine:
    """Vosk STT engine — lightweight offline, ~50MB model."""

    @property
    def name(self) -> str:
        return "vosk"

    def available(self) -> bool:
        return shutil.which("vosk-transcriber") is not None

    def transcribe(self, audio_path: str) -> str:
        result = subprocess.run(
            ["vosk-transcriber", "-i", audio_path],
            check=True,
            capture_output=True,
        )
        return result.stdout.decode().strip()


_ENGINE_TYPES = [MoonshineEngine, VoskEngine]


def resolve_stt_engine(engine_name: str = "auto") -> STTEngine:
    """Resolve an STT engine by name or auto-detect best available (moonshine > vosk)."""
    name_map: dict[str, type[MoonshineEngine] | type[VoskEngine]] = {
        "moonshine": MoonshineEngine,
        "vosk": VoskEngine,
    }
    if engine_name != "auto":
        cls = name_map.get(engine_name)
        if cls is None:
            msg = f"Unknown engine: {engine_name}. Available: {', '.join(name_map)}"
            raise ValueError(msg)
        engine = cls()
        if not engine.available():
            msg = f"Engine '{engine_name}' is not installed"
            raise RuntimeError(msg)
        return engine

    for cls in _ENGINE_TYPES:
        engine = cls()
        if engine.available():
            return engine

    msg = "No STT engine found. Install moonshine or vosk."
    raise RuntimeError(msg)
