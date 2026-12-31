"""Integration checks on the Makefile's setup targets.

1. Every setup_see* target must invoke `python -m cc_vlm.setup_models` with a
   key that exists in models.toml — catches a Make target added without its
   TOML stanza, or a renamed TOML key with a stale recipe.
2. Single-extra syncs must be `--inexact` — `uv sync` is exact by default, so a
   composite target (setup_all, setup_default_all) that chains `--extra piper`,
   `--extra stt`, `--extra see` would otherwise uninstall each earlier extra and
   the dev tools from setup_dev.
3. A recipe stops at its first failing command. `.ONESHELL` runs the whole recipe
   in one shell, which without `-e` reports only the last command's result.

All other Makefile assertions (target exists, dry-run succeeds, .PHONY shape)
are either trivial smoke checks or are subsumed by the setup_models test suite.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

from cc_vlm.setup_models import load_models

REPO_ROOT = Path(__file__).resolve().parent.parent
MAKEFILE = REPO_ROOT / "Makefile"

SETUP_MODELS_INVOCATION_RE = re.compile(r"python\s+-m\s+cc_vlm\.setup_models\s+(\S+)")


def test_every_setup_models_invocation_uses_a_known_key() -> None:
    keys_in_use = set(SETUP_MODELS_INVOCATION_RE.findall(MAKEFILE.read_text(encoding="utf-8")))
    known_keys = set(load_models())
    unknown = keys_in_use - known_keys
    assert not unknown, (
        f"Makefile invokes cc_vlm.setup_models with keys not present in models.toml: "
        f"{sorted(unknown)}. Known keys: {sorted(known_keys)}"
    )


EXTRA_SYNC_RE = re.compile(r"^\s*uv sync\b(?=.*--extra\b).*$", re.MULTILINE)


def test_single_extra_syncs_are_inexact() -> None:
    syncs = EXTRA_SYNC_RE.findall(MAKEFILE.read_text(encoding="utf-8"))
    assert syncs, "expected at least one `uv sync --extra` recipe line"
    exact = [line.strip() for line in syncs if "--inexact" not in line]
    assert not exact, (
        "`uv sync --extra X` is exact and uninstalls other extras when targets are "
        f"chained; add --inexact: {exact}"
    )


def _run_make(
    target: str, stub: str, script: str, tmp_path: Path
) -> subprocess.CompletedProcess[str]:
    """Run a real recipe with one tool replaced by a shell script."""
    tool = tmp_path / stub
    tool.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    tool.chmod(0o755)
    # `make validate` runs these tests: do not hand its flags down to the inner make.
    env = {k: v for k, v in os.environ.items() if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}}
    env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
    return subprocess.run(  # noqa: S603
        ["make", target],  # noqa: S607
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("target", ["lint_src", "lint_tests"])
def test_lint_fails_when_only_the_format_check_fails(target: str, tmp_path: Path) -> None:
    result = _run_make(target, "uv", 'case "$*" in *"ruff format"*) exit 1 ;; esac', tmp_path)
    assert result.returncode != 0, f"a failing `ruff format --check` passed `make {target}`"


def test_plugin_uninstall_removes_the_marketplace_when_the_plugin_is_not_installed(
    tmp_path: Path,
) -> None:
    log = tmp_path / "calls.log"
    result = _run_make("plugin_uninstall", "claude", f'echo "$*" >> "{log}"; exit 1', tmp_path)
    assert result.returncode == 0, result.stderr
    assert "plugin marketplace remove cc-senses-plugin" in log.read_text(encoding="utf-8")


def test_validate_fails_when_a_cli_help_fails(tmp_path: Path) -> None:
    result = _run_make("validate", "uv", 'case "$*" in *"--help"*) exit 1 ;; esac', tmp_path)
    assert result.returncode != 0, "a broken `--help` entry point passed `make validate`"


@pytest.mark.parametrize("part", ["patch", "minor", "major"])
def test_local_bump_refreshes_the_lockfile(part: str, tmp_path: Path) -> None:
    log = tmp_path / "calls.log"
    result = _run_make(f"bump_{part}", "uv", f'echo "$*" >> "{log}"', tmp_path)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == [
        f"run bump-my-version bump {part} --no-commit --no-tag",
        "lock",
    ]
