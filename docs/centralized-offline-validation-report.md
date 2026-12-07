# Centralized and offline deployment validation

**READY FOR PHYSICAL ACCEPTANCE — 5 December 2026.** The release candidate is reconciled with fetched GitHub main at `2ec3fa8`. The complete suite, production build, Windows HTTPS startup/recovery and a separate real-model school-day test passed. The working changes are ready for a reviewed commit. The school database choice, physical-device acceptance and authorization to publish remain open.

## Startup and deployment

The repository launcher now reads a persistent, ignored `school.local.ini` beside `start.bat`. The bind address and public hostname have distinct settings. School mode pins the data directory to the selected home, checks for an existing database, loads the certificate/key pair, disables development reload, and checks the public HTTPS origin before opening the browser. An occupied port or failed production build stops startup. The previous launcher could reuse another listener based on its HTTP responses and asset version without proving which database it served.

Both the project and profile contain an existing database and model directory on this computer. Neither was selected for testing. Development mode now asks for an explicit home when both databases exist. School model directories default to the selected home's `models` and `models/llm`. Explicit model-directory environment overrides are supported.

1. Confirm the authoritative installation with the administrator. Create `school.local.ini` using the following layout. Substitute the real absolute paths and DNS name. The school home must contain `data/ila.sqlite3`. The certificate must cover the exact DNS name or IP used by clients.

```ini
[school]
home = C:\ILA\school-data
host = 0.0.0.0
port = 8765
hostname = ila.school.example
certificate = C:\ILA\tls\school-chain.pem
private_key = C:\ILA\tls\school-key.pem
```

2. With dependencies and models installed, run from the repository root in PowerShell.

```powershell
Push-Location dashboard
npm.cmd run build
Pop-Location
.\start.bat
```

3. Open the same HTTPS origin on all devices (for the example, `https://ila.school.example:8765`). Use Ctrl+C in the launcher console to stop. See [school deployment](school.md) for first-time administrator provisioning, certificate trust and firewall scope.

## Verification results

| Check | Status | Evidence and scope |
|---|---|---|
| Complete Python suite | PASS | 183 passed in 50.91 s with the installed Edge executable and an isolated ILA_HOME. No skips. |
| Curriculum prompt regression | PASS | Reproduced the wording mismatch. Restored the explicit grounding instruction checked by the test. |
| Retrieval regression | PASS | Reproduced the undefined variable. Moved all three solution assertions back to the quadratic-answer test that produces the answer. |
| Class 12 Science transcript regression | PASS | Reproduced the HTTP 400. Added electrostatics terms to the broad Science physics chapter. Grounded notes, publishing and the school-day quiz passed with the supplied transcript. |
| Admin, teacher and student authorization | PASS | School-day API tests use role-specific logins, assigned classes and sections, forbidden admin access, draft visibility and published lesson access. |
| Central database and client access | PASS | The HTTPS launcher served a synthetic administrator from the configured SQLite file before and after recovery. Classroom tests used independent HTTP clients against one store. Browser clients used HTTP APIs and IndexedDB for local downloads and queued work. |
| Database selection | PASS | Missing school settings fail closed. Both development homes populated requires explicit selection. No existing school database was opened for the smoke tests. |
| Batch startup, host, port and dashboard | PASS | Executed a temporary copy of the repository batch file and launcher twice. It bound IPv4 wildcard on a temporary port. A client on the host reached its LAN IPv4 address and verified health, login, the production index bytes and service worker. |
| TLS trust and SAN | PASS | Temporary certificate with a LAN IP SAN passed when explicitly trusted. Default trust rejected it. A trusted request using loopback failed hostname verification. No trust-store changes were required. |
| Clean shutdown and restart | PASS | Both batch runs reported Uvicorn application shutdown complete after console Ctrl+C. Login succeeded after restart at the same origin. |
| Backup and recovery | PASS | After shutdown, copied the disposable data directory, preserved the original, restored the copy and verified the seeded account through HTTPS and a companion file on disk. |
| TypeScript and production build | PASS | Standalone typecheck and production build succeeded. Vite reported a bundle-size warning. Service-worker generation completed and its precache list included all 64 distribution assets. |
| Service worker and offline lesson | PASS | In headless Edge on loopback, signed in, downloaded a lesson, verified worker activation, closed the page, disabled browser networking and opened the library in a fresh page. Notes, PDF signature, decoded PNG and recording playback passed. The PDF fixture tests byte availability only. |
| Fixed offline quiz | PASS | The download endpoint builds a fixed, versioned bank and returns the public questions. The browser answered them while disconnected. Server reconciliation grades against the stored version. |
| Pending work, retry and concurrency | PASS | Quiz and doubt survived offline reload. Reconnection drained both automatically. Thirty concurrent synthetic student clients retried quiz and doubt submissions. Tests counted exactly 30 results, 30 completion events and 30 doubts. |
| Teacher results and FAQ replies | PASS | The teacher API returned scores and doubts. A teacher response synchronized to the student's inbox. Browser tests reopened the FAQ after a second offline reload. |
| Installed PWA on school phones, real Wi-Fi loss and physical multi-device access | BLOCKED | No school phones, real school origin or device trust configuration supplied. Browser network emulation and same-host LAN-IP requests do not establish these results. |
| Windows Firewall and school subnet reachability | BLOCKED | Successful local LAN-IP requests do not exercise inbound access across the school access point, routing or client isolation. No firewall rule was changed. |
| Explorer double-click and browser opening on the school laptop | NOT TESTED | The batch entry point ran programmatically. The smoke test intercepted the browser-opening call and verified its exact HTTPS argument. Explorer and a physical browser window were not exercised. |
| Local Whisper and Qwen inference | PASS | A separate school-day run used Windows-generated speech, the existing local faster-whisper model in offline mode and local Qwen notes generation. The test checked a nonempty saved transcript, actual LLM use, publication and a completed quiz. One passed in 43.73 s. |
| Actual classroom audio and restore of authorized production data | NOT TESTED | Acoustic quality on the school microphone and a full recovery drill on spare school hardware require the school installation. |

