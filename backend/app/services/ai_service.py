"""PDF Intelligence service: AI Summarizer, Translate PDF, PDF to Markdown, and Q&A."""

import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
import httpx

from app.config import get_settings
from app.services.utils import ProcessingError, open_pdf_checked

settings = get_settings()
ProgressFn = Optional[Callable[[int, str], None]]

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "have", "are", "was", "were", "will",
    "been", "their", "there", "which", "about", "into", "more", "other", "than", "then", "also", "some",
    "such", "only", "very", "just", "over", "after", "before", "between", "under", "through", "could",
    "would", "should", "shall", "they", "them", "these", "those", "because", "while", "where", "when",
    "what", "does", "done", "each", "both", "same", "most", "much", "many", "make", "made", "like", "here",
}


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def _extract_document_text(input_path: Path, password: Optional[str] = None) -> Dict[str, Any]:
    doc = open_pdf_checked(input_path, password=password)
    pages_text: List[str] = []
    headings: List[str] = []
    try:
        for page in doc:
            pages_text.append(page.get_text("text"))
            tdict = page.get_text("dict")
            for b in tdict.get("blocks", []):
                if b.get("type") != 0:
                    continue
                for line in b.get("lines", []):
                    spans = line.get("spans", [])
                    if not spans:
                        continue
                    txt = "".join(s.get("text", "") for s in spans).strip()
                    max_sz = max(float(s.get("size", 10)) for s in spans)
                    if txt and len(txt) < 120 and max_sz >= 13.5:
                        headings.append(txt)
        page_count = doc.page_count
    finally:
        doc.close()
    full_text = "\n\n".join(pages_text).strip()
    return {"full_text": full_text, "pages_text": pages_text, "headings": headings[:40], "page_count": page_count}


def _call_llm(system_prompt: str, user_prompt: str) -> Optional[str]:
    if not settings.ai_api_key:
        return None
    url = settings.ai_base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {settings.ai_api_key}", "Content-Type": "application/json"}
    payload = {
        "model": settings.ai_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt[:24000]},
        ],
        "temperature": 0.2,
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"]
    except Exception:
        return None
    return None


