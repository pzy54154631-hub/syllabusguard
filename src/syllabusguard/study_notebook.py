"""Memory-driven Course Study Notebook: materials vault, HW/exam mistake tracker,
context-aware Socratic tutor, and smart study note synthesizer."""
from __future__ import annotations

import base64
from collections import Counter
import io
import re
from time import monotonic
import xml.etree.ElementTree as ET
import zipfile

from .llm_client import ProviderError

MAX_MATERIAL_BYTES = 12 * 1024 * 1024
MAX_MATERIAL_CHARS = 180_000
MAX_PDF_PAGES = 120
MAX_PPTX_ENTRIES = 600
MAX_PPTX_UNCOMPRESSED = 32 * 1024 * 1024

MATERIAL_KINDS = ("syllabus", "textbook", "teacher_notes", "slides")
RECORD_KINDS = ("homework", "exam", "quiz", "lab")
RECORD_STATUSES = ("open", "reviewing", "mastered")

MATERIAL_KIND_LABELS = {
    "syllabus": ("Syllabus", "课程大纲"),
    "textbook": ("Textbook", "教材"),
    "teacher_notes": ("Teacher Notes", "老师讲义/Note"),
    "slides": ("Slides (PPT)", "课件 PPT"),
}

RECORD_KIND_LABELS = {
    "homework": ("Homework", "作业"),
    "exam": ("Exam", "考试"),
    "quiz": ("Quiz", "小测"),
    "lab": ("Lab", "实验"),
}

# Lightweight CN <-> EN academic keyword bridge so Chinese questions hit English slides/textbooks and vice versa.
_BILINGUAL_BRIDGE: dict[str, tuple[str, ...]] = {
    "贝叶斯": ("bayes", "bayesian", "posterior", "prior", "likelihood"),
    "先验": ("prior", "bayes"),
    "后验": ("posterior", "bayes"),
    "似然": ("likelihood", "mle", "maximum"),
    "条件概率": ("conditional", "probability", "bayes"),
    "概率": ("probability", "distribution", "random"),
    "分布": ("distribution", "normal", "gaussian", "bernoulli", "poisson"),
    "期望": ("expectation", "expected", "mean"),
    "方差": ("variance", "covariance", "std"),
    "过拟合": ("overfit", "overfitting", "regularization", "variance", "generalization"),
    "正则化": ("regularization", "ridge", "lasso", "penalty"),
    "梯度": ("gradient", "descent", "derivative", "backprop"),
    "矩阵": ("matrix", "rank", "eigen", "svd", "linear"),
    "特征值": ("eigenvalue", "eigenvector", "spectral"),
    "奇异值": ("svd", "singular"),
    "线性回归": ("regression", "ols", "least", "squares"),
    "数据泄露": ("leakage", "leak", "scaler", "preprocessing", "validation"),
    "假设检验": ("hypothesis", "p-value", "significance", "null"),
    "复杂度": ("complexity", "big-o", "runtime", "asymptotic"),
    "死锁": ("deadlock", "mutex", "lock", "concurrency"),
    "缓存": ("cache", "eviction", "lru", "latency"),
    "动态规划": ("dynamic", "programming", "dp", "memoization"),
    "弹性": ("elasticity", "demand", "supply"),
    "拉格朗日": ("lagrange", "lagrangian", "constraint", "optimization"),
    "导数": ("derivative", "differentiation", "chain"),
    "积分": ("integral", "integration"),
}

_EN_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "had", "not", "but", "you", "your", "can", "will", "what", "how", "why",
    "when", "where", "which", "about", "into", "their", "they", "then", "than", "also",
    "use", "using", "used", "one", "two", "more", "some", "any", "all", "our", "out",
    "please", "help", "explain", "understand", "slide", "page", "note", "notes",
})


def _has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def _tokens(text: str) -> set[str]:
    lowered = (text or "").lower()
    words = set(re.findall(r"[a-z][a-z0-9_-]{1,}", lowered)) - _EN_STOPWORDS
    cjk_runs = re.findall(r"[\u4e00-\u9fff]{2,}", lowered)
    cjk_grams: set[str] = set()
    for run in cjk_runs:
        if len(run) <= 4:
            cjk_grams.add(run)
        for i in range(len(run) - 1):
            cjk_grams.add(run[i:i + 2])
        for i in range(len(run) - 2):
            cjk_grams.add(run[i:i + 3])
    expanded = set(words) | cjk_grams
    for zh_key, en_aliases in _BILINGUAL_BRIDGE.items():
        if zh_key in lowered:
            expanded.update(en_aliases)
            expanded.add(zh_key)
        elif any(alias in words for alias in en_aliases):
            expanded.add(zh_key)
            expanded.update(en_aliases)
    return expanded


