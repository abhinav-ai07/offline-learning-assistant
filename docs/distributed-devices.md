# Distributed ILA deployment and verification

For a live school, test disconnection by disabling Wi-Fi on a test laptop and keeping its local launcher running. Reserve school shutdown exercises for a disposable test host. See [offline checks](offline.md) and [installation](installation.md). The release numbers and test results below describe the original local build. The archive, enrollments and school configuration are excluded from source control.

## What runs where

The existing FastAPI process serves React, SQLite, Whisper and Qwen. The existing browser-only offline library caches selected lesson bundles and queues fixed-quiz submissions. It cannot run the Windows inference engine when its serving laptop goes away.

The new Windows kit runs the API, original dashboard, a device workspace, Python and both inference engines locally. Each installation binds to loopback and has a separate private data directory. A background thread contacts the school HTTPS origin every 15 seconds while the device application runs. An unavailable school delays synchronization only. Local sign-in uses a separately chosen password for the enrolled account.

The school still owns its existing account, enrollment and assignment database. A new adjacent exchange.sqlite3 stores device credential hashes, immutable submissions and their authors. Devices store their original application database, personal drafts, generated quizzes, detailed answer selections, synchronized content and pending changes locally. All cross-machine access goes through authenticated HTTP APIs over TLS.

| Record | Storage and behavior |
|---|---|
| Private drafts, source photographs, questions sent to the model and generated quiz answer keys | Drafts and quizzes persist locally. The device notes endpoint processes uploads locally and discards its temporary recording. The exchange receives generic activity descriptions and quiz scores. |
| Lesson, FAQ, doubt, reply, result or activity awaiting delivery | The device SQLite transaction creates a pending row. Restarting the process preserves it. |
| Accepted submission | The school validates the enrolled device, active account, role, class, section and subject. It commits the event before acknowledging it. The device retains the synchronized record. |
| Conflict or unauthorized submission | Identical replays succeed. A reused ID with different content returns a conflict. The device retains rejected records with the HTTP status. Private draft edits check the last observed revision. |
| Received school content | A committed snapshot refresh affects the school cache only. A failed download preserves the prior snapshot. Optional lesson retrieval can be turned off without affecting practice. |

## Laptop 1 · school

Use the existing school installation. Configure its own school.local.ini as described in [School deployment](school.md). Give it the existing school home, its reserved LAN address or hostname, certificate chain and private key. Install the issuing CA on the participating devices and use a name or IP present in the certificate SAN. Restrict the inbound port to the school subnet. Keep the certificate private key on Laptop 1.

The examples use C:\ILA\school-app, C:\ILA\school-data\data\ila.sqlite3 and https://ila.school.example:8765. Substitute the values already provisioned for the school. Each school keeps its own ignored INI.

```powershell
Set-Location C:\ILA\school-app
.\start.bat
```

Create or select the two accounts in the administrator portal. From another PowerShell window on Laptop 1, create a separate enrollment file for each device. Use the actual school student/teacher identifiers in place of T01 and S01.

```powershell
Set-Location C:\ILA\school-app
$schoolDb = 'C:\ILA\school-data\data\ila.sqlite3'
$origin = 'https://ila.school.example:8765'
.\.venv\Scripts\python.exe -m ila.device issue $schoolDb teacher T01 $origin "$env:USERPROFILE\teacher-enrollment.json"
.\.venv\Scripts\python.exe -m ila.device issue $schoolDb student S01 $origin "$env:USERPROFILE\student-enrollment.json"
```

Each enrollment contains one reusable device credential. Transfer it privately to its intended user's Windows profile. Use distinct enrollments for distinct machines and protect the device configuration with that user's Windows account. To revoke a lost device, run the following on Laptop 1 using the device UUID from the enrollment. Disabling the school account also blocks future exchange requests. Revocation cannot erase an offline copy.

```powershell
.\.venv\Scripts\python.exe -m ila.device revoke $schoolDb <device-uuid>
```

## Laptops 2 and 3 · offline installation

Before going offline, supply each laptop with the verified kit, its own enrollment file and a trusted offline installer for the Microsoft Visual C++ x64 Redistributable if the runtime is not already installed. Use a supported x64 Windows installation with PowerShell. The native server imports `MSVCP140.dll`, `VCRUNTIME140.dll` and `VCRUNTIME140_1.dll`. Copies under the Python and scikit-learn folders do not guarantee that the separate server executable can load them. The installer checks `llama-server.exe --version` before creating or updating a home. This check does not exercise inference. On each target, verify an audio note, a photo note and a titled quiz while disconnected.

The source checkout alone is insufficient for offline device setup. Prepare the kit on a provisioned build machine as described in [installation](installation.md). Keep the pinned runtime ZIP and its extracted contents on that machine. Transfer the finished kit to each laptop. No source checkout, pip, npm or online model download is required on the laptop.

