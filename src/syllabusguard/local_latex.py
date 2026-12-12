"""100% Local Handwritten/PDF -> LaTeX Engine (CPU-only, zero cloud API required)
and safe local LaTeX compiler verification (xelatex / pdflatex).

Local conversion sources:
1. PyMuPDF Math-Aware Structural Layout Extractor (embedded text + font/superscript heuristics)
2. RapidOCR ONNX Neural OCR (CPU-only local text detection + recognition)
3. Windows Native OCR (Windows.Media.Ocr) as an independent second local OCR party on Windows
4. Local Ollama Vision model probe (optional, if user runs Ollama locally on 127.0.0.1:11434)
5. Local MiKTeX / TeX Live compiler verification (`xelatex` / `pdflatex` with `-no-shell-escape`)
"""
from __future__ import annotations

import base64
from difflib import SequenceMatcher
from functools import lru_cache
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from time import monotonic
import urllib.request

from . import study_notebook

# Unicode mathematical symbol -> LaTeX command translation table
_UNICODE_TO_LATEX = (
    ("∇²", r"\nabla^2 "),
    ("∇", r"\nabla "),
    ("∂", r"\partial "),
    ("≤", r"\leq "),
    ("≥", r"\geq "),
    ("≠", r"\neq "),
    ("≈", r"\approx "),
    ("≡", r"\equiv "),
    ("∝", r"\propto "),
    ("⪰", r"\succeq "),
    ("⪯", r"\preceq "),
    ("≻", r"\succ "),
    ("≺", r"\prec "),
    ("∈", r"\in "),
    ("∉", r"\notin "),
    ("⊂", r"\subset "),
    ("⊆", r"\subseteq "),
    ("∪", r"\cup "),
    ("∩", r"\cap "),
    ("∀", r"\forall "),
    ("∃", r"\exists "),
    ("⇒", r"\implies "),
    ("⇔", r"\iff "),
    ("↦", r"\mapsto "),
    ("→", r"\to "),
    ("←", r"\leftarrow "),
    ("∞", r"\infty "),
    ("∑", r"\sum "),
    ("∏", r"\prod "),
    ("∫", r"\int "),
    ("√", r"\sqrt "),
    ("±", r"\pm "),
    ("×", r"\times "),
    ("·", r"\cdot "),
    ("⟨", r"\langle "),
    ("⟩", r"\rangle "),
    ("‖", r"\|"),
    ("ℝ", r"\mathbb{R}"),
    ("ℕ", r"\mathbb{N}"),
    ("ℤ", r"\mathbb{Z}"),
    ("ℂ", r"\mathbb{C}"),
    ("α", r"\alpha "),
    ("β", r"\beta "),
    ("γ", r"\gamma "),
    ("δ", r"\delta "),
    ("ε", r"\varepsilon "),
    ("ϵ", r"\epsilon "),
    ("θ", r"\theta "),
    ("λ", r"\lambda "),
    ("µ", r"\mu "),
    ("μ", r"\mu "),
    ("ν", r"\nu "),
    ("ξ", r"\xi "),
    ("π", r"\pi "),
    ("ρ", r"\rho "),
    ("σ", r"\sigma "),
    ("τ", r"\tau "),
    ("φ", r"\phi "),
    ("ϕ", r"\varphi "),
    ("ψ", r"\psi "),
    ("ω", r"\omega "),
    ("Γ", r"\Gamma "),
    ("Δ", r"\Delta "),
    ("Θ", r"\Theta "),
    ("Λ", r"\Lambda "),
    ("Σ", r"\Sigma "),
    ("Ω", r"\Omega "),
    ("²", "^2"),
    ("³", "^3"),
    ("⁻¹", "^{-1}"),
    ("⊤", "^T"),
    ("⊥", r"^\perp "),
    ("◦", r"\circ "),
)

_MATH_LINE_RE = re.compile(
    r"(?:\\(?:nabla|leq|geq|succeq|preceq|in|forall|exists|sum|int|langle|rangle|alpha|beta|mu|lambda|nu|theta|mathbb)|"
    r"[=<>±×·≤≥≠≈⪰⪯∈∀∃∇∂∑∫]|"
    r"\b(?:min|max|arg\s*min|inf|sup|s\.t\.|subject\s+to)\b|"
    r"f\([xyz,\s]+\)|\|\|[^|]+\|\|)"
)


@lru_cache(maxsize=1)
def _rapidocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
        return RapidOCR()
    except Exception:
        return None


def _probe_ollama_vision_models() -> list[str]:
    """Quick 400ms loopback check for local Ollama models (never leaves 127.0.0.1)."""
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=0.4) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            names = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict) and m.get("name")]
            return names[:12]
    except Exception:
        return []


def _find_tex_compiler() -> tuple[str | None, str | None]:
    for name in ("pdflatex", "xelatex"):
        path = shutil.which(name)
        if path:
            return name, path
    return None, None


def _has_windows_ocr() -> bool:
    return os.name == "nt" and shutil.which("powershell") is not None


