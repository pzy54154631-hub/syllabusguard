"""Advanced Course Study OS engines:
1. Real-time auto-updating & user-editable Personal Learning Profile
2. Mock Quiz generator + grader with closed-loop learning feedback
3. Multi-party handwritten notes cross-checking & LaTeX converter."""
from __future__ import annotations

import base64
from collections import Counter
import json
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4

from . import study_notebook
from .llm_client import ProviderError

MAX_HANDWRITING_PAGES = 120
MAX_LOCAL_HANDWRITING_PAGES = 200
CLOUD_VISION_BATCH_PAGES = 4
SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
MAX_CHAT_PHOTOS = 3
MAX_CHAT_PHOTO_BYTES = 20 * 1024 * 1024


def _extract_json_block(text: str) -> dict | None:
    """Safely pull the first valid JSON object out of a model reply (handling <think> and ```json fences)."""
    if not text:
        return None
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start:end + 1]
    for candidate in (cleaned, re.sub(r'\\(?![\"\\/bfnrtu])', r'\\\\', cleaned)):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            continue
    return None


# =========================================================================
# 1. Real-Time Auto-Updating & User-Editable Personal Learning Profile
# =========================================================================

def sync_personal_profile(store, workspace_id: str) -> dict | None:
    """Recompute agent-detected weak/mastered points from all live course events while
    preserving every user-authored weak point and personal markdown note."""
    course = store.get_workspace(workspace_id)
    if course is None:
        return None

    existing = store.get_course_profile(workspace_id)
    existing_weak = list(existing["weak_points"]) if existing else []
    user_weak = [w for w in existing_weak if w.get("source") == "user"]
    # Keep user notes attached to agent-detected topics so edits are never lost.
    prior_notes_by_topic = {
        (w.get("topic") or "").strip().lower(): w
        for w in existing_weak if w.get("source") != "user"
    }

    materials = store.list_materials(workspace_id, include_text=False)
    records = store.list_assessment_records(workspace_id)
    qa_turns = store.list_study_qa(workspace_id, limit=80)
    quizzes = store.list_mock_quizzes(workspace_id)
    previews = store.list_course_previews(workspace_id)[:8]

    weak_stats = study_notebook.compute_weak_topics(records)
    agent_weak: list[dict] = []
    seen_topics: set[str] = {w.get("topic", "").strip().lower() for w in user_weak}

    for entry in weak_stats:
        topic = entry["topic"]
        key = topic.lower()
        if entry["open"] <= 0 or key in seen_topics:
            continue
        seen_topics.add(key)
        severity = "high" if (entry["exam_hits"] > 0 or entry["open"] >= 2) else "medium"
        matching = [r for r in records if (r.get("topic") or "").strip().lower() == key and r["status"] != "mastered"]
        auto_note = "; ".join(f"{r['title']}: {r['mistake_summary'][:70]}" for r in matching[:2])
        prev = prior_notes_by_topic.get(key)
        agent_weak.append({
            "id": prev["id"] if prev and prev.get("id") else f"ag_{uuid4().hex[:8]}",
            "topic": topic,
            "severity": prev.get("severity", severity) if (prev and prev.get("user_locked")) else severity,
            "source": "agent",
            "open_count": entry["open"],
            "exam_hits": entry["exam_hits"],
            "note": (prev.get("note") if (prev and prev.get("user_locked")) else auto_note),
            "status": "open",
        })

    # Also capture missed topics from graded mock quizzes if not already listed
    for quiz in quizzes[:6]:
        if quiz.get("status") != "graded" or not quiz.get("grading"):
            continue
        for item in quiz["grading"].get("items", []):
            if item.get("correct"):
                continue
            topic = (item.get("topic") or "").strip()
            if not topic or topic.lower() in seen_topics:
                continue
            seen_topics.add(topic.lower())
            agent_weak.append({
                "id": f"mq_{uuid4().hex[:8]}",
                "topic": topic,
                "severity": "medium",
                "source": "agent",
                "open_count": 1,
                "exam_hits": 0,
                "note": f"Mock 小测《{quiz['title']}》未完全掌握：{item.get('feedback', '')[:80]}",
                "status": "open",
            })

    # Also capture active Pre-Class Preview gaps (preview_gaps -> Personal Profile & Post-Class Socratic Tutor loop!)
    for prev in previews[:6]:
        for gap in (prev.get("preview_gaps") or [])[:4]:
            topic = (gap.get("topic") or gap.get("step") or "").strip()
            if not topic or topic.lower() in seen_topics:
                continue
            seen_topics.add(topic.lower())
            p_hint = f"纸书p.{gap['book_page']}/PDF p.{gap['pdf_page']}" if gap.get("book_page") else ""
            agent_weak.append({
                "id": f"pg_{prev['preview_id'][-4:]}_{gap.get('check_id') or uuid4().hex[:4]}",
                "topic": topic,
                "severity": "high",
                "source": "agent",
                "open_count": 1,
                "exam_hits": 0,
                "note": f"【课前预习盲区 {p_hint}】卡在「{gap.get('step') or topic}」：{(gap.get('explanation') or '')[:140]}",
                "status": "open",
            })

    # Mastered points from resolved records + aced quiz topics
    mastered_set: list[str] = []
    seen_mastered: set[str] = set()
    for entry in weak_stats:
        if entry["open"] == 0 and entry["mastered"] > 0:
            t = entry["topic"]
            if t.lower() not in seen_mastered:
                seen_mastered.add(t.lower())
                mastered_set.append(t)
    for quiz in quizzes[:6]:
        if quiz.get("status") != "graded" or not quiz.get("grading"):
            continue
        for item in quiz["grading"].get("items", []):
            if item.get("correct"):
                t = (item.get("topic") or "").strip()
                if t and t.lower() not in seen_topics and t.lower() not in seen_mastered:
                    seen_mastered.add(t.lower())
                    mastered_set.append(t)

    combined_weak = user_weak + agent_weak
    graded_quizzes = [q for q in quizzes if q.get("status") == "graded"]
    user_qs = [t for t in qa_turns if t["role"] == "user"]

    top_focus = "、".join(w["topic"] for w in combined_weak[:4]) or "暂无明显薄弱项"
    latest_quiz_txt = ""
    if graded_quizzes:
        lq = graded_quizzes[0]
        latest_quiz_txt = f"；最近 Mock 小测得分 {lq['score_earned']:.1f}/{lq['score_total']:.1f}"
    agent_summary = (
        f"实时档案 · 已索引 {len(materials)} 份资料 · 累计 {len(user_qs)} 条提问 · "
        f"当前重点薄弱点（{len(combined_weak)} 项）：{top_focus}"
        f"{latest_quiz_txt} · 已攻克 {len(mastered_set)} 项。"
    )

    starter_doc = None
    if not existing or not (existing.get("personal_doc") or "").strip():
        starter_doc = (
            f"# {course['title']} · 我的个人学习档案\n\n"
            "## 我的阶段目标与备忘\n"
            "- 这里完全由你自由修改：可以写你的目标分数、考前时间安排、老师口头划的重点，或自己觉得还不稳的章节。\n"
            "- 每次苏格拉底对话、Mock 小测出题、智能学习笔记都会实时读取这份文档和上面的薄弱点列表。\n"
        )

    return store.upsert_course_profile(
        workspace_id,
        personal_doc=starter_doc if starter_doc is not None else None,
        weak_points=combined_weak,
        mastered_points=mastered_set[:20],
        agent_summary=agent_summary,
        auto_updated=True,
    )


def format_profile_for_prompt(profile: dict | None) -> str:
    if not profile:
        return ""
    lines = ["=== Student's Live Personal Learning Profile (Agent + User Maintained) ==="]
    if profile.get("agent_summary"):
        lines.append(profile["agent_summary"])
    weak = profile.get("weak_points") or []
    if weak:
        lines.append("Weak points (prioritize these!):")
        for w in weak[:10]:
            src = "User-flagged" if w.get("source") == "user" else "Agent-detected"
            note = f" — {w['note']}" if w.get("note") else ""
            lines.append(f"- [{src} · {w.get('severity', 'medium')}] {w['topic']}{note}")
    mastered = profile.get("mastered_points") or []
    if mastered:
        lines.append("Already mastered topics: " + ", ".join(mastered[:10]))
    pdoc = (profile.get("personal_doc") or "").strip()
    if pdoc:
        lines.append("Student's personal notes & goals:\n" + pdoc[:1200])
    return "\n".join(lines)


# =========================================================================
# 2. Mock Quiz Engine + Closed-Loop Learning Feedback
# =========================================================================

