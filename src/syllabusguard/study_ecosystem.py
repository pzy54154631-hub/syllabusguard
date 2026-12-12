"""Study-tool ecosystem integrations & visual learning engines for SyllabusGuard.

Connects SyllabusGuard's local SQLite course workspace cleanly to the tools university
students actually use every day:
1. Interactive Course Knowledge & Weakness Mindmap + XMind/Markmap/Mermaid export
2. Obsidian Bi-Directional Vault (.zip) with native JSON Canvas v1.0 spatial map
3. Notion / Yuque (语雀) Exam Progress Database Exporter (UTF-8 BOM CSV + Markdown)
4. NotebookLM-Style 2-Host Audio Overview Podcast Generator (Markdown + SRT + Browser TTS)
5. Overleaf 1-Click Direct LaTeX Launch Payload Builder
6. Pomodoro Focus Session Logger & 12-Week GitHub-Style Study Activity Heatmap
"""
from __future__ import annotations

import base64
import csv
import io
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone
from time import monotonic

from . import local_latex, study_advanced, study_notebook


def _safe_filename(name: str, fallback: str = "course", max_len: int = 44) -> str:
    clean = re.sub(r'[\\/:*?"<>|\r\n]+', "_", (name or "").strip())
    clean = re.sub(r"\s+", "_", clean).strip("._ ")
    return (clean[:max_len] or fallback)


