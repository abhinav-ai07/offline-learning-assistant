# Architecture

## School application

All three portals run from the same local FastAPI process and React build. Each portal authenticates a school ID against a bcrypt hash. FastAPI checks the session and role for each protected operation. A local administrator provisions the first administration account using the launcher.

| Portal | Navigation | Data scope |
| --- | --- | --- |
| Administration | Overview, Classes, Students, Teachers | School directory, enrollment, assignments and credentials |
| Teacher | Overview, My Classes, Lesson Studio, Lesson Library, Student Activity, Performance | Assigned rosters and subjects, owned lessons |
| Student | Overview, My Subjects, Ask ILA, Adaptive Quizzes, My Progress | Personal learning records and published lessons for the enrolled class |

### SQLite and files

The launcher selects `.ila/data/ila.sqlite3`. Users have one of three roles. Authentication sessions reference users. Class level and section name identify a section. Each student enrollment connects a user to one section. Each teaching assignment connects a user to a class, section and subject. Subjects contain numbered chapters. Each lesson records its teacher, class, section, subject, chapter and teaching date.

Lessons progress from draft to review and explicit publication. Published status and time live on the lesson. Publication writes class notifications in the same SQLite transaction. Lesson activity and completion track access, reading and quiz outcomes. A lesson quiz connects its quiz session, lesson and student. Attempts retain the engine's question, topic, answer, difficulty, grading and timing. Mastery retains the existing exponential moving average. Historical learning records can use the earlier school identifier.

Recordings live under `recordings/class_<level>/<subject>/<teacher-id>/`. Published transcript and Markdown revisions live under `transcripts/` and `notes/` by class and subject. The lesson stores the recording path. Its document record stores both revision paths. Existing inline transcripts and notes remain readable. Upgrades use the SQLite backup API to snapshot older databases under `backups/` before applying additive changes. Older tables retain their original keys so legacy data can be opened.

### Daily workflow

The administrator enrolls students and assigns a teacher. The teacher chooses an assignment and chapter, captures a lecture, reviews the transcript, generates local notes and publishes. Students follow a notification or open the lecture through My Subjects. Ask ILA uses classroom material with the available NCERT index. The lesson quiz uses the existing adaptive engine. Reading activity, graded answers and mastery feed the teacher's roster, student history and performance reports.



## Goal

A single offline pipeline that turns a lecture into structured study material. The caption event
stream is the only audio-dependent stage; notes, Q&A and quizzes all consume its text rather than
re-processing audio.

```text
audio ──▶ caption events ──┬──▶ grounded notes ──┐
                           ├──▶ knowledge base ──┼──▶ Q&A  (citations or refusal)
                           └──▶ question bank ───┘──▶ quiz (EMA mastery + gaps)
                                                        │
                                                        ▼
                                             SQLite ──▶ REST ──▶ React dashboard
```

```text
                   ┌──────────────────────────────────────────────┐
 audio device  ───▶│ audio.py   MicrophoneSource / FileSource     │
 or media file     │           16 kHz mono float32 blocks         │
                   └───────────────┬──────────────────────────────┘
                                   ▼
                   ┌──────────────────────────────────────────────┐
                   │ segmenter.py  adaptive noise floor +         │
                   │   hysteresis VAD, pre/post-roll, forced split│
                   └───────────────┬──────────────────────────────┘
                                   ▼  Utterance(final=False|True)
                   ┌──────────────────────────────────────────────┐
                   │ pipeline.py   prompts, confidence filter,    │
                   │   CaptionEvent with latency + audio metadata │
                   └───────────────┬──────────────────────────────┘
                         ┌─────────┴─────────┐
                         ▼                   ▼
                 CLI printer          server.py  /ws/captions
                 (live, JSONL)        (status → ready → caption* → done)
```

Phase 2 adds a second, batch pipeline over the same contract:

```text
final captions ──▶ TextRank extraction ──▶ chunked prompt ──▶ local GGUF model
                   (TF-IDF + PageRank)     (≤ 2.2k chars)     (Qwen3.5, CPU)
                              │                                      │
                              ▼                                      ▼
                   verbatim fallback ◀──── grounding check ◀── summary + points
                   (timestamps kept)      (drop unsupported)
                              │
                              ▼
                        notes.md / NoteResult
```

