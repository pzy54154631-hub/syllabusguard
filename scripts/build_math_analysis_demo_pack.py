"""Build the self-contained Mathematical Analysis (数学分析) Mock Demo Pack for SyllabusGuard.

Generates realistic, messy university study files (.docx, bookmarked .pdf, .pptx with speaker notes,
combined HW1-3 .pdf, past midterm exams .txt, messy WeChat notes .txt, blackboard handwriting .png,
marked-up exam mistake photo .png, and a ready-to-drop math_analysis_messy_pack.zip) under:
    demo_packs/math_analysis_demo/

All content is original, copyright-free pedagogical material tailored for demonstrating every
SyllabusGuard / 学脉 v1.2 feature end-to-end.
"""
from __future__ import annotations

from pathlib import Path
import zipfile
from xml.sax.saxutils import escape as xml_escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "demo_packs" / "math_analysis_demo"


def _write_docx(path: Path, paragraphs: list[str]) -> None:
    """Create a valid minimal .docx archive readable by Word, WPS, and SyllabusGuard."""
    body_xml = "".join(
        f"<w:p><w:r><w:t xml:space=\"preserve\">{xml_escape(line)}</w:t></w:r></w:p>"
        for line in paragraphs
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)


def _write_pptx(path: Path, slides: list[tuple[str, str]]) -> None:
    """Create a minimal .pptx deck with slide text and professor speaker notes."""
    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
    ]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, (body, note) in enumerate(slides, start=1):
            slide_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                "<p:cSld><p:spTree><p:sp><p:txBody>"
                + "".join(
                    f"<a:p><a:r><a:t>{xml_escape(line)}</a:t></a:r></a:p>"
                    for line in body.splitlines()
                )
                + "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml)
            content_types.append(
                f'<Override PartName="/ppt/slides/slide{idx}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            )
            if note:
                note_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                    "<p:cSld><p:spTree><p:sp><p:txBody>"
                    + "".join(
                        f"<a:p><a:r><a:t>{xml_escape(line)}</a:t></a:r></a:p>"
                        for line in note.splitlines()
                    )
                    + "</p:txBody></p:sp></p:spTree></p:cSld></p:notes>"
                )
                zf.writestr(f"ppt/notesSlides/notesSlide{idx}.xml", note_xml)
        content_types.append("</Types>")
        zf.writestr("[Content_Types].xml", "".join(content_types))


def _write_chinese_pdf(path: Path, pages: list[dict], toc: list[list] | None = None) -> None:
    """Create a crisp CJK PDF using PyMuPDF built-in china-ss font (tiny size, full UTF-8 extraction)."""
    doc = pymupdf.open()
    for idx, p in enumerate(pages, start=1):
        page = doc.new_page(width=595, height=842)
        # Subtle academic header bar
        page.draw_rect(pymupdf.Rect(0, 0, 595, 52), color=None, fill=(0.95, 0.96, 0.98))
        page.insert_textbox(
            pymupdf.Rect(42, 16, 480, 44),
            p.get("header", "数学分析（I）· 演示教学包"),
            fontname="china-ss",
            fontsize=10,
            color=(0.25, 0.32, 0.45),
        )
        page.insert_textbox(
            pymupdf.Rect(480, 16, 553, 44),
            f"第 {idx} 页",
            fontname="china-ss",
            fontsize=10,
            align=pymupdf.TEXT_ALIGN_RIGHT,
            color=(0.35, 0.4, 0.5),
        )
        # Title
        y = 68
        if p.get("title"):
            page.insert_textbox(
                pymupdf.Rect(42, y, 553, y + 36),
                p["title"],
                fontname="china-ss",
                fontsize=16,
                color=(0.1, 0.16, 0.28),
            )
            y += 40
        # Body text box
        page.insert_textbox(
            pymupdf.Rect(42, y, 553, 792),
            p["body"],
            fontname="china-ss",
            fontsize=11,
            lineheight=1.45,
            color=(0.12, 0.12, 0.14),
        )
        # Footer rule
        page.draw_line(pymupdf.Point(42, 804), pymupdf.Point(553, 804), color=(0.82, 0.85, 0.9), width=0.6)
        page.insert_textbox(
            pymupdf.Rect(42, 810, 553, 832),
            "SyllabusGuard 学脉 · 《数学分析》公开教学演示样本（无版权限制，可自由导入测试）",
            fontname="china-ss",
            fontsize=8.5,
            color=(0.45, 0.5, 0.58),
        )
    if toc:
        doc.set_toc(toc)
    doc.save(path, deflate=True, garbage=3)
    doc.close()


def _configure_cjk_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "KaiTi", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["mathtext.fontset"] = "cm"