def _offline_mock_questions(course: dict, materials: list[dict], weak_points: list[dict],
                            count: int, ui_language: str) -> list[dict]:
    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course.get("title", ""))
    questions: list[dict] = []

    for idx, wp in enumerate(weak_points[:max(1, count // 2)], start=1):
        topic = wp["topic"]
        note = wp.get("note") or ""
        if zh:
            questions.append({
                "id": f"q{len(questions) + 1}",
                "type": "short",
                "topic": topic,
                "prompt": f"【薄弱点专项】针对「{topic}」，请用自己的话写出核心定义/充要条件，并说明最容易踩的一个前提坑及检验方法。",
                "options": [],
                "answer": f"需准确写出 {topic} 的核心定义、适用前提以及避坑检验步骤。" + (f" 参考历史错因：{note}" if note else ""),
                "keywords": [topic[:10], "前提", "定义", "条件", "检验"],
                "explanation": f"围绕「{topic}」，解题前必须先核对前提条件与不等号/条件方向。" + (f"（关联记录：{note}）" if note else ""),
                "source_ref": "个人学习档案薄弱点",
                "points": 2,
            })
        else:
            questions.append({
                "id": f"q{len(questions) + 1}",
                "type": "short",
                "topic": topic,
                "prompt": f"[Weak-Point Drill] For '{topic}', state the core definition/conditions and describe one common trap plus how to verify you avoided it.",
                "options": [],
                "answer": f"State the exact definition, assumptions, and verification check for {topic}.",
                "keywords": [topic[:12], "assumption", "condition", "verify"],
                "explanation": f"Always verify core assumptions before applying a theorem on {topic}.",
                "source_ref": "Personal Learning Profile",
                "points": 2,
            })

    for mat in materials:
        if len(questions) >= count:
            break
        topic = (mat.get("topics") or [mat["title"]])[0]
        if zh:
            questions.append({
                "id": f"q{len(questions) + 1}",
                "type": "mcq",
                "topic": topic,
                "prompt": f"结合《{mat['title']}》中的「{topic}」，在应用相关结论前最关键的第一步是什么？",
                "options": [
                    "A. 先逐项核对定理或公式成立的前提假设与适用边界",
                    "B. 直接套用最终结论，无需检查边界与定义域",
                    "C. 忽略反例和维度匹配，仅凭直觉判断",
                    "D. 跳过推导步骤，只记住单一数值特例",
                ],
                "answer": "A",
                "keywords": [],
                "explanation": f"《{mat['title']}》的核心要求是先核对前提假设、适用条件与反例边界，再展开推导或计算。",
                "source_ref": mat["title"],
                "points": 2,
            })
        else:
            questions.append({
                "id": f"q{len(questions) + 1}",
                "type": "mcq",
                "topic": topic,
                "prompt": f"Based on '{mat['title']}' ({topic}), what is the most essential first check before applying a result?",
                "options": [
                    "A. Verify every assumption, domain condition, and boundary requirement explicitly",
                    "B. Apply the conclusion blindly without checking preconditions",
                    "C. Ignore counterexamples and dimensional checks",
                    "D. Memorize one numeric example instead of conditions",
                ],
                "answer": "A",
                "keywords": [],
                "explanation": f"Always verify hypotheses and edge conditions in {mat['title']} before invoking a theorem.",
                "source_ref": mat["title"],
                "points": 2,
            })

    while len(questions) < count:
        i = len(questions) + 1
        topic = course["title"]
        questions.append({
            "id": f"q{i}",
            "type": "short",
            "topic": topic,
            "prompt": f"请举一个《{topic}》中容易混淆的概念对，并写出区分两者的判别标准。" if zh else f"Give one easily confused pair of concepts in {topic} and state how to distinguish them.",
            "options": [],
            "answer": "给出明确概念对比、反例或判别条件。" if zh else "Provide a clear contrast, criterion, or counterexample.",
            "keywords": ["区别", "反例", "条件", "定义"] if zh else ["contrast", "counterexample", "condition"],
            "explanation": "通过构造正例与反例最能检验概念是否真正内化。" if zh else "Testing with both an example and a counterexample validates true understanding.",
            "source_ref": course["title"],
            "points": 2,
        })
    return questions[:count]


def generate_mock_quiz(store, workspace_id: str, *, client=None, count: int = 5,
                       focus: str | None = None, difficulty: str = "medium",
                       ui_language: str = "zh-CN", mistakes_only: bool = False) -> dict:
    """Generate a tailored Mock Quiz grounded in uploaded materials + live Personal Profile weak points / due mistakes."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    profile = sync_personal_profile(store, workspace_id)
    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    due_records = [r for r in records if r.get("is_due")]
    open_records = [r for r in records if r.get("status") != "mastered"]
    drill_records = (due_records or open_records) if mistakes_only else []

    weak_points = (profile.get("weak_points") or []) if profile else []
    if mistakes_only and drill_records:
        weak_points = [
            {"topic": r["topic"], "note": f"{r['mistake_summary']} (订正: {r.get('correction_note') or '无'})"}
            for r in drill_records[:8]
        ] + weak_points
    count = max(2, min(10, int(count)))

    query = " ".join(filter(None, [focus, *(w["topic"] for w in weak_points[:5]), course["title"]]))
    chunks = study_notebook.retrieve_material_context(materials, query, top_k=6)

    if mistakes_only:
        quiz_title = f"🎯 错题变式重做卷 · {focus.strip()}" if (focus and focus.strip()) else f"🎯 错题变式重做卷 #{len(store.list_mock_quizzes(workspace_id)) + 1}"
    else:
        quiz_title = f"Mock 小测 · {focus.strip()}" if (focus and focus.strip()) else f"Mock 小测 #{len(store.list_mock_quizzes(workspace_id)) + 1}"
    generated_by = "offline"
    questions: list[dict] = []

    if client is not None and (chunks or weak_points or materials):
        zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"]) or study_notebook._has_cjk(focus or "")
        lang_hint = "Write all prompts, options, and explanations in crisp Simplified Chinese (preserving standard English math/technical notation). Always wrap math in $...$ or $$...$$." if zh else "Write all prompts, options, and explanations in clear English. Always wrap math in $...$ or $$...$$."
        mat_ctx = "\n\n".join(
            f"[{c['title']} · {c.get('location') or c['kind']}]\n{c['excerpt'][:850]}"
            for c in chunks
        ) or "(No materials uploaded yet)"
        prof_ctx = format_profile_for_prompt(profile)
        drill_block = ""
        if mistakes_only and drill_records:
            drill_lines = [
                f"- [{r['title']} · {r['topic']}] 曾错：{r['mistake_summary']} | 错因：{r.get('root_cause') or '待总结'} | 订正：{r.get('correction_note') or '无'}"
                for r in drill_records[:8]
            ]
            drill_block = "\n\n=== TARGETED MISTAKE DRILL (MUST GENERATE ISOMORPHIC VARIANTS OF THESE!) ===\n" + "\n".join(drill_lines)

        sys_prompt = (
            "You are a university professor designing a high-signal diagnostic Mock Quiz for this student.\n"
            f"{lang_hint}\n"
            f"Create exactly {count} questions at '{difficulty}' difficulty: roughly half multiple-choice ('mcq', 4 options labeled 'A. ...' through 'D. ...', single letter answer like 'B') and half concise conceptual/proof-sketch short-answer ('short').\n"
            + ("CRITICAL: Every question must be an isomorphic VARIANT targeting the student's open/due mistakes below so they prove mastery rather than rote memorization.\n" if mistakes_only and drill_records else "Prioritize testing the student's weak points AND concrete theorems/problems from their uploaded course materials.\n")
            + "Return STRICT JSON ONLY with schema:\n"
            '{"title": "short quiz title", "questions": [{"id": "q1", "type": "mcq"|"short", "topic": "concise topic", "prompt": "question text", "options": ["A. ...", "B. ...", "C. ...", "D. ..."] (empty list for short), "answer": "A" or reference answer, "keywords": ["key1", "key2"], "explanation": "concise explanation & trap check", "source_ref": "uploaded file name or weak point", "points": 2}]}'
        )
        user_prompt = (
            f"Course: {course['title']}\nFocus: {focus or ('Targeted Mistake-Drill Variants' if mistakes_only else 'Comprehensive weak-point & materials check')}\n\n"
            f"=== UPLOADED COURSE MATERIALS ===\n{mat_ctx}\n\n"
            f"{prof_ctx}{drill_block}"
        )
        try:
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2200)
            parsed = _extract_json_block(reply.content)
            raw_qs = (parsed or {}).get("questions")
            if isinstance(raw_qs, list) and raw_qs:
                valid: list[dict] = []
                for i, q in enumerate(raw_qs[:count], start=1):
                    if not isinstance(q, dict) or not q.get("prompt"):
                        continue
                    qtype = "mcq" if (q.get("type") == "mcq" and isinstance(q.get("options"), list) and len(q["options"]) >= 2) else "short"
                    valid.append({
                        "id": f"q{i}",
                        "type": qtype,
                        "topic": str(q.get("topic") or course["title"])[:100],
                        "prompt": str(q["prompt"]).strip(),
                        "options": [str(o) for o in q.get("options", [])[:5]] if qtype == "mcq" else [],
                        "answer": str(q.get("answer") or "").strip(),
                        "keywords": [str(k) for k in q.get("keywords", [])[:6]] if isinstance(q.get("keywords"), list) else [],
                        "explanation": str(q.get("explanation") or "").strip(),
                        "source_ref": str(q.get("source_ref") or course["title"])[:100],
                        "points": int(q.get("points") or 2),
                    })
                if valid:
                    questions = valid
                    if isinstance(parsed.get("title"), str) and parsed["title"].strip():
                        quiz_title = parsed["title"].strip()[:120]
                    generated_by = reply.model or client.model or "live-llm"
        except Exception:
            questions = []

    if not questions:
        questions = _offline_mock_questions(course, materials, weak_points, count, ui_language)

    return store.create_mock_quiz(
        workspace_id, title=quiz_title, questions=questions, focus=focus, generated_by=generated_by,
    )


def submit_mock_quiz(store, workspace_id: str, quiz_id: str, answers: dict[str, str], *,
                     client=None, ui_language: str = "zh-CN", save_feedback_material: bool = True) -> dict:
    """Grade a Mock Quiz and feed results directly back into mistakes, course materials, and Personal Profile."""
    quiz = store.get_mock_quiz(quiz_id)
    if not quiz or quiz["workspace_id"] != workspace_id:
        raise LookupError("Mock quiz not found.")

    questions = quiz["questions"]
    graded_items: list[dict] = []
    short_to_grade: list[tuple[int, dict, str]] = []
    total_points = 0.0
    earned_points = 0.0

    for idx, q in enumerate(questions):
        qid = q["id"]
        pts = float(q.get("points", 2))
        total_points += pts
        user_ans = str(answers.get(qid) or "").strip()

        if q["type"] == "mcq":
            expected_letter = re.match(r"^\s*([A-E])", str(q.get("answer") or ""), re.IGNORECASE)
            actual_letter = re.match(r"^\s*([A-E])", user_ans, re.IGNORECASE)
            exp = expected_letter.group(1).upper() if expected_letter else str(q.get("answer") or "").strip().upper()
            act = actual_letter.group(1).upper() if actual_letter else user_ans.upper()
            correct = bool(exp and act == exp)
            score = pts if correct else 0.0
            earned_points += score
            graded_items.append({
                "id": qid, "type": "mcq", "topic": q["topic"], "points": pts, "earned": score,
                "correct": correct, "user_answer": user_ans, "expected_answer": q.get("answer", ""),
                "feedback": ("回答正确！" if ui_language == "zh-CN" else "Correct!") if correct else (q.get("explanation") or f"正确答案是 {exp}"),
            })
        else:
            graded_items.append({
                "id": qid, "type": "short", "topic": q["topic"], "points": pts, "earned": 0.0,
                "correct": False, "user_answer": user_ans, "expected_answer": q.get("answer", ""),
                "feedback": "",
            })
            short_to_grade.append((idx, q, user_ans))

    # Grade short-answer responses (live LLM batch grading when available, clean rubric fallback offline)
    if short_to_grade:
        llm_graded = {}
        if client is not None:
            payload = [{
                "id": q["id"], "topic": q["topic"], "prompt": q["prompt"],
                "reference_answer": q.get("answer", ""), "points": q.get("points", 2),
                "student_answer": ans,
            } for _, q, ans in short_to_grade]
            zh = ui_language == "zh-CN"
            try:
                reply = client.chat([
                    {"role": "system", "content": (
                        "Grade these university short-answer Mock Quiz responses fairly with partial credit. "
                        + ("Give concise, constructive Socratic feedback in Simplified Chinese. " if zh else "Give concise constructive feedback in English. ")
                        + 'Return STRICT JSON: {"grades": [{"id": "q1", "earned": 1.5, "correct": true/false, "feedback": "...", "misconception": "short trap note if not full marks"}]}'
                    )},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ], max_tokens=1400)
                parsed = _extract_json_block(reply.content)
                for row in (parsed or {}).get("grades", []):
                    if isinstance(row, dict) and row.get("id"):
                        llm_graded[row["id"]] = row
            except Exception:
                llm_graded = {}

        for idx, q, ans in short_to_grade:
            pts = float(q.get("points", 2))
            item = graded_items[idx]
            if not ans:
                item["earned"] = 0.0
                item["correct"] = False
                item["feedback"] = "未作答，建议结合参考要点先写出核心前提。" if ui_language == "zh-CN" else "Unanswered."
                continue
            if q["id"] in llm_graded:
                g = llm_graded[q["id"]]
                sc = max(0.0, min(pts, float(g.get("earned", 0.0))))
                item["earned"] = round(sc, 2)
                item["correct"] = bool(g.get("correct", sc >= pts * 0.8))
                item["feedback"] = str(g.get("feedback") or q.get("explanation") or "")
                item["misconception"] = str(g.get("misconception") or "")
            else:
                # Deterministic keyword/token overlap fallback
                ref_tokens = study_notebook._tokens(f"{q.get('answer', '')} {' '.join(q.get('keywords', []))}")
                ans_tokens = study_notebook._tokens(ans)
                hit_ratio = (len(ref_tokens & ans_tokens) / max(1, min(6, len(ref_tokens)))) if ref_tokens else (0.7 if len(ans) >= 20 else 0.0)
                if hit_ratio >= 0.55 and len(ans) >= 12:
                    sc = pts
                    ok = True
                    fb = "要点覆盖较完整！" + (f" 补充：{q.get('explanation', '')}" if q.get("explanation") else "")
                elif hit_ratio >= 0.25 or len(ans) >= 18:
                    sc = round(pts * 0.5, 2)
                    ok = False
                    fb = f"部分正确，但遗漏关键条件。参考要点：{q.get('answer', '')}"
                else:
                    sc = 0.0
                    ok = False
                    fb = f"与核心要点差距较大。参考要点：{q.get('answer', '')}"
                item["earned"] = sc
                item["correct"] = ok
                item["feedback"] = fb
            earned_points += item["earned"]

    earned_points = round(earned_points, 2)
    pct = round(100.0 * earned_points / max(1.0, total_points), 1)
    missed = [it for it in graded_items if not it["correct"]]
    weak_exposed = sorted({it["topic"] for it in missed})

    grading_payload = {
        "score_earned": earned_points,
        "score_total": total_points,
        "percent": pct,
        "missed_count": len(missed),
        "weak_topics_exposed": weak_exposed,
        "items": graded_items,
    }
    updated_quiz = store.submit_mock_quiz(
        workspace_id, quiz_id, answers=answers, grading=grading_payload,
        score_earned=earned_points, score_total=total_points,
    )

    # Closed-loop feedback #1: auto-log missed questions as HW/Quiz mistake records!
    logged_records = []
    for i, it in enumerate(graded_items, start=1):
        if it["correct"]:
            continue
        summary = it.get("misconception") or (
            f"Mock 作答「{(it['user_answer'] or '未作答')[:60]}」未全对：{it['feedback'][:160]}"
        )
        rec = store.add_assessment_record(
            workspace_id, kind="quiz", title=quiz["title"],
            score_text=f"{it['earned']:.1f}/{it['points']:.0f}",
            problem_ref=f"Q{i}", topic=it["topic"],
            mistake_summary=summary,
            root_cause="Mock 小测暴露薄弱点",
            correction_note=f"参考答案：{it['expected_answer']} | 解析：{it['feedback']}"[:500],
            status="open",
        )
        logged_records.append(rec)

    # Closed-loop feedback #2: archive Mock feedback report as a searchable course learning material!
    feedback_material = None
    if save_feedback_material:
        lines = [
            f"# {quiz['title']} — Mock 小测学习反馈记录",
            f"- **得分**：{earned_points:.1f} / {total_points:.1f}（{pct}%）",
            f"- **暴露薄弱知识点**：{'、'.join(weak_exposed) if weak_exposed else '全部掌握'}",
            "",
        ]
        for idx, it in enumerate(graded_items, start=1):
            mark = "✅ 掌握" if it["correct"] else "❌ 需复盘"
            lines.append(f"## Q{idx} · {it['topic']}（{mark} · {it['earned']}/{it['points']}）")
            lines.append(f"- 我的作答：{it['user_answer'] or '（未填）'}")
            lines.append(f"- 批改反馈：{it['feedback']}")
            lines.append(f"- 参考要点：{it['expected_answer']}\n")
        fb_text = "\n".join(lines).strip()
        feedback_material = store.add_material(
            workspace_id, kind="exam", title=f"Mock 反馈 · {quiz['title']} ({pct}%)",
            filename=f"mock_feedback_{quiz_id[:8]}.md", content_text=fb_text,
            topics=weak_exposed[:6] or [quiz["title"]], page_count=1,
        )

    # Closed-loop feedback #3: real-time update of Personal Learning Profile!
    updated_profile = sync_personal_profile(store, workspace_id)

    return {
        "quiz": updated_quiz,
        "logged_mistakes_count": len(logged_records),
        "feedback_material_id": feedback_material["material_id"] if feedback_material else None,
        "profile": updated_profile,
    }


# =========================================================================
# 3. Multi-Party Handwritten Notes Cross-Check -> Clean LaTeX Converter
# =========================================================================

def _parse_page_indices(pages_spec: str, total_pages: int, *, max_pages: int = MAX_HANDWRITING_PAGES) -> list[int]:
    spec = (pages_spec or "1-10").strip().lower()
    if spec in ("all", "*"):
        return list(range(min(total_pages, max_pages)))
    indices: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if a.strip().isdigit() and b.strip().isdigit():
                lo, hi = max(1, int(a)), min(total_pages, int(b))
                for p in range(lo, hi + 1):
                    if p - 1 not in indices:
                        indices.append(p - 1)
        elif part.isdigit():
            p = int(part)
            if 1 <= p <= total_pages and (p - 1) not in indices:
                indices.append(p - 1)
    if not indices:
        indices = list(range(min(total_pages, min(10, max_pages))))
    return indices[:max_pages]


def _render_handwriting_images(filename: str, raw_bytes: bytes, pages_spec: str, *,
                               max_pages: int = MAX_HANDWRITING_PAGES) -> tuple[list[dict], str]:
    """Convert uploaded handwritten PDF pages or image photo into base64 PNG data URLs."""
    lower = (filename or "").lower()
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > study_notebook.MAX_MATERIAL_BYTES:
        raise ValueError(f"File exceeds the {study_notebook.MAX_MATERIAL_BYTES // (1024 * 1024)} MB size limit.")

    if lower.endswith(SUPPORTED_IMAGE_EXTS):
        from . import local_latex
        norm_bytes, mime = local_latex.normalize_photo_bytes(raw_bytes, filename)
        b64 = base64.b64encode(norm_bytes).decode("ascii")
        return [{"page": 1, "data_url": f"data:{mime};base64,{b64}"}], ""

    if lower.endswith(".pdf"):
        import pymupdf
        try:
            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
        except Exception:
            raise ValueError("Unable to open PDF file.") from None
        with doc:
            if doc.needs_pass:
                raise ValueError("Password-protected PDF files are not supported.")
            picks = _parse_page_indices(pages_spec, doc.page_count, max_pages=max_pages)
            dpi = 135 if len(picks) > 10 else 150
            images = []
            text_hints = []
            for p_idx in picks:
                page = doc[p_idx]
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                png_bytes = pix.tobytes("png")
                b64 = base64.b64encode(png_bytes).decode("ascii")
                images.append({"page": p_idx + 1, "data_url": f"data:image/png;base64,{b64}"})
                t = (page.get_text("text") or "").strip()
                if t:
                    text_hints.append(f"[Embedded Text p.{p_idx + 1}]\n{t[:1500]}")
            return images, "\n\n".join(text_hints)

    raise ValueError("Supported handwritten inputs: .pdf, .png, .jpg, .jpeg, .webp.")


def _build_vision_message(prompt_text: str, images: list[dict]) -> dict:
    parts: list[dict] = [{"type": "text", "text": prompt_text}]
    for img in images:
        parts.append({"type": "image_url", "image_url": {"url": img["data_url"]}})
    return {"role": "user", "content": parts}


def _format_page_spec(page_nums: list[int]) -> str:
    """Compress [1,2,3,5,6] -> '1-3,5-6' cleanly."""
    if not page_nums:
        return "1"
    runs: list[str] = []
    start = prev = page_nums[0]
    for p in page_nums[1:]:
        if p == prev + 1:
            prev = p
        else:
            runs.append(f"{start}-{prev}" if prev > start else str(start))
            start = prev = p
    runs.append(f"{start}-{prev}" if prev > start else str(start))
    return ",".join(runs)


def inspect_handwriting_file(filename: str, raw_bytes: bytes, *, pages_spec: str = "all",
                             mode: str = "local", segment_pages: int = 10) -> dict:
    """Inspect a PDF or image and build an automatic segment split plan before LaTeX conversion."""
    lower = (filename or "").lower()
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > study_notebook.MAX_MATERIAL_BYTES:
        raise ValueError(f"File exceeds the {study_notebook.MAX_MATERIAL_BYTES // (1024 * 1024)} MB size limit.")
    max_pages = MAX_LOCAL_HANDWRITING_PAGES if mode == "local" else MAX_HANDWRITING_PAGES
    seg_size = max(2, min(30, int(segment_pages or 10)))

    if lower.endswith(SUPPORTED_IMAGE_EXTS):
        return {
            "filename": filename, "is_pdf": False, "total_pages": 1,
            "selected_pages": [1], "max_allowed_pages": max_pages,
            "truncated_by_limit": False, "will_split": False,
            "segments": [{"index": 1, "label": "Page 1", "pages_spec": "1", "pages": [1], "page_count": 1}],
        }
    if not lower.endswith(".pdf"):
        raise ValueError("Supported handwritten inputs: .pdf, .png, .jpg, .jpeg, .webp.")

    import pymupdf
    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception:
        raise ValueError("Unable to open PDF file.") from None
    with doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDF files are not supported.")
        total = doc.page_count

    selected_idx = _parse_page_indices(pages_spec or "all", total, max_pages=max_pages)
    selected_pages = [i + 1 for i in selected_idx]
    segments = []
    for idx_start in range(0, len(selected_pages), seg_size):
        chunk = selected_pages[idx_start:idx_start + seg_size]
        spec = _format_page_spec(chunk)
        seg_num = len(segments) + 1
        segments.append({
            "index": seg_num,
            "label": f"Part {seg_num} (p.{spec})",
            "pages_spec": spec,
            "pages": chunk,
            "page_count": len(chunk),
        })

    return {
        "filename": filename,
        "is_pdf": True,
        "total_pages": total,
        "selected_pages": selected_pages,
        "max_allowed_pages": max_pages,
        "truncated_by_limit": total > max_pages and (pages_spec or "all").strip().lower() in ("all", "*"),
        "will_split": len(segments) > 1,
        "segments": segments,
    }


def _extract_latex_body(latex_doc: str) -> str:
    """Pull the inner body between \\begin{document} and \\end{document} for clean segment stitching."""
    src = (latex_doc or "").strip()
    m = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", src, re.DOTALL)
    body = m.group(1).strip() if m else src
    body = re.sub(r"\\maketitle\s*", "", body).strip()
    return body


def stitch_latex_segments(title: str, segments: list[dict]) -> str:
    """Merge multiple converted PDF segments into one clean, compilable master LaTeX document."""
    from . import local_latex
    bodies = []
    for seg in segments:
        body = _extract_latex_body(seg.get("latex") or "")
        if not body:
            continue
        label = seg.get("label") or f"Part {seg.get('index', len(bodies) + 1)}"
        bodies.append(f"% ===== {label} =====\n\\part*{{{local_latex._escape_latex_text(label)}}}\n{body}")
    combined_body = "\n\n".join(bodies)
    has_cjk = study_notebook._has_cjk(local_latex._strip_tex_comments(combined_body))
    header = [
        r"\documentclass[11pt]{article}",
        r"\usepackage{amsmath, amssymb, amsthm}",
        r"\usepackage[margin=1in]{geometry}",
    ]
    if has_cjk:
        header.append(r"\usepackage{xeCJK}")
        header.append(f"\\setCJKmainfont{{{local_latex._default_cjk_font()}}}")
    header.extend([
        r"\newtheorem{theorem}{Theorem}",
        r"\newtheorem{lemma}{Lemma}",
        r"\newtheorem{definition}{Definition}",
        f"\\title{{{local_latex._escape_latex_text(title)}}}",
        r"\date{}",
        r"\begin{document}",
        r"\maketitle",
        "",
        combined_body,
        "",
        r"\end{document}",
    ])
    return "\n".join(header)


def convert_handwriting_to_latex(store, workspace_id: str, *, filename: str, raw_bytes: bytes,
                                 pages_spec: str = "all", mode: str = "local",
                                 auto_split_large: bool = True, segment_pages: int = 10,
                                 vision_clients: list[tuple[str, object]] | None = None,
                                 save_to_materials: bool = False, title: str | None = None,
                                 ui_language: str = "zh-CN") -> dict:
    """Transcribe handwritten/PDF notes via 100% local OCR, cloud vision, or hybrid cross-check.
    Large PDFs (> segment_pages) automatically split into segments first, convert each cleanly,
    and stitch into one unified compilable LaTeX document."""
    from . import local_latex

    # Pre-check if large PDF should be split into clean multi-page segments first!
    if auto_split_large and (filename or "").lower().endswith(".pdf"):
        plan = inspect_handwriting_file(filename, raw_bytes, pages_spec=pages_spec, mode=mode, segment_pages=segment_pages)
        if plan["will_split"]:
            started_all = monotonic()
            seg_results: list[dict] = []
            all_notes: list[str] = [
                f"大型 PDF（共 {plan['total_pages']} 页，选中 {len(plan['selected_pages'])} 页）已先自动拆分为 {len(plan['segments'])} 段（每段最多 {segment_pages} 页）逐段转 LaTeX 再合并总稿。"
            ]
            all_refs: list[str] = []
            all_summaries: list[str] = []
            saved_ids: list[str] = []
            stem_title = (title or Path(filename).stem.replace("_", " ")).strip() or "Notes"

            for seg in plan["segments"]:
                part_res = convert_handwriting_to_latex(
                    store, workspace_id,
                    filename=filename, raw_bytes=raw_bytes,
                    pages_spec=seg["pages_spec"], mode=mode,
                    auto_split_large=False, segment_pages=segment_pages,
                    vision_clients=vision_clients,
                    save_to_materials=save_to_materials,
                    title=f"{stem_title} · {seg['label']}",
                    ui_language=ui_language,
                )
                seg_results.append({
                    "index": seg["index"],
                    "label": seg["label"],
                    "pages_spec": seg["pages_spec"],
                    "pages_processed": part_res["pages_processed"],
                    "reconciled_by": part_res["reconciled_by"],
                    "latency_ms": part_res["latency_ms"],
                    "latex": part_res["latex"],
                    "saved_material_id": part_res.get("saved_material_id"),
                })
                if part_res.get("saved_material_id"):
                    saved_ids.append(part_res["saved_material_id"])
                for n in (part_res.get("comparison_notes") or [])[:4]:
                    all_notes.append(f"[{seg['label']}] {n}")
                for ref in (part_res.get("course_references") or []):
                    if ref not in all_refs:
                        all_refs.append(ref)
                if part_res.get("readable_summary"):
                    all_summaries.append(f"## {seg['label']}\n{part_res['readable_summary']}")

            merged_latex = stitch_latex_segments(stem_title, seg_results)
            return {
                "mode": mode,
                "filename": filename,
                "pages_processed": plan["selected_pages"],
                "was_split": True,
                "segment_count": len(seg_results),
                "segments": seg_results,
                "parties_count": max((len(seg_results) > 0 and 2 or 1), 1),
                "parties": [],
                "course_references": all_refs[:6],
                "reconciled_by": f"自动拆分 {len(seg_results)} 段逐段转换 · {seg_results[0]['reconciled_by']}",
                "comparison_notes": all_notes[:24],
                "readable_summary": "\n\n".join(all_summaries)[:8000],
                "latex": merged_latex,
                "latency_ms": round(1000 * (monotonic() - started_all)),
                "saved_material_id": saved_ids[0] if saved_ids else None,
                "saved_material_ids": saved_ids,
            }

    if mode == "local":
        return local_latex.run_local_handwriting_to_latex(
            store, workspace_id, filename=filename, raw_bytes=raw_bytes,
            pages_spec=pages_spec, save_to_materials=save_to_materials, title=title,
        )

    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    started = monotonic()
    images, embedded_text = _render_handwriting_images(filename, raw_bytes, pages_spec, max_pages=MAX_HANDWRITING_PAGES)
    page_nums = [img["page"] for img in images]

    # Hybrid mode: also run local RapidOCR on CPU as an independent local reference party!
    local_ocr_preview = ""
    if mode == "hybrid":
        local_chunks = []
        for img in images:
            png_bytes = base64.b64decode(img["data_url"].split(",", 1)[1])
            _, txt = local_latex._ocr_rapidocr(png_bytes)
            if txt:
                local_chunks.append(f"[Local RapidOCR p.{img['page']}]\n{txt[:1400]}")
        local_ocr_preview = "\n\n".join(local_chunks)

    # Party C: Pull notation & theorem grounding from uploaded course materials (plus on-demand OCR of matching scanned textbook page!)
    materials = store.list_materials(workspace_id, include_text=True)
    stem_title = (title or Path(filename).stem.replace("_", " ")).strip() or "Handwritten Notes"
    ref_query = f"{stem_title} {embedded_text[:300]} {local_ocr_preview[:300]}"
    ref_chunks = study_notebook.retrieve_material_context(materials, ref_query, top_k=4)
    # If a matched textbook chapter is a scanned bookmarked PDF with cached source_pdf_path, OCR 1 matching page on demand!
    mat_by_id = {m["material_id"]: m for m in materials}
    hydrated_blocks = []
    ocr_budget = 2
    for c in ref_chunks:
        excerpt = c["excerpt"][:700]
        mat = mat_by_id.get(c["material_id"])
        if ocr_budget > 0 and mat and mat.get("source_pdf_path") and Path(mat["source_pdf_path"]).is_file() and "章节目录（PDF 书签）" in excerpt:
            p_pick = mat.get("page_start") or 1
            # Match a specific § subsection page if keywords overlap!
            q_toks = study_notebook._tokens(ref_query)
            for line in excerpt.splitlines():
                m_sub = re.search(r"-\s*(.+?)\s*\(p\.(\d+)\)", line)
                if m_sub and (q_toks & study_notebook._tokens(m_sub.group(1))):
                    p_pick = int(m_sub.group(2))
                    break
            try:
                import pymupdf
                with pymupdf.open(mat["source_pdf_path"]) as ref_doc:
                    if 1 <= p_pick <= ref_doc.page_count:
                        pix = ref_doc[p_pick - 1].get_pixmap(dpi=135, alpha=False)
                        _, otxt = local_latex._ocr_rapidocr(pix.tobytes("png"))
                        if otxt and otxt.strip():
                            excerpt = f"{excerpt}\n[教材原文摘录 p.{p_pick}]\n{otxt.strip()[:900]}"
                            ocr_budget -= 1
            except Exception:
                pass
        hydrated_blocks.append(f"[{c['title']} · {c.get('location') or c['kind']}]\n{excerpt}")
    course_ref_text = "\n\n".join(hydrated_blocks)
    ref_sources = [f"{c['title']} ({c.get('location') or c['kind']})" for c in ref_chunks]

    clients = list(vision_clients or [])
    party_drafts: list[dict] = []
    final_latex = ""
    comparison_notes: list[str] = []
    reconciled_by = "offline"

    transcribe_prompt = (
        f"You are transcribing handwritten university lecture notes for '{course['title']}' "
        f"(file: {filename}, pages: {page_nums}).\n"
        "Carefully read every handwritten equation, theorem, diagram label, and margin note.\n"
        "Output clean LaTeX body code (using \\section*, align*, theorem/proof environments). "
        "Mark any genuinely illegible handwritten symbol with [?] right next to your best guess."
        + (f"\n\nCourse reference notation (from uploaded textbook/handouts — use to verify exact symbols):\n{course_ref_text[:2000]}" if course_ref_text else "")
        + (f"\n\nPDF embedded text hints (if any):\n{embedded_text[:1500]}" if embedded_text else "")
    )

    # Multi-Party Pass 1: Independent visual transcriptions (auto-batched every 4 pages so 10-30 page decks never overflow!)
    if local_ocr_preview:
        party_drafts.append({
            "party": "本地引擎 (RapidOCR ONNX CPU)",
            "model": "rapidocr-onnxruntime",
            "draft_preview": local_ocr_preview[:1200],
            "full_draft": local_ocr_preview,
        })
    for label, client in clients[:2]:
        try:
            batch_texts: list[str] = []
            used_model = client.model
            for b_start in range(0, len(images), CLOUD_VISION_BATCH_PAGES):
                batch_imgs = images[b_start:b_start + CLOUD_VISION_BATCH_PAGES]
                batch_pages = [im["page"] for im in batch_imgs]
                batch_prompt = transcribe_prompt if len(images) <= CLOUD_VISION_BATCH_PAGES else (
                    f"{transcribe_prompt}\n\n(Currently transcribing batch pages {batch_pages} of {page_nums}. Output LaTeX sections for these exact pages.)"
                )
                reply = client.chat([
                    {"role": "system", "content": "You are a precise mathematical LaTeX transcriber of handwritten university notes."},
                    _build_vision_message(batch_prompt, batch_imgs),
                ], max_tokens=2600)
                if reply.content and reply.content.strip():
                    batch_texts.append(reply.content.strip())
                    used_model = reply.model or used_model
            combined = "\n\n".join(batch_texts).strip()
            if combined:
                party_drafts.append({
                    "party": label,
                    "model": used_model,
                    "draft_preview": combined[:1200],
                    "full_draft": combined,
                })
        except ProviderError as exc:
            comparison_notes.append(f"{label} 调用失败，已跳过：{exc}")
        except Exception:
            comparison_notes.append(f"{label} 暂时不可用，已自动降级。")

    # Multi-Party Reconciliation & Course-Textbook Cross-Check -> Publication-grade LaTeX!
    if party_drafts and clients:
        reconcile_client = clients[0][1]
        zh = ui_language == "zh-CN"
        if len(party_drafts) >= 2:
            mode_desc = f"双模型交叉比对（{party_drafts[0]['model']} vs {party_drafts[1]['model']}）+ 课程资料对照"
            drafts_block = "\n\n".join(
                f"=== {d['party']} ({d['model']}) ===\n{d['full_draft'][:9000]}"
                for d in party_drafts
            )
        else:
            mode_desc = f"单模型二次符号校验（{party_drafts[0]['model']}）+ 课程资料对照"
            drafts_block = f"=== Pass 1 Draft ({party_drafts[0]['model']}) ===\n{party_drafts[0]['full_draft'][:12000]}"

        reconcile_prompt = (
            "You are a senior mathematical editor reconciling handwritten lecture transcriptions into a clean, compilable LaTeX document.\n"
            f"Compare the transcription draft(s) carefully against each other AND against the uploaded course reference materials below.\n"
            "Fix symbol misreads (e.g., handwritten μ vs u, ∇ vs Δ, L vs ℓ, ≤ vs ⪯, x_k vs x_i, p/q ∈ ℚ, sup/inf), unify notation, and produce:\n"
            "IMPORTANT: If the document contains Chinese text, include `\\usepackage{xeCJK}` and `\\setCJKmainfont{SimSun}` right after `\\documentclass[11pt]{article}` so it compiles cleanly.\n"
            "IMPORTANT: In `comparison_notes` and `readable_summary`, always wrap mathematical formulas/symbols in `$...$` (inline) or `$$...$$` (display) so the web page renders them cleanly with KaTeX.\n"
            "Return STRICT JSON ONLY:\n"
            '{"latex": "complete compilable LaTeX document starting with \\\\documentclass[11pt]{article} ... \\\\end{document}", '
            '"comparison_notes": ["bullet 1 explaining a discrepancy/fix resolved via cross-checking", "bullet 2..."], '
            '"readable_summary": "concise Markdown summary of the key theorems/formulas extracted"}'
            + ("\nWrite comparison_notes and readable_summary in Simplified Chinese." if zh else "")
        )
        reconcile_input = (
            f"Course: {course['title']} | File: {filename} | Pages: {page_nums}\n"
            f"Mode: {mode_desc}\n\n"
            f"{drafts_block}\n\n"
            f"=== UPLOADED COURSE MATERIALS FOR NOTATION CROSS-CHECK ===\n{course_ref_text or '(No reference materials uploaded yet)'}"
        )
        try:
            rec_reply = reconcile_client.chat([
                {"role": "system", "content": reconcile_prompt},
                {"role": "user", "content": reconcile_input},
            ], max_tokens=2800)
            parsed = _extract_json_block(rec_reply.content)
            if parsed and isinstance(parsed.get("latex"), str) and parsed["latex"].strip():
                final_latex = parsed["latex"].strip()
                if isinstance(parsed.get("comparison_notes"), list):
                    comparison_notes.extend(str(x) for x in parsed["comparison_notes"][:12])
                readable_summary = str(parsed.get("readable_summary") or "").strip()
            else:
                final_latex = rec_reply.content.strip()
                readable_summary = ""
            reconciled_by = f"{mode_desc}"
        except Exception:
            final_latex = party_drafts[0]["full_draft"]
            readable_summary = ""
            reconciled_by = party_drafts[0]["model"]
    else:
        # No cloud vision client available — fall back seamlessly to 100% local engine!
        return local_latex.run_local_handwriting_to_latex(
            store, workspace_id, filename=filename, raw_bytes=raw_bytes,
            pages_spec=pages_spec, save_to_materials=save_to_materials, title=title,
        )

    saved_material = None
    if save_to_materials and final_latex.strip():
        mat_body = (
            f"# {stem_title}（手写笔记多方校对 LaTeX 版）\n"
            f"> 校对模式：{reconciled_by} · 页码：{page_nums}\n\n"
            + (f"## 核心摘要\n{readable_summary}\n\n" if readable_summary else "")
            + f"## LaTeX 源码\n```latex\n{final_latex}\n```\n"
        )
        saved_material = store.upsert_material_by_title(
            workspace_id, kind="teacher_notes",
            title=f"{stem_title} (LaTeX 校对版 p.{page_nums[0]}-{page_nums[-1]})" if len(page_nums) > 1 else f"{stem_title} (LaTeX 校对版 p.{page_nums[0]})",
            filename=f"{Path(filename).stem}_latex.tex",
            content_text=mat_body,
            topics=study_notebook.extract_topics(mat_body, title=stem_title),
            page_count=len(page_nums),
        )
        sync_personal_profile(store, workspace_id)

    return {
        "filename": filename,
        "pages_processed": page_nums,
        "parties_count": len(party_drafts) + (1 if ref_sources else 0),
        "parties": [
            {"party": d["party"], "model": d["model"], "preview": d["draft_preview"]}
            for d in party_drafts
        ],
        "course_references": ref_sources,
        "reconciled_by": reconciled_by,
        "comparison_notes": comparison_notes,
        "readable_summary": readable_summary,
        "latex": final_latex,
        "latency_ms": round(1000 * (monotonic() - started)),
        "saved_material_id": saved_material["material_id"] if saved_material else None,
    }


# =========================================================================
# 4. Chat Photo -> Clean LaTeX Pre-Processor (Enables Any Text-Only Model!)
# =========================================================================

def transcribe_chat_photos_to_latex(
    store,
    workspace_id: str,
    photos: list[dict],
    *,
    ocr_mode: str = "auto",
    vision_clients: list[tuple[str, object]] | None = None,
    ui_language: str = "zh-CN",
) -> dict:
    """Convert 1-3 uploaded problem/note photos into clean Markdown+LaTeX BEFORE asking any tutor LLM.

    This guarantees text-only models (DeepSeek, Qwen-text, Ollama text, Offline) can tutor accurately on
    photo questions, and speeds up / improves math recognition for all models.
    """
    from . import local_latex

    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")
    if not photos:
        raise ValueError("Attach at least one photo.")
    if len(photos) > MAX_CHAT_PHOTOS:
        raise ValueError(f"Attach at most {MAX_CHAT_PHOTOS} photos per question.")

    started = monotonic()
    norm_images: list[dict] = []
    local_parts: list[str] = []
    local_engines: list[str] = []
    filenames: list[str] = []

    materials = store.list_materials(workspace_id, include_text=True)
    course_terms = [t for m in materials for t in (m.get("topics") or [])][:25]

    for idx, item in enumerate(photos, start=1):
        fname = (item.get("filename") or f"photo_{idx}.png").strip()
        raw = item.get("raw_bytes")
        if not isinstance(raw, (bytes, bytearray)):
            raw = study_notebook.decode_base64_file(item.get("content_base64") or "")
        raw = bytes(raw)
        if not raw or len(raw) > MAX_CHAT_PHOTO_BYTES:
            raise ValueError(f"Photo '{fname}' must be non-empty and under {MAX_CHAT_PHOTO_BYTES // (1024 * 1024)} MB.")

        norm_bytes, mime = local_latex.normalize_photo_bytes(raw, fname)
        b64 = base64.b64encode(norm_bytes).decode("ascii")
        norm_images.append({"page": idx, "filename": fname, "data_url": f"data:{mime};base64,{b64}"})
        filenames.append(fname)

        # Always run fast local CPU RapidOCR when in local or auto mode (serves both as zero-API fallback & cross-check hint!)
        if ocr_mode in ("local", "auto"):
            loc = local_latex.ocr_photo_to_markdown_latex(norm_bytes, fname, course_terms=course_terms)
            if loc["engine"] not in local_engines:
                local_engines.append(loc["engine"])
            prefix = f"**图 {idx}（{fname}）**\n" if len(photos) > 1 else ""
            local_parts.append(f"{prefix}{loc['latex_markdown']}")

    local_markdown = "\n\n".join(local_parts).strip()

    # Ground symbols against uploaded course textbook / notes
    ref_query = f"{course['title']} {local_markdown[:400]}"
    ref_chunks = study_notebook.retrieve_material_context(materials, ref_query, top_k=3)
    ref_sources = [f"{c['title']} ({c.get('location') or c['kind']})" for c in ref_chunks]
    ref_ctx = "\n".join(f"- [{c['title']}] {c['excerpt'][:350]}" for c in ref_chunks)

    clients = list(vision_clients or [])
    if ocr_mode != "local" and clients:
        zh = ui_language == "zh-CN"
        label, client = clients[0]
        sys_prompt = (
            "You are a fast, ultra-accurate academic math & STEM OCR-to-LaTeX transcriber.\n"
            "The student uploaded photo(s) of a textbook problem, homework exercise, blackboard derivation, or handwritten attempt.\n"
            "Your ONLY job is to transcribe the photo(s) into crisp Markdown + standard LaTeX so a downstream Socratic tutor model "
            "(which may be text-only) can read every equation, given condition, sub-question, and handwritten step with 100% accuracy.\n"
            "Rules:\n"
            "1. Wrap inline math in `$...$` and display equations in `$$...$$`.\n"
            "2. Preserve all Chinese/English text, problem numbers, conditions, and the student's existing steps verbatim.\n"
            "3. Do NOT solve the problem or give hints yet — ONLY output the clean transcribed Markdown+LaTeX.\n"
            "4. If any handwritten character is ambiguous, write `[?]` next to your best reading."
        )
        user_prompt = (
            f"Course: {course['title']}\n"
            f"Uploaded photo(s): {', '.join(filenames)}\n"
            + (f"\nCourse notation reference:\n{ref_ctx[:1200]}\n" if ref_ctx else "")
            + (f"\nLocal CPU OCR pre-read hint (verify against the actual image, fix any misread math symbols):\n{local_markdown[:1500]}\n" if local_markdown else "")
            + ("\n请输出规范的中文/英文 Markdown + LaTeX 题目与步骤转写：" if zh else "\nOutput the clean Markdown + LaTeX transcription:")
        )
        try:
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                _build_vision_message(user_prompt, norm_images),
            ], max_tokens=1800)
            cleaned = (reply.content or "").strip()
            # Strip wrapping markdown fence if model wrapped entire output
            m_fence = re.match(r"^```(?:markdown|md|latex|tex)?\s*\n([\s\S]*?)\n?```$", cleaned, re.IGNORECASE)
            if m_fence:
                cleaned = m_fence.group(1).strip()
            if cleaned:
                used_model = reply.model or client.model
                engine_label = f"{used_model} + {local_engines[0]}" if local_engines else used_model
                return {
                    "latex_markdown": cleaned,
                    "engine": engine_label,
                    "mode_used": "vision+local" if local_engines else "vision",
                    "photo_count": len(norm_images),
                    "filenames": filenames,
                    "latency_ms": round(1000 * (monotonic() - started)),
                    "course_references": ref_sources,
                }
        except Exception:
            # Graceful fallback to local CPU OCR -> LaTeX so the user's question never fails!
            pass

    if not local_markdown:
        # Cloud-only mode failed or had no vision key -> run local CPU OCR fallback right now
        for idx, item in enumerate(photos, start=1):
            fname = filenames[idx - 1]
            raw = item.get("raw_bytes")
            if not isinstance(raw, (bytes, bytearray)):
                raw = study_notebook.decode_base64_file(item.get("content_base64") or "")
            loc = local_latex.ocr_photo_to_markdown_latex(bytes(raw), fname, course_terms=course_terms)
            if loc["engine"] not in local_engines:
                local_engines.append(loc["engine"])
            prefix = f"**图 {idx}（{fname}）**\n" if len(photos) > 1 else ""
            local_parts.append(f"{prefix}{loc['latex_markdown']}")
        local_markdown = "\n\n".join(local_parts).strip()

    return {
        "latex_markdown": local_markdown,
        "engine": " + ".join(local_engines) or "local-ocr",
        "mode_used": "local",
        "photo_count": len(norm_images),
        "filenames": filenames,
        "latency_ms": round(1000 * (monotonic() - started)),
        "course_references": ref_sources,
    }


# =========================================================================
# 5. Scanned Textbook Chapter On-Demand Page OCR & Index Hydration
# =========================================================================

def hydrate_scanned_material_pages(
    store,
    workspace_id: str,
    material_id: str,
    *,
    pages_spec: str = "",
    ocr_mode: str = "auto",
    vision_clients: list[tuple[str, object]] | None = None,
    ui_language: str = "zh-CN",
) -> dict:
    """On-demand OCR of selected pages from a cached scanned PDF chapter -> permanently enrich SQLite index!"""
    import pymupdf
    from . import local_latex

    mat = store.get_material(material_id)
    if not mat or mat["workspace_id"] != workspace_id:
        raise LookupError("Material not found.")
    pdf_path = mat.get("source_pdf_path")
    if not pdf_path or not Path(pdf_path).is_file():
        raise ValueError("This material does not have a cached PDF file on disk.")

    started = monotonic()
    with pymupdf.open(pdf_path) as doc:
        default_start = mat.get("page_start") or 1
        default_end = min(doc.page_count, mat.get("page_end") or min(doc.page_count, default_start + 2))
        eff_spec = (pages_spec or "").strip() or f"{default_start}-{min(default_end, default_start + 2)}"
        picks = _parse_page_indices(eff_spec, doc.page_count, max_pages=10)
        page_photos: list[dict] = []
        for p_idx in picks:
            pix = doc[p_idx].get_pixmap(dpi=145, alpha=False)
            page_photos.append({
                "filename": f"{mat['title'][:24]}_p{p_idx + 1}.png",
                "raw_bytes": pix.tobytes("png"),
                "page": p_idx + 1,
            })

    # Process in small batches of 3 pages so Vision APIs stay sharp and fast
    blocks: list[str] = []
    engines: list[str] = []
    for i in range(0, len(page_photos), 3):
        batch = page_photos[i:i + 3]
        res = transcribe_chat_photos_to_latex(
            store, workspace_id, batch,
            ocr_mode=ocr_mode, vision_clients=vision_clients, ui_language=ui_language,
        )
        if res["engine"] not in engines:
            engines.append(res["engine"])
        p_label = f"p.{batch[0]['page']}" if len(batch) == 1 else f"p.{batch[0]['page']}-{batch[-1]['page']}"
        blocks.append(f"## 正文 OCR 提取（{p_label} · {res['engine']}）\n\n{res['latex_markdown']}")

    extracted = "\n\n".join(blocks).strip()
    merged_text = ((mat.get("content_text") or "").rstrip() + "\n\n" + extracted).strip()[:study_notebook.MAX_MATERIAL_CHARS]
    new_topics = study_notebook.extract_topics(merged_text, title=mat["title"])
    updated_mat = store.update_material_content(workspace_id, material_id, content_text=merged_text, topics=new_topics)
    sync_personal_profile(store, workspace_id)

    return {
        "material": updated_mat,
        "pages_extracted": [p["page"] for p in page_photos],
        "engine": " + ".join(engines),
        "extracted_markdown": extracted,
        "latency_ms": round(1000 * (monotonic() - started)),
    }


# =========================================================================
# 6. Exam Countdown Sprint Planner + A4 Cheat Sheet Generator (期末冲刺)
# =========================================================================

def generate_exam_sprint_plan(
    store,
    workspace_id: str,
    *,
    exam_name: str = "期末考试",
    days_left: int = 7,
    daily_hours: int = 3,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Generate a Day-by-Day exam countdown sprint schedule + high-yield A4 formula/pitfall Cheat Sheet."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    days_left = max(1, min(60, int(days_left or 7)))
    daily_hours = max(1, min(14, int(daily_hours or 3)))
    clean_exam = (exam_name or "期末考试").strip()[:80]
    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    profile = sync_personal_profile(store, workspace_id)
    qa_turns = [t for t in store.list_study_qa(workspace_id, limit=40) if t["role"] == "user"]

    due_records = [r for r in records if r.get("is_due")]
    open_records = [r for r in records if r.get("status") != "mastered"]
    weak_points = [w for w in (profile.get("weak_points") or []) if w.get("status") != "mastered"]

    generated_by = "offline"
    sprint_md = ""
    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + clean_exam)

    if client is not None:
        mat_list = "\n".join(
            f"- [{m['kind']}] {m['title']} ({m['page_count']}p): {(m.get('content_text') or '')[:320].replace(chr(10), ' ')}"
            for m in materials[:18]
        ) or "- 暂无上传资料"
        mistake_list = "\n".join(
            f"- [{r['ebbinghaus_stage']}] {r['title']} · {r['topic']}: {r['mistake_summary']} | 订正: {r.get('correction_note') or '待补'}"
            for r in (due_records + [x for x in open_records if x not in due_records])[:12]
        ) or "- 暂无未攻克错题"
        wp_list = "\n".join(f"- {w['topic']} ({w.get('severity', 'medium')}): {w.get('note', '')}" for w in weak_points[:10]) or "- 无"

        sys_prompt = (
            "You are a top Chinese university academic coach creating a high-impact Exam Countdown Sprint Plan & A4 Printable Cheat Sheet.\n"
            "Use crisp Simplified Chinese (with standard math notation wrapped in `$...$` and `$$...$$` so both KaTeX and XeLaTeX A4 PDF compile cleanly).\n"
            "Output clean Markdown with these exact 4 sections:\n"
            f"# {course['title']} · {clean_exam} {days_left} 天冲刺计划与考前 A4 速背卡\n"
            "## 1. 冲刺诊断与提分优先级（按高频必考 + 当前错题/薄弱点排序）\n"
            f"## 2. 未来 {days_left} 天每日冲刺排期表（每天 {daily_hours} 小时，具体到章节、题型与艾宾浩斯错题复盘）\n"
            "## 3. 考前 A4 核心公式与定理速背卡（可直接打印 A4 PDF）\n"
            "## 4. 考场防丢分避坑清单（基于该生真实作业/考试错题提炼）\n"
        ) if zh else (
            "Create a concrete Day-by-Day Exam Countdown Sprint Plan & Printable A4 Formula Cheat Sheet in clean Markdown + LaTeX ($...$ / $$...$$)."
        )
        user_prompt = (
            f"课程：{course['title']} | 目标考试：{clean_exam} | 倒计时：{days_left} 天 | 每日投入：{daily_hours} 小时\n\n"
            f"=== 已上传课程资料与章节 ({len(materials)} 份) ===\n{mat_list}\n\n"
            f"=== 未攻克与今日到期错题 ({len(open_records)} 条，今日到期 {len(due_records)} 条) ===\n{mistake_list}\n\n"
            f"=== 个人学习档案薄弱点 ===\n{wp_list}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2400)
            if reply.content and reply.content.strip():
                sprint_md = re.sub(r"<think>[\s\S]*?</think>\s*", "", reply.content, flags=re.IGNORECASE).strip()
                generated_by = reply.model or client.model or "live-llm"
        except Exception:
            pass

    if not sprint_md:
        # High-signal deterministic offline sprint plan & cheat sheet (works 100% offline!)
        mat_titles = [m["title"] for m in materials]
        plan_days = min(days_left, 14)
        chunks_per_day = max(1, (len(mat_titles) + plan_days - 1) // plan_days) if mat_titles else 1
        lines = [
            f"# {course['title']} · {clean_exam} {days_left} 天冲刺计划与考前 A4 速背卡",
            f"> 每日投入 **{daily_hours} 小时** · 已整合 **{len(materials)}** 份资料、**{len(open_records)}** 条待攻克错题（其中今日到期 **{len(due_records)}** 条）",
            "",
            "## 1. 提分优先级诊断",
            f"- **第一优先（今日必清错题与高危薄弱点）**：{'、'.join(w['topic'] for w in weak_points[:5]) if weak_points else '暂无显式错题，优先做 1 套 Mock 摸底定位薄弱点'}",
            f"- **第二优先（核心教材与老师讲义）**：共 {len(materials)} 份已索引材料，建议先攻克老师 Note 与高频章节。",
            "",
            f"## 2. 未来 {days_left} 天冲刺排期（每日 {daily_hours} 小时）",
        ]
        for d in range(1, plan_days + 1):
            if d == plan_days and days_left >= 2:
                lines.append(f"- **Day {d}（考前模拟与速背卡过关）**：限时完成 1 套全真 Mock 小测 → 只看第 3/4 节速背卡与错题避坑清单，不再啃新难题。")
            else:
                slice_mats = mat_titles[(d - 1) * chunks_per_day: d * chunks_per_day]
                mat_desc = "、".join(slice_mats[:3]) if slice_mats else "核心概念与典型例题梳理"
                mistake_slot = (
                    f" + 艾宾浩斯复盘错题「{open_records[(d - 1) % len(open_records)]['topic']}」"
                    if open_records else " + 做 3 题 Mock 小测检验掌握度"
                )
                lines.append(f"- **Day {d}（{daily_hours}h）**：精读与推演《{mat_desc}》{mistake_slot}。")
        lines.extend(["", "## 3. 考前 A4 核心定理与高频主题速背卡"])
        for m in materials[:8]:
            t_list = " · ".join((m.get("topics") or [m["title"]])[:4])
            lines.append(f"- **{m['title']}**：{t_list}")
        lines.extend(["", "## 4. 考场防丢分避坑清单（个人专属）"])
        if open_records:
            for r in open_records[:8]:
                lines.append(f"- **【{r['topic']}】** 易错点：{r['mistake_summary']} → **避坑**：{r.get('correction_note') or '动笔前先核对定理前提与边界条件。'}")
        else:
            lines.append("- 动笔前先逐条核对定理成立条件（闭区间连续、开区间可导、独立性/非零分母等），证明题写满“必要性 + 充分性”两步。")
        sprint_md = "\n".join(lines)

    note_title = f"🔥 {clean_exam} {days_left}天冲刺与速背卡"
    saved_note = store.save_course_note(
        workspace_id, title=note_title, markdown=sprint_md, focus=clean_exam,
        sources_count=len(materials), mistakes_count=len(open_records),
        questions_count=len(qa_turns), generated_by=generated_by,
    )
    return {
        "note": saved_note,
        "days_left": days_left,
        "daily_hours": daily_hours,
        "due_mistakes_count": len(due_records),
        "generated_by": generated_by,
    }


# =========================================================================
# 7. Snap-a-Photo Mistake Capture (去手写杂迹 + 还原干净 LaTeX 原题 + 错因入库)
# =========================================================================

def extract_mistake_record_from_photo(
    store,
    workspace_id: str,
    photo: dict,
    *,
    ocr_mode: str = "auto",
    vision_clients: list[tuple[str, object]] | None = None,
    chat_client=None,
    kind: str = "homework",
    title: str | None = None,
    auto_save: bool = True,
    ui_language: str = "zh-CN",
) -> dict:
    """Convert a snapped homework/exam mistake photo into a clean structured mistake record (stripping scribble)."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    started = monotonic()
    # Stage 1: Photo -> Clean Markdown + LaTeX (works offline on CPU or via vision+RapidOCR!)
    trans = transcribe_chat_photos_to_latex(
        store, workspace_id, [photo],
        ocr_mode=ocr_mode, vision_clients=vision_clients, ui_language=ui_language,
    )
    raw_md = trans["latex_markdown"]
    fname = trans["filenames"][0] if trans["filenames"] else "mistake_photo.png"

    # Stage 2: Separate clean original problem (strip messy handwriting/red marks) & diagnose mistake
    struct_client = chat_client or (vision_clients[0][1] if vision_clients else None)
    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + raw_md)
    draft = {
        "kind": kind if kind in study_notebook.RECORD_KINDS else "homework",
        "title": (title or Path(fname).stem.replace("_", " ")[:40] or "拍照错题").strip(),
        "problem_ref": "",
        "topic": (study_notebook.extract_topics(raw_md, title=course["title"], limit=1) or [course["title"]])[0],
        "clean_problem_latex": raw_md[:1200],
        "mistake_summary": raw_md[:1500],
        "root_cause": "待复盘（拍照自动录入）" if zh else "Captured from photo (pending review)",
        "correction_note": "请对照课本定理前提与关键步骤重新独立推演一遍。" if zh else "Re-derive step by step checking every hypothesis.",
    }

    if struct_client is not None:
        sys_prompt = (
            "You are a university STEM teaching assistant organizing a student's snapped mistake photo into a clean error log.\n"
            "Tasks:\n"
            "1. Reconstruct the CLEAN original problem statement in standard Markdown + LaTeX (`$...$` / `$$...$$`), "
            "removing messy student scratchwork, red grading crosses, or scribbled corrections.\n"
            "2. Identify the exact knowledge point (`topic`), summarize what went wrong or what the key trap is (`mistake_summary`), "
            "categorize `root_cause` concisely (e.g. 概念混淆 / 漏证前提 / 计算符号错误 / 边界漏看), and provide a crisp rubric `correction_note`.\n"
            "Return STRICT JSON ONLY:\n"
            '{"title": "short source label", "problem_ref": "e.g. 第3题 or empty", "topic": "exact concept", '
            '"clean_problem_latex": "clean problem in Markdown+LaTeX", '
            '"mistake_summary": "clean problem + concise error summary", '
            '"root_cause": "concise root cause", "correction_note": "rubric steps & pitfall takeaway"}'
            + ("\nWrite all fields in Simplified Chinese." if zh else "")
        )
        try:
            if hasattr(struct_client, "timeout") and getattr(struct_client, "timeout", 25) < 55:
                struct_client.timeout = 55
            reply = struct_client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": f"Course: {course['title']}\nPhoto file: {fname}\n\nTranscribed LaTeX:\n{raw_md[:3500]}"},
            ], max_tokens=1400)
            parsed = _extract_json_block(reply.content)
            if isinstance(parsed, dict):
                if parsed.get("title") and not title:
                    draft["title"] = str(parsed["title"]).strip()[:120]
                if parsed.get("problem_ref"):
                    draft["problem_ref"] = str(parsed["problem_ref"]).strip()[:80]
                if parsed.get("topic"):
                    draft["topic"] = str(parsed["topic"]).strip()[:140]
                if parsed.get("clean_problem_latex"):
                    draft["clean_problem_latex"] = str(parsed["clean_problem_latex"]).strip()[:2000]
                if parsed.get("mistake_summary"):
                    draft["mistake_summary"] = str(parsed["mistake_summary"]).strip()[:3500]
                if parsed.get("root_cause"):
                    draft["root_cause"] = str(parsed["root_cause"]).strip()[:400]
                if parsed.get("correction_note"):
                    draft["correction_note"] = str(parsed["correction_note"]).strip()[:3500]
        except Exception:
            pass

    saved_record = None
    if auto_save:
        saved_record = store.add_assessment_record(
            workspace_id,
            kind=draft["kind"],
            title=draft["title"],
            problem_ref=draft["problem_ref"] or None,
            topic=draft["topic"],
            mistake_summary=draft["mistake_summary"],
            root_cause=draft["root_cause"] or None,
            correction_note=draft["correction_note"] or None,
            status="open",
        )
        sync_personal_profile(store, workspace_id)

    return {
        "record": saved_record,
        "draft": draft,
        "photo_transcription": trans,
        "latency_ms": round(1000 * (monotonic() - started)),
    }