def extract_topics(text: str, *, title: str = "", limit: int = 10) -> list[str]:
    """Pull clean section titles / slide headings / key phrases from uploaded course material."""
    topics: list[str] = []
    seen: set[str] = set()

    def _add(candidate: str):
        clean = re.sub(r"^[\s#*\-\d.、（）()\[\]]+", "", candidate).strip(" :：-—|")
        clean = re.sub(r"\s+", " ", clean)
        if 2 <= len(clean) <= 56 and clean.lower() not in seen:
            seen.add(clean.lower())
            topics.append(clean)

    for line in (text or "").splitlines():
        raw = line.strip()
        if not raw:
            continue
        if raw.startswith("#"):
            _add(raw.lstrip("#").strip())
        elif re.match(r"^\[(?:Slide|Page)\s+\d+\]\s*(.+)$", raw, re.IGNORECASE):
            m = re.match(r"^\[(?:Slide|Page)\s+\d+\]\s*(.+)$", raw, re.IGNORECASE)
            if m and len(m.group(1)) <= 64:
                _add(m.group(1))
        elif re.match(r"^(?:第[一二三四五六七八九十\d]+[章节讲周]|Chapter\s+\d+|Week\s+\d+|Lecture\s+\d+|Topic\s*:|核心概念|重点)",
                      raw, re.IGNORECASE):
            _add(raw[:56])
        if len(topics) >= limit:
            break

    if not topics and title:
        _add(title)
    return topics[:limit]


def _extract_pptx(raw_bytes: bytes) -> tuple[str, int]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        raise ValueError("Invalid .pptx file (not a valid PowerPoint archive).") from None

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_PPTX_ENTRIES:
            raise ValueError("PowerPoint file exceeds entry limit.")
        if sum(info.file_size for info in infos) > MAX_PPTX_UNCOMPRESSED:
            raise ValueError("PowerPoint file exceeds uncompressed size limit.")

        slides: list[tuple[int, str]] = []
        notes_by_num: dict[int, str] = {}
        for info in infos:
            m_slide = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", info.filename)
            m_note = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", info.filename)
            if not (m_slide or m_note):
                continue
            try:
                root = ET.fromstring(zf.read(info))
            except ET.ParseError:
                continue
            paragraphs: list[str] = []
            # Collect paragraph text runs cleanly across DrawingML (<a:p> / <a:t>).
            for elem in root.iter():
                if elem.tag.endswith("}p"):
                    runs = [t.text.strip() for t in elem.iter() if t.tag.endswith("}t") and t.text and t.text.strip()]
                    if runs:
                        paragraphs.append(" ".join(runs))
            body = "\n".join(paragraphs).strip()
            if m_slide:
                slides.append((int(m_slide.group(1)), body))
            elif m_note and body:
                notes_by_num[int(m_note.group(1))] = body

    if not slides:
        raise ValueError("No readable text slides were found in this .pptx file.")
    slides.sort(key=lambda pair: pair[0])
    sections = []
    for num, body in slides:
        parts = [f"[Slide {num}]"]
        if body:
            parts.append(body)
        if num in notes_by_num:
            parts.append(f"[Speaker Notes] {notes_by_num[num]}")
        sections.append("\n".join(parts))
    text = "\n\n".join(sections).strip()
    if not text:
        raise ValueError("No readable text was found inside this .pptx file.")
    return text[:MAX_MATERIAL_CHARS], len(slides)


def _extract_pdf(raw_bytes: bytes) -> tuple[str, int]:
    import pymupdf

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception:
        raise ValueError("Unable to open PDF file.") from None
    with doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDF files are not supported.")
        if doc.page_count > MAX_PDF_PAGES:
            raise ValueError(f"PDF exceeds the {MAX_PDF_PAGES}-page limit.")
        pages = []
        total = 0
        for idx, page in enumerate(doc, start=1):
            page_text = (page.get_text("text") or "").strip()
            if page_text:
                block = f"[Page {idx}]\n{page_text}"
                pages.append(block)
                total += len(block)
                if total >= MAX_MATERIAL_CHARS:
                    break
        page_count = doc.page_count
    text = "\n\n".join(pages).strip()
    if not text:
        raise ValueError("No extractable text found in this PDF (scanned image PDFs need OCR first).")
    return text[:MAX_MATERIAL_CHARS], max(1, page_count)