def _strip_latex_for_speech(text: str) -> str:
    """Turn common math notation into natural spoken text for browser TTS / podcasts."""
    s = (text or "").replace("\r\n", "\n")
    s = re.sub(r"<think>[\s\S]*?</think>\s*", "", s, flags=re.IGNORECASE)
    replacements = [
        (r"\\sup\b", "上确界 sup "),
        (r"\\inf\b", "下确界 inf "),
        (r"\\forall\b", "对任意 "),
        (r"\\exists\b", "存在 "),
        (r"\\varepsilon|\\epsilon", "epsilon "),
        (r"\\delta\b", "delta "),
        (r"\\mathbb\{R\}", "实数集 R "),
        (r"\\mathbb\{Q\}", "有理数集 Q "),
        (r"\\mathbb\{N\}", "自然数集 N "),
        (r"\\subseteq|\\subset", "包含于 "),
        (r"\\in\b", "属于 "),
        (r"\\notin\b", "不属于 "),
        (r"\\le|\\leq", "小于等于 "),
        (r"\\ge|\\geq", "大于等于 "),
        (r"\\neq", "不等于 "),
        (r"\\to|\\rightarrow", "趋近于 "),
        (r"\\infty", "无穷大 "),
        (r"\\lim\b", "极限 "),
        (r"\\sum\b", "求和 "),
        (r"\\int\b", "积分 "),
        (r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1 除以 \2"),
    ]
    for pat, rep in replacements:
        s = re.sub(pat, rep, s)
    s = re.sub(r"\\(?:text|mathbf|mathrm|mathcal)\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\$\$|\$", "", s)
    s = re.sub(r"\\[a-zA-Z]+", " ", s)
    s = re.sub(r"[{}*_`#]+", "", s)
    return re.sub(r"\s+", " ", s).strip()


# =========================================================================
# 1. Interactive Course Knowledge & Weakness Mindmap + Canvas / XMind / Mermaid
# =========================================================================

_CN_NUM = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _parse_chapter_order(title: str) -> int:
    """Extract numeric chapter index (第一章 -> 1, 第二十一章 -> 21, Chapter 4 -> 4) for natural sorting."""
    m_ar = re.search(r"(?:第\s*|Chapter\s*|Ch\.?\s*)(\d{1,3})\s*(?:章|讲|节)?", title or "", re.IGNORECASE)
    if m_ar:
        return int(m_ar.group(1))
    m_cn = re.search(r"第([一二三四五六七八九十零]{1,4})[章讲节]", title or "")
    if m_cn:
        s = m_cn.group(1)
        if s == "十":
            return 10
        if "十" in s:
            parts = s.split("十", 1)
            tens = _CN_NUM.get(parts[0], 1) if parts[0] else 1
            ones = _CN_NUM.get(parts[1], 0) if parts[1] else 0
            return tens * 10 + ones
        return _CN_NUM.get(s[0], 999)
    return 999


def _extract_subsection_pills(material_text: str) -> list[str]:
    """Pull clean §1 / §2 / section titles from bookmarked textbook outline text."""
    pills: list[str] = []
    for line in (material_text or "").splitlines():
        m = re.match(r"^\s*[-*•]\s*(§\s*\d+[^\(\n]{1,36})", line)
        if m:
            lbl = re.sub(r"\s+", " ", m.group(1)).strip()
            if lbl and lbl not in pills:
                pills.append(lbl)
        if len(pills) >= 4:
            break
    return pills


def build_course_mindmap(store, workspace_id: str) -> dict:
    """Build a mastery-colored Course Knowledge Graph + Obsidian Canvas + XMind MD + Mermaid."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    previews = store.list_course_previews(workspace_id)
    notes = store.list_course_notes(workspace_id)
    profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)

    weak_points = list((profile or {}).get("weak_points") or [])
    mastered_set = {m.strip().lower() for m in ((profile or {}).get("mastered_points") or []) if m}
    generic_stop = study_notebook._tokens(course["title"]) | {
        "第五版", "第四版", "第三版", "上册", "下册", "华东师大", "章节目录", "书签", "pdf", "note", "notes", "textbook",
        "性质", "概念", "定义", "应用", "及其", "函数", "原理",
    }

    # Build branches: prioritize high-risk weak points / preview gaps, then textbook/note chapters!
    branches: list[dict] = []

    # Branch 0 (if any active weak points / due mistakes): High-Priority Focus Cluster
    active_wps = [w for w in weak_points if w.get("status") != "mastered"]
    due_recs = [r for r in records if r.get("is_due")]
    if active_wps or due_recs:
        kids = []
        seen_k: set[str] = set()
        for w in active_wps[:6]:
            lbl = w["topic"].strip()
            if lbl.lower() in seen_k:
                continue
            seen_k.add(lbl.lower())
            kids.append({
                "id": f"wp_{w.get('id') or len(kids)}",
                "label": lbl[:46],
                "status": "weak",
                "detail": (w.get("note") or "")[:140],
                "action_topic": lbl,
            })
        for r in due_recs[:5]:
            lbl = r["topic"].strip()
            if lbl.lower() in seen_k:
                continue
            seen_k.add(lbl.lower())
            kids.append({
                "id": f"due_{r['record_id'][:6]}",
                "label": lbl[:46],
                "status": "weak",
                "detail": f"[{r.get('ebbinghaus_stage') or '到期'}] {r['mistake_summary'][:100]}",
                "action_topic": lbl,
            })
        branches.append({
            "id": "br_weak_focus",
            "label": f"🔴 高危薄弱点 & 预习盲区 ({len(kids)})",
            "kind": "weak_cluster",
            "status": "weak",
            "material_id": None,
            "page_span": "",
            "action_topic": kids[0]["action_topic"] if kids else course["title"],
            "children": kids,
        })

    # Chapter / Material branches sorted naturally by chapter number (第一章 -> 第二章 -> ...)
    kind_rank = {"textbook": 0, "teacher_notes": 1, "slides": 2, "syllabus": 3, "exam": 4, "homework": 5}
    sorted_mats = sorted(
        materials,
        key=lambda m: (kind_rank.get(m["kind"], 9), _parse_chapter_order(m["title"]), m.get("page_start") or 9999, m["title"]),
    )
    for m in sorted_mats[:10]:
        m_title = m["title"].strip()
        short_label = re.sub(r"^.*?\s*[·•]\s*", "", m_title).strip() or m_title
        if len(short_label) > 28:
            short_label = short_label[:27] + "…"
        span = f"p.{m['page_start']}-{m['page_end']}" if (m.get("page_start") and m.get("page_end")) else f"{m.get('page_count') or 1}p"
        sub_pills = _extract_subsection_pills(m.get("content_text") or "")
        # Chapter-specific tokens ONLY (excluding generic course/edition words so unrelated chapters stay blue!)
        specific_text = f"{short_label} {' '.join(sub_pills)}"
        m_tokens = study_notebook._tokens(specific_text) - generic_stop

        matched_prev = [p for p in previews if p.get("material_id") == m["material_id"]]
        prev_has_gap = any((p.get("preview_gaps") or []) for p in matched_prev)
        matched_weak = [
            w for w in active_wps
            if m_tokens and (m_tokens & (study_notebook._tokens(w["topic"] + " " + (w.get("note") or "")) - generic_stop))
        ]
        matched_recs = [
            r for r in records
            if r["status"] != "mastered" and m_tokens and (m_tokens & (study_notebook._tokens(r["topic"] + " " + r["mistake_summary"]) - generic_stop))
        ]
        is_mastered = any(t.strip().lower() in mastered_set for t in (m.get("topics") or []))

        if prev_has_gap or matched_weak or matched_recs:
            st = "weak"
        elif matched_prev:
            st = "reviewing"
        elif is_mastered:
            st = "mastered"
        else:
            st = "neutral"

        children = []
        for pv in matched_prev[:2]:
            gap_n = len(pv.get("preview_gaps") or [])
            children.append({
                "id": f"pv_{pv['preview_id'][:6]}",
                "label": f"📖 {pv['topic'][:22]}" + (f" (盲区{gap_n})" if gap_n else " ✓"),
                "status": "weak" if gap_n else "mastered",
                "detail": pv["title"],
                "action_topic": pv["topic"],
            })
        for sp in sub_pills[:3]:
            if any(sp[:8] in (c["label"] or "") for c in children):
                continue
            sp_toks = study_notebook._tokens(sp) - generic_stop
            sp_weak = bool(sp_toks and any(sp_toks & (study_notebook._tokens(w["topic"]) - generic_stop) for w in matched_weak))
            children.append({
                "id": f"sub_{m['material_id'][:6]}_{len(children)}",
                "label": sp[:32],
                "status": "weak" if sp_weak else ("reviewing" if matched_prev else "neutral"),
                "detail": f"{m['title']} ({span})",
                "action_topic": sp,
            })
        if not children:
            for t in (m.get("topics") or []):
                if re.search(r"章节目录|PDF\s*书签|第五版|上册|下册", t, re.IGNORECASE):
                    continue
                t_low = t.strip().lower()
                t_st = "weak" if any(t_low in (w["topic"] or "").lower() for w in matched_weak) else (
                    "mastered" if t_low in mastered_set else "neutral"
                )
                children.append({
                    "id": f"tp_{m['material_id'][:6]}_{len(children)}",
                    "label": t[:32],
                    "status": t_st,
                    "detail": f"{m['title']} ({span})",
                    "action_topic": t,
                })
                if len(children) >= 3:
                    break

        branches.append({
            "id": f"mat_{m['material_id'][:8]}",
            "label": short_label,
            "full_title": m_title,
            "kind": m["kind"],
            "status": st,
            "material_id": m["material_id"],
            "page_span": span,
            "action_topic": short_label,
            "children": children[:4],
        })

    if mastered_set:
        m_kids = [
            {"id": f"ms_{i}", "label": t[:38], "status": "mastered", "detail": "已攻克考点", "action_topic": t}
            for i, t in enumerate(list((profile or {}).get("mastered_points") or [])[:6])
        ]
        branches.append({
            "id": "br_mastered",
            "label": f"🟢 已攻克考点 ({len(m_kids)})",
            "kind": "mastered_cluster",
            "status": "mastered",
            "material_id": None,
            "page_span": "",
            "action_topic": m_kids[0]["action_topic"] if m_kids else course["title"],
            "children": m_kids,
        })

    # 1. XMind / Markmap / MarginNote Markdown Outline
    status_emoji = {"weak": "🔴", "reviewing": "🟡", "mastered": "🟢", "neutral": "📘"}
    md_lines = [f"# {course['title']}"]
    for br in branches:
        sp = f" ({br['page_span']})" if br.get("page_span") else ""
        md_lines.append(f"## {status_emoji.get(br['status'], '📘')} {br['label']}{sp}")
        for ch in br.get("children") or []:
            md_lines.append(f"### {status_emoji.get(ch['status'], '•')} {ch['label']}")
            if ch.get("detail") and ch["detail"] != ch["label"]:
                md_lines.append(f"- {ch['detail']}")
    xmind_markdown = "\n".join(md_lines) + "\n"

    # 2. Mermaid Mindmap / Flowchart (safe quoted node labels!)
    mmd_lines = ["flowchart LR", f'  ROOT["{course["title"].replace(chr(34), chr(39))}"]']
    for idx, br in enumerate(branches):
        bid = f"B{idx}"
        blbl = br["label"].replace('"', "'")
        mmd_lines.append(f'  ROOT --> {bid}["{status_emoji.get(br["status"], "")} {blbl}"]')
        for j, ch in enumerate((br.get("children") or [])[:4]):
            cid = f"B{idx}_{j}"
            clbl = ch["label"].replace('"', "'")
            mmd_lines.append(f'  {bid} --> {cid}["{clbl}"]')
    mermaid_code = "\n".join(mmd_lines) + "\n"

    # 3. Obsidian Native JSON Canvas v1.0 (.canvas)
    canvas_color = {"weak": "1", "reviewing": "3", "mastered": "4", "neutral": "5"}
    c_nodes = [{
        "id": "node_root",
        "type": "text",
        "x": -360,
        "y": max(0, (len(branches) - 1) * 90),
        "width": 300,
        "height": 110,
        "color": "6",
        "text": f"# {course['title']}\n\n📚 资料：{len(materials)} · 🔴 薄弱：{len(active_wps)} · ✨ 笔记：{len(notes)}",
    }]
    c_edges = []
    for idx, br in enumerate(branches):
        y = idx * 185
        nid = f"node_b_{idx}"
        span_txt = f" ({br['page_span']})" if br.get("page_span") else ""
        c_nodes.append({
            "id": nid,
            "type": "text",
            "x": 40,
            "y": y,
            "width": 290,
            "height": 95,
            "color": canvas_color.get(br["status"], "5"),
            "text": f"### {br['label']}{span_txt}",
        })
        c_edges.append({
            "id": f"edge_r_{idx}",
            "fromNode": "node_root", "fromSide": "right",
            "toNode": nid, "toSide": "left",
        })
        if br.get("children"):
            kid_txt = "\n".join(f"- {status_emoji.get(c['status'], '•')} [[{c['label']}]]" for c in br["children"][:4])
            knid = f"node_k_{idx}"
            c_nodes.append({
                "id": knid,
                "type": "text",
                "x": 410,
                "y": y,
                "width": 310,
                "height": 115,
                "color": canvas_color.get(br["status"], "5"),
                "text": kid_txt,
            })
            c_edges.append({
                "id": f"edge_b_{idx}",
                "fromNode": nid, "fromSide": "right",
                "toNode": knid, "toSide": "left",
            })
    obsidian_canvas = {"nodes": c_nodes, "edges": c_edges}

    return {
        "course_title": course["title"],
        "root": {
            "id": "root",
            "label": course["title"],
            "stats": {
                "materials": len(materials),
                "weak": len(active_wps),
                "due_mistakes": len(due_recs),
                "mastered": len(mastered_set),
                "previews": len(previews),
            },
        },
        "branches": branches,
        "xmind_markdown": xmind_markdown,
        "mermaid": mermaid_code,
        "obsidian_canvas": obsidian_canvas,
    }


# =========================================================================
# 2. Obsidian Bi-Directional Vault (.zip) Exporter (with .canvas + [[links]])
# =========================================================================

def export_obsidian_vault_zip(store, workspace_id: str) -> dict:
    """Package the entire course workspace into a ready-to-open Obsidian Vault (.zip)."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=False)
    records = store.list_assessment_records(workspace_id)
    previews = store.list_course_previews(workspace_id)
    notes = store.list_course_notes(workspace_id)
    podcasts = store.list_course_podcasts(workspace_id)
    profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)
    mindmap = build_course_mindmap(store, workspace_id)

    course_slug = _safe_filename(course["title"], "Course")
    buf = io.BytesIO()
    written_files: list[str] = []

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        def _put(rel_path: str, content: str):
            full = f"{course_slug}_Obsidian/{rel_path}"
            zf.writestr(full, content.encode("utf-8"))
            written_files.append(full)

        # 1. Native Obsidian Canvas + XMind/Markmap Outline
        _put("00_课程知识全景.canvas", json.dumps(mindmap["obsidian_canvas"], ensure_ascii=False, indent=2))
        _put("00_思维导图_XMind_Markmap.md", mindmap["xmind_markdown"])

        # 2. Pre-Class Previews
        prev_links = []
        for idx, pv in enumerate(previews, start=1):
            fname = f"01_课前预习/{idx:02d}_{_safe_filename(pv['topic'], 'preview')}.md"
            stem = fname.rsplit("/", 1)[-1][:-3]
            prev_links.append(f"- [[{stem}]]（盲区：{len(pv.get('preview_gaps') or [])}）")
            pack = pv.get("pack") or {}
            gaps_md = "\n".join(
                f"> [!warning] 课前盲区：{g.get('step')}\n> {g.get('explanation', '')}\n"
                for g in (pv.get("preview_gaps") or [])
            )
            qs_md = "\n".join(f"- [ ] {q}" for q in (pv.get("classroom_questions") or pack.get("suggested_questions") or []))
            body = (
                f"---\ntitle: \"{pv['title'].replace(chr(34), chr(39))}\"\ntags: [syllabusguard, 课前预习, {course_slug}]\n"
                f"book_page_offset: {pv.get('book_page_offset', 0)}\n---\n\n"
                f"# {pv['title']}\n\n"
                f"> [!tip] 破冰直觉\n> {pack.get('intuition', '')}\n\n"
                f"## 核心定义与公式\n\n{pack.get('formal_definition', '')}\n\n"
                f"## 逆向证明拆步\n\n{pack.get('proof_scaffold', '')}\n\n"
                + (f"## 预习诊断盲区\n\n{gaps_md}\n" if gaps_md else "")
                + f"## 带进教室的问题\n\n{qs_md}\n"
            )
            _put(fname, body)

        # 3. Ebbinghaus Mistake Book
        rec_links = []
        for idx, r in enumerate(records, start=1):
            fname = f"02_错题本/{idx:02d}_{_safe_filename(r['topic'], 'mistake')}.md"
            stem = fname.rsplit("/", 1)[-1][:-3]
            due_tag = "ebbinghaus/due" if r.get("is_due") else f"status/{r['status']}"
            rec_links.append(f"- [[{stem}]] — `{r.get('ebbinghaus_stage') or r['status']}`")
            body = (
                f"---\ntitle: \"{r['title'].replace(chr(34), chr(39))}\"\ntopic: \"{r['topic'].replace(chr(34), chr(39))}\"\n"
                f"status: {r['status']}\nreview_count: {r.get('review_count', 0)}\nnext_review: {r.get('next_review_at') or ''}\n"
                f"tags: [syllabusguard, 错题本, {due_tag}]\n---\n\n"
                f"# {r['title']} · {r['topic']}\n\n"
                f"## 题目与错误摘要\n\n{r['mistake_summary']}\n\n"
                f"> [!bug] 错因定位\n> {r.get('root_cause') or '待补充'}\n\n"
                f"> [!tip] 踩分订正与避坑\n> {r.get('correction_note') or '待补充'}\n"
            )
            _put(fname, body)

        # 4. Smart Notes & Sprint Cheat Sheets
        note_links = []
        for idx, n in enumerate(notes, start=1):
            fname = f"03_智能笔记与冲刺卡/{idx:02d}_{_safe_filename(n['title'], 'note')}.md"
            stem = fname.rsplit("/", 1)[-1][:-3]
            note_links.append(f"- [[{stem}]]")
            body = (
                f"---\ntitle: \"{n['title'].replace(chr(34), chr(39))}\"\ngenerated_by: {n.get('generated_by', 'offline')}\n"
                f"tags: [syllabusguard, 智能笔记, {course_slug}]\n---\n\n"
                f"{n.get('markdown', '')}\n"
            )
            _put(fname, body)

        # 5. Podcasts (if any)
        pod_links = []
        for idx, pd in enumerate(podcasts, start=1):
            fname = f"04_考前音频播客/{idx:02d}_{_safe_filename(pd['title'], 'podcast')}.md"
            stem = fname.rsplit("/", 1)[-1][:-3]
            pod_links.append(f"- [[{stem}]]（约 {pd.get('duration_min', 4)} 分钟）")
            turns_md = "\n\n".join(f"**{t.get('speaker', 'Host')}**：{t.get('text', '')}" for t in (pd.get("turns") or []))
            _put(fname, f"---\ntitle: \"{pd['title'].replace(chr(34), chr(39))}\"\ntags: [syllabusguard, 音频播客]\n---\n\n# {pd['title']}\n\n{turns_md}\n")

        # 6. Personal Learning Profile
        wps = (profile or {}).get("weak_points") or []
        wp_md = "\n".join(f"- [ ] **[[{w['topic']}]]** ({w.get('severity', 'medium')}): {w.get('note', '')}" for w in wps) or "- 暂无"
        mp_md = "\n".join(f"- [x] [[{t}]]" for t in ((profile or {}).get("mastered_points") or [])) or "- 暂无"
        _put(
            "05_个人薄弱点档案.md",
            f"---\ntags: [syllabusguard, 学习档案, {course_slug}]\n---\n\n"
            f"# {course['title']} · 个人学习档案\n\n"
            f"> {(profile or {}).get('agent_summary', '')}\n\n"
            f"## 🔴 当前薄弱点与预习盲区\n\n{wp_md}\n\n"
            f"## 🟢 已攻克考点\n\n{mp_md}\n\n"
            f"## 个人备忘文档\n\n{(profile or {}).get('personal_doc', '')}\n",
        )

        # 7. Root Map of Content (MOC)
        mat_bullets = "\n".join(f"- `{m['kind']}` **{m['title']}** ({m.get('page_count', 1)}p)" for m in materials[:24]) or "- 暂无"
        moc = (
            f"---\ntitle: \"{course['title']} 课程总览 MOC\"\ntags: [MOC, syllabusguard, {course_slug}]\n---\n\n"
            f"# 🎓 {course['title']} · Obsidian 双链知识库主页 (MOC)\n\n"
            f"> 由 **学脉 · SyllabusGuard** 一键导出 —— 包含 [[00_课程知识全景.canvas|🗺️ Obsidian 空间画布]]、[[00_思维导图_XMind_Markmap|🧠 思维导图大纲]] 与 [[05_个人薄弱点档案|👤 个人薄弱点档案]]。\n\n"
            f"## 📖 课前预习 ({len(prev_links)})\n" + ("\n".join(prev_links) or "- 暂无") + "\n\n"
            f"## 📝 艾宾浩斯错题本 ({len(rec_links)})\n" + ("\n".join(rec_links) or "- 暂无") + "\n\n"
            f"## ✨ 智能笔记与冲刺卡 ({len(note_links)})\n" + ("\n".join(note_links) or "- 暂无") + "\n\n"
            + (f"## 🎧 考前双人播客 ({len(pod_links)})\n" + "\n".join(pod_links) + "\n\n" if pod_links else "")
            + f"## 📚 已索引课程资料 ({len(materials)})\n{mat_bullets}\n"
        )
        _put("00_课程主页_MOC.md", moc)

    raw_zip = buf.getvalue()
    return {
        "filename": f"{course_slug}_Obsidian_Vault.zip",
        "file_count": len(written_files),
        "bytes_len": len(raw_zip),
        "files": written_files,
        "zip_bytes": raw_zip,
        "zip_base64": base64.b64encode(raw_zip).decode("ascii"),
    }