To repeat the automated suite, use an unused temporary home and an installed Chromium browser.

```powershell
$env:ILA_HOME = Join-Path $env:TEMP ("ila-validation-" + [guid]::NewGuid())
$env:ILA_TEST_BROWSER = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
.\.venv\Scripts\python.exe -m pytest -o addopts= -q
```

## Git review

| Check | Status | Result |
|---|---|---|
| Working changes and production assets | PASS | Reviewed the changed-file inventory, scanned the full tracked diff and candidate untracked files for common credential signatures and key material, and checked generated asset references. `git diff --check` passed. No staged changes. |
| School-data provenance | PASS | Both files are unchanged generated demo exports already present on live GitHub main. No identifying or sensitive content was found in either file. See the final audit below. |
| New credentials, databases and test debris | PASS | No matching private keys, credential signatures or database files found among the candidate changes. Local school configuration, TLS material, database sidecars and the installation directory are ignored. Smoke artifacts and test logs were outside the candidate diff. |

This validation changed the launcher and batch file, ignore rules, curriculum and prompt source, retrieval assertions, launcher and offline tests, school instructions, dashboard HTML normalization and this report. The existing worktree also contains README, server/storage, dependency, dashboard routing, lesson, activity, recording, rendering, service-worker and offline library changes. Preserve those changes for review. Include the worker generator, public icons and manifest, offline sources and tests, and the matching production distribution as a unit. Include newly generated KaTeX font assets and updated hashed bundles alongside deletion of superseded bundles. Keep local configuration, certificates, keys, model installations, SQLite files, recordings, student material and temporary test outputs out of the proposed commit.

## Physical acceptance still required

On the school network, verify DNS and trust on the laptop and at least two phones. Check permitted inbound access on the Windows private profile and confirm that an untrusted device reports a certificate error. Install the production PWA at the canonical origin. Have a student download a published lesson with a real PDF, image, recording and FAQ. Disable Wi-Fi, fully close and reopen the installed app, read and play the material, submit a quiz and doubt, and reload. Restore Wi-Fi, verify exactly one score and doubt in the teacher portal, publish a reply, then reopen that FAQ offline. Check a student in another class cannot see the lesson. Restore an authorized school backup on spare hardware and confirm a teacher login, playable recording and saved student result.

## Final Git provenance and repository safety audit

| Tracked path | Content assessment | Git blob on local HEAD and live main |
|---|---|---|
| `.ila/data/notes/class_10/maths/4a414ae5125d4a29b70ca83488cd2a3d-f003d70ce74a3b19.md` | Generated mathematics notes from the same lesson, with relative timestamps and model metadata. | `7e2a9c0c3f09f080228412ad20312cfa5f19002f` |
| `.ila/data/transcripts/class_10/maths/4a414ae5125d4a29b70ca83488cd2a3d-e571e93e7bc9150b.txt` | Classroom-style narration closely follows the curated mathematics script in the repository's text-to-speech demo generator. | `becb11941e39c2604b4b382eec277de0b20954e0` |

**Content and purpose — PASS.** Direct inspection of both complete files found no names, contact information, individual student or teacher details, grades, accounts, credentials or other sensitive information. The shared filename identifier matches the application's lesson export scheme. The transcript follows the sequence, examples and distinctive wording in `scripts/generate_demo_mp3s.py`, with speech-recognition and number-format differences. That script predates the exports. This supports a scripted demo origin; the files alone cannot identify the speaker or prove which recording was used. No test or application reference to either specific artifact was found. The storage export implementation explains their locations and filenames. Treat them as incidental runtime output. Their deliberate inclusion as fixtures has no supporting evidence.

**Commit and push evidence — PASS.** Commit `69391c6716d386db8d9d34b495dc39fabd22010f` added both files on 26 November 2026. Two additional local checkpoint histories also list the paths. A read-only query and a temporary bare copy independently checked live GitHub main at `2ec3fa86dc4887a4941404caac96d4ebb4230c79`. Its history contains the introducing commit, and its tree contains both identical blobs. The working copies match HEAD. This establishes previous publication to the configured remote; commit metadata alone does not establish an exact push time.