def _render_handwriting_board_png(path: Path) -> None:
    """Render an iPad/notebook-style teacher lecture note with LaTeX formulas for OCR/Handwriting→LaTeX demo."""
    _configure_cjk_matplotlib()
    fig, ax = plt.subplots(figsize=(11, 7.6), dpi=150)
    fig.patch.set_facecolor("#fdfaf2")
    ax.set_facecolor("#fdfaf2")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Ruled notebook paper lines + red margin
    for y in range(6, 94, 4):
        ax.axhline(y, color="#e6dfd0", linewidth=0.7, zorder=0)
    ax.axvline(7.5, color="#e5a4a4", linewidth=1.2, zorder=1)

    ax.text(10, 93.5, "数分课堂板书笔记 · 第2讲：确界原理与单调有界递推极限",
            fontsize=16.5, fontweight="bold", color="#182a4a")
    ax.text(76, 93.5, "2026-10-12  §1.2 - §2.2", fontsize=11, color="#5c6880")

    # Block 1: Supremum proof
    ax.text(10, 84.5, "一、高频证明模板：设非空有上界数集 A, B，证明", fontsize=13.5, color="#1d2d44", fontweight="bold")
    ax.text(13, 77.5, r"$\sup(A + B) = \sup A + \sup B,\quad A+B=\{a+b \mid a\in A,\, b\in B\}$",
            fontsize=15.5, color="#0f2b5b")
    ax.text(10, 70.5, "【两步标准证法（缺一步直接扣一半！）】", fontsize=12.5, color="#b42318", fontweight="bold")
    ax.text(12, 64.0, r"Step 1 (证上界): $\forall a\in A,\, b\in B \Rightarrow a+b \leq \sup A + \sup B$, 故 $\sup(A+B) \leq \sup A + \sup B$.",
            fontsize=11.6, color="#1f2937")
    ax.text(12, 57.2, r"Step 2 (证最小/$\varepsilon$-逼近): $\forall \varepsilon > 0,\,\exists a_0\in A,\, b_0\in B$ 使得",
            fontsize=11.6, color="#1f2937")
    ax.text(16, 50.8, r"$a_0 > \sup A - \frac{\varepsilon}{2},\quad b_0 > \sup B - \frac{\varepsilon}{2} \Rightarrow a_0+b_0 > (\sup A + \sup B) - \varepsilon.$",
            fontsize=12.6, color="#0f2b5b")

    # Highlight warning box
    box = FancyBboxPatch((10, 38.8), 84, 8.2, boxstyle="round,pad=0.6",
                         facecolor="#fff2f0", edgecolor="#d92d20", linewidth=1.3)
    ax.add_patch(box)
    ax.text(12, 42.3, r"【易错提醒】乘积一般不满足 $\sup(A\cdot B)=\sup A\cdot\sup B$！反例：$A=B=\{-2,-1\}$ 时 $\sup(AB)=4 \neq 1$。",
            fontsize=11.0, color="#912018", fontweight="bold")

    # Block 2: Monotone Bounded Recursive Sequence
    ax.text(10, 31.5, "二、递推数列极限核心例题（期中必考）：", fontsize=13.5, color="#1d2d44", fontweight="bold")
    ax.text(13, 25.0, r"设 $x_1 = \sqrt{2},\quad x_{n+1} = \sqrt{2 + x_n}\ (n\geq 1)$，证明 $\lim_{n\to\infty} x_n$ 存在并求其值。",
            fontsize=12.6, color="#0f2b5b")
    ax.text(12, 18.2, r"(1) 归纳法证有上界：$x_n < 2$；(2) 作差证单调递增：$x_{n+1}^2 - x_n^2 = (2-x_n)(1+x_n) > 0$；",
            fontsize=11.2, color="#1f2937")
    ax.text(12, 11.4, r"(3) 单调有界定理知 $\lim_{n\to\infty} x_n = A$ 存在；(4) 取极限 $A = \sqrt{2+A} \Rightarrow A = 2$ (舍去 $-1$)。",
            fontsize=11.2, color="#1f2937")
    ax.text(12, 5.0, r"【柯西准则对照】调和级数 $S_n = \sum_{k=1}^n \frac{1}{k}$ 虽有 $S_{n+1}-S_n\to 0$，但 $S_{2n}-S_n \geq \frac{1}{2}$ 不收敛！",
            fontsize=11.0, color="#175cd3", fontweight="bold")

    plt.tight_layout(pad=0.3)
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_mistake_photo_png(path: Path) -> None:
    """Render a realistic graded exam-paper mistake photo with red pen corrections for Photo-Mistake & Photo-Chat demos."""
    _configure_cjk_matplotlib()
    fig, ax = plt.subplots(figsize=(10.5, 7.2), dpi=150)
    fig.patch.set_facecolor("#f8f7f3")
    ax.set_facecolor("#ffffff")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Paper border shadow
    ax.add_patch(FancyBboxPatch((2.5, 3), 95, 94, boxstyle="round,pad=0.4",
                                facecolor="#ffffff", edgecolor="#d0d5dd", linewidth=1.4))

    ax.text(6, 91.5, "数学分析（I）期中小测卷（批改原卷拍照样本）", fontsize=14.5, fontweight="bold", color="#101828")
    ax.text(74, 91.5, "得分：4 / 10", fontsize=16, fontweight="bold", color="#d92d20")
    ax.plot([6, 94], [88.5, 88.5], color="#344054", linewidth=1.0)

    # Problem 1
    ax.text(6, 82.0, r"第 3 题 (10 分)：已知数列满足 $x_1 = \sqrt{2},\; x_{n+1} = \sqrt{2 + x_n}$，求 $\lim_{n\to\infty} x_n$。",
            fontsize=13, fontweight="bold", color="#1d2939")
    ax.text(8, 74.0, r"学生作答：解：设 $\lim_{n\to\infty} x_n = A$，对递推式 $x_{n+1}=\sqrt{2+x_n}$ 两边同时令 $n\to\infty$，",
            fontsize=12.5, color="#1e3a8a")
    ax.text(17, 67.2, r"得 $A = \sqrt{2 + A} \Rightarrow A^2 - A - 2 = 0 \Rightarrow (A-2)(A+1) = 0$，",
            fontsize=12.0, color="#1e3a8a")
    ax.text(17, 60.5, r"因为 $x_n > 0$，所以 $A = 2$，即 $\lim_{n\to\infty} x_n = 2$。",
            fontsize=12.0, color="#1e3a8a")

    # Red grading box
    ax.add_patch(FancyBboxPatch((7.5, 45.5), 85, 11.5, boxstyle="round,pad=0.5",
                                facecolor="#fef3f2", edgecolor="#d92d20", linewidth=1.6, linestyle="--"))
    ax.text(10, 52.8, "[错 -6 分] 典型「先设极限存在再求极限」逻辑循环错误！",
            fontsize=12.0, fontweight="bold", color="#b42318")
    ax.text(10, 47.6, r"必须先用数学归纳法证有界 ($x_n < 2$) 并证单调递增 ($x_{n+1} > x_n$)，再用单调有界定理得出极限存在！",
            fontsize=10.6, color="#912018")

    ax.plot([6, 94], [41.0, 41.0], color="#e4e7ec", linewidth=1.0)

    # Problem 2
    ax.text(6, 35.0, r"第 4 题（判断正误，5 分）：若数列 $\{a_n\}$ 满足 $\lim_{n\to\infty}(a_{n+1}-a_n)=0$，则 $\{a_n\}$ 必收敛。",
            fontsize=11.8, fontweight="bold", color="#1d2939")
    ax.text(8, 27.8, "学生作答：正确（对），因为相邻两项之差趋近于 0，说明数列越来越稳定。",
            fontsize=11.6, color="#1e3a8a")
    ax.add_patch(FancyBboxPatch((7.5, 11.5), 85, 12.2, boxstyle="round,pad=0.5",
                                facecolor="#fef3f2", edgecolor="#d92d20", linewidth=1.6, linestyle="--"))
    ax.text(10, 19.3, "[错 -5 分] 错把「相邻项差趋于 0」当成柯西收敛准则！",
            fontsize=12.0, fontweight="bold", color="#b42318")
    ax.text(10, 14.0, r"反例：$a_n = \sum_{k=1}^n \frac{1}{k}$ 或 $a_n = \ln n$，均有 $a_{n+1}-a_n\to 0$ 但发散。柯西准则要求对任意 $p\geq 1$ 成立！",
            fontsize=10.4, color="#912018")

    plt.tight_layout(pad=0.25)
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def build_all() -> dict[str, Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    created: dict[str, Path] = {}

    # 1. Syllabus (.docx) — for Auto-Classify (syllabus) + Week-by-Week Semester Study Planner (.ics)
    syllabus_path = OUT_DIR / "01_2026秋_数学分析I_教学大纲与考核日历.docx"
    _write_docx(syllabus_path, [
        "2026 年秋季学期《数学分析（I）》教学大纲与考核日历（演示模板）",
        "课程编号：MATH-101  |  学分：6 学分  |  参考教材：华东师范大学《数学分析（第五版·上册）》",
        "",
        "一、考核方式与成绩构成",
        "1. 平时作业与习题课表现：20%（共 12 次作业，重点考察 ε-N / ε-δ 严格证明书写规范）",
        "2. 第 8 周期中闭卷考试：30%（覆盖第 1–4 章：实数集与确界原理、数列极限、函数极限、函数连续性）",
        "3. 第 16 周期末闭卷考试：50%（覆盖第 1–6 章全册，重证明与反例辨析）",
        "",
        "二、16 周教学与考核进度安排",
        "第1周：第1章 实数集与函数（§1.1 实数、§1.2 数集与确界原理：上确界/下确界定义与 ε-紧逼刻画）",
        "第2周：第1章 习题课 + 第2章 数列极限（§2.1 数列极限 ε-N 严格定义与放大技巧）",
        "第3周：第2章 收敛数列的性质（唯一性、有界性、保号性、迫敛性）与 §2.3 单调有界定理（递推数列、e 的定义）",
        "第4周：第2章 致密性定理与柯西收敛准则（Cauchy Criterion），提交 HW1–HW2",
        "第5周：第3章 函数极限（§3.1 ε-δ / ε-M 定义、单侧极限）与 §3.2 性质",
        "第6周：第3章 §3.3 海涅归结原则（Heine 定理）、两个重要极限与等价无穷小替换陷阱",
        "第7周：第4章 函数的连续性（连续定义、间断点分类、闭区间连续函数三大性质与一致连续性），提交 HW3",
        "第8周：【期中考试周】期中总复习 + 期中闭卷考试（覆盖第1–4章，90分钟，满分100分）",
        "第9周：第5章 导数和微分（导数定义、求导法则、隐函数与参数方程求导）",
        "第10周：第5章 高阶导数、莱布尼茨公式与微分中值定理预备",
        "第11周：第6章 微分中值定理（罗尔定理、拉格朗日中值定理、柯西中值定理与辅助函数构造）",
        "第12周：第6章 洛必达法则（L'Hospital 适用前提与失效反例）与泰勒公式（Peano 余项 vs Lagrange 余项）",
        "第13周：第6章 函数的单调性、极值、凸性与拐点、函数作图",
        "第14周：第7章 实数完备性六大基本定理等价性专题（确界/单调有界/区间套/聚点/有限覆盖/柯西）",
        "第15周：全学期综合复习：真题刷题、错题清零与 1:1 期末仿真模考",
        "第16周：【期末考试周】期末闭卷考试（120分钟）",
        "",
        "三、任课教师高频扣分警示",
        "- 切忌把「有上界」与「存在最大值」混为一谈；",
        "- 递推数列极限题必须先证存在性（如单调有界或压缩映射），否则直接取极限扣 60% 以上分值；",
        "- 证明极限不存在优先用归结原则（找两个不同趋近子列），切忌只算一个方向就下结论。",
    ])
    created["syllabus_docx"] = syllabus_path

    # 2. Bookmarked Multi-Chapter Textbook (.pdf, 12 pages) — for Auto-Split by Chapter + Pre-Class Preview Page Anchors!
    textbook_path = OUT_DIR / "02_数学分析教材精讲_第1至3章_含书签.pdf"
    tb_pages = [
        {
            "header": "数学分析教材精讲 · 第1章 实数集与函数",
            "title": "第1章 实数集与函数 — §1.1 实数与绝对值不等式",
            "body": (
                "第1章 实数集与函数\n\n"
                "§1.1 实数的稠密性与阿基米德性\n"
                "1. 实数的阿基米德性（Archimedean Property）：对任意正实数 a > 0 与任意实数 b，总存在正整数 n，使得 n·a > b。\n"
                "   推论：对任意 ε > 0，总存在正整数 N，使得 1/N < ε。这是整个 ε-N 证明体系的基石。\n"
                "2. 三角不等式及其变形：|a + b| ≤ |a| + |b|，以及反三角不等式 ||a| - |b|| ≤ |a - b|。\n"
                "   常用放缩策略：在证明 |f(x) - L| < ε 时，先利用局部有界性限定 |x - x0| < 1，将变动因子控制为常数 M。\n"
                "3. 常见直觉陷阱：有理数集 Q 满足稠密性，但 Q 不满足完备性（例如 {r ∈ Q | r^2 < 2} 在 Q 中无上确界）。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第1章 实数集与函数",
            "title": "§1.2 确界原理与上确界 ε-紧逼刻画",
            "body": (
                "定义 1.2（上确界 Supremum）：设 S 为非空实数集，若实数 η 满足：\n"
                "  (i) 上界性：对一切 x ∈ S，有 x ≤ η；\n"
                "  (ii) 最小上界性（ε-紧逼存在性）：对任意 ε > 0，总存在 x0 ∈ S，使得 x0 > η - ε。\n"
                "则称 η 为数集 S 的上确界，记作 η = sup S。\n\n"
                "定理 1.1（确界原理）：非空有上界的实数集必有上确界；非空有下界的实数集必有下确界。\n\n"
                "【重点对比：上确界 vs 最大值】\n"
                "- 最大值 max S 必须属于集合 S 本身；上确界 sup S 可以不属于 S（如开区间 (0, 1) 的 sup = 1 ∉ (0, 1)）。\n"
                "- 若 max S 存在，则必有 sup S = max S；反之不成立。\n"
                "- 核心例题：证明非空有上界集 A, B 满足 sup(A + B) = sup A + sup B。注意先验证 A+B 非空且有上界，再用 ε/2 分配法构造 a0+b0 > sup A + sup B - ε。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第1章 实数集与函数",
            "title": "§1.3 确界运算的符号陷阱与典型反例",
            "body": (
                "常见确界运算命题真假辨析（期中选择题高频考点）：\n"
                "1. 若 -A = {-a | a ∈ A}，则 sup(-A) = -inf A，inf(-A) = -sup A（取负号导致上下确界互换）。\n"
                "2. 若 A, B 均为非空正实数集且有上界，则 sup(A · B) = sup A · sup B。\n"
                "   【高频陷阱】若去掉「正实数」条件，结论不成立！\n"
                "   反例：取 A = B = {-2, -1}，则 A · B = {1, 2, 4}，于是 sup(A · B) = 4，而 sup A · sup B = (-1) × (-1) = 1 ≠ 4。\n"
                "3. 若 A ⊆ B 且 B 有上界，则 sup A ≤ sup B；但严格真包含 A ⊂ B 不能推出 sup A < sup B（反例：A = (0, 1), B = [0, 1]）。\n"
                "4. 预习思考题：如果 S = {1 - 1/n | n ∈ N+}，请问 max S 是否存在？sup S 等于多少？"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第1章 实数集与函数",
            "title": "§1.4 有界函数、单调函数与周期函数要点",
            "body": (
                "1. 函数有界性：f 在 D 上有界 ⇔ ∃ M > 0，∀ x ∈ D，|f(x)| ≤ M。\n"
                "   否定命题（无界性）：∀ M > 0，∃ x_M ∈ D，|f(x_M)| > M（注意量词互换 ∀ ↔ ∃！）。\n"
                "2. 狄利克雷函数 D(x)（有理点取 1，无理点取 0）：处处不连续，且以任意正有理数为周期，没有最小正周期。\n"
                "3. 黎曼函数 R(x)（既约分数 p/q 处取 1/q，无理点取 0）：在一切无理点连续，在一切有理点间断。\n"
                "   本章复习检查点：务必能够脱稿写出 sup S 的两个条件以及「函数无界」的严格量词否定形式。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第2章 数列极限",
            "title": "第2章 数列极限 — §2.1 ε-N 严格定义与放缩技巧",
            "body": (
                "第2章 数列极限\n\n"
                "§2.1 数列极限的 ε-N 定义\n"
                "定义 2.1：设 {a_n} 为数列，a 为定数。若对任给正数 ε > 0，总存在正整数 N，使得当 n > N 时，有 |a_n - a| < ε，\n"
                "则称数列 {a_n} 收敛于 a，记作 lim_{n→∞} a_n = a。\n\n"
                "【深度理解 ε-N 语言的三个关键】\n"
                "1. 顺序不可颠倒：先任给 ε > 0，后找依赖于 ε 的 N(ε)。ε 任意小刻画无限接近，N 的存在性说明只关心充分大的尾部项。\n"
                "2. 改变、增加或删除数列的前有限项，绝不改变数列的收敛性与极限值。\n"
                "3. 经典放缩法：不必死解精确不等式 |a_n - a| < ε，只需适当放大 |a_n - a| ≤ g(n) < ε，解出 N = [g^{-1}(ε)] + 1 即可。\n"
                "   例：证明 lim (3n+1)/(2n+5) = 3/2。计算 |(3n+1)/(2n+5) - 3/2| = 13/(2(2n+5)) < 13/(4n) < ε，取 N = [13/(4ε)] + 1。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第2章 数列极限",
            "title": "§2.2 收敛数列的性质、保号性与迫敛性",
            "body": (
                "1. 唯一性：收敛数列的极限必唯一。\n"
                "2. 有界性：收敛数列必有界；但有界数列未必收敛（反例：a_n = (-1)^n）。\n"
                "3. 保号性（高频陷阱）：\n"
                "   - 若 lim a_n = a > 0，则对任意 0 < a' < a，存在 N 使 n > N 时 a_n > a' > 0；\n"
                "   - 【极限取等号陷阱】若 n > N 时严格有 a_n < b_n 且两极限均存在，极限只能保证 lim a_n ≤ lim b_n（可能取等号！反例：a_n = 0 < 1/n = b_n，极限均为 0）。\n"
                "4. 迫敛性（夹逼定理）：若 a_n ≤ c_n ≤ b_n 且 lim a_n = lim b_n = L，则 lim c_n = L。\n"
                "   典型应用：证明 lim (1^p + 2^p + ... + n^p)^{1/n} 或求含 n 项和式的极限。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第2章 数列极限",
            "title": "§2.3 单调有界定理与递推数列证明模板",
            "body": (
                "定理 2.9（单调有界定理）：单调递增且有上界的数列必收敛；单调递减且有下界的数列必收敛。\n\n"
                "【递推数列四步防扣分模板】\n"
                "考察递推数列 x_1 = sqrt(2), x_{n+1} = sqrt(2 + x_n)：\n"
                "  步骤 1（有界性）：用数学归纳法证明对一切 n ≥ 1 有 0 < x_n < 2（若 x_k < 2 则 x_{k+1} = sqrt(2+x_k) < sqrt(4) = 2）。\n"
                "  步骤 2（单调性）：x_{n+1}^2 - x_n^2 = 2 + x_n - x_n^2 = (2 - x_n)(1 + x_n) > 0，因 x_n > 0 故 x_{n+1} > x_n，单调递增。\n"
                "  步骤 3（存在性断言）：由单调有界定理，极限 A = lim_{n→∞} x_n 存在，且 A ≥ x_1 > 0。\n"
                "  步骤 4（方程求解）：对递推式两边取极限得 A = sqrt(2 + A)，解得 A = 2（舍去负根 -1）。\n\n"
                "⚠ 严禁跳过步骤 1–3 直接写「设 lim x_n = A，则 A = sqrt(2+A)」，这是期中考试头号循环论证丢分点！"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第2章 数列极限",
            "title": "§2.4 致密性定理与柯西收敛准则（Cauchy Criterion）",
            "body": (
                "1. 致密性定理（Bolzano-Weierstrass）：任何有界数列必有收敛子列。\n"
                "2. 柯西收敛准则（不依赖极限值的充要条件）：\n"
                "   数列 {a_n} 收敛 ⇔ ∀ ε > 0，∃ N ∈ N+，∀ n > N，∀ p ∈ N+，有 |a_{n+p} - a_n| < ε。\n\n"
                "【柯西准则最经典反例：调和数列】\n"
                "设 S_n = 1 + 1/2 + ... + 1/n。虽然相邻两项差 S_{n+1} - S_n = 1/(n+1) → 0，但取 p = n 时：\n"
                "  S_{2n} - S_n = 1/(n+1) + 1/(n+2) + ... + 1/(2n) ≥ n · 1/(2n) = 1/2。\n"
                "取 ε0 = 1/2，则对任意 N，只要取 n = N+1, p = n，就有 |S_{n+p} - S_n| ≥ ε0，故 {S_n} 发散！\n"
                "结论：lim (a_{n+1} - a_n) = 0 只是收敛的必要条件，绝非充分条件！（同样反例：a_n = ln n 或 sqrt(n)）。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第3章 函数极限",
            "title": "第3章 函数极限 — §3.1 ε-δ 严格定义与去心邻域",
            "body": (
                "第3章 函数极限\n\n"
                "§3.1 函数极限的定义与局部性质\n"
                "定义 3.1：设 f 在 x0 的某去心邻域 U°(x0; δ0) 内有定义。若 ∀ ε > 0，∃ δ ∈ (0, δ0)，当 0 < |x - x0| < δ 时有 |f(x) - A| < ε，\n"
                "则称 lim_{x→x0} f(x) = A。\n\n"
                "【核心细节：为什么必须是 0 < |x - x0| < δ？】\n"
                "- 函数在 x0 处有没有定义、函数值 f(x0) 等于多少，与 x → x0 时的极限毫无关系！\n"
                "- 双侧极限存在 ⇔ 左极限 f(x0-) 与右极限 f(x0+) 均存在且相等。\n"
                "- 经典分段函数陷阱：f(x) = |x|/x 在 x → 0 时左极限为 -1，右极限为 +1，因此极限不存在。\n"
                "- 复合函数极限换元前提：求 lim_{x→x0} f(g(x)) 时，要求在 x0 某去心邻域内 g(x) ≠ u0（除非 f 在 u0 连续！）。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第3章 函数极限",
            "title": "§3.2 海涅归结原则（Heine Theorem）与极限不存在证明",
            "body": (
                "定理 3.8（归结原则 / Heine 定理）：\n"
                "lim_{x→x0} f(x) = A 存在的充要条件是：对任何满足 lim_{n→∞} x_n = x0 且 x_n ≠ x0 的数列 {x_n}，都有 lim_{n→∞} f(x_n) = A。\n\n"
                "【归结原则核心战法：如何优雅地证明函数极限不存在？】\n"
                "只需构造两个均趋近于 x0（且不等于 x0）的数列 {x_n} 与 {y_n}，使得 lim f(x_n) ≠ lim f(y_n)（或其中之一不存在）。\n"
                "例题：证明 lim_{x→0} sin(1/x) 不存在。\n"
                "  取 x_n = 1/(2nπ) → 0 (x_n ≠ 0)，则 sin(1/x_n) = sin(2nπ) = 0 → 0；\n"
                "  取 y_n = 1/(2nπ + π/2) → 0 (y_n ≠ 0)，则 sin(1/y_n) = 1 → 1 ≠ 0。\n"
                "  由归结原则，lim_{x→0} sin(1/x) 不存在！\n"
                "⚠ 易错提醒：切勿用「取一个子列极限存在」去证明函数极限存在！归结原则要求对「一切」趋近数列成立。"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第3章 函数极限",
            "title": "§3.3 两个重要极限与等价无穷小加减替换禁区",
            "body": (
                "1. 两个重要极限：\n"
                "   (1) lim_{x→0} (sin x)/x = 1；\n"
                "   (2) lim_{x→∞} (1 + 1/x)^x = e（等价形式 lim_{t→0} (1+t)^{1/t} = e）。\n"
                "2. 等价无穷小替换（x → 0）：\n"
                "   sin x ~ x,  tan x ~ x,  1 - cos x ~ x^2/2,  ln(1+x) ~ x,  e^x - 1 ~ x,  (1+x)^α - 1 ~ αx。\n"
                "3. 【考场头号杀手：加减法中滥用一阶等价替换】\n"
                "   反例：求 lim_{x→0} (tan x - sin x)/x^3。\n"
                "   错误做法：将 tan x ~ x, sin x ~ x 直接代入分子得 (x - x)/x^3 = 0（错！）。\n"
                "   正确做法：提取公因式 tan x(1 - cos x)/x^3 ~ x · (x^2/2)/x^3 = 1/2，或使用泰勒展开到 x^3 阶！"
            ),
        },
        {
            "header": "数学分析教材精讲 · 第3章 函数极限",
            "title": "§3.4 闭区间连续性与一致连续性预备",
            "body": (
                "1. 闭区间 [a, b] 上连续函数的三大性质：有界性、最值性、介值性（零点存在定理）。\n"
                "2. 一致连续性（Uniform Continuity）：\n"
                "   f 在区间 I 上一致连续 ⇔ ∀ ε > 0，∃ δ(ε) > 0（只与 ε 有关，与点 x 无关！），∀ x', x'' ∈ I，|x' - x''| < δ ⇒ |f(x') - f(x'')| < ε。\n"
                "3. Cantor 定理：闭区间 [a, b] 上的连续函数必一致连续。\n"
                "4. 经典反例（开区间/无穷区间连续但非一致连续）：\n"
                "   - f(x) = 1/x 在 (0, 1) 上连续，但取 x_n = 1/n, y_n = 1/(2n)，|x_n - y_n| → 0 而 |f(x_n) - f(y_n)| = n → ∞，故不一致连续；\n"
                "   - f(x) = x^2 在 (0, +∞) 上连续但非一致连续（因导数无界）；\n"
                "   - f(x) = sin(1/x) 在 (0, 1) 上有界且连续，但同样非一致连续！"
            ),
        },
    ]
    tb_toc = [
        [1, "第1章 实数集与函数", 1],
        [2, "§1.2 确界原理与上确界", 2],
        [1, "第2章 数列极限", 5],
        [2, "§2.3 单调有界定理", 7],
        [2, "§2.4 柯西收敛准则", 8],
        [1, "第3章 函数极限与连续性", 9],
        [2, "§3.2 海涅归结原则", 10],
    ]
    _write_chinese_pdf(textbook_path, tb_pages, toc=tb_toc)
    created["textbook_pdf"] = textbook_path

    # 3. Handwritten Blackboard/iPad Note (.png) — for Handwriting→LaTeX + Local XeLaTeX Compile Demo!
    board_path = OUT_DIR / "03_老师板书手写笔记_上确界与递推极限.png"
    _render_handwriting_board_png(board_path)
    created["handwriting_png"] = board_path

    # 4. Slides with Speaker Notes (.pptx) — for Auto-Classify (slides) + Speaker Notes Extraction!
    pptx_path = OUT_DIR / "04_课堂课件_数列极限与海涅归结原则.pptx"
    _write_pptx(pptx_path, [
        (
            "第2章 数列极限 · 课堂课件\n"
            "1. ε-N 定义：∀ε>0, ∃N, n>N ⇒ |a_n - a| < ε\n"
            "2. 放缩核心：不必精确解 N，只需找简单上界 g(n) < ε",
            "老师讲课重点：期中必考一道 ε-N 或 ε-δ 严格证明题，注意写出 N = [expr] + 1 的取整写法！",
        ),
        (
            "单调有界定理与递推数列\n"
            "例：x_1 = sqrt(2), x_{n+1} = sqrt(2 + x_n)\n"
            "四步法：有界 → 单调 → 极限存在 → 解方程",
            "阅卷高频坑：每年都有一半同学直接对递推式取极限 A = sqrt(2+A)，未证存在性直接扣掉 6 分！",
        ),
        (
            "柯西收敛准则 vs 相邻项差趋于 0\n"
            "Cauchy: ∀ε>0, ∃N, ∀n>N, ∀p≥1, |a_{n+p}-a_n| < ε\n"
            "反例：调和级数 S_n = Σ(1/k)，S_{2n}-S_n ≥ 1/2",
            "考前提示：把 p 固定为 1 是最常见的概念混淆，判断题几乎年年考！",
        ),
        (
            "第3章 海涅归结原则（Heine Theorem）\n"
            "桥梁：函数极限 ⇔ 任意趋近数列的像数列极限\n"
            "用途：选两个不同子列秒证 sin(1/x) 在 x→0 极限不存在",
            "注意强调：用归结原则证极限存在需要「所有」数列，通常只用来证极限不存在！",
        ),
    ])
    created["slides_pptx"] = pptx_path

    # 5. Combined Homework Pack HW1-HW3 (.pdf) — triggers Auto-Split into 作业 1 / 作业 2 / 作业 3!
    hw_path = OUT_DIR / "05_作业合集_HW1-3_含常见错解.pdf"
    hw_pages = [
        {
            "header": "数学分析（I）· 课后作业合集（HW1–HW3）",
            "title": "作业 1：实数集与确界原理（HW1）",
            "body": (
                "作业 1：实数集与确界原理\n\n"
                "题目 1.1：设 S = {1 - 1/n | n ∈ N+}，用定义证明 sup S = 1，并说明 max S 是否存在。\n"
                "  提示：上界性 1 - 1/n < 1 显然；对任意 ε > 0，由阿基米德性取 n0 > 1/ε 即得 1 - 1/n0 > 1 - ε。\n\n"
                "题目 1.2：设 A, B 为非空有上界实数集，证明 sup(A + B) = sup A + sup B。\n"
                "  常见错解警示：很多同学漏证「A+B 非空有上界」就直接写 sup(A+B)，或者在第二步只取一个 ε 而未分成 ε/2 + ε/2。\n\n"
                "题目 1.3：判断命题「对任意非空有上界实数集 A, B，均有 sup(A·B) = sup A · sup B」的真假，若假请给出反例。\n"
                "  参考反例：A = B = {-2, -1}，sup(A·B) = 4 ≠ (-1)(-1) = 1。"
            ),
        },
        {
            "header": "数学分析（I）· 课后作业合集（HW1–HW3）",
            "title": "作业 2：数列极限、单调有界与柯西准则（HW2）",
            "body": (
                "作业 2：数列极限与单调有界定理\n\n"
                "题目 2.1：用 ε-N 定义证明 lim_{n→∞} (3n^2 + 1)/(n^2 + 2n) = 3。\n"
                "  放缩提示：|(3n^2+1)/(n^2+2n) - 3| = |1 - 6n|/(n^2+2n) < 6n/n^2 = 6/n < ε，取 N = [6/ε] + 1。\n\n"
                "题目 2.2：已知 x_1 = sqrt(2), x_{n+1} = sqrt(2 + x_n)，证明数列 {x_n} 收敛并求其极限。\n"
                "  常见错解警示：严禁假设极限 A 存在后直接解 A = sqrt(2+A)！必须先归纳证 x_n < 2 且单调递增。\n\n"
                "题目 2.3：用柯西收敛准则证明调和数列 S_n = 1 + 1/2 + ... + 1/n 发散，并说明为什么 lim(a_{n+1}-a_n)=0 推不出收敛。"
            ),
        },
        {
            "header": "数学分析（I）· 课后作业合集（HW1–HW3）",
            "title": "作业 3：函数极限、归结原则与一致连续（HW3）",
            "body": (
                "作业 3：函数极限与归结原则\n\n"
                "题目 3.1：用海涅归结原则证明 lim_{x→0} cos(1/x) 与 lim_{x→0} sin(1/x) 均不存在。\n"
                "  构造关键：选取 x_n = 1/(2nπ) 与 y_n = 1/(2nπ + π/2)，两者均趋于 0 且非零，但函数值极限分别为 0 和 1。\n\n"
                "题目 3.2：计算 lim_{x→0} (tan x - sin x) / x^3，并分析直接将分子替换为 (x - x) 为什么出错。\n"
                "  错因拆解：分子加减法导致一阶项完全抵消，必须保留到 x^3 阶或先提取公因式 tan x(1 - cos x)。\n\n"
                "题目 3.3：证明 f(x) = 1/x 在 (0, 1) 上连续但不一致连续，而 g(x) = sqrt(x) 在 [0, +∞) 上一致连续。"
            ),
        },
    ]
    _write_chinese_pdf(hw_path, hw_pages)
    created["hw_pdf"] = hw_path

    # 6. Past Midterm Exams (.txt) — specifically crafted for Past-Exam 1:1 Simulator!
    past_exam_path = OUT_DIR / "06_2023-2025历年数学分析期中真题汇编.txt"
    past_exam_text = (
        "# 2023–2025 学年《数学分析（I）》期中闭卷考试真题汇编（模拟教学样本）\n"
        "考试时长：90 分钟  |  满分：100 分  |  范围：第 1–4 章（确界原理、数列极限、函数极限、连续与一致连续）\n\n"
        "## 【2024 秋 期中真题卷】\n"
        "一、概念辨析选择题（每题 5 分，共 25 分）\n"
        "1. 设非空数集 A 有上界，下列关于 sup A 的说法正确的是（  ）\n"
        "   A. sup A 必属于集合 A  B. sup A 必等于 max A  C. 对任意 ε>0 存在 a∈A 使 a > sup A - ε  D. A 无最大值则无上确界\n"
        "2. 若数列 {a_n} 满足 lim_{n→∞}(a_{n+1} - a_n) = 0，则下列说法正确的是（  ）\n"
        "   A. {a_n} 必收敛  B. {a_n} 必有界  C. {a_n} 必为柯西列  D. {a_n} 未必收敛（如调和数列或 ln n）\n"
        "3. 若对所有 n 有 a_n < b_n 且 lim a_n = A, lim b_n = B，则必有（  ）\n"
        "   A. A < B  B. A ≤ B  C. A = B  D. 以上皆不对\n"
        "4. 下列函数中在 (0, 1) 上连续但「非一致连续」的是（  ）\n"
        "   A. f(x) = x^2  B. f(x) = sqrt(x)  C. f(x) = sin(1/x)  D. f(x) = x sin(1/x)\n"
        "5. 计算 lim_{x→0} (tan x - sin x)/x^3 时，直接把分子替换为 (x - x) 得到 0，其错误本质是（  ）\n"
        "   A. tan x 与 x 不等价  B. 加减法中一阶等价无穷小抵消导致精度丢失  C. 未用洛必达法则  D. 极限不存在\n\n"
        "二、计算与反例构造题（每题 10 分，共 30 分）\n"
        "6. 计算极限：lim_{x→0} (e^x - 1 - x - x^2/2) / (x - sin x)，要求写出严谨展开步骤。\n"
        "7. 给出具体反例说明：即使非空实数集 A, B 均有上界，也不一定有 sup(A·B) = sup A · sup B。\n"
        "8. 已知数列 a_n = (1 + 1/n^2) + (1 + 2/n^2) + ... 改为求 lim_{n→∞} (1/sqrt(n^2+1) + 1/sqrt(n^2+2) + ... + 1/sqrt(n^2+n))（夹逼定理）。\n\n"
        "三、严格证明大题（每题 15 分，共 45 分）\n"
        "9. （确界证明）设 A, B 为非空有上界实数集，证明 sup(A + B) = sup A + sup B。\n"
        "10. （递推极限）设 x_1 = sqrt(2), x_{n+1} = sqrt(2 + x_n)，先证明 {x_n} 收敛，再求 lim_{n→∞} x_n。\n"
        "    【阅卷标准】归纳证有上界 4 分 + 证单调递增 4 分 + 指出由单调有界定理得极限存在 3 分 + 解方程并舍负根 4 分。\n"
        "11. （归结原则与柯西准则）用海涅归结原则证明 lim_{x→0} sin(1/x) 不存在；并用柯西准则证明 S_n = Σ_{k=1}^n 1/k 发散。\n\n"
        "## 【2023 秋 命题规律补充】\n"
        "- 压轴题高频考法：给出递推数列 x_{n+1} = (x_n + a/x_n)/2（牛顿开方迭代），证明收敛于 sqrt(a)；\n"
        "- 证明题高频考法：用 ε-δ 严格定义证明 lim_{x→2} x^2 = 4（先限制 |x-2|<1 控住 |x+2|<5）；\n"
        "- 连续性压轴：闭区间连续函数介值定理构造辅助函数 g(x) = f(x) - x 证明不动点存在。\n"
    )
    past_exam_path.write_text(past_exam_text, encoding="utf-8")
    created["past_exam_txt"] = past_exam_path

    # 7. Messy WeChat classmate notes (.txt) — tests auto-classification on chaotic real student files!
    messy_note_path = OUT_DIR / "07_新建文本文档(3)_微信群聊考前碎笔记.txt"
    messy_note_text = (
        "【班群转发：助教习题课临时划重点 10.28】\n"
        "1. 明天期中小测肯定考确界！！记住 sup A 不一定在 A 里面，比如 (0,1) 的上确界是 1 但没有最大值！\n"
        "2. 老师刚刚在讲台上反复强调：递推数列求极限如果一上来就写「令 lim x_n = A」，直接只给结果分 2 分！\n"
        "   必须老老实实先证明「有界 + 单调」，再写「由单调有界定理知极限存在」！！\n"
        "3. 还有那个 lim (a_{n+1}-a_n)=0 推不出收敛，考前背死两个反例：调和级数 S_n = 1+1/2+...+1/n 和 a_n = ln n。\n"
        "4. 函数极限加减法千万别乱用等价无穷小替换，(tan x - sin x)/x^3 答案是 1/2 不是 0！！\n"
        "5. 一致连续那块：闭区间上连续必一致连续（Cantor 定理）；开区间 (0,1) 上 1/x 和 sin(1/x) 都不是一致连续，但 x*sin(1/x) 可以补充端点 0 所以在 (0,1) 上一致连续（必考辨析！）。\n"
    )
    messy_note_path.write_text(messy_note_text, encoding="utf-8")
    created["messy_note_txt"] = messy_note_path

    # 8. Graded Mistake Photo (.png) — for Snap-a-Photo Mistake Capture + Photo-to-LaTeX Chat Demo!
    mistake_png_path = OUT_DIR / "08_拍错题照片_递推极限未证存在直接取极限.png"
    _render_mistake_photo_png(mistake_png_path)
    created["mistake_png"] = mistake_png_path

    # 9. Ready-to-Drop Messy ZIP Pack (bundles 01, 02, 04, 05, 06, 07 in messy nested folders!)
    zip_path = OUT_DIR / "math_analysis_messy_pack.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(syllabus_path, arcname=f"开学微信群转发/{syllabus_path.name}")
        zf.write(textbook_path, arcname=f"教材PDF/{textbook_path.name}")
        zf.write(pptx_path, arcname=f"课堂PPT/{pptx_path.name}")
        zf.write(hw_path, arcname=f"课后作业/{hw_path.name}")
        zf.write(past_exam_path, arcname=f"学长传的历年卷/{past_exam_path.name}")
        zf.write(messy_note_path, arcname=f"桌面乱七八糟/{messy_note_path.name}")
    created["messy_zip"] = zip_path

    # 10. Local README inside demo_packs/math_analysis_demo/
    readme_path = OUT_DIR / "README.md"
    readme_path.write_text(
        "# 《数学分析（I）》Mock 演示资料包（可直接拖入 SyllabusGuard / 学脉）\n\n"
        "本目录包含一整套仿真中国高校大一《数学分析》真实「乱七八糟」学习资料（全部为原创无版权教学样本），用于完整演示学脉 v1.2 全学期学习闭环：\n\n"
        "| 文件 | 类型 | 用来演示什么功能 |\n"
        "|---|---|---|\n"
        "| `math_analysis_messy_pack.zip` | 压缩包（含多层乱序子文件夹） | **一键拖入批量解压 + 自动拆分 + 智能自动分类** |\n"
        "| `01_2026秋_数学分析I_教学大纲与考核日历.docx` | Word 大纲 | **导入大纲 → 16 周学习规划 + 手机日历 `.ics`** |\n"
        "| `02_数学分析教材精讲_第1至3章_含书签.pdf` | 12页书签教材 PDF | **自动按章拆分 + 课前预习原页对照 + 章节总结** |\n"
        "| `03_老师板书手写笔记_上确界与递推极限.png` | 老师板书照片 | **✍️ 手写转 LaTeX + 本地 XeLaTeX 编译 A4 PDF** |\n"
        "| `04_课堂课件_数列极限与海涅归结原则.pptx` | PPT（含讲者备注） | **提取每页 Slide + 老师备注隐含考点** |\n"
        "| `05_作业合集_HW1-3_含常见错解.pdf` | 合并作业 PDF | **自动把 1 份 PDF 拆分成 作业1 / 作业2 / 作业3** |\n"
        "| `06_2023-2025历年数学分析期中真题汇编.txt` | 历年真题汇编 | **🧪 历年真题剖析 → 1:1 仿真模拟卷 + 双 A4 PDF** |\n"
        "| `07_新建文本文档(3)_微信群聊考前碎笔记.txt` | 乱命名碎笔记 | **脏文件名自动归类为老师笔记并纳入防幻觉引用** |\n"
        "| `08_拍错题照片_递推极限未证存在直接取极限.png` | 红笔批改错题照片 | **📸 拍错题一键入库 + 💬 拍照先转 LaTeX 再追问** |\n\n"
        "完整 9 步分镜演示教程见：`docs/DEMO_TUTORIAL_MATH_ANALYSIS.md` 或启动本地服务后打开 `http://127.0.0.1:8008/demo/`。\n",
        encoding="utf-8",
    )
    created["readme"] = readme_path

    return created


if __name__ == "__main__":
    files = build_all()
    total_kb = 0.0
    for key, p in files.items():
        kb = p.stat().st_size / 1024
        total_kb += kb
        print(f"OK [{key:16s}] {p.name} ({kb:.1f} KB)")
    print(f"TOTAL: {len(files)} files, {total_kb:.1f} KB in {OUT_DIR}")