# =========================================================================
# 3. Notion / Yuque (语雀) Exam Progress Database Exporter (CSV + Markdown)
# =========================================================================

def export_notion_yuque_dashboard(store, workspace_id: str) -> dict:
    """Export a Notion Database / Yuque (语雀) / Excel UTF-8 BOM CSV + Markdown table."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    materials = store.list_materials(workspace_id, include_text=False)
    records = store.list_assessment_records(workspace_id)
    previews = store.list_course_previews(workspace_id)
    profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)

    rows: list[dict] = []
    for pv in previews:
        for g in (pv.get("preview_gaps") or []):
            loc = f"纸书p.{g['book_page']}/PDF p.{g['pdf_page']}" if g.get("book_page") else ""
            rows.append({
                "知识点/条目": g.get("topic") or g.get("step") or pv["topic"],
                "来源类型": "课前预习盲区",
                "掌握状态": "🔴 待补齐",
                "优先级": "P0 高危",
                "艾宾浩斯阶段": "预习卡壳",
                "页码/出处": loc or pv["title"],
                "错因与避坑摘要": f"{g.get('step', '')}：{g.get('explanation', '')[:160]}",
                "下次复盘日": (pv.get("updated_at") or "")[:10],
            })

    for r in records:
        st_lbl = "🟢 已攻克" if r["status"] == "mastered" else ("🔴 今日到期" if r.get("is_due") else "🟡 复习中")
        rows.append({
            "知识点/条目": r["topic"],
            "来源类型": f"错题本({r['kind']})",
            "掌握状态": st_lbl,
            "优先级": "P0 必清" if (r.get("is_due") or r["kind"] == "exam") else "P1 常规",
            "艾宾浩斯阶段": r.get("ebbinghaus_stage") or r["status"],
            "页码/出处": f"{r['title']} {r.get('problem_ref') or ''}".strip(),
            "错因与避坑摘要": f"{r.get('root_cause') or ''} | {r.get('correction_note') or r['mistake_summary'][:120]}".strip(" |"),
            "下次复盘日": (r.get("next_review_at") or "")[:10],
        })

    for m in materials[:24]:
        span = f"PDF p.{m['page_start']}-{m['page_end']}" if (m.get("page_start") and m.get("page_end")) else f"{m.get('page_count', 1)}页"
        rows.append({
            "知识点/条目": m["title"],
            "来源类型": f"课程资料({m['kind']})",
            "掌握状态": "📘 已入库",
            "优先级": "P1 核心" if m["kind"] in ("textbook", "teacher_notes") else "P2 参考",
            "艾宾浩斯阶段": "资料索引",
            "页码/出处": span,
            "错因与避坑摘要": " · ".join((m.get("topics") or [])[:5]),
            "下次复盘日": "",
        })

    headers = ["知识点/条目", "来源类型", "掌握状态", "优先级", "艾宾浩斯阶段", "页码/出处", "错因与避坑摘要", "下次复盘日"]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=headers)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    csv_text = "\ufeff" + out.getvalue()  # UTF-8 BOM so Excel/WPS/Yuque/Notion read Chinese with zero mojibake!

    md_lines = [
        f"# {course['title']} · 期末通关看板（Notion / 语雀通用表）",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows[:40]:
        vals = [str(row[h]).replace("|", "\\|").replace("\n", " ")[:90] for h in headers]
        md_lines.append("| " + " | ".join(vals) + " |")

    slug = _safe_filename(course["title"], "Course")
    return {
        "filename": f"{slug}_Notion_Yuque_Board.csv",
        "row_count": len(rows),
        "csv_content": csv_text,
        "markdown_table": "\n".join(md_lines) + "\n",
    }


# =========================================================================
# 4. NotebookLM-Style 2-Host Study Podcast (Audio Overview)
# =========================================================================

def _format_srt(turns: list[dict]) -> str:
    """Export spoken podcast turns as standard .srt subtitles."""
    lines = []
    cur_sec = 0
    for idx, t in enumerate(turns, start=1):
        txt = (t.get("spoken_text") or t.get("text") or "").strip()
        dur = max(4, min(28, int(len(txt) / 5.5)))
        s0 = f"{cur_sec // 3600:02d}:{(cur_sec % 3600) // 60:02d}:{cur_sec % 60:02d},000"
        cur_sec += dur
        s1 = f"{cur_sec // 3600:02d}:{(cur_sec % 3600) // 60:02d}:{cur_sec % 60:02d},000"
        lines.append(f"{idx}\n{s0} --> {s1}\n[{t.get('speaker', 'Host')}] {txt}\n")
    return "\n".join(lines)


def generate_audio_overview_podcast(
    store,
    workspace_id: str,
    *,
    focus: str | None = None,
    style: str = "feynman_duo",
    client=None,
    ui_language: str = "zh-CN",
) -> dict:
    """Generate a lively NotebookLM-style 2-host conversational study podcast grounded in the course."""
    course = store.get_workspace(workspace_id)
    if course is None:
        raise LookupError("Course workspace not found.")

    started = monotonic()
    materials = store.list_materials(workspace_id, include_text=True)
    records = store.list_assessment_records(workspace_id)
    previews = store.list_course_previews(workspace_id)
    profile = store.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(store, workspace_id)

    clean_focus = (focus or "").strip()
    if not clean_focus:
        if previews:
            clean_focus = previews[0]["topic"]
        elif records:
            clean_focus = records[0]["topic"]
        else:
            clean_focus = course["title"]

    zh = ui_language == "zh-CN" or study_notebook._has_cjk(course["title"] + clean_focus)
    host_a = "林教授" if zh else "Prof. Lin"
    host_b = "小脉同学" if zh else "Alex"

    chunks = study_notebook.retrieve_material_context(materials, clean_focus, top_k=3)
    due_recs = [r for r in records if r["status"] != "mastered"][:4]
    active_gaps = [g for pv in previews[:2] for g in (pv.get("preview_gaps") or [])][:4]

    turns: list[dict] = []
    generated_by = "offline"

    if client is not None:
        mat_ctx = "\n".join(f"- [{c['title']}] {c['excerpt'][:360]}" for c in chunks) or "- 课程综合材料"
        gap_ctx = "\n".join(f"- 预习盲区「{g.get('step')}」: {g.get('explanation', '')[:120]}" for g in active_gaps) or "- 无"
        rec_ctx = "\n".join(f"- 错题「{r['topic']}」: {r['mistake_summary'][:120]} (订正: {r.get('correction_note') or ''})" for r in due_recs) or "- 无"

        sys_prompt = (
            "You are producing a crisp, high-energy NotebookLM-style 2-host academic study podcast (3-4 minutes) for a university student.\n"
            f"Hosts: host_a = '{host_a}' (sharp, warm professor who nails intuition, exam traps & proof structure), "
            f"host_b = '{host_b}' (curious student asking the exact naive mistakes & counterexamples everyone trips over).\n"
            "Rules:\n"
            "1. Produce 8 to 10 punchy alternating turns (each 35-95 words — conversational, zero dry textbook drone!).\n"
            "2. Directly address the student's real pre-class preview blind spots & homework mistakes listed below.\n"
            "3. In `text`, you may include clean inline math `$...$`; in `spoken_text`, write natural read-aloud prose without raw LaTeX backslashes.\n"
            "Return STRICT JSON ONLY:\n"
            '{"title": "catchy episode title", "turns": [{"role": "host_a"|"host_b", "speaker": "name", "text": "display text with $math$", "spoken_text": "natural TTS speech"}]}'
            + ("\nWrite naturally in Simplified Chinese." if zh else "\nWrite naturally in clear English.")
        )
        user_prompt = (
            f"Course: {course['title']} | Episode Focus: {clean_focus} | Style: {style}\n\n"
            f"=== Relevant Course Material ===\n{mat_ctx}\n\n"
            f"=== Student's Preview Blind Spots ===\n{gap_ctx}\n\n"
            f"=== Student's Open Mistakes ===\n{rec_ctx}"
        )
        try:
            if hasattr(client, "timeout") and getattr(client, "timeout", 25) < 55:
                client.timeout = 55
            reply = client.chat([
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ], max_tokens=2000)
            parsed = study_advanced._extract_json_block(reply.content)
            if isinstance(parsed, dict) and isinstance(parsed.get("turns"), list) and len(parsed["turns"]) >= 4:
                for idx, t in enumerate(parsed["turns"][:12]):
                    if not isinstance(t, dict) or not str(t.get("text") or "").strip():
                        continue
                    role = "host_a" if str(t.get("role") or ("host_a" if idx % 2 == 0 else "host_b")) == "host_a" else "host_b"
                    speaker = str(t.get("speaker") or (host_a if role == "host_a" else host_b)).strip()[:24]
                    txt = str(t["text"]).strip()
                    spoken = str(t.get("spoken_text") or "").strip() or _strip_latex_for_speech(txt)
                    turns.append({"role": role, "speaker": speaker, "text": txt, "spoken_text": spoken})
                if turns:
                    ep_title = str(parsed.get("title") or f"🎧 考前音频串讲 · {clean_focus[:30]}").strip()[:90]
                    generated_by = reply.model or client.model or "live-llm"
        except Exception:
            turns = []

    if not turns:
        ep_title = f"🎧 双人考前串讲 · {clean_focus[:32]}" if zh else f"🎧 Study Audio Overview · {clean_focus[:32]}"
        gap_line = (
            f"特别是你刚在课前预习里卡住的「{active_gaps[0].get('step')}」"
            if active_gaps else "特别是大家考前最容易漏前提的那一步"
        )
        mistake_line = (
            f"还有你错题本里记的那道「{due_recs[0]['topic']}」——{due_recs[0].get('root_cause') or '容易漏掉边界验证'}"
            if due_recs else "还有证明题里经常把充分性和必要性混在一起写的坑"
        )
        raw_script = [
            ("host_a", host_a, f"欢迎收听《{course['title']}》3 分钟考前双人串讲！今天咱们专门拆解「{clean_focus}」，走路上戴着耳机就能把核心逻辑盘顺。"),
            ("host_b", host_b, f"林教授，老实说我每次看到这一节满屏符号就发怵——考前最核心到底要抓哪根主线呀？"),
            ("host_a", host_a, f"别背整页纸！先抓两件事：第一是直觉和反例，问自己如果去掉定理的一个前提会出什么反例；第二是{gap_line}，那一步正是老师阅卷的踩分点。"),
            ("host_b", host_b, f"哇，说到点子上了！我平时做证明题经常只写完一半不等式就觉得结束了，总漏掉 $\\varepsilon$ 最小性或边界检查。"),
            ("host_a", host_a, f"太典型了！记住「逆向草稿、正向书写」：草稿纸上先把总误差 $\\varepsilon$ 拆成 $\\varepsilon/2 + \\varepsilon/2$，卷面上再一步步把上界和最小性写满。"),
            ("host_b", host_b, f"那针对我最近的薄弱点呢？我怕进了考场又在同一个坑里栽第二次。"),
            ("host_a", host_a, f"我刚翻了你的学习档案，{mistake_line}。今天听完播客后，花 2 分钟回错题本独立默写一遍关键第一步，或者点一下「错题变式小测」抽查自己。"),
            ("host_b", host_b, f"明白！直觉反例 + 拆步写满前提 + 睡前刷一遍 Anki 公式卡。谢谢林教授，这下心里有底多了！"),
        ] if zh else [
            ("host_a", host_a, f"Welcome to your 3-minute Audio Overview for {course['title']}! Today we unpack {clean_focus}."),
            ("host_b", host_b, "Honestly, the dense notation makes me freeze up—what is the one mental hook I should hold onto?"),
            ("host_a", host_a, "Start with a crisp counterexample: ask what breaks if you drop one hypothesis, then separate your proof into two explicit rubric checks."),
            ("host_b", host_b, "Got it! Checking hypotheses first, then closing my weakest proof step with an active-recall Anki card tonight."),
        ]
        for role, spk, txt in raw_script:
            turns.append({"role": role, "speaker": spk, "text": txt, "spoken_text": _strip_latex_for_speech(txt)})

    total_chars = sum(len(t["spoken_text"]) for t in turns)
    dur_min = max(2, min(12, round(total_chars / 220) or 3))
    saved = store.create_course_podcast(
        workspace_id, title=ep_title, focus=clean_focus, style=style,
        turns=turns, duration_min=dur_min, generated_by=generated_by,
    )
    saved["srt_content"] = _format_srt(turns)
    saved["script_markdown"] = f"# {saved['title']}\n\n" + "\n\n".join(
        f"**{t['speaker']}**：{t['text']}" for t in turns
    ) + "\n"
    saved["latency_ms"] = round(1000 * (monotonic() - started))
    return saved


# =========================================================================
# 5. Overleaf 1-Click Direct Launch Payload Builder
# =========================================================================

def build_overleaf_latex_payload(title: str, content: str) -> dict:
    """Turn Markdown+LaTeX or raw .tex into a full compilable XeLaTeX file for 1-click Overleaf open."""
    raw = (content or "").strip()
    if not raw:
        raise ValueError("Content cannot be empty.")
    if r"\documentclass" in raw and r"\begin{document}" in raw:
        tex = raw
    else:
        tex = local_latex.markdown_to_latex_document(title or "Study Notes", raw)
    slug = _safe_filename(title, "SyllabusGuard_Notes")
    return {
        "filename": f"{slug}.tex",
        "latex": tex,
        "overleaf_docs_url": "https://www.overleaf.com/docs",
    }


# =========================================================================
# 6. Pomodoro Focus Session Heatmap (12 Weeks / 84 Days)
# =========================================================================

def build_focus_heatmap(store, workspace_id: str, *, weeks: int = 12) -> dict:
    """Build a GitHub-style 12-week study activity & Pomodoro focus heatmap."""
    sessions = store.list_focus_sessions(workspace_id, limit=300)
    previews = store.list_course_previews(workspace_id)
    records = store.list_assessment_records(workspace_id)
    qa_turns = store.list_study_qa(workspace_id, limit=120)

    day_minutes: dict[str, int] = {}
    day_events: dict[str, int] = {}
    for s in sessions:
        dk = (s.get("day_key") or s.get("completed_at") or "")[:10]
        if dk:
            day_minutes[dk] = day_minutes.get(dk, 0) + int(s.get("minutes") or 0)
            day_events[dk] = day_events.get(dk, 0) + 1

    # Also credit real learning actions (previews, Q&A, mistakes) lightly so heatmap reflects full engagement!
    for item in previews:
        dk = (item.get("updated_at") or "")[:10]
        if dk:
            day_events[dk] = day_events.get(dk, 0) + 2
    for item in records:
        dk = (item.get("last_reviewed_at") or item.get("updated_at") or "")[:10]
        if dk:
            day_events[dk] = day_events.get(dk, 0) + 1
    for t in qa_turns:
        if t.get("role") == "user":
            dk = (t.get("created_at") or "")[:10]
            if dk:
                day_events[dk] = day_events.get(dk, 0) + 1

    today = datetime.now(timezone.utc).date()
    total_days = max(7, min(168, int(weeks) * 7))
    start_day = today - timedelta(days=total_days - 1)
    cells = []
    for i in range(total_days):
        d = start_day + timedelta(days=i)
        dk = d.isoformat()
        mins = day_minutes.get(dk, 0)
        ev = day_events.get(dk, 0)
        score = mins + ev * 8
        level = 0 if score == 0 else (1 if score < 25 else (2 if score < 60 else (3 if score < 110 else 4)))
        cells.append({"day": dk, "minutes": mins, "events": ev, "level": level})

    # Active daily streak ending today (or yesterday)
    streak = 0
    for offset in range(total_days):
        dk = (today - timedelta(days=offset)).isoformat()
        if day_minutes.get(dk, 0) > 0 or day_events.get(dk, 0) > 0:
            streak += 1
        elif offset == 0:
            continue
        else:
            break

    return {
        "total_focus_minutes": sum(int(s.get("minutes") or 0) for s in sessions),
        "total_focus_sessions": len(sessions),
        "active_streak_days": streak,
        "days": cells,
        "recent_sessions": sessions[:8],
    }
