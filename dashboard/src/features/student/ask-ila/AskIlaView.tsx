import { useEffect, useRef, useState } from "react";
import {
  askQuestion,
  deleteStudentAskChat,
  getClassChapters,
  getClassSubjects,
  getStudentAskFaqs,
  listStudentAskChats,
  saveStudentAskChat,
} from "../../../api";
import { messageOf } from "../../../format";
import type {
  AskChatMessageItem,
  AskChatSession,
  AskResponse,
  AuthUser,
  ChapterInfo,
  ContextualFaqItem,
  DemoLine,
  LessonDetail,
} from "../../../types";
import { MathMarkdown } from "../../../shared/components/MathMarkdown";
import {
  BookIcon,
  MessageSquareIcon,
  SparkIcon,
  TrashIcon,
  WarningIcon,
} from "../../../components/icons";

interface AskIlaViewProps {
  user: AuthUser;
  initialLesson?: LessonDetail | null;
}

function buildIntroMessage(studentFirstName: string, attachedLesson: LessonDetail | null): AskChatMessageItem {
  const timestamp = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  if (attachedLesson) {
    return {
      id: "intro-attached",
      sender: "ila",
      text: `Hello! I have loaded the classroom lecture **"${attachedLesson.title}"** (Class ${attachedLesson.class_level}${attachedLesson.section} ${attachedLesson.subject.toUpperCase()}). Ask me any questions or doubts about what was explained in this class.`,
      timestamp,
    };
  }
  return {
    id: "intro-default",
    sender: "ila",
    text: `Hello ${studentFirstName}! I am your Offline Intelligent Lecture Assistant (ILA). Ask me any questions grounded in your NCERT curriculum and classroom lectures.`,
    timestamp,
  };
}

