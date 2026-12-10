import { useMemo, useState, type ReactNode } from "react";
import {
  CheckIcon,
  CopyIcon,
  DownloadIcon,
  FileTextIcon,
  MaximizeIcon,
  MicIcon,
  MinimizeIcon,
  PrinterIcon,
  SearchIcon,
  WarningIcon,
} from "../../components/icons";
import { formatDuration, formatTime } from "../../format";
import type { DemoLine } from "../../types";
import { MathMarkdown } from "./MathMarkdown";

export type StudyWorkspaceView = "split" | "notes" | "transcript";

interface StudyDualWorkspaceProps {
  title: string;
  subtitle?: string;
  language?: string;
  transcript: string;
  lines?: DemoLine[];
  englishTranscript?: string;
  englishLines?: DemoLine[];
  markdown?: string | null;
  usedLlm?: boolean;
  notesError?: string | null;
  durationS?: number;
  transcriptFallback?: string;
  defaultView?: StudyWorkspaceView;
  onDownloadNotes?: () => void;
  actions?: ReactNode;
}

const LANGUAGE_LABELS: Record<string, string> = {
  en: "English",
  hi: "Hindi",
  kn: "Kannada",
  auto: "Auto-detected",
};

export function StudyDualWorkspace({
  title,
  subtitle,
  language = "en",
  transcript,
  lines = [],
  englishTranscript,
  englishLines = [],
  markdown,
  usedLlm,
  notesError,
  durationS,
  transcriptFallback,
  defaultView = "split",
  onDownloadNotes,
  actions,
}: StudyDualWorkspaceProps) {
  const [viewMode, setViewMode] = useState<StudyWorkspaceView>(defaultView);
  const hasEnglishAlt = Boolean(
    englishTranscript && englishTranscript.trim() && englishTranscript.trim() !== transcript.trim(),
  );
  const [transcriptVariant, setTranscriptVariant] = useState<"native" | "english">(
    hasEnglishAlt && transcriptFallback === "english_translation" ? "english" : "native",
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [copiedTranscript, setCopiedTranscript] = useState(false);
  const [copiedNotes, setCopiedNotes] = useState(false);

  const activeVariant = hasEnglishAlt && transcriptVariant === "english" ? "english" : "native";
  const activeTranscript = activeVariant === "english" && englishTranscript ? englishTranscript : transcript;
  const activeLines = activeVariant === "english" && englishLines.length > 0 ? englishLines : lines;

  const filteredLines = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return activeLines;
    return activeLines.filter((line) => line.text.toLowerCase().includes(query));
  }, [activeLines, searchQuery]);

  const fallbackParagraphs = useMemo(() => {
    if (activeLines.length > 0) return [];
    const raw = (activeTranscript || "").trim();
    if (!raw) return [];
    const chunks = raw.split(/\n\n+/).filter((p) => p.trim().length > 0);
    const paras = chunks.length > 1
      ? chunks
      : (raw.match(/[^.!?।]+[.!?।]+(?:\s|$)|[^.!?।]+$/g) || [raw])
          .reduce<string[]>((acc, sentence) => {
            const trimmed = sentence.trim();
            if (!trimmed) return acc;
            const last = acc[acc.length - 1];
            if (!last || last.length > 320) {
              acc.push(trimmed);
            } else {
              acc[acc.length - 1] = `${last} ${trimmed}`;
            }
            return acc;
          }, []);
    const query = searchQuery.trim().toLowerCase();
    return query ? paras.filter((p) => p.toLowerCase().includes(query)) : paras;
  }, [activeLines.length, activeTranscript, searchQuery]);

  const copyText = async (value: string, setter: (v: boolean) => void) => {
    if (!value.trim()) return;
    try {
      await navigator.clipboard.writeText(value);
      setter(true);
      setTimeout(() => setter(false), 1800);
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  };

  const langLabel = LANGUAGE_LABELS[language] || language.toUpperCase();
  const showTranscript = viewMode === "split" || viewMode === "transcript";
  const showNotes = viewMode === "split" || viewMode === "notes";

  return (
    <section className="study-dual-container" aria-label="Transcript and study notes workspace">
      <div className="study-dual-topbar">
        <div className="study-dual-heading">
          <h2>{title}</h2>
          {subtitle && <p className="study-dual-subtitle">{subtitle}</p>}
        </div>

        <div className="study-dual-controls">
          <div className="study-view-toggle" role="group" aria-label="Workspace layout">
            <button
              type="button"
              className={viewMode === "split" ? "active" : ""}
              aria-pressed={viewMode === "split"}
              onClick={() => setViewMode("split")}
            >
              Side-by-Side
            </button>
            <button
              type="button"
              className={viewMode === "transcript" ? "active" : ""}
              aria-pressed={viewMode === "transcript"}
              onClick={() => setViewMode("transcript")}
            >
              Transcript
            </button>
            <button
              type="button"
              className={viewMode === "notes" ? "active" : ""}
              aria-pressed={viewMode === "notes"}
              onClick={() => setViewMode("notes")}
            >
              Notes
            </button>
          </div>
          {actions}
        </div>
      </div>

      <div className={`study-dual-grid ${viewMode === "split" ? "is-split" : "is-single"}`}>
        {showTranscript && (
          <article className="study-window-card" aria-label="Transcript window">
            <header className="study-window-header">
              <div className="study-window-title">
                <MicIcon width={16} height={16} />
                <div>
                  <span className="study-window-kicker">Speech Transcript</span>
                  <h3>
                    {activeVariant === "english" ? "English Translation" : `${langLabel} Transcript`}
                  </h3>
                </div>
              </div>

              <div className="study-window-actions">
                {typeof durationS === "number" && durationS > 0 && (
                  <span className="study-window-badge">{formatDuration(durationS)}</span>
                )}
                {activeLines.length > 0 && (
                  <span className="study-window-badge">{activeLines.length} lines</span>
                )}
                {hasEnglishAlt && (
                  <div className="study-lang-toggle" role="group" aria-label="Transcript script view">
                    <button
                      type="button"
                      className={activeVariant === "english" ? "active" : ""}
                      onClick={() => setTranscriptVariant("english")}
                    >
                      English
                    </button>
                    <button
                      type="button"
                      className={activeVariant === "native" ? "active" : ""}
                      onClick={() => setTranscriptVariant("native")}
                    >
                      {langLabel}
                    </button>
                  </div>
                )}
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  disabled={!activeTranscript.trim()}
                  onClick={() => void copyText(activeTranscript, setCopiedTranscript)}
                >
                  {copiedTranscript ? <CheckIcon width={14} height={14} /> : <CopyIcon width={14} height={14} />}
                  <span>{copiedTranscript ? "Copied" : "Copy"}</span>
                </button>
              </div>
            </header>

            {transcriptFallback === "english_translation" && (
              <div className="study-window-notice">
                Whisper {langLabel} raw decoding fell back to English translation for clear readability.
              </div>
            )}

            {(activeLines.length > 4 || activeTranscript.length > 350) && (
              <div className="study-window-search">
                <SearchIcon width={15} height={15} />
                <input
                  type="search"
                  placeholder="Search within transcript..."
                  aria-label="Search within transcript"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                {searchQuery && (
                  <button type="button" className="btn-clear" onClick={() => setSearchQuery("")}>
                    Clear
                  </button>
                )}
              </div>
            )}

            <div className="study-window-scroll">
              {activeLines.length > 0 ? (
                filteredLines.length > 0 ? (
                  <div className="study-utterance-list">
                    {filteredLines.map((line, index) => (
                      <div className="study-utterance-row" key={`${line.start}-${index}`}>
                        <time className="study-utterance-time">{formatTime(line.start)}</time>
                        <p className="study-utterance-text">{line.text}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="study-window-empty">No lines matching &ldquo;{searchQuery}&rdquo;.</p>
                )
              ) : fallbackParagraphs.length > 0 ? (
                <div className="study-paragraph-list">
                  {fallbackParagraphs.map((para, index) => (
                    <p key={index} className="study-utterance-text">
                      {para}
                    </p>
                  ))}
                </div>
              ) : (
                <p className="study-window-empty">No transcript text available.</p>
              )}
            </div>
          </article>
        )}

        {showNotes && (
          <article className="study-window-card" aria-label="Study notes window">
            <header className="study-window-header">
              <div className="study-window-title">
                <FileTextIcon width={16} height={16} />
                <div>
                  <span className="study-window-kicker">Revision Sheet</span>
                  <h3>Structured Study Notes</h3>
                </div>
              </div>

              <div className="study-window-actions">
                {typeof usedLlm === "boolean" && (
                  <span className="study-window-badge">
                    {usedLlm ? "Qwen LLM" : "Extractive"}
                  </span>
                )}
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  disabled={!markdown?.trim()}
                  onClick={() => void copyText(markdown || "", setCopiedNotes)}
                >
                  {copiedNotes ? <CheckIcon width={14} height={14} /> : <CopyIcon width={14} height={14} />}
                  <span>{copiedNotes ? "Copied" : "Copy Notes"}</span>
                </button>
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  disabled={!markdown?.trim()}
                  onClick={() => window.print()}
                >
                  <PrinterIcon width={14} height={14} />
                  <span>Print</span>
                </button>
                {onDownloadNotes && (
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    disabled={!markdown?.trim()}
                    onClick={onDownloadNotes}
                  >
                    <DownloadIcon width={14} height={14} />
                    <span>Save .md</span>
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  aria-label={viewMode === "notes" ? "Restore split view" : "Expand notes window"}
                  onClick={() => setViewMode(viewMode === "notes" ? "split" : "notes")}
                >
                  {viewMode === "notes" ? <MinimizeIcon width={14} height={14} /> : <MaximizeIcon width={14} height={14} />}
                  <span>{viewMode === "notes" ? "Split" : "Expand"}</span>
                </button>
              </div>
            </header>

            {notesError && (
              <div className="study-window-warning" role="alert">
                <WarningIcon width={15} height={15} />
                <span>Note synthesis warning: {notesError}</span>
              </div>
            )}

            <div className="study-window-scroll">
              {markdown && markdown.trim() ? (
                <MathMarkdown className="markdown-body">{markdown}</MathMarkdown>
              ) : (
                <p className="study-window-empty">No structured notes generated for this lecture yet.</p>
              )}
            </div>
          </article>
        )}
      </div>
    </section>
  );
}
