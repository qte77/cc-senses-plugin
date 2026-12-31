"""Tests for cc_stt.engine — TDD RED phase."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from cc_stt.engine import (
    MoonshineEngine,
    STTEngine,
    VoskEngine,
    resolve_stt_engine,
)


class TestSTTEngineProtocol:
    def test_protocol_has_required_methods(self, tmp_path: Path) -> None:
        """STTEngine protocol requires transcribe, available, and name."""

        class FakeEngine:
            @property
            def name(self) -> str:
                return "fake"

            def available(self) -> bool:
                return True

            def transcribe(self, audio_path: str) -> str:
                return "hello"

        engine: STTEngine = FakeEngine()
        assert engine.name == "fake"
        assert engine.available() is True
        assert engine.transcribe(str(tmp_path / "test.wav")) == "hello"


class TestMoonshineEngine:
    def test_name(self) -> None:
        assert MoonshineEngine().name == "moonshine"

    @patch("shutil.which", return_value="/usr/bin/moonshine")
    def test_available_when_installed(self, mock_which: object) -> None:
        assert MoonshineEngine().available() is True

    @patch("shutil.which", return_value=None)
    def test_unavailable_when_missing(self, mock_which: object) -> None:
        assert MoonshineEngine().available() is False

    @patch("subprocess.run")
    def test_transcribe_calls_transcribe_subcommand(
        self, mock_run: MagicMock, tmp_path: Path
    ) -> None:
        """moonshine-voice takes the file via `transcribe --wav-path`, not as a bare argument (#172)."""
        mock_run.return_value = MagicMock(stdout=b"", stderr=b"hello world\n", returncode=0)
        wav = str(tmp_path / "test.wav")
        MoonshineEngine().transcribe(wav)
        cmd = mock_run.call_args[0][0]
        assert cmd == ["moonshine", "transcribe", "--wav-path", wav, "--quiet"]

    @patch("subprocess.run")
    def test_transcribe_reads_lines_from_stderr(self, mock_run: MagicMock, tmp_path: Path) -> None:
        """The CLI prints each finished line to stderr; they join into one prompt line (#172)."""
        mock_run.return_value = MagicMock(
            stdout=b"",
            stderr=b"It was the best of times.\nIt was the worst of times.\n",
            returncode=0,
        )
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        assert result == "It was the best of times. It was the worst of times."

    @patch("subprocess.run")
    def test_transcribe_skips_line_progress_rows(self, mock_run: MagicMock, tmp_path: Path) -> None:
        """Without --quiet the CLI also prints per-chunk progress rows; only finished lines count."""
        stderr = (
            b"Line started: \nLine text changed: hello\nLine text changed: hello world\n"
            b"Line speakers changed: [] hello world\nhello world\n"
        )
        mock_run.return_value = MagicMock(stdout=b"", stderr=stderr, returncode=0)
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        assert result == "hello world"

    @patch("subprocess.run")
    def test_transcribe_skips_model_download_progress(
        self, mock_run: MagicMock, tmp_path: Path
    ) -> None:
        """On the first run the model download bars share stderr with the transcript."""
        progress = b"\rencoder.ort:   0%|          | 0.00/90.3M\rencoder.ort: 100%|##########| 90.3M/90.3M\n"
        mock_run.return_value = MagicMock(
            stdout=b"", stderr=progress + b"hello world\n", returncode=0
        )
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        assert result == "hello world"

    @patch("subprocess.run")
    def test_transcribe_accepts_crlf_output(self, mock_run: MagicMock, tmp_path: Path) -> None:
        """A trailing CR is a line ending, not a progress bar (#199)."""
        stderr = b"\r 50%|#####     |\r100%|##########|\r\nhello world\r\nsecond line\r\n"
        mock_run.return_value = MagicMock(stdout=b"", stderr=stderr, returncode=0)
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        assert result == "hello world second line"

    @patch("subprocess.run")
    def test_transcribe_reports_skipped_messages_on_stderr(
        self, mock_run: MagicMock, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A skipped moonshine-voice message leaves a trace on our stderr, so a short transcript is explainable."""
        stderr = (
            b"Line started: \n"
            b"Exception in TranscriberEventListener: boom\n"
            b"Warning: failed to download alphanumeric spelling model: offline\n"
            b"hello world\n"
        )
        mock_run.return_value = MagicMock(stdout=b"", stderr=stderr, returncode=0)
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        err = capsys.readouterr().err
        assert result == "hello world"
        assert "Exception in TranscriberEventListener: boom" in err
        assert "Warning: failed to download alphanumeric spelling model: offline" in err
        assert "Line started:" not in err
        assert "hello world" not in err

    def test_transcribe_leaves_out_stray_stderr_lines(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Python warnings and moonshine-voice's own warnings share stderr with the text (#199)."""
        fake = tmp_path / "moonshine"
        fake.write_text(
            f"#!{sys.executable}\n"
            "import sys, warnings\n"
            "warnings.warn('old API', UserWarning)\n"
            "print('Warning: failed to download alphanumeric spelling model: x', file=sys.stderr)\n"
            "print('Exception in TranscriberEventListener: x', file=sys.stderr)\n"
            "print('Warning: hot surface', file=sys.stderr)\n",
            encoding="utf-8",
        )
        fake.chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
        result = MoonshineEngine().transcribe(str(tmp_path / "test.wav"))
        assert result == "Warning: hot surface"


class TestVoskEngine:
    def test_name(self) -> None:
        assert VoskEngine().name == "vosk"

    @patch("shutil.which", return_value="/usr/bin/vosk-transcriber")
    def test_available_when_installed(self, mock_which: object) -> None:
        assert VoskEngine().available() is True

    @patch("shutil.which", return_value=None)
    def test_unavailable_when_missing(self, mock_which: object) -> None:
        assert VoskEngine().available() is False

    @patch("subprocess.run")
    @patch("shutil.which", return_value="/usr/bin/vosk-transcriber")
    def test_transcribe_returns_text(
        self, mock_which: object, mock_run: MagicMock, tmp_path: Path
    ) -> None:
        mock_run.return_value = MagicMock(stdout=b"test output\n", returncode=0)
        wav = str(tmp_path / "test.wav")
        engine = VoskEngine()
        result = engine.transcribe(wav)
        assert result == "test output"
        mock_run.assert_called_once()


class TestResolveSTTEngine:
    @patch("shutil.which", return_value=None)
    def test_raises_when_no_engine(self, mock_which: object) -> None:
        with pytest.raises(RuntimeError, match="No STT engine found"):
            resolve_stt_engine("auto")

    @patch("shutil.which", return_value=None)
    def test_raises_for_unknown_engine(self, mock_which: object) -> None:
        with pytest.raises(ValueError, match="Unknown engine"):
            resolve_stt_engine("nonexistent")

    @patch(
        "shutil.which",
        side_effect=lambda x: "/usr/bin/moonshine" if x == "moonshine" else None,
    )
    def test_auto_prefers_moonshine(self, mock_which: object) -> None:
        engine = resolve_stt_engine("auto")
        assert engine.name == "moonshine"

    @patch(
        "shutil.which",
        side_effect=lambda x: "/usr/bin/vosk-transcriber" if x == "vosk-transcriber" else None,
    )
    def test_auto_falls_back_to_vosk(self, mock_which: object) -> None:
        engine = resolve_stt_engine("auto")
        assert engine.name == "vosk"

    @patch("shutil.which", return_value=None)
    def test_explicit_unavailable_raises(self, mock_which: object) -> None:
        with pytest.raises(RuntimeError, match="not installed"):
            resolve_stt_engine("moonshine")