# =========================================================================
# 8. Anki Active-Recall Flashcard Exporter (Native MathJax \(...\) / \[...\])
# =========================================================================

def _to_anki_html(text: str) -> str:
    """Convert Markdown + $...$/$$...$$ math into Anki-native HTML + MathJax (\\(...\\) / \\[...\\])."""
    s = (text or "").replace("\r\n", "\n").strip()
    s = re.sub(r"<think>[\s\S]*?</think>\s*", "", s, flags=re.IGNORECASE)
    # Protect math before HTML escaping
    math_slots: list[str] = []

    def _keep_disp(m):
        idx = len(math_slots)
        math_slots.append(r"\[" + m.group(1).strip() + r"\]")
        return f"@@AMATH_{idx}@@"

    def _keep_inl(m):
        idx = len(math_slots)
        math_slots.append(r"\(" + m.group(1).strip() + r"\)")
        return f"@@AMATH_{idx}@@"

    s = re.sub(r"\$\$([\s\S]+?)\$\$", _keep_disp, s)
    s = re.sub(r"\\\[([\s\S]+?)\\\]", _keep_disp, s)
    s = re.sub(r"\\\(([\s\S]+?)\\\)", _keep_inl, s)
    s = re.sub(r"(?<!\\)\$(?!\$)((?:\\\$|[^$\n])+?)(?<!\\)\$", _keep_inl, s)

    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", s)
    s = s.replace("\t", "    ").replace("\n", "<br>")

    for idx, expr in enumerate(math_slots):
        s = s.replace(f"@@AMATH_{idx}@@", expr.replace("\t", " ").replace("\n", " "))
    return s