## Contracts

### `AudioSource`

```python
class AudioSource(Protocol):
    sample_rate: int

    def blocks(self) -> Iterator[np.ndarray]: ...  # mono float32, any block size
    def close(self) -> None: ...
```

Sources must never raise on ordinary end-of-stream; they simply stop yielding.

### `AsrProvider`

```python
class AsrProvider(Protocol):
    @property
    def info(self) -> AsrInfo: ...
    def transcribe(self, audio, *, initial_prompt=None, language=None) -> TranscriptResult: ...
```

`faster-whisper` is the current implementation. A whisper.cpp provider only has to satisfy this
protocol and be returned from `ila.asr.create_asr` — nothing else changes.

### `CaptionEvent`

| Field | Meaning |
| --- | --- |
| `utterance_id` | Stable id; a `final` supersedes all partials with the same id |
| `kind` | `final` or `partial` |
| `text` | Whitespace-normalized transcript |
| `start` / `end` | Seconds from the start of the stream |
| `latency_ms` | Wall time spent transcribing that window |
| `audio_s` | Audio length submitted to the model |
| `avg_logprob`, `no_speech_prob` | Confidence signals, useful for filtering and analytics |

Rule for consumers: **render partials, store finals**. A partial is allowed to change or disappear.

### `LlmProvider`

```python
class LlmProvider(Protocol):
    @property
    def info(self) -> LlmInfo: ...
    @property
    def available(self) -> bool: ...
    def complete(self, messages, *, max_tokens=320, temperature=0.2, stop=None) -> str: ...
```

`llama.cpp` (a quantised GGUF model on the CPU) is the current implementation. `NullLlmProvider`
represents the disabled case, and the notes pipeline must work with either. `available` is false
when the native extension or the model file is missing; that is a normal state, not an error.

## Note generation

| Stage | Behaviour |
| --- | --- |
| Extraction | Sentences are vectorized with TF-IDF and ranked with PageRank; near-duplicates are removed. 6–28 sentences survive, depending on lecture length |
| Chunking | Selected sentences are grouped to ≤ 2.2k characters so a 4k context is never stressed |
| Rewrite | The model sees only the chunk and a fixed layout (`SUMMARY` / `POINTS` / `TERMS`); it is instructed not to add outside facts |
| Verification | Each generated line must share ≥ 34% of its content words with the transcript (≥ 25% for the summary); failures are dropped and counted |
| Timing | LLM output is mapped back to the best-matching sentence, so points keep timestamps |
| Fallback | Missing runtime/model, model errors, or an exhausted time budget return the extracted sentences verbatim |

Generated notes are therefore **conservative by construction**: the worst case is a shorter note, not
an invented one. That property is what makes a 0.8B–2B model acceptable for this task.

### Model profiles

| Profile | Trigger | Model | Download | RAM (4k ctx) |
| --- | --- | --- | --- | --- |
| `potato` | < 6.5 GB RAM or < 4 threads | Qwen3.5-0.8B Q4_K_M | 0.53 GB | ~1.3 GB |
| `balanced` | 8–16 GB RAM | Qwen3.5-2B Q4_K_M | 1.28 GB | ~2.2 GB |
| `full` | 16 GB+ RAM, 8+ threads | Qwen3.5-4B Q4_K_M | 2.74 GB | ~3.5 GB |

`ila doctor` reports the detected profile; `ILA_LLM__PROFILE` or `--profile` overrides it. Threads
default to physical cores minus one so capture and transcription keep a core. The whole run is
bounded by `ILA_LLM__BUDGET_S` (90 s), checked between chunks.

Why not a larger model: an 8B Q4 needs ~6 GB and runs at 2–3 tok/s on the target CPUs, which is
slower than simply showing the extracted sentences. The 2B model is the largest that rewrites a
short excerpt in a few seconds on a 4-core laptop.

Measured on the dev laptop (Ryzen 5 6600H, CPU-only, no GPU used), one 232-token prompt:

| Profile | Threads | Load | Generation | Peak RSS |
| --- | --- | --- | --- | --- |
| `potato` (0.8B) | 2 | 1.0 s | 30.5 tok/s (181 tok) | 0.9 GB |
| `balanced` (2B) | 5 | 1.2 s | 21.5 tok/s (184 tok) | 1.95 GB |

