"""Evaluate the ILA Q&A assistant (retrieval + extractive + live Qwen3.5-2B LLM)
across the 16,100-question NCERT benchmark (100/unit x 160 units + 100 OOS).

Records complete per-question evaluation metrics to JSONL and aggregated summary JSON.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ila.config import load_settings
from ila.llm.llama_cpp import LlamaCppProvider
from ila.retrieval import AnswerEngine, KnowledgeBase, content_terms, tokenize

NCERT_DIR = ROOT / "ncert_books"
DATASET_PATH = NCERT_DIR / "qna_benchmark_dataset.json"


def _stem_set(text: str) -> set[str]:
    return set(tokenize(text))


def _term_recall(expected_terms: list[str], answer_text: str) -> float:
    if not expected_terms:
        return 0.0
    ans_low = answer_text.lower()
    ans_stems = _stem_set(answer_text)
    hits = 0
    for term in expected_terms:
        t_low = term.lower().strip()
        if any(c.isdigit() for c in t_low):
            if t_low in ans_low:
                hits += 1
        else:
            t_stems = tokenize(t_low)
            if t_low in ans_low or (t_stems and all(s in ans_stems for s in t_stems)):
                hits += 1
    return hits / len(expected_terms)


def _token_f1(reference: str, hypothesis: str) -> float:
    ref_t = content_terms(reference)
    hyp_t = content_terms(hypothesis)
    if not ref_t or not hyp_t:
        return 0.0
    rc = Counter(ref_t)
    hc = Counter(hyp_t)
    overlap = sum(min(rc[k], hc[k]) for k in rc.keys() & hc.keys())
    if overlap == 0:
        return 0.0
    p = overlap / sum(hc.values())
    r = overlap / sum(rc.values())
    return (2 * p * r) / (p + r)


def _grounding_ratio(answer_text: str, citations: tuple[dict[str, object], ...], kb: KnowledgeBase) -> float:
    ans_terms = set(content_terms(answer_text))
    if not ans_terms or not citations:
        return 0.0
    passage_by_id = {p.id: p.text for p in kb.passages}
    cited_text = " ".join(passage_by_id.get(str(c.get("id", "")), str(c.get("excerpt", ""))) for c in citations)
    cited_terms = set(content_terms(cited_text))
    if not cited_terms:
        return 0.0
    return len(ans_terms & cited_terms) / len(ans_terms)


def _load_kbs() -> dict[tuple[int, str], KnowledgeBase]:
    kbs: dict[tuple[int, str], KnowledgeBase] = {}
    for lvl in (8, 9, 10):
        for subj in ("science", "maths", "social", "english"):
            kb = KnowledgeBase.from_lines([], lvl, subj, include_notes=True, include_syllabus=True)
            kb._ensure_index()
            kbs[(lvl, subj)] = kb
    return kbs


def evaluate_item(
    engine: AnswerEngine,
    kb: KnowledgeBase,
    item: dict[str, object],
    *,
    use_llm: bool,
    pin_chapter: bool = False,
) -> dict[str, object]:
    is_oos = bool(item.get("is_oos", False))
    expected_ch = item.get("chapter_number")
    chapter_arg = int(expected_ch) if (pin_chapter and expected_ch is not None) else None

    t0 = time.monotonic()
    ans = engine.ask(str(item["question"]), use_llm=use_llm, chapter=chapter_arg)
    dt = time.monotonic() - t0

    cited_chs = [c.get("chapter_number") for c in ans.citations if c.get("chapter_number") is not None]
    top_cited_ch = cited_chs[0] if cited_chs else None

    if is_oos:
        oos_rejected = not ans.answerable
        return {
            "question_id": item["question_id"],
            "is_oos": True,
            "category": item.get("category"),
            "class_level": item["class_level"],
            "subject": item["subject"],
            "question": item["question"],
            "answerable": ans.answerable,
            "oos_rejected": oos_rejected,
            "accurate": oos_rejected,
            "engine": ans.engine,
            "confidence": round(ans.confidence, 4),
            "cited_chapters": cited_chs,
            "latency_ms": round(dt * 1000, 2),
            "answer_preview": ans.answer[:240],
        }

    term_rec = _term_recall(list(item.get("expected_terms", [])), ans.answer)
    tok_f1 = _token_f1(str(item.get("reference_answer", "")), ans.answer)
    grounding = _grounding_ratio(ans.answer, ans.citations, kb)
    top_ch_hit = bool(ans.answerable and top_cited_ch == expected_ch)
    any_ch_hit = bool(ans.answerable and expected_ch in cited_chs)
    accurate = bool(ans.answerable and any_ch_hit and (term_rec >= 0.45 or tok_f1 >= 0.25))

    return {
        "question_id": item["question_id"],
        "is_oos": False,
        "question_type": item.get("question_type"),
        "class_level": item["class_level"],
        "subject": item["subject"],
        "chapter_number": expected_ch,
        "chapter_title": item.get("chapter_title"),
        "question": item["question"],
        "answerable": ans.answerable,
        "engine": ans.engine,
        "confidence": round(ans.confidence, 4),
        "top_cited_chapter": top_cited_ch,
        "chapter_hit": top_ch_hit,
        "any_ch_hit": any_ch_hit,
        "term_recall": round(term_rec, 4),
        "token_f1": round(tok_f1, 4),
        "grounding_ratio": round(grounding, 4),
        "accurate": accurate,
        "latency_ms": round(dt * 1000, 2),
        "answer_preview": ans.answer[:260] if use_llm else ans.answer[:160],
    }


def summarize(records: list[dict[str, object]], label: str) -> dict[str, object]:
    in_syl = [r for r in records if not r["is_oos"]]
    oos = [r for r in records if r["is_oos"]]

    by_course: dict[str, dict[str, object]] = {}
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for r in in_syl:
        grouped[f"{r['class_level']}:{r['subject']}"].append(r)

    for k in sorted(grouped, key=lambda s: (int(s.split(":")[0]), s.split(":")[1])):
        rows = grouped[k]
        n = len(rows)
        by_course[k] = {
            "count": n,
            "answerable_rate": round(sum(1 for r in rows if r["answerable"]) / n, 4),
            "top_chapter_hit_rate": round(sum(1 for r in rows if r["chapter_hit"]) / n, 4),
            "any_chapter_hit_rate": round(sum(1 for r in rows if r["any_ch_hit"]) / n, 4),
            "accurate_rate": round(sum(1 for r in rows if r["accurate"]) / n, 4),
            "avg_term_recall": round(sum(r["term_recall"] for r in rows) / n, 4),
            "avg_token_f1": round(sum(r["token_f1"] for r in rows) / n, 4),
            "avg_grounding": round(sum(r["grounding_ratio"] for r in rows) / n, 4),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / n, 2),
            "engines": dict(Counter(r["engine"] for r in rows)),
        }

    oos_by_cat: dict[str, dict[str, object]] = {}
    if oos:
        cats: dict[str, list[dict[str, object]]] = defaultdict(list)
        for r in oos:
            cats[str(r.get("category", "unknown"))].append(r)
        for cat, rows in sorted(cats.items()):
            oos_by_cat[cat] = {
                "count": len(rows),
                "rejection_rate": round(sum(1 for r in rows if r["oos_rejected"]) / len(rows), 4),
            }

    n_in = len(in_syl) or 1
    n_oos = len(oos) or 1
    return {
        "label": label,
        "in_syllabus_summary": {
            "count": len(in_syl),
            "answerable_rate": round(sum(1 for r in in_syl if r["answerable"]) / n_in, 4),
            "top_chapter_hit_rate": round(sum(1 for r in in_syl if r["chapter_hit"]) / n_in, 4),
            "any_chapter_hit_rate": round(sum(1 for r in in_syl if r["any_ch_hit"]) / n_in, 4),
            "accurate_rate": round(sum(1 for r in in_syl if r["accurate"]) / n_in, 4),
            "avg_term_recall": round(sum(r["term_recall"] for r in in_syl) / n_in, 4),
            "avg_token_f1": round(sum(r["token_f1"] for r in in_syl) / n_in, 4),
            "avg_grounding": round(sum(r["grounding_ratio"] for r in in_syl) / n_in, 4),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in in_syl) / n_in, 2),
            "engines": dict(Counter(r["engine"] for r in in_syl)),
        },
        "out_of_syllabus_summary": {
            "count": len(oos),
            "rejection_rate": round(sum(1 for r in oos if r["oos_rejected"]) / n_oos, 4) if oos else None,
            "false_positive_rate": round(sum(1 for r in oos if not r["oos_rejected"]) / n_oos, 4) if oos else None,
            "by_category": oos_by_cat,
        },
        "by_course": by_course,
    }


def _select_stratified_sample(in_syllabus: list[dict[str, object]], per_unit: int, limit_units: int | None) -> list[dict[str, object]]:
    by_unit: dict[tuple[int, str, int], list[dict[str, object]]] = defaultdict(list)
    for item in in_syllabus:
        by_unit[(int(item["class_level"]), str(item["subject"]), int(item["chapter_number"]))].append(item)
    unit_keys = sorted(by_unit)
    if limit_units is not None:
        # Spread evenly across all courses if limiting units for quick timing
        step = max(1, len(unit_keys) // limit_units)
        unit_keys = unit_keys[::step][:limit_units]
    selected: list[dict[str, object]] = []
    for k in unit_keys:
        rows = by_unit[k]
        # Prefer varied question types (definition, qbank, cause_effect, concept)
        step = max(1, len(rows) // max(1, per_unit))
        selected.extend(rows[::step][:per_unit])
    return selected


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "llm"), required=True)
    parser.add_argument("--tag", default="run")
    parser.add_argument("--per-unit", type=int, default=2, help="Questions per unit in --mode llm")
    parser.add_argument("--sample-per-unit", type=int, default=0, help="Optional subset per unit in --mode full (0 = all 100)")
    parser.add_argument("--limit-units", type=int, default=None, help="Limit number of units for quick timing check")
    parser.add_argument("--limit-oos", type=int, default=None, help="Limit number of OOS questions")
    parser.add_argument("--pin-chapter", action="store_true", help="Pass chapter hint to AnswerEngine.ask")
    args = parser.parse_args()

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    kbs = _load_kbs()

    out_jsonl = NCERT_DIR / f"eval_{args.tag}_{args.mode}.jsonl"
    out_summary = NCERT_DIR / f"eval_{args.tag}_{args.mode}_summary.json"

    if args.mode == "full":
        in_items = (
            _select_stratified_sample(dataset["in_syllabus"], args.sample_per_unit, args.limit_units)
            if args.sample_per_unit > 0
            else list(dataset["in_syllabus"])
        )
        items = in_items + list(dataset["out_of_syllabus"])
        engines = {k: AnswerEngine(kb, llm=None) for k, kb in kbs.items()}
        records: list[dict[str, object]] = []
        t_start = time.monotonic()
        with out_jsonl.open("w", encoding="utf-8") as fh:
            for idx, item in enumerate(items, 1):
                key = (int(item["class_level"]), str(item["subject"]))
                rec = evaluate_item(engines[key], kbs[key], item, use_llm=False, pin_chapter=args.pin_chapter)
                records.append(rec)
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if idx % 2000 == 0:
                    print(f"  [{idx}/{len(items)}] elapsed={time.monotonic()-t_start:.1f}s", flush=True)
        summary = summarize(records, f"{args.tag}-{args.mode}")
        out_summary.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return

    # Live Qwen3.5-2B-Q4_K_M evaluation inside warm llama-server session
    settings = load_settings()
    llm = LlamaCppProvider(settings.llm, profile="balanced")
    if not llm.available:
        raise RuntimeError(f"Balanced LLM not available at {llm.path}")

    sample_in = _select_stratified_sample(dataset["in_syllabus"], args.per_unit, args.limit_units)
    all_oos = list(dataset["out_of_syllabus"])
    if args.limit_oos is not None and args.limit_oos < len(all_oos):
        step = max(1, len(all_oos) // args.limit_oos)
        sample_oos = all_oos[::step][: args.limit_oos]
    else:
        sample_oos = all_oos
    items = sample_in + sample_oos

    print(f"Running live Qwen3.5-2B evaluation on {len(sample_in)} in-syllabus + {len(sample_oos)} OOS = {len(items)} queries...", flush=True)
    engines = {k: AnswerEngine(kb, llm=llm) for k, kb in kbs.items()}
    records = []
    t_start = time.monotonic()
    with llm.session(), out_jsonl.open("w", encoding="utf-8") as fh:
        for idx, item in enumerate(items, 1):
            key = (int(item["class_level"]), str(item["subject"]))
            rec = evaluate_item(engines[key], kbs[key], item, use_llm=True, pin_chapter=args.pin_chapter)
            records.append(rec)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if idx % 25 == 0 or idx == len(items):
                print(f"  [{idx}/{len(items)}] elapsed={time.monotonic()-t_start:.1f}s", flush=True)

    summary = summarize(records, f"{args.tag}-{args.mode}")
    out_summary.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