def extract_material_text(filename: str, raw_bytes: bytes) -> tuple[str, int]:
    """Extract clean text and page/slide count from .pdf, .pptx, .md, or .txt."""
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_MATERIAL_BYTES:
        raise ValueError("File exceeds the 12 MB size limit.")
    lower = (filename or "").lower()
    if lower.endswith(".pptx"):
        return _extract_pptx(raw_bytes)
    if lower.endswith(".pdf"):
        return _extract_pdf(raw_bytes)
    if lower.endswith((".md", ".markdown", ".txt")):
        try:
            text = raw_bytes.decode("utf-8-sig").strip()
        except UnicodeDecodeError:
            try:
                text = raw_bytes.decode("gb18030").strip()
            except UnicodeDecodeError:
                raise ValueError("Text file must be UTF-8 or GBK/GB18030 encoded.") from None
        if not text:
            raise ValueError("Uploaded text file is empty.")
        text = text[:MAX_MATERIAL_CHARS]
        pages = max(1, (len(text) + 2999) // 3000)
        return text, pages
    raise ValueError("Supported file types: .pdf, .pptx, .md, .txt.")


def decode_base64_file(encoded: str) -> bytes:
    if not encoded or len(encoded) > int(MAX_MATERIAL_BYTES * 1.4):
        raise ValueError("Uploaded file exceeds the size limit.")
    try:
        return base64.b64decode(encoded, validate=True)
    except Exception:
        raise ValueError("Invalid base64 file payload.") from None


def _split_material_chunks(material: dict, *, chunk_size: int = 850) -> list[dict]:
    """Split a course material into provenance-preserving chunks (by slide/page/heading)."""
    text = material.get("content_text") or ""
    if not text.strip():
        return []
    blocks = re.split(r"\n(?=\[(?:Slide|Page)\s+\d+\]|#{1,3}\s+)", text)
    chunks: list[dict] = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        loc_match = re.match(r"^(\[(?:Slide|Page)\s+\d+\]|#{1,3}\s+[^\n]{1,60})", block)
        location = loc_match.group(1).lstrip("#").strip() if loc_match else ""
        if len(block) <= chunk_size:
            chunks.append({
                "material_id": material["material_id"],
                "title": material["title"],
                "kind": material["kind"],
                "location": location,
                "excerpt": block,
            })
        else:
            start = 0
            part = 1
            while start < len(block):
                piece = block[start:start + chunk_size].strip()
                if piece:
                    chunks.append({
                        "material_id": material["material_id"],
                        "title": material["title"],
                        "kind": material["kind"],
                        "location": location or f"Part {part}",
                        "excerpt": piece,
                    })
                start += chunk_size - 120
                part += 1
    return chunks


def retrieve_material_context(materials: list[dict], query: str, *, top_k: int = 4) -> list[dict]:
    """Retrieve the highest-relevance snippets across uploaded syllabus/textbook/notes/PPT."""
    q_tokens = _tokens(query)
    scored: list[tuple[float, int, dict]] = []
    kind_boost = {"slides": 0.35, "teacher_notes": 0.35, "textbook": 0.25, "syllabus": 0.15}
    idx = 0
    for mat in materials:
        title_tokens = _tokens(mat.get("title", ""))
        for chunk in _split_material_chunks(mat):
            idx += 1
            c_tokens = _tokens(chunk["excerpt"]) | title_tokens
            overlap = len(q_tokens & c_tokens) if q_tokens else 0
            score = overlap * 2.0 + kind_boost.get(mat["kind"], 0.1)
            if q_tokens and overlap > 0:
                score += overlap / max(1.0, len(q_tokens) ** 0.5)
            scored.append((score, -idx, chunk))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    # Keep up to 2 chunks per material so multiple uploaded sources can contribute.
    picked: list[dict] = []
    per_mat: Counter[str] = Counter()
    for score, _, chunk in scored:
        if per_mat[chunk["material_id"]] >= 2:
            continue
        picked.append({**chunk, "score": round(score, 2)})
        per_mat[chunk["material_id"]] += 1
        if len(picked) >= top_k:
            break
    return picked


def recall_relevant_mistakes(records: list[dict], query: str, *, limit: int = 4) -> list[dict]:
    """Recall past HW/exam mistakes relevant to the student's current question."""
    if not records:
        return []
    q_tokens = _tokens(query)
    scored: list[tuple[float, dict]] = []
    for rec in records:
        blob = " ".join(filter(None, [
            rec.get("title"), rec.get("topic"), rec.get("mistake_summary"),
            rec.get("root_cause"), rec.get("correction_note"), rec.get("problem_ref"),
        ]))
        r_tokens = _tokens(blob)
        overlap = len(q_tokens & r_tokens) if q_tokens else 0
        status_bonus = 1.5 if rec.get("status") == "open" else (0.7 if rec.get("status") == "reviewing" else 0.0)
        exam_bonus = 0.5 if rec.get("kind") == "exam" else 0.2
        score = overlap * 2.5 + status_bonus + exam_bonus
        scored.append((score, rec))
    scored.sort(key=lambda item: item[0], reverse=True)
    matched = [rec for score, rec in scored if score >= 2.5][:limit]
    if not matched:
        # Always keep up to 2 open mistakes in awareness even on broad questions.
        matched = [rec for rec in records if rec.get("status") != "mastered"][:2]
    return matched


def compute_weak_topics(records: list[dict]) -> list[dict]:
    """Aggregate homework & exam mistake counts per topic for the mistake dashboard."""
    grouped: dict[str, dict] = {}
    for rec in records:
        topic = (rec.get("topic") or "未分类知识点").strip()
        entry = grouped.setdefault(topic, {"topic": topic, "total": 0, "open": 0, "mastered": 0, "exam_hits": 0})
        entry["total"] += 1
        if rec.get("status") == "mastered":
            entry["mastered"] += 1
        else:
            entry["open"] += 1
        if rec.get("kind") == "exam":
            entry["exam_hits"] += 1
    return sorted(grouped.values(), key=lambda x: (x["open"], x["exam_hits"], x["total"]), reverse=True)


def _format_source_ref(chunk: dict) -> dict:
    label = f"{chunk['title']}" + (f" · {chunk['location']}" if chunk.get("location") else "")
    return {
        "material_id": chunk["material_id"],
        "kind": chunk["kind"],
        "title": chunk["title"],
        "location": chunk.get("location", ""),
        "label": label,
        "excerpt": chunk["excerpt"][:240],
    }


def _format_mistake_ref(rec: dict) -> dict:
    ref = f"{rec['title']}" + (f" ({rec['problem_ref']})" if rec.get("problem_ref") else "")
    return {
        "record_id": rec["record_id"],
        "kind": rec["kind"],
        "title": rec["title"],
        "problem_ref": rec.get("problem_ref") or "",
        "topic": rec["topic"],
        "status": rec["status"],
        "mistake_summary": rec["mistake_summary"],
        "label": f"{ref} · {rec['topic']}",
    }


def _offline_socratic_reply(message: str, course_title: str, chunks: list[dict],
                            recalled: list[dict], ui_language: str) -> str:
    zh = _has_cjk(message) or ui_language == "zh-CN"
    lines: list[str] = []
    if zh:
        if chunks:
            top = chunks[0]
            loc = f"（{top['location']}）" if top.get("location") else ""
            snippet = re.sub(r"\s+", " ", top["excerpt"])[:220]
            lines.append(f"结合你上传的《{top['title']}》{loc}：")
            lines.append(f"> {snippet}…")
        else:
            lines.append(f"围绕《{course_title}》的这个问题，我们先不急着跳到最终答案，而是把核心条件拆开看。")
        if recalled:
            m = recalled[0]
            pref = f" {m['problem_ref']}" if m.get("problem_ref") else ""
            lines.append(
                f"\n🧠 **过往错题提醒**：你之前在 **{m['title']}{pref}**（{m['topic']}）里踩过这个坑——「{m['mistake_summary']}」。"
                + (f"（当时错因：{m['root_cause']}）" if m.get("root_cause") else "")
            )
        lines.append(
            "\n💡 **苏格拉底追问**：把你现在的已知条件和目标量分别写出来后，你觉得哪一个前提或定义最容易和刚才提到的坑混在一起？你先试着写出第一步推导，我接着顺着你的思路往下带。"
        )
    else:
        if chunks:
            top = chunks[0]
            loc = f" ({top['location']})" if top.get("location") else ""
            snippet = re.sub(r"\s+", " ", top["excerpt"])[:220]
            lines.append(f"From your uploaded **{top['title']}**{loc}:")
            lines.append(f"> {snippet}...")
        else:
            lines.append(f"Let's unpack your question for **{course_title}** step by step instead of jumping straight to an answer.")
        if recalled:
            m = recalled[0]
            pref = f" {m['problem_ref']}" if m.get("problem_ref") else ""
            lines.append(
                f"\n🧠 **Past Mistake Check**: On **{m['title']}{pref}** ({m['topic']}), you noted: \"{m['mistake_summary']}\"."
            )
        lines.append(
            "\n💡 **Socratic Check**: Looking at the given conditions here, which assumption or definition connects directly to your first step? Share your initial attempt and we will build from there."
        )
    return "\n".join(lines)


def _extract_takeaway(reply: str, message: str) -> str:
    clean = re.sub(r"[#*>`]+", "", reply or "").strip()
    first = next((line.strip() for line in clean.splitlines() if len(line.strip()) >= 8), clean[:140])
    return (first[:140] + "…") if len(first) > 140 else (first or message[:120])


def run_study_chat(store, workspace_id: str, message: str, *, client=None,
                   ui_language: str = "zh-CN", focus_record_id: str | None = None) -> dict:
    """Run one context-aware Socratic tutoring turn backed by uploaded materials & mistake memory."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")
    text = (message or "").strip()
    if not text:
        raise ValueError("Please enter a question.")

    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    history = store.list_study_qa(workspace_id, limit=12)

    focused_record = None
    if focus_record_id:
        focused_record = next((r for r in records if r["record_id"] == focus_record_id), None)

    search_query = text
    if focused_record:
        search_query = f"{text} {focused_record['topic']} {focused_record['mistake_summary']}"

    chunks = retrieve_material_context(materials, search_query, top_k=4)
    recalled = recall_relevant_mistakes(records, search_query, limit=4)
    if focused_record and all(r["record_id"] != focused_record["record_id"] for r in recalled):
        recalled = [focused_record] + recalled[:3]

    open_mistakes = [r for r in records if r.get("status") != "mastered"]
    past_questions = [t["content"] for t in history if t["role"] == "user"][-8:]

    cited_refs = [_format_source_ref(c) for c in chunks]
    mistake_refs = [_format_mistake_ref(r) for r in recalled]

    # Build rich, grounded context block for the LLM.
    context_sections: list[str] = [f"Course: {course['title']}" + (f" ({course['course_id']})" if course.get("course_id") else "")]
    if chunks:
        mat_lines = []
        for idx, c in enumerate(chunks, start=1):
            kind_en, kind_zh = MATERIAL_KIND_LABELS.get(c["kind"], (c["kind"], c["kind"]))
            loc = f" · {c['location']}" if c.get("location") else ""
            mat_lines.append(f"[{idx}] ({kind_zh}/{kind_en}) {c['title']}{loc}\n{c['excerpt'][:780]}")
        context_sections.append("=== Uploaded Course Materials (Relevant Passages) ===\n" + "\n\n".join(mat_lines))
    elif course.get("syllabus_text"):
        context_sections.append("=== Course Overview / Syllabus ===\n" + course["syllabus_text"][:1200])

    if recalled or open_mistakes:
        seen_ids = set()
        m_lines = []
        for r in (recalled + open_mistakes):
            if r["record_id"] in seen_ids:
                continue
            seen_ids.add(r["record_id"])
            pref = f" {r['problem_ref']}" if r.get("problem_ref") else ""
            rc = f" | 错因: {r['root_cause']}" if r.get("root_cause") else ""
            cn = f" | 订正: {r['correction_note']}" if r.get("correction_note") else ""
            m_lines.append(f"- [{r['kind'].upper()} · {r['status']}] {r['title']}{pref} | 知识点: {r['topic']} | 错题记录: {r['mistake_summary']}{rc}{cn}")
            if len(m_lines) >= 8:
                break
        context_sections.append("=== Student's Recorded Homework & Exam Mistakes (REMEMBER THESE!) ===\n" + "\n".join(m_lines))

    if past_questions:
        context_sections.append("=== Questions Previously Asked by This Student ===\n" + "\n".join(f"- {q[:140]}" for q in past_questions))

    prefer_zh = _has_cjk(text) or ui_language == "zh-CN"
    lang_directive = "Reply primarily in natural, clear Simplified Chinese (keeping standard English technical terms in parentheses when helpful)." if prefer_zh else "Reply in clear, concise English."

    system_prompt = (
        "You are a brilliant, warm, Socratic private course tutor inside the student's personal course study notebook.\n"
        f"{lang_directive}\n"
        "Core coaching principles:\n"
        "1. GROUNDED IN UPLOADED MATERIALS: Directly reference the student's uploaded syllabus, textbook, teacher notes, or PPT slides (citing document title & slide/page number when relevant).\n"
        "2. MISTAKE-AWARE MEMORY: Actively connect the current question to any relevant past homework or exam mistakes recorded in the student's profile. Call out recurring pitfalls gently and specifically.\n"
        "3. TRUE SOCRATIC PEDAGOGY: Never dump a full final solution to a graded homework/exam problem outright. Instead, explain the core intuition/concept clearly in 2-4 crisp sentences or short bullets, show how to set up the reasoning, and ALWAYS finish with 1 concrete, targeted Socratic guiding question that nudges the student to take the next step themselves.\n"
        "4. PRACTICAL & ZERO BUREAUCRACY: Never lecture the student about abstract compliance frameworks, policy lattices, or abstention rules. Focus 100% on helping them deeply understand the material and stop repeating past mistakes.\n\n"
        + "\n\n".join(context_sections)
    )

    llm_messages = [{"role": "system", "content": system_prompt}]
    for h in history[-8:]:
        llm_messages.append({"role": h["role"], "content": h["content"][:1200]})
    llm_messages.append({"role": "user", "content": text})

    started = monotonic()
    mode = "offline"
    model_name = "offline-socratic"
    reply_text = ""
    fallback_reason = None

    if client is not None:
        try:
            llm_reply = client.chat(llm_messages, max_tokens=1400)
            if llm_reply.content and llm_reply.content.strip():
                reply_text = llm_reply.content.strip()
                mode = "live"
                model_name = llm_reply.model or client.model or "live-llm"
        except ProviderError as err:
            fallback_reason = str(err)
        except Exception:
            fallback_reason = "Provider temporarily unavailable; switched to local study tutor."

    if not reply_text:
        reply_text = _offline_socratic_reply(text, course["title"], chunks, recalled, ui_language)

    latency_ms = round(1000 * (monotonic() - started))
    takeaway = _extract_takeaway(reply_text, text)

    user_row = store.append_study_qa(workspace_id, "user", text, mode=mode, model=model_name)
    assistant_row = store.append_study_qa(
        workspace_id, "assistant", reply_text,
        mode=mode, model=model_name,
        cited_sources=cited_refs, recalled_mistakes=mistake_refs,
        key_takeaway=takeaway, latency_ms=latency_ms,
    )

    return {
        "workspace_id": workspace_id,
        "mode": mode,
        "model": model_name,
        "latency_ms": latency_ms,
        "fallback_reason": fallback_reason,
        "user_turn": user_row,
        "assistant_turn": assistant_row,
        "cited_sources": cited_refs,
        "recalled_mistakes": mistake_refs,
    }


def _offline_smart_note(course: dict, materials: list[dict], records: list[dict],
                        qa_turns: list[dict], focus: str | None, ui_language: str) -> str:
    zh = ui_language == "zh-CN" or _has_cjk(course.get("title", "")) or _has_cjk(focus or "")
    weak = compute_weak_topics(records)
    user_qs = [t for t in qa_turns if t["role"] == "user"]
    asst_ts = [t for t in qa_turns if t["role"] == "assistant"]
    title = course["title"] + (f" · {focus}" if focus else "")

    if zh:
        lines = [f"# {title} — 智能课程学习笔记", ""]
        lines.append(f"> 综合来源：**{len(materials)} 份课程资料** · **{len(records)} 条作业/考试错题** · **{len(user_qs)} 条历史提问**")
        lines.append("")
        lines.append("## 1. 课程资料核心脉络（大纲 / 教材 / 老师 Note / PPT）")
        if materials:
            for m in materials:
                _, kzh = MATERIAL_KIND_LABELS.get(m["kind"], (m["kind"], m["kind"]))
                topics_str = "、".join(m.get("topics")[:6]) if m.get("topics") else "全文已入库"
                preview = re.sub(r"\s+", " ", (m.get("content_text") or "")[:260]).strip()
                lines.append(f"### [{kzh}] {m['title']}（{m.get('page_count', 1)} 页/张）")
                lines.append(f"- **提取主题**：{topics_str}")
                if preview:
                    lines.append(f"- **内容摘录**：{preview}…")
                lines.append("")
        else:
            lines.append("- 暂未上传课程资料。上传大纲、教材、老师 Note 或 PPT 后重新生成，笔记会自动整合各页重点。\n")

        lines.append("## 2. 作业与考试错题复盘（高频避坑清单）")
        if weak:
            top_weak = "、".join(f"{w['topic']}（待攻克 {w['open']}/{w['total']}）" for w in weak[:5])
            lines.append(f"- **薄弱知识点排序**：{top_weak}\n")
        if records:
            for r in records:
                _, rzh = RECORD_KIND_LABELS.get(r["kind"], (r["kind"], r["kind"]))
                status_tag = "🔴 待攻克" if r["status"] == "open" else ("🟡 复习中" if r["status"] == "reviewing" else "🟢 已掌握")
                pref = f" {r['problem_ref']}" if r.get("problem_ref") else ""
                score = f"（成绩：{r['score_text']}）" if r.get("score_text") else ""
                lines.append(f"- **{status_tag} [{rzh}] {r['title']}{pref}{score} · {r['topic']}**")
                lines.append(f"  - 错题现象：{r['mistake_summary']}")
                if r.get("root_cause"):
                    lines.append(f"  - 错因定位：{r['root_cause']}")
                if r.get("correction_note"):
                    lines.append(f"  - 订正与避坑：{r['correction_note']}")
            lines.append("")
        else:
            lines.append("- 暂未记录作业或考试错题。把每次 HW / 期中 / 期末错题记入后，系统会自动汇总错因规律。\n")

        lines.append("## 3. 我的历史提问汇总与核心思路")
        if user_qs:
            for i, q in enumerate(user_qs[-15:], start=1):
                takeaway = ""
                if i - 1 < len(asst_ts) and asst_ts[i - 1].get("key_takeaway"):
                    takeaway = f" → *要点：{asst_ts[i - 1]['key_takeaway']}*"
                lines.append(f"{i}. **提问**：{q['content']}{takeaway}")
            lines.append("")
        else:
            lines.append("- 暂无提问记录。你在苏格拉底对话里问过的每个问题都会自动沉淀到这里。\n")

        lines.append("## 4. 考前苏格拉底自测追问")
        prompts = []
        for r in [x for x in records if x["status"] != "mastered"][:3]:
            prompts.append(f"- 针对 **{r['topic']}**（曾在 {r['title']} 出错）：如果考题把条件换一种表述，你如何用第一步检验避免再犯「{r['mistake_summary'][:50]}」？")
        for m in materials[:2]:
            if m.get("topics"):
                prompts.append(f"- 不看《{m['title']}》，你能否用自己的话讲清楚 **{m['topics'][0]}** 的核心前提和适用边界？")
        if not prompts:
            prompts.append("- 选一个今天刚学的核心概念，尝试不看笔记写出它的定义、一个正例和一个反例。")
        lines.extend(prompts)
        return "\n".join(lines).strip()

    lines = [f"# {title} — Smart Course Study Notes", ""]
    lines.append(f"> Synthesized from **{len(materials)} course materials**, **{len(records)} homework/exam records**, and **{len(user_qs)} past questions**.\n")
    lines.append("## 1. Core Takeaways from Uploaded Materials")
    for m in materials:
        ken, _ = MATERIAL_KIND_LABELS.get(m["kind"], (m["kind"], m["kind"]))
        lines.append(f"- **[{ken}] {m['title']}**: " + (", ".join(m.get("topics")[:5]) or "Indexed"))
    if not materials:
        lines.append("- No materials uploaded yet.")
    lines.append("\n## 2. Homework & Exam Mistake Review")
    for r in records:
        lines.append(f"- **[{r['status'].upper()}] {r['title']} ({r['topic']})**: {r['mistake_summary']}"
                     + (f" — Fix: {r['correction_note']}" if r.get("correction_note") else ""))
    if not records:
        lines.append("- No homework or exam mistakes recorded yet.")
    lines.append("\n## 3. Summary of Questions You Asked")
    for idx, q in enumerate(user_qs[-15:], start=1):
        lines.append(f"{idx}. {q['content']}")
    if not user_qs:
        lines.append("- No questions logged yet.")
    return "\n".join(lines).strip()


def generate_smart_note(store, workspace_id: str, *, client=None, title: str | None = None,
                        focus: str | None = None, ui_language: str = "zh-CN") -> dict:
    """Synthesize a unified, smart study note from uploaded materials + HW/exam mistakes + past Q&A."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    qa_turns = store.list_study_qa(workspace_id, limit=60)
    user_qs = [t for t in qa_turns if t["role"] == "user"]

    note_title = (title or "").strip() or (
        f"{course['title']} · {focus.strip()} 复习笔记" if (focus and focus.strip())
        else f"{course['title']} · 智能学习总笔记"
    )

    generated_by = "offline"
    markdown = ""

    if client is not None and (materials or records or user_qs):
        # Assemble compact, high-signal synthesis payload within safe token budget.
        mat_chunks = retrieve_material_context(materials, focus or course["title"], top_k=6) if focus else []
        mat_summary_blocks = []
        budget = 7500
        if mat_chunks:
            for c in mat_chunks:
                block = f"### {c['title']} ({c.get('location') or c['kind']})\n{c['excerpt'][:950]}"
                mat_summary_blocks.append(block)
                budget -= len(block)
        for m in materials:
            if budget <= 400:
                break
            _, kzh = MATERIAL_KIND_LABELS.get(m["kind"], (m["kind"], m["kind"]))
            snippet = (m.get("content_text") or "")[:min(1600, budget)]
            topics_line = ", ".join(m.get("topics")[:8])
            block = f"### [{kzh}] {m['title']} (Topics: {topics_line})\n{snippet}"
            mat_summary_blocks.append(block)
            budget -= len(block)

        mistake_lines = []
        for r in records[:25]:
            pref = f" {r['problem_ref']}" if r.get("problem_ref") else ""
            mistake_lines.append(
                f"- [{r['kind']}/{r['status']}] {r['title']}{pref} | Topic: {r['topic']} | Mistake: {r['mistake_summary']}"
                + (f" | Root cause: {r['root_cause']}" if r.get("root_cause") else "")
                + (f" | Fix: {r['correction_note']}" if r.get("correction_note") else "")
            )

        qa_lines = []
        for t in qa_turns[-24:]:
            who = "Student Q" if t["role"] == "user" else "Tutor"
            qa_lines.append(f"- {who}: {t['content'][:320]}")

        zh = ui_language == "zh-CN" or _has_cjk(course["title"]) or _has_cjk(focus or "")
        lang_rule = "Write the entire study note in clear, well-structured Simplified Chinese (keeping key English technical terms in parentheses)." if zh else "Write the study note in clear, structured English."

        prompt = (
            "You are an expert university study coach creating a high-value, personalized course study guide in Markdown.\n"
            f"{lang_rule}\n"
            "Synthesize ALL provided sources (uploaded syllabus/textbook/teacher notes/PPT + recorded homework & exam mistakes + every question the student asked) into 4 crisp, genuinely insightful sections:\n"
            "1. **课程资料核心脉络** (Key concepts, definitions, formulas, and slide/note highlights — accurately grounded in the uploaded materials; never invent readings not present).\n"
            "2. **作业 & 考试高频错题复盘与避坑指南** (Group the student's actual HW/exam mistakes by root cause & topic, highlight still-open traps, and give concrete verification checks).\n"
            "3. **我的提问汇总与思维盲区梳理** (Summarize the questions the student actually asked across chats and what core ideas they clarified).\n"
            "4. **苏格拉底考前自测清单（3–5 题）** (Targeted self-check questions that specifically probe the student's open mistakes and uploaded PPT/note key points — ask guiding questions rather than dumping answers).\n"
            "Keep the formatting clean, scannable, and immediately useful for exam prep."
        )
        user_payload = (
            f"Course: {course['title']}\nFocus: {focus or 'Full Course Synthesis'}\n\n"
            f"=== UPLOADED MATERIALS ({len(materials)}) ===\n" + ("\n\n".join(mat_summary_blocks) or "(None)") + "\n\n"
            f"=== HOMEWORK & EXAM MISTAKES ({len(records)}) ===\n" + ("\n".join(mistake_lines) or "(None)") + "\n\n"
            f"=== STUDENT Q&A HISTORY ({len(user_qs)} questions) ===\n" + ("\n".join(qa_lines) or "(None)")
        )
        try:
            reply = client.chat([
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_payload},
            ], max_tokens=2200)
            if reply.content and reply.content.strip():
                markdown = reply.content.strip()
                generated_by = reply.model or client.model or "live-llm"
        except Exception:
            markdown = ""

    if not markdown:
        markdown = _offline_smart_note(course, materials, records, qa_turns, focus, ui_language)

    saved = store.save_course_note(
        workspace_id, title=note_title, markdown=markdown, focus=focus,
        sources_count=len(materials), mistakes_count=len(records),
        questions_count=len(user_qs), generated_by=generated_by,
    )
    return saved


