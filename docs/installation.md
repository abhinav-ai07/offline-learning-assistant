# Install ILA on Windows

Use a fresh checkout for development. Keep it separate from an active school. Install Git, uv, 64-bit Python 3.11, Node.js with npm and a Chromium browser for browser tests. The Python project supports 3.11 and 3.12. The Windows packager requires a 3.11 virtual environment. Use a short path without a `#` character for Vite.

## Developer setup

Run in PowerShell from the checkout root. These commands use a new private development home. Choose an unused port. A local school INI takes precedence over development settings.

```powershell
uv sync --frozen --extra dev
$env:ILA_HOME = Join-Path $env:LOCALAPPDATA 'ILA-dev'
$env:ILA_DATA_DIR = Join-Path $env:ILA_HOME 'data'
$env:ILA_SERVER__PORT = '18765'
Push-Location dashboard
npm.cmd ci
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe start.py
```

Complete the administrator prompt, then visit `http://127.0.0.1:18765/admin/login`. For frontend work run `npm.cmd run dev` in `dashboard` and check the API proxy target in `vite.config.ts`. See [development checks](contributing.md). The [environment example](../.env.example) lists nested settings. Keep local overrides private.

## Prepare inference and device builds

With network access, from an equipped development checkout, place the model cache where the packaging script expects it. Use the local paths below for a build machine only.

```powershell
$env:ILA_ASR__MODEL_DIR = Join-Path $PWD '.ila\models'
$env:ILA_LLM__MODEL_DIR = Join-Path $PWD '.ila\models\llm'
.\.venv\Scripts\ila.exe download-model base.en
.\.venv\Scripts\ila.exe download-llm --profile potato
.\.venv\Scripts\python.exe scripts\setup_classroom.py
```

The script provisions the pinned Windows llama.cpp runtime, Qwen 2B and the image projector. The smaller profile provides Qwen 0.8B. The packager checks specific model hashes, including a pinned Whisper snapshot. A different upstream snapshot can fail validation. Investigate the mismatch before distributing anything. For Python-backed GGUF features, install the optional `llm` extra as described in the [README](../README.md).

The school launcher defaults to models under the configured school home. Provision them there or set explicit model directories. For school TLS and first administrator setup see [school deployment](school.md). For a laptop, use a verified archive and a separate enrollment as described in [distributed devices](distributed-devices.md).
