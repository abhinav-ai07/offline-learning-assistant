# Offline Intelligent Lecture Assistant (ILA)

On-device lecture assistant for **SDG 4 (Quality Education)** — no cloud, no API
keys, and no internet for local inference after models are downloaded once.
Classroom audio and photos become transcripts, grounded notes, syllabus
answers and adaptive practice. Shared school features need network access to
the school host; standalone and enrolled-device modes keep working offline.

1. **Caption** a live lecture or an uploaded recording with local Whisper.
2. **Summarise** it into grounded, timestamped notes (TextRank + a small local LLM).
3. **Ask** syllabus questions and get an answer that cites a retrieved NCERT
   passage — or a refusal when nothing clears the threshold.
4. **Practise** with deterministic MCQs and short answers whose difficulty
   adapts to a per-topic mastery estimate stored in SQLite.

It is built for low-end Windows PCs: CPU `int8` Whisper with greedy batched
decoding, a 0.8 B-parameter notes-model floor, pure-Python BM25 +
hashed-embedding retrieval (no FAISS/MiniLM download), a vision projector
only for classroom photos, and an explainable mastery update instead of a
trained model. The default curriculum is NCERT/CBSE Class 8–10 Science and
Mathematics.

> Review generated answers before teaching from them. Grounding checks reduce
> invented content; they do not make the output authoritative.

## Contents