Copy the same distribution archive to each device and extract it to C:\ILA\device-app. The supplied archive includes x64 CPython 3.11.9, native dependencies, local llama.cpp, faster-whisper, models and the built dashboard. Each target needs sufficient free space to extract its own copy. Compare its SHA-256 with the release value before extraction. Use Windows Explorer's Extract All or a ZIP64-compatible extractor.

**Laptop 2, teacher**

```powershell
Set-Location C:\ILA\device-app
.\install-device.ps1 -Enrollment "$env:USERPROFILE\teacher-enrollment.json" -HomeDirectory "$env:LOCALAPPDATA\ILA-teacher"
.\start-device.ps1 -HomeDirectory "$env:LOCALAPPDATA\ILA-teacher"
```

**Laptop 3, student**

```powershell
Set-Location C:\ILA\device-app
.\install-device.ps1 -Enrollment "$env:USERPROFILE\student-enrollment.json" -HomeDirectory "$env:LOCALAPPDATA\ILA-student"
.\start-device.ps1 -HomeDirectory "$env:LOCALAPPDATA\ILA-student"
```

The installer verifies the manifest hashes and dependency imports, prompts for a new local password and creates a fresh home. It refuses to reuse an existing home for initial installation. Open http://127.0.0.1:8765/device and sign in with the assigned identifier and local password. The original teacher and student portals remain at /teacher/login and /student/login. Keep the launcher open during learning and synchronization. Both device launchers accept -Port for a different local port.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/health
Invoke-RestMethod https://ila.school.example:8765/api/health
```

The first command checks the local workstation. The second independently checks school reachability and certificate trust. For the local device, look for status equal to ok and device_workspace equal to true.

## Models, device options and sizing

The default CPU pipeline uses faster-whisper base.en for English speech, Qwen3.5-2B-Q4_K_M for grounded notes, vision, Q&A and quizzes, and the matching mmproj-F16 projector for images. The kit includes the existing 0.8B Qwen variant used by the original fast Q&A profile. The build checks pinned Qwen, projector, Whisper and llama.cpp hashes. Installation verifies each packaged file. Inference uses loopback and local files. No model download is required at installation or startup.

The four large model components total approximately 2.63 GB in decimal units. Allow at least 8 GB of free disk for the archive, extracted app and initial data, with additional space for recordings, updates and backups. A modern x64 multi-core Windows CPU is required for the included native binaries. A four-core or better CPU and 16 GB RAM are planning targets. CPU-only inference was exercised here. Minimum viable RAM and latency on the three target machines require measurement. Image sequences run one image at a time and may take minutes.

The per-user device.json file is stored in HomeDirectory. The models field points at the local model root containing llm and the Whisper cache. The url field names the HTTPS school origin. An optional ca field can point to a school PEM CA file. Set receive_lessons to false to omit lesson downloads, or change sync_interval (seconds) to adjust polling. Restart the launcher after a configuration change.

## Demonstration

1. **Connected.** Start all three processes. In the teacher device workspace enter text and queue a lesson or FAQ. Refresh the student library after synchronization. Generate or open a Chapter 2 quiz, submit answers and check the local score. On the teacher device refresh the library. On the central teacher portal open Student Activity or Performance Insights to see synchronized results.
2. **Disconnected.** Stop the school process. Keep the two local launchers running. Generate notes from a recording on the teacher laptop. On the student laptop select one or multiple photos, generate notes, edit a private draft, ask a question and generate a chapter quiz. Submit an attempt or queue a doubt. Restart the local launcher and sign back in to check history. The local database persists independently of browser storage.
3. **Reconnected.** Restart Laptop 1. Pending records are retried automatically. Refresh the library after a polling interval, compare result counts, reply to the student's doubt and check its arrival. A private note should be absent from the school and teacher views.

## Updating, backup and recovery

Stop the local launcher. Back up its entire private home, including device.json and both SQLite databases, to a dated, access-controlled directory. Extract the new kit into a fresh application directory. From that directory run the installer with the original HomeDirectory and -Update, then run start-device.ps1 against the same home. The update verifies the new kit and replaces the configured model path. It preserves the previous configuration beside the new one. Private configuration backups contain the device credential.

To recover, stop ILA and restore the complete saved home into a separate private directory. Run the launcher against that copy. If application/model paths changed, use the update command first. Keep the old and restored copies from running simultaneously with the same enrollment. For the school, stop the service and back up the whole school data directory, including exchange.sqlite3, any WAL files and existing recordings/assets. Keep the school TLS key in its existing protected backup process.

## Source changes

| Files | Purpose |
|---|---|
| src/ila/device.py and exchange.py | Provisioning, revocation, local installation, worker, authorization, deduplication, record storage and scoped reading. |
| src/ila/device_routes.py and device.html | Local learning, file uploads, quizzes and attempts, revision-aware notes, exchange API and school reporting. |
| src/ila/server.py and classroom.py | Register deployment-specific routes, advertise health capabilities and retain attributed visual evidence when a second model pass cannot ground a summary. |
| dashboard/src/app/AppRouter.tsx and dashboard/src/features/teacher/DeviceReports.tsx | Local workspace navigation and synchronized activity in the central teacher portal. Dashboard production assets and service worker were rebuilt. |
| scripts/build_device_kit.py, device-python._pth, install-device.ps1 and start-device.ps1 | Offline package generation, isolated Python paths, integrity verification, update and launch. |
| tests/test_distributed_devices.py | Independent connected, disconnected and reconnecting simulations plus privacy/conflict checks. |

To rebuild from an equipped Windows checkout, run npm.cmd run build in dashboard, return to the repository root and run the following with a new output filename. The build intentionally refuses to overwrite an existing archive.

```powershell
.\.venv\Scripts\python.exe scripts/build_device_kit.py dist/ILA-device-next.zip
```

## Release and verification

**Final integrated run: 188 passed, 0 failed, 0 skipped in 238.68 seconds.** Both the real-model and headless-browser acceptance flags were enabled. This run included all existing tests and the five distributed-device tests.

The prepared archive is dist/ILA-Device-Windows-x64.zip, 3,203,849,563 bytes. Its SHA-256 is **eeccff107a22ff9f9bbaa1c83d52acba6928acc4d13a4c5dc34f5821929026f1**. The manifest covers 8,834 shipped files. The archive inventory contains no school database, user database, enrollment token file, host configuration or school private key.

| Executed check | Observed outcome |
|---|---|
| Connected simulation | A teacher lesson and FAQ arrived at the student. A doubt and its teacher reply completed a round trip. A scored quiz appeared both in the teacher device library and the authenticated teacher reporting API. Replaying the same attempt kept one result. |
| Disconnected real inference | The teacher produced notes from test speech with Whisper and Qwen. The student produced notes from one photo and from two photos, received a local Qwen answer and generated and attempted Chapter 2 multiple-choice and short-answer quizzes. The test copied the models into separate teacher and student directories. Each learner ran with both the school and the other device stopped. No school lesson had been downloaded. The test used real model calls and checked nonempty output. |
| Reconnection and restart | The student restarted with a pending doubt. Both the queued doubt and teacher lesson synchronized after school restart. A simulated lost acknowledgement replayed the same event. The school counted one copy. A private draft was absent from the school exchange. |
| Data access and edit conflict | Cross-student doubt and reply reads, wrong-section reads, student publication, changed-content replay and stale draft edits were checked. |
| Browser | Headless Edge signed in to the device with the school offline, saved and edited a private note, and reloaded it. The original downloaded-lesson browser regression also passed. |
| Windows package | Built the archive and extracted it into a disposable directory. Ran the packaged installer, password provisioning and update against an isolated user home, then started the bundled runtime. Local health, sign-in, device workspace and library checks passed with an unreachable school address. |
| Production dashboard | TypeScript and the Vite build completed and produced the application assets and service worker. Vite reported a chunk-size warning. |

Two failures during development were investigated. A multi-photo input produced valid visual observations while the second Qwen pass could not ground a combined summary. The device now preserves the attributed observations in this case. The offline-browser regression initially failed during Edge startup inside the sandbox. It passed with a disposable Edge profile outside the sandbox.

To repeat model and browser acceptance on the prepared development machine, run from the project root. The real-inference test uses the existing WAV/PNG fixtures in scratch/classroom-verification. Tests create disposable accounts and databases. PowerShell 7 or OpenSSL supplies a temporary TLS certificate for the simulations.

```powershell
$env:ILA_HOME = Join-Path $env:TEMP ("ila-validation-" + [guid]::NewGuid())
$env:ILA_TEST_BROWSER = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$env:ILA_TEST_DEVICE_AI = '1'
.\.venv\Scripts\python.exe -m pytest -o addopts= -q
```

The README links to this report. The browser regression for the new workspace lives in dashboard/test-device.mjs. Repository ignore rules cover enrollments and generated release archives.

## Remaining limits

- Physical deployment on three laptops, school Wi-Fi reachability, the actual school certificate and classroom microphone/photo quality still require an on-site check. Tests used separate processes on one Windows host. Nonempty AI output verifies execution, not instructional accuracy.
- Use the device workspace for synchronized doubts and replies, generated quizzes and personal drafts. The original browser library retains its own download protocol. The exchange handles lesson text and FAQs. Binary lesson attachments and recordings still use the original download workflow.
- Received device results appear in the central teacher activity/insights view. The original adaptive mastery tables and calendars retain their own local history. Native lesson publications are exported as text snapshots. The protocol has no remote deletion or recall of material that was already delivered.
- Scope and account activation are checked on each school request. Previously cached information remains available offline. A reassigned laptop needs a separate Windows profile and freshly enrolled home. The synchronization worker polls while the launcher is running. This version reads a class-filtered snapshot each time, so school-scale throughput remains unbenchmarked.
- Generated short answers use normalized exact matching. The original adaptive quiz retains its existing grading. Check generated questions and model-produced image observations before classroom publication.
- The school attributes practice scores to the authenticated device and account. Personal quiz questions and answer keys stay on the device, so the central report records device-scored practice results. It does not independently regrade private quizzes.