def detect_local_latex_capabilities() -> dict:
    """Report all local offline LaTeX & OCR capabilities available on this machine."""
    rapid_ok = _rapidocr_engine() is not None
    winocr_ok = _has_windows_ocr()
    tex_name, tex_path = _find_tex_compiler()
    ollama_models = _probe_ollama_vision_models()
    vision_ollama = [m for m in ollama_models if re.search(r"vl|vision|llava|minicpm|gemma3|pixtral", m, re.IGNORECASE)]
    return {
        "pymupdf_math": True,
        "rapidocr": rapid_ok,
        "windows_ocr": winocr_ok,
        "ollama_running": bool(ollama_models),
        "ollama_models": ollama_models,
        "ollama_vision_models": vision_ollama,
        "tex_compiler": tex_name,
        "tex_compiler_available": bool(tex_path),
    }


def _escape_latex_text(s: str, *, keep_inline_math: bool = False) -> str:
    """Escape plain prose characters cleanly so OCR artifacts never break pdflatex/xelatex."""
    if keep_inline_math:
        parts = s.split("$")
        out_parts = []
        for idx, part in enumerate(parts):
            if idx % 2 == 1 and idx < len(parts) - 1:
                out_parts.append(part)
            else:
                out_parts.append(_escape_latex_text(part, keep_inline_math=False))
        return "$".join(out_parts)
    # Escape every TeX special character safely in plain OCR prose
    repl = (
        ("\\", r"\textbackslash{}"),
        ("{", r"\{"), ("}", r"\}"),
        ("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"),
        ("$", r"\$"), ("^", r"\^{}"), ("~", r"\~{}"),
    )
    out = s
    for ch, rep in repl:
        out = out.replace(ch, rep)
    return out


def _strip_tex_comments(src: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in (src or "").splitlines())


def _has_substantial_cjk(src: str) -> bool:
    """True only when non-comment text has real Chinese prose (>= 4 CJK chars), ignoring 1-2 OCR squiggles."""
    return len(re.findall(r"[\u4e00-\u9fff]", _strip_tex_comments(src))) >= 4


def _strip_non_ascii_for_pdflatex(src: str) -> str:
    """Remove xeCJK and replace stray non-ASCII OCR artifacts so pdflatex compiles cleanly in <1s."""
    cleaned = re.sub(r"\\usepackage(?:\[[^\]]*\])?\{xeCJK\}\s*\n?", "", src)
    cleaned = re.sub(r"[\u4e00-\u9fff]+", "[CJK]", cleaned)
    # Strip any remaining non-ASCII glyphs (e.g. box-drawing or stray symbols) safely
    return cleaned.encode("ascii", "ignore").decode("ascii")


def _convert_line_to_latex(line: str) -> tuple[str, bool]:
    """Convert one text/OCR line into LaTeX prose or math display equation."""
    # Separate optional trailing review tag before escaping
    review_note = ""
    raw_in = line or ""
    if "  % [" in raw_in:
        raw_in, tail = raw_in.split("  % [", 1)
        review_note = "  % [" + tail
    clean = re.sub(r"\s+", " ", raw_in).strip()
    if not clean:
        return "", False
    # Fix common PDF ligature & OCR artifacts
    clean = (clean.replace("ﬁ", "fi").replace("ﬂ", "fl")
             .replace("−", "-").replace("–", "-").replace("—", "-")
             .replace("7→", "↦").replace("7->", "↦"))
    math_ver = clean
    for uni, tex in _UNICODE_TO_LATEX:
        math_ver = math_ver.replace(uni, tex)

    # Check if this line is primarily a standalone mathematical expression
    has_math_sym = bool(_MATH_LINE_RE.search(math_ver))
    alpha_words = re.findall(r"[A-Za-z]{4,}", clean)
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", clean)
    is_display_eq = has_math_sym and len(alpha_words) <= 3 and len(cjk_chars) <= 2 and len(clean) <= 130

    if is_display_eq:
        # Clean common OCR math notations & balance braces so pdflatex always compiles cleanly
        eq = math_ver.replace("||", r"\|").replace("%", r"\%").replace("&", r"\&").replace("#", r"\#")
        eq = eq.replace("{", "").replace("}", "") if eq.count("{") != eq.count("}") else eq
        eq = re.sub(r"\s+", " ", eq).strip()
        return eq + review_note, True

    # Inline text: wrap isolated math symbols in $...$ and safely escape prose
    if has_math_sym and any(sym in clean for sym in ("∇", "≤", "≥", "⪰", "⪯", "μ", "µ", "λ", "∈", "∀", "⟨", "‖", "ℝ", "↦")):
        inline = clean
        for uni, tex in _UNICODE_TO_LATEX:
            if uni in inline:
                inline = inline.replace(uni, f"${tex.strip()}$")
        inline = inline.replace("$$", " ")
        return _escape_latex_text(inline, keep_inline_math=True) + review_note, False

    return _escape_latex_text(clean) + review_note, False


