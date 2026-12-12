<div align="center">

# 学脉 · SyllabusGuard

**Local-First AI University Course OS — Dual Dedicated Editions (`🇨🇳 CN Domestic` + `🌐 Global`)**

*Drop Messy Syllabi, 250 MB Scanned Textbooks, PPTs & Past Exams → 10-Min Pre-Class Preview · 16-Week Syllabus Plan (.ics) · Two-Stage Photo → LaTeX Socratic Tutor · 1:1 Past-Exam Simulator · Obsidian/Anki/Notion Hub · 1-Second Local XeLaTeX A4 PDF*

[![Product Homepage](https://img.shields.io/badge/Live%20Homepage-pzy54154631--hub.github.io-1d4ed8?style=for-the-badge)](https://pzy54154631-hub.github.io/syllabusguard/)
[![9-Step Demo](https://img.shields.io/badge/5--Min%20Live%20Demo-Math%20Analysis%20Mock%20Pack-0f766e?style=for-the-badge)](https://pzy54154631-hub.github.io/syllabusguard/demo/)
[![CI](https://img.shields.io/github/actions/workflow/status/pzy54154631-hub/syllabusguard/ci.yml?branch=main&label=CI&style=for-the-badge)](https://github.com/pzy54154631-hub/syllabusguard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/pzy54154631-hub/syllabusguard?style=for-the-badge&color=0f766e)](https://github.com/pzy54154631-hub/syllabusguard/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](./LICENSE)

[**🌐 Interactive Product Homepage**](https://pzy54154631-hub.github.io/syllabusguard/) · [**🎬 9-Step Demo & Mock ZIP**](https://pzy54154631-hub.github.io/syllabusguard/demo/) · [**🇨🇳 简体中文文档**](./README.zh-CN.md) · [**🇨🇳 国内版部署指南**](./README.cn-edition.md) · [**🚀 60s Quickstart**](#60-second-quickstart) · [**📦 Latest Release**](https://github.com/pzy54154631-hub/syllabusguard/releases/latest)

<br/>

<img src="./docs/screenshots/semester-planner-chapter.png" alt="SyllabusGuard CN Edition v1.2 full-semester workbench with 39 Mathematical Analysis chapters, Syllabus Planner (.ics), Pomodoro Timer and 9 core study tabs" width="100%" />

<sub><em>Live capture on a real 740-page scanned Mathematical Analysis textbook + 78-page handwritten notes — 9 unified modules, zero GPU, bundled offline KaTeX, local SQLite.</em></sub>

</div>

---

### Visual Tour (Full-Semester Course OS)

| 📖 Pre-Class Preview: Real Scanned Page + Interactive $\varepsilon$-$N$ Slider | 📅 Syllabus 16-Week Planner (.ics) + Chapter Feynman Review |
| :---: | :---: |
| ![Pre-Class Preview with Scanned Page Anchor and Interactive Epsilon-N Slider](./docs/screenshots/preclass-preview-math.png) | ![Syllabus 16-Week Planner and Chapter Review Workbench](./docs/screenshots/semester-planner-chapter.png) |

| 📄 Past-Exam Style Blueprint → 1:1 Simulated Exam + Dual A4 PDFs | 🗺️ Study-Tool Ecosystem Hub (Obsidian / Anki / Notion / Overleaf + Mindmap) |
| :---: | :---: |
| ![Past-Exam Style Analysis and 1:1 Simulated Exam with XeLaTeX A4 PDF](./docs/screenshots/past-exam-simulator.png) | ![Study-Tool Ecosystem Hub and Interactive Course Knowledge Mindmap](./docs/screenshots/ecosystem-hub-mindmap.png) |

<details>
<summary><b>🔥 More Live Screenshots: Exam Countdown Sprint 1.0s XeLaTeX A4 PDF &amp; Photo → LaTeX Socratic Chat</b></summary>

<br/>

| 🔥 Exam Countdown Sprint + 1.0s Local XeLaTeX A4 PDF | 📷 Two-Stage Photo → LaTeX → Any-Model Socratic Tutor |
| :---: | :---: |
| ![CN Edition Workbench and Local XeLaTeX A4 PDF Compilation](./docs/screenshots/cn-workbench-sprint-pdf.png) | ![Two-Stage Photo to LaTeX Socratic Chat](./docs/screenshots/photo-to-latex-socratic-chat.png) |

</details>

> **Two Cleanly Isolated Editions (`SYLLABUSGUARD_EDITION=cn|global`)**:
> - **🇨🇳 China Domestic Edition (`cn`, 学脉国内专门版)**: Zero-wall domestic model hub (DeepSeek-R1/V3 with collapsible `<think>`, Qwen, Zhipu free `glm-4-flash`/`4v-flash`, Doubao/Ark, Kimi, SiliconFlow, Ollama), Word `.docx` + 250 MB bookmarked scanned textbook splitting, Aliyun/Tsinghua Docker mirrors.
> - **🌐 Global Edition (`global`)**: Full study workbench plus Syllabus AI Policy Reference Monitor (`0/80` leakage, $\Delta_{\text{FPR}}=0, \Delta_{\text{EO}}=0$), constrained EM-BKT learner modeling, and 9-tool MCP Server.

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

### 🎬 5-Minute Live Demo (Zero-Copyright Math Analysis Mock Pack Included)

Want to test **every single feature** in 5 minutes without hunting for files? Open **`http://127.0.0.1:8002/demo/`** after launch (or browse the [online interactive demo guide](https://pzy54154631-hub.github.io/syllabusguard/demo/) & [Markdown walkthrough](./docs/DEMO_TUTORIAL_MATH_ANALYSIS.md)):

- Drop **`demo_packs/math_analysis_demo/math_analysis_messy_pack.zip`** (26 KB) straight into the upload zone — watch SyllabusGuard unpack nested messy folders, split a 12-page bookmarked textbook into 3 chapters, split combined HW1–3 into 3 homeworks, extract PPT Speaker Notes, and auto-classify chaotic filenames with 0 skipped items.
- Use **`03_老师板书手写笔记_上确界与递推极限.png`** for Handwriting → LaTeX + local XeLaTeX PDF, and **`08_拍错题照片_递推极限未证存在直接取极限.png`** for Snap-a-Photo Mistake Capture & Two-Stage Photo → LaTeX Socratic Chat.
- Regenerate the entire mock pack anytime with `python scripts/build_math_analysis_demo_pack.py`.

---

## Core Feature Matrix

- **10-Min Pre-Class Preview (`📖 课前预习`)**: Enter printed textbook pages (e.g., `4-5` with auto-detected frontmatter offset `11` → PDF `p.15-16`) to get a 3-card preview pack anchored side-by-side to the **real scanned textbook page image** (`GET /materials/{id}/page-image`), complete with an **interactive $\varepsilon$-$N$ slider**, counterexample & proof-step micro-checks, circled classroom doubts, and automatic `preview_gap` syncing into Personal Profile & post-class Socratic Chat.
- **Course Materials Vault (`课程资料库`)**: Drag-and-drop multiple files, folders, or `.zip` bundles (`.pdf` up to 250 MB / 1,200 pages, `.docx`, `.pptx`, `.md`, `.txt`, `.png`/`.jpg`/`.webp`). Real PDF bookmarks automatically split giant scanned textbooks into chapters; click any scanned chapter to OCR specific pages on demand (`POST /materials/{id}/ocr-pages`).
- **Two-Stage Photo → LaTeX → Any-Model Chat (`💬 苏格拉底对话`)**: Upload, drag, or `Ctrl+V` paste up to 3 problem photos. Automatically switches between **💡 Socratic Guidance** and **🎯 Strict Examiner Rubric Drill**, supports **🔒 Strict Grounding (Anti-Hallucination)**, clickable source citations, and collapsible **DeepSeek-R1 `<think>` reasoning chains**.
- **Handwriting / Notes → Publication-Grade LaTeX & Auto-Compiled PDF (`✍️ 手写转 LaTeX`)**: Zero-reupload `material_id` selection for uploaded PDFs, automatic large-PDF segmentation (up to 120 pages Cloud/Hybrid or 200 pages Local CPU), multi-party cross-checking against course textbooks, instant **KaTeX web typesetting preview**, editable `.tex` source, and safe local `xelatex`/`pdflatex` (`-no-shell-escape`) auto-compilation with inline PDF viewer.
- **Snap-a-Photo Mistake Book + Ebbinghaus Curve (`📝 作业与考试错题`)**: Upload a mistake photo to strip scribble into clean LaTeX + root cause + rubric correction; tracks 1 / 3 / 7 / 14-day due reviews, exports printable A4 Mistake PDFs and Anki decks, and launches 1-click **🎯 Targeted Mistake Variant Quizzes**.
- **Full-Semester Syllabus Planner & Interactive Chapter Review (`📅 规划与章节`)**: Import any syllabus (`.pdf`/`.docx`/photo/paste/vault) to build a week-by-week study roadmap with live progress checkboxes, 1-click jumps to Pre-Class Preview & Chapter Review, and **`.ics` Calendar export** (Apple / Google / Outlook / Feishu). Generate structured **Chapter Summaries & Interactive Mastery Checklists** with key formulas, pitfalls, and a **🗣️ 30-Second Feynman Recall Self-Check**.
- **Past-Exam 1:1 Simulator & Mock Quiz (`🧪 模拟与真题` & `👤 个人学习档案`)**: Upload or paste past exams to extract exact question-type weights, high-frequency topics, and grading traps, then generate a brand-new **1:1 isomorphic simulated exam** (with separate printable **A4 Question Paper PDF** & **Rubric Answer Key PDF** via local XeLaTeX + Overleaf launch). Grading automatically logs missed items to the mistake book and updates your Personal Profile.
- **Exam Countdown Sprint & A4 Printable Cheat Sheets (`✨ 智能学习笔记`)**: Combines all chapters, teacher notes, past Q&A, and due mistakes into a Day-by-Day countdown sprint plan + A4 formula/pitfall cheat sheet, exportable in 1 click to **A4 Chinese+Math PDF** or **Anki `.tsv`**.
- **Study-Tool Ecosystem Hub (`🗺️ 图谱与生态`)**: One-click export to **Obsidian Vault `.zip`** (with `[[wikilinks]]`, MOC homepage, Callout mistake cards & native **JSON Canvas `.canvas`**), **Notion / 语雀 `.csv`**, **XMind / Markmap `.md` & Mermaid `.mmd`**, **1-click Overleaf launch**, interactive clickable SVG Course Knowledge & Weakness Mindmap, and **🍅 Pomodoro Timer + 12-Week Study Heatmap**.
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

## Edu-OSS 3-Repo Open-Source Suite

| Stage | Repository | Focus | Live Demo / Release |
| :--- | :--- | :--- | :--- |
| **Stage 1** | [TransferFit](https://github.com/pzy54154631-hub/transferfit) | CN→US Transfer Decision, Correlated Articulation $\operatorname{CVaR}_{0.95}$, KL-DRO & Psychometric Fit | [🌐 Live Web App](https://pzy54154631-hub.github.io/transferfit/) · [v1.0.0](https://github.com/pzy54154631-hub/transferfit/releases/tag/v1.0.0) |
| **Stage 2** | **SyllabusGuard · 学脉** *(this repo)* | Local-First University Course OS (CN + Global Editions) | [🌐 Homepage](https://pzy54154631-hub.github.io/syllabusguard/) · [🎬 Demo](https://pzy54154631-hub.github.io/syllabusguard/demo/) · [Latest Release](https://github.com/pzy54154631-hub/syllabusguard/releases/latest) |
| **Stage 3** | [Course2Skill](https://github.com/pzy54154631-hub/course2skill) | 5-Major Far-Transfer Graph, 48-Task Counterfactual Lab (`DeltaTransfer-Bench`) & Career Copilot | [v1.0.0](https://github.com/pzy54154631-hub/course2skill/releases/tag/v1.0.0) |

## License

MIT License — see [LICENSE](./LICENSE). Bundled KaTeX assets are MIT-licensed (`web/vendor/katex/LICENSE`).
