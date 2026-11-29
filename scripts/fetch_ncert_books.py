"""Fetch NCERT Class 8, 9, and 10 Science & Mathematics textbook PDFs and extract text.

Existing Class 10 Mathematics PDFs (``ncert_books/jemh1*.pdf``) and
``extracted_math_textbooks.json`` are preserved and included in the unified
``ncert_books/extracted_all_textbooks.json`` output.
"""

from __future__ import annotations

import concurrent.futures
import json
import logging
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from ila.curriculum import COURSES

logging.getLogger("pypdf").setLevel(logging.ERROR)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NCERT_DIR = PROJECT_ROOT / "ncert_books"

BOOK_CODES: dict[tuple[int, str], tuple[str, int]] = {
    (10, "science"): ("jesc1", 13),
    (10, "maths"): ("jemh1", 14),
    (9, "science"): ("iesc1", 12),
    (9, "maths"): ("iemh1", 12),
    (8, "science"): ("hesc1", 13),
    (8, "maths"): ("hemh1", 13),
}

BASE_URL = "https://ncert.nic.in/textbook/pdf/"


def _is_valid_pdf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size <= 10_000:
        return False
    with path.open("rb") as fh:
        if fh.read(4) != b"%PDF":
            return False
    # Tail EOF check (handles incomplete downloads without parsing huge streams)
    with path.open("rb") as fh:
        fh.seek(max(0, path.stat().st_size - 2048))
        return b"%%EOF" in fh.read()


def _download_pdf(code: str, dest: Path) -> str:
    if _is_valid_pdf(dest):
        return f"cached:{code}"

    url = f"{BASE_URL}{code}.pdf"
    tmp = dest.with_suffix(".pdf.part")
    for attempt in range(4):
        try:
            proc = subprocess.run(
                [
                    "curl.exe",
                    "-sSL",
                    "--retry",
                    "2",
                    "--connect-timeout",
                    "15",
                    "--max-time",
                    "120",
                    "-A",
                    "Mozilla/5.0",
                    "-o",
                    str(tmp),
                    "-w",
                    "%{http_code}",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=130,
            )
            http_code = proc.stdout.strip()
            if http_code == "404":
                tmp.unlink(missing_ok=True)
                return f"missing-404:{code}"
            if tmp.is_file() and tmp.stat().st_size > 10_000:
                with tmp.open("rb") as fh:
                    is_pdf = fh.read(4) == b"%PDF"
                if is_pdf:
                    for _r in range(5):
                        try:
                            tmp.replace(dest)
                            return f"downloaded:{code}"
                        except PermissionError:
                            time.sleep(0.4)
                    dest.write_bytes(tmp.read_bytes())
                    tmp.unlink(missing_ok=True)
                    return f"downloaded:{code}"
            tmp.unlink(missing_ok=True)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            if attempt == 3:
                return f"error:{code}:{exc}"
        time.sleep(1.0 * (attempt + 1))
    return f"error:{code}:failed"


def _clean_pdf_text(text: str) -> str:
    text = re.sub(r"Reprint\s+\d{4}-\d{2}", " ", text)
    text = re.sub(r"\d{4}-\d{2}", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_pdf_pages(path: Path) -> list[dict[str, Any]]:
    # Prefer Poppler pdftotext.exe (50-100x faster than pure-Python pypdf on heavy NCERT art PDFs)
    try:
        proc = subprocess.run(
            ["pdftotext.exe", "-enc", "UTF-8", str(path), "-"],
            capture_output=True,
            timeout=30,
        )
        if proc.returncode == 0 and proc.stdout:
            raw_text = proc.stdout.decode("utf-8", errors="replace")
            pages: list[dict[str, Any]] = []
            for idx, page_raw in enumerate(raw_text.split("\f"), start=1):
                cleaned = _clean_pdf_text(page_raw)
                if cleaned:
                    pages.append({"page_number": idx, "text": cleaned})
            if pages:
                return pages
    except Exception:
        pass

    try:
        reader = PdfReader(str(path))
        raw_pages = list(reader.pages)
    except Exception:
        return []
    pages = []
    for idx, page in enumerate(raw_pages, start=1):
        try:
            raw = page.extract_text() or ""
        except Exception:
            continue
        cleaned = _clean_pdf_text(raw)
        if cleaned:
            pages.append({"page_number": idx, "text": cleaned})
    return pages


def main() -> None:
    NCERT_DIR.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[str, Path]] = []
    for (_lvl, _subj), (prefix, count) in BOOK_CODES.items():
        for num in range(1, count + 1):
            code = f"{prefix}{num:02d}"
            jobs.append((code, NCERT_DIR / f"{code}.pdf"))
        for suffix in ("an",):
            code = f"{prefix}{suffix}"
            jobs.append((code, NCERT_DIR / f"{code}.pdf"))

    print(f"Checking/downloading {len(jobs)} NCERT PDFs into {NCERT_DIR} ...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda j: _download_pdf(j[0], j[1]), jobs))

    summary: dict[str, int] = {}
    for res in results:
        tag = res.split(":", 1)[0]
        summary[tag] = summary.get(tag, 0) + 1
    print("Download summary:", summary)
    for res in results:
        if res.startswith(("missing", "error", "skip")):
            print(" ", res)

    unified: dict[str, Any] = {}
    for (level, subject), (prefix, count) in sorted(BOOK_CODES.items()):
        course = COURSES.get((level, subject))
        key = f"{level}:{subject}"
        chapters_out: dict[str, Any] = {}

        if level == 10 and subject == "maths":
            math_json = NCERT_DIR / "extracted_math_textbooks.json"
            if math_json.is_file():
                chapters_out = json.loads(math_json.read_text(encoding="utf-8"))
                unified[key] = chapters_out
                print(f"Loaded {key} from extracted_math_textbooks.json ({len(chapters_out)} chapters)")
                continue

        for num in range(1, count + 1):
            code = f"{prefix}{num:02d}"
            pdf_path = NCERT_DIR / f"{code}.pdf"
            if not pdf_path.is_file():
                continue
            ch_meta = course.chapter(num) if course else None
            pages = extract_pdf_pages(pdf_path)
            chapters_out[str(num)] = {
                "code": code,
                "title": ch_meta.title if ch_meta else f"Chapter {num}",
                "keywords": list(ch_meta.keywords) if ch_meta else [],
                "pages": pages,
            }
        unified[key] = chapters_out
        print(f"Extracted {key}: {len(chapters_out)} chapters, {sum(len(c['pages']) for c in chapters_out.values())} pages")

    out_path = NCERT_DIR / "extracted_all_textbooks.json"
    out_path.write_text(json.dumps(unified, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