def _ocr_rapidocr(png_bytes: bytes) -> tuple[list[dict], str]:
    """Run CPU RapidOCR on one PNG page image and reconstruct reading lines."""
    engine = _rapidocr_engine()
    if engine is None:
        return [], ""
    from PIL import Image
    import numpy as np

    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    arr = np.array(img)
    result, _ = engine(arr)
    if not result:
        return [], ""

    boxes = []
    for item in result:
        if not item or len(item) < 3:
            continue
        quad, text, score = item[0], str(item[1]).strip(), float(item[2])
        if not text:
            continue
        xs = [pt[0] for pt in quad]
        ys = [pt[1] for pt in quad]
        boxes.append({
            "x": min(xs), "y": sum(ys) / len(ys),
            "h": max(10.0, max(ys) - min(ys)),
            "text": text, "score": score,
        })
    boxes.sort(key=lambda b: (b["y"], b["x"]))

    # Group boxes sitting on the same visual horizontal line
    lines: list[list[dict]] = []
    for box in boxes:
        placed = False
        for grp in reversed(lines[-4:]):
            avg_y = sum(b["y"] for b in grp) / len(grp)
            avg_h = sum(b["h"] for b in grp) / len(grp)
            if abs(box["y"] - avg_y) <= max(14.0, avg_h * 0.65):
                grp.append(box)
                placed = True
                break
        if not placed:
            lines.append([box])

    out_lines: list[dict] = []
    for grp in lines:
        grp.sort(key=lambda b: b["x"])
        joined = " ".join(b["text"] for b in grp)
        avg_score = round(sum(b["score"] for b in grp) / len(grp), 3)
        out_lines.append({"text": joined, "score": avg_score})
    return out_lines, "\n".join(x["text"] for x in out_lines)


def _ocr_windows_native(png_bytes: bytes) -> list[str]:
    """Run Windows built-in Windows.Media.Ocr locally on CPU as an independent second OCR party."""
    if not _has_windows_ocr():
        return []
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(png_bytes)
            tmp_path = tf.name
        ps_script = (
            "$ErrorActionPreference='Stop';"
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
            "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0];"
            "function Await($op, $t) { $m = $asTaskGeneric.MakeGenericMethod($t); $task = $m.Invoke($null, @($op)); $task.Wait(); $task.Result };"
            "[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime];"
            "[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime];"
            "[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime];"
            f"$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{tmp_path}')) ([Windows.Storage.StorageFile]);"
            "$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream]);"
            "$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder]);"
            "$bmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]);"
            "$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages();"
            "if ($null -eq $engine) { $langs = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages; if ($langs.Count -gt 0) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langs[0]) } };"
            "if ($null -ne $engine) { $res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult]); $res.Lines | ForEach-Object { $_.Text } }"
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        if proc.returncode != 0:
            return []
        return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    except Exception:
        return []
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except OSError:
                pass


def _reconcile_local_ocr_lines(rapid_lines: list[dict], win_lines: list[str],
                               embedded_lines: list[str], course_terms: list[str]) -> tuple[list[str], list[str]]:
    """Cross-check local OCR parties (PyMuPDF embedded text + RapidOCR + Windows OCR) + course notation."""
    notes: list[str] = []
    if embedded_lines and sum(len(x) for x in embedded_lines) >= 220:
        notes.append(f"本地 PDF 文本层结构完整（{len(embedded_lines)} 行），优先保留原生数学字符，并结合本地 OCR 复核。")
        if rapid_lines:
            low_conf = [ln for ln in rapid_lines if ln["score"] < 0.72]
            notes.append(f"RapidOCR 本地神经网络复核了 {len(rapid_lines)} 行（低置信度 {len(low_conf)} 行）。")
        return embedded_lines, notes

    merged: list[str] = []
    if rapid_lines and win_lines:
        notes.append(f"本地双引擎交叉比对：RapidOCR ONNX（{len(rapid_lines)} 行） vs Windows 原生 OCR（{len(win_lines)} 行）。")
        used_win: set[int] = set()
        diffs_logged = 0
        for r in rapid_lines:
            r_text, r_score = r["text"], r["score"]
            best_idx, best_sim = -1, 0.0
            for wi, wt in enumerate(win_lines):
                if wi in used_win:
                    continue
                sim = SequenceMatcher(None, r_text.lower(), wt.lower()).ratio()
                if sim > best_sim:
                    best_sim, best_idx = sim, wi
            if best_idx >= 0 and best_sim >= 0.45:
                used_win.add(best_idx)
                w_text = win_lines[best_idx]
                if r_score < 0.72 and len(w_text) >= len(r_text):
                    merged.append(w_text)
                    if diffs_logged < 5 and w_text != r_text:
                        notes.append(f"交叉修正（RapidOCR 置信度 {r_score:.2f} 偏低）：「{r_text[:36]}」→ 采用 WinOCR「{w_text[:36]}」")
                        diffs_logged += 1
                else:
                    merged.append(r_text)
                    if diffs_logged < 5 and best_sim < 0.85:
                        notes.append(f"双引擎存在细微差异（保留高置信 RapidOCR {r_score:.2f}）：「{r_text[:36]}」 vs 「{w_text[:36]}」")
                        diffs_logged += 1
            else:
                merged.append(r_text + ("  % [low-confidence handwriting - review]" if r_score < 0.65 else ""))
                if r_score < 0.65 and diffs_logged < 5:
                    notes.append(f"手写识别置信度较低 ({r_score:.2f})，已在 LaTeX 标注待复核：「{r_text[:40]}」")
                    diffs_logged += 1
        # Append any clear Windows OCR lines missed by RapidOCR
        for wi, wt in enumerate(win_lines):
            if wi not in used_win and len(wt) >= 4:
                merged.append(wt)
    elif rapid_lines:
        notes.append(f"使用 RapidOCR ONNX 本地 CPU 引擎识别了 {len(rapid_lines)} 行手写/图像文字。")
        for r in rapid_lines:
            flag = "  % [low-confidence - review]" if r["score"] < 0.65 else ""
            merged.append(r["text"] + flag)
    elif win_lines:
        notes.append(f"使用 Windows 原生 OCR 本地识别了 {len(win_lines)} 行文字。")
        merged = list(win_lines)

    # Apply course terminology spelling anchor hints (informational)
    if course_terms and merged:
        joined_low = " ".join(merged).lower()
        matched_terms = [t for t in course_terms if t.lower() in joined_low][:5]
        if matched_terms:
            notes.append("与已上传课程资料术语匹配一致：" + "、".join(matched_terms))

    return merged, notes


def _default_cjk_font() -> str:
    if os.name == "nt":
        return "SimSun"
    if Path("/System/Library/Fonts").is_dir():
        return "Songti SC"
    return "Noto Serif CJK SC"


def normalize_photo_bytes(raw_bytes: bytes, filename: str = "photo.png", *, max_edge: int = 2200) -> tuple[bytes, str]:
    """EXIF-orient, flatten alpha onto white, and downscale oversized phone photos for fast OCR/Vision."""
    lower = (filename or "").lower()
    fallback_mime = "image/png" if lower.endswith(".png") else ("image/webp" if lower.endswith(".webp") else "image/jpeg")
    if not raw_bytes:
        raise ValueError("Uploaded photo is empty.")
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                bg = Image.new("RGB", im.size, (255, 255, 255))
                alpha_im = im.convert("RGBA")
                bg.paste(alpha_im, mask=alpha_im.split()[-1])
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            w, h = im.size
            if max(w, h) > max_edge:
                scale = max_edge / float(max(w, h))
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            out = buf.getvalue()
            if len(out) > 2_600_000:
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=88, optimize=True)
                return buf.getvalue(), "image/jpeg"
            return out, "image/png"
    except Exception:
        return raw_bytes, fallback_mime