function makeChatId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `chat_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export function AskIlaView({ user, initialLesson }: AskIlaViewProps) {
  const [subjects, setSubjects] = useState<{ code: string; name: string }[]>([]);
  const [subject, setSubject] = useState(initialLesson?.subject || "science");
  const [chapter, setChapter] = useState<number | null>(initialLesson?.chapter_number ?? null);
  const [chaptersList, setChaptersList] = useState<ChapterInfo[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const studentName = user.full_name
    .split(/\s+/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
    .join(" ");
  const studentFirstName = studentName.split(" ")[0] || "Student";

  const [attachedLesson, setAttachedLesson] = useState<LessonDetail | null>(initialLesson || null);
  const [activeChatId, setActiveChatId] = useState<string>(() => makeChatId());
  const [savedChats, setSavedChats] = useState<AskChatSession[]>([]);
  const [messages, setMessages] = useState<AskChatMessageItem[]>(() => [
    buildIntroMessage(studentFirstName, initialLesson || null),
  ]);

  const [chapterFaqs, setChapterFaqs] = useState<ContextualFaqItem[]>([]);
  const [generalFaqs, setGeneralFaqs] = useState<ContextualFaqItem[]>([]);
  const [faqChapterTitle, setFaqChapterTitle] = useState<string | null>(null);
  const [faqsLoading, setFaqsLoading] = useState(false);

  const chatEndRef = useRef<HTMLDivElement>(null);

  const effectiveChapter = attachedLesson ? attachedLesson.chapter_number : chapter;

  useEffect(() => {
    getClassSubjects(user.class_level)
      .then(setSubjects)
      .catch((e) => setError(messageOf(e)));
  }, [user.class_level]);

  useEffect(() => {
    let active = true;
    listStudentAskChats()
      .then((rows) => {
        if (!active) return;
        setSavedChats(rows);
        if (!initialLesson && rows.length > 0) {
          const latest = rows[0];
          setActiveChatId(latest.id);
          setSubject(latest.subject || "science");
          setChapter(latest.chapter_number ?? null);
          if (latest.messages && latest.messages.length > 0) {
            setMessages(latest.messages);
          }
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [initialLesson]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    getClassChapters(user.class_level, subject)
      .then((chaps) => setChaptersList(chaps))
      .catch(() => setChaptersList([]));
  }, [subject, user.class_level]);

  useEffect(() => {
    let active = true;
    setFaqsLoading(true);
    getStudentAskFaqs(subject, effectiveChapter)
      .then((data) => {
        if (!active) return;
        setChapterFaqs(data.chapter_faqs || []);
        setGeneralFaqs(data.general_faqs || []);
        setFaqChapterTitle(data.chapter_title || null);
      })
      .catch(() => {
        if (!active) return;
        setChapterFaqs([]);
        setGeneralFaqs([]);
      })
      .finally(() => {
        if (active) setFaqsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [subject, effectiveChapter]);

  const persistChat = async (
    chatId: string,
    nextMessages: AskChatMessageItem[],
    chatSubject: string,
    chatChapter: number | null,
  ) => {
    const firstStudentMsg = nextMessages.find((m) => m.sender === "student");
    if (!firstStudentMsg) return;
    const chObj = chaptersList.find((c) => c.chapter_number === chatChapter);
    const chTitle = chObj?.title || (attachedLesson ? attachedLesson.chapter_title : "") || faqChapterTitle || "";
    try {
      const saved = await saveStudentAskChat({
        id: chatId,
        subject: chatSubject,
        chapter_number: chatChapter,
        chapter_title: chTitle,
        title: firstStudentMsg.text.slice(0, 90),
        messages: nextMessages,
      });
      setSavedChats((prev) => [saved, ...prev.filter((c) => c.id !== saved.id)]);
    } catch {
      // Keep UI responsive even if local storage persistence fails silently
    }
  };

  const handleStartNewChat = () => {
    setAttachedLesson(null);
    setActiveChatId(makeChatId());
    setMessages([buildIntroMessage(studentFirstName, null)]);
    setQuestion("");
    setError(null);
  };

  const handleOpenSavedChat = (chat: AskChatSession) => {
    setAttachedLesson(null);
    setActiveChatId(chat.id);
    setSubject(chat.subject || "science");
    setChapter(chat.chapter_number ?? null);
    setMessages(
      chat.messages && chat.messages.length > 0
        ? chat.messages
        : [buildIntroMessage(studentFirstName, null)],
    );
    setError(null);
  };

  const handleDeleteSavedChat = async (chatId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await deleteStudentAskChat(chatId);
      setSavedChats((prev) => prev.filter((c) => c.id !== chatId));
      if (activeChatId === chatId) {
        handleStartNewChat();
      }
    } catch (err) {
      setError(messageOf(err));
    }
  };

  const handleSend = async (e?: React.FormEvent, promptOverride?: string) => {
    if (e) e.preventDefault();
    const q = (promptOverride ?? question).trim();
    if (!q || loading) return;

    const userMsg: AskChatMessageItem = {
      id: `msg-${Date.now()}`,
      sender: "student",
      text: q,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    const withUser = [...messages, userMsg];
    setMessages(withUser);
    if (promptOverride === undefined) setQuestion("");
    setError(null);
    setLoading(true);

    try {
      let linesPayload: DemoLine[] | undefined;
      if (attachedLesson?.transcript) {
        const sentences = (attachedLesson.transcript + "\n" + attachedLesson.notes_markdown).split(/(?<=[.?!])\s+/);
        linesPayload = sentences.map((s, idx) => ({
          text: s,
          start: idx * 4,
          end: (idx + 1) * 4,
        }));
      }

      const resp: AskResponse = await askQuestion({
        question: q,
        classLevel: user.class_level,
        subject,
        chapter: effectiveChapter,
        lines: linesPayload,
        useLlm: true,
      });

      const ilaMsg: AskChatMessageItem = {
        id: `reply-${Date.now()}`,
        sender: "ila",
        text: resp.answer,
        sources: resp.citations && resp.citations.length > 0 ? resp.citations : [],
        engine: resp.engine,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      const completed = [...withUser, ilaMsg];
      setMessages(completed);
      await persistChat(activeChatId, completed, subject, effectiveChapter);
    } catch (err) {
      setError(messageOf(err));
      const errMsg: AskChatMessageItem = {
        id: `err-${Date.now()}`,
        sender: "ila",
        text: "I was unable to retrieve an answer right now. Please check if the local model is loaded and try again.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleQuickQuestion = (promptText: string) => {
    setQuestion(promptText);
  };

  return (
    <div className="ask-ila-workspace">
      <header className="ask-page-header">
        <div className="ask-page-heading">
          <h2>Doubt &amp; Question Center</h2>
          <p className="header-subtitle">
            Get instant, reliable answers from ILA for your subject and chapter. Browse chapter FAQs, ask doubts, and revisit saved conversations anytime.
          </p>
        </div>
        <svg className="ask-ila-illustration" viewBox="0 0 430 150" aria-hidden="true">
          <path d="M0 112c54-39 99-26 145-4 42 21 91 12 133-15 47-31 93-31 152-1v58H0z" fill="#e1f3e7" />
          <path d="M55 120c47-23 84-17 127 1 43 18 92 5 137-21 34-19 68-17 111 2v48H55z" fill="#c8e8d5" />
          <rect x="260" y="46" width="91" height="59" rx="8" fill="#fff" stroke="#07835d" strokeWidth="5" />
          <path d="M278 66h53m-53 14h42m-42 14h49" stroke="#60ad83" strokeWidth="5" strokeLinecap="round" />
          <path d="M307 42V23a5 5 0 0 1 5-5h53a5 5 0 0 1 5 5v38" fill="#fff" stroke="#07835d" strokeWidth="5" />
          <path d="M317 33h39m-39 12h28" stroke="#60ad83" strokeWidth="4" strokeLinecap="round" />
          <rect x="332" y="76" width="64" height="49" rx="8" fill="#fff" stroke="#07835d" strokeWidth="5" />
          <circle cx="349" cy="90" r="4" fill="#69b38a" />
          <path d="m340 116 15-14 11 10 10-12 12 16" fill="none" stroke="#60ad83" strokeWidth="4" />
          <rect x="176" y="96" width="65" height="15" rx="4" fill="#07835d" />
          <rect x="168" y="81" width="75" height="16" rx="4" fill="#fff" stroke="#78bd94" strokeWidth="3" />
          <rect x="182" y="66" width="61" height="15" rx="4" fill="#73bd91" />
        </svg>
      </header>

      <div className="ask-workspace-grid">
        {/* Previous Chats Sidebar */}
        <aside className="ask-history-sidebar" aria-label="Previous Ask ILA Chats">
          <div className="ask-history-header">
            <h3><MessageSquareIcon width={16} height={16} /> Previous Chats</h3>
            <button type="button" className="btn btn-outline btn-xs" onClick={handleStartNewChat}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>{" "}
              New Chat
            </button>
          </div>
          {savedChats.length === 0 ? (
            <p className="ask-history-empty">
              Your Ask ILA conversations will appear here automatically so you can revisit explanations anytime.
            </p>
          ) : (
            <ul className="ask-history-list">
              {savedChats.map((chat) => (
                <li key={chat.id}>
                  <button
                    type="button"
                    className={`ask-history-item${activeChatId === chat.id ? " active" : ""}`}
                    onClick={() => handleOpenSavedChat(chat)}
                  >
                    <div className="ask-history-item-top">
                      <span className="ask-history-title">{chat.title}</span>
                      <span
                        role="button"
                        tabIndex={0}
                        aria-label={`Delete chat ${chat.title}`}
                        className="ask-history-delete"
                        onClick={(e) => void handleDeleteSavedChat(chat.id, e)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            void handleDeleteSavedChat(chat.id, e as unknown as React.MouseEvent);
                          }
                        }}
                      >
                        <TrashIcon width={13} height={13} />
                      </span>
                    </div>
                    <div className="ask-history-meta">
                      <span>{chat.subject.toUpperCase()}</span>
                      {chat.chapter_number ? <span>Ch {chat.chapter_number}</span> : <span>General</span>}
                      <span>{new Date(chat.updated_at).toLocaleDateString()}</span>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {/* Main Chat Card */}
        <section className="ask-ila-card">
          <header className="ask-ila-card-heading">
            <span className="ask-ila-card-icon"><SparkIcon width={22} height={22} /></span>
            <div>
              <h2>Get Instant Help from ILA</h2>
              <p>Ask doubts, get concept explanations, examples, or solutions using ILA.</p>
            </div>
          </header>

          {error && (
            <div className="form-error-alert" role="alert" style={{ marginBottom: 12 }}>
              <WarningIcon width={16} height={16} />
              <span>{error}</span>
            </div>
          )}

          {attachedLesson ? (
            <div className="attached-context-badge">
              <BookIcon width={14} height={14} />
              <span>Context: <strong>{attachedLesson.title}</strong></span>
              <button type="button" className="btn-link-subtle" onClick={() => setAttachedLesson(null)}>Clear Lesson</button>
            </div>
          ) : (
            <div className="ask-context-selectors">
              <label>
                Subject
                <select
                  value={subject}
                  onChange={(e) => {
                    setSubject(e.target.value);
                    setChapter(null);
                  }}
                >
                  {subjects.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
                </select>
              </label>
              <label>
                Chapter
                <select value={chapter ?? ""} onChange={(e) => setChapter(e.target.value ? Number(e.target.value) : null)}>
                  <option value="">General Subject &amp; NCERT Curriculum</option>
                  {chaptersList.map((ch) => (
                    <option key={ch.chapter_number} value={ch.chapter_number}>
                      Ch {ch.chapter_number}: {ch.title}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          {/* Chat Messages Log */}
          <div className="chat-messages-scroll-area">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`chat-bubble-row ${msg.sender === "student" ? "student-row" : "ila-row"}`}
              >
                <div className={`chat-avatar ${msg.sender === "student" ? "student-avatar" : "ila-avatar"}`}>
                  {msg.sender === "student" ? user.full_name.charAt(0).toUpperCase() : <SparkIcon width={16} height={16} />}
                </div>

                <div className="chat-bubble-content">
                  <div className="chat-bubble-header">
                    <span className="chat-sender-name">
                      {msg.sender === "student" ? studentName : "ILA Assistant"}
                    </span>
                    <span className="chat-timestamp">{msg.timestamp}</span>
                  </div>

                  <div className="chat-bubble-text">
                    {msg.sender === "ila" ? <MathMarkdown>{msg.text}</MathMarkdown> : msg.text}
                  </div>

                  {msg.sources && msg.sources.length > 0 && (
                    <div className="chat-sources-accordion">
                      <span className="sources-label">
                        {msg.engine === "llm+syllabus"
                          ? "Curriculum & Subject Context:"
                          : "Verified NCERT & Lecture Sources:"}
                      </span>
                      <ul className="sources-list">
                        {msg.sources.slice(0, 3).map((src: any, idx: number) => {
                          const snippet = src.snippet || src.text || "";
                          const label = src.title || src.source || "Syllabus";
                          return (
                            <li key={idx} className="source-item">
                              <strong>[{label}]:</strong>{" "}
                              <span>{snippet.slice(0, 160)}{snippet.length > 160 ? "..." : ""}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            ))}

            {loading && (
              <div className="chat-bubble-row ila-row">
                <div className="chat-avatar ila-avatar">
                  <SparkIcon width={16} height={16} />
                </div>
                <div className="chat-bubble-content">
                  <div className="loading-dots">
                    <span />
                    <span />
                    <span />
                  </div>
                  <span className="loading-caption">Searching curriculum passages and formulating answer...</span>
                </div>
              </div>
            )}

            <div ref={chatEndRef} />
          </div>

          {/* Suggested Quick Questions */}
          <div className="quick-prompts-bar">
            <span className="prompts-label">Suggestions:</span>
            <button
              type="button"
              className="quick-prompt-chip"
              onClick={() => handleQuickQuestion("Explain the main concept in this chapter in simple terms.")}
            >
              Explain the concept
            </button>
            <button
              type="button"
              className="quick-prompt-chip"
              onClick={() => handleQuickQuestion("Solve a numerical problem from this chapter step by step.")}
            >
              Solve a numerical
            </button>
            <button
              type="button"
              className="quick-prompt-chip"
              onClick={() => handleQuickQuestion("Give a clear example that applies a concept from this chapter.")}
            >
              Give an example
            </button>
            <button
              type="button"
              className="quick-prompt-chip"
              onClick={() => handleQuickQuestion("What are common mistakes students make in this topic?")}
            >
              Common mistakes
            </button>
          </div>

          {/* Question Input Form */}
          <form onSubmit={(e) => void handleSend(e)} className="ask-input-form">
            <input
              type="text"
              className="chat-input"
              placeholder="Type your doubt or question here..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={loading}
              autoFocus
            />
            <button
              type="submit"
              className="btn btn-primary btn-send"
              disabled={loading || !question.trim()}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4Z" /><path d="M22 2 11 13" /></svg>
              Ask Question
            </button>
          </form>
        </section>
      </div>

      {/* Chapter-Specific & General FAQs Section */}
      <section className="ask-faq-section" aria-label="Chapter and General FAQs">
        <header className="ask-faq-header">
          <div>
            <h3>
              Frequently Asked Questions
              {faqChapterTitle ? ` — ${faqChapterTitle}` : ` — ${subject.toUpperCase()}`}
            </h3>
            <p className="header-subtitle">
              {effectiveChapter
                ? `Showing FAQs specific to Chapter ${effectiveChapter}${faqChapterTitle ? ` (${faqChapterTitle})` : ""} along with general study guidance.`
                : "Select a Chapter above to unlock chapter-specific FAQs alongside general study tips."}
            </p>
          </div>
          {faqsLoading && <span className="chip-badge">Updating FAQs...</span>}
        </header>

        <div className="ask-faq-columns">
          {chapterFaqs.length > 0 && (
            <div className="ask-faq-group">
              <h4>
                Chapter {effectiveChapter} FAQs
                <span className="chip-badge">{chapterFaqs.length}</span>
              </h4>
              <div className="ask-faq-list">
                {chapterFaqs.map((faq) => (
                  <details className="doubt-card ask-faq-card" key={faq.id}>
                    <summary>
                      <span>{faq.question}</span>
                    </summary>
                    <div className="ask-faq-answer">
                      <MathMarkdown className="quiz-markdown">{faq.answer}</MathMarkdown>
                      <div className="ask-faq-footer">
                        <small>{faq.source || "Chapter FAQ"}{faq.teacher_name ? ` · ${faq.teacher_name}` : ""}</small>
                        <button
                          type="button"
                          className="btn btn-outline btn-xs"
                          disabled={loading}
                          onClick={() => void handleSend(undefined, faq.question)}
                        >
                          Ask ILA follow-up
                        </button>
                      </div>
                    </div>
                  </details>
                ))}
              </div>
            </div>
          )}

          <div className="ask-faq-group">
            <h4>
              General FAQs
              <span className="chip-badge">{generalFaqs.length}</span>
            </h4>
            <div className="ask-faq-list">
              {generalFaqs.map((faq) => (
                <details className="doubt-card ask-faq-card" key={faq.id}>
                  <summary>
                    <span>{faq.question}</span>
                  </summary>
                  <div className="ask-faq-answer">
                    <MathMarkdown className="quiz-markdown">{faq.answer}</MathMarkdown>
                    <div className="ask-faq-footer">
                      <small>{faq.source || "General FAQ"}{faq.chapter ? ` · ${faq.chapter}` : ""}</small>
                    </div>
                  </div>
                </details>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