**Ignore coverage — PASS for the documented layout; gaps for custom in-repository paths.** Tested representative untracked paths with `git check-ignore --no-index`. The entire `.ila/` tree covers new databases, notes, transcripts, recordings, models and config there. Named local config, common keys/certificates, model weights, common audio formats, SQLite databases and `*.sqlite3-*` sidecars have additional rules. Tracked paths remain visible to Git even under an ignored directory. The release rules also cover WebM recordings, DB/SQLite sidecars and environment variants while preserving the environment template. Custom notes and transcripts under arbitrary in-repository Markdown or text paths still need an explicit root exclusion. Keep any custom school home outside the checkout, or explicitly ignore its root before use. The tracked `.env.example` can continue to serve as a template.

**Proposed diff — PASS for data hygiene.** Audited all 106 individual paths relative to reconciled HEAD (23 tracked modifications, four deletions and 79 untracked files), including candidate files omitted by ordinary `git diff`. The index was empty of staged changes. Checked the full tracked diff and candidate bytes for database headers, embedded URL credentials, common access-token formats and private-key material. No new databases, classroom exports, recordings, model weights, host settings, real credentials or temporary test outputs were identified. The offline login values are disposable fixtures and session tokens are generated at runtime. The four deleted bundles have hashed replacements. All 64 distribution assets appear in the generated worker, all 59 font binaries match installed KaTeX fonts by digest, and the public icons and manifest match their distribution copies. No unnecessary new file was identified. Signature checks cannot rule out every possible secret format.

**Remote integration — PASS.** Fetched main and fast-forwarded the original working checkout from `7f81a9c` to `2ec3fa8`. Git preserved the tracked local delta in an autostash. The backup remains available locally. Existing untracked source, tests and deployment files were retained. The index has no unresolved entries or staged changes. No release commit or push was made.

### Reconciliation and regression fixes

| Area | Resolution and fresh evidence |
|---|---|
| Teacher lesson library | Kept upstream's faculty/title display and the local authenticated PDF/image uploader and status feedback. |
| Retrieval test | Compared both patches. Upstream already placed the three quadratic assertions correctly. Retained the new chapter-pinning test. Its final content matches main. |
| Distribution | Resolved renamed/deleted hashed calendar bundles and conflicting index HTML by rebuilding all output from merged sources. TypeScript and production build passed. Vite emitted its existing chunk-size advisory. |
| Auto-merged application code | Reviewed API authentication, router, server and upstream quiz/retrieval changes together. Kept upstream's NCERT question banks, chapter selection and teacher/student UI changes alongside the offline library, durable submissions, FAQ inbox and cookie authentication. |
| Chapter retrieval | The first reconciled run failed the chapter-overview test when no optional textbook was installed. A generic overview can now cite its selected syllabus entry. Specific questions still need supporting evidence. |
| Quiz grounding | The same run found the expanded bank could return unrelated questions for an unsupported transcript. Explicit lecture input now uses lecture questions and bank questions from matched chapters. Lesson downloads use the assigned chapter. Unscoped curriculum practice retains the full bank. |
| Class and section isolation | Scoped overview, subject tree, chapter quiz and Ask ILA lesson queries, notifications and live updates. Historical lesson notifications are filtered on read. Added a two-section API regression covering publication, listing and download access. A teacher roster query parameter mismatch found during focused testing was corrected before the final suite. |
| School TLS and port handling | Readiness requires a SAN match for the configured hostname/IP. A second batch launch on the occupied port exited with an error. The original listener continued serving. The test certificate and database were disposable. |

Changed sources include `src/ila/{curriculum,notes,quiz,retrieval,server,storage}.py`, the batch and Python launchers, dashboard API/router/realtime code, student lesson, teacher library/activity, recording and math-rendering components, worker and offline-library sources and tests, new launcher tests, build configuration and lockfile, documentation and ignore rules. All generated distribution changes belong to the merged build. The two tracked demo exports have no working diff.

The remaining release gates are operational. The administrator must identify the authoritative database, provide a trusted school certificate and stable origin, apply the subnet firewall rule, and complete the physical checklist above. Exact certificate enrollment, firewall, startup and stopped-server backup/restore commands are in [Windows school deployment](school.md).

**Disposition.** No sensitive personal data was identified, so a history rewrite is unwarranted on the available evidence. For routine housekeeping, after approval, remove just the two paths from the Git index in a normal reviewed change while retaining their local copies. The existing ignore rule will then cover future exports at those paths. If later evidence identifies confidential material, restrict access, rotate any exposed credentials, coordinate a path-specific purge from a fresh mirror with repository owners, and address affected refs, clones, forks and hosting caches. Obtain explicit approval before removing files or rewriting history. The final audit did not modify the tracked demo exports.