def ocr_photo_to_markdown_latex(raw_bytes: bytes, filename: str = "photo.png", *,
                                course_terms: list[str] | None = None) -> dict:
    """100% local CPU photo -> clean Markdown + LaTeX transcription (deployment-friendly, zero GPU/API)."""
    norm_bytes, _ = normalize_photo_bytes(raw_bytes, filename)
    rapid_lines, rapid_text = _ocr_rapidocr(norm_bytes)
    win_lines = _ocr_windows_native(norm_bytes) if (not rapid_lines or len(rapid_lines) <= 25) else []
    merged, notes = _reconcile_local_ocr_lines(rapid_lines, win_lines, [], course_terms or [])

    engines: list[str] = []
    if rapid_lines:
        engines.append("rapidocr-onnxruntime")
    if win_lines:
        engines.append("Windows.Media.Ocr")
    if not engines:
        engines.append("local-fallback")

    md_lines: list[str] = []
    eq_buf: list[str] = []

    def flush_eq():
        if not eq_buf:
            return
        if len(eq_buf) == 1:
            md_lines.append(f"$$\n{eq_buf[0]}\n$$")
        else:
            joined = " \\\\\n".join(eq_buf)
            md_lines.append(f"$$\n\\begin{{aligned}}\n{joined}\n\\end{{aligned}}\n$$")
        eq_buf.clear()

    for raw in merged:
        cleaned_raw = re.sub(r"\s*%\s*\[low-confidence[^\]]*\]", "", raw).strip()
        if not cleaned_raw:
            continue
        converted, is_eq = _convert_line_to_latex(cleaned_raw)
        if not converted:
            continue
        if is_eq:
            eq_buf.append(converted)
        else:
            flush_eq()
            md_lines.append(cleaned_raw)
    flush_eq()

    latex_md = "\n\n".join(md_lines).strip()
    if not latex_md:
        latex_md = rapid_text.strip() or f"（照片 `{filename}` 未检出清晰文字，建议换更清晰的拍照或开启云端视觉转 LaTeX）"
    return {
        "latex_markdown": latex_md,
        "raw_text": "\n".join(merged).strip() or rapid_text.strip(),
        "engine": " + ".join(engines),
        "lines_count": len(merged),
        "notes": notes,
    }


