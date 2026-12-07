# Development and release checks

Start in a separate [development checkout](installation.md). Keep application code in `src/ila`, dashboard code in `dashboard/src`, Python tests in `tests` and browser scripts beside the dashboard package. Use synthetic data. Keep private classroom material outside Git and outside the packaging inputs.

```powershell
$env:ILA_HOME = Join-Path $env:TEMP ('ila-tests-' + [guid]::NewGuid())
$env:ILA_DATA_DIR = Join-Path $env:ILA_HOME 'data'
$env:ILA_TEST_BROWSER = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
Push-Location dashboard
npm.cmd run typecheck
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m pytest -o addopts= -q -rs
git diff --check
git status --short --untracked-files=all
```

The production build replaces dashboard output. Run it away from the serving checkout. Review the index, worker, icons, manifest and hashed assets together. Browser checks need an installed Chromium executable and npm dependencies. Device tests need PowerShell 7 or OpenSSL and the prepared Qwen model. Set `ILA_TEST_DEVICE_AI=1` only on a provisioned test machine with the model cache, space for two copies and the private test fixtures named in `tests/test_distributed_devices.py`. Those scratch inputs are absent from a clean clone.

Before packaging, inspect `src/ila`, `dashboard/dist`, `notes` and the environment's installed packages. The builder walks those directories independently of Git ignore rules. Use a fresh output name and verify the archive manifest and checksum. Test both roles on isolated homes and ports. Report skips, failed attempts and physical acceptance separately.

Review the complete staged diff and every new file before sharing. Keep databases, TLS keys, enrollment JSON, device backups and model files outside the change. Include reproduction steps and test evidence with a proposed change.