Thread counts are constrained to approximate a 2-core and a 4–6 core machine; a real 4 GB laptop
will be slower, but the 0.8B model leaves headroom for the OS, the browser and Whisper. Note that
the notes pipeline sends at most a few hundred prompt tokens per chunk and stops at the time budget,
so this table bounds one call, not a whole lecture.

## Syllabus retrieval and Q&A

The roadmap originally called for MiniLM + FAISS + BM25. FAISS and a sentence-transformer are the
right tools when a GPU and a model download are acceptable, but they are a poor fit for a classroom
PC that must install once and then never touch the network. `retrieval.py` therefore keeps the same
*shape* — lexical + vector fusion with a score gate — using only the standard library. The
embedding interface is a plain `dict[int, float]`, so a real ONNX MiniLM embedder can replace
`hashed_embedding` without changing the Q&A or quiz code.

| Stage | Behaviour |
| --- | --- |
| Passages | Each final utterance, generated notes chunk and NCERT syllabus card becomes a `Passage` with chapter, timestamp and keyword provenance |
| Chunking | Notes are split at sentence boundaries into overlapping ≤ 900-character chunks (120-character tail) so a definition split across pages is still findable |
| Lexical score | Okapi BM25 (`k1` 1.4, `b` 0.72) over a small English stemmer with a stopword list |
| Vector score | Signed feature hashing over words, bigrams and character trigrams into 384 dimensions, L2-normalised, compared with cosine similarity — no model, no download |
| Fusion | `0.58 · normalized_BM25 + 0.42 · cosine + 0.10 · query-term coverage`, plus a 0.12 exact-phrase bonus |
| Source weights | Syllabus cards × 0.72 (they cite, they should not outrank lecture text); notes × 0.96 |
| Gate | The top passage must score ≥ 0.16; otherwise the engine returns a refusal with zero citations |
| Answer | The best supporting sentence(s) are extracted and quoted, at most ~360 characters or two sentences. `content_only=True` prevents a syllabus card from being quoted as an answer |
| Optional rewrite | A local LLM may compose the answer, but every content word must appear in the retrieved excerpt or the extractive answer is used instead (`llm+verified` vs `extractive`) |

Answer payloads carry the answer, `answerable`, `confidence`, up to three citations (chapter,
timestamp, score, snippet), the matched topics and the retrieval latency. Because the answer is a
quote, a hallucination would have to survive both the score gate and the sentence-overlap check.

### Acceptance evidence