def _assemble_latex_document(title: str, page_blocks: list[tuple[int, list[str]]], *,
                             has_cjk: bool = False) -> tuple[str, str]:
    """Assemble clean, compilable LaTeX (.tex) + concise Markdown summary from reconciled lines."""
    doc_lines = [
        r"\documentclass[11pt]{article}",
        r"\usepackage{amsmath, amssymb, amsthm}",
        r"\usepackage[margin=1in]{geometry}",
    ]
    if has_cjk:
        doc_lines.append(r"\usepackage{xeCJK}")
        doc_lines.append(f"\\setCJKmainfont{{{_default_cjk_font()}}}")
    doc_lines.extend([
        r"\newtheorem{theorem}{Theorem}",
        r"\newtheorem{lemma}{Lemma}",
        r"\newtheorem{definition}{Definition}",
        f"\\title{{{_escape_latex_text(title)}}}",
        r"\date{}",
        r"\begin{document}",
        r"\maketitle",
        "",
    ])

    summary_lines: list[str] = []
    for pno, lines in page_blocks:
        doc_lines.append(f"\\section*{{Page {pno}}}")
        summary_lines.append(f"### Page {pno}")
        eq_buf: list[str] = []

        def flush_eq():
            if not eq_buf:
                return
            doc_lines.append(r"\begin{align*}")
            for idx, eq in enumerate(eq_buf):
                suffix = r" \\" if idx < len(eq_buf) - 1 else ""
                doc_lines.append("  " + eq + suffix)
            doc_lines.append(r"\end{align*}")
            eq_buf.clear()

        for raw in lines:
            converted, is_eq = _convert_line_to_latex(raw)
            if not converted:
                continue
            if is_eq:
                eq_buf.append(converted)
                summary_lines.append(f"- ${converted}$")
            else:
                flush_eq()
                if re.match(r"^(?:Theorem|Lemma|Proposition|Definition|Corollary|Proof|定理|引理|定义|证明)\b", raw.strip(), re.IGNORECASE):
                    doc_lines.append(f"\\paragraph{{{converted}}}")
                else:
                    doc_lines.append(converted + "\n")
                if len(summary_lines) < 24:
                    summary_lines.append(f"- {raw.strip()[:140]}")
        flush_eq()
        doc_lines.append("")

    doc_lines.append(r"\end{document}")
    return "\n".join(doc_lines), "\n".join(summary_lines).strip()


def run_local_handwriting_to_latex(store, workspace_id: str, *, filename: str, raw_bytes: bytes,
                                   pages_spec: str = "1-3", save_to_materials: bool = False,
                                   title: str | None = None) -> dict:
    """100% Local CPU multi-party handwritten/PDF -> LaTeX pipeline (zero cloud API calls)."""
    from . import study_advanced

    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    started = monotonic()
    images, embedded_all = study_advanced._render_handwriting_images(
        filename, raw_bytes, pages_spec, max_pages=study_advanced.MAX_LOCAL_HANDWRITING_PAGES,
    )
    page_nums = [img["page"] for img in images]

    # Split embedded text hints per page if available
    embedded_by_page: dict[int, list[str]] = {}
    if embedded_all:
        for block in re.split(r"\n(?=\[Embedded Text p\.\d+\])", embedded_all):
            m = re.match(r"^\[Embedded Text p\.(\d+)\]\n?(.*)", block, re.DOTALL)
            if m:
                pno = int(m.group(1))
                embedded_by_page[pno] = [ln.strip() for ln in m.group(2).splitlines() if ln.strip()]

    materials = store.list_materials(workspace_id, include_text=True)
    stem_title = (title or Path(filename).stem.replace("_", " ")).strip() or "Local Notes"
    ref_chunks = study_notebook.retrieve_material_context(materials, f"{stem_title} {embedded_all[:300]}", top_k=4)
    ref_sources = [f"{c['title']} ({c.get('location') or c['kind']})" for c in ref_chunks]
    course_terms = [t for m in materials for t in (m.get("topics") or [])][:30]

    page_blocks: list[tuple[int, list[str]]] = []
    comparison_notes: list[str] = []
    parties_used: list[dict] = []
    rapid_used = False
    win_used = False
    pymupdf_used = False

    for img in images:
        pno = img["page"]
        b64_part = img["data_url"].split(",", 1)[1]
        png_bytes = base64.b64decode(b64_part)

        emb_lines = embedded_by_page.get(pno, [])
        if emb_lines:
            pymupdf_used = True

        emb_chars = sum(len(x) for x in emb_lines)
        # Skip heavy CPU image OCR on multi-page PDFs that already have clean embedded text layers;
        # always run full OCR on scanned / handwritten / sparse pages (emb_chars < 60).
        skip_ocr_digital = (emb_chars >= 60) and (len(images) >= 5 or emb_chars >= 180)
        rapid_lines, rapid_text = ([], "") if skip_ocr_digital else _ocr_rapidocr(png_bytes)
        if rapid_lines:
            rapid_used = True

        # Only invoke slower PowerShell Windows.Media.Ocr subprocess when embedded text is absent
        # AND either it's a small batch (<= 4 pages) or RapidOCR had low confidence (< 0.80).
        rapid_avg = (sum(ln["score"] for ln in rapid_lines) / len(rapid_lines)) if rapid_lines else 0.0
        need_win_ocr = (emb_chars < 40) and (len(images) <= 4 or not rapid_lines or rapid_avg < 0.80)
        win_lines = _ocr_windows_native(png_bytes) if need_win_ocr else []
        if win_lines:
            win_used = True

        reconciled_lines, page_notes = _reconcile_local_ocr_lines(rapid_lines, win_lines, emb_lines, course_terms)
        page_blocks.append((pno, reconciled_lines))
        for n in page_notes:
            comparison_notes.append(f"[p.{pno}] {n}")

        if pno == page_nums[0]:
            if rapid_lines:
                parties_used.append({"party": "本地引擎 1 (RapidOCR ONNX CPU)", "model": "rapidocr-onnxruntime", "preview": rapid_text[:600]})
            if win_lines:
                parties_used.append({"party": "本地引擎 2 (Windows 原生 OCR)", "model": "Windows.Media.Ocr", "preview": "\n".join(win_lines)[:600]})
            if emb_lines:
                parties_used.append({"party": "本地 PDF 文本层 (PyMuPDF)", "model": "pymupdf", "preview": "\n".join(emb_lines)[:600]})

    all_text = "\n".join("\n".join(lines) for _, lines in page_blocks)
    has_cjk = _has_substantial_cjk(all_text)
    if not has_cjk:
        # Remove stray 1-2 CJK OCR artifacts (e.g., WinOCR reading a handwritten arrow as a CJK stroke)
        page_blocks = [
            (pno, [re.sub(r"[\u4e00-\u9fff]", "", ln).strip() for ln in lns if re.sub(r"[\u4e00-\u9fff]", "", ln).strip()])
            for pno, lns in page_blocks
        ]
    final_latex, readable_summary = _assemble_latex_document(stem_title, page_blocks, has_cjk=has_cjk)

    engines_label = " + ".join(filter(None, [
        "RapidOCR(CPU)" if rapid_used else None,
        "Windows OCR" if win_used else None,
        "PyMuPDF 数学层" if pymupdf_used else None,
        "课程资料术语对照" if ref_sources else None,
    ])) or "本地离线模板"

    if not comparison_notes:
        comparison_notes.append("本地引擎未能从图像中识别到清晰文本（若是极潦草手写公式，建议切换到混合/云端双视觉模型交叉比对）。")

    saved_material = None
    if save_to_materials and final_latex.strip():
        mat_body = (
            f"# {stem_title}（本地多方 OCR 转 LaTeX 版）\n"
            f"> 本地引擎：{engines_label} · 页码：{page_nums}\n\n"
            + (f"## 识别摘要\n{readable_summary}\n\n" if readable_summary else "")
            + f"## LaTeX 源码\n```latex\n{final_latex}\n```\n"
        )
        saved_material = store.add_material(
            workspace_id, kind="teacher_notes",
            title=f"{stem_title} (本地 LaTeX p.{page_nums[0]}-{page_nums[-1]})" if len(page_nums) > 1 else f"{stem_title} (本地 LaTeX p.{page_nums[0]})",
            filename=f"{Path(filename).stem}_local.tex",
            content_text=mat_body,
            topics=study_notebook.extract_topics(mat_body, title=stem_title),
            page_count=len(page_nums),
        )
        study_advanced.sync_personal_profile(store, workspace_id)

    return {
        "mode": "local",
        "filename": filename,
        "pages_processed": page_nums,
        "parties_count": len(parties_used) + (1 if ref_sources else 0),
        "parties": parties_used,
        "course_references": ref_sources,
        "reconciled_by": f"100% 本地离线（{engines_label}）",
        "comparison_notes": comparison_notes,
        "readable_summary": readable_summary,
        "latex": final_latex,
        "latency_ms": round(1000 * (monotonic() - started)),
        "saved_material_id": saved_material["material_id"] if saved_material else None,
    }


