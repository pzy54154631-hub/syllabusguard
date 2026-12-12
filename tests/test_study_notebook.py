"""Tests for the memory-driven Course Study Workbench (materials, HW/exam mistakes, Socratic chat, smart notes)."""
import base64
import io
from pathlib import Path
import shutil
import subprocess
import zipfile
from xml.sax.saxutils import escape as xml_escape

from fastapi.testclient import TestClient
import pymupdf
import pytest

from syllabusguard.api import create_app
from syllabusguard.llm_client import LLMMessage
from syllabusguard import study_notebook

ROOT = Path(__file__).resolve().parents[1]


def _make_pptx(slides: list[tuple[str, str]]) -> bytes:
    """Build a minimal valid .pptx archive with slide paragraphs and speaker notes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, (body, note) in enumerate(slides, start=1):
            slide_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                "<p:cSld><p:spTree><p:sp><p:txBody>"
                + "".join(f"<a:p><a:r><a:t>{xml_escape(line)}</a:t></a:r></a:p>" for line in body.splitlines())
                + "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml)
            if note:
                note_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                    f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{xml_escape(note)}</a:t></a:r></a:p>"
                    "</p:txBody></p:sp></p:spTree></p:cSld></p:notes>"
                )
                zf.writestr(f"ppt/notesSlides/notesSlide{idx}.xml", note_xml)
    return buf.getvalue()


def _make_pdf(*pages: str) -> bytes:
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            page.insert_text((72, 72), text, fontsize=11)
        return doc.tobytes()


def test_extract_pptx_pdf_and_markdown():
    pptx_bytes = _make_pptx([
        ("Lecture 3: Bayes Theorem\nPrior and Posterior", "Emphasize base-rate fallacy on Midterm"),
        ("Regularization\nL2 Ridge penalty", ""),
    ])
    text, count = study_notebook.extract_material_text("Lecture3.pptx", pptx_bytes)
    assert count == 2
    assert "[Slide 1]" in text and "Bayes Theorem" in text
    assert "[Speaker Notes] Emphasize base-rate fallacy" in text
    assert "[Slide 2]" in text and "L2 Ridge penalty" in text

    pdf_bytes = _make_pdf("Chapter 2: Conditional Probability and Likelihood", "Page 2: Cross-Validation")
    pdf_text, pdf_pages = study_notebook.extract_material_text("textbook.pdf", pdf_bytes)
    assert pdf_pages == 2
    assert "[Page 1]" in pdf_text and "Conditional Probability" in pdf_text

    md_text, _ = study_notebook.extract_material_text("notes.md", "# 贝叶斯定理\n先验乘以似然".encode("utf-8"))
    assert "贝叶斯定理" in md_text

    with pytest.raises(ValueError):
        study_notebook.extract_material_text("broken.pptx", b"not-a-zip")
    with pytest.raises(ValueError):
        study_notebook.extract_material_text("bad.exe", b"MZ")


def test_study_workbench_end_to_end_persistence_and_memory(tmp_path):
    db_file = tmp_path / "study_memory.sqlite3"
    with TestClient(create_app(db_path=db_file)) as client:
        # 1. Create a course cleanly without policy boilerplate
        created = client.post("/api/study/courses", json={
            "title": "概率论与数理统计",
            "course_id": "STAT 3570",
            "syllabus_text": "# 大纲\nWeek 2 贝叶斯定理与条件概率",
            "ui_language": "zh-CN",
        })
        assert created.status_code == 200, created.text
        wid = created.json()["course"]["workspace_id"]
        assert created.json()["summary"]["materials_count"] == 1

        # 2. Upload PPTX slides + PDF textbook + pasted teacher note
        pptx_b64 = base64.b64encode(_make_pptx([
            ("Bayes Rule & Posterior\nP(theta|D) proportional to P(D|theta)P(theta)", "Common exam trap: flipping P(A|B)"),
        ])).decode("ascii")
        up_ppt = client.post(f"/api/study/courses/{wid}/materials", json={
            "kind": "slides", "filename": "Week3_Bayes.pptx", "content_base64": pptx_b64,
        })
        assert up_ppt.status_code == 200, up_ppt.text
        assert up_ppt.json()["material"]["page_count"] == 1

        pdf_b64 = base64.b64encode(_make_pdf("Textbook Ch.3: Data Leakage in StandardScaler and K-Fold CV")).decode("ascii")
        up_pdf = client.post(f"/api/study/courses/{wid}/materials", json={
            "kind": "textbook", "filename": "Ch3_CV.pdf", "content_base64": pdf_b64,
        })
        assert up_pdf.status_code == 200, up_pdf.text

        up_note = client.post(f"/api/study/courses/{wid}/materials", json={
            "kind": "teacher_notes", "title": "老师补充讲义",
            "text": "## 老师提醒\n做贝叶斯题一定要先写清先验概率和全概率分母，避免基础比率谬误。",
        })
        assert up_note.status_code == 200, up_note.text
        assert up_note.json()["snapshot"]["summary"]["materials_count"] == 4

        # 3. Record Homework & Exam mistakes
        rec1 = client.post(f"/api/study/courses/{wid}/records", json={
            "kind": "homework", "title": "HW 2", "problem_ref": "第3题", "score_text": "80/100",
            "topic": "条件概率与贝叶斯定理",
            "mistake_summary": "把 P(阳性|患病) 直接当成 P(患病|阳性)，忘了乘先验",
            "root_cause": "概念混淆",
            "correction_note": "先画条件概率树，再写分母两项",
        })
        assert rec1.status_code == 200, rec1.text
        rec1_id = rec1.json()["record"]["record_id"]

        rec2 = client.post(f"/api/study/courses/{wid}/records", json={
            "kind": "exam", "title": "Midterm 1", "problem_ref": "第5题", "score_text": "76/100",
            "topic": "数据泄露",
            "mistake_summary": "交叉验证前先在全数据上 fit StandardScaler",
            "root_cause": "流程顺序错误",
        })
        assert rec2.status_code == 200
        assert rec2.json()["snapshot"]["summary"]["mistakes_open"] == 2

        # 4. Natural Chinese Socratic question (NEVER abstains!) cites PPT/notes AND recalls HW2 mistake
        chat = client.post(
            f"/api/study/courses/{wid}/chat",
            json={"message": "请用中文苏格拉底式引导我理解贝叶斯定理里的先验和后验，别直接给作业答案", "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert chat.status_code == 200, chat.text
        body = chat.json()
        assert body["assistant_turn"]["content"]
        assert body["cited_sources"]
        assert any("HW 2" in m["label"] for m in body["recalled_mistakes"])

        # 5. Generate smart study note synthesizing materials + past Q&A + HW/exam mistakes
        note = client.post(
            f"/api/study/courses/{wid}/notes/generate",
            json={"focus": "期中复习", "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert note.status_code == 200, note.text
        note_obj = note.json()["note"]
        assert note_obj["sources_count"] == 4
        assert note_obj["mistakes_count"] == 2
        assert note_obj["questions_count"] == 1
        assert "HW 2" in note_obj["markdown"] and "Midterm 1" in note_obj["markdown"]
        assert "贝叶斯定理" in note_obj["markdown"]

        # 6. Edit note & cycle record status to mastered
        edited = client.put(f"/api/study/courses/{wid}/notes/{note_obj['note_id']}",
                            json={"markdown": note_obj["markdown"] + "\n\n- 考前再看一遍第3题"})
        assert edited.status_code == 200 and "考前再看一遍第3题" in edited.json()["note"]["markdown"]

        patched = client.patch(f"/api/study/courses/{wid}/records/{rec1_id}", json={"status": "mastered"})
        assert patched.status_code == 200 and patched.json()["record"]["status"] == "mastered"

    # 7. Reopen SQLite database and verify full persistence across restarts
    with TestClient(create_app(db_path=db_file)) as reopened:
        snap = reopened.get(f"/api/study/courses/{wid}").json()
        assert snap["summary"]["materials_count"] == 4
        assert snap["summary"]["mistakes_total"] == 2
        assert snap["summary"]["mistakes_mastered"] == 1
        assert snap["summary"]["questions_count"] == 1
        assert snap["summary"]["notes_count"] == 1


def test_live_llm_prompt_receives_materials_mistakes_and_history(monkeypatch):
    captured_prompts = []

    class FakeClient:
        model = "fake-live-model"
        api_key = None

        def chat(self, messages, *, tools=None, max_tokens=1024, deadline=None):
            captured_prompts.append(messages)
            if "study guide" in messages[0]["content"]:
                return LLMMessage("# 智能总笔记\n\n已整合老师PPT、HW2错题与提问。", [], self.model, {})
            return LLMMessage("结合你上传的 PPT 和上次 HW 2 的错题，你觉得先验应该乘在哪一项上？", [], self.model, {})

    monkeypatch.setattr("syllabusguard.service.provider_client", lambda headers, settings=None: FakeClient())
    with TestClient(create_app(db_path=":memory:")) as client:
        sample = client.post("/api/study/courses/sample?ui_language=zh-CN")
        assert sample.status_code == 200
        wid = sample.json()["course"]["workspace_id"]

        chat = client.post(f"/api/study/courses/{wid}/chat",
                           json={"message": "帮我苏格拉底复习一下贝叶斯先验和后验", "ui_language": "zh-CN"})
        assert chat.status_code == 200
        data = chat.json()
        assert data["mode"] == "live" and data["model"] == "fake-live-model"
        sys_msg = captured_prompts[0][0]["content"]
        assert "HW 2" in sys_msg and "Lecture 4" in sys_msg or "贝叶斯" in sys_msg
        assert "基础比率谬误" in sys_msg

        note = client.post(f"/api/study/courses/{wid}/notes/generate",
                           json={"focus": "期中复习", "ui_language": "zh-CN"})
        assert note.status_code == 200
        assert note.json()["note"]["generated_by"] == "fake-live-model"
        assert "HW 2" in captured_prompts[1][1]["content"]
        assert "Midterm 1" in captured_prompts[1][1]["content"]
        assert "帮我苏格拉底复习一下贝叶斯先验和后验" in captured_prompts[1][1]["content"]


def test_batch_drop_auto_classify_auto_split_and_zip_unpack(tmp_path):
    """Dropping a pile of files + a ZIP bundle auto-unpacks, auto-splits multi-HW/multi-chapter docs, and classifies."""
    # Build a combined HW1-2 PDF that should auto-split into Homework 1 & Homework 2
    hw_pdf = _make_pdf(
        "Homework 1 and 2\nAPPM 5630 Convex Optimization\nDue date: Jan 31 via Gradescope\n\n"
        "Homework 1\nProblem 1: Show that a set is convex iff its intersection\n"
        "with any line is convex.\n"
        + ("Prove carefully using convex sets and affine combinations.\n" * 6),
        "Homework 2\nProblem 1: Implement projected gradient descent on the\n"
        "probability simplex in Python.\n"
        + ("Compare convergence rate against standard gradient descent.\n" * 6),
    )
    # Build a 26-page multi-chapter textbook PDF that should auto-split by page groups
    long_pages = [
        f"Chapter {1 + (i // 12)}: Convex Analysis Section {i + 1}\n"
        + ("Theorem and proof of convex functions, subgradients, and duality.\n" * 12)
        for i in range(26)
    ]
    textbook_pdf = _make_pdf(*long_pages)

    # Build a ZIP bundle containing a syllabus, a PPTX deck, an exam PDF, and a __MACOSX junk entry
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("course/syllabus.md", "# APPM 5630 Syllabus\nGrading: 40% Homework, 60% Exams.\nOffice Hours: Tue 2pm.")
        zf.writestr("course/Lecture04_Duality.pptx", _make_pptx([("Lagrangian Duality\nSlater condition", "Exam hint")]))
        zf.writestr("course/Midterm1_2025.pdf", _make_pdf("Midterm 1 Exam\nTime limit: 90 minutes. Closed book.\nProblem 1: Prove strong convexity."))
        zf.writestr("__MACOSX/course/._syllabus.md", b"junk")
    zip_bytes = zip_buf.getvalue()

    with TestClient(create_app(db_path=tmp_path / "batch.sqlite3")) as client:
        wid = client.post("/api/study/courses", json={"title": "APPM 5630 批量测试"}).json()["course"]["workspace_id"]
        res = client.post(f"/api/study/courses/{wid}/materials/batch", json={
            "auto_classify": True,
            "auto_split": True,
            "files": [
                {"filename": "APPM5630_HW01-02.pdf", "content_base64": base64.b64encode(hw_pdf).decode("ascii")},
                {"filename": "APPM5630_TypedNotes.pdf", "content_base64": base64.b64encode(textbook_pdf).decode("ascii")},
                {"filename": "course_bundle.zip", "content_base64": base64.b64encode(zip_bytes).decode("ascii")},
            ],
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["source_file_count"] == 3
        assert data["expanded_file_count"] == 5  # HW pdf + TypedNotes pdf + 3 valid files from zip (__MACOSX skipped)
        assert data["skipped_count"] == 0
        # HW01-02 split into 2 homework cards; TypedNotes split into >=2 textbook cards; zip yielded syllabus + slides + exam
        assert data["by_kind"]["homework"] == 2
        assert data["by_kind"]["textbook"] >= 2
        assert data["by_kind"]["syllabus"] == 1
        assert data["by_kind"]["slides"] == 1
        assert data["by_kind"]["exam"] == 1
        assert any(item["was_split"] and "Homework 1" in item["title"] for item in data["imported"])
        assert any(item["was_split"] and "Homework 2" in item["title"] for item in data["imported"])

        # Manual 1-click reclassify via PATCH
        first_id = data["imported"][0]["material_id"]
        patched = client.patch(f"/api/study/courses/{wid}/materials/{first_id}", json={"kind": "teacher_notes"})
        assert patched.status_code == 200
        assert patched.json()["material"]["kind"] == "teacher_notes"

    # Regression: splitting a document with a large preamble before the first heading never drops content
    large_pre = "\n\n".join(f"[Page {i}]\n" + ("Convex optimization preamble content. " * 25) for i in range(1, 20))
    tail = "\n\n[Page 20]\nChapter 9: Newton Method\n" + ("Hessian steps and self-concordance. " * 25)
    tail += "\n\n[Page 21]\nPart 2: Step Size\n" + ("Backtracking line search details. " * 25)
    full_doc = large_pre + tail
    units = study_notebook.split_material_document("TypedNotes", "TypedNotes.pdf", full_doc, 21, "textbook")
    assert len(units) >= 2
    assert sum(len(u["content_text"]) for u in units) >= int(len(full_doc) * 0.95)


def test_providers_50mb_raw_upload_mock_quiz_profile_and_handwriting_latex(tmp_path, monkeypatch):
    """End-to-end test of multi-provider registry, raw binary upload, Mock Quiz feedback loop,
    real-time editable Personal Profile, and dual-model Handwriting -> LaTeX."""
    from syllabusguard import llm_client

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-secret-never-exposed")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-secret-never-exposed")

    with TestClient(create_app(db_path=tmp_path / "full_os.sqlite3")) as client:
        # 1. Multi-provider catalog + 50 MB cap (never exposes raw API keys!)
        prov = client.get("/api/study/providers")
        assert prov.status_code == 200
        pdata = prov.json()
        assert pdata["max_upload_mb"] == 250
        assert pdata["max_pdf_pages"] == 1200
        assert "test-gemini-secret" not in prov.text and "test-openai-secret" not in prov.text
        by_id = {p["id"]: p for p in pdata["providers"]}
        assert by_id["gemini"]["server_configured"] is True
        assert by_id["openai"]["server_configured"] is True
        assert {"deepseek", "qwen", "kimi", "zhipu", "openrouter", "siliconflow", "ollama"} <= set(by_id)

        wid = client.post("/api/study/courses", json={"title": "APPM 5630 凸优化"}).json()["course"]["workspace_id"]

        # 2. Native binary raw upload (zero base64 overhead)
        pdf_bytes = _make_pdf("Strong Convexity and L-Smoothness\nGradient inequality f(y) >= f(x) + <grad f(x), y-x> + (mu/2)||y-x||^2")
        up = client.post(
            f"/api/study/courses/{wid}/materials/upload-raw",
            content=pdf_bytes,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Filename": "StrongConvexity.pdf",
                "X-Auto-Classify": "true",
                "X-Auto-Split": "true",
            },
        )
        assert up.status_code == 200, up.text
        assert up.json()["created_count"] == 1

        # 3. User edits Personal Learning Profile & adds custom weak point (preserved across auto-syncs!)
        put_prof = client.put(f"/api/study/courses/{wid}/profile", json={
            "personal_doc": "# 我的期中目标\n重点攻克 Slater 条件和共轭函数。",
            "weak_points": [
                {"topic": "Slater 强对偶条件", "severity": "high", "source": "user",
                 "note": "总是忘记检验严格可行点", "status": "open", "user_locked": True},
            ],
        })
        assert put_prof.status_code == 200, put_prof.text
        assert "Slater 强对偶条件" in put_prof.json()["profile"]["agent_summary"]

        # 4. Generate Mock Quiz offline & submit with 1 wrong + 1 right -> closed-loop feedback!
        qz_res = client.post(
            f"/api/study/courses/{wid}/quizzes/generate",
            json={"count": 3, "focus": "强凸与对偶", "difficulty": "medium", "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert qz_res.status_code == 200, qz_res.text
        quiz = qz_res.json()["quiz"]
        assert len(quiz["questions"]) == 3

        # Intentionally leave Q1 blank/wrong and answer any MCQ with A
        answers = {}
        for idx, q in enumerate(quiz["questions"]):
            if idx == 0:
                answers[q["id"]] = "" if q["type"] == "short" else "D"
            else:
                answers[q["id"]] = "A" if q["type"] == "mcq" else "先核对前提条件、定义、反例与检验步骤"

        sub_res = client.post(
            f"/api/study/courses/{wid}/quizzes/{quiz['quiz_id']}/submit",
            json={"answers": answers, "save_feedback_material": True, "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert sub_res.status_code == 200, sub_res.text
        sub = sub_res.json()
        assert sub["logged_mistakes_count"] >= 1
        assert sub["feedback_material_id"] is not None
        # Personal Profile preserved user's custom weak point AND updated summary with quiz score!
        prof_after = sub["profile"]
        assert any(w["topic"] == "Slater 强对偶条件" and w["source"] == "user" for w in prof_after["weak_points"])
        assert "Mock 小测得分" in prof_after["agent_summary"]
        assert "Slater 条件和共轭函数" in prof_after["personal_doc"]

        # 5. Multi-party Handwriting-to-LaTeX with 2 mocked vision models + course reference grounding
        class FakeVision:
            def __init__(self, model_name, draft):
                self.model = model_name
                self.base_url = f"https://fake.{model_name}.example/v1"
                self.api_key = None
                self._draft = draft

            def chat(self, messages, *, tools=None, max_tokens=1024, deadline=None):
                if "reconciling" in messages[0]["content"].lower():
                    return LLMMessage(
                        '{"latex": "\\\\documentclass[11pt]{article}\\\\begin{document}\\\\nabla^2 f(x) \\\\succeq \\\\mu I\\\\end{document}", '
                        '"comparison_notes": ["模型 A 与模型 B 对手写 μ/u 存在分歧，对照课程讲义 StrongConvexity.pdf 确认为 \\\\mu"], '
                        '"readable_summary": "强凸二阶等价条件：∇²f(x) ⪰ μI"}',
                        [], self.model, {},
                    )
                # Confirm multimodal image_url content was sent!
                assert isinstance(messages[1]["content"], list)
                assert any(p.get("type") == "image_url" for p in messages[1]["content"])
                return LLMMessage(self._draft, [], self.model, {})

        monkeypatch.setattr(
            llm_client, "list_vision_clients",
            lambda *a, **kw: [
                ("主模型 (gemini-3.5-flash-lite)", FakeVision("gemini-3.5-flash-lite", r"\nabla^2 f(x) \succeq u I [?]")),
                ("交叉验证模型 (gpt-4.1-mini)", FakeVision("gpt-4.1-mini", r"\nabla^2 f(x) \succeq \mu I")),
            ],
        )
        hw_pdf = _make_pdf("Handwritten Lecture 5: Strong convexity Hessian condition")
        hw_res = client.post(
            f"/api/study/courses/{wid}/handwriting/to-latex",
            json={
                "filename": "Lecture05_Handwritten.pdf",
                "content_base64": base64.b64encode(hw_pdf).decode("ascii"),
                "pages": "1",
                "save_to_materials": True,
                "ui_language": "zh-CN",
            },
        )
        assert hw_res.status_code == 200, hw_res.text
        hw = hw_res.json()
        assert len(hw["parties"]) == 2
        assert "documentclass" in hw["latex"]
        assert hw["saved_material_id"] is not None
        assert any("StrongConvexity" in n for n in hw["comparison_notes"])


def test_local_latex_pipeline_long_page_range_and_safe_compiler(tmp_path):
    """Verify 100% local offline PDF->LaTeX (up to 50 pages), security filter, and local TeX compilation."""
    from syllabusguard import local_latex

    with TestClient(create_app(db_path=tmp_path / "local_tex.sqlite3")) as client:
        caps = client.get("/api/study/local-latex-status").json()
        assert caps["pymupdf_math"] is True

        wid = client.post("/api/study/courses", json={"title": "APPM 5630 本地测试"}).json()["course"]["workspace_id"]
        # Build a 12-page math PDF (exceeding old 5-page cap!) to prove extended page range works locally
        pages = [
            f"Lecture {i}: Strong Convexity\nf(y) >= f(x) + <grad f(x), y-x> + (mu/2)||y-x||^2\nTheorem {i}: Convergence rate."
            for i in range(1, 13)
        ]
        pdf_12 = _make_pdf(*pages)
        res = client.post(
            f"/api/study/courses/{wid}/handwriting/to-latex",
            json={
                "filename": "Lecture_12pages.pdf",
                "content_base64": base64.b64encode(pdf_12).decode("ascii"),
                "pages": "1-12",
                "mode": "local",
                "save_to_materials": True,
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["mode"] == "local"
        assert data["pages_processed"] == list(range(1, 13))
        assert "\\documentclass" in data["latex"]
        assert "\\section*{Page 12}" in data["latex"]
        assert data["saved_material_id"] is not None

        # Verify /handwriting/inspect + large multi-page auto-split-then-LaTeX (25 pages -> 3 segments!)
        pages_25 = [
            f"Lecture {i}: Duality and KKT Conditions\nL(x, v) = f(x) + <v, Ax - b>\nTheorem {i}: Strong duality under Slater."
            for i in range(1, 26)
        ]
        pdf_25 = _make_pdf(*pages_25)
        b64_25 = base64.b64encode(pdf_25).decode("ascii")
        plan_res = client.post(
            f"/api/study/courses/{wid}/handwriting/inspect",
            json={"filename": "LargeNotes_25p.pdf", "content_base64": b64_25, "pages": "all", "mode": "cloud", "segment_pages": 10},
        )
        assert plan_res.status_code == 200, plan_res.text
        plan = plan_res.json()
        assert plan["total_pages"] == 25 and plan["max_allowed_pages"] == 120
        assert plan["will_split"] is True and len(plan["segments"]) == 3
        assert [s["pages_spec"] for s in plan["segments"]] == ["1-10", "11-20", "21-25"]

        split_res = client.post(
            f"/api/study/courses/{wid}/handwriting/to-latex",
            json={
                "filename": "LargeNotes_25p.pdf",
                "content_base64": b64_25,
                "pages": "all",
                "mode": "local",
                "auto_split_large": True,
                "segment_pages": 10,
                "save_to_materials": True,
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert split_res.status_code == 200, split_res.text
        sdata = split_res.json()
        assert sdata["was_split"] is True and sdata["segment_count"] == 3
        assert len(sdata["pages_processed"]) == 25
        assert "\\part*{Part 1 (p.1-10)}" in sdata["latex"] and "\\part*{Part 3 (p.21-25)}" in sdata["latex"]

        # Security: reject dangerous \write18 primitive
        bad = client.post(
            f"/api/study/courses/{wid}/handwriting/compile-pdf",
            json={"latex": r"\documentclass{article}\begin{document}\write18{calc}\end{document}"},
        )
        assert bad.status_code == 422

        # If local pdflatex/xelatex is installed on this host, verify real local PDF compilation on stitched 25-page LaTeX!
        if caps["tex_compiler_available"]:
            comp = client.post(
                f"/api/study/courses/{wid}/handwriting/compile-pdf",
                json={"latex": sdata["latex"]},
            )
            assert comp.status_code == 200, comp.text
            cdata = comp.json()
            assert cdata["ok"] is True and cdata["pdf_bytes_len"] > 1000 and cdata["pdf_base64"]


        # Verify scanned PDF with real PDF bookmarks splits cleanly by chapters & supports material_id zero-reupload LaTeX!
        with pymupdf.open() as scanned_doc:
            for _ in range(10):
                scanned_doc.new_page()
            scanned_doc.set_toc([
                [1, "封面", 1],
                [1, "第一章 实数集与函数", 2],
                [2, "§1 实数", 2],
                [2, "§2 数集·确界原理", 4],
                [1, "第二章 数列极限", 6],
                [2, "§1 数列极限概念", 6],
            ])
            scanned_bytes = scanned_doc.tobytes()

        up_scan = client.post(
            f"/api/study/courses/{wid}/materials/upload-raw",
            content=scanned_bytes,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Filename": "数学分析_第五版_上册.pdf".encode("utf-8").decode("latin1") if False else "MathAnalysis_Vol1.pdf",
                "X-Auto-Classify": "true",
                "X-Auto-Split": "true",
            },
        )
        assert up_scan.status_code == 200, up_scan.text
        scan_data = up_scan.json()
        assert scan_data["created_count"] == 2  # Chapter 1 & Chapter 2 from real PDF bookmarks!
        assert scan_data["by_kind"]["textbook"] == 2
        ch1_id = scan_data["imported"][0]["material_id"]

        # Inspect directly by material_id (zero re-upload!)
        mat_plan = client.post(
            f"/api/study/courses/{wid}/handwriting/inspect",
            json={"material_id": ch1_id, "pages": "all", "mode": "local", "segment_pages": 10},
        )
        assert mat_plan.status_code == 200, mat_plan.text
        assert mat_plan.json()["selected_pages"] == [2, 3, 4, 5]

        # Verify Chinese + Math LaTeX compiles cleanly locally via xelatex(SimSun)!
        if caps["tex_compiler_available"]:
            zh_tex = (
                "\\documentclass[11pt]{article}\n"
                "\\usepackage{amsmath, amssymb}\n"
                "\\begin{document}\n"
                "\\section*{第一章 实数集与函数}\n"
                "有理数可以表示为 $r = \\frac{p}{q}$ ($p, q \\in \\mathbb{Z}, q \\neq 0$)。\n"
                "\\end{document}\n"
            )
            zh_comp = client.post(
                f"/api/study/courses/{wid}/handwriting/compile-pdf",
                json={"latex": zh_tex},
            )
            assert zh_comp.status_code == 200, zh_comp.text
            assert zh_comp.json()["ok"] is True and zh_comp.json()["pdf_bytes_len"] > 1000

            # Body-only snippet with theorem/proof (no preamble) should auto-wrap and compile cleanly!
            snippet_comp = client.post(
                f"/api/study/courses/{wid}/handwriting/compile-pdf",
                json={"latex": "```latex\n\\begin{theorem}设 $A, B \\subseteq \\mathbb{R}$ 有上界，则 $\\sup(A+B) = \\sup A + \\sup B$。\\end{theorem}\n\\begin{proof}由上界定义即得。\\end{proof}\n```"},
            )
            assert snippet_comp.status_code == 200, snippet_comp.text
            assert snippet_comp.json()["ok"] is True and snippet_comp.json()["pdf_bytes_len"] > 1000


def test_photo_upload_and_photo_to_latex_chat_pipeline(monkeypatch):
    import pymupdf
    from syllabusguard import llm_client

    # Render a clean crisp PNG photo containing a real Mathematical Analysis formula
    with pymupdf.open() as doc:
        p = doc.new_page(width=640, height=220)
        p.insert_text((36, 68), "Problem 1: Let A, B be bounded nonempty sets.", fontsize=16)
        p.insert_text((36, 125), "Prove: sup(A + B) = sup A + sup B", fontsize=18)
        png_bytes = p.get_pixmap(dpi=150, alpha=False).tobytes("png")
    png_b64 = base64.b64encode(png_bytes).decode("ascii")

    # Verify non-vision providers (DeepSeek, Kimi) are cleanly skipped for Stage 1 Photo -> LaTeX
    ds = llm_client.OpenAICompatibleClient(base_url="https://api.deepseek.com/v1", model="deepseek-reasoner", api_key="test-placeholder-token-1234", use_env=False)
    gp = llm_client.OpenAICompatibleClient(base_url="https://api.openai.com/v1", model="gpt-4.1-mini", api_key="test-placeholder-token-1234", use_env=False)
    assert llm_client.is_vision_capable_client(ds) is False
    assert llm_client.is_vision_capable_client(gp) is True

    with TestClient(create_app(db_path=":memory:")) as client:
        wid = client.post("/api/study/courses", json={"title": "数学分析"}).json()["course"]["workspace_id"]

        # 1. Uploading a photo straight into the sidebar Course Materials vault works & auto-runs local OCR -> LaTeX!
        up = client.post(
            f"/api/study/courses/{wid}/materials/upload-raw",
            content=png_bytes,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Filename": "blackboard_sup_proof.png",
                "X-Auto-Classify": "true",
                "X-Auto-Split": "true",
            },
        )
        assert up.status_code == 200, up.text
        up_data = up.json()
        assert up_data["created_count"] == 1
        # RapidOCR accurately reads "Problem 1: ... Prove: sup(A+B)..." from the photo -> classifies as homework/teacher_notes!
        assert up_data["imported"][0]["kind"] in ("homework", "teacher_notes")

        # 2. Standalone /photo/to-latex endpoint in 100% local CPU mode
        p2l = client.post(
            f"/api/study/courses/{wid}/photo/to-latex",
            json={
                "photos": [{"filename": "hw_q1.png", "content_base64": png_b64}],
                "ocr_mode": "local",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert p2l.status_code == 200, p2l.text
        p2l_data = p2l.json()
        assert p2l_data["photo_count"] == 1 and p2l_data["mode_used"] == "local"
        assert p2l_data["latex_markdown"].strip()

        # 3. Two-stage Chat with photo + empty text message in Offline mode (no vision API needed!)
        chat_off = client.post(
            f"/api/study/courses/{wid}/chat",
            json={
                "message": "",
                "photos": [{"filename": "hw_q1.png", "content_base64": png_b64}],
                "photo_ocr_mode": "local",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert chat_off.status_code == 200, chat_off.text
        coff = chat_off.json()
        assert coff["photo_transcription"] is not None
        assert coff["photo_transcription"]["mode_used"] == "local"
        assert "已将上传照片转为标准 LaTeX" in coff["user_turn"]["content"]
        assert coff["assistant_turn"]["content"]

        # 4. Two-stage Chat targeting a text-only DeepSeek model: Stage 1 uses Vision client -> LaTeX,
        #    Stage 2 sends pure text + clean LaTeX to DeepSeek (zero image payload sent to DeepSeek!)
        ds_seen_messages = []

        class _FakeReply:
            def __init__(self, content, model):
                self.content = content
                self.model = model

        class _FakeVision:
            model = "gemini-3.5-flash-lite"
            base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
            def chat(self, messages, **_):
                # Must receive multimodal image_url payload
                assert isinstance(messages[-1]["content"], list)
                return _FakeReply(r"设 $A, B \subseteq \mathbb{R}$ 非空有上界，证明：$$\sup(A+B) = \sup A + \sup B$$", self.model)

        class _FakeDeepSeekTextOnly:
            model = "deepseek-reasoner"
            api_key = None
            def chat(self, messages, **_):
                ds_seen_messages.append(messages[-1]["content"])
                # Text-only model receives pure string with transcribed LaTeX — never raw image arrays!
                assert isinstance(messages[-1]["content"], str)
                assert r"\sup(A+B)" in messages[-1]["content"]
                return _FakeReply(r"很好的题目！我们先分两步：第一步先证明 $\sup A + \sup B$ 是 $A+B$ 的上界，你试试写出任意 $x \in A, y \in B$ 的不等式？", self.model)

        monkeypatch.setattr(llm_client, "resolve_study_client", lambda *a, **kw: _FakeDeepSeekTextOnly())
        monkeypatch.setattr(llm_client, "list_vision_clients", lambda *a, **kw: [("Vision", _FakeVision())])

        chat_ds = client.post(
            f"/api/study/courses/{wid}/chat",
            json={
                "message": "请帮我引导这道证明题",
                "photos": [{"filename": "sup_prob.png", "content_base64": png_b64}],
                "photo_ocr_mode": "auto",
                "provider_id": "deepseek",
                "model": "deepseek-reasoner",
                "ui_language": "zh-CN",
            },
        )
        assert chat_ds.status_code == 200, chat_ds.text
        cds = chat_ds.json()
        assert cds["photo_transcription"]["mode_used"] in ("vision", "vision+local")
        assert r"\sup(A+B)" in cds["user_turn"]["content"]
        assert cds["assistant_turn"]["model"] == "deepseek-reasoner"
        assert len(ds_seen_messages) == 1


def _make_docx(paragraphs: list[tuple[str, str]], table_rows: list[list[str]] | None = None) -> bytes:
    """Build a minimal valid Word/WPS (.docx) archive with headings, paragraphs, and an optional table."""
    from xml.sax.saxutils import escape
    body_xml = []
    for style, text in paragraphs:
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        body_xml.append(f"<w:p>{ppr}<w:r><w:t>{escape(text)}</w:t></w:r></w:p>")
    if table_rows:
        trs = []
        for row in table_rows:
            tcs = "".join(f"<w:tc><w:p><w:r><w:t>{escape(c)}</w:t></w:r></w:p></w:tc>" for c in row)
            trs.append(f"<w:tr>{tcs}</w:tr>")
        body_xml.append("<w:tbl>" + "".join(trs) + "</w:tbl>")
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_xml)}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def test_cn_edition_and_pain_point_upgrades(tmp_path):
    import pymupdf
    from syllabusguard import llm_client, local_latex, study_advanced

    # 1. Verify DeepSeek-R1 <think> tag stripping before JSON parse
    parsed = study_advanced._extract_json_block('<think>Step 1: analyze $\\sup A$</think>\n{"title": "ok", "score": 2}')
    assert parsed == {"title": "ok", "score": 2}

    # 2. Verify Global vs CN Edition separation & domestic zero-wall provider ordering
    with TestClient(create_app(db_path=":memory:", edition="global")) as g_client:
        assert g_client.get("/api/health").json()["edition"] == "global"
        g_prov = g_client.get("/api/study/providers").json()
        assert g_prov["edition"]["id"] == "global"
        assert g_prov["edition"]["hide_legacy_policy_ui"] is False
        assert g_prov["providers"][0]["id"] == "gemini"

    with TestClient(create_app(db_path=tmp_path / "cn_test.sqlite3", edition="cn")) as client:
        assert client.get("/api/health").json()["edition"] == "cn"
        prov = client.get("/api/study/providers").json()
        assert prov["edition"]["id"] == "cn"
        assert prov["edition"]["hide_legacy_policy_ui"] is True
        ids = [p["id"] for p in prov["providers"]]
        assert ids[:6] == ["deepseek", "qwen", "zhipu", "doubao", "kimi", "siliconflow"]

        # 3. Seed realistic CN 408 sample course
        seeded = client.post("/api/study/courses/sample?preset=cs_408").json()
        wid = seeded["course"]["workspace_id"]
        assert "408" in seeded["course"]["title"]
        assert seeded["summary"]["mistakes_due"] >= 1

        # 4. Upload a real Word/WPS (.docx) document with headings & table
        docx_bytes = _make_docx(
            [("Heading1", "期末复习提纲：操作系统死锁"), ("", "银行家算法必须检查 Need[i] <= Work 安全性。")],
            table_rows=[["算法", "最坏复杂度"], ["快速排序", "O(n^2)"], ["归并排序", "O(n log n)"]],
        )
        up_docx = client.post(
            f"/api/study/courses/{wid}/materials/upload-raw",
            content=docx_bytes,
            headers={"Content-Type": "application/octet-stream", "X-Filename": "OS_Final_Review.docx"},
        )
        assert up_docx.status_code == 200, up_docx.text
        docx_mid = up_docx.json()["imported"][0]["material_id"]
        docx_full = client.get(f"/api/study/courses/{wid}/materials/{docx_mid}").json()["material"]["content_text"]
        assert "# 期末复习提纲：操作系统死锁" in docx_full and "| 快速排序 | O(n^2) |" in docx_full

        # 5. Scanned PDF chapter on-demand page OCR hydration (permanently enriches SQLite chapter!)
        with pymupdf.open() as pdoc:
            pdoc.new_page()
            p2 = pdoc.new_page(width=600, height=220)
            p2.insert_text((36, 80), "Theorem 1.2: sup(A + B) = sup A + sup B", fontsize=16)
            pix = p2.get_pixmap(dpi=130, alpha=False)
            # Rebuild pure scanned image-only PDF with bookmarks (zero text layer!)
            with pymupdf.open() as scan_pdf:
                scan_pdf.new_page()
                sp2 = scan_pdf.new_page(width=600, height=220)
                sp2.insert_image(sp2.rect, stream=pix.tobytes("png"))
                scan_pdf.new_page()
                scan_pdf.set_toc([[1, "第一章 实数集与函数", 2], [1, "第二章 数列极限", 3]])
                scan_bytes = scan_pdf.tobytes()

        up_scan = client.post(
            f"/api/study/courses/{wid}/materials/upload-raw",
            content=scan_bytes,
            headers={"Content-Type": "application/octet-stream", "X-Filename": "MathBook_Vol1.pdf"},
        )
        assert up_scan.status_code == 200, up_scan.text
        ch1_id = up_scan.json()["imported"][0]["material_id"]
        ocr_res = client.post(
            f"/api/study/courses/{wid}/materials/{ch1_id}/ocr-pages",
            json={"pages": "2", "ocr_mode": "local", "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert ocr_res.status_code == 200, ocr_res.text
        assert ocr_res.json()["pages_extracted"] == [2]
        hydrated = client.get(f"/api/study/courses/{wid}/materials/{ch1_id}").json()["material"]["content_text"]
        assert "正文 OCR 提取" in hydrated

        # 6. Ebbinghaus Spaced Repetition review advancement & reset + Targeted Mistake Variant Quiz
        rid = seeded["records"][0]["record_id"]
        rev1 = client.post(f"/api/study/courses/{wid}/records/{rid}/review", json={"remembered": True})
        assert rev1.status_code == 200
        assert rev1.json()["record"]["review_count"] == 1
        assert rev1.json()["record"]["is_due"] is False
        assert rev1.json()["record"]["status"] == "reviewing"

        rev_reset = client.post(f"/api/study/courses/{wid}/records/{rid}/review", json={"remembered": False})
        assert rev_reset.status_code == 200
        assert rev_reset.json()["record"]["review_count"] == 0
        assert rev_reset.json()["record"]["is_due"] is True

        drill = client.post(
            f"/api/study/courses/{wid}/quizzes/generate",
            json={"count": 3, "mistakes_only": True, "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert drill.status_code == 200, drill.text
        assert "错题变式" in drill.json()["quiz"]["title"]

        # 7. Exam Countdown Sprint Planner + Printable A4 Chinese+Math PDF export!
        sprint = client.post(
            f"/api/study/courses/{wid}/sprint-plan",
            json={"exam_name": "数据结构与OS期末考", "days_left": 5, "daily_hours": 4, "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert sprint.status_code == 200, sprint.text
        sprint_note = sprint.json()["note"]
        assert "Day 1" in sprint_note["markdown"] and "速背卡" in sprint_note["title"]

        caps = local_latex.detect_local_latex_capabilities()
        if caps["tex_compiler_available"]:
            pdf_exp = client.post(
                f"/api/study/courses/{wid}/export/pdf",
                json={"title": sprint_note["title"], "markdown": sprint_note["markdown"] + "\n\n核心公式：$\\sup(A+B) = \\sup A + \\sup B$"},
            )
            assert pdf_exp.status_code == 200, pdf_exp.text
            pdata = pdf_exp.json()
            assert pdata["ok"] is True and pdata["pdf_bytes_len"] > 1000

        # 8. Upsert deduplication check (no duplicate LaTeX copies on repeated title!)
        app_store = client.app.state.sessions.workspaces
        m1 = app_store.upsert_material_by_title(wid, kind="teacher_notes", title="笔记 (LaTeX 校对版 p.6-7)", content_text="v1")
        m2 = app_store.upsert_material_by_title(wid, kind="teacher_notes", title="笔记 (LaTeX 校对版 p.6-7)", content_text="v2")
        assert m1["material_id"] == m2["material_id"] and m2["content_text"] == "v2"

        # 9. Strict Grounding (Anti-Hallucination) + Strict Examiner Mode + Clickable Citation Excerpt
        exam_chat = client.post(
            f"/api/study/courses/{wid}/chat",
            json={
                "message": "请抽考我 PV 信号量死锁的得分点",
                "strict_grounded": True,
                "coach_style": "examiner",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert exam_chat.status_code == 200, exam_chat.text
        ec_data = exam_chat.json()
        assert "严厉考官" in ec_data["assistant_turn"]["content"]
        assert ec_data["assistant_turn"]["cited_sources"]
        assert len(ec_data["assistant_turn"]["cited_sources"][0]["excerpt"]) > 20

        # 10. Snap-a-Photo Mistake Capture (/records/from-photo) -> clean auto-saved Ebbinghaus record
        with pymupdf.open() as mdoc:
            mp = mdoc.new_page(width=580, height=200)
            mp.insert_text((32, 70), "HW3 Q4: Prove sup(A+B) = sup A + sup B", fontsize=16)
            mp_png = mp.get_pixmap(dpi=130, alpha=False).tobytes("png")
        pm_res = client.post(
            f"/api/study/courses/{wid}/records/from-photo",
            json={
                "photo": {"filename": "hw3_wrong_q4.png", "content_base64": base64.b64encode(mp_png).decode("ascii")},
                "ocr_mode": "local",
                "auto_save": True,
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert pm_res.status_code == 200, pm_res.text
        pm_data = pm_res.json()
        assert pm_data["record"] is not None and pm_data["record"]["is_due"] is True

        # 11. Anki Active-Recall Flashcard Export (/export/anki) with native MathJax \(...\)
        anki = client.get(f"/api/study/courses/{wid}/export/anki?source=all")
        assert anki.status_code == 200, anki.text
        adata = anki.json()
        assert adata["card_count"] >= 3
        assert adata["tsv_content"].startswith("#separator:tab\n#html:true\n#tags column:3\n")
        assert r"\(" in study_advanced._to_anki_html(r"设 $\sup(A+B) = \alpha + \beta$ 且 $$x_1 < x_2$$")
        assert r"\[" in study_advanced._to_anki_html(r"设 $\sup(A+B) = \alpha + \beta$ 且 $$x_1 < x_2$$")

        # 12. Pre-Class 10-Min Preview Engine + Side-by-Side Original Scan Image + Dual Page Offset + preview_gap Loop!
        img_res = client.get(f"/api/study/courses/{wid}/materials/{ch1_id}/page-image?page=2")
        assert img_res.status_code == 200, img_res.text
        assert img_res.headers["content-type"].startswith("image/png")
        assert img_res.content.startswith(b"\x89PNG")

        prev_res = client.post(
            f"/api/study/courses/{wid}/previews",
            json={
                "material_id": ch1_id,
                "pages": "1",
                "page_kind": "book",
                "book_page_offset": 1,
                "topic": "§2 数集·确界原理",
                "minutes": 10,
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert prev_res.status_code == 200, prev_res.text
        prev = prev_res.json()["preview"]
        pid = prev["preview_id"]
        assert prev["book_page_offset"] == 1
        assert prev["anchors"] and prev["anchors"][0]["book_page"] == 1 and prev["anchors"][0]["pdf_page"] == 2
        assert "/page-image?page=2" in (prev["anchors"][0]["image_url"] or "")
        assert prev["pack"]["show_epsilon_widget"] is True
        assert len(prev["pack"]["checks"]) == 3

        # Intentionally miss check c2 (forgetting ε least-upper-bound step) + circle a classroom question
        patch_res = client.patch(
            f"/api/study/courses/{wid}/previews/{pid}",
            json={
                "answers": {"c1": "B", "c2": "A", "c3": "B"},
                "classroom_questions": ["证明 sup(A+B) 为什么把 ε 拆成 ε/2？"],
            },
        )
        assert patch_res.status_code == 200, patch_res.text
        pdata = patch_res.json()
        assert pdata["correct_count"] == 2 and pdata["total_checks"] == 3
        assert len(pdata["preview_gaps"]) == 1 and pdata["preview_gaps"][0]["check_id"] == "c2"

        # Verify preview_gap was synced directly into Personal Profile & injected into post-class Socratic Chat prompt!
        prof_after = client.get(f"/api/study/courses/{wid}/profile").json()["profile"]
        assert any("课前预习盲区" in (w.get("note") or "") for w in prof_after["weak_points"])

        from syllabusguard import study_notebook
        captured_msgs = []

        class _CaptureChatClient:
            model = "capture-test"
            def chat(self, messages, **_):
                captured_msgs.extend(messages)
                return type("R", (), {"content": "收到预习盲区，我们先补最小性那一步！", "model": "capture-test"})()

        study_notebook.run_study_chat(
            client.app.state.sessions.workspaces, wid,
            "刚听完确界原理，请针对我预习时卡住的地方提问",
            client=_CaptureChatClient(), ui_language="zh-CN",
        )
        prompt_blob = "\n".join(str(m.get("content") or "") for m in captured_msgs)
        assert "Pre-Class Preview Blind Spots & Circled Doubts" in prompt_blob
        assert "漏证最小性" in prompt_blob
        assert "拆成 ε/2" in prompt_blob

        # 13. Study-Tool Ecosystem Hub: Mindmap + Obsidian Vault(.zip+.canvas) + Notion/Yuque CSV + Overleaf + Pomodoro Heatmap!
        mm = client.get(f"/api/study/courses/{wid}/mindmap")
        assert mm.status_code == 200, mm.text
        mm_data = mm.json()
        assert mm_data["branches"] and "flowchart LR" in mm_data["mermaid"]
        assert mm_data["obsidian_canvas"]["nodes"] and mm_data["obsidian_canvas"]["edges"]
        assert "# " in mm_data["xmind_markdown"]

        obs = client.get(f"/api/study/courses/{wid}/export/obsidian")
        assert obs.status_code == 200, obs.text
        obs_data = obs.json()
        assert obs_data["file_count"] >= 5
        zbytes = base64.b64decode(obs_data["zip_base64"])
        with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
            names = zf.namelist()
            assert any(n.endswith("00_课程主页_MOC.md") for n in names)
            assert any(n.endswith("00_课程知识全景.canvas") for n in names)
            assert any("02_错题本/" in n for n in names)

        notion = client.get(f"/api/study/courses/{wid}/export/notion")
        assert notion.status_code == 200, notion.text
        ndata = notion.json()
        assert ndata["row_count"] >= 3 and ndata["csv_content"].startswith("\ufeff")
        assert "课前预习盲区" in ndata["csv_content"]

        ovl = client.post(
            f"/api/study/courses/{wid}/export/overleaf",
            json={"title": "确界原理笔记", "content": "# 确界原理\n设 $\\sup(A+B) = \\sup A + \\sup B$。"},
        )
        assert ovl.status_code == 200, ovl.text
        assert r"\documentclass" in ovl.json()["latex"]
        assert ovl.json()["overleaf_docs_url"] == "https://www.overleaf.com/docs"

        pomo = client.post(
            f"/api/study/courses/{wid}/focus-sessions",
            json={"topic": "数学分析 确界原理", "minutes": 25, "mode": "pomodoro"},
        )
        assert pomo.status_code == 200, pomo.text
        hm = pomo.json()["snapshot"]["focus_heatmap"]
        assert hm["total_focus_minutes"] >= 25 and hm["active_streak_days"] >= 1 and len(hm["days"]) == 84

        # 14. Past-Exam 1:1 Simulator + Chapter Summary/Review (+Feynman) + Syllabus Semester Plan & .ics Export!
        sim = client.post(
            f"/api/study/courses/{wid}/exams/simulate",
            json={
                "past_exam_text": (
                    "2025年数学分析期中考试真题\n"
                    "一、概念辨析选择题（30分）\n1. 若集合 A 有上界，则 sup A 是否必属于 A？\n"
                    "二、定理证明题（40分）\n2. 设 A, B 非空有上界，用 ε 定义证明 sup(A+B) = sup A + sup B。\n"
                    "三、极限计算题（30分）\n3. 求递推数列极限。"
                ),
                "question_count": 4,
                "duration_min": 90,
                "difficulty": "exam_exact",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert sim.status_code == 200, sim.text
        sdata = sim.json()
        assert len(sdata["quiz"]["questions"]) == 4
        assert sdata["blueprint"]["sections"] and sdata["blueprint"]["common_traps"]
        assert "全真仿真试题卷" in sdata["question_paper_markdown"]
        assert "参考答案与踩分点解析卷" in sdata["answer_key_markdown"]

        ch_rev = client.post(
            f"/api/study/courses/{wid}/chapters/review",
            json={"material_id": ch1_id, "chapter_title": "第一章 实数集与函数", "ui_language": "zh-CN"},
            headers={"X-LLM-Mode": "offline"},
        )
        assert ch_rev.status_code == 200, ch_rev.text
        rev = ch_rev.json()["review"]
        rid_ch = rev["review_id"]
        assert rev["key_formulas"] and rev["pitfalls"] and len(rev["checklist"]) >= 4

        ck_upd = list(rev["checklist"])
        ck_upd[0]["done"] = True
        ck_upd[1]["done"] = True
        rev_patch = client.patch(
            f"/api/study/courses/{wid}/chapters/review/{rid_ch}",
            json={
                "checklist": ck_upd,
                "feynman_attempt": "上确界是最小上界，前提是实数集非空有上界，反例 (0,1) 没有最大数但有上确界 1，证明需要写上界和 ε 最小性两步。",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert rev_patch.status_code == 200, rev_patch.text
        rp = rev_patch.json()["review"]
        assert rp["mastery_pct"] == 50 and "费曼复述体检" in rp["feynman_feedback"]

        plan_res = client.post(
            f"/api/study/courses/{wid}/semester-plan",
            json={
                "syllabus_text": (
                    "第1周：第一章 实数集与函数（确界原理）\n"
                    "第2周：第二章 数列极限与单调有界定理\n"
                    "第8周：期中考试与前半学期复盘\n"
                    "第16周：期末考试冲刺"
                ),
                "total_weeks": 16,
                "weekly_hours": 6,
                "target_goal": "数学分析满绩拿 A",
                "ui_language": "zh-CN",
            },
            headers={"X-LLM-Mode": "offline"},
        )
        assert plan_res.status_code == 200, plan_res.text
        pl = plan_res.json()["plan"]
        pl_id = pl["plan_id"]
        assert len(pl["weeks"]) >= 4 and pl["milestones"]

        upd_weeks = list(pl["weeks"])
        upd_weeks[0]["tasks"][0]["done"] = True
        pl_patch = client.patch(
            f"/api/study/courses/{wid}/semester-plan/{pl_id}",
            json={"weeks": upd_weeks},
        )
        assert pl_patch.status_code == 200 and pl_patch.json()["plan"]["completion_pct"] > 0

        ics_res = client.get(f"/api/study/courses/{wid}/semester-plan/{pl_id}/ics")
        assert ics_res.status_code == 200, ics_res.text
        ics = ics_res.json()
        assert ics["events_count"] >= 4 and "BEGIN:VCALENDAR" in ics["ics_content"] and "BEGIN:VEVENT" in ics["ics_content"]


def test_workbench_static_assets_and_js_syntax():
    with TestClient(create_app(db_path=":memory:")) as client:
        for path in (
            "/study_workbench.js",
            "/study_workbench.css",
            "/vendor/katex/katex.min.js",
            "/vendor/katex/katex.min.css",
        ):
            r = client.get(path)
            assert r.status_code == 200, path
            if not path.startswith("/vendor/"):
                assert "no-cache" in r.headers.get("cache-control", ""), path
        index_res = client.get("/")
        assert index_res.status_code == 200
        assert "no-cache" in index_res.headers.get("cache-control", "")
        html = index_res.text
        assert "study_workbench.js?v=" in html and "study_workbench.css?v=" in html
        assert "vendor/katex/katex.min.js" in html and "vendor/katex/katex.min.css" in html
        prov = client.get("/api/study/providers").json()
        assert prov.get("app_version")
        if (ROOT / "docs" / "index.html").is_file():
            home_res = client.get("/home/")
            assert home_res.status_code == 200 and "SyllabusGuard" in home_res.text
            assert "no-cache" in home_res.headers.get("cache-control", "")
        if (ROOT / "docs" / "demo" / "index.html").is_file():
            demo_res = client.get("/demo/", follow_redirects=True)
            assert demo_res.status_code == 200 and "数学分析" in demo_res.text
        demo_zip = ROOT / "demo_packs" / "math_analysis_demo" / "math_analysis_messy_pack.zip"
        if demo_zip.is_file():
            dl = client.get("/demo-pack/math_analysis_messy_pack.zip")
            assert dl.status_code == 200 and len(dl.content) > 1000
            wid = client.post("/api/study/courses", json={"title": "数分Mock验证"}).json()["course"]["workspace_id"]
            batch = client.post(
                f"/api/study/courses/{wid}/materials/batch",
                json={
                    "auto_classify": True,
                    "auto_split": True,
                    "files": [{
                        "filename": demo_zip.name,
                        "content_base64": base64.b64encode(demo_zip.read_bytes()).decode("ascii"),
                    }],
                },
            )
            assert batch.status_code == 200, batch.text
            rep = batch.json()
            assert not rep.get("skipped"), rep.get("skipped")
            by_kind = rep.get("by_kind", {})
            assert by_kind.get("syllabus", 0) >= 1, by_kind
            assert by_kind.get("textbook", 0) >= 3, by_kind
            assert by_kind.get("slides", 0) >= 1, by_kind
            assert by_kind.get("homework", 0) >= 3, by_kind
            assert by_kind.get("exam", 0) >= 1, by_kind
            assert by_kind.get("teacher_notes", 0) >= 1, by_kind
    node = shutil.which("node")
    if node:
        res = subprocess.run([node, "--check", str(ROOT / "web/study_workbench.js")],
                             capture_output=True, text=True, timeout=30)
        assert res.returncode == 0, res.stderr