* 20 questions spanning all six demos: **20/20** cite the expected NCERT chapter.
* Off-syllabus questions ("Who won the 2011 cricket World Cup?", "How do you bake a chocolate
  cake?") return `answerable=false` with no citations.
* The gate is a single tunable (`min_score`, default 0.16); raising it trades coverage for precision.

## Adaptive quizzes

`quiz.py` builds a question bank deterministically from grounded passages — no generative model and
no invented content.

| Kind | Source | Grading |
| --- | --- | --- |
| Definition MCQ | A passage of the form "X is/are/means Y"; three distractors are chosen from other grounded terms | `answer_index` or option text |
| Cloze MCQ | A lecture sentence with one keyword removed and blanked | `answer_index` or option text |
| Short answer | The definition/predicate after "is/are/means" | Content-word recall ≥ 0.6, F1 ≥ 0.6, or keyword overlap ≥ 0.5 |

Lecture passages are used first; master notes only top up a bank smaller than ten items, because
dense reference notes yield less natural cloze items. Noisy headings, formula-only fragments,
Greek-letter placeholders and Markdown boilerplate are filtered before a question is emitted.

### Mastery and adaptivity

Mastery is an explainable bounded exponential moving average per `(student, topic)`, not a trained
classifier:

```text
step    = 0.30 + 0.10 · (difficulty − 1)      # 0.30 / 0.40 / 0.50
step   += 0.05                                # correct and response ≤ 12 s
mastery = clamp(mastery + step · (target − mastery), 0.02, 0.99)
target  = 1.0 if correct else 0.0
```

Unseen topics start at 0.5. Mastery maps to the next target difficulty (`< 0.36` → 1, `< 0.66` →
2, otherwise 3), so a correct streak raises difficulty and a wrong streak eases it. A quiz starts at
the difficulty implied by the student's average mastery, or at a teacher-supplied override.
`gaps(student_id)` returns the three lowest-mastery topics with a recommended practice difficulty;
this is the teacher view.

### Acceptance evidence

* All-correct scripted run: mastery ≈ 0.50 → ≈ 0.98 and difficulty 2 → 3.
* All-wrong run: mastery falls below 0.50, difficulty eases to 1, and the weakest-topic list updates.
* A 12-line Class 10 Maths demo yields 14 grounded questions (definition, cloze and short answer).
* Answer responses expose mastery consistently as `mastery` across start, answer and gaps payloads.

## Latency budget (CPU, int8 base.en)

| Stage | Target | Notes |
| --- | --- | --- |
| Blocking | 40 ms | One audio block; the capture loop never waits on the model between blocks |
| Finalization delay | 450 ms | `MIN_SILENCE_MS`; the main tunable trade-off between snappiness and sentence length |
| Transcription | 0.2–0.6 s | For a 3–6 s utterance at 2–6× realtime |
| End-to-end caption | ≈ 0.7–1.2 s | After the speaker pauses |

Partials are re-transcribed every 2 s while the speaker is still going, so the on-screen text moves
without ever being committed.

## Why utterance-based rather than sliding-window

Sliding-window "streaming Whisper" needs word-level agreement logic to avoid duplicate and
rewritten text. On low-end CPUs the correction churn is visible and the implementation is fragile.
Cutting on silence produces clean, stable captions, and the partial channel supplies the live feel.
The forced-split path exists only for speakers who never pause; it cuts at the quietest frame in the
last 1.5 s, which empirically lands between words.

## Threading model

* CLI: single thread, generator-driven. Backpressure is natural.
* Server: one capture/transcription thread per session; events cross into asyncio via
  `loop.call_soon_threadsafe` and a queue. `stop` is a `threading.Event` checked between blocks, so
  shutdown is bounded by one 40 ms block plus the current inference.

## Storage

One SQLite file per installation at `ILA_DATA_DIR/ila.sqlite3` (`ILA_HOME/data` by default), using
the standard-library `sqlite3` driver with WAL journaling and foreign keys enabled. Every method
opens a short-lived connection so FastAPI's thread pool never shares a connection. There is no ORM
and no migration framework; `SCHEMA` is applied idempotently with `CREATE TABLE IF NOT EXISTS`.

```sql
sessions(id TEXT PK, created_at, title, class_level, subject, duration_s,
         transcript, notes_json, markdown)
utterances(id INTEGER PK, session_id → sessions ON DELETE CASCADE, idx, text, start, end)
notes(session_id TEXT PK → sessions ON DELETE CASCADE, markdown, notes_json, updated_at)

quiz_sessions(id TEXT PK, student_id, class_level, subject, topic,
              created_at, updated_at, completed, score, state_json)
quiz_attempts(id INTEGER PK, quiz_id, student_id, question_id, topic, difficulty,
              prompt, expected, response, correct, response_ms, created_at)
mastery(student_id, topic, attempts, correct, score REAL DEFAULT 0.5,
        updated_at, PRIMARY KEY (student_id, topic))
```

`quiz_sessions.state_json` is the resumable quiz state: the full graded question records, the current
question id, remaining ids, counters and target difficulty. `quiz_attempts` is the append-only audit
log used for reporting. Indexes cover utterances by session, attempts by student/date and quiz, and
mastery by student/score.

## API contract

The React dashboard talks only to the local FastAPI server. Request models are Pydantic; the
TypeScript mirrors live in `dashboard/src/types.ts`.

| Endpoint | Request → response |
| --- | --- |
| `POST /api/ask` | `{question, lines?, text?, session_id?, class_level?, subject?, top_k?, min_score?, use_llm?}` → answer + `source` + `course` + `chapter_matches` |
| `POST /api/quiz/start` | `{student_id?, class_level?, subject?, topic?, length?, difficulty?, lines?, text?, session_id?}` → `quiz_id`, first `question`, `progress`, `mastery`, `source`, available `topics` |
| `POST /api/quiz/answer` | `{quiz_id, question_id, answer?, answer_index?, response_ms?}` → `correct`, `expected`, `feedback`, `explanation`, updated `mastery`, `progress`, `next_question`, `target_difficulty`, `gaps` |
| `GET /api/students/{id}/gaps` | query `limit` → `{gaps, attempts, overall}` with the weakest topics and recommended difficulty |
| `POST /api/sessions` | `{title, lines?, text?, class_level?, subject?, duration_s?, notes?, markdown?}` → saved session |
| `GET /api/sessions`, `GET /api/sessions/{id}` | list or hydrate persisted sessions |
| `GET /api/config` | ASR/notes/retrieval/quiz/storage metadata plus the curriculum catalogue |

Q&A and quiz requests resolve their source in this order: explicit `lines` → saved `session_id` →
`text` → the built-in NCERT demo for the selected course. That is what lets the dashboard demo the
whole loop with no live microphone, and it is reported back as `source.kind`
(`transcript` / `session` / `demo`). A quiz request with no grounded questions returns HTTP 400 with
an actionable message rather than an empty quiz.

WebSocket `/ws/captions` keeps the phase-1 contract: client sends a config object, server emits
`status` → `ready` → `caption`* → `done` (or `error`). Restricting the server to `127.0.0.1` and the
local Vite origin is unchanged.

## Evaluation (report-ready)

1. **ASR quality** — word error rate against 3–5 manually transcribed lecture clips (10 min total),
   reported per noise condition (quiet room, fan, corridor).
2. **Latency** — median/p95 end-to-end caption delay from the `latency_ms` field plus measured
   silence timeout; publish the realtime factor per device.
3. **Segmentation** — count of clipped first words and split sentences over the same clips; tune
   `PRE_ROLL_MS` / `MIN_SILENCE_MS` against this.
4. **Resource use** — peak RSS and CPU utilisation for base.en and small.en on the target low-end
   machine; this is the headline claim of the project, so measure it early.
5. **Note groundedness** — for each generated note, the share of content words found in the
   transcript (reported as the average support rate), plus the count of lines dropped by the
   verifier. Also report how often the extractive fallback triggered and why.
6. **Note helpfulness** — a small rubric (1–5) scored by two team members on the same three clips:
   coverage of the main ideas, correctness, and whether the timestamps land on the cited sentence.
7. **Q&A grounding** — a 20-question set across all six demos: percentage of answers that cite the
   expected NCERT chapter (target ≥ 80%; current **20/20**) and the refusal rate on off-syllabus
   questions (target: refuse all, current: all). Report retrieval latency and `min_score` alongside.
8. **Quiz adaptivity** — a scripted all-correct and all-wrong answer pattern: direction of the
   mastery change, difficulty transitions, and whether `gaps` surfaces the three weakest topics.
   Report the number of grounded questions generated per demo and the grading accuracy on a small
   hand-labelled set of short answers.

Instrumentation already available: every run prints utterances, audio seconds, wall time and
realtime factor; `--out` writes JSONL with per-event latency and confidence.

## Offline storage and trust boundaries

The school launcher serves a single HTTPS origin. FastAPI reads the production files in `dashboard/dist`, authenticates portal users and scopes lesson access. The school owns account and assignment data in `data/ila.sqlite3`. Issuing the first device enrollment initializes the adjacent `exchange.sqlite3`. Keep both databases and lesson files together during backup.

The student service worker caches the application shell. `dashboard/src/offline.ts` stores selected bundles, attachments and pending events in IndexedDB. The server grades a fixed attempt against its downloaded quiz version. The browser does not host the inference engines.

An installed device runs its own loopback API, model files and private databases. `device_routes.py` handles local study. `device.py` polls the school over HTTPS. `exchange.py` checks credentials and assignment scope. The school receives selected activity and device-scored results. A device can continue local work during an outage. Revocation blocks subsequent exchange requests but cannot erase an offline copy.

Provision Whisper and Qwen before disconnecting. Model setup needs network access or verified local files. See [offline workflows](offline.md) for recovery and [device installation](distributed-devices.md) for storage and update details.
