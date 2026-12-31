# cc-senses-plugin

> Local multimodal I/O bridge for Claude Code — TTS output via `/speak`, STT input via `/listen`, screen-vision via `/see`.

[![License](https://img.shields.io/badge/license-Apache--2.0-58f4c2.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-0.11.2-58f4c2.svg)
[![CodeQL](https://github.com/qte77/cc-senses-plugin/actions/workflows/codeql.yaml/badge.svg)](https://github.com/qte77/cc-senses-plugin/actions/workflows/codeql.yaml)
[![CodeFactor](https://www.codefactor.io/repository/github/qte77/cc-senses-plugin/badge)](https://www.codefactor.io/repository/github/qte77/cc-senses-plugin)
[![Dependabot](https://github.com/qte77/cc-senses-plugin/actions/workflows/dependabot/dependabot-updates/badge.svg)](https://github.com/qte77/cc-senses-plugin/actions/workflows/dependabot/dependabot-updates)
[![Lint MD and Links](https://github.com/qte77/cc-senses-plugin/actions/workflows/lint-md-links.yml/badge.svg)](https://github.com/qte77/cc-senses-plugin/actions/workflows/lint-md-links.yml)

Local multimodal I/O for Claude Code. TTS speaks Claude's responses aloud, STT captures voice input via Moonshine/Vosk, VLM ingests the screen and feeds it as text into Claude's context for Claude to act on.

**Write-up:** the voice + vision layer of an open agentic coding harness — [An Open Agentic Coding Harness](https://qte77.github.io/open-agentic-coding-harness/).

## Features

- **TTS** — `/speak` skill, Stop-hook auto-read, multi-engine (Kokoro / Piper / espeak-ng / edge-tts)
- **STT** — `/listen` skill, Moonshine/Vosk auto-detect, mic capture with VAD, PTY injection
- **VLM** — `/see` skill, four-tier model ladder (Moondream2 in-process default; Qwen2.5-VL-3B in-process alt; Qwen3-VL-2B / SmolVLM-500M via `llama-server` opt-in), screen → text into Claude's context (~120 tokens/call vs ~1,600 raw vision)

## Audio Examples

Session summary generated with three engines for comparison:

| Engine | Quality | File |
|--------|---------|------|
| espeak-ng | Robotic (rule-based) | [assets/audio/cc-tts-summary-espeak-ng.wav](assets/audio/cc-tts-summary-espeak-ng.wav) |
| Piper (amy) | Natural (neural VITS, ~60MB) | [assets/audio/cc-tts-summary-piper.wav](assets/audio/cc-tts-summary-piper.wav) |
| Kokoro (sarah) | Best local (82M params) | [assets/audio/cc-tts-summary-kokoro.wav](assets/audio/cc-tts-summary-kokoro.wav) |

## Quick Start

```bash
make setup_default_all       # kitchen-sink install: dev + local TTS engines + STT mic capture + /see (Moondream2 + llama-cpp-python)
make plugin_install_local    # register the plugin in Claude Code (project scope)
make run_cc                  # start Claude Code with the plugin
make help                    # other recipes (granular setup, validation, run modes)

cc-tts-wrap claude           # test TTS without CC: live PTY-wrapped
cc-tts "Hello"               # test TTS without CC: one-shot CLI
```

## Configuration

Copy [`.cc-senses.example.toml`](.cc-senses.example.toml) to `.cc-senses.toml` and edit. All TTS, STT, and VLM fields plus `CC_*` env-var overrides are documented inline.

## CC Plugin

```bash
claude plugin install cc-senses-plugin@cc-senses-plugin
```

Provides `/speak`, `/listen`, `/see` skills and Stop-hook auto-read.

## Documentation

- [`.cc-senses.example.toml`](.cc-senses.example.toml) — config schema and env vars
- [Architecture](docs/architecture.md) — pipelines, engines, diagrams, token budgets
- [User flows](docs/UserStory.md) — personas and end-to-end use cases (incl. hotkey-stop playback)
- [ADRs](docs/adr/) — decision records (TTS modes, STT engines, VLM screen-sharing)
- [Roadmap](docs/roadmap/v0.5.x.md) — deferred ideas and rejected paths
- [Contributing](CONTRIBUTING.md) — setup, conventions, commit style
- Related: [vlm-toolkit](https://github.com/qte77/vlm-toolkit) — headless VLM + object-detector library for robotics and CLI use; its image processor, `llama-server` manager and VLM model list started as copies from `src/cc_vlm/` here (credited in its `NOTICE`), while `/see` keeps its own `cc_vlm/`

## Development

```bash
make validate       # lint + type check + test + CLI --help
make quick_validate # lint + type check only
VERBOSE=1 make test # full pytest output
```

## License

[Apache-2.0](LICENSE)