def seed_sample_course(store, *, ui_language: str = "zh-CN") -> dict:
    """Create a rich, ready-to-explore sample course with syllabus, teacher notes, PPT, and HW/exam mistakes."""
    course = store.create_workspace(
        title="概率与统计建模（示例课）",
        course_id="STAT 3570",
        discipline="math_ds",
        assessment_id="course",
        assessment_type="homework",
        syllabus_text="STAT 3570 概率与统计建模：涵盖条件概率、贝叶斯推断、最大似然估计、正则化与交叉验证。每周作业 + 两次期中 + 期末。",
        source_confirmed=True,
        language_mode="bilingual_bridge",
        ui_language=ui_language,
    )
    wid = course["workspace_id"]

    syllabus_doc = (
        "# STAT 3570 课程大纲 (Syllabus)\n"
        "## 课程进度与考核\n"
        "- Week 1–3: 条件概率、全概率公式、贝叶斯定理（HW1, HW2）\n"
        "- Week 4–6: 最大似然估计 (MLE)、偏差-方差权衡、过拟合与正则化（HW3, Midterm 1）\n"
        "- Week 7–10: 交叉验证、数据预处理防泄露、线性与广义线性模型（HW4, Final）\n"
        "## 平时学习建议\n"
        "独立思考每道作业题的第一步假设；鼓励使用苏格拉底式提问梳理思路，但考试与作业禁止直接抄写完整答案。"
    )
    teacher_note = (
        "# 第 3 周老师讲义：贝叶斯更新与条件概率易错点\n"
        "## 核心公式\n"
        "后验概率 P(θ | D) ∝ P(D | θ) · P(θ)，其中 P(θ) 是先验（Prior），P(D | θ) 是似然（Likelihood），分母 P(D) = Σ P(D | θ_i)P(θ_i) 是边缘证据（全概率公式）。\n"
        "## 老师强调的高频坑\n"
        "1. 切忌混淆 P(患病 | 阳性) 与 P(阳性 | 患病)（基础比率谬误 / Base-rate fallacy）。\n"
        "2. 当基础发病率极低（例如 0.1%）时，即使检测灵敏度 99%，假阳性总数仍可能远超真阳性。"
    )
    ppt_doc = (
        "[Slide 1]\nLecture 4: 最大似然估计 (MLE) 与过拟合陷阱\n\n"
        "[Slide 2]\n交叉验证与数据泄露 (Data Leakage)\n"
        "- 错误做法：先在全数据集上 fit StandardScaler / PCA，再划分训练集与验证集。\n"
        "- 正确做法：使用 Pipeline，仅在每一折的训练集 (train fold) 上 fit，验证集只做 transform。\n"
        "[Speaker Notes] 期中考试必考题：问为什么全量标准化会高估验证集表现。\n\n"
        "[Slide 3]\n偏差-方差权衡与 L2 正则化 (Ridge)\n"
        "- 当特征存在多重共线性时，普通最小二乘 (OLS) 矩阵 X^T X 接近奇异，权重方差爆炸。\n"
        "- 加入 λ||w||_2^2 惩罚项相当于给权重加零均值高斯先验（MAP 视角连接贝叶斯！）。"
    )

    store.add_material(wid, kind="syllabus", title="STAT 3570 课程大纲", filename="STAT3570_Syllabus.md",
                       content_text=syllabus_doc, topics=extract_topics(syllabus_doc, title="课程大纲"), page_count=1)
    store.add_material(wid, kind="teacher_notes", title="第3周老师讲义：贝叶斯与条件概率", filename="Week3_Teacher_Notes.md",
                       content_text=teacher_note, topics=extract_topics(teacher_note, title="贝叶斯与条件概率"), page_count=2)
    store.add_material(wid, kind="slides", title="Lecture 4 PPT：MLE、过拟合与数据泄露", filename="Lecture04_MLE_Leakage.pptx",
                       content_text=ppt_doc, topics=extract_topics(ppt_doc, title="MLE与数据泄露"), page_count=3)

    store.add_assessment_record(
        wid, kind="homework", title="HW 2", date_label="Week 3", score_text="82/100",
        problem_ref="第 3 题", topic="条件概率与贝叶斯定理",
        mistake_summary="把 P(阳性 | 患病) 直接当成 P(患病 | 阳性)，漏乘了 0.5% 的先验发病率。",
        root_cause="概念混淆（基础比率谬误）",
        correction_note="先画 2x2 频数树或写出分子 P(D|θ)P(θ) 与分母全概率两项，再代入数字。",
        status="open",
    )
    store.add_assessment_record(
        wid, kind="exam", title="Midterm 1", date_label="Week 6", score_text="78/100",
        problem_ref="第 5 题", topic="交叉验证与数据泄露",
        mistake_summary="实验设计题里把 StandardScaler 放在 K-Fold 划分之前，导致验证集均值/方差泄露进训练。",
        root_cause="流程顺序错误",
        correction_note="记住：任何需要估计统计量（均值/方差/PCA/特征选择）的步骤都必须在 train fold 内 fit。",
        status="open",
    )
    return course
