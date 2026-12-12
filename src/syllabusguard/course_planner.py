"""Full-Semester Study Planning, Chapter Summary & Interactive Review, and Past-Exam 1:1 Simulator.

Powers three core university workflows:
1. Past Exam Ingestion & Style Blueprint -> 1:1 Isomorphic Full-Length Simulated Exam Paper
   (plus printable A4 Question Paper & Grading Rubric Answer Key Markdown/PDF!)
2. Chapter Deep Summary & Interactive Mastery Review (Key Formulas, Pitfalls, Interactive
   Checklist Progress Bar, and Feynman Active-Recall Self-Check!)
3. Syllabus Import (.pdf/.docx/.md/.txt/photo/paste) -> Full-Semester Week-by-Week Study
   Roadmap (with per-week actionable checkboxes, 1-click Pre-Class Preview / Chapter Review
   links, and iCalendar `.ics` export for Apple / Google / Outlook / Feishu calendars!)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import re
from time import monotonic

from . import study_advanced, study_ecosystem, study_notebook


# =========================================================================
# 1. Past Exam Style Analysis -> 1:1 Simulated Exam Generator
# =========================================================================

def _extract_past_exam_blueprint_offline(exam_text: str, course_title: str) -> dict:
    """Heuristically extract question-type structure, weights, and high-frequency exam topics."""
    lines = [ln.strip() for ln in (exam_text or "").splitlines() if ln.strip()]
    sections: list[dict] = []
    sec_re = re.compile(
        r"^(?:[一二三四五六七八九十]+[、.．]|Part\s*\d+|Section\s*\d+|\d+\s*[.、)])\s*([^\n]{2,60})",
        re.IGNORECASE,
    )
    for ln in lines:
        m = sec_re.match(ln)
        if m and any(k in ln.lower() for k in ("选择", "填空", "判断", "计算", "证明", "简答", "解答", "综合", "应用", "problem", "part", "proof", "mcq", "分")):
            pts_m = re.search(r"(\d+)\s*(?:分|pts?|points?)", ln, re.IGNORECASE)
            sections.append({
                "section": m.group(1)[:36],
                "points_hint": f"{pts_m.group(1)} 分" if pts_m else "按卷面权重",
            })
        if len(sections) >= 6:
            break
    if not sections:
        sections = [
            {"section": "概念辨析与反例选择题", "points_hint": "30 分"},
            {"section": "核心计算与极限/推导题", "points_hint": "35 分"},
            {"section": "定理证明与综合压轴题", "points_hint": "35 分"},
        ]
    topics = study_notebook.extract_topics(exam_text or course_title, title=course_title, limit=6) or [course_title]
    return {
        "exam_style_summary": f"基于上传的历年真题分析：共识别 {len(sections)} 大题型模块，重点考查 {'、'.join(topics[:4])}，注重前提条件核对、反例判断与规范证明步骤。",
        "sections": sections,
        "high_freq_topics": topics,
        "common_traps": [
            "未验证定理成立前提（闭区间连续/有界性/非空性）直接套用结论",
            "证明题只写必要性或只证上界，漏掉 ε-最小性/充分性第二步",
            "边界条件、极限换序或不等号放缩方向出错",
        ],
    }


def _format_exam_papers(title: str, blueprint: dict, questions: list[dict], duration_min: int) -> tuple[str, str]:
    """Build clean printable A4 Question Paper (试题卷) and Rubric Answer Key (评分标准解析卷)."""
    total_pts = sum(int(q.get("points") or 10) for q in questions)
    q_lines = [
        f"# {title}（全真仿真试题卷）",
        f"> 建议限时：**{duration_min} 分钟** · 满分：**{total_pts} 分** · 命题风格：{blueprint.get('exam_style_summary', '')[:120]}",
        "",
    ]
    a_lines = [
        f"# {title}（参考答案与踩分点解析卷）",
        f"> 满分：**{total_pts} 分** · 阅卷高频避坑：{'；'.join((blueprint.get('common_traps') or [])[:3])}",
        "",
    ]
    for idx, q in enumerate(questions, start=1):
        pts = int(q.get("points") or 10)
        qtype = "选择题" if q.get("type") == "mcq" else "计算/证明题"
        q_lines.append(f"## 第 {idx} 题（{qtype} · {pts} 分 · 考点：{q.get('topic', '')}）")
        q_lines.append("")
        q_lines.append(q.get("prompt", ""))
        if q.get("options"):
            q_lines.append("")
            for opt in q["options"]:
                q_lines.append(f"- {opt}")
        q_lines.append("\n---\n")

        a_lines.append(f"## 第 {idx} 题解析（{pts} 分 · {q.get('topic', '')}）")
        a_lines.append(f"- **参考答案 / 关键步骤**：{q.get('answer', '')}")
        a_lines.append(f"- **踩分点与避坑剖析**：{q.get('explanation', '')}")
        if q.get("source_ref"):
            a_lines.append(f"- **对应真题/教材出处**：{q['source_ref']}")
        a_lines.append("")
    return "\n".join(q_lines), "\n".join(a_lines)


def generate_simulated_exam_from_past(
    store,
    workspace_id: str,
    *,
    past_exam_text: str = "",
    past_exam_material_ids: list[str] | None = None,
    uploaded_filename: str | None = None,
    uploaded_base64: str | None = None,
    exam_title: str | None = None,
    question_count: int = 6,
    duration_min: int = 90,
    difficulty: str = "exam_exact",
    save_past_exam_to_vault: bool = True,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Ingest past exam(s), analyze question blueprint & traps, and generate a 1:1 simulated exam!"""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    started = monotonic()
    question_count = max(3, min(12, int(question_count or 6)))
    duration_min = max(20, min(180, int(duration_min or 90)))
    all_materials = store.list_materials(workspace_id, include_text=True)
    mat_by_id = {m["material_id"]: m for m in all_materials}

    exam_chunks: list[str] = []
    source_labels: list[str] = []
    saved_past_id: str | None = None

    # 1. Decode uploaded past exam file (PDF / DOCX / image / TXT) if provided!
    if uploaded_base64 and uploaded_filename:
        raw = study_notebook.decode_base64_file(uploaded_base64)
        ext_text, pages = study_notebook.extract_file_text(uploaded_filename, raw)
        exam_chunks.append(f"[上传历年真题：{uploaded_filename}]\n{ext_text[:6000]}")
        source_labels.append(uploaded_filename)
        if save_past_exam_to_vault and ext_text.strip():
            mat = store.upsert_material_by_title(
                workspace_id, kind="exam",
                title=f"历年真题 · {uploaded_filename.rsplit('.', 1)[0][:36]}",
                filename=uploaded_filename, content_text=ext_text,
                topics=study_notebook.extract_topics(ext_text, title=uploaded_filename),
                page_count=pages,
            )
            saved_past_id = mat["material_id"]

    # 2. Pull selected existing exam materials (or auto-discover exam materials in vault!)
    selected_ids = list(past_exam_material_ids or [])
    if not selected_ids and not exam_chunks and not (past_exam_text or "").strip():
        selected_ids = [m["material_id"] for m in all_materials if m["kind"] == "exam"][:3]
    for mid in selected_ids:
        m = mat_by_id.get(mid)
        if m:
            exam_chunks.append(f"[资料库真题：{m['title']}]\n{(m.get('content_text') or '')[:4500]}")
            source_labels.append(m["title"])

    # 3. Include pasted past exam text
    if (past_exam_text or "").strip():
        pasted = past_exam_text.strip()
        exam_chunks.append(f"[粘贴的往年考试原题]\n{pasted[:6000]}")
        source_labels.append("粘贴往年真题")
        if save_past_exam_to_vault and not saved_past_id and len(pasted) >= 40:
            mat = store.upsert_material_by_title(
                workspace_id, kind="exam",
                title=f"历年真题 · {(exam_title or course['title'])[:28]}",
                filename="past_exam_pasted.md", content_text=pasted,
                topics=study_notebook.extract_topics(pasted, title=course["title"]),
                page_count=1,
            )
            saved_past_id = mat["material_id"]

    combined_exam = "\n\n".join(exam_chunks).strip()
    if not combined_exam:
        # Still works gracefully using course textbook/notes + weak points if user hasn't uploaded a past exam yet
        fallback_mats = [m for m in all_materials if m["kind"] in ("textbook", "teacher_notes", "homework")][:4]
        combined_exam = "\n\n".join(f"[{m['title']}]\n{(m.get('content_text') or '')[:1500]}" for m in fallback_mats)
        source_labels.append("课程核心章节与错题库")

    profile = study_advanced.sync_personal_profile(store, workspace_id)
    weak_points = [w for w in ((profile or {}).get("weak_points") or []) if w.get("status") != "mastered"][:6]
    records = [r for r in store.list_assessment_records(workspace_id) if r["status"] != "mastered"][:6]

    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + combined_exam[:300])
    blueprint = _extract_past_exam_blueprint_offline(combined_exam, course["title"])
    sim_title = (exam_title or "").strip() or (
        f"📄 {course['title'][:18]} · 历年真题仿真模拟卷" if zh else f"📄 {course['title'][:20]} · Simulated Exam"
    )

    questions: list[dict] = []
    generated_by = "offline"

    if client is not None:
        wp_ctx = "\n".join(f"- {w['topic']}: {w.get('note', '')[:100]}" for w in weak_points) or "- 无"
        rec_ctx = "\n".join(f"- {r['topic']}: {r['mistake_summary'][:100]}" for r in records) or "- 无"
        diff_hint = {
            "exam_exact": "Match the exact rigor, notation, and trickiness of the uploaded past exam.",
            "harder": "Make the proof/synthesis problems 15-20% harder than the past exam (challenge/honors level).",
            "foundation": "Keep the exact question structure of the past exam but focus on core foundational theorems.",
        }.get(difficulty, "Match the exact rigor of the past exam.")

        sys_prompt = (
            "You are a senior university exam committee chair. You are given past exam question(s) from this course.\n"
            "Tasks:\n"
            "1. Analyze the past exam's EXACT blueprint: question types, point weights, high-frequency topics, and classic grading traps.\n"
            f"2. Author a BRAND-NEW {question_count}-question 1:1 ISOMORPHIC Simulated Exam Paper (NEVER copy past questions verbatim — mutate functions, domains, hypotheses, or counterexamples while matching the exact exam style!).\n"
            f"3. Difficulty: {diff_hint} Deliberately weave the student's weak points/mistakes into at least 2 questions.\n"
            "4. Mix 'mcq' (4 options A-D, single letter answer, 5-10 pts) and 'short' (proof/calculation/synthesis with crisp step-by-step rubric answer & keywords, 12-20 pts). Wrap ALL math in `$...$` or `$$...$$`.\n"
            "Return STRICT JSON ONLY:\n"
            '{"title": "simulated exam title", '
            '"blueprint": {"exam_style_summary": "2 sentences", "sections": [{"section": "type", "points_hint": "e.g. 30分"}], '
            '"high_freq_topics": ["t1", "t2"], "common_traps": ["trap1", "trap2"]}, '
            '"questions": [{"id": "q1", "type": "mcq"|"short", "topic": "exact topic", "prompt": "full problem statement", '
            '"options": ["A. ...", "B. ...", "C. ...", "D. ..."] (or [] for short), "answer": "B" or full rubric steps, '
            '"keywords": ["kw1", "kw2"], "explanation": "rubric scoring points & trap warning", '
            '"source_ref": "仿自真题第X题 / 对应章节", "points": 10}]}'
            + ("\nWrite all fields in crisp Simplified Chinese." if zh else "")
        )
        user_prompt = (
            f"Course: {course['title']} | Target Questions: {question_count} | Duration: {duration_min} min\n"
            f"Past Exam Sources: {', '.join(source_labels)}\n\n"
            f"=== PAST EXAM CONTENT ===\n{combined_exam[:8000]}\n\n"
            f"=== STUDENT WEAK POINTS ===\n{wp_ctx}\n\n"
            f"=== STUDENT OPEN MISTAKES ===\n{rec_ctx}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2800)
            parsed = study_advanced._extract_json_block(reply.content)
            if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list) and parsed["questions"]:
                if isinstance(parsed.get("blueprint"), dict):
                    bp = parsed["blueprint"]
                    blueprint = {
                        "exam_style_summary": str(bp.get("exam_style_summary") or blueprint["exam_style_summary"]),
                        "sections": bp.get("sections") if isinstance(bp.get("sections"), list) and bp["sections"] else blueprint["sections"],
                        "high_freq_topics": [str(x) for x in (bp.get("high_freq_topics") or blueprint["high_freq_topics"])[:8]],
                        "common_traps": [str(x) for x in (bp.get("common_traps") or blueprint["common_traps"])[:6]],
                    }
                if parsed.get("title") and not exam_title:
                    sim_title = f"📄 {str(parsed['title']).strip()[:72]}"
                for idx, raw_q in enumerate(parsed["questions"][:question_count], start=1):
                    qtype = "mcq" if str(raw_q.get("type", "")).lower() == "mcq" and raw_q.get("options") else "short"
                    opts = [str(o) for o in (raw_q.get("options") or [])[:4]] if qtype == "mcq" else []
                    questions.append({
                        "id": f"q{idx}",
                        "type": qtype,
                        "topic": str(raw_q.get("topic") or blueprint["high_freq_topics"][0])[:100],
                        "prompt": str(raw_q.get("prompt") or "").strip(),
                        "options": opts,
                        "answer": str(raw_q.get("answer") or ("A" if qtype == "mcq" else "")).strip(),
                        "keywords": [str(k) for k in (raw_q.get("keywords") or [])[:6]],
                        "explanation": str(raw_q.get("explanation") or "").strip(),
                        "source_ref": str(raw_q.get("source_ref") or f"仿自：{source_labels[0]}")[:120],
                        "points": max(2, min(30, int(raw_q.get("points") or (10 if qtype == "mcq" else 15)))),
                    })
                questions = [q for q in questions if q["prompt"]]
                if questions:
                    generated_by = reply.model or client.model or "live-llm"
        except Exception:
            questions = []

    if not questions:
        # High-signal deterministic isomorphic simulated exam matching extracted topics & traps
        topics = blueprint["high_freq_topics"] or [course["title"]]
        is_math = bool(re.search(r"数分|数学分析|高数|微积分|极限|确界|积分|sup|inf|limit", course["title"] + combined_exam[:400], re.IGNORECASE))
        bank = [
            {
                "type": "mcq", "topic": topics[0], "points": 10,
                "prompt": "【仿真概念辨析】设非空实数集 $S \\subseteq \\mathbb{R}$ 有上界，下列命题中**一定成立**的是：",
                "options": [
                    "A. $S$ 一定存在最大数 $\\max S$",
                    "B. 对任意 $\\varepsilon > 0$，存在 $x_0 \\in S$ 使得 $x_0 > \\sup S - \\varepsilon$",
                    "C. 若 $S \\subseteq \\mathbb{Q}$，则 $\\sup S$ 必为有理数",
                    "D. 若 $S$ 为无限集，则 $\\sup S \\notin S$",
                ],
                "answer": "B",
                "keywords": ["上确界", "最小性", "ε"],
                "explanation": "A 反例 $(0,1)$；C 反例 $\\{r \\in \\mathbb{Q} : r^2 < 2\\}$ 上确界为 $\\sqrt{2} \\notin \\mathbb{Q}$；D 反例 $[0,1]$；B 是上确界的等价最小性刻画。",
                "source_ref": f"仿自：{source_labels[0]} · 概念选择题",
            },
            {
                "type": "mcq", "topic": topics[min(1, len(topics) - 1)], "points": 10,
                "prompt": "【仿真反例排查】若数列 $\\{a_n\\}$ 满足 $\\lim_{n\\to\\infty}(a_{n+1} - a_n) = 0$，则关于 $\\{a_n\\}$ 的敛散性判断正确的是：",
                "options": [
                    "A. 必定收敛",
                    "B. 必定有界",
                    "C. 不一定收敛，反例 $a_n = \\ln n$ 或调和级数部分和 $H_n$",
                    "D. 必定单调递增",
                ],
                "answer": "C",
                "keywords": ["反例", "柯西准则", "ln n"],
                "explanation": "相邻项差趋于 0 不是柯西列！典型反例 $a_n = \\sqrt{n}$ 或 $\\ln n$ 均发散至 $+\\infty$。",
                "source_ref": f"仿自：{source_labels[0]} · 极限辨析题",
            },
            {
                "type": "short", "topic": topics[0], "points": 20,
                "prompt": "【仿真定理证明】设非空数集 $A, B \\subseteq \\mathbb{R}$ 均有下界，定义 $A + B = \\{x+y \\mid x\\in A, y\\in B\\}$。请用 $\\varepsilon$-定义严格证明：$$\\inf(A+B) = \\inf A + \\inf B$$",
                "options": [],
                "answer": "两步踩分：① 下界性：对任意 $x\\in A, y\\in B$，有 $x\\ge\\inf A, y\\ge\\inf B$，相加得 $x+y\\ge\\inf A+\\inf B$；② 最大下界性：任给 $\\varepsilon>0$，存在 $x_0\\in A, y_0\\in B$ 使 $x_0<\\inf A+\\varepsilon/2, y_0<\\inf B+\\varepsilon/2$，相加得 $x_0+y_0<\\inf A+\\inf B+\\varepsilon$。",
                "keywords": ["下界", "ε/2", "最大下界", "存在"],
                "explanation": "阅卷核心踩分点：缺第二步 $\\varepsilon/2$ 构造扣一半分数！注意与 $\\sup(A+B)$ 的不等号方向正好相反。",
                "source_ref": f"仿自：{source_labels[0]} · 证明大题（变式：sup → inf）",
            },
            {
                "type": "short", "topic": topics[min(2, len(topics) - 1)], "points": 20,
                "prompt": "【仿真计算与推导】设 $x_1 = 1$，$x_{n+1} = \\sqrt{2 + x_n}$。请证明数列 $\\{x_n\\}$ 收敛，并求其极限 $\\lim_{n\\to\\infty} x_n$。",
                "options": [],
                "answer": "① 数学归纳法证有上界 $x_n < 2$；② 证单调递增（$x_{n+1}^2 - x_n^2 = (2-x_n)(1+x_n) > 0$）；③ 由单调有界定理极限 $L$ 存在，代入 $L = \\sqrt{2+L}$ 且 $L>0$ 解得 $L=2$。",
                "keywords": ["单调递增", "有界", "归纳法", "2"],
                "explanation": "高频丢分点：不先证明极限存在就直接对递推式两边取极限解方程，直接扣去一大半步骤分！",
                "source_ref": f"仿自：{source_labels[0]} · 递推数列压轴题",
            },
        ] if is_math else [
            {
                "type": "mcq", "topic": topics[0], "points": 10,
                "prompt": f"【仿真真题变式】在《{course['title']}》考查「{topics[0]}」时，以下哪种做法最符合阅卷踩分标准？",
                "options": [
                    "A. 先逐条写出定理或模型的成立前提与边界条件，再展开推导",
                    "B. 跳过适用条件直接背诵最终公式代入",
                    "C. 忽略特殊边界与反例情况",
                    "D. 只给结论不写关键中间步骤",
                ],
                "answer": "A",
                "keywords": ["前提", "边界", "步骤"],
                "explanation": "历年考试丢分重灾区是忽略成立前提和边界条件。",
                "source_ref": f"仿自：{source_labels[0]}",
            },
            {
                "type": "short", "topic": topics[min(1, len(topics) - 1)], "points": 20,
                "prompt": f"【仿真综合分析题】结合课程核心章节「{topics[min(1, len(topics) - 1)]}」，请写出标准解题框架、至少 1 个边界反例以及考场验算方法。",
                "options": [],
                "answer": "明确前提假设 → 写出核心推导/计算主步骤 → 给出破坏前提的反例 → 验算量纲与极端边界。",
                "keywords": ["前提", "推导", "反例", "验算"],
                "explanation": "覆盖前提、步骤、反例和验算四大踩分维度。",
                "source_ref": f"仿自：{source_labels[0]}",
            },
        ]
        for idx in range(question_count):
            tpl = dict(bank[idx % len(bank)])
            tpl["id"] = f"q{idx + 1}"
            if idx >= len(bank):
                t_extra = topics[idx % len(topics)]
                tpl["topic"] = t_extra
                tpl["prompt"] = f"【仿真综合变式 #{idx + 1}】围绕「{t_extra}」，请先判断核心定理能否直接应用，再给出完整推导步骤与边界验证。"
            questions.append(tpl)

    # Save directly as a live gradable Mock Quiz in SQLite so the user can take it, get graded, and log mistakes!
    saved_quiz = store.create_mock_quiz(
        workspace_id,
        title=sim_title,
        focus=f"历年真题仿真（{', '.join(source_labels[:2])}）",
        questions=questions,
        generated_by=generated_by,
    )
    paper_md, answer_md = _format_exam_papers(sim_title, blueprint, questions, duration_min)
    # Also save the printable exam paper & rubric as a Smart Note for 1-click A4 PDF / Overleaf / Obsidian export!
    store.save_course_note(
        workspace_id,
        title=f"{sim_title}（试题+解析）",
        markdown=paper_md + "\n\n---\n\n" + answer_md,
        focus="历年真题仿真模拟",
        sources_count=len(source_labels),
        mistakes_count=len(records),
        questions_count=len(questions),
        generated_by=generated_by,
    )

    return {
        "quiz": saved_quiz,
        "blueprint": blueprint,
        "duration_min": duration_min,
        "question_paper_markdown": paper_md,
        "answer_key_markdown": answer_md,
        "saved_past_exam_material_id": saved_past_id,
        "source_labels": source_labels,
        "generated_by": generated_by,
        "latency_ms": round(1000 * (monotonic() - started)),
    }


