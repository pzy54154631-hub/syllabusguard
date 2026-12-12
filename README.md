# SyllabusGuard · 学脉 CourseOS

[![CI](https://github.com/pzy54154631-hub/syllabusguard/actions/workflows/ci.yml/badge.svg)](https://github.com/pzy54154631-hub/syllabusguard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/pzy54154631-hub/syllabusguard)](https://github.com/pzy54154631-hub/syllabusguard/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **Local-First AI Course Study Workbench — Available in Two Dedicated Editions:**
> - **🌐 Global Edition (`SYLLABUSGUARD_EDITION=global`)**: Course Materials Vault + Socratic Tutor + Syllabus AI Policy Monitor & Bilingual Classroom Bridge for international / US university students.
> - **🇨🇳 China Domestic Edition (`SYLLABUSGUARD_EDITION=cn`, 学脉国内专门版)**: Zero-wall domestic model hub (DeepSeek-R1/V3, Qwen, Zhipu free GLM-4-Flash/4V-Flash, Doubao/Ark, Kimi, SiliconFlow, local Ollama), Word `.docx` + 250 MB bookmarked scanned textbook splitting, photo-to-LaTeX tutoring, Ebbinghaus mistake curve, Exam Sprint + printable A4 PDF, and native MathJax Anki export.
>
> [简体中文总览 (README.zh-CN.md)](./README.zh-CN.md) · [国内专门版部署指南 (README.cn-edition.md)](./README.cn-edition.md) · [Contributing](./CONTRIBUTING.md) · [MIT License](./LICENSE)

### Live Showcase (Real 740-Page Scanned *Mathematical Analysis* Textbook + Handwritten Notes)

| 📖 10-Min Pre-Class Preview (Scanned Page Anchor + KaTeX + Interactive $\varepsilon$-$N$ Slider) | 🔥 CN Edition Workbench (37-Doc Vault + Exam Sprint + 1.0s Local XeLaTeX A4 PDF) |
| :---: | :---: |
| ![Pre-Class Preview with Scanned Page Anchor and Interactive Epsilon-N Slider](./docs/screenshots/preclass-preview-math.png) | ![CN Edition Workbench and Local XeLaTeX A4 PDF Compilation](./docs/screenshots/cn-workbench-sprint-pdf.png) |

<details>
<summary>📷 Click to view Dark Mode Two-Stage Photo → LaTeX → Socratic Tutor Screenshot</summary>

![Photo to LaTeX Socratic Chat in Dark Mode](./docs/screenshots/photo-to-latex-socratic-chat.png)

</details>

---

## Why SyllabusGuard? (Built Around Real University STEM Pain Points)

| Real Student Pain Point | General Chat / NotebookLM / K12 Apps | **SyllabusGuard / 学脉 CourseOS** |
| :--- | :--- | :--- |
| **10-min pre-class prep fails on heavy STEM proofs** (students zone out by minute 10; scanned book pages ≠ PDF pages) | Walls of text; no visual page verification; no link to post-class tutoring | **📖 10-Min Pre-Class Preview**: **Dual Book/PDF Page Calibration**, **side-by-side original scanned textbook page verification**, **interactive $\varepsilon$-$N$ intuition slider**, and **3 counterexample/proof-step checks** whose missed steps (`preview_gap`) flow directly into your Personal Profile & post-class Socratic Tutor |
| **Massive scanned textbooks & messy files** (200 MB PDFs, Word `.docx`, PPT, photos, ZIP) | Hard size limits, unreadable scanned PDFs, manual re-formatting | **Up to 250 MB / 1,200-page** dropzone; splits scanned PDFs by **real PDF bookmarks**, parses `.docx`/`.pptx`/photos, and supports **on-demand page OCR hydration** |
| **Photo questions & text-only reasoning models** (e.g., DeepSeek-R1 cannot take images) | Text-only models reject photos; direct image chat misreads dense formulas | **Two-stage Photo → Clean LaTeX → Any-Model Tutor**: auto EXIF-rotates & transcribes photos via Vision or local CPU RapidOCR first, then sends crisp LaTeX to DeepSeek-R1 / GPT / Gemini / Offline |
| **Unreadable raw LaTeX & unverified AI hallucinations** | Raw `\frac`/`\sup` text, confident fabricated citations | **Bundled offline KaTeX 0.19.1** across every tab, **🔒 Strict Grounding (anti-hallucination) mode**, and **clickable source citations** showing exact retrieved passages |
| **Hand-copying STEM mistakes takes 10 min/problem** | Photo-only mistake albums; no active recall or Anki compatibility | **📷 Snap-a-Photo Mistake Capture** (strips scribble → clean LaTeX + root cause + rubric fix), **Ebbinghaus 1/3/7/14-day review**, **Targeted Mistake Variant Mock Quizzes**, and **native MathJax Anki `.tsv` export** |
| **Finals / exam cramming without printable sheets** | Generic boilerplate chat answers | **🎯 Strict Examiner Rubric Mode**, **🔥 Exam Countdown Sprint Plan + A4 Cheat Sheet**, and **1-second local `xelatex`/`pdflatex` printable A4 PDF compilation** |

---

## Architecture Overview

```mermaid
flowchart LR
    A["Drop Course Files (250 MB PDF / .docx / .pptx / Photos / ZIP)"] --> B["Auto-Split & Classify (PDF Bookmarks + Local CPU OCR)"]
    B --> C[("Local SQLite + Disk PDF Cache")]
    P["Snap / Ctrl+V Photo Question or Mistake"] --> L["Stage 1: Photo -> Clean LaTeX (Local RapidOCR / Vision)"]
    L --> T["Stage 2: Socratic or Strict-Examiner Tutor (DeepSeek-R1 / Qwen / GPT / Gemini / Ollama / Offline)"]
    C --> T
    C --> M["Mock Quiz + Closed-Loop Profile + Ebbinghaus Mistakes"]
    M --> E["Outputs: KaTeX Web UI · Printable A4 PDF (XeLaTeX) · Anki MathJax Deck (.tsv)"]
```

---

## 60-Second Quickstart

### Option A: China Domestic Edition (🇨🇳 学脉 · 国内专门版, Zero Proxy)
```bash
# 1. Docker (pre-configured with Aliyun APT + Tsinghua PyPI mirrors, CPU-only, zero GPU)
cp .env.cn.example .env.cn   # Optional: add DeepSeek / Zhipu (free tier) / Qwen / Doubao keys
docker compose -f docker-compose.cn.yml up -d --build
# Need in-container XeLaTeX A4 PDF compilation? Build with:
# docker build -f Dockerfile.cn --build-arg INSTALL_TEX=true -t syllabusguard-cn:tex .
# Open http://127.0.0.1:8002/

# 2. Or Windows one-click script:
.\start_cn.ps1

# 3. Or Python CLI:
pip install -e ".[ocr]"
syllabusguard serve --edition cn --port 8002
```

### Option B: Global Edition (🌐 International / US University Workbench)
```bash
# 1. Docker (CPU-only, persistent /data volume)
cp .env.example .env         # Optional: add GEMINI_API_KEY / OPENAI_API_KEY / OPENROUTER_API_KEY
docker compose up -d --build
# Open http://127.0.0.1:8000/

# 2. Or Python CLI:
pip install -e ".[ocr]"
syllabusguard serve --edition global --port 8000
```

> **Zero API key required to try:** Every core workflow (document splitting, local CPU RapidOCR → LaTeX, KaTeX rendering, offline Socratic tutor, Ebbinghaus mistake tracking, Exam Sprint, A4 PDF compilation with local TeX, and Anki export) works out of the box locally without any cloud key.

---

## Core Feature Matrix

- **10-Min Pre-Class Preview (`📖 课前预习`)**: Enter printed textbook pages (e.g., `4-5` with auto-detected frontmatter offset `11` → PDF `p.15-16`) to get a 3-card preview pack anchored side-by-side to the **real scanned textbook page image** (`GET /materials/{id}/page-image`), complete with an **interactive $\varepsilon$-$N$ slider**, counterexample & proof-step micro-checks, circled classroom doubts, and automatic `preview_gap` syncing into Personal Profile & post-class Socratic Chat.
- **Course Materials Vault (`课程资料库`)**: Drag-and-drop multiple files, folders, or `.zip` bundles (`.pdf` up to 250 MB / 1,200 pages, `.docx`, `.pptx`, `.md`, `.txt`, `.png`/`.jpg`/`.webp`). Real PDF bookmarks automatically split giant scanned textbooks into chapters; click any scanned chapter to OCR specific pages on demand (`POST /materials/{id}/ocr-pages`).
- **Two-Stage Photo → LaTeX → Any-Model Chat (`💬 苏格拉底对话`)**: Upload, drag, or `Ctrl+V` paste up to 3 problem photos. Automatically switches between **💡 Socratic Guidance** and **🎯 Strict Examiner Rubric Drill**, supports **🔒 Strict Grounding (Anti-Hallucination)**, clickable source citations, and collapsible **DeepSeek-R1 `<think>` reasoning chains**.
- **Handwriting / Notes → Publication-Grade LaTeX & Auto-Compiled PDF (`✍️ 手写转 LaTeX`)**: Zero-reupload `material_id` selection for uploaded PDFs, automatic large-PDF segmentation (up to 120 pages Cloud/Hybrid or 200 pages Local CPU), multi-party cross-checking against course textbooks, instant **KaTeX web typesetting preview**, editable `.tex` source, and safe local `xelatex`/`pdflatex` (`-no-shell-escape`) auto-compilation with inline PDF viewer.
- **Snap-a-Photo Mistake Book + Ebbinghaus Curve (`📝 作业与考试错题`)**: Upload a mistake photo to strip scribble into clean LaTeX + root cause + rubric correction; tracks 1 / 3 / 7 / 14-day due reviews, exports printable A4 Mistake PDFs and Anki decks, and launches 1-click **🎯 Targeted Mistake Variant Quizzes**.
- **Mock Quiz + Live Personal Learning Profile (`🧪 Mock 小测` & `👤 个人学习档案`)**: Generates MCQ + proof/derivation drills from uploaded notes & weak points; grading automatically logs missed items to the mistake book, archives feedback as searchable material, and updates your editable Personal Profile.
- **Exam Countdown Sprint & A4 Printable Cheat Sheets (`✨ 智能学习笔记`)**: Combines all chapters, teacher notes, past Q&A, and due mistakes into a Day-by-Day countdown sprint plan + A4 formula/pitfall cheat sheet, exportable in 1 click to **A4 Chinese+Math PDF** or **Anki `.tsv`**.
- **Multi-Provider Hub (`🔑 多 API 接口`)**: 2-step Vendor → Model cascading switcher supporting DeepSeek, Qwen, Zhipu GLM, Doubao/Ark, Kimi, SiliconFlow, Google Gemini, OpenAI, OpenRouter, Ollama, and custom OpenAI-compatible relays. Keys stay in browser `sessionStorage` or server env vars and are never written to disk or logs.

---

## Global Policy Monitor, MCP Server & Reproducible Research Benchmarks

In **Global Edition**, clicking `Policy / Eval View` exposes the full **SyllabusGuard Reference Monitor** (Stage 2 of the `TransferFit` → `SyllabusGuard` → `Course2Skill` suite):

- **4-Valued Provenance Policy DSL** (`policy_parser.py`, `policy_dsl.py`): `unknown`, `allow-supported`, `deny-supported`, `conflicting` with conservative abstention + auto-drafted instructor clarification email (`office_hours.py`).
- **Stateful Multi-Turn Monitor & Bilingual Invariance** (`reference_monitor.py`): `0/80` leakage on the held-out multi-turn synthetic adversarial benchmark (`python -m eval.run_guardrail_benchmark`, 95% Clopper–Pearson upper bound `0.045`, exact McNemar $p = 3.815 \times 10^{-6}$ vs stateless DSL), $\Delta_{\text{FPR}} = 0.000$, $\Delta_{\text{EO}} = 0.000$.
- **Constrained EM-BKT vs PFA Learner Modeling** (`learner_models.py`, `python -m eval.run_learner_benchmark`): Held-out Log-Loss `0.5725` / Brier `0.1945` across 864 diagnostic events.
- **MCP Server & Agent Skill** (`skills/syllabusguard-tutor/`, `python -m syllabusguard.mcp_server`): 9 stdio MCP tools ready for Claude Code, Cursor, Codex, and Antigravity.

---

## Development & Verification

```bash
pip install -e ".[eval,ocr]"
node --check web/study_workbench.js
node --test tests/export_consent.test.cjs
pytest -q
```

## License

MIT License — see [LICENSE](./LICENSE). Bundled KaTeX assets are MIT-licensed (`web/vendor/katex/LICENSE`).
