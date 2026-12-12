"""Memory-driven Course Study Notebook: materials vault, HW/exam mistake tracker,
context-aware Socratic tutor, and smart study note synthesizer."""
from __future__ import annotations

import base64
from collections import Counter
import io
from pathlib import Path
import re
from time import monotonic
import xml.etree.ElementTree as ET
import zipfile

from .llm_client import ProviderError

MAX_MATERIAL_BYTES = 250 * 1024 * 1024
MAX_MATERIAL_CHARS = 600_000
MAX_PDF_PAGES = 1200
MAX_PPTX_ENTRIES = 800
MAX_PPTX_UNCOMPRESSED = 64 * 1024 * 1024
MAX_ZIP_FILES = 60
MAX_ZIP_UNCOMPRESSED = 400 * 1024 * 1024
MAX_SPLIT_PARTS = 24

MATERIAL_KINDS = ("syllabus", "textbook", "teacher_notes", "slides", "homework", "exam")
RECORD_KINDS = ("homework", "exam", "quiz", "lab")
RECORD_STATUSES = ("open", "reviewing", "mastered")

MATERIAL_KIND_LABELS = {
    "syllabus": ("Syllabus", "课程大纲"),
    "textbook": ("Textbook", "教材章节"),
    "teacher_notes": ("Teacher Notes", "老师讲义/Note"),
    "slides": ("Slides (PPT)", "课件 PPT"),
    "homework": ("Homework / Lab", "作业与实验"),
    "exam": ("Exam / Quiz", "考试与真题"),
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


_FRONTMATTER_RE = re.compile(r"^(?:封面|封底|扉页|版权|目录|前言|序言|第五版前言|说明|内容提要|cover|contents|preface|index)$", re.IGNORECASE)


def _group_pdf_bookmarks(toc: list, total_pages: int) -> list[dict]:
    """Group PDF Table-of-Contents bookmarks into Level-1 chapters with page spans and subsections."""
    if not toc or len(toc) < 2:
        return []
    min_level = min(int(item[0]) for item in toc if len(item) >= 3)
    top_indices = [i for i, item in enumerate(toc) if len(item) >= 3 and int(item[0]) == min_level]
    if len(top_indices) < 2:
        return []

    chapters: list[dict] = []
    for pos, idx in enumerate(top_indices):
        title = re.sub(r"\s+", " ", str(toc[idx][1] or "")).strip()
        p_start = max(1, min(total_pages, int(toc[idx][2] or 1)))
        next_idx = top_indices[pos + 1] if pos + 1 < len(top_indices) else len(toc)
        p_end = max(p_start, min(total_pages, int(toc[next_idx][2] or total_pages) - 1)) if pos + 1 < len(top_indices) else total_pages
        if _FRONTMATTER_RE.match(title) and len(top_indices) >= 3:
            continue
        subs = []
        for sub_row in toc[idx + 1:next_idx]:
            if len(sub_row) >= 3:
                st = re.sub(r"\s+", " ", str(sub_row[1] or "")).strip()
                sp = max(1, min(total_pages, int(sub_row[2] or p_start)))
                if st:
                    subs.append({"title": st, "page": sp})
        chapters.append({
            "title": title,
            "page_start": p_start,
            "page_end": p_end,
            "page_count": max(1, p_end - p_start + 1),
            "subsections": subs,
        })
    return chapters if len(chapters) >= 2 else []


def _extract_pdf_rich(raw_bytes: bytes) -> dict:
    """Extract PDF text, real bookmark chapters, and handle scanned image PDFs cleanly."""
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
        page_count = doc.page_count
        toc = doc.get_toc() or []
        chapters = _group_pdf_bookmarks(toc, page_count)

        pages = []
        total = 0
        non_empty_pages = 0
        for idx, page in enumerate(doc, start=1):
            page_text = (page.get_text("text") or "").strip()
            if page_text:
                non_empty_pages += 1
                block = f"[Page {idx}]\n{page_text}"
                pages.append(block)
                total += len(block)
                if total >= MAX_MATERIAL_CHARS:
                    break

        text = "\n\n".join(pages).strip()
        is_scanned = (non_empty_pages == 0) or (total / max(1, min(page_count, 50)) < 120)

        # Pure scanned PDF with rich bookmarks (e.g. 320-page textbook PDF with TOC) -> build searchable chapter outline!
        if not text and chapters:
            outline_blocks = []
            for ch in chapters:
                lines = [f"## {ch['title']} (p.{ch['page_start']}-{ch['page_end']})"]
                for sub in ch["subsections"]:
                    lines.append(f"- {sub['title']} (p.{sub['page']})")
                outline_blocks.append("\n".join(lines))
            text = "[Scanned Textbook · PDF Bookmarks Indexed]\n\n" + "\n\n".join(outline_blocks)
        elif not text:
            # Scanned PDF without bookmarks -> fast local RapidOCR on up to 3 sample pages so it's immediately usable!
            from . import local_latex
            ocr_blocks = []
            for p_idx in range(min(page_count, 3)):
                pix = doc[p_idx].get_pixmap(dpi=130, alpha=False)
                _, otxt = local_latex._ocr_rapidocr(pix.tobytes("png"))
                if otxt and otxt.strip():
                    ocr_blocks.append(f"[Page {p_idx + 1} · Local OCR Preview]\n{otxt.strip()}")
            text = "\n\n".join(ocr_blocks).strip() or f"[Scanned PDF · {page_count} pages cached locally — open in ✍️ 手写转 LaTeX to transcribe any pages]"

    return {
        "text": text[:MAX_MATERIAL_CHARS],
        "page_count": max(1, page_count),
        "chapters": chapters,
        "is_scanned": is_scanned,
    }


def _extract_pdf(raw_bytes: bytes) -> tuple[str, int]:
    info = _extract_pdf_rich(raw_bytes)
    return info["text"], info["page_count"]


SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def _extract_docx(raw_bytes: bytes) -> tuple[str, int]:
    """Zero-dependency Word/WPS (.docx) extractor supporting headings, tables, and Office Math (OMML)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        raise ValueError("Invalid .docx file (not a valid Word archive).") from None

    with zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Invalid .docx file (missing word/document.xml).")
        infos = zf.infolist()
        if len(infos) > MAX_PPTX_ENTRIES or sum(i.file_size for i in infos) > MAX_PPTX_UNCOMPRESSED:
            raise ValueError("Word file exceeds archive size limits.")
        try:
            root = ET.fromstring(zf.read("word/document.xml"))
        except ET.ParseError:
            raise ValueError("Unable to parse Word document XML.") from None

        body = next((e for e in root if e.tag.endswith("}body")), root)
        blocks: list[str] = []

        def _para_text(p_elem) -> str:
            parts: list[str] = []
            for elem in p_elem.iter():
                tag = elem.tag.rsplit("}", 1)[-1]
                if tag == "t" and elem.text:
                    parts.append(elem.text)
                elif tag == "tab":
                    parts.append(" ")
                elif tag == "br":
                    parts.append("\n")
            return "".join(parts).strip()

        def _heading_prefix(p_elem) -> str:
            for elem in p_elem.iter():
                if elem.tag.endswith("}pStyle"):
                    val = next((v for k, v in elem.attrib.items() if k.endswith("}val") or k == "val"), "")
                    m = re.search(r"(?:Heading|标题|Title)\s*([1-3])?", val, re.IGNORECASE)
                    if m:
                        lvl = int(m.group(1) or 1)
                        return "#" * max(1, min(3, lvl)) + " "
            return ""

        for child in body:
            ctag = child.tag.rsplit("}", 1)[-1]
            if ctag == "p":
                txt = _para_text(child)
                if txt:
                    blocks.append(_heading_prefix(child) + txt)
            elif ctag == "tbl":
                rows_md: list[str] = []
                for tr in child:
                    if not tr.tag.endswith("}tr"):
                        continue
                    cells = []
                    for tc in tr:
                        if not tc.tag.endswith("}tc"):
                            continue
                        cell_parts = [_para_text(p) for p in tc if p.tag.endswith("}p")]
                        cells.append(" ".join(x for x in cell_parts if x).replace("|", "\\|"))
                    if any(cells):
                        rows_md.append("| " + " | ".join(cells) + " |")
                if rows_md:
                    if len(rows_md) >= 2:
                        ncols = max(1, rows_md[0].count("|") - 1)
                        rows_md.insert(1, "| " + " | ".join(["---"] * ncols) + " |")
                    blocks.append("\n".join(rows_md))

        text = "\n\n".join(blocks).strip()
        if not text:
            raise ValueError("No readable text was found inside this .docx file.")
        text = text[:MAX_MATERIAL_CHARS]
        pages = max(1, (len(text) + 2499) // 2500)
        return text, pages


def _extract_image_material(filename: str, raw_bytes: bytes) -> tuple[str, int]:
    """Transcribe an uploaded photo (blackboard / handwritten notes / problem snapshot) locally into Markdown+LaTeX."""
    from . import local_latex

    res = local_latex.ocr_photo_to_markdown_latex(raw_bytes, filename)
    body = (
        f"[Photo Material · {res['engine']}]\n\n"
        f"{res['latex_markdown']}"
    ).strip()
    return body[:MAX_MATERIAL_CHARS], 1


def extract_material_text(filename: str, raw_bytes: bytes) -> tuple[str, int]:
    """Extract clean text and page/slide count from .pdf, .pptx, .md, .txt, or photo images."""
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_MATERIAL_BYTES:
        raise ValueError(f"File exceeds the {MAX_MATERIAL_BYTES // (1024 * 1024)} MB size limit.")
    lower = (filename or "").lower()
    if lower.endswith(".pptx"):
        return _extract_pptx(raw_bytes)
    if lower.endswith(".docx"):
        return _extract_docx(raw_bytes)
    if lower.endswith(".pdf"):
        return _extract_pdf(raw_bytes)
    if lower.endswith(SUPPORTED_IMAGE_EXTS):
        return _extract_image_material(filename, raw_bytes)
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
    raise ValueError("Supported file types: .pdf, .pptx, .docx, .md, .txt, .png, .jpg, .jpeg, .webp.")


def decode_base64_file(encoded: str) -> bytes:
    if not encoded or len(encoded) > int(MAX_MATERIAL_BYTES * 1.4):
        raise ValueError("Uploaded file exceeds the size limit.")
    try:
        return base64.b64decode(encoded, validate=True)
    except Exception:
        raise ValueError("Invalid base64 file payload.") from None


def classify_material(filename: str, content_text: str, page_count: int = 1) -> tuple[str, str]:
    """Auto-classify a course document from filename, extension, length, and text cues."""
    name = (filename or "").lower()
    head = (content_text or "")[:3000].lower()
    scores: dict[str, float] = {k: 0.0 for k in MATERIAL_KINDS}
    reasons: dict[str, list[str]] = {k: [] for k in MATERIAL_KINDS}

    def bump(kind: str, weight: float, reason: str):
        scores[kind] += weight
        if reason and reason not in reasons[kind]:
            reasons[kind].append(reason)

    # Extension signal
    if name.endswith(".pptx"):
        bump("slides", 6.0, "PPTX 演示文稿")

    # Strong filename cues
    if re.search(r"syllabus|schedule|polic(?:y|ies)|course[_\s-]?info|outline|大纲|教学计划|课程表", name):
        bump("syllabus", 6.0, "文件名含大纲/日程标识")
    if re.search(r"(?:^|[\W_])(?:hw|homework|pset|problem[_\s-]?set|assignment|lab)\d*|作业|习题|实验", name):
        bump("homework", 6.0, "文件名含作业/HW标识")
    if re.search(r"exam|midterm|final|quiz|mock[_\s-]?test|期中|期末|考试|真题|测验", name):
        bump("exam", 6.0, "文件名含考试/测验标识")
    if re.search(r"slide|deck|lec(?:ture)?[_\s-]?\d+|ppt|课件", name):
        bump("slides", 4.5, "文件名含课件/Lecture标识")
    if re.search(r"textbook|book|typed[_\s-]?notes|chapter|ch\d+|vol\.?\s*\d+|volume|edition|教材|教科书|讲义全书|上册|下册|第[一二三四五六七八九十\d]+版|华东师大|同济|z-library", name):
        bump("textbook", 5.5, "文件名含教材/上下册/版本标识")
    if "[scanned textbook" in head:
        bump("textbook", 4.5, "扫描版书签教材")
    if re.search(r"handout|note|summary|cheat[_\s-]?sheet|guide|review|课堂笔记|手写笔记|讲义|笔记|专题|要点|板书|黑板|拍照|照片|screenshot|photo|img[_-]?\d", name):
        bump("teacher_notes", 5.0, "文件名含课堂笔记/照片/板书标识")
    if "[photo material" in head:
        bump("teacher_notes", 2.0, "照片自动 OCR 转 LaTeX")

    # Content cues (top 3000 chars)
    if sum(1 for kw in ("grading", "office hours", "course policy", "academic integrity",
                        "prerequisites", "syllabus", "schedule", "成绩", "考核", "课程大纲", "教学进度")
           if kw in head) >= 2:
        bump("syllabus", 3.5, "正文包含考核/课程安排")
    if re.search(r"\b(?:homework|assignment|problem\s+1|due\s+date|gradescope)\b|作业\s*\d+|习题\s*\d+", head):
        bump("homework", 3.2, "正文包含作业题号/提交说明")
    if re.search(r"\b(?:midterm|final\s+exam|exam\s+\d+|quiz\s+\d+|time\s+limit|closed\s+book)\b|期中考试|期末考试|满分", head):
        bump("exam", 3.5, "正文包含考试/试卷说明")
    if "[slide 1]" in head or "[speaker notes]" in head:
        bump("slides", 4.0, "包含幻灯片页码结构")
    if page_count >= 16 and scores["homework"] < 5 and scores["exam"] < 5 and scores["syllabus"] < 5:
        bump("textbook", 3.2, f"长篇系统讲义/教材（{page_count} 页）")
    elif re.search(r"\b(?:theorem|lemma|proposition|definition|corollary|proof)\b|定理|引理|定义|证明", head):
        bump("teacher_notes", 2.2, "包含定理/定义/讲义推导")

    best_kind = max(MATERIAL_KINDS, key=lambda k: (scores[k], 1 if k == "teacher_notes" else 0))
    if scores[best_kind] <= 0.5:
        best_kind = "textbook" if page_count >= 15 else "teacher_notes"
        return best_kind, "默认归入讲义/教材"
    return best_kind, " + ".join(reasons[best_kind][:2]) or MATERIAL_KIND_LABELS[best_kind][1]


def _count_pages_in_slice(text: str) -> int:
    markers = re.findall(r"\[(?:Page|Slide)\s+(\d+)\]", text)
    if markers:
        return max(1, len(set(markers)))
    return max(1, (len(text) + 2999) // 3000)


def _split_by_headings(text: str, pattern: str, *, min_part_chars: int = 320, skip_ranges: bool = False) -> list[tuple[str, str]]:
    """Split text at top-level structural heading lines, keeping intro preamble attached to Part 1."""
    lines = text.splitlines()
    starts: list[tuple[int, str]] = []
    seen_labels: set[str] = set()
    for idx, raw in enumerate(lines):
        stripped = raw.strip()
        m = re.match(pattern, stripped, re.IGNORECASE)
        if not m or len(stripped) > 90:
            continue
        if skip_ranges and re.search(r"\d+\s*(?:and|&|-|–|—|to|和|与|、)\s*\d+", stripped, re.IGNORECASE):
            continue
        label = re.sub(r"^#+\s*", "", stripped).strip(" :：-—")
        norm = re.sub(r"\s+", " ", label.lower())
        if norm in seen_labels:
            continue
        seen_labels.add(norm)
        starts.append((idx, label))

    if len(starts) < 2:
        return []

    preamble = "\n".join(lines[:starts[0][0]]).strip()
    parts: list[tuple[str, str]] = []
    if preamble and len(preamble) > 1800:
        # Preserve substantial content before the first matched heading instead of dropping it.
        if _count_pages_in_slice(preamble) >= 14:
            parts.extend(_split_by_page_groups(preamble, pages_per_part=12) or [("Part 1", preamble)])
        else:
            pre_topics = extract_topics(preamble, limit=1)
            parts.append((pre_topics[0][:36] if pre_topics else "Part 1", preamble))
        preamble = ""
    for i, (line_idx, label) in enumerate(starts):
        end_idx = starts[i + 1][0] if i + 1 < len(starts) else len(lines)
        body = "\n".join(lines[line_idx:end_idx]).strip()
        if i == 0 and preamble:
            body = f"{preamble}\n\n{body}"
        if len(body) >= min_part_chars:
            parts.append((label, body))
        elif parts:
            prev_label, prev_body = parts[-1]
            parts[-1] = (prev_label, prev_body + "\n\n" + body)

    # Cap total split count without losing content by merging tail parts if needed.
    while len(parts) > MAX_SPLIT_PARTS:
        last_label, last_body = parts.pop()
        prev_label, prev_body = parts[-1]
        parts[-1] = (prev_label, prev_body + "\n\n" + last_body)

    return parts if len(parts) >= 2 else []


def _split_by_page_groups(text: str, *, pages_per_part: int = 12) -> list[tuple[str, str]]:
    """Group [Page N] or [Slide N] blocks into balanced multi-page chapter slices."""
    blocks = re.split(r"\n(?=\[(?:Page|Slide)\s+\d+\])", text.strip())
    if len(blocks) < pages_per_part + 2:
        return []
    kind_word = "Slide" if "[Slide " in blocks[0] else "p."
    # Adjust group size so we stay within MAX_SPLIT_PARTS.
    step = max(pages_per_part, (len(blocks) + MAX_SPLIT_PARTS - 1) // MAX_SPLIT_PARTS)
    parts: list[tuple[str, str]] = []
    for start in range(0, len(blocks), step):
        chunk_blocks = blocks[start:start + step]
        joined = "\n\n".join(chunk_blocks).strip()
        first_num = re.search(r"\[(?:Page|Slide)\s+(\d+)\]", chunk_blocks[0])
        last_num = re.search(r"\[(?:Page|Slide)\s+(\d+)\]", chunk_blocks[-1])
        span = f"{kind_word}{first_num.group(1)}-{last_num.group(1)}" if (first_num and last_num) else f"Part {len(parts) + 1}"
        # Try pulling a descriptive subtitle from the slice's extracted topics.
        sub_topics = extract_topics(joined, limit=1)
        subtitle = f"{span} · {sub_topics[0][:28]}" if sub_topics else span
        parts.append((subtitle, joined))
    return parts if len(parts) >= 2 else []


def split_material_document(title: str, filename: str, content_text: str, page_count: int, kind: str) -> list[dict]:
    """Automatically split multi-homework packs or large multi-chapter docs into clean units."""
    clean_title = (title or Path(filename or "doc").stem).strip()

    # 1. Multi-homework / multi-exam packs (e.g., HW01-02.pdf -> Homework 1 + Homework 2).
    if kind in ("homework", "exam") or re.search(r"(?:hw|homework|exam|midterm)\s*\d+\s*[-_&]\s*\d+", (filename or "").lower()):
        hw_parts = _split_by_headings(
            content_text,
            r"^(?:#+\s*)?(?:Homework|HW|Assignment|Problem\s+Set|Lab|Midterm|Exam|Quiz|作业|实验|期中|期末)\s*#?\s*\d+(?:\b|[：:\s])",
            min_part_chars=180,
            skip_ranges=True,
        )
        if 2 <= len(hw_parts) <= MAX_SPLIT_PARTS:
            return [{
                "title": f"{clean_title} · {label}",
                "content_text": body,
                "page_count": _count_pages_in_slice(body),
                "split_label": label,
            } for label, body in hw_parts]

    # 2. Multi-chapter / multi-lecture long documents (textbooks, full typed notes, combined decks).
    if kind in ("textbook", "teacher_notes", "slides") and (page_count >= 10 or len(content_text) >= 12_000):
        chap_parts = _split_by_headings(
            content_text,
            r"^(?:#+\s*)?(?:Chapter\s+\d+|Lecture\s+\d+|Week\s+\d+|Unit\s+\d+|Part\s+\d+|第[一二三四五六七八九十\d]+[章节讲周])",
            min_part_chars=600,
        )
        if 2 <= len(chap_parts) <= MAX_SPLIT_PARTS:
            return [{
                "title": f"{clean_title} · {label}",
                "content_text": body,
                "page_count": _count_pages_in_slice(body),
                "split_label": label,
            } for label, body in chap_parts]

        # Fallback: split large 14+ page PDFs or 20+ slide PPTs into balanced page/slide parts.
        page_step = 18 if kind == "slides" else 12
        page_parts = _split_by_page_groups(content_text, pages_per_part=page_step)
        if 2 <= len(page_parts) <= MAX_SPLIT_PARTS:
            return [{
                "title": f"{clean_title} ({label})",
                "content_text": body,
                "page_count": _count_pages_in_slice(body),
                "split_label": label,
            } for label, body in page_parts]

    # 3. Single cohesive document — keep intact.
    return [{
        "title": clean_title,
        "content_text": content_text,
        "page_count": page_count,
        "split_label": None,
    }]


def expand_zip_archive(filename: str, raw_bytes: bytes) -> list[tuple[str, bytes]]:
    """Safely unpack supported course files (.pdf, .pptx, .md, .txt) from a dropped .zip bundle."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        raise ValueError(f"Invalid .zip archive: {filename}") from None
    extracted: list[tuple[str, bytes]] = []
    total_size = 0
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            norm = info.filename.replace("\\", "/")
            if norm.startswith("__MACOSX/") or "/__MACOSX/" in norm or Path(norm).name.startswith("."):
                continue
            lower = norm.lower()
            if not lower.endswith((".pdf", ".pptx", ".docx", ".md", ".markdown", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".bmp")):
                continue
            if info.file_size > MAX_MATERIAL_BYTES:
                continue
            total_size += info.file_size
            if total_size > MAX_ZIP_UNCOMPRESSED or len(extracted) >= MAX_ZIP_FILES:
                break
            extracted.append((Path(norm).name, zf.read(info)))
    if not extracted:
        raise ValueError(f"No supported course files (.pdf/.pptx/.md/.txt) found inside {filename}.")
    return extracted


def ingest_batch_files(store, workspace_id: str, file_items: list[dict], *,
                       auto_classify: bool = True, auto_split: bool = True,
                       forced_kind: str | None = None) -> dict:
    """Ingest multiple dropped files (including .zip archives) with auto-splitting and auto-classification."""
    if not file_items:
        raise ValueError("Drop at least one file to import.")

    expanded_inputs: list[tuple[str, bytes, str]] = []
    skipped: list[dict] = []

    for item in file_items:
        fname = (item.get("filename") or "document.txt").strip()
        try:
            raw = item["raw_bytes"] if isinstance(item.get("raw_bytes"), (bytes, bytearray)) else decode_base64_file(item["content_base64"])
        except Exception as exc:
            skipped.append({"filename": fname, "reason": str(exc)})
            continue
        if fname.lower().endswith(".zip"):
            try:
                inner_files = expand_zip_archive(fname, raw)
                for inner_name, inner_bytes in inner_files:
                    expanded_inputs.append((inner_name, inner_bytes, fname))
            except ValueError as exc:
                skipped.append({"filename": fname, "reason": str(exc)})
        else:
            expanded_inputs.append((fname, bytes(raw), fname))

    imported: list[dict] = []
    by_kind: Counter[str] = Counter()

    for fname, raw, origin in expanded_inputs:
        pdf_chapters: list[dict] = []
        lower_f = fname.lower()
        is_pdf = lower_f.endswith(".pdf")
        is_image = lower_f.endswith(SUPPORTED_IMAGE_EXTS)
        try:
            if is_pdf:
                pdf_info = _extract_pdf_rich(raw)
                content_text, page_count, pdf_chapters = pdf_info["text"], pdf_info["page_count"], pdf_info["chapters"]
            else:
                content_text, page_count = extract_material_text(fname, raw)
        except ValueError as exc:
            skipped.append({"filename": fname, "reason": str(exc)})
            continue

        # Cache original PDF or photo on disk alongside SQLite so large textbooks/notes/photos never need re-uploading!
        cached_pdf_path = store.save_pdf_blob(workspace_id, fname, raw) if (is_pdf or is_image) else None

        # Shorten messy z-lib filenames neatly for display
        raw_stem = Path(fname).stem.replace("_", " ").strip() or fname
        base_title = re.sub(r"\s*\(z-library[^)]*\)", "", raw_stem, flags=re.IGNORECASE).strip()
        base_title = re.sub(r"\s*\[含自制书签\]", "", base_title).strip() or raw_stem

        if auto_classify or not forced_kind:
            doc_kind, doc_reason = classify_material(fname, content_text, page_count)
        else:
            doc_kind, doc_reason = forced_kind, "手动指定分类"

        # Priority 1: Real PDF Bookmarks Chapter Split (e.g., 322p ECNU Mathematical Analysis Vol. 1 -> 11 real chapters!)
        if auto_split and is_pdf and len(pdf_chapters) >= 2:
            # Cap at MAX_SPLIT_PARTS cleanly by grouping tail chapters if a book has >24 chapters
            units = []
            for ch in pdf_chapters[:MAX_SPLIT_PARTS]:
                sub_lines = [f"- {sub['title']} (p.{sub['page']})" for sub in ch["subsections"]]
                # Pull matching text slices if the PDF also has clean embedded text
                ch_text_lines = [f"# {base_title} · {ch['title']} (p.{ch['page_start']}-{ch['page_end']})"]
                if sub_lines:
                    ch_text_lines.append("## 章节目录（PDF 书签）\n" + "\n".join(sub_lines))
                units.append({
                    "title": f"{base_title[:34]} · {ch['title']}",
                    "content_text": "\n\n".join(ch_text_lines),
                    "page_count": ch["page_count"],
                    "page_start": ch["page_start"],
                    "page_end": ch["page_end"],
                    "split_label": f"{ch['title']} (p.{ch['page_start']}-{ch['page_end']})",
                })
            doc_reason = f"按 PDF 真实书签拆分为 {len(units)} 章 + {doc_reason}"
        elif auto_split:
            units = split_material_document(base_title, fname, content_text, page_count, doc_kind)
        else:
            units = [{
                "title": base_title, "content_text": content_text,
                "page_count": page_count, "page_start": 1, "page_end": page_count, "split_label": None,
            }]
        was_split = len(units) > 1

        for unit in units:
            if auto_classify and was_split and not pdf_chapters:
                part_kind, part_reason = classify_material(f"{fname} {unit['title']}", unit["content_text"], unit["page_count"])
                if part_kind in ("homework", "exam") or doc_kind == "teacher_notes":
                    unit_kind, unit_reason = part_kind, part_reason
                else:
                    unit_kind, unit_reason = doc_kind, doc_reason
            else:
                unit_kind, unit_reason = doc_kind, doc_reason

            topics = extract_topics(unit["content_text"], title=unit["title"])
            p_start = unit.get("page_start")
            p_end = unit.get("page_end")
            if p_start is None and is_pdf:
                nums = [int(x) for x in re.findall(r"\[Page\s+(\d+)\]", unit["content_text"])]
                p_start = min(nums) if nums else 1
                p_end = max(nums) if nums else page_count
            saved = store.add_material(
                workspace_id, kind=unit_kind, title=unit["title"], filename=fname,
                content_text=unit["content_text"], topics=topics, page_count=unit["page_count"],
                source_pdf_path=cached_pdf_path, page_start=p_start, page_end=p_end,
            )
            by_kind[unit_kind] += 1
            imported.append({
                "material_id": saved["material_id"],
                "title": saved["title"],
                "filename": fname,
                "origin": origin,
                "kind": unit_kind,
                "kind_label_zh": MATERIAL_KIND_LABELS[unit_kind][1],
                "kind_label_en": MATERIAL_KIND_LABELS[unit_kind][0],
                "reason": unit_reason,
                "page_count": saved["page_count"],
                "char_count": saved["char_count"],
                "was_split": was_split,
                "split_label": unit.get("split_label"),
                "topics": saved["topics"][:4],
            })

    return {
        "source_file_count": len(file_items),
        "expanded_file_count": len(expanded_inputs),
        "created_count": len(imported),
        "skipped_count": len(skipped),
        "by_kind": dict(by_kind),
        "imported": imported,
        "skipped": skipped,
    }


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
    kind_boost = {
        "slides": 0.35, "teacher_notes": 0.35, "homework": 0.32,
        "exam": 0.32, "textbook": 0.25, "syllabus": 0.15,
    }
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
        "excerpt": chunk["excerpt"][:680],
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
                   ui_language: str = "zh-CN", focus_record_id: str | None = None,
                   strict_grounded: bool = False, coach_style: str = "socratic") -> dict:
    """Run one context-aware Socratic / Strict-Examiner tutoring turn backed by uploaded materials & mistake memory."""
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

    from . import study_advanced
    profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)
    prof_block = study_advanced.format_profile_for_prompt(profile)
    if prof_block:
        context_sections.append(prof_block)

    # Inject active Pre-Class Preview blind spots & circled classroom doubts so post-class tutor targets them FIRST!
    previews = store.list_course_previews(workspace_id) if hasattr(store, "list_course_previews") else []
    gap_lines: list[str] = []
    for pv in previews[:3]:
        for g in (pv.get("preview_gaps") or [])[:4]:
            loc = f" (纸书p.{g['book_page']}/PDF p.{g['pdf_page']})" if g.get("book_page") else ""
            gap_lines.append(f"- [预习盲区{loc}] {g['topic']} | 卡点步骤：{g['step']} | 要点：{g.get('explanation', '')[:120]}")
        for cq in (pv.get("classroom_questions") or [])[:3]:
            gap_lines.append(f"- [学生课前圈出的听课疑问 · {pv['topic'][:24]}] {cq}")
    if gap_lines:
        context_sections.append("=== Student's Pre-Class Preview Blind Spots & Circled Doubts (PRIORITY FOLLOW-UP!) ===\n" + "\n".join(gap_lines[:8]))

    prefer_zh = _has_cjk(text) or ui_language == "zh-CN"
    lang_directive = "Reply primarily in natural, clear Simplified Chinese (keeping standard English technical terms in parentheses when helpful). Always wrap math expressions in $...$ or $$...$$." if prefer_zh else "Reply in clear, concise English. Always wrap math expressions in $...$ or $$...$$."

    strict_directive = (
        "\n5. STRICT GROUNDING (ANTI-HALLUCINATION MODE ON): Base EVERY definition, theorem, formula, and claim STRICTLY on the uploaded course materials above, citing [Title · Location] inline. "
        "If the uploaded materials do NOT cover part of the question, you MUST explicitly label that part with 「⚠️ 上传资料未直接提及，以下为通用知识补充（请对照课本核实）」 before speaking. NEVER invent textbook page numbers, theorem numbers, or nonexistent citations."
        if strict_grounded else ""
    )
    if coach_style == "examiner":
        pedagogy_directive = (
            "3. STRICT EXAMINER & RUBRIC DRILL MODE (NO FLUFF): Act as a sharp university exam grader. "
            "Cut all filler and boilerplate praise. If the student wrote an answer/attempt, score it explicitly by **踩分点** (✅ 得分关键词 / ❌ 漏答扣分点 such as missing theorem hypotheses, quantifiers, or boundary checks). "
            "List the exact required scoring keywords in 2-4 crisp bullets, and finish with 1 pointed exam follow-up question for active recall."
        )
    else:
        pedagogy_directive = (
            "3. TRUE SOCRATIC PEDAGOGY: Never dump a full final solution to a graded homework/exam problem outright. Instead, explain the core intuition/concept clearly in 2-4 crisp sentences or short bullets, show how to set up the reasoning, and ALWAYS finish with 1 concrete, targeted Socratic guiding question that nudges the student to take the next step themselves."
        )

    system_prompt = (
        "You are a brilliant, rigorous private course tutor inside the student's personal course study notebook.\n"
        f"{lang_directive}\n"
        "Core coaching principles:\n"
        "1. GROUNDED IN UPLOADED MATERIALS: Directly reference the student's uploaded syllabus, textbook, teacher notes, or PPT slides (citing document title & slide/page number when relevant).\n"
        "2. MISTAKE-AWARE MEMORY: Actively connect the current question to any relevant past homework or exam mistakes recorded in the student's profile. Call out recurring pitfalls gently and specifically.\n"
        f"{pedagogy_directive}\n"
        "4. PRACTICAL & ZERO BUREAUCRACY: Never lecture the student about abstract compliance frameworks, policy lattices, or abstention rules. Focus 100% on helping them deeply understand the material, hit exam rubric points, and stop repeating past mistakes."
        f"{strict_directive}\n\n"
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
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            llm_reply = client.chat(llm_messages, max_tokens=1600)
            if llm_reply.content and llm_reply.content.strip():
                body_txt = llm_reply.content.strip()
                reasoning_txt = (getattr(llm_reply, "reasoning", "") or "").strip()
                if reasoning_txt and "<think>" not in body_txt:
                    reply_text = f"<think>\n{reasoning_txt}\n</think>\n\n{body_txt}"
                else:
                    reply_text = body_txt
                mode = "live"
                model_name = llm_reply.model or client.model or "live-llm"
        except ProviderError as err:
            fallback_reason = str(err)
        except Exception:
            fallback_reason = "Provider temporarily unavailable; switched to local study tutor."

    if not reply_text:
        reply_text = _offline_socratic_reply(text, course["title"], chunks, recalled, ui_language)
        if strict_grounded and not chunks:
            prefix = "⚠️ **严守资料模式提醒**：当前上传的课程资料里没有直接检索到该词条原文，建议先上传对应章节或对扫描教材按页提取 OCR。\n\n" if prefer_zh else "⚠️ **Strict Grounding Notice**: No direct passage matched in your uploaded materials yet.\n\n"
            reply_text = prefix + reply_text
        if coach_style == "examiner" and prefer_zh:
            reply_text = "🎯 **严厉考官抽考模式（踩分点核查）**\n" + reply_text

    latency_ms = round(1000 * (monotonic() - started))
    takeaway = _extract_takeaway(reply_text, text)

    user_row = store.append_study_qa(workspace_id, "user", text, mode=mode, model=model_name)
    assistant_row = store.append_study_qa(
        workspace_id, "assistant", reply_text,
        mode=mode, model=model_name,
        cited_sources=cited_refs, recalled_mistakes=mistake_refs,
        key_takeaway=takeaway, latency_ms=latency_ms,
    )
    study_advanced.sync_personal_profile(store, workspace_id)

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
        from . import study_advanced
        profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)
        prof_block = study_advanced.format_profile_for_prompt(profile)
        user_payload = (
            f"Course: {course['title']}\nFocus: {focus or 'Full Course Synthesis'}\n\n"
            + (f"{prof_block}\n\n" if prof_block else "")
            + f"=== UPLOADED MATERIALS ({len(materials)}) ===\n" + ("\n\n".join(mat_summary_blocks) or "(None)") + "\n\n"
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


def seed_cn_sample_course(store, *, preset_id: str = "math_analysis", ui_language: str = "zh-CN") -> dict:
    """Create a realistic Chinese university sample course for the CN Domestic Edition."""
    from . import editions

    bundle = editions.cn_sample_course_bundle(preset_id)
    first_text = bundle["materials"][0]["content_text"] if bundle["materials"] else bundle["title"]
    course = store.create_workspace(
        title=bundle["title"],
        course_id=bundle.get("course_id"),
        discipline="math_ds",
        assessment_id="course",
        assessment_type="homework",
        syllabus_text=first_text[:800],
        source_confirmed=True,
        language_mode="bilingual_bridge",
        ui_language=ui_language,
    )
    wid = course["workspace_id"]
    for mat in bundle.get("materials", []):
        store.add_material(
            wid, kind=mat["kind"], title=mat["title"], filename=mat["filename"],
            content_text=mat["content_text"],
            topics=extract_topics(mat["content_text"], title=mat["title"]),
            page_count=mat.get("page_count", 1),
        )
    for rec in bundle.get("records", []):
        store.add_assessment_record(
            wid, kind=rec["kind"], title=rec["title"], problem_ref=rec.get("problem_ref"),
            score_text=rec.get("score_text"), topic=rec["topic"],
            mistake_summary=rec["mistake_summary"], root_cause=rec.get("root_cause"),
            correction_note=rec.get("correction_note"), status=rec.get("status", "open"),
        )
    return course