# =========================================================================
# 2. Chapter Deep Summary & Interactive Mastery Review (+ Feynman Check!)
# =========================================================================

def generate_chapter_review(
    store,
    workspace_id: str,
    *,
    material_id: str | None = None,
    chapter_title: str | None = None,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Generate a structured Chapter Summary + Key Formulas + Pitfalls + Interactive Review Checklist."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=True)
    target = next((m for m in materials if m["material_id"] == material_id), None) if material_id else None
    if target is None and materials:
        target = next((m for m in materials if m["kind"] == "textbook"), materials[0])

    raw_title = (chapter_title or "").strip() or (target["title"] if target else course["title"])
    clean_chapter = re.sub(r"^.*?\s*[·•]\s*", "", raw_title).strip() or raw_title
    mat_text = (target.get("content_text") or "")[:3600] if target else ""
    sub_pills = study_ecosystem._extract_subsection_pills(mat_text)

    # Pull chapter-relevant mistakes & pre-class preview blind spots!
    records = store.list_assessment_records(workspace_id)
    previews = store.list_course_previews(workspace_id)
    chap_toks = study_notebook._tokens(clean_chapter + " " + " ".join(sub_pills))
    chap_gaps = [
        g for pv in previews
        if (target and pv.get("material_id") == target["material_id"]) or (chap_toks & study_notebook._tokens(pv.get("topic", "")))
        for g in (pv.get("preview_gaps") or [])
    ]
    chap_recs = [
        r for r in records
        if chap_toks & study_notebook._tokens(r["topic"] + " " + r["mistake_summary"])
    ][:5]

    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + clean_chapter)
    summary_md = ""
    key_formulas: list[dict] = []
    pitfalls: list[str] = []
    checklist: list[dict] = []
    generated_by = "offline"

    if client is not None:
        gap_ctx = "\n".join(f"- 预习盲区「{g.get('step')}」: {g.get('explanation', '')[:120]}" for g in chap_gaps[:4]) or "- 暂无"
        rec_ctx = "\n".join(f"- 错题「{r['topic']}」: {r['mistake_summary'][:120]} (订正: {r.get('correction_note') or ''})" for r in chap_recs[:4]) or "- 暂无"
        sys_prompt = (
            "You are a distinguished university professor building a high-yield Chapter Summary & Interactive Review Card.\n"
            "Wrap ALL mathematical formulas in `$...$` or `$$...$$`. Escape backslashes properly in JSON.\n"
            "Return STRICT JSON ONLY:\n"
            '{"summary_markdown": "crisp Markdown summary with ## 核心逻辑主线, ## 定理依赖与证明套路, ## 典型例题方法", '
            '"key_formulas": [{"name": "formula/theorem name", "latex": "$...$", "condition": "exact hypothesis/when to use"}], '
            '"pitfalls": ["high-frequency exam trap 1", "trap 2", "trap 3"], '
            '"checklist": [{"id": "k1", "text": "actionable active-recall check (e.g. 能独立写出...并举反例)", "done": false}]}'
            + ("\nWrite all fields in crisp Simplified Chinese. Include 4-6 checklist items and 3-5 key formulas." if zh else "\nWrite in clear English with 4-6 checklist items.")
        )
        user_prompt = (
            f"Course: {course['title']} | Chapter: {clean_chapter}\n"
            f"Subsections: {', '.join(sub_pills) or 'General'}\n\n"
            f"=== CHAPTER CONTENT ===\n{mat_text or '(No extracted text yet — use textbook syllabus structure)'}\n\n"
            f"=== STUDENT'S PREVIEW BLIND SPOTS IN THIS CHAPTER ===\n{gap_ctx}\n\n"
            f"=== STUDENT'S RECORDED MISTAKES ===\n{rec_ctx}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2200)
            parsed = study_advanced._extract_json_block(reply.content)
            if isinstance(parsed, dict) and str(parsed.get("summary_markdown") or "").strip():
                summary_md = str(parsed["summary_markdown"]).strip()
                key_formulas = [
                    {"name": str(f.get("name") or ""), "latex": str(f.get("latex") or ""), "condition": str(f.get("condition") or "")}
                    for f in (parsed.get("key_formulas") or [])[:6] if isinstance(f, dict) and f.get("name")
                ]
                pitfalls = [str(p).strip() for p in (parsed.get("pitfalls") or [])[:6] if str(p).strip()]
                checklist = [
                    {"id": str(c.get("id") or f"k{i}"), "text": str(c.get("text") or "").strip(), "done": False}
                    for i, c in enumerate((parsed.get("checklist") or [])[:7], start=1)
                    if isinstance(c, dict) and str(c.get("text") or "").strip()
                ]
                generated_by = reply.model or client.model or "live-llm"
        except Exception:
            summary_md = ""

    if not summary_md:
        sub_md = "\n".join(f"- **{sp}**" for sp in sub_pills) if sub_pills else f"- **{clean_chapter}** 核心定义、定理与典型例题"
        summary_md = (
            f"## 1. 本章核心知识主线\n{sub_md}\n\n"
            f"## 2. 定理依赖与复习路径\n"
            f"- 先把本章每一个**核心定义**写成「符号语言 + 几何/生活直觉」两套版本，再逐一检查**去掉一个前提会出现什么反例**。\n"
            f"- 证明题复习坚持「草稿纸逆向拆步 → 卷面正向写满两步」，重点覆盖本章出现的预习盲区与作业错题。\n"
        )
        is_analysis = bool(re.search(r"实数|确界|极限|连续|导数|积分|数分|数学分析", clean_chapter + course["title"]))
        key_formulas = (
            [
                {"name": "上确界 $\\varepsilon$-刻画", "latex": r"$\beta=\sup S \iff (\forall x\in S, x\le \beta) \land (\forall\varepsilon>0,\exists x_0\in S, x_0>\beta-\varepsilon)$", "condition": "$S\\subseteq\\mathbb{R}$ 非空有上界"},
                {"name": "确界原理（实数完备性）", "latex": r"$\text{非空有上(下)界实数集必有上(下)确界}$", "condition": "在 $\\mathbb{R}$ 上成立，在 $\\mathbb{Q}$ 上失效"},
                {"name": "点集和上确界性质", "latex": r"$\sup(A+B) = \sup A + \sup B$", "condition": "$A,B$ 非空有上界（证明需拆 $\\varepsilon/2$）"},
            ] if is_analysis else [
                {"name": f"{clean_chapter} 核心定义与公式", "latex": "对照教材原页核对符号与定义域", "condition": "先核对成立前提与边界条件"},
            ]
        )
        pitfalls = [
            *(f"【课前预习盲区】{g.get('step')}：{g.get('explanation', '')[:90]}" for g in chap_gaps[:3]),
            *(f"【过往错题】{r['topic']}：{r.get('root_cause') or r['mistake_summary'][:80]}" for r in chap_recs[:2]),
            "把有上界等同于有最大数（牢记反例 $(0,1)$）或证明题漏掉第二步最小性/充分性。",
        ][:5]
        checklist = [
            {"id": "k1", "text": f"合上书能用自己的话讲清《{clean_chapter}》为什么要引入核心定义", "done": False},
            {"id": "k2", "text": "能默写本章 3 个核心公式/定理及其全部成立前提（不漏非空/有界/闭区间）", "done": False},
            {"id": "k3", "text": "能举出至少 2 个经典反例说明去掉条件后结论为何失效", "done": False},
            {"id": "k4", "text": "已重新独立推演一遍本章记录的全部预习盲区与错题", "done": False},
        ]

    return store.create_chapter_review(
        workspace_id,
        material_id=target["material_id"] if target else None,
        chapter_title=clean_chapter,
        summary_markdown=summary_md,
        key_formulas=key_formulas,
        pitfalls=pitfalls,
        checklist=checklist,
        generated_by=generated_by,
    )


def evaluate_chapter_feynman_recall(
    store,
    workspace_id: str,
    review_id: str,
    *,
    attempt: str,
    checklist: list[dict] | None = None,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Update interactive chapter checklist progress & optionally grade student's Feynman recall attempt!"""
    existing = store.get_chapter_review(review_id)
    if not existing or existing["workspace_id"] != workspace_id:
        raise LookupError("Chapter review not found.")

    clean_attempt = (attempt or "").strip()
    feedback = existing.get("feynman_feedback") or ""

    if clean_attempt:
        if client is not None:
            try:
                if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 45:
                    client.timeout = 45
                reply = client.chat([
                    {"role": "system", "content": (
                        "You are a sharp university tutor evaluating a student's 30-second Feynman recall of a textbook chapter. "
                        "Give a crisp 3-bullet critique in Simplified Chinese (or English if student wrote English) with KaTeX math (`$...$`): "
                        "1) ✅ 讲对的核心点, 2) ⚠️ 漏掉的关键前提/公式/反例, 3) 🎯 一句考前速记口诀。"
                    )},
                    {"role": "user", "content": (
                        f"Chapter: {existing['chapter_title']}\n"
                        f"Reference Summary: {existing['summary_markdown'][:1200]}\n"
                        f"Known Pitfalls: {', '.join(existing.get('pitfalls') or [])}\n\n"
                        f"Student's Feynman Recall:\n{clean_attempt}"
                    )},
                ], max_tokens=700)
                if reply.content and reply.content.strip():
                    feedback = re.sub(r"<think>[\s\S]*?</think>\s*", "", reply.content, flags=re.IGNORECASE).strip()
            except Exception:
                feedback = ""
        if not feedback or feedback == existing.get("feynman_feedback"):
            # Crisp deterministic Feynman rubric feedback
            ref_toks = study_notebook._tokens(existing["summary_markdown"] + " " + " ".join(existing.get("pitfalls") or []))
            att_toks = study_notebook._tokens(clean_attempt)
            overlap = len(ref_toks & att_toks)
            has_cond = any(k in clean_attempt for k in ("前提", "条件", "反例", "ε", "epsilon", "非空", "有界", "连续", "if", "when"))
            score_label = "🌟 掌握扎实" if (len(clean_attempt) >= 45 and overlap >= 3 and has_cond) else "🟡 骨架基本正确，建议补齐前提与反例"
            feedback = (
                f"**费曼复述体检：{score_label}**\n"
                f"- ✅ 已抓住本章关键词覆盖（命中 {overlap} 个核心词，复述字数 {len(clean_attempt)} 字）。\n"
                f"- ⚠️ {'你已经注意到了定理前提/反例，很棒！' if has_cond else '你的复述里还缺少显式的「成立前提条件」或「经典反例」，阅卷最容易在这里扣步骤分。'}\n"
                f"- 🎯 建议顺手勾选上方已完成项，再回错题本把本章漏点过一遍。"
            )

    updated = store.update_chapter_review(
        workspace_id, review_id,
        checklist=checklist,
        feynman_attempt=clean_attempt if clean_attempt else None,
        feynman_feedback=feedback if clean_attempt else None,
    )
    return {"review": updated}


# =========================================================================
# 3. Syllabus Import -> Full-Semester Week-by-Week Study Plan + .ics Export
# =========================================================================

def _parse_syllabus_weeks_deterministic(syllabus_text: str, materials: list[dict], total_weeks: int) -> tuple[list[dict], list[dict]]:
    """Extract weekly syllabus rows from pasted/uploaded syllabus text or chapter bookmarks."""
    weeks: list[dict] = []
    milestones: list[dict] = []
    seen_wk: set[int] = set()

    # Match patterns like "第1周：实数集与函数", "Week 2 - Limits", "W3: Continuity"
    wk_re = re.compile(r"(?:第\s*(\d{1,2})\s*周|Week\s*(\d{1,2})|W(\d{1,2}))\s*[:：\-—·\s]+([^\n]{2,90})", re.IGNORECASE)
    for ln in (syllabus_text or "").splitlines():
        m = wk_re.search(ln)
        if not m:
            continue
        wn = int(m.group(1) or m.group(2) or m.group(3))
        if wn < 1 or wn > 24 or wn in seen_wk:
            continue
        seen_wk.add(wn)
        topic = m.group(4).strip()
        is_exam = bool(re.search(r"期中|期末|考试|测验|midterm|final|exam|quiz", topic, re.IGNORECASE))
        badge = "🔥 考试周" if is_exam else ("📝 作业节点" if re.search(r"作业|习题|hw|lab|大作业", topic, re.IGNORECASE) else "📖 常规推进")
        if is_exam:
            milestones.append({"week": wn, "label": topic[:48], "kind": "exam"})
        weeks.append({
            "week": wn,
            "topic": topic[:72],
            "chapter_ref": topic[:40],
            "milestone": badge,
            "tasks": [
                {"id": f"w{wn}_t1", "text": f"课前 10 分钟预习：{topic[:32]}", "done": False},
                {"id": f"w{wn}_t2", "text": "课后完成作业并拍错题入库", "done": False},
                {"id": f"w{wn}_t3", "text": "周末章节回顾 + 费曼 30 秒复述", "done": False},
            ],
        })

    weeks.sort(key=lambda w: w["week"])
    if len(weeks) >= 3:
        return weeks[:20], milestones

    # Fallback: evenly distribute uploaded textbook chapters across total_weeks + add Midterm & Final weeks!
    tb_mats = sorted(
        [m for m in materials if m["kind"] in ("textbook", "teacher_notes", "slides")],
        key=lambda m: (study_ecosystem._parse_chapter_order(m["title"]), m.get("page_start") or 9999),
    )
    n_wks = max(4, min(20, int(total_weeks or 16)))
    mid_wk = max(2, n_wks // 2)
    weeks = []
    milestones = [
        {"week": mid_wk, "label": "期中复习与往年真题仿真模考", "kind": "exam"},
        {"week": n_wks, "label": "期末总复习、A4 速背卡与全真模拟", "kind": "exam"},
    ]
    study_slots = [w for w in range(1, n_wks + 1) if w not in (mid_wk, n_wks)]
    for idx, wn in enumerate(range(1, n_wks + 1)):
        if wn == mid_wk:
            weeks.append({
                "week": wn,
                "topic": "期中阶段总复盘 & 历年真题仿真模考",
                "chapter_ref": "前半学期全部章节",
                "milestone": "🔥 期中节点",
                "tasks": [
                    {"id": f"w{wn}_t1", "text": "完成前半学期章节回顾清单清零", "done": False},
                    {"id": f"w{wn}_t2", "text": "导入往年期中真题并限时做 1 套仿真模拟卷", "done": False},
                    {"id": f"w{wn}_t3", "text": "清空艾宾浩斯到期错题并导出 Anki 刷卡", "done": False},
                ],
            })
        elif wn == n_wks:
            weeks.append({
                "week": wn,
                "topic": "期末倒计时冲刺 & A4 速背卡终极模考",
                "chapter_ref": "全书核心定理与高频压轴题",
                "milestone": "🎯 期末决战",
                "tasks": [
                    {"id": f"w{wn}_t1", "text": "生成期末倒计时冲刺计划并编译可打印 A4 PDF", "done": False},
                    {"id": f"w{wn}_t2", "text": "限时完成 2 套历年期末仿真模拟卷", "done": False},
                    {"id": f"w{wn}_t3", "text": "用 Anki 闪卡与章节自检清单过一遍全书核心定理与避坑点", "done": False},
                ],
            })
        else:
            slot_i = study_slots.index(wn)
            if tb_mats:
                mat = tb_mats[min(len(tb_mats) - 1, int(slot_i * len(tb_mats) / max(1, len(study_slots))))]
                ch_lbl = re.sub(r"^.*?\s*[·•]\s*", "", mat["title"]).strip() or mat["title"]
                span = f" (PDF p.{mat['page_start']}-{mat['page_end']})" if (mat.get("page_start") and mat.get("page_end")) else ""
            else:
                ch_lbl = f"第 {wn} 周核心专题与例题演练"
                span = ""
            weeks.append({
                "week": wn,
                "topic": f"{ch_lbl}{span}"[:72],
                "chapter_ref": ch_lbl[:40],
                "milestone": "📖 常规推进",
                "tasks": [
                    {"id": f"w{wn}_t1", "text": f"课前 10 分钟预习《{ch_lbl[:24]}》并排查盲区", "done": False},
                    {"id": f"w{wn}_t2", "text": "整理本周手写笔记转 LaTeX 并拍错题入库", "done": False},
                    {"id": f"w{wn}_t3", "text": f"周末完成《{ch_lbl[:24]}》章节回顾自检", "done": False},
                ],
            })
    return weeks, milestones


def generate_semester_study_plan(
    store,
    workspace_id: str,
    *,
    syllabus_text: str = "",
    uploaded_filename: str | None = None,
    uploaded_base64: str | None = None,
    total_weeks: int = 16,
    weekly_hours: int = 6,
    target_goal: str = "",
    save_syllabus_to_vault: bool = True,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Import a course syllabus (file/paste/vault) and generate an interactive Week-by-Week Study Plan!"""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    total_weeks = max(4, min(20, int(total_weeks or 16)))
    weekly_hours = max(2, min(40, int(weekly_hours or 6)))
    materials = store.list_materials(workspace_id, include_text=True)

    raw_syl = (syllabus_text or "").strip()
    saved_syl_id = None
    if uploaded_base64 and uploaded_filename:
        raw_bytes = study_notebook.decode_base64_file(uploaded_base64)
        ext_txt, pages = study_notebook.extract_file_text(uploaded_filename, raw_bytes)
        raw_syl = (raw_syl + "\n\n" + ext_txt).strip()
        if save_syllabus_to_vault and ext_txt.strip():
            mat = store.upsert_material_by_title(
                workspace_id, kind="syllabus",
                title=f"课程大纲 · {uploaded_filename.rsplit('.', 1)[0][:34]}",
                filename=uploaded_filename, content_text=ext_txt,
                topics=study_notebook.extract_topics(ext_txt, title=uploaded_filename),
                page_count=pages,
            )
            saved_syl_id = mat["material_id"]
    elif raw_syl and save_syllabus_to_vault and len(raw_syl) >= 40:
        mat = store.upsert_material_by_title(
            workspace_id, kind="syllabus",
            title=f"导入课程大纲 · {course['title'][:26]}",
            filename="imported_syllabus.md", content_text=raw_syl,
            topics=study_notebook.extract_topics(raw_syl, title=course["title"]),
            page_count=1,
        )
        saved_syl_id = mat["material_id"]

    if not raw_syl:
        syl_mats = [m for m in materials if m["kind"] == "syllabus"]
        raw_syl = "\n\n".join((m.get("content_text") or "")[:3000] for m in syl_mats[:2]) or (course.get("syllabus_text") or "")

    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + raw_syl[:300])
    weeks, milestones = _parse_syllabus_weeks_deterministic(raw_syl, materials, total_weeks)
    plan_title = f"📅 {course['title'][:20]} · {total_weeks} 周全学期学习规划" if zh else f"📅 {course['title'][:22]} · {total_weeks}-Week Study Plan"
    generated_by = "offline"

    if client is not None and (raw_syl or materials):
        mat_outline = "\n".join(f"- [{m['kind']}] {m['title']} ({m.get('page_count', 1)}p)" for m in materials[:16]) or "- 无"
        sys_prompt = (
            "You are a top university academic advisor turning a course syllabus + textbook chapters into a concrete Week-by-Week Semester Study Plan.\n"
            f"Produce a {total_weeks}-week roadmap (or exact week count specified in the syllabus, up to 16 weeks) budgeting {weekly_hours} hours/week.\n"
            "Every week MUST have 3 concrete, checkable study tasks tying into: Pre-Class Preview, Homework/Mistake Logging, and Chapter Review / Exam Prep.\n"
            "Return STRICT JSON ONLY:\n"
            '{"title": "short plan title", '
            '"milestones": [{"week": 8, "label": "Midterm Exam", "kind": "exam"|"project"}], '
            '"weeks": [{"week": 1, "topic": "week core topic", "chapter_ref": "matching chapter name", '
            '"milestone": "📖 常规推进"|"📝 作业节点"|"🔥 期中节点"|"🎯 期末决战", '
            '"tasks": [{"id": "w1_t1", "text": "task 1", "done": false}, {"id": "w1_t2", "text": "task 2", "done": false}, {"id": "w1_t3", "text": "task 3", "done": false}]}]}'
            + ("\nWrite all text in crisp Simplified Chinese." if zh else "")
        )
        user_prompt = (
            f"Course: {course['title']} | Weeks: {total_weeks} | Weekly Budget: {weekly_hours}h | Goal: {target_goal or '高分拿 A / 扎实掌握'}\n\n"
            f"=== IMPORTED SYLLABUS ===\n{raw_syl[:5500] or '(Infer clean semester progression from uploaded chapters below)'}\n\n"
            f"=== UPLOADED MATERIALS ===\n{mat_outline}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2800)
            parsed = study_advanced._extract_json_block(reply.content)
            if isinstance(parsed, dict) and isinstance(parsed.get("weeks"), list) and len(parsed["weeks"]) >= 3:
                clean_weeks = []
                for idx, w in enumerate(parsed["weeks"][:20], start=1):
                    if not isinstance(w, dict) or not str(w.get("topic") or "").strip():
                        continue
                    wn = int(w.get("week") or idx)
                    tasks = [
                        {"id": str(t.get("id") or f"w{wn}_t{j}"), "text": str(t.get("text") or "").strip(), "done": False}
                        for j, t in enumerate((w.get("tasks") or [])[:4], start=1)
                        if isinstance(t, dict) and str(t.get("text") or "").strip()
                    ]
                    if not tasks:
                        tasks = [{"id": f"w{wn}_t1", "text": f"预习并回顾：{str(w['topic'])[:32]}", "done": False}]
                    clean_weeks.append({
                        "week": wn,
                        "topic": str(w["topic"]).strip()[:80],
                        "chapter_ref": str(w.get("chapter_ref") or w["topic"]).strip()[:48],
                        "milestone": str(w.get("milestone") or "📖 常规推进").strip()[:24],
                        "tasks": tasks,
                    })
                if clean_weeks:
                    weeks = clean_weeks
                    if isinstance(parsed.get("milestones"), list):
                        milestones = [
                            {"week": int(ms.get("week") or 1), "label": str(ms.get("label") or "")[:60], "kind": str(ms.get("kind") or "exam")}
                            for ms in parsed["milestones"][:8] if isinstance(ms, dict) and ms.get("label")
                        ]
                    if parsed.get("title"):
                        plan_title = f"📅 {str(parsed['title']).strip()[:68]}"
                    generated_by = reply.model or client.model or "live-llm"
        except Exception:
            pass

    saved = store.create_semester_plan(
        workspace_id,
        title=plan_title,
        syllabus_source=raw_syl[:8000],
        total_weeks=len(weeks),
        weekly_hours=weekly_hours,
        weeks=weeks,
        milestones=milestones,
        generated_by=generated_by,
    )
    return {
        "plan": saved,
        "saved_syllabus_material_id": saved_syl_id,
        "generated_by": generated_by,
    }


def export_semester_plan_ics(plan: dict, course_title: str, start_date_str: str | None = None) -> dict:
    """Export a semester study plan as a standard RFC-5545 `.ics` calendar for Apple/Google/Outlook/Feishu!"""
    try:
        base_day = date.fromisoformat(start_date_str) if start_date_str else date.today()
    except ValueError:
        base_day = date.today()
    # Align to Monday of that week
    monday = base_day - timedelta(days=base_day.weekday())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _esc(s: str) -> str:
        return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SyllabusGuard//Semester Study Planner//CN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_esc(course_title + ' 学习规划')}",
    ]
    for w in (plan.get("weeks") or []):
        wn = max(1, int(w.get("week") or 1))
        d0 = monday + timedelta(days=(wn - 1) * 7)
        d1 = d0 + timedelta(days=1)
        tasks_desc = "\\n".join(f"- {t.get('text', '')}" for t in (w.get("tasks") or []))
        summary = f"[{course_title[:14]}] 第{wn}周 {w.get('milestone', '')}：{w.get('topic', '')}"
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:sg-{plan['plan_id'][:10]}-w{wn}@syllabusguard.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{d0.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{d1.strftime('%Y%m%d')}",
            f"SUMMARY:{_esc(summary)}",
            f"DESCRIPTION:{_esc(tasks_desc)}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    slug = study_ecosystem._safe_filename(course_title, "Course")
    return {
        "filename": f"{slug}_Semester_Plan.ics",
        "events_count": len(plan.get("weeks") or []),
        "ics_content": "\r\n".join(lines) + "\r\n",
    }