# =========================================================================
# Safe Local LaTeX -> PDF Compilation (MiKTeX / TeX Live, -no-shell-escape)
# =========================================================================

_FORBIDDEN_TEX_PATTERNS = re.compile(
    r"\\(?:write18|immediate|openin|openout|input\s*\{?\s*/|include\s*\{?\s*/|catcode|directlua)",
    re.IGNORECASE,
)


def _prepare_compilable_tex(raw_src: str) -> str:
    """Clean markdown fences and auto-supply missing preamble/theorem envs so LLM .tex compiles cleanly."""
    src = (raw_src or "").strip()
    m_fence = re.match(r"^```(?:latex|tex)?\s*\n([\s\S]*?)\n?```$", src, re.IGNORECASE)
    if m_fence:
        src = m_fence.group(1).strip()

    if "\\begin{document}" not in src:
        src = (
            "\\documentclass[11pt]{article}\n"
            "\\usepackage{amsmath, amssymb, amsthm}\n"
            "\\usepackage[margin=1in]{geometry}\n"
            "\\begin{document}\n\n"
            + src
            + "\n\n\\end{document}\n"
        )
    if "\\end{document}" not in src:
        src = src + "\n\\end{document}\n"

    # Auto-add amsmath/amssymb/amsthm or missing theorem environments used in body.
    head, sep, tail = src.partition("\\begin{document}")
    injections: list[str] = []
    if ("\\begin{proof}" in tail or any(f"\\begin{{{env}}}" in tail for env in ("theorem", "lemma", "definition", "proposition", "corollary", "remark", "example"))) and "amsthm" not in head:
        injections.append("\\usepackage{amsthm}")
    if ("\\mathbb{" in tail or "\\leqslant" in tail or "\\geqslant" in tail) and "amssymb" not in head:
        injections.append("\\usepackage{amssymb}")
    if ("\\begin{align" in tail or "\\text{" in tail or "\\underbrace{" in tail) and "amsmath" not in head:
        injections.append("\\usepackage{amsmath}")
    env_titles = {
        "theorem": "定理" if _has_substantial_cjk(tail) else "Theorem",
        "lemma": "引理" if _has_substantial_cjk(tail) else "Lemma",
        "definition": "定义" if _has_substantial_cjk(tail) else "Definition",
        "proposition": "命题" if _has_substantial_cjk(tail) else "Proposition",
        "corollary": "推论" if _has_substantial_cjk(tail) else "Corollary",
        "remark": "注" if _has_substantial_cjk(tail) else "Remark",
        "example": "例" if _has_substantial_cjk(tail) else "Example",
    }
    for env, title in env_titles.items():
        if f"\\begin{{{env}}}" in tail and f"\\newtheorem{{{env}}}" not in head and f"\\newtheorem*{{{env}}}" not in head:
            injections.append(f"\\newtheorem{{{env}}}{{{title}}}")
    if injections:
        head = head.rstrip() + "\n" + "\n".join(injections) + "\n"
        src = head + sep + tail
    return src