- [Deployment modes](#deployment-modes)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Feature catalogue](#feature-catalogue)
  - Live and file captioning · Fast uploaded-audio transcription (incl. Kannada/Hindi) ·
    Student transcription with syllabus gate · Grounded notes · Classroom photos (vision) ·
    NCERT curriculum & master notes · Ask ILA (grounded Q&A, FAQs, chat history) ·
    Adaptive quizzes, gap diagnostics & remediation · Auth, classes & school portals ·
    Doubts, notifications & calendar · Offline student browser (PWA/IndexedDB) ·
    Enrolled offline device & school exchange
- [CLI reference](#cli-reference)
- [REST API](#rest-api)
- [WebSocket & streaming contracts](#websocket--streaming-contracts)
- [Configuration](#configuration)
- [Performance tuning for low-end PCs](#performance-tuning-for-low-end-pcs)
- [Layout](#layout)
- [Tests](#tests)
- [Troubleshooting & limitations](#troubleshooting--limitations)

## Deployment modes

| Mode | Where to start | Works without the school server? |
| --- | --- | --- |
| **Standalone local** | `ila serve` / `ila live` / `ila transcribe`, or `.\start.bat` | Yes — everything local on loopback (`127.0.0.1:8765`) |
| **School (shared)** | HTTPS school address, then the admin/teacher/student portal (`start.py` + `school.local.ini`) | No — central APIs, reports and sync need a connection to the school host |
| **Student browser** | Download a published lesson, then open `/student/downloads` | Read cached lessons; fixed quiz attempts and doubts queue in the same browser profile and replay later |
| **Enrolled Windows device** | Device launcher → `http://127.0.0.1:8765/device`; issue one enrollment per account | Yes — local models do notes/questions/quizzes; pending records retry over HTTPS while the launcher runs |

Detailed guides: [installation](docs/installation.md) ·
[school setup](docs/school.md) · [distributed devices](docs/distributed-devices.md) ·
[offline workflows](docs/offline.md) · [architecture](docs/architecture.md) ·
[development checks](docs/contributing.md) · [roadmap](docs/roadmap.md).

**Project-folder storage (batch launchers).** `start.bat`, `install-run.bat`
and `install-run.ps1` force `ILA_HOME` to the repo-local `.ila` directory and
`ILA_ASR__MODEL_DIR` to `.ila/models`, so models/data live in the project
folder instead of `%USERPROFILE%\.ila`. Without the batch files, the default
resolution (in `src/ila/config.py`) is: `ILA_HOME` env var → project `.ila`
if it already contains models (and the global home does not) → `~/.ila` →
project `.ila` as a writable fallback. School mode (`start.py` +
`school.local.ini`) uses the absolute home configured there.

## Quick start

### One-click setup & run (Windows, development machine only)

Use only on a dedicated development machine with port 8765 free — the
installer tries to stop whatever is listening on that port. Never run it on a
serving school host (see [school deployment](docs/school.md)).

```cmd
install-run.bat
```

This detects Python 3.11, installs dependencies with uv or pip, prepares the
Whisper model, the Qwen notes model + image projector and the pinned
llama.cpp runtime, then launches the server and opens
<http://127.0.0.1:8765>. PowerShell users can run `.\install-run.ps1`
instead; `install-run.bat` prefers it when PowerShell is available.

### Manual setup (Windows)

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -e ".[llm,dev]"

# one-time model downloads, then everything runs offline
ila download-model base.en     # ~145 MB English captioning model
ila download-model base        # multilingual captioning model (Kannada/Hindi)
ila download-llm               # notes model for the detected hardware profile

ila devices                    # find your microphone index
ila live                       # live captions in the terminal
ila serve                      # http://127.0.0.1:8765  (dashboard, REST, WebSockets)
```

> `llama-cpp-python` has no PyPI wheel for every platform. If install falls
> back to a source build (CMake/MSVC errors), use the CPU wheel index:
>
> ```powershell
> uv pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary llama-cpp-python
> ```
>
> Without it, captions and extractive notes still work; only abstractive
> rewriting, classroom vision and device AI are disabled.

Try it end to end:

```powershell
ila transcribe .\lecture.mp3 --out .\lecture.events.jsonl --text-out .\lecture.txt --notes-out .\lecture.notes.md
ila notes .\lecture.events.jsonl --out .\lecture.notes.md    # timestamps preserved
ila notes .\lecture.txt --profile potato                    # smallest model
ila notes .\lecture.txt --no-llm                            # extractive only
ila ask "What is the discriminant?" --class-level 10 --subject maths
ila quiz --class-level 10 --subject maths --student demo-student --length 5
ila doctor                                                  # what this machine can run
```

No microphone handy? Generate a spoken fixture with the Windows speech
synthesizer (`scripts\make_test_audio.ps1`) and transcribe
`tests\fixtures\sample_lecture.wav`.

### School portals

From the repo root run `.\start.bat` (project `.ila`) or
`.\.venv\Scripts\python.exe start.py`. School mode requires an existing
database and the home configured in `school.local.ini`; if both database
locations exist, select one explicitly with `ILA_HOME`.

Portals: [Administration](http://127.0.0.1:8765/admin/login) ·
[Teacher](http://127.0.0.1:8765/teacher/login) ·
[Student](http://127.0.0.1:8765/student/login). The administration directory
starts with Class 10, Section A; add classes/sections, teachers, students and
class assignments there. See [Auth & school portals](#auth-classes--school-portals).

## How it works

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

The React + TypeScript dashboard (`dashboard/src`, built to `dashboard/dist`
by Vite) talks only to the Python FastAPI server (`src/ila/server.py`) over
HTTP, WebSockets and NDJSON streams. FastAPI reads/writes one SQLite database
(`src/ila/storage.py`, stdlib `sqlite3`) plus lesson/recording files under the
ILA home. Whisper transcribes; llama.cpp (local GGUF, optional vision
projector) rewrites notes and powers classroom-photo/device AI. Device
launchers bind to loopback and exchange records with the school over HTTPS
(`src/ila/device.py`, `src/ila/exchange.py`, `src/ila/device_routes.py`).

| Location | Responsibility |
| --- | --- |
| `dashboard/src`, `dashboard/public`, `dashboard/dist` | React portals/components, PWA manifest + icons, production Vite build served by FastAPI |
| `src/ila` | API, identity, storage, curriculum, ASR, notes, retrieval, quiz, device logic |
| `src/ila/asr` | ASR provider protocol + faster-whisper implementation |
| `src/ila/llm` | LLM provider protocol, llama.cpp backend, GGUF catalogue/profiles, download |
| `scripts` | Model setup, NCERT note/question generation, device kit build/install/start |
| `tests`, `dashboard/test-*.mjs` | Python unit/API tests and browser checks |
| `docs`, `notes`, `ncert_books` | Guides, pre-built master-note examples, source textbooks used to build banks/packs |
| `.env.example`, `school.local.example.ini` | Development settings and school deployment templates |

## Feature catalogue

### 1. Live captioning (microphone & file playback)

- **What:** Real-time captions in the terminal (`ila live`), the dashboard
  (`/ws/captions`, `/ws/live-mic`), or from a file paced at real time
  (`ila transcribe --realtime`). Finals land shortly after the speaker pauses;
  previews update while they talk.
- **How:** `src/ila/audio.py` streams mono float32 blocks from a microphone
  (`sounddevice`) or decodes a file (PyAV via faster-whisper). The energy VAD
  in `src/ila/segmenter.py` tracks an adaptive noise floor with hysteresis
  (start 8 dB / end 3 dB above the floor), 240 ms pre/post-roll, minimum
  speech 350 ms, and quiet-point splitting for over-long turns (hard cap 20 s).
  `src/ila/pipeline.py` transcribes each utterance **once**: partials (after
  1.2 s, refreshed every 2 s) share an `utterance_id` with the final and are
  replaced by it, so text is never duplicated or rewritten. Each final seeds
  the next decode as Whisper's `initial_prompt` for spelling continuity of
  names/jargon (`condition_on_previous_text=False` prevents prompt loops).
- **Quality gates:** finals with `no_speech_prob ≥ 0.6` **and**
  `avg_logprob ≤ −1.0` are dropped as likely hallucinations; text cleanup
  (`src/ila/text.py`) collapses word loops and rejects hallucination-prone
  scripts/glyph blocks and over-compressed segments. `ila calibrate` measures
  your room's noise floor and the resulting speech gate.

### 2. Fast uploaded-audio transcription (teacher & CLI uploads)

- **What:** Upload audio/video (teacher `POST /api/transcribe`, streaming
  variant `POST /api/transcribe/stream` returning NDJSON progress/final
  events) → timestamped transcript lines + optional notes, or the
  filesystem equivalent `ila transcribe <file>`.
- **How:** `FasterWhisperProvider.transcribe_file_batched`
  (`src/ila/asr/faster_whisper.py`) uses faster-whisper's
  `BatchedInferencePipeline` with its built-in Silero VAD: greedy decoding
  (`beam_size=1`) on CPU, batch size floored to 32 on CPU, 400 ms min-silence /
  100 ms pad, and chunk length 30 s (English) or 24 s (Kannada/Hindi, where
  multi-byte scripts use more BPE tokens and can overflow Whisper's 448-token
  output limit). The server runs this in a thread (`asyncio.to_thread`) under
  a transcription lock with a cached model registry
  (`REGISTRY.get(settings)` in `src/ila/server.py`), so uploads never block
  the event loop or reload the model per request.
- **Languages:** `resolve_asr_model()` automatically switches English-only
  models (`base.en`) to a cached multilingual checkpoint (`base`, `small`,
  `medium`, `large-v3`, `large-v3-turbo`) for `hi`/`kn`/auto-detect, because
  `.en` models cannot emit Devanagari/Kannada. Fixing the language
  (`ILA_ASR__LANGUAGE=kn`) also skips language-detection overhead. For
  Indic input the server previously ran a second full speech-to-English
  `translate` pass and discarded it; it now only does so when the native
  transcript looks collapsed (empty or < 40 chars), avoiding ~2× wasted work.
  Non-batched/streaming decode caps beam search on CPU (≤2) and uses greedy
  partials with at most beam 3 for finals, truncating partial windows to the
  last 12 s to stay ahead of live speech.
- **Speed target:** on a low-end i3 with the multilingual `base` model,
  `int8`, beam 1, batch 32 and fixed language, expect roughly an order of
  magnitude faster than realtime for file transcription (teens× on lecture
  audio). Larger models trade speed for accuracy; see
  [Performance tuning](#performance-tuning-for-low-end-pcs). Always restart
  the server after changing ASR/model settings — a running process keeps its
  loaded model.

### 3. Student transcription with syllabus gate

- **What:** Students upload their own study audio
  (`POST /api/student/transcribe`, plus `/stream` NDJSON variant). Audio that
  matches the syllabus is auto-sorted into the student's subject → chapter;
  off-topic audio is rejected with nothing saved.
- **How:** the transcript is matched against the NCERT chapter map
  (`src/ila/curriculum.py`); a top-match score below 1.5 (or no match) returns
  HTTP 400 “Rejected / insufficient syllabus correlation”. Accepted uploads
  are stored privately under the student's own recordings tree
  (`is_student_generated`, accessible only to that student) with the matched
  `subject`, `chapter_number/title` and `correlation_score` in the response.

### 4. Grounded notes generation

- **What:** Transcript lines (or plain text) → summary, key points and term
  definitions in Markdown with timestamps, via `ila notes`,
  `POST /api/notes`, and automatically after uploads. Teachers can regenerate
  notes for a saved lesson (`POST /api/teacher/lessons/{id}/regenerate-notes`).
- **How (`src/ila/notes.py`):** **extractive-first.** TextRank (TF-IDF cosine
  + PageRank) selects the most informative, non-redundant sentences — this
  always works with no model. Only those sentences are sent to a local GGUF
  model (`src/ila/llm/`, llama.cpp) in chunks that fit the context window,
  which rewrites them into summary/key-points/definitions. Every generated
  line must share content words with transcript evidence; unsupported lines
  are dropped and counted. If no model/runtime is present or the wall-clock
  budget (`ILA_LLM__BUDGET_S`, 90 s default) runs out, the selected sentences
  are returned verbatim with timestamps. Nothing touches the network.

| Profile | Picked when | Model (Q4_K_M) | Download | Approx. RAM |
| --- | --- | --- | --- | --- |
| `potato` | < 6.5 GB RAM or < 4 threads | Qwen3.5-0.8B | ~0.53 GB | ~1.3 GB |
| `balanced` (default) | 8–16 GB RAM | Qwen3.5-2B | ~1.28 GB | ~2.2 GB |
| `full` | 16 GB+ RAM and 8+ threads | Qwen3.5-4B | ~2.74 GB | ~3.5 GB |

`ila doctor` detects RAM/cores (`src/ila/hardware.py`, no psutil) and reports
the chosen profile; override with `--profile` or `ILA_LLM__PROFILE`. Model
files are SHA-pinned in `src/ila/llm/profiles.py` and stored under
`ILA_HOME/models/llm`.

### 5. Classroom photos (local vision)

- **What:** Teachers photograph the board/worksheets in Lesson Studio; the
  notes incorporate what the images show (observations merged with the
  transcript).
- **How (`src/ila/classroom.py`):** up to 6 PNGs per upload (each ≤ 10.5 MB,
  header/dimension-validated ≤ 1600 px, re-encoded by the studio before
  upload) are sent to a **local** `llama-server` process
  (`.ila/runtime/llama-server.exe`) running the balanced Qwen model plus the
  `mmproj-F16.gguf` vision projector, serialized behind a lock. Image-based
  classroom notes require the balanced profile; without the runtime/model the
  feature degrades to transcript-only notes. The same local-model helper
  powers the enrolled-device workspace (text-only mode there).

### 6. NCERT curriculum, master notes & question banks

- **Curriculum map (`src/ila/curriculum.py`):** the six courses (Class 8/9/10 ×
  Science/Maths) with chapter titles/keywords. Transcripts are matched to
  chapters by title/term overlap and explicit “chapter N” mentions; the match
  steers the notes prompt (terminology hints only — facts still come from the
  transcript/verifier), the student-transcription gate, and chapter filtering
  in Ask ILA/quizzes. APIs: `GET /api/classes`,
  `/api/classes/{level}/subjects`, `.../subjects/{subject}/chapters`,
  `.../timetable`; CLI: `ila syllabus`.
- **Master notes:** pre-built Class 10 note packs are served at
  `GET /api/ncert-notes` and `GET /api/ncert-notes/{unit}` (generated by
  `scripts/generate_ncert_notes.py` / `build_html_notes.py` from
  `ncert_books/`; examples in `notes/`). A published lesson's notes for a
  chapter are also reachable at `GET /api/lecture-notes/{chapter_number}`.
- **Question banks:** curated Class 10 Maths questions
  (`src/ila/ncert_math_questions.py`) and parameterized Science/Maths problem
  generators (`src/ila/ncert_science_problems.py`, built by
  `scripts/build_ncert_question_bank.py`) top up lesson-grounded quizzes and
  feed chapter FAQs. `src/ila/demo.py` provides six built-in demo lectures
  (`GET /api/demo`) so Q&A/quizzes work offline before any upload.

### 7. Ask ILA — grounded Q&A, FAQs & chat history

- **What:** Students/teachers ask syllabus questions
  (`POST /api/ask`, `ila ask`) and get a cited answer or an explicit refusal;
  the student **Ask ILA** view adds chapter-scoped FAQs and persistent chats.
- **How (`src/ila/retrieval.py`):** retrieval-then-quote, not free
  generation. Utterances, notes and NCERT cards become passages in a
  `KnowledgeBase`; ranking fuses BM25 over stemmed words with a
  384-dimensional hashed lexical embedding (word/bigram/character features,
  cosine similarity) plus an exact-phrase bonus — stdlib only, no embedding
  model download. The answer quotes the best supporting sentence with chapter,
  timestamp and score citations; below `min_score` (0.16) it refuses with no
  citations. An optional local-LLM rewrite is accepted only when its content
  words are supported by the retrieved excerpt. Selecting a chapter in Ask
  ILA restricts retrieval to that chapter.
- **FAQs (`src/ila/faqs.py`):** `GET /api/student/ask-faqs` merges
  subject-general study FAQs, chapter-specific NCERT-derived FAQs and FAQs a
  teacher published from student doubts (doubt response with
  publish/edit/both — see §9). Chat history is persisted per student
  (`GET/POST/DELETE /api/student/ask-chats`, `ask_chats` table) with
  subject/chapter context.

### 8. Adaptive quizzes, gap diagnostics & remediation

- **Quizzes (`src/ila/quiz.py`):** deterministic, grounded items —
  definition MCQs, cloze MCQs from lecture sentences, and short answers with
  keyword/semantic grading (`POST /api/quiz/start` → `/answer`; CLI
  `ila quiz`). Generation filters headings/placeholders/formula fragments and
  prefers lecture passages, topping up from master notes/NCERT banks. Every
  item keeps chapter/timestamp provenance. Adaptive difficulty (1 foundation ·
  2 core · 3 challenge) follows a bounded-EMA per-topic mastery
  (`mastery ← mastery + α·(target − mastery)`, α scaled by difficulty and
  response speed), persisted per student/topic in SQLite.
- **Gap diagnostics (`src/ila/gaps.py`, scikit-learn):** topic accuracy,
  response latency, attempts and difficulty feed calibrated **Decision Tree**
  and **Logistic Regression** classifiers that label each topic
  `critical_gap` / `needs_review` / `proficient` with a gap probability and
  recommended difficulty. Exposed via `GET /api/students/{id}/gaps`,
  `GET /api/teacher/gaps`, student progress and teacher overview/insights.
- **Remediation (`src/ila/remediation.py`):** “Auto-Remediation Drill”
  generates targeted cloze / true-false / short-answer / MCQ items plus a
  concept primer for a weak topic, grounded in NCERT material/lecture notes
  via the local LLM (`POST /api/remediation/generate`); submitting
  (`POST /api/remediation/submit`) applies a +0.08 mastery recovery credit
  (capped at 1.0) and re-diagnoses. Practice views:
  `GET /api/student/practice`, lesson quizzes, and offline-queued attempts
  (§10). Teacher analytics (`GET /api/teacher/overview`,
  `/improvement`, `/activity`, `/students/{id}`) surface mastery heatmaps,
  KPIs and drilldowns from the same tables.

### 9. Auth, classes & school portals

- **Identity (`src/ila/auth.py`, `storage.py`):** bcrypt password hashing
  (work factor 12), `secrets.token_urlsafe` session tokens in SQLite
  (14 days, 30 with remember-me), role guards (`admin` / `teacher` /
  `student`) enforced per-endpoint (`require_teacher` / `require_student`).
  Login/me/password-change: `POST /api/auth/login`, `GET /api/auth/me`,
  `POST /api/auth/password`. Students self-register (name + roll number +
  password, enrolled Class 10 §A by default); teachers/admins are provisioned
  by an administrator (`ila create-admin` / `ila create-teacher`, or the
  Administration portal: classes/sections, account create/edit/delete —
  deleting a student removes their learning records, deleting a teacher
  removes their lessons/assignments).
- **Teacher portal:** assigned classes/subjects only (enforced on upload and
  lesson APIs); Lesson Studio (mic/file/images → transcript + notes) saves
  drafts reopened in the Lesson Library; publishing stores transcript/notes,
  notifies the class and makes the lecture available under My Subjects
  (`/api/teacher/lessons` CRUD + `publish`/`archive`/`regenerate-notes`,
  lesson file attachments, class timetable). Quiz-from-lesson uses that
  lesson's transcript/notes.
- **Student portal:** overview/progress, My Subjects → chapters → lessons
  (notes Markdown + PDF viewer, recording/file downloads, activity and
  completion tracking), transcript view, Study Builder, practice quizzes.
  Key APIs: `GET /api/student/overview|progress|subjects|lessons/{id}`,
  `.../download`, `.../files/{id}`, `.../recording`, `POST .../results`
  (sync answers) `.../activity`, `.../complete`.
- **Calendar & reminders:** per-user private events
  (`/api/calendar/events` CRUD) with optional in-app reminders while that
  user's portal is open (`dashboard/src/features/useCalendarReminders.tsx`).
- **Doubts, FAQs & notifications:** students submit doubts
  (`POST /api/student/doubts`); teachers view/respond
  (`/api/teacher/doubts`, `.../{id}/response`) privately or by publishing an
  FAQ (`/api/student/faqs`, `/api/teacher/faqs`). Notifications are stored,
  listed/read/cleared (`/api/student/notifications*`, `DELETE /api/notifications`)
  and pushed live over `/ws/events`. Teacher doubt inbox badges poll/subscribe
  via `useDoubtNotifications`.

### 10. Offline student browser (PWA + IndexedDB queue)

- **What:** a student downloads a published lesson once; afterwards the
  lesson reads offline in the same browser profile, and fixed quiz attempts
  and doubts made offline queue and sync when connectivity returns.
- **How (`dashboard/src/offline.ts`):** the dashboard is a PWA
  (`dashboard/public/manifest.webmanifest` + icons, service-worker build).
  Lesson bundles (lesson detail, FAQs, questions, attachment and recording
  blobs) are stored in IndexedDB (`ila-school`: `downloads`, `inbox`,
  `pending` stores, keyed by owner). Pending events replay against
  `POST /api/student/lessons/{id}/results` and `.../doubts`.
- **Limitations:** browser storage is per-origin/per-profile and clearing it
  loses queued work; download binary attachments separately from lesson text
  where noted.

### 11. Enrolled offline device & school exchange

- **What:** a laptop enrolled to one school account works fully offline —
  local notes (audio/photos), Ask and generated quizzes, a local library —
  and syncs authorized records to the school over HTTPS whenever online.
- **How:** an admin issues a per-account enrollment from the school host
  (`src/ila/device.py`: validates the active account, requires an HTTPS
  school origin, registers a device digest + token in `exchange.sqlite3`).
  `scripts/install-device.ps1` installs a verified kit (built by
  `scripts/build_device_kit.py`) into a fresh private home;
  `scripts/start-device.ps1` launches the loopback server and a durable sync
  worker. The workspace UI is one static page (`src/ila/device.html` at
  `GET /device`); APIs are registered in `src/ila/device_routes.py`:
  `GET /api/device/library`, `POST /api/device/save/{kind}`
  (note/lesson/faq/doubt/reply with role checks + optimistic-concurrency on
  note edits), `POST /api/device/notes` (audio and/or photos → classroom
  notes), `POST /api/device/ai/{ask|quiz}` (local LLM over the device library,
  schema-validated 3-question quizzes), `POST /api/device/quiz/{key}/attempt`
  (idempotent by attempt receipt — resubmitting different answers conflicts).
- **Exchange (`src/ila/exchange.py`):** append-only, immutable entries
  (`lesson`, `faq`, `reply`, `result`, `activity`, `doubt`) submitted/fetched
  via `POST/GET /api/school/exchange`; teacher device reports at
  `GET /api/teacher/device-records`. Private notes and generated quizzes stay
  on the device library; only the entry kinds above sync.

### 12. Storage & configuration plumbing

- **SQLite (`src/ila/storage.py`):** one stdlib-`sqlite3` database —
  roles/users/auth_sessions, sessions/utterances/notes, quiz_sessions/
  lesson_quizzes/quiz_attempts/mastery, academic_classes/sections/
  teacher_class_assignments/student_enrollments, subjects/chapters/lessons/
  lesson_files/lesson_documents, offline_quizzes/results, lesson_activity/
  completions, student_doubts/doubt_faqs, ask_chats, notifications,
  calendar_events, assignments/timetables, remediation_records. Uploaded
  recordings/attachments live as files under
  `<data-dir>/../recordings/...` next to the database. Session APIs:
  `POST/GET /api/sessions`, `GET /api/sessions/{id}`.
- **Settings (`src/ila/config.py`):** pydantic-settings, every value
  overridable via `ILA_*` env vars / `.env` with `__` nesting
  (`ILA_ASR__MODEL`, `ILA_VAD__MIN_SILENCE_MS`, …). `ila info` prints the
  fully resolved configuration. See [Configuration](#configuration).
- **Launchers:** `start.py` handles port-8765 reuse/conflict detection,
  dashboard rebuild-if-stale, TLS (`school.local.ini`) and browser opening
  only after `GET /api/health` succeeds; `ila serve` is the plain uvicorn
  entry point. The server binds loopback by default; school deployments bind
  the configured LAN host behind HTTPS.

## CLI reference

Entry point `ila` (`src/ila/cli.py`). Common options: `--model`, `--language`,
`--verbose/-v`, `--no-partials` where applicable.

| Command | Purpose |
| --- | --- |
| `ila live [--device N]` | Live microphone captions in the terminal |
| `ila transcribe <file>` | Transcribe audio/video; `--out` JSONL events, `--text-out` transcript, `--notes-out` Markdown notes, `--realtime` pacing |
| `ila notes <events.jsonl\|transcript.txt>` | Grounded notes; `--profile`, `--no-llm`, `--out` |
| `ila ask "<question>" [--class-level 8\|9\|10] [--subject science\|maths]` | Grounded syllabus answer with citations, or a refusal |
| `ila quiz [--length N] [--student ID]` | Adaptive grounded quiz session in the terminal |
| `ila doctor` | Hardware + model/profile readiness report |
| `ila syllabus` | Print the NCERT chapter catalogue |
| `ila serve [--host H] [--port P] [--open]` | Serve dashboard + REST/WebSocket API |
| `ila devices` | List microphone input devices |
| `ila calibrate` | Measure room noise floor / speech gate |
| `ila download-model <name>` | Download a Whisper checkpoint into `ILA_HOME/models` |
| `ila download-llm [--profile potato\|balanced\|full]` | Download the pinned Qwen GGUF for a profile |
| `ila info` | Print resolved settings |
| `ila create-admin` | Interactive administrator creation |
| `ila create-teacher --name/--id/--password` | Provision a teacher (prefer the admin portal; CLI passwords can leak via shell history) |

## REST API

Base: `http://127.0.0.1:8765` (standalone/device) or the school HTTPS origin.
Auth: `Authorization: Bearer <session-token>` for portal/device routes.
Request/response models live in `src/ila/server.py` (+ `device_routes.py`);
TypeScript contracts in `dashboard/src/types.ts` / `api.ts`.

| Area | Endpoints (purpose) |
| --- | --- |
| Core | `GET /api/health`, `GET /api/config`, `GET /api/devices`, `GET /api/demo`, `GET /api/lecture-notes/{chapter}` |
| Captions/notes | `POST /api/notes`, `POST /api/transcribe`, `POST /api/transcribe/stream` (NDJSON), `POST /api/notes/images`, `GET /api/notes/images/{filename}` |
| NCERT packs | `GET /api/ncert-notes`, `GET /api/ncert-notes/{unit}`, `GET /api/classes`, `GET /api/classes/{level}/subjects`, `.../chapters`, `.../timetable` |
| Ask / quiz / remediation | `POST /api/ask`, `POST /api/quiz/start`, `POST /api/quiz/answer`, `GET /api/students/{id}/gaps`, `POST /api/remediation/generate`, `POST /api/remediation/submit` |
| Auth & admin | `POST /api/auth/login`, `POST /api/auth/password`, `GET /api/auth/me`, `POST /api/admin/classes`, `POST /api/admin/sections`, `GET /api/admin/school`, `POST/PUT/DELETE /api/admin/accounts[/{id}]` |
| Teacher | `GET /api/teacher/overview|classes|lessons|activity|students|gaps|improvement|doubt-notifications`, `POST/GET /api/teacher/lessons`, `GET/PUT /api/teacher/lessons/{id}`, `POST .../publish|archive|regenerate-notes`, `POST .../files`, `GET /api/teacher/students/{id}`, `GET /api/teacher/device-records` |
| Student | `GET /api/student/overview|progress|subjects|practice|doubt-teachers|offline-inbox|notifications`, `GET /api/student/lessons/{id}[/download\|/files/{fid}\|/recording]`, `POST .../results|activity|complete`, `GET/POST /api/student/doubts`, `GET /api/student/faqs`, `GET /api/student/ask-faqs`, `GET/POST/DELETE /api/student/ask-chats[/{id}]`, `POST /api/student/notifications/{id}/read` |
| Student upload | `POST /api/student/transcribe`, `POST /api/student/transcribe/stream` (NDJSON; syllabus-gated, §3) |
| Doubts & FAQs (teacher) | `GET /api/teacher/doubts|faqs`, `POST /api/teacher/doubts/{id}/view`, `POST .../{id}/response` (reply / publish FAQ / both) |
| Calendar | `GET/POST /api/calendar/events`, `PUT/DELETE /api/calendar/events/{id}` |
| Sessions | `POST/GET /api/sessions`, `GET /api/sessions/{id}` |
| Device workspace | `GET /device`, `GET /api/device/library`, `POST /api/device/save/{kind}`, `POST /api/device/notes`, `POST /api/device/ai/{ask\|quiz}`, `POST /api/device/quiz/{key}/attempt` |
| School exchange | `POST/GET /api/school/exchange` |
| Dashboard | `GET /` serves `dashboard/dist` (or a “not built” notice in dev) |

## WebSocket & streaming contracts

- **`ws://127.0.0.1:8765/ws/captions`** — send one config message, then read events:

  ```json
  {"source": "mic", "device": null, "model": "base.en", "language": "en", "partials": true}
  {"type": "caption", "kind": "final", "utterance_id": 3, "text": "...", "start": 12.4, "end": 15.1, "latency_ms": 312.5, "schema": 1}
  ```

  Sequence: `status` → `ready` → `caption`* → `done`, or `error`.
  Send `{"action": "stop"}` to end early. File mode:
  `{"source": "file", "path": "...", "realtime": true}` (server-side path —
  loopback/standalone only). **`ws://…/ws/live-mic`** streams live-mic
  captions with the streaming decode path of §2; **`ws://…/ws/events`**
  pushes realtime app events (notifications, doubt/FAQ updates) to portals.
- **Upload streaming:** `POST /api/transcribe/stream` and
  `POST /api/student/transcribe/stream` return `application/x-ndjson`
  (progress events, then final transcript/notes payload) so long files —
  e.g. a 26-minute Kannada lecture — show progress instead of hanging blank.

## Configuration

Defaults below are the code defaults in `src/ila/config.py` (`ila info`
prints the resolved values; `.env` uses the same `ILA_<SECTION>__<FIELD>`
names).

| Variable | Default | Purpose |
| --- | --- | --- |
| `ILA_HOME` | per resolution rules above | ILA root: `models/` + `data/` underneath |
| `ILA_DATA_DIR` | `ILA_HOME/data` | SQLite DB (`ila.sqlite3`), recordings |
| `ILA_ASR__MODEL_DIR` | `ILA_HOME/models` | Whisper checkpoint cache root |
| `ILA_ASR__MODEL` | `base.en` | Whisper model (`base`, `small`, `medium`, `large-v3-turbo`, …; `.en` = English-only) |
| `ILA_ASR__DEVICE` | `cpu` | `cpu`, `cuda`, or `auto` (CUDA is probed; broken runtimes fall back to CPU) |
| `ILA_ASR__COMPUTE_TYPE` | `int8` | `int8`, `int8_float16`, `float16`, `float32` |
| `ILA_ASR__CPU_THREADS` | `0` (auto) | CTranslate2 threads; clamped in the loader |
| `ILA_ASR__BEAM_SIZE` | `1` (greedy) | Raise for accuracy at large speed cost, esp. on CPU |
| `ILA_ASR__BATCH_SIZE` | `32` | Batched file transcription batch (CPU floor 32 in code) |
| `ILA_ASR__LANGUAGE` | `en` | Language code (`en`, `hi`, `kn`, …) or unset for auto-detect (slower) |
| `ILA_ASR__LOCAL_FILES_ONLY` | `true` | Forbid network model downloads at runtime |
| `ILA_ASR__NO_SPEECH_THRESHOLD` / `ILA_ASR__LOGPROB_THRESHOLD` | `0.6` / `-1.0` | Hallucination-drop gates for finals |
| `ILA_AUDIO__SAMPLE_RATE`, `ILA_AUDIO__BLOCK_MS`, `ILA_AUDIO__DEVICE` | `16000`, `40`, unset | Capture format / mic index (`ila devices`) |
| `ILA_VAD__FRAME_MS`, `ILA_VAD__START_MARGIN_DB`, `ILA_VAD__END_MARGIN_DB` | `30`, `8`, `3` | Adaptive-VAD framing and hysteresis |
| `ILA_VAD__MIN_SILENCE_MS`, `ILA_VAD__MIN_SPEECH_MS`, `ILA_VAD__MAX_SEGMENT_S` | `450`, `350`, `20` | Utterance end / keep / hard-cap rules |
| `ILA_VAD__PRE_ROLL_MS`, `ILA_VAD__POST_ROLL_MS` | `240`, `240` | Context kept around speech edges |
| `ILA_PARTIALS__ENABLED`, `ILA_PARTIALS__AFTER_S`, `ILA_PARTIALS__INTERVAL_S` | `true`, `1.2`, `2.0` | Live preview captions |
| `ILA_LLM__ENABLED`, `ILA_LLM__PROFILE`, `ILA_LLM__MODEL_PATH` | `true`, `auto`, unset | Abstractive notes on/off, hardware profile, explicit GGUF override |
| `ILA_LLM__BUDGET_S`, `ILA_LLM__N_CTX`, `ILA_LLM__N_THREADS`, `ILA_LLM__CHUNK_CHARS` | `90`, `4096`, `0`, `3400` | Per-lecture time budget; context/RAM/thread knobs |
| `ILA_LLM__MODEL_DIR` | `ILA_HOME/models/llm` (project `models/llm` if present) | GGUF location |
| `ILA_CURRICULUM__CLASS_LEVEL`, `ILA_CURRICULUM__SUBJECT`, `ILA_CURRICULUM__AUTO_MATCH` | `10`, `science`, `true` | Default NCERT course + chapter matching |
| `ILA_SERVER__HOST`, `ILA_SERVER__PORT` | `127.0.0.1`, `8765` | Local API/dashboard bind |
| `ILA_TLS_CERT`, `ILA_TLS_KEY`, `ILA_PUBLIC_HOST` | unset | School HTTPS (via `school.local.ini`) |

## Performance tuning for low-end PCs

- **Transcription (the big win):** greedy decode + batched pipeline +
  Silero VAD. Keep `ILA_ASR__BEAM_SIZE=1`, `ILA_ASR__BATCH_SIZE=32`,
  `ILA_ASR__COMPUTE_TYPE=int8`, `ILA_ASR__DEVICE=cpu` for CPU-only machines.
  For Kannada/Hindi use a **multilingual** model — `base` is the fastest
  usable one on an i3; `small` is more accurate but slower; `base.en` cannot
  output Indic scripts at all. Fix `ILA_ASR__LANGUAGE=kn` instead of
  auto-detect. Measured on the dev machine (multilingual `base`, the settings
  above): a 120 s Kannada clip transcribed in ~9 s (~13× realtime); a
  26-minute file should finish in a few minutes, not 15+. Restart the server
  after changing model/settings.
- **Live mode:** `--no-partials` (finals only) and a higher
  `ILA_VAD__MIN_SILENCE_MS` (fewer, longer captions) reduce decode calls;
  `ila calibrate` first if captions miss quiet speech.
- **Notes:** `--profile potato` / `ILA_LLM__PROFILE=potato`, lower
  `ILA_LLM__N_CTX` (2048) and `ILA_LLM__BUDGET_S` (45) — over-budget lectures
  fall back to extractive notes rather than hanging. `--no-llm` skips model
  load entirely.
- The notes pipeline is tuned so Whisper + a small Qwen coexist: e.g. the
  0.8 B model at 2 threads on the dev laptop measured ~30 tok/s under 1 GB
  RSS; the 2 B model at 5 threads ~21 tok/s at ~2 GB.

## Layout

```text
src/ila/
  audio.py          microphone + file sources, device discovery, realtime pacing
  segmenter.py      adaptive VAD, roll padding, forced-split logic (pure, unit-tested)
  pipeline.py       source -> segmenter -> ASR -> CaptionEvent stream
  events.py         caption-event + session-summary contract shared with the dashboard
  asr/              provider protocol + faster-whisper implementation (batched file path)
  server.py         FastAPI REST + WebSocket/NDJSON transport, portals, uploads
  device_routes.py  enrolled-device workspace + school exchange routes
  device.py         enrollment issue/verify, launcher helpers, sync worker
  exchange.py       immutable school exchange entries (SQLite)
  auth.py           bcrypt hashing, session tokens, role helpers
  storage.py        stdlib sqlite3 schema: users, lessons, quizzes, mastery, doubts, …
  curriculum.py     six NCERT courses, chapter matching, syllabus context
  demo.py           six built-in NCERT demo lectures (offline fallback)
  ncert_*           curated/parameterized NCERT question banks
  retrieval.py      BM25 + hashed embeddings, citations, refusal-gated answers
  faqs.py           chapter/general FAQs (+ published teacher FAQs from the store)
  notes.py          TextRank extraction, grounded LLM prompting, verifier, Markdown
  classroom.py      local llama.cpp vision notes from board photos
  quiz.py           grounded question bank, grading, adaptive mastery
  gaps.py           scikit-learn gap diagnostics (decision tree + logistic regression)
  remediation.py    targeted drills + primer for diagnosed gaps, mastery recovery
  llm/              provider protocol, llama.cpp backend, GGUF catalogue/profiles, download
  hardware.py       RAM/CPU detection and profile thresholds (no psutil)
  text.py           transcript cleanup / hallucination filtering
  config.py         pydantic-settings; ILA_HOME resolution (project .ila preferred)
  cli.py            live / transcribe / notes / ask / quiz / doctor / serve / calibrate / …
dashboard/          React + Vite + TypeScript portals; PWA manifest/icons; test-*.mjs
scripts/            setup_classroom, NCERT generators, device kit build/install/start
tests/              Python tests (synthetic audio/models, temp SQLite) + fixtures
docs/               installation, school, distributed devices, offline, architecture, roadmap
start.py / start.bat / install-run.*   Windows launchers (port handling, model/home setup)
```

## Tests

```powershell
uv run --extra dev python -m pytest -q
uv run --extra dev ruff check .
```

Most unit tests use a simulated model, synthetic audio and temporary SQLite
files — no microphone, GPU or network needed. Browser/distributed/real-model
checks are described in [docs/contributing.md](docs/contributing.md).
Key suites: `test_segmenter`, `test_pipeline`, `test_notes`, `test_retrieval`,
`test_quiz`, `test_storage`, `test_auth*`, `test_classroom`,
`test_student_transcribe`, `test_distributed_devices`, `test_offline_school`,
`test_school_day`, `test_academic_workflows`.

## Troubleshooting & limitations

- **`Library cublas64_12.dll is not found`** — a CUDA GPU was detected but the
  CUDA 12 runtime is incomplete. ILA probes the GPU with a short inference and
  falls back to CPU automatically; set `ILA_ASR__DEVICE=cpu` to skip the probe.
- **Kannada/Hindi upload produces nothing or garbage** — you used an
  English-only (`.en`) model or English language setting. Download a
  multilingual model once (`ila download-model base`), set language `kn`/`hi`,
  and restart the server. Missing-cache errors name the model and directory.
- **Transcription seems to hang** — check you restarted after config/model
  changes, use the streaming endpoint for progress, and confirm the server
  process is the new one (port 8765 reuse in `start.py` can keep an old
  server alive — stop it and relaunch).
- **Captions never appear** — run `ila calibrate`; if your speech is < ~8 dB
  above the measured noise floor, lower `ILA_VAD__START_MARGIN_DB`.
- **Notes are plain transcript sentences** — the notes model is missing or
  disabled: `ila doctor`, then `ila download-llm`; or accept the extractive
  fallback with `--no-llm`.
- **Known limitations:** browser offline storage is origin/profile-specific
  (clearing it loses queued work); device sync transfers lesson text and
  selected records — download binary attachments separately; classroom
  accuracy, resource needs and network trust must be validated on the target
  laptops; standalone mode binds loopback only — do not expose it to a LAN
  without the school HTTPS setup.
