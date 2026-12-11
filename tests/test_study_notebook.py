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


def test_workbench_static_assets_and_js_syntax():
    with TestClient(create_app(db_path=":memory:")) as client:
        for path in ("/study_workbench.js", "/study_workbench.css"):
            r = client.get(path)
            assert r.status_code == 200
        assert "study_workbench.js" in client.get("/").text
    node = shutil.which("node")
    if node:
        res = subprocess.run([node, "--check", str(ROOT / "web/study_workbench.js")],
                             capture_output=True, text=True, timeout=30)
        assert res.returncode == 0, res.stderr