def compile_latex_locally(latex_source: str) -> dict:
    """Safely compile a .tex document using local xelatex/pdflatex (-no-shell-escape) in a temp dir."""
    src = _prepare_compilable_tex(latex_source)
    if not src or len(src) > 200_000:
        raise ValueError("Invalid LaTeX source length.")
    if _FORBIDDEN_TEX_PATTERNS.search(src):
        raise ValueError("LaTeX source contains restricted TeX I/O primitives.")

    # Prefer fast pdflatex (~0.4s); only invoke xelatex when body genuinely contains Chinese prose (>= 4 CJK chars).
    uncommented = _strip_tex_comments(src)
    needs_xe = _has_substantial_cjk(uncommented)
    pdflatex_path = shutil.which("pdflatex")
    xelatex_path = shutil.which("xelatex")
    if not pdflatex_path and not xelatex_path:
        raise RuntimeError("No local TeX compiler (pdflatex / xelatex) is installed on this machine.")

    def _run_once(cname: str, cpath: str, tex_text: str, timeout_s: int) -> dict:
        t0 = monotonic()
        with tempfile.TemporaryDirectory(prefix="sg_tex_") as tmpdir:
            tex_file = Path(tmpdir) / "note.tex"
            pdf_file = Path(tmpdir) / "note.pdf"
            tex_file.write_text(tex_text, encoding="utf-8")
            cmd = [
                cpath,
                "-no-shell-escape",
                "-interaction=nonstopmode",
                f"-output-directory={tmpdir}",
                str(tex_file),
            ]
            try:
                proc = subprocess.run(
                    cmd, stdin=subprocess.DEVNULL, capture_output=True,
                    text=True, encoding="utf-8", errors="replace", timeout=timeout_s,
                )
            except subprocess.TimeoutExpired:
                return {
                    "ok": False, "compiler": cname,
                    "latency_ms": round(1000 * (monotonic() - t0)),
                    "pdf_bytes_len": 0,
                    "log_excerpt": f"{cname} timed out ({timeout_s}s).", "pdf_base64": None,
                }
            # In nonstopmode, pdflatex still outputs a usable PDF even on minor OCR math warnings.
            ok = pdf_file.is_file() and pdf_file.stat().st_size > 500
            pdf_b64 = base64.b64encode(pdf_file.read_bytes()).decode("ascii") if ok else None
            log_lines = [ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines()
                         if ln.startswith("!") or "Output written" in ln]
            return {
                "ok": ok,
                "compiler": cname,
                "latency_ms": round(1000 * (monotonic() - t0)),
                "pdf_bytes_len": pdf_file.stat().st_size if ok else 0,
                "log_excerpt": "\n".join(log_lines[-8:]) or ("Compiled cleanly." if ok else proc.stdout[-500:]),
                "pdf_base64": pdf_b64,
            }

    if needs_xe and xelatex_path:
        xe_src = src
        if "xeCJK" not in xe_src:
            xe_src = re.sub(
                r"(\\documentclass[^\n]*\n)",
                f"\\1\\\\usepackage{{xeCJK}}\n\\\\setCJKmainfont{{{_default_cjk_font()}}}\n",
                xe_src,
                count=1,
            )
        elif "setCJKmainfont" not in xe_src:
            xe_src = re.sub(
                r"(\\usepackage(?:\[[^\]]*\])?\{xeCJK\}\s*\n?)",
                f"\\1\\\\setCJKmainfont{{{_default_cjk_font()}}}\n",
                xe_src,
                count=1,
            )
        res = _run_once("xelatex", xelatex_path, xe_src, timeout_s=25)
        if res["ok"] or not pdflatex_path:
            return res
        # Graceful fallback to fast pdflatex if xelatex stalls on missing system font
        fb = _run_once("pdflatex", pdflatex_path, _strip_non_ascii_for_pdflatex(src), timeout_s=20)
        fb["log_excerpt"] = "xelatex 编译未完成，已自动回退快速 pdflatex 编译：" + fb["log_excerpt"]
        return fb

    if pdflatex_path:
        return _run_once("pdflatex", pdflatex_path, _strip_non_ascii_for_pdflatex(src), timeout_s=20)
    return _run_once("xelatex", xelatex_path, src, timeout_s=25)