def _extractive_summary(text: str, max_sentences: int = 5) -> List[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)) if len(s.strip()) > 30]
    if not sentences:
        return [text[:400]] if text else []
    words = [w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", text) if w.lower() not in STOP_WORDS]
    freq = Counter(words)
    if not freq:
        return sentences[:max_sentences]
    scored = []
    for idx, sent in enumerate(sentences):
        sw = [w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", sent) if w.lower() not in STOP_WORDS]
        score = sum(freq.get(w, 0) for w in sw) / max(1, len(sw) ** 0.7)
        if idx == 0:
            score *= 1.15
        scored.append((score, idx, sent))
    top = sorted(scored, key=lambda x: x[0], reverse=True)[:max_sentences]
    top.sort(key=lambda x: x[1])
    return [s for _, _, s in top]


def summarize_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    detail_level = str(options.get("detail", "short")).lower()  # short | detailed | chapters
    question = str(options.get("question", "")).strip()

    _emit(progress, 25, "Extracting document text and structure...")
    extracted = _extract_document_text(input_path, password=options.get("password"))
    full_text = extracted["full_text"]
    if not full_text:
        raise ProcessingError(
            "No extractable text found in this PDF. It appears to be scanned/image-only. Please run OCR PDF first."
        )

    warnings: List[str] = []
    engine = "extractive_local"
    _emit(progress, 55, "Generating document summary...")

    llm_summary = None
    if question:
        llm_summary = _call_llm(
            "You are a document assistant. Answer the user's question strictly using the provided document text. If the answer is not in the document, say so clearly.",
            f"Question: {question}\n\nDocument text:\n{full_text}",
        )
    else:
        prompt_style = {
            "short": "Provide a concise 4-6 sentence executive summary and 5 bullet key points strictly grounded in the text.",
            "detailed": "Provide a detailed structured summary with key findings, sections, and takeaways strictly grounded in the text.",
            "chapters": "Provide a page/section-by-section summary strictly grounded in the text.",
        }.get(detail_level, "Summarize the document concisely using only facts from the text.")
        llm_summary = _call_llm(
            "You are a precise document summarizer. Never invent information outside the uploaded document.",
            f"{prompt_style}\n\nDocument text:\n{full_text}",
        )

    if llm_summary:
        engine = f"llm ({settings.ai_model})"
        summary_text = llm_summary
        key_points = _extractive_summary(full_text, max_sentences=5)
    else:
        warnings.append(
            "No AI_API_KEY is configured on the server; generated a grounded extractive summary directly from the document text without external AI calls."
        )
        if question:
            # Grounded keyword relevance retrieval from actual document sentences
            q_words = {w.lower() for w in re.findall(r"\b[a-zA-Z0-9]{3,}\b", question) if w.lower() not in STOP_WORDS}
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", full_text)) if s.strip()]
            matches = []
            for s in sentences:
                sw = {w.lower() for w in re.findall(r"\b[a-zA-Z0-9]{3,}\b", s)}
                overlap = len(q_words & sw)
                if overlap > 0:
                    matches.append((overlap, s))
            matches.sort(key=lambda x: x[0], reverse=True)
            if matches:
                summary_text = f"Relevant excerpts matching \"{question}\":\n\n" + "\n\n".join(f"• {m[1]}" for m in matches[:4])
            else:
                summary_text = f"No direct passages matching \"{question}\" were found in the extracted document text."
            key_points = [m[1] for m in matches[:4]]
        elif detail_level == "chapters":
            lines = ["# Page-by-Page Summary\n"]
            for idx, ptxt in enumerate(extracted["pages_text"]):
                pts = _extractive_summary(ptxt, max_sentences=2)
                lines.append(f"## Page {idx + 1}\n" + ("\n".join(f"- {p}" for p in pts) if pts else "- (Minimal or image-only text)"))
            summary_text = "\n\n".join(lines)
            key_points = _extractive_summary(full_text, max_sentences=6)
        else:
            count = 10 if detail_level == "detailed" else 5
            key_points = _extractive_summary(full_text, max_sentences=count)
            summary_text = "\n\n".join(key_points)

    out_name = "summary.md"
    out_path = output_dir / out_name
    md_report = f"# Document Summary\n\n{summary_text}\n"
    if extracted["headings"]:
        md_report += "\n## Detected Headings\n" + "\n".join(f"- {h}" for h in extracted["headings"][:20]) + "\n"
    out_path.write_text(md_report, encoding="utf-8")

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "text/markdown; charset=utf-8",
        "warnings": warnings,
        "metadata": {
            "engine": engine,
            "page_count": extracted["page_count"],
            "word_count": len(full_text.split()),
            "headings": extracted["headings"][:20],
            "key_points": key_points,
            "summary": summary_text,
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def translate_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    target_language = str(options.get("target_language", "Spanish")).strip() or "Spanish"
    _emit(progress, 25, "Extracting text for translation...")
    extracted = _extract_document_text(input_path, password=options.get("password"))
    full_text = extracted["full_text"]
    if not full_text:
        raise ProcessingError("No extractable text found. Run OCR PDF first for scanned documents.")

    if not settings.ai_api_key:
        raise ProcessingError(
            "PDF Translation requires a configured backend AI provider (set AI_API_KEY in .env). "
            "No text was fabricated or altered.",
            status_code=501,
        )

    _emit(progress, 50, f"Translating document to {target_language}...")
    translated_pages: List[str] = []
    for idx, ptxt in enumerate(extracted["pages_text"]):
        if not ptxt.strip():
            translated_pages.append("")
            continue
        res = _call_llm(
            f"Translate the following document page accurately into {target_language}. Preserve headings, paragraphs, and formatting structure. Output only the translated text.",
            ptxt,
        )
        if res is None:
            raise ProcessingError("Translation API call failed. Check AI_API_KEY and network connectivity.", status_code=502)
        translated_pages.append(res)
        _emit(progress, 50 + int(((idx + 1) / len(extracted["pages_text"])) * 35), f"Translated page {idx + 1}/{len(extracted['pages_text'])}...")

    # Generate translated PDF
    out_name = f"translated_{re.sub(r'[^a-zA-Z0-9]', '_', target_language.lower())}.pdf"
    out_path = output_dir / out_name
    doc = fitz.open()
    for ptxt in translated_pages:
        page = doc.new_page(width=612, height=792)
        page.insert_textbox(fitz.Rect(48, 48, 564, 744), ptxt or "(blank page)", fontsize=10.5, fontname="helv")
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": ["Translated PDF uses clean reflow layout; complex original graphics/columns may not be preserved."],
        "metadata": {
            "target_language": target_language,
            "page_count": len(translated_pages),
            "engine": f"llm ({settings.ai_model})",
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def pdf_to_markdown(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Convert PDF to structured Markdown preserving headings, paragraphs, tables, lists, and hyperlinks."""
    doc = open_pdf_checked(input_path, password=options.get("password"))
    md_parts: List[str] = []
    tables_count = 0
    links_count = 0

    _emit(progress, 25, "Extracting headings, tables, links, and paragraphs...")
    try:
        for p_idx, page in enumerate(doc):
            if p_idx > 0:
                md_parts.append("\n---\n")
            tdict = page.get_text("dict")
            font_sizes = [
                float(sp.get("size", 11))
                for b in tdict.get("blocks", []) if b.get("type") == 0
                for ln in b.get("lines", [])
                for sp in ln.get("spans", [])
                if sp.get("text", "").strip()
            ]
            median_sz = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 11.0

            # Tables
            table_rects = []
            try:
                found_tables = page.find_tables()
                for t in found_tables.tables:
                    table_rects.append(fitz.Rect(t.bbox))
            except Exception:
                found_tables = None

            flow = []
            for b in tdict.get("blocks", []):
                if b.get("type") != 0:
                    continue
                brect = fitz.Rect(b["bbox"])
                if any(brect.intersects(tr) and (brect & tr).get_area() > brect.get_area() * 0.5 for tr in table_rects):
                    continue
                flow.append(("text", brect.y0, b))
            if found_tables:
                for t in found_tables.tables:
                    flow.append(("table", t.bbox[1], t))
            flow.sort(key=lambda item: item[1])

            for kind, _y, payload in flow:
                if kind == "text":
                    lines = []
                    max_sz = 0.0
                    for ln in payload.get("lines", []):
                        txt = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
                        if txt:
                            lines.append(txt)
                        for sp in ln.get("spans", []):
                            max_sz = max(max_sz, float(sp.get("size", 11)))
                    block_text = " ".join(lines).strip()
                    if not block_text:
                        continue
                    if max_sz >= median_sz * 1.45:
                        md_parts.append(f"# {block_text}\n")
                    elif max_sz >= median_sz * 1.2:
                        md_parts.append(f"## {block_text}\n")
                    elif block_text.startswith(("•", "-", "* ")):
                        md_parts.append(f"- {block_text.lstrip('•-* ').strip()}\n")
                    else:
                        md_parts.append(f"{block_text}\n")
                else:
                    rows = payload.extract() or []
                    if not rows:
                        continue
                    cleaned = [[str(c or "").replace("\n", " ").replace("|", "\\|").strip() for c in r] for r in rows]
                    header = "| " + " | ".join(cleaned[0]) + " |"
                    sep = "| " + " | ".join("---" for _ in cleaned[0]) + " |"
                    body = ["| " + " | ".join(r) + " |" for r in cleaned[1:]]
                    md_parts.append("\n".join([header, sep] + body) + "\n")
                    tables_count += 1

            # Append page hyperlinks if any
            links = [l.get("uri") for l in page.get_links() if l.get("uri")]
            if links:
                links_count += len(links)
                md_parts.append("**Links:** " + " · ".join(f"[{u}]({u})" for u in links[:10]) + "\n")

            _emit(progress, 25 + int(((p_idx + 1) / doc.page_count) * 65), f"Converted page {p_idx + 1}/{doc.page_count}...")
        page_count = doc.page_count
    finally:
        doc.close()

    md_content = "\n".join(md_parts).strip() + "\n"
    out_name = "document.md"
    out_path = output_dir / out_name
    out_path.write_text(md_content, encoding="utf-8")

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "text/markdown; charset=utf-8",
        "warnings": [],
        "metadata": {
            "page_count": page_count,
            "tables_converted": tables_count,
            "links_preserved": links_count,
            "preview": md_content[:2000],
            "output_size_bytes": out_path.stat().st_size,
        },
    }

