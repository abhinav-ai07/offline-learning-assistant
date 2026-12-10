import { useEffect, useMemo, useState } from "react";
import { getStudentAskFaqs, getStudentSubjectsTree } from "../../../api";
import { subscribeRealtime } from "../../../realtime";
import { messageOf } from "../../../format";
import type { AuthUser, ContextualFaqItem, SubjectTree } from "../../../types";
import { MathMarkdown } from "../../../shared/components/MathMarkdown";
import {
  BookIcon,
  CheckCircleIcon,
  CalendarIcon,
  FileTextIcon,
  WarningIcon,
} from "../../../components/icons";

interface MySubjectsProps {
  user: AuthUser;
  onSelectLesson: (lessonId: string) => void;
}

function SubjectIcon({ name }: { name: string }) {
  const subject = name.toLowerCase();
  if (subject.includes("math")) {
    return <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 7h10M7 11h2m3 0h2m3 0h.01M7 15h2m3 0h2m3 0h.01M7 19h2m3 0h2"/></svg>;
  }
  if (subject === "science") {
    return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6m-5 0v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/><path d="M8 16h8"/></svg>;
  }
  if (subject.includes("social")) {
    return <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg>;
  }
  return <BookIcon width={28} height={28} />;
}

export function MySubjects({ user, onSelectLesson }: MySubjectsProps) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [subjectsTree, setSubjectsTree] = useState<SubjectTree[]>([]);
  const [selectedSubject, setSelectedSubject] = useState<string | null>(null);
  const [activeContentTab, setActiveContentTab] = useState<"lectures" | "faq">("lectures");
  const [selectedFaqChapter, setSelectedFaqChapter] = useState<number | null>(null);
  const [chapterFaqs, setChapterFaqs] = useState<ContextualFaqItem[]>([]);
  const [generalFaqs, setGeneralFaqs] = useState<ContextualFaqItem[]>([]);

  useEffect(() => {
    let isMounted = true;
    const loadTree = (silent = false) => {
      if (!silent) setLoading(true);
      getStudentSubjectsTree()
        .then((tree) => {
          if (isMounted) {
            setSubjectsTree(tree);
            if (!silent) {
              const preferred = tree.find((subject) => subject.subject_code.toLowerCase() === "science") || tree[0];
              if (preferred) setSelectedSubject(preferred.subject_code);
            }
            setError(null);
          }
        })
        .catch((err) => {
          if (isMounted && !silent) setError(messageOf(err));
        })
        .finally(() => {
          if (isMounted && !silent) setLoading(false);
        });
    };
    loadTree(false);
    const unsub = subscribeRealtime(
      ["faq_updated", "lesson_published", "lesson_updated", "lesson_archived", "student_lesson_created", "student_activity"],
      () => loadTree(true),
    );
    return () => {
      isMounted = false;
      unsub();
    };
  }, []);

  const activeSubject = subjectsTree.find((subject) => subject.subject_code === selectedSubject) || subjectsTree[0];
  const lessons = useMemo(() => activeSubject?.chapters.flatMap((chapter) =>
    chapter.lessons.map((lesson) => ({ lesson, chapterTitle: chapter.title })),
  ) || [], [activeSubject]);

  useEffect(() => {
    if (!activeSubject) return;
    let live = true;
    getStudentAskFaqs(activeSubject.subject_code, selectedFaqChapter)
      .then((res) => {
        if (!live) return;
        setChapterFaqs(res.chapter_faqs || []);
        setGeneralFaqs(res.general_faqs || []);
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [activeSubject?.subject_code, selectedFaqChapter]);
  if (loading) {
    return <div className="portal-loading-state"><div className="spinner" /><p>Loading your subjects...</p></div>;
  }

  if (error) {
    return (
      <div className="portal-error-card">
        <WarningIcon width={24} height={24} />
        <div><h4>Failed to load subjects</h4><p>{error}</p></div>
      </div>
    );
  }

  return (
    <div className="my-subjects-container">
      <header className="subjects-header-banner">
        <div>
          <h1>My Subjects</h1>
          <p>Browse your enrolled subjects and access recently published lectures.</p>
          <p className="header-subtitle">
            Class {user.class_level}{user.section || "A"} · Class, section, subject, chapter, and lesson.
          </p>
        </div>
      </header>

      <div className="subject-selector-strip" role="tablist" aria-label="Subjects">
        {subjectsTree.map((subject) => (
          <button
            key={subject.subject_code}
            type="button"
            role="tab"
            aria-selected={activeSubject?.subject_code === subject.subject_code}
            className={`subject-chip-btn${activeSubject?.subject_code === subject.subject_code ? " active" : ""}`}
            onClick={() => {
              setSelectedSubject(subject.subject_code);
              setSelectedFaqChapter(null);
              setActiveContentTab("lectures");
            }}
          >
            <SubjectIcon name={subject.subject_name} />
            <strong>{subject.subject_name}</strong>
            <span className="chip-badge">{subject.published_lecture_count} Published Lectures</span>
            <span className="chip-badge">{subject.faq_count} FAQs</span>
          </button>
        ))}
      </div>

      {activeSubject && (
        <section className="subject-detail-workspace">
          <header className="subject-kpi-bar">
            <span className="subject-detail-icon"><SubjectIcon name={activeSubject.subject_name} /></span>
            <div className="subject-kpi-info">
              <h2>{activeSubject.subject_name}</h2>
              <p>Class {user.class_level}{user.section || "A"}</p>
            </div>
            <div className="subject-progress-stats">
              <span>Subject Progress</span>
              <div className="progress-bar-mini"><span style={{ width: `${activeSubject.progress_pct}%` }} /></div>
              <strong>{activeSubject.progress_pct}%</strong>
            </div>
          </header>

          <div className="student-subject-tabs" role="tablist" aria-label={`${activeSubject.subject_name} content`}>
            <button type="button" role="tab" aria-selected={activeContentTab === "lectures"} className={activeContentTab === "lectures" ? "active" : ""} onClick={() => setActiveContentTab("lectures")}>
              <span className="student-tab-play">▶</span> Published Lectures ({activeSubject.published_lecture_count})
            </button>
            <button type="button" role="tab" aria-selected={activeContentTab === "faq"} className={activeContentTab === "faq" ? "active" : ""} onClick={() => setActiveContentTab("faq")}>
              <BookIcon width={16} height={16} /> FAQ ({Math.max(activeSubject.faq_count, chapterFaqs.length + generalFaqs.length)})
            </button>
          </div>

          {activeContentTab === "lectures" ? (
            <div className="student-subject-lecture-list">
              {lessons.length === 0 ? (
                <div className="empty-state-card"><BookIcon width={28} height={28} /><p>No published lectures for this subject yet.</p></div>
              ) : lessons.map(({ lesson, chapterTitle }, index) => (
                <article className="student-subject-lecture" key={lesson.id}>
                  <span className="student-lesson-icon"><span>▶</span></span>
                  <div className="student-subject-lecture-main">
                    <h3>Lecture {index + 1}: {lesson.title}</h3>
                    <div className="student-subject-lecture-meta">
                      <span><CalendarIcon width={14} height={14} />{lesson.teaching_date}</span>
                      <span><span className="student-meta-person">♙</span>Teacher: {lesson.teacher_name || "Faculty"}</span>
                      <span>{chapterTitle}</span>
                    </div>
                  </div>
                  <div className="student-subject-lecture-actions">
                    {lesson.has_transcript && <button type="button" className="btn btn-outline btn-sm" onClick={() => onSelectLesson(lesson.id)}><FileTextIcon width={16} height={16} />Transcript</button>}
                    {lesson.has_notes && <button type="button" className="btn btn-outline btn-sm" onClick={() => onSelectLesson(lesson.id)}><FileTextIcon width={16} height={16} />Notes</button>}
                    {lesson.completed && <span className="student-lecture-completed"><CheckCircleIcon width={14} height={14} /> Studied</span>}
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <div className="student-study-material-list">
              <div className="faq-chapter-filter-bar">
                <label>
                  Filter FAQs by Chapter
                  <select
                    className="form-select"
                    value={selectedFaqChapter ?? ""}
                    onChange={(e) => setSelectedFaqChapter(e.target.value ? Number(e.target.value) : null)}
                  >
                    <option value="">All Chapters &amp; General FAQs</option>
                    {activeSubject.chapters.map((ch) => (
                      <option key={ch.chapter_number} value={ch.chapter_number}>
                        Chapter {ch.chapter_number}: {ch.title}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {selectedFaqChapter !== null && chapterFaqs.length > 0 && (
                <div className="subject-faq-subsection">
                  <h4>Chapter {selectedFaqChapter} FAQs</h4>
                  {chapterFaqs.map((f) => (
                    <details className="doubt-card" key={f.id}>
                      <summary>{f.question}</summary>
                      <div style={{ marginTop: 8 }}>
                        <MathMarkdown className="quiz-markdown">{f.answer}</MathMarkdown>
                      </div>
                      <small>{f.chapter || `Chapter ${selectedFaqChapter}`} · {f.source || "Chapter FAQ"}{f.teacher_name ? ` · ${f.teacher_name}` : ""}</small>
                    </details>
                  ))}
                </div>
              )}

              {activeSubject.faq_count > 0 && selectedFaqChapter === null && (
                <div className="subject-faq-subsection">
                  <h4>Teacher Published FAQs</h4>
                  {activeSubject.faqs.map((f) => (
                    <details className="doubt-card" key={f.doubt_id}>
                      <summary>{f.question}</summary>
                      <p>{f.answer}</p>
                      <small>{f.chapter} · {f.teacher_name} · {f.published_at}</small>
                    </details>
                  ))}
                </div>
              )}

              {generalFaqs.length > 0 && (
                <div className="subject-faq-subsection">
                  <h4>General {activeSubject.subject_name} FAQs</h4>
                  {generalFaqs.map((f) => (
                    <details className="doubt-card" key={f.id}>
                      <summary>{f.question}</summary>
                      <div style={{ marginTop: 8 }}>
                        <MathMarkdown className="quiz-markdown">{f.answer}</MathMarkdown>
                      </div>
                      <small>{f.source || "General FAQ"}{f.chapter ? ` · ${f.chapter}` : ""}</small>
                    </details>
                  ))}
                </div>
              )}

              {activeSubject.faq_count === 0 && chapterFaqs.length === 0 && generalFaqs.length === 0 && (
                <div className="empty-state-card"><p>No FAQs published for this subject yet.</p></div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