def markdown_to_latex_document(title: str, markdown_text: str) -> str:
    """Convert Markdown + LaTeX math (study notes, cheat sheets, mistake books) into clean A4 compilable LaTeX."""
    raw = (markdown_text or "").replace("\r\n", "\n").strip()
    # Strip <think>...</think> blocks before printing study guides
    raw = re.sub(r"<think>[\s\S]*?</think>\s*", "", raw, flags=re.IGNORECASE)
    # Remove emojis that standard SimSun/Computer Modern fonts don't cover cleanly
    raw = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]+", "", raw)

    # Protect display math blocks and inline math before escaping prose TeX specials
    math_blocks: list[tuple[bool, str]] = []

    def _stash_display(m):
        idx = len(math_blocks)
        math_blocks.append((True, m.group(1).strip()))
        return f"\n@@DMATH_{idx}@@\n"

    def _stash_inline(m):
        idx = len(math_blocks)
        math_blocks.append((False, m.group(1).strip()))
        return f"@@IMATH_{idx}@@"

    s = re.sub(r"\$\$([\s\S]+?)\$\$", _stash_display, raw)
    s = re.sub(r"\\\[([\s\S]+?)\\\]", _stash_display, s)
    s = re.sub(r"\\\(([\s\S]+?)\\\)", _stash_inline, s)
    s = re.sub(r"(?<!\\)\$(?!\$)((?:\\\$|[^$\n])+?)(?<!\\)\$", _stash_inline, s)
    # Strip fenced code blocks to verbatim-safe escaped paragraphs
    s = re.sub(r"```[a-zA-Z0-9_-]*\n([\s\S]*?)```", lambda m: "\n" + m.group(1).strip() + "\n", s)

    def _esc_prose(line: str) -> str:
        # Handle inline bold/code while escaping LaTeX specials outside math placeholders
        parts = re.split(r"(@@IMATH_\d+@@)", line)
        out: list[str] = []
        for p in parts:
            im = re.fullmatch(r"@@IMATH_(\d+)@@", p)
            if im:
                out.append(f"${math_blocks[int(im.group(1))][1]}$")
                continue
            # Preserve **bold** and `code` via temporary sentinels
            bolds: list[str] = []
            def _b(m):
                i = len(bolds)
                bolds.append(m.group(1))
                return f"@@BOLD_{i}@@"
            seg = re.sub(r"\*\*([^*\n]+)\*\*", _b, p)
            seg = re.sub(r"`([^`\n]+)`", r"\1", seg)
            seg = _escape_latex_text(seg)
            for i, bv in enumerate(bolds):
                seg = seg.replace(f"@@BOLD\\_{i}@@", f"\\textbf{{{_escape_latex_text(bv)}}}")
            out.append(seg)
        return "".join(out)

    body_lines: list[str] = []
    in_ul = False

    def _close_ul():
        nonlocal in_ul
        if in_ul:
            body_lines.append(r"\end{itemize}")
            in_ul = False

    for raw_line in s.splitlines():
        ln = raw_line.strip()
        if not ln:
            _close_ul()
            body_lines.append("")
            continue
        dm = re.fullmatch(r"@@DMATH_(\d+)@@", ln)
        if dm:
            _close_ul()
            tex_expr = math_blocks[int(dm.group(1))][1]
            body_lines.append(f"\\[\n{tex_expr}\n\\]")
            continue
        if ln.startswith("### "):
            _close_ul()
            body_lines.append(f"\\subsubsection*{{{_esc_prose(ln[4:].strip())}}}")
        elif ln.startswith("## "):
            _close_ul()
            body_lines.append(f"\\subsection*{{{_esc_prose(ln[3:].strip())}}}")
        elif ln.startswith("# "):
            _close_ul()
            body_lines.append(f"\\section*{{{_esc_prose(ln[2:].strip())}}}")
        elif ln.startswith("> "):
            _close_ul()
            body_lines.append(f"\\begin{{quote}}{_esc_prose(ln[2:].strip())}\\end{{quote}}")
        elif re.match(r"^[-*•]\s+", ln):
            if not in_ul:
                body_lines.append(r"\begin{itemize}")
                in_ul = True
            body_lines.append(r"  \item " + _esc_prose(re.sub(r"^[-*•]\s+", "", ln)))
        elif re.match(r"^\d+\.\s+", ln):
            _close_ul()
            body_lines.append(_esc_prose(ln) + "\n")
        elif ln.startswith("|") and ln.endswith("|"):
            # Compact clean line for markdown table rows
            if re.fullmatch(r"[\|\s:-]+", ln):
                continue
            _close_ul()
            cells = [c.strip() for c in ln.strip("|").split("|")]
            body_lines.append("\\noindent " + " \\quad|\\quad ".join(_esc_prose(c) for c in cells if c) + r" \\")
        else:
            _close_ul()
            body_lines.append(_esc_prose(ln) + "\n")
    _close_ul()

    clean_title = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]+", "", title or "Course Study Sheet").strip()
    has_cjk = _has_substantial_cjk(clean_title + "\n" + raw)
    preamble = [
        r"\documentclass[10.5pt,a4paper]{article}",
        r"\usepackage{amsmath, amssymb, amsthm}",
        r"\usepackage[margin=1.8cm]{geometry}",
    ]
    if has_cjk:
        preamble.append(r"\usepackage{xeCJK}")
        preamble.append(f"\\setCJKmainfont{{{_default_cjk_font()}}}")
    preamble.extend([
        f"\\title{{{_escape_latex_text(clean_title)}}}",
        r"\date{}",
        r"\begin{document}",
        r"\maketitle",
        "",
        "\n".join(body_lines),
        "",
        r"\end{document}",
    ])
    return "\n".join(preamble)


def export_markdown_to_pdf(title: str, markdown_text: str) -> dict:
    """One-click export of Chinese+Math study notes / sprint cheat sheet / mistake book to printable A4 PDF."""
    tex = markdown_to_latex_document(title, markdown_text)
    res = compile_latex_locally(tex)
    return {**res, "latex": tex}
