# Offline Intelligent Lecture Assistant

ILA turns classroom audio and images into study material. Teachers publish lessons and review activity. Students can read notes, ask questions, practise and send doubts. What works away from school depends on what was installed or downloaded first.

| Mode | Where to start | When the school is unreachable |
| --- | --- | --- |
| School | HTTPS school address, then the admin, teacher or student portal | The central APIs and reports need a connection. |
| Student browser | Download a published lesson, then open `/student/downloads` | Read cached material and queue fixed quiz attempts and doubts in the same browser profile. |
| Enrolled Windows device | Run the device launcher and open `http://127.0.0.1:8765/device` | Local models support notes, questions and generated quizzes. Pending records retry while the launcher runs. |

## Start here

1. **Develop locally.** Follow [installation](docs/installation.md) for Python 3.11, uv, Node.js, npm and the Windows model setup. Use a separate development home and an unused port.
2. **Host a school.** Prepare a database and trusted TLS certificate using [school setup](docs/school.md). Copy [the INI example](school.local.example.ini) only for a new deployment. From the repository root run `.\start.bat`.
3. **Set up a laptop.** Issue a separate enrollment for each account. Extract the verified kit, run `.\install-device.ps1` with that enrollment and a new private home, then `.\start-device.ps1` with the same home. See the [teacher and student commands](docs/distributed-devices.md).
4. **Check the installation.** See [offline workflows and limitations](docs/offline.md) and [development and test instructions](docs/contributing.md).

## How the pieces fit

The React and TypeScript dashboard calls Python FastAPI through HTTP and WebSockets. FastAPI reads SQLite and local lesson files. Whisper transcribes recordings. The device kit uses llama.cpp with Qwen and a vision projector. Device launchers bind to loopback and exchange authorized records with the school over HTTPS. See [architecture](docs/architecture.md).

| Location | Responsibility |
| --- | --- |
| `dashboard/src`, `dashboard/public`, `dashboard/dist` | React code, static resources and the production Vite build served by FastAPI |
| `src/ila` | API, identity, storage, curriculum, AI, quiz and device logic |
| `scripts` | Model setup, packaging, installation and device startup |
| `tests`, `dashboard/test-*.mjs` | Python and browser checks. The browser scripts resolve Playwright from the dashboard. |
| `docs`, `notes` | Guides and educational examples. The kit includes the notes directory. |
| `.env.example`, `school.local.example.ini` | Development settings and school deployment templates |

**Known limitations.** Browser storage is specific to the origin and profile. Clearing it can lose pending work. Device sync transfers lesson text and selected records. Download binary attachments separately. Real classroom accuracy, resource needs and network trust require checks on the target laptops. Review generated answers before teaching from them.

[Windows school LAN deployment, offline learning and recovery](docs/school.md)

[Three-laptop installation, offline AI and verification report](docs/distributed-devices.md)

## School portals

From the repository root, run `.\.venv\Scripts\python.exe start.py` or open `start.bat`. On the first interactive development launch, the application prompts for an administrator. School mode requires an existing database and uses the home in `school.local.ini`. If both development database locations exist, select one explicitly with `ILA_HOME`.