def export_anki_flashcards(store, workspace_id: str, *, source: str = "all", limit: int = 80) -> dict:
    """Export mistakes, mock quizzes, and study notes as an Anki-ready TSV deck with native MathJax formulas."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    course_tag = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", course["title"]).strip("_")[:28] or "Course"
    cards: list[dict] = []
    seen_fronts: set[str] = set()

    def _add_card(front_md: str, back_md: str, tag_suffix: str, kind_label: str):
        f_clean = (front_md or "").strip()
        b_clean = (back_md or "").strip()
        if not f_clean or not b_clean or len(cards) >= limit:
            return
        sig = f_clean[:80].lower()
        if sig in seen_fronts:
            return
        seen_fronts.add(sig)
        safe_tag = re.sub(r"[^\w\u4e00-\u9fff:-]+", "_", f"{course_tag}::{tag_suffix}").strip("_:")
        cards.append({
            "kind": kind_label,
            "front_md": f_clean,
            "back_md": b_clean,
            "front_html": _to_anki_html(f_clean),
            "back_html": _to_anki_html(b_clean),
            "tags": safe_tag,
        })

    if source in ("all", "mistakes"):
        for r in store.list_assessment_records(workspace_id):
            pref = f" {r['problem_ref']}" if r.get("problem_ref") else ""
            front = f"【错题重做 · {r['topic']}】\n{r['mistake_summary']}\n\n（请先写出关键前提/推导第一步，再核对背面踩分点）"
            back_parts = [f"**来源**：{r['title']}{pref}（{r.get('ebbinghaus_stage') or r['status']}）"]
            if r.get("root_cause"):
                back_parts.append(f"**错因定位**：{r['root_cause']}")
            if r.get("correction_note"):
                back_parts.append(f"**踩分订正与避坑**：{r['correction_note']}")
            _add_card(front, "\n".join(back_parts), f"错题::{r['topic'][:18]}", "错题")

    if source in ("all", "quizzes"):
        for qz in store.list_mock_quizzes(workspace_id):
            for q in qz.get("questions") or []:
                opts = "\n".join(q.get("options") or [])
                front = f"【自测抽考 · {q.get('topic') or qz['title']}】\n{q.get('prompt', '')}" + (f"\n\n{opts}" if opts else "")
                back = f"**参考答案**：{q.get('answer', '')}\n\n**解析与避坑**：{q.get('explanation', '')}"
                if q.get("source_ref"):
                    back += f"\n\n*出处：{q['source_ref']}*"
                _add_card(front, back, f"小测::{(q.get('topic') or '综合')[:18]}", "Mock小测")

    if source in ("all", "notes"):
        for n in store.list_course_notes(workspace_id):
            for ln in (n.get("markdown") or "").splitlines():
                t = ln.strip()
                m_kv = re.match(r"^[-*•]\s+\*\*([^*\n]{2,56})\*\*\s*[：:]\s*(.{8,})$", t)
                if m_kv:
                    _add_card(
                        f"【核心考点 · {n['title'][:20]}】\n请背诵/阐述：**{m_kv.group(1).strip()}** 的定义、公式或适用前提？",
                        m_kv.group(2).strip(),
                        f"笔记::{m_kv.group(1).strip()[:16]}",
                        "速背卡",
                    )

    tsv_lines = [
        "#separator:tab",
        "#html:true",
        "#tags column:3",
    ]
    for c in cards:
        tsv_lines.append(f"{c['front_html']}\t{c['back_html']}\t{c['tags']}")

    return {
        "card_count": len(cards),
        "filename": f"{course_tag}_anki_cards.tsv",
        "tsv_content": "\n".join(tsv_lines) + "\n",
        "preview_cards": [
            {"kind": c["kind"], "front": c["front_md"][:240], "back": c["back_md"][:240], "tags": c["tags"]}
            for c in cards[:12]
        ],
    }


# =========================================================================
# 9. Pre-Class 10-Min Preview Engine (Codex x Claude Code Converged Spec)
#    Dual Book/PDF Page Calibration + Scan Image Anchor + Interactive Checks
#    + preview_gap -> Personal Profile & Post-Class Socratic Tutor Loop!
# =========================================================================

def _infer_book_page_offset(materials: list[dict], target_mat: dict | None) -> int:
    """Estimate (PDF page - printed book page) offset from Chapter 1 / 第一章 bookmark if present."""
    if not target_mat:
        return 0
    src_path = target_mat.get("source_pdf_path")
    siblings = [m for m in materials if src_path and m.get("source_pdf_path") == src_path] or [target_mat]
    for m in siblings:
        title = (m.get("title") or "").strip()
        if re.search(r"第一章|第\s*1\s*章|Chapter\s*1\b", title, re.IGNORECASE) and (m.get("page_start") or 0) > 1:
            return int(m["page_start"]) - 1
    # Fallback: if target chapter starts at p.12+ and is a bookmarked textbook, frontmatter is usually p_start - 1 when Ch1
    return 0


def _resolve_preview_pages(mat: dict | None, pages_spec: str, page_kind: str, offset: int) -> tuple[list[dict], int]:
    """Convert user-entered book pages or PDF pages into paired (book_page, pdf_page) anchors."""
    if not mat:
        return [], offset
    total_pages = int(mat.get("page_count") or 1)
    pdf_path = mat.get("source_pdf_path")
    if pdf_path and Path(pdf_path).is_file():
        try:
            import pymupdf
            with pymupdf.open(pdf_path) as d:
                total_pages = d.page_count
        except Exception:
            pass

    p_start = int(mat.get("page_start") or 1)
    p_end = int(mat.get("page_end") or min(total_pages, p_start + 3))
    raw_spec = (pages_spec or "").strip()

    if not raw_spec:
        pdf_pages = list(range(p_start, min(p_end, p_start + 2) + 1))
    else:
        parsed = _parse_page_indices(raw_spec, total_pages + max(0, offset), max_pages=6)
        raw_nums = [idx + 1 for idx in parsed]
        if page_kind == "book" and offset > 0:
            pdf_pages = [max(1, min(total_pages, bp + offset)) for bp in raw_nums]
        else:
            pdf_pages = [max(1, min(total_pages, pp)) for pp in raw_nums]

    # Deduplicate preserving order
    seen: set[int] = set()
    uniq_pdf: list[int] = []
    for pp in pdf_pages:
        if pp not in seen:
            seen.add(pp)
            uniq_pdf.append(pp)

    anchors = [
        {
            "pdf_page": pp,
            "book_page": max(1, pp - offset) if offset > 0 else pp,
            "material_id": mat["material_id"],
        }
        for pp in uniq_pdf[:4]
    ]
    return anchors, offset


def generate_preclass_preview(
    store,
    workspace_id: str,
    *,
    material_id: str | None = None,
    pages: str = "",
    page_kind: str = "book",
    book_page_offset: int | None = None,
    topic: str | None = None,
    minutes: int = 10,
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Generate a compact 3-card 10-min Pre-Class Preview Pack anchored to real scanned pages."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=True)
    target_mat = next((m for m in materials if m["material_id"] == material_id), None) if material_id else None
    if target_mat is None and materials:
        # Prefer first textbook chapter or teacher note
        target_mat = next((m for m in materials if m["kind"] == "textbook"), materials[0])

    eff_offset = int(book_page_offset) if book_page_offset is not None else _infer_book_page_offset(materials, target_mat)
    anchors, eff_offset = _resolve_preview_pages(target_mat, pages, page_kind, eff_offset)
    for a in anchors:
        a["image_url"] = (
            f"/api/study/courses/{workspace_id}/materials/{a['material_id']}/page-image?page={a['pdf_page']}"
            if (target_mat and target_mat.get("has_source_pdf")) else None
        )

    # Pull source excerpt (and quickly local-OCR first target scanned page if chapter only has bookmark outline!)
    excerpt = (target_mat.get("content_text") or "")[:1800] if target_mat else ""
    if target_mat and target_mat.get("source_pdf_path") and Path(target_mat["source_pdf_path"]).is_file() and anchors:
        if "章节目录（PDF 书签）" in excerpt and "正文 OCR 提取" not in excerpt:
            try:
                import pymupdf
                from . import local_latex
                with pymupdf.open(target_mat["source_pdf_path"]) as doc:
                    pno = anchors[0]["pdf_page"]
                    if 1 <= pno <= doc.page_count:
                        pix = doc[pno - 1].get_pixmap(dpi=135, alpha=False)
                        _, otxt = local_latex._ocr_rapidocr(pix.tobytes("png"))
                        if otxt and otxt.strip():
                            excerpt = f"{excerpt}\n\n[扫描原页 p.{pno} 快速摘录]\n{otxt.strip()[:1200]}"
            except Exception:
                pass

    focus_topic = (topic or "").strip() or (target_mat["title"] if target_mat else course["title"])
    profile = sync_personal_profile(store, workspace_id)
    weak_points = [w["topic"] for w in (profile.get("weak_points") or []) if w.get("status") != "mastered"][:5]

    first_anchor = anchors[0] if anchors else {"book_page": 1, "pdf_page": 1}
    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + focus_topic)
    is_analysis_math = bool(re.search(r"确界|极限|实数|连续|完备|数分|数学分析|sup|inf|limit|epsilon|ε", focus_topic + " " + course["title"] + " " + excerpt, re.IGNORECASE))

    pack: dict | None = None
    generated_by = "offline"

    if client is not None:
        sys_prompt = (
            "You are a brilliant university STEM professor designing a ZERO-FLUFF 10-minute Pre-Class Preview Pack (课前10分钟防掉线预习卡).\n"
            "Goal: Prevent students from zoning out in minute 10 of class by pairing intuition + exact definition + interactive counterexample/proof-step checks.\n"
            "Rules:\n"
            "1. Keep EVERY text short and scannable (NO long essays!). Wrap all math in `$...$` or `$$...$$`.\n"
            "2. Produce EXACTLY 3 interactive checks mixing: (a) a True/False counterexample trap, (b) a proof-step gap diagnosis (e.g., forgetting least-upper-bound ε-step), and (c) a prerequisite quantifier/condition check.\n"
            "3. Each check MUST have `step_label` naming the exact proof step or prerequisite being tested.\n"
            "Return STRICT JSON ONLY:\n"
            '{"intuition": "2-3 sentences: geometric/life intuition + historical pain-point hook", '
            '"formal_definition": "crisp core definition/theorem in Markdown+LaTeX", '
            '"symbols": [{"symbol": "$\\\\sup A$", "meaning": "concise plain meaning"}], '
            '"proof_scaffold": "backward scratchpad (how to find ε/δ or N) -> forward proof structure", '
            '"checks": [{"id": "c1", "kind": "counterexample"|"proof_step"|"prerequisite", "step_label": "short step name", '
            '"prompt": "short sharp question", "options": ["A. ...", "B. ...", "C. ...", "D. ..."], '
            '"answer": "B", "explanation": "concise counterexample or proof-step fix"}], '
            '"suggested_questions": ["question 1 to listen for in class", "question 2"]}'
            + ("\nWrite all fields in crisp Simplified Chinese." if zh else "")
        )
        user_prompt = (
            f"Course: {course['title']}\nTarget Chapter/Topic: {focus_topic}\nPrep Time: {minutes} minutes\n"
            f"Page Anchors: Book p.{first_anchor['book_page']} (PDF p.{first_anchor['pdf_page']})\n"
            f"Student's Existing Weak Points: {', '.join(weak_points) if weak_points else 'None yet'}\n\n"
            f"=== UPLOADED TEXTBOOK / NOTE EXCERPT ===\n{excerpt or '(No text yet)'}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2000)
            parsed = _extract_json_block(reply.content)
            if isinstance(parsed, dict) and isinstance(parsed.get("checks"), list) and parsed.get("checks"):
                clean_checks = []
                for idx, ch in enumerate(parsed["checks"][:3], start=1):
                    opts = [str(o).strip() for o in (ch.get("options") or [])[:4] if str(o).strip()]
                    if len(opts) < 2:
                        continue
                    ans = str(ch.get("answer") or "A").strip().upper()[:1]
                    if ans not in ("A", "B", "C", "D"):
                        ans = "A"
                    clean_checks.append({
                        "id": str(ch.get("id") or f"c{idx}"),
                        "kind": str(ch.get("kind") or "proof_step"),
                        "step_label": str(ch.get("step_label") or f"关键步骤 {idx}")[:60],
                        "prompt": str(ch.get("prompt") or "").strip(),
                        "options": opts,
                        "answer": ans,
                        "explanation": str(ch.get("explanation") or "").strip(),
                        "book_page": first_anchor["book_page"],
                        "pdf_page": first_anchor["pdf_page"],
                    })
                if clean_checks:
                    pack = {
                        "intuition": str(parsed.get("intuition") or "").strip(),
                        "formal_definition": str(parsed.get("formal_definition") or "").strip(),
                        "symbols": [
                            {"symbol": str(s.get("symbol") or ""), "meaning": str(s.get("meaning") or "")}
                            for s in (parsed.get("symbols") or [])[:6] if isinstance(s, dict)
                        ],
                        "proof_scaffold": str(parsed.get("proof_scaffold") or "").strip(),
                        "checks": clean_checks,
                        "suggested_questions": [str(q).strip() for q in (parsed.get("suggested_questions") or [])[:3] if str(q).strip()],
                        "show_epsilon_widget": is_analysis_math,
                    }
                    generated_by = reply.model or client.model or "live-llm"
        except Exception:
            pass

    if pack is None:
        # High-signal offline fallback (tailored cleanly for Mathematical Analysis or general courses!)
        if is_analysis_math:
            pack = {
                "intuition": (
                    "为什么数学家要发明「上确界 $\\sup A$」而不是直接用「最大值 $\\max A$」？"
                    "想象开区间 $(0, 1)$：里面的数无限逼近 $1$ 却永远碰不到 $1$，所以没有最大值，但 $1$ 是它「紧贴着天花板的最小上界」。"
                    "柯西与戴德金正是用确界原理补齐了有理数轴上的“缝隙”，才让微积分的极限大厦不再坍塌。"
                ),
                "formal_definition": (
                    "设 $S \\subseteq \\mathbb{R}$ 非空，称实数 $\\beta$ 为 $S$ 的**上确界**（记作 $\\beta = \\sup S$），当且仅当同时满足：\n"
                    "1. **上界性**：$\\forall x \\in S,\\; x \\le \\beta$；\n"
                    "2. **最小性（$\\varepsilon$ 刻画）**：$\\forall \\varepsilon > 0,\\; \\exists x_0 \\in S$，使得 $x_0 > \\beta - \\varepsilon$。"
                ),
                "symbols": [
                    {"symbol": "$\\forall \\varepsilon > 0$", "meaning": "任给一个无论多小的正容差（对手出题）"},
                    {"symbol": "$\\exists x_0 \\in S$", "meaning": "总能在集合里挑出一个具体元素回击（我方构造）"},
                    {"symbol": "$\\sup S / \\inf S$", "meaning": "最小上界（上确界）/ 最大下界（下确界）"},
                    {"symbol": "$A + B$", "meaning": "点集和 $\\{x + y \\mid x \\in A,\\; y \\in B\\}$"},
                ],
                "proof_scaffold": (
                    "**草稿纸逆向拆步 → 卷面正向书写**：\n"
                    "- **逆向找构造**：想让 $x_0 + y_0 > \\alpha + \\beta - \\varepsilon$，把总误差 $\\varepsilon$ 对半拆成 $\\frac{\\varepsilon}{2} + \\frac{\\varepsilon}{2}$，分别对 $\\sup A$ 和 $\\sup B$ 用一次最小性！\n"
                    "- **正向写满两步**：第一步证上界（$\\forall z=x+y \\in A+B,\\; z \\le \\alpha+\\beta$）；第二步证最小性（任给 $\\varepsilon>0$，取 $x_0>\\alpha-\\varepsilon/2, y_0>\\beta-\\varepsilon/2$ 相加）。"
                ),
                "checks": [
                    {
                        "id": "c1", "kind": "counterexample", "step_label": "有上界≠有最大数（反例辨析）",
                        "prompt": "判断：若非空实数集 $A \\subseteq \\mathbb{R}$ 有上界，则 $A$ 一定有最大数 $\\max A$，且 $\\sup A \\in A$？",
                        "options": [
                            "A. 成立，由确界原理保证最大数必存在",
                            "B. 伪命题！反例 $A = (0, 1)$ 有上确界 $\\sup A = 1$，但 $1 \\notin A$ 且无最大数",
                            "C. 只要 $A$ 无限就一定有最大数",
                            "D. 只有离散点集才没有上确界",
                        ],
                        "answer": "B",
                        "explanation": "经典反例 $A = (0, 1)$ 或 $A = \\{1 - 1/n\\}$：有上界且 $\\sup A = 1$，但 $1 \\notin A$，因此不存在最大数。",
                        "book_page": first_anchor["book_page"], "pdf_page": first_anchor["pdf_page"],
                    },
                    {
                        "id": "c2", "kind": "proof_step", "step_label": "漏证最小性 (ε 定义步骤)",
                        "prompt": "证明 $\\sup(A+B) = \\alpha + \\beta$ 时，某同学只写出「对任意 $x\\in A, y\\in B$ 有 $x+y \\le \\alpha+\\beta$」就下结论，这步够不够？",
                        "options": [
                            "A. 够了，不等式已经成立",
                            "B. 不够！只证出 $\\alpha+\\beta$ 是上界，还缺第二步「$\\forall \\varepsilon>0, \\exists x_0+y_0 > \\alpha+\\beta-\\varepsilon$」证明它是最小上界",
                            "C. 不够，还需要证明 $A, B$ 都是闭区间",
                            "D. 只需要再验证 $x=y$ 的情况即可",
                        ],
                        "answer": "B",
                        "explanation": "这是《数学分析》第一章最高频丢分点！只证上界只能得出 $\\sup(A+B) \\le \\alpha+\\beta$，必须用 $\\varepsilon/2$ 构造才能把 $\\le$ 升级成 $=$。",
                        "book_page": first_anchor["book_page"], "pdf_page": first_anchor["pdf_page"],
                    },
                    {
                        "id": "c3", "kind": "prerequisite", "step_label": "量词否定（∀ 与 ∃ 互换）",
                        "prompt": "前置体检：「$\\forall x \\in S,\\; x \\le M$（$M$ 是 $S$ 的上界）」的严格数学否定命题是什么？",
                        "options": [
                            "A. $\\forall x \\in S,\\; x > M$",
                            "B. $\\exists x_0 \\in S,\\; x_0 > M$",
                            "C. $\\exists x_0 \\in S,\\; x_0 \\ge M$",
                            "D. $M \\notin S$",
                        ],
                        "answer": "B",
                        "explanation": "否定全称量词 $\\forall$ 必须变为存在量词 $\\exists$，同时 $\\le$ 变为严格大于 $>$。反证法证明最小性全靠这一步！",
                        "book_page": first_anchor["book_page"], "pdf_page": first_anchor["pdf_page"],
                    },
                ],
                "suggested_questions": [
                    "老师讲「确界原理」时，如果把实数集 $\\mathbb{R}$ 换成有理数集 $\\mathbb{Q}$，为什么原理就失效了？",
                    "证明 $\\sup(A+B) = \\sup A + \\sup B$ 时，为什么要把 $\\varepsilon$ 拆成 $\\varepsilon/2$，拆成 $\\varepsilon/3$ 行不行？",
                ],
                "show_epsilon_widget": True,
            }
        else:
            pack = {
                "intuition": f"课前 10 分钟先抓住《{focus_topic}》解决的核心问题：不要一上来死背细节，先问自己“没有这个概念之前，旧方法卡在哪里？”",
                "formal_definition": excerpt[:420] or f"围绕《{focus_topic}》梳理核心定义、适用前提与边界条件。",
                "symbols": [{"symbol": focus_topic[:18], "meaning": "本节核心概念（结合教材原文核对记号）"}],
                "proof_scaffold": "先写已知条件与前提假设 → 列出要验证的目标结论 → 检查最容易漏掉的边界或反例条件。",
                "checks": [
                    {
                        "id": "c1", "kind": "prerequisite", "step_label": "前提条件核对",
                        "prompt": f"学习「{focus_topic}」时，应用核心定理/方法前最先应该检查什么？",
                        "options": [
                            "A. 定理成立的全部前提假设与定义域边界",
                            "B. 直接代入数字算答案",
                            "C. 只看特例不看一般条件",
                            "D. 跳过符号定义直接背结论",
                        ],
                        "answer": "A",
                        "explanation": "90% 的大学专业课丢分来自忽略定理前提或边界条件。",
                        "book_page": first_anchor["book_page"], "pdf_page": first_anchor["pdf_page"],
                    },
                ],
                "suggested_questions": [
                    f"《{focus_topic}》这个结论如果去掉其中一个前提条件，有没有最简单的反例？",
                    "这节内容和前面哪一章的概念联系最紧密？",
                ],
                "show_epsilon_widget": False,
            }

    preview_title = f"📖 课前预习 · {focus_topic[:36]}" + (f" (纸书p.{first_anchor['book_page']}/PDF p.{first_anchor['pdf_page']})" if anchors else "")
    saved = store.create_course_preview(
        workspace_id,
        material_id=target_mat["material_id"] if target_mat else None,
        title=preview_title,
        topic=focus_topic,
        book_page_offset=eff_offset,
        anchors=anchors,
        pack=pack,
        generated_by=generated_by,
    )
    return saved


def submit_preclass_preview(
    store,
    workspace_id: str,
    preview_id: str,
    *,
    answers: dict[str, str] | None = None,
    reasons: dict[str, str] | None = None,
    classroom_questions: list[str] | None = None,
) -> dict:
    """Grade Pre-Class Preview checks, save circled classroom doubts, and push preview_gaps to Personal Profile!"""
    prev = store.get_course_preview(preview_id)
    if not prev or prev["workspace_id"] != workspace_id:
        raise LookupError("Pre-class preview not found.")

    pack = prev.get("pack") or {}
    checks = pack.get("checks") or []
    ans_map = dict(prev.get("answers") or {})
    if answers:
        for k, v in answers.items():
            ans_map[str(k)] = str(v).strip().upper()
    reason_map = dict(reasons or {})

    graded_items: list[dict] = []
    gaps: list[dict] = []
    correct_count = 0
    for ch in checks:
        cid = ch["id"]
        user_ans = (ans_map.get(cid) or "").strip().upper()[:1]
        expected = (ch.get("answer") or "A").strip().upper()[:1]
        is_ok = bool(user_ans) and (user_ans == expected)
        if is_ok:
            correct_count += 1
        item = {
            "id": cid,
            "step_label": ch.get("step_label") or cid,
            "user_answer": user_ans,
            "expected": expected,
            "correct": is_ok,
            "reason": (reason_map.get(cid) or "").strip(),
            "explanation": ch.get("explanation") or "",
            "book_page": ch.get("book_page"),
            "pdf_page": ch.get("pdf_page"),
        }
        graded_items.append(item)
        if not is_ok:
            gaps.append({
                "check_id": cid,
                "topic": f"{prev['topic'][:28]} · {item['step_label']}",
                "step": item["step_label"],
                "prompt": (ch.get("prompt") or "")[:180],
                "user_answer": user_ans or "未作答",
                "expected": expected,
                "explanation": item["explanation"][:260],
                "book_page": item["book_page"],
                "pdf_page": item["pdf_page"],
            })

    clean_qs = [str(q).strip() for q in (classroom_questions if classroom_questions is not None else prev.get("classroom_questions") or []) if str(q).strip()][:8]
    updated = store.update_course_preview(
        workspace_id, preview_id,
        answers=ans_map, classroom_questions=clean_qs, preview_gaps=gaps, status="completed",
    )

    # Sync preview_gaps directly into Personal Learning Profile weak_points so post-class Socratic Tutor targets them!
    sync_personal_profile(store, workspace_id)

    return {
        "preview": updated,
        "graded": graded_items,
        "correct_count": correct_count,
        "total_checks": len(checks),
        "preview_gaps": gaps,
    }