For local development, open [Administration](http://127.0.0.1:8765/admin/login), [Teacher](http://127.0.0.1:8765/teacher/login) or [Student](http://127.0.0.1:8765/student/login). In Administration, use Classes to manage sections, then Students and Teachers to issue credentials and assign classes and subjects. Each portal includes a password change action.

The administration directory starts with Class 10, Section A. Add other supported classes later from Classes & Sections; each new class starts with Section A.
Administrators can permanently delete student or teacher accounts; deleting a student also removes their learning records, while deleting a teacher removes their lessons and assignments.

Student and teacher portals include private calendars for creating, editing and deleting events. Choose an in-app reminder from the event form; reminders appear while that user's portal is open.

Teachers can save a lesson draft in Lesson Studio and reopen it in the Lesson Library. Publishing stores the reviewed transcript and notes, creates class notifications and makes the dated lecture available in My Subjects. A quiz launched from that lecture uses its transcript and notes. The administration directory and teacher reports use the same SQLite database.



On-device lecture assistant for **SDG 4 (Quality Education)** — no cloud, no API keys, no internet
for local inference after setup. Shared school features require network access to the school host.

1. **Caption** a live lecture or uploaded recording with local Whisper.
2. **Summarise** it into grounded, timestamped notes (TextRank + a small local LLM).
3. **Ask** syllabus questions and get an answer that cites a retrieved NCERT passage — or a
   refusal when nothing clears the threshold.
4. **Practise** with deterministic MCQs and short answers whose difficulty adapts to a per-topic
   mastery estimate stored in SQLite.

It is built for low-end Windows hardware: CPU `int8` Whisper, a 0.8B-parameter notes model floor,
pure-Python BM25 + hashed-embedding retrieval (no FAISS/MiniLM), and an explainable mastery update
instead of a trained model. The default curriculum is NCERT/CBSE Class 8–10 Science and Mathematics.

```text
mic / file ──▶ adaptive VAD ──▶ utterance segmenter ──▶ faster-whisper (local) ──▶ caption events
                (noise floor)     (roll padding,          (int8 CPU by default)     final / partial
                                   forced splits)                                   + JSONL / WebSocket
                                                                                             │
                    ┌────────────────────────────────────────────────────────────────────────┤
                    ▼                            ▼                                           ▼
             grounded notes              syllabus Q&A                             adaptive quiz
          TextRank + Qwen3.5 GGUF      BM25 + hashed vectors                 deterministic bank +
          verifier + timestamps        citations or refusal                 EMA mastery + gaps
                    └────────────────────────────┬───────────────────────────────────────────┘
                                                 ▼
                                    SQLite + React dashboard
```

## One-Click Setup & Run (Windows)

**Use only on a dedicated development machine with port 8765 free.** The installer attempts to stop processes using that port. Never run it on a serving school host. Use [school deployment](docs/school.md) for a shared server.

```cmd
install-run.bat
```

This automated script will:
1. Detect Python. Use 64-bit Python 3.11 for Windows packaging.
2. Install dependencies with uv or pip.
3. Prepare Whisper base.en, Qwen 2B, the image projector and the pinned Windows runtime.
4. Launch the local FastAPI server and open your browser to `http://127.0.0.1:8765`.

*(PowerShell users can alternatively run `.\install-run.ps1`)*

---

## Manual Quick Start (Windows)

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -e ".[dev,llm]"

# one-time model downloads, then everything runs offline
ila download-model base.en     # ~145 MB captioning model
ila download-llm                # ~1.3 GB notes model (balanced profile)

ila devices          # find your microphone index
ila live             # live captions in the terminal
```

> `llama-cpp-python` has no PyPI wheel for every platform. If the install falls back to a source
> build (CMake/MSVC errors), use the project's CPU wheel index:
>
> ```powershell
> uv pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary llama-cpp-python
> ```
>
> Without it, captions and extractive notes still work; only abstractive rewriting is disabled.

Transcribe a recorded lecture and generate notes in one pass:

```powershell
ila transcribe .\lecture.mp3 --out .\lecture.events.jsonl --text-out .\lecture.txt --notes-out .\lecture.notes.md
```

Or generate notes from an existing transcript at any time:

```powershell
ila notes .\lecture.events.jsonl --out .\lecture.notes.md   # timestamps preserved
ila notes .\lecture.txt --profile potato                    # smallest model
ila notes .\lecture.txt --no-llm                            # extractive only, no model load
```

Ask a grounded question or practise with an adaptive quiz from the terminal (both fall back to the
built-in NCERT demo when no transcript file is supplied):

```powershell
ila ask "What is the discriminant?" --class-level 10 --subject maths
ila quiz --class-level 10 --subject maths --student demo-student --length 5
```

Check what this machine can run before a demo:

```powershell
ila doctor
```

No microphone at hand? Generate a spoken fixture with the Windows speech synthesizer:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\make_test_audio.ps1
ila transcribe tests\fixtures\sample_lecture.wav
```

Serve the local API and the built React dashboard:

```powershell
ila serve            # http://127.0.0.1:8765  (dashboard, REST, /ws/captions)
```

### Teacher Management & Authentication

ILA includes a built-in offline authentication engine with role-based access control (Student vs Teacher):

* Prefer the administration portal. The CLI example below uses placeholders. Command-line passwords can appear in shell history and process listings.
  ```powershell
  ila create-teacher --name "<display-name>" --id "<teacher-id>" --password "YOUR_TEMPORARY_PASSWORD"
  ```
* **Student Accounts**: Students create accounts with their name, roll number, and password. They are assigned to Class 10, Section A by default.
* **Teacher Accounts**: Teachers sign in with their name, teacher ID, and password. New teachers are provisioned by an administrator.
* **Local Account Storage**: Accounts and password hashes are stored in `~/.ila/data/ila.sqlite3` (Windows: `%USERPROFILE%\.ila\data\ila.sqlite3`). Set `ILA_HOME` to use another data directory.
* **Security & Offline Privacy**:
  * Passwords hashed with `bcrypt` (work factor 12).
  * Cryptographic session tokens with configurable expiration stored locally in SQLite (`auth_sessions`).
  * Role authorization guards student privacy: students cannot view teacher analytics or other students' progress.
  * Teachers have access to the **Teacher Analytics Suite**: classroom knowledge gap taxonomy, ML decision-tree diagnostic tiers, enrolled student directory, and longitudinal progress tracking.

### Troubleshooting

* **`Library cublas64_12.dll is not found`** — a CUDA GPU was detected but the CUDA 12 runtime is
  incomplete. ILA verifies the GPU with a short probe and automatically falls back to CPU. Install
  the CUDA 12 libraries or set `ILA_ASR__DEVICE=cpu` to skip the probe.
* **First run is slow** — the Whisper weights are downloaded once into `ILA_HOME/models`.
* **Captions never appear** — run `ila calibrate`; if your speech is less than ~8 dB above the
  measured noise floor, lower `ILA_VAD__START_MARGIN_DB`.
* **Notes are plain transcript sentences** — the notes model is missing or disabled. Run
  `ila doctor`, then `ila download-llm`; or accept the extractive fallback with `--no-llm`.
* **Note generation is very slow** — use `--profile potato`, lower `ILA_LLM__N_THREADS`, or reduce
  `ILA_LLM__BUDGET_S`; the pipeline falls back to extractive notes when the budget runs out.

## Implementation details

| Concern | How it is handled |
| --- | --- |
| Speech boundaries | Adaptive noise floor with hysteresis, 240 ms pre/post-roll, min-silence, min-speech and quiet-point splitting for over-long turns |
| No duplicated or flickering text | Utterances are transcribed once and finalized on pause; partials share an `utterance_id` and are replaced by the final |
| Names and jargon | Each final caption seeds the next Whisper prompt (`initial_prompt`) for spelling continuity |
| Hallucinations on silence | VAD gating **plus** a no-speech/log-probability confidence filter |
| CPU-only machines | faster-whisper with `int8`, configurable `cpu_threads`, measured realtime factor in every run |
| Testability | Segmenter, pipeline, retrieval, quiz and storage are hardware-free and covered by unit tests with synthetic audio |
| Syllabus grounding | Six NCERT Class 8–10 Science/Maths courses; chapter matching steers notes and Q&A |
| Answer safety | Extractive-first answers always cite retrieved passages; a hard score gate refuses unrelated questions |
| Quiz grounding | Every question is generated from a lecture/notes definition or statement; no invented options or answers |
| Adaptive mastery | Explainable bounded EMA per topic, difficulty recalculated after each answer, weakest-topic gaps for teachers |
| Persistence | SQLite via stdlib `sqlite3`: sessions, utterances, notes, quiz state, attempts and mastery |
| Offline deployment | Models live under `ILA_HOME`; set `ILA_ASR__LOCAL_FILES_ONLY=true` to forbid network access |

## Notes generation

Notes are **extractive-first**. TextRank picks the sentences that carry the lecture; only those
sentences are sent to the local model, in chunks that fit a 4k context. The model rewrites them into
a summary, key points and definitions, and every generated line is checked against the transcript:
unsupported lines are dropped and counted. If no model is installed, the runtime is missing, or the
time budget runs out, the selected sentences are returned verbatim with timestamps.

| Profile | Picked when | Model | Download | RAM |
| --- | --- | --- | --- | --- |
| `potato` | < 6.5 GB RAM or < 4 threads | Qwen3.5-0.8B Q4_K_M | ~0.53 GB | ~1.3 GB |
| `balanced` | 8–16 GB RAM (default) | Qwen3.5-2B Q4_K_M | ~1.28 GB | ~2.2 GB |
| `full` | 16 GB+ RAM and 8+ threads | Qwen3.5-4B Q4_K_M | ~2.74 GB | ~3.5 GB |

`ila doctor` detects the machine and reports the chosen profile. Override it with
`ila notes --profile potato` or `ILA_LLM__PROFILE=potato`. A hard time budget
(`ILA_LLM__BUDGET_S`, 90 s by default) limits the total cost per lecture; slower machines fall back
rather than making the user wait. The model file is a single GGUF under `ILA_HOME/models/llm`, and
nothing contacts the network at runtime.

Measured on the dev laptop with threads constrained to emulate a small machine: the 0.8B model with
2 threads generates at ~30 tok/s and peaks under 1 GB RSS; the 2B model with 5 threads reaches
~21 tok/s at ~2 GB. Both fit the "potato PC" target with room for Whisper alongside.

## Syllabus Q&A

Q&A is **retrieval-then-quote**, not free generation. Each final utterance, the generated notes and
the matched NCERT syllabus cards become passages in a `KnowledgeBase`. Retrieval fuses:

* BM25 over stemmed content words, and
* a 384-dimensional hashed lexical embedding (cosine similarity),

so ranking stays fast and deterministic on a CPU with no model download. The answer engine searches
lecture content only, extracts the best supporting sentence, and returns its chapter, timestamp and
retrieval score as citations. If the top passage does not clear `min_score` (0.16 by default), the
answer is a refusal with no citations. An optional local-LLM rewrite is accepted only when its
content words are supported by the retrieved excerpt.

The acceptance set contains 20 questions across all six demos. The current build cites the expected
NCERT chapter for **20/20**, and questions such as "Who won the 2011 cricket World Cup?" or "How do
you bake a chocolate cake?" are refused. Run `ila ask` or use the **Syllabus Q&A** dashboard tab.

## Adaptive quizzes

Questions are deterministic and grounded:

* definition MCQs (`Which option best defines "discriminant"?`),
* cloze MCQs built from a lecture sentence, and
* short-answer questions with keyword-based grading.

Generation filters noisy note headings, placeholders and formula fragments, so the bank is smaller
than a generic quiz generator but every item traces back to a lecture passage. Lecture questions are
preferred; master notes only top up a short bank.

Each answer updates a bounded exponential moving average for the topic:

```text
mastery ← mastery + α · (target − mastery)
```

where `target` is 1 for a correct answer and 0 for an incorrect one, and `α` grows with difficulty
and shrinks with slow responses. Mastery maps back to difficulty 1 (foundation), 2 (core) or 3
(challenge), so a correct streak raises difficulty and a wrong streak eases it.

### Knowledge Gap Diagnostics (Scikit-Learn ML Classifier)

Topic accuracy, normalized response latencies, attempts, and difficulty are evaluated using calibrated
**Decision Tree** and **Logistic Regression** classifiers (`src/ila/gaps.py`) to diagnose learning states:
- `Critical Gap` (Foundation tier, difficulty 1): severe misconception, low accuracy, or high hesitation.
- `Needs Review` (Core tier, difficulty 2): moderate understanding with retention inconsistencies.
- `Proficient` (Challenge tier, difficulty 3): fluent mastery ready for advanced HOTS problems.

### Auto-Remediation & Adaptive Feedback Loop

When a knowledge gap is diagnosed, students or teachers can launch an **Auto-Remediation Drill** (`src/ila/remediation.py`):
1. **Curriculum Concept Primer**: Generates grounded conceptual primers from NCERT textbooks using the local Qwen 3.5 LLM.
2. **Targeted Drill Items**: Produces fill-in-the-blank, true/false, short answer, and MCQ practice focusing on weak topics.
3. **Closing the Feedback Loop**: Immediate submission updates SQLite mastery with accelerated recovery credit (+0.08 remediation boost) and re-evaluates post-remediation diagnostics.

### Teacher Dashboard & SQLite Analytics

Available via the **👩‍🏫 Teacher Analytics & Gaps** dashboard tab (`/api/teacher/overview`):
- Classroom overview KPIs (total sessions, questions answered, average accuracy, response speed, class mastery).
- Topic mastery heatmap table with visual health badges (`Critical Gap`, `Needs Review`, `Proficient`).
- Individual student diagnostic drilldown with gap probabilities.
- SQLite saved lecture sessions history with metadata previews.

## Performance tuning

`int8` `base.en` on a modern laptop CPU transcribes at roughly **2–6× realtime** with beam size 5,
so finals land well under a second after a pause. Useful knobs:

```powershell
ila transcribe .\lecture.mp3 --model small.en        # better accuracy, slower
$env:ILA_ASR__COMPUTE_TYPE = "int8"
$env:ILA_ASR__BEAM_SIZE = "1"                        # fastest, slightly less accurate
$env:ILA_VAD__MIN_SILENCE_MS = "600"                 # fewer, longer captions
ila transcribe .\lecture.mp3 --no-partials           # batch mode: finals only
$env:ILA_LLM__PROFILE = "potato"                       # smallest notes model
$env:ILA_LLM__N_THREADS = "3"                          # leave a core for audio
$env:ILA_LLM__BUDGET_S = "45"                          # cap note generation time
$env:ILA_LLM__N_CTX = "2048"                           # less RAM on very small machines
```

Run `ila calibrate` in the room you will record in; it reports the measured noise floor and the
resulting speech gate.

## Configuration

Every setting is an environment variable (or `.env` entry) using `__` for nested keys:

| Variable | Default | Purpose |
| --- | --- | --- |
| `ILA_ASR__MODEL` | `base.en` | Whisper model (`tiny.en`, `base.en`, `small.en`, `medium.en`, `large-v3`) |
| `ILA_ASR__DEVICE` | `auto` | `cpu`, `cuda`, or `auto` |
| `ILA_ASR__COMPUTE_TYPE` | `int8` | `int8`, `int8_float16`, `float16`, `float32` |
| `ILA_ASR__LANGUAGE` | `en` | Language code, or unset for auto-detect |
| `ILA_ASR__LOCAL_FILES_ONLY` | `false` | `true` guarantees no network access |
| `ILA_VAD__START_MARGIN_DB` | `8` | Speech onset threshold above the noise floor |
| `ILA_VAD__MIN_SILENCE_MS` | `450` | Silence needed to end a caption |
| `ILA_VAD__MAX_SEGMENT_S` | `20` | Hard cap before a quiet-point split |
| `ILA_PARTIALS__ENABLED` | `true` | Live preview captions |
| `ILA_LLM__ENABLED` | `true` | Set `false` for extractive-only notes |
| `ILA_LLM__PROFILE` | `auto` | `potato`, `balanced`, `full`, or `auto` (hardware detection) |
| `ILA_LLM__MODEL_PATH` | unset | Explicit GGUF file, overrides the profile |
| `ILA_LLM__BUDGET_S` | `90` | Wall-clock budget for all model calls per lecture |
| `ILA_LLM__N_CTX` | `4096` | Context window; lower saves RAM |
| `ILA_LLM__N_THREADS` | `0` | `0` = physical cores minus one |
| `ILA_CURRICULUM__CLASS_LEVEL` | `10` | Default NCERT class (8, 9 or 10) |
| `ILA_CURRICULUM__SUBJECT` | `science` | Default subject (`science` or `maths`) |
| `ILA_AUDIO__DEVICE` | system default | Microphone index from `ila devices` |
| `ILA_SERVER__PORT` | `8765` | Local API/dashboard port |
| `ILA_HOME` | `~/.ila` | Model and data directory |
| `ILA_DATA_DIR` | `ILA_HOME/data` | Sessions, notes and `ila.sqlite3` |

`ila info` prints the fully resolved configuration.

## REST API

The dashboard talks only to the local FastAPI server (`127.0.0.1:8765`):

| Endpoint | Purpose |
| --- | --- |
| `GET /api/config` | Resolved ASR/notes/retrieval/quiz/storage metadata and curriculum catalogue |
| `GET /api/demo?class_level=&subject=` | Built-in NCERT demo lecture for offline demos and Q&A/quiz fallback |
| `POST /api/notes` | Grounded notes from caption lines or plain text |
| `POST /api/transcribe` | Upload audio/video (≤ 250 MB); returns finals and optional notes |
| `GET /api/ncert-notes`, `GET /api/ncert-notes/{unit}` | Generated Class 10 Maths master notes and pages |
| `POST /api/ask` | Grounded answer with citations, or a refusal; optional saved `session_id` |
| `POST /api/quiz/start` | Build a grounded quiz and return the first adaptive question |
| `POST /api/quiz/answer` | Grade one answer, update mastery and return the next question |
| `GET /api/students/{id}/gaps` | Weakest three topics and recommended difficulty |
| `POST/GET /api/sessions`, `GET /api/sessions/{id}` | Persist and reload lecture sessions |

Request/response models live in `src/ila/server.py`; the TypeScript contracts are in
`dashboard/src/types.ts`.

## WebSocket contract

Connect to `ws://127.0.0.1:8765/ws/captions`, send one config message, then read events:

```json
{"source": "mic", "device": null, "model": "base.en", "language": "en", "partials": true}
```

```json
{"type": "caption", "kind": "final", "utterance_id": 3, "text": "Entropy measures...",
 "start": 12.4, "end": 15.1, "latency_ms": 312.5, "schema": 1}
```

Messages: `status` → `ready` → `caption`* → `done`, or `error`. Send `{"action": "stop"}` to end
early. See `src/ila/server.py` for the full protocol.

## Layout

```text
src/ila/
  audio.py        microphone + file sources, device discovery, realtime pacing
  segmenter.py    adaptive VAD, roll padding, forced-split logic (pure, unit-tested)
  asr/            provider protocol + faster-whisper implementation
  pipeline.py     source -> segmenter -> ASR -> CaptionEvent stream
  events.py       event + session-summary contract shared with the dashboard
  server.py       FastAPI REST + WebSocket transport for dashboard, Q&A and quizzes
  hardware.py     RAM/CPU detection and profile thresholds (no psutil)
  notes.py        TextRank extraction, grounded LLM prompting, verification, Markdown
  curriculum.py   six NCERT courses, chapter matching and syllabus context
  demo.py         six built-in NCERT demo lectures used for offline demos/fallback
  retrieval.py    BM25 + hashed embeddings, citations, extractive/verified answers
  quiz.py         grounded question bank, grading, adaptive mastery and gaps
  storage.py      stdlib sqlite3 schema for sessions, quiz state, attempts and mastery
  llm/            provider protocol, llama.cpp backend, GGUF catalogue and download
  cli.py          live / transcribe / notes / ask / quiz / doctor / serve / calibrate
dashboard/        React + Vite + TypeScript teacher/student dashboard
tests/            segmentation, pipeline, notes, retrieval, quiz and storage tests
docs/             architecture, roadmap and evaluation plan
```

## Tests

```powershell
uv run --extra dev python -m pytest -q
uv run --extra dev ruff check .
```

The dev extra installs pytest, ruff and httpx. Most unit tests use a simulated
model, synthetic audio and temporary SQLite files. See [test prerequisites](docs/contributing.md) for browser, distributed and real-model tests.

## Roadmap

- **Phase 1 (done):** streaming captioning pipeline — capture, VAD, ASR, event stream, JSONL, WebSocket.
- **Phase 2 (done):** grounded notes — TextRank extraction, local Qwen3.5 rewrite, verifier, Markdown
  export, hardware profiles, SQLite session storage and REST endpoints.
- **Phase 3 (done):** syllabus retrieval and Q&A — NCERT curriculum matching, BM25 + hashed-embedding
  fusion, passage citations, refusal below threshold, CLI and dashboard.
- **Phase 4 (done):** grounded quizzes, adaptive difficulty, per-topic mastery and weakest-topic gaps,
  persisted in SQLite.
- **Phase 5 (in progress):** React dashboard with live captions, notes reader, Q&A and quiz views;
  one-click Windows install; packaging and end-to-end verification on the low-end target machine.

See `docs/architecture.md` for the contracts each phase must honour and `docs/roadmap.md` for the
12-week plan from the Phase-I review.
