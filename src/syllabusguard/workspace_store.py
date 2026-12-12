"""Local SQLite storage for course workspaces and reviewed learning activity."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from threading import RLock
from uuid import uuid4


def _now():
    return datetime.now(timezone.utc).isoformat()


class WorkspaceStore:
    def __init__(self, db_path: str | Path = ":memory:"):
        self.lock = RLock()
        if str(db_path) != ":memory:":
            db_path = Path(db_path).expanduser()
            db_path.parent.mkdir(parents=True, exist_ok=True)
            self.blob_dir = db_path.parent / (db_path.stem + "_blobs")
            self.blob_dir.mkdir(parents=True, exist_ok=True)
        else:
            self.blob_dir = None
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys=ON")
        if str(db_path) != ":memory:":
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS workspaces (
                workspace_id TEXT PRIMARY KEY, title TEXT NOT NULL, course_id TEXT,
                institution_id TEXT, discipline TEXT, assessment_id TEXT, assessment_type TEXT,
                syllabus_text TEXT NOT NULL, source_confirmed INTEGER NOT NULL,
                language_mode TEXT, ui_language TEXT, created_at TEXT, updated_at TEXT,
                learner_id TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS workspace_turns (
                turn_id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                role TEXT NOT NULL, content TEXT NOT NULL, decision TEXT, concept_id TEXT,
                critic_score INTEGER, artifact_markdown TEXT, telemetry_json TEXT, created_at TEXT,
                release_json TEXT);
            CREATE INDEX IF NOT EXISTS turns_by_workspace ON workspace_turns(workspace_id, turn_id);
            CREATE TABLE IF NOT EXISTS workspace_study_plans (
                plan_id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                title TEXT, concepts_json TEXT, markdown TEXT, created_at TEXT, plan_json TEXT);
            CREATE INDEX IF NOT EXISTS plans_by_workspace ON workspace_study_plans(workspace_id, created_at);
            CREATE TABLE IF NOT EXISTS workspace_diagnostics (
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE, event_json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workspace_evidence (
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE, record_json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS learned_workflows (
                workflow_id TEXT PRIMARY KEY, payload_json TEXT NOT NULL, updated_at TEXT);
            CREATE TABLE IF NOT EXISTS course_materials (
                material_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                kind TEXT NOT NULL, title TEXT NOT NULL, filename TEXT,
                content_text TEXT NOT NULL, topics_json TEXT NOT NULL,
                char_count INTEGER NOT NULL DEFAULT 0, page_count INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                source_pdf_path TEXT, page_start INTEGER, page_end INTEGER);
            CREATE INDEX IF NOT EXISTS materials_by_workspace ON course_materials(workspace_id, created_at);
            CREATE TABLE IF NOT EXISTS assessment_records (
                record_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                kind TEXT NOT NULL, title TEXT NOT NULL, date_label TEXT,
                score_text TEXT, problem_ref TEXT, topic TEXT NOT NULL,
                mistake_summary TEXT NOT NULL, root_cause TEXT, correction_note TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS records_by_workspace ON assessment_records(workspace_id, updated_at);
            CREATE TABLE IF NOT EXISTS study_qa_turns (
                qa_id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                role TEXT NOT NULL, content TEXT NOT NULL, mode TEXT, model TEXT,
                cited_sources_json TEXT NOT NULL DEFAULT '[]',
                recalled_mistakes_json TEXT NOT NULL DEFAULT '[]',
                key_takeaway TEXT, latency_ms INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS qa_by_workspace ON study_qa_turns(workspace_id, qa_id);
            CREATE TABLE IF NOT EXISTS course_notes (
                note_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                title TEXT NOT NULL, focus TEXT, markdown TEXT NOT NULL,
                sources_count INTEGER NOT NULL DEFAULT 0,
                mistakes_count INTEGER NOT NULL DEFAULT 0,
                questions_count INTEGER NOT NULL DEFAULT 0,
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS notes_by_workspace ON course_notes(workspace_id, updated_at);
            CREATE TABLE IF NOT EXISTS course_profiles (
                workspace_id TEXT PRIMARY KEY REFERENCES workspaces ON DELETE CASCADE,
                personal_doc TEXT NOT NULL DEFAULT '',
                weak_points_json TEXT NOT NULL DEFAULT '[]',
                mastered_points_json TEXT NOT NULL DEFAULT '[]',
                agent_summary TEXT NOT NULL DEFAULT '',
                auto_updated_at TEXT,
                user_edited_at TEXT,
                updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS mock_quizzes (
                quiz_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                title TEXT NOT NULL, focus TEXT,
                questions_json TEXT NOT NULL,
                answers_json TEXT,
                grading_json TEXT,
                score_earned REAL,
                score_total REAL,
                status TEXT NOT NULL DEFAULT 'draft',
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL,
                submitted_at TEXT);
            CREATE INDEX IF NOT EXISTS quizzes_by_workspace ON mock_quizzes(workspace_id, created_at);
            CREATE TABLE IF NOT EXISTS course_previews (
                preview_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                material_id TEXT,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                book_page_offset INTEGER NOT NULL DEFAULT 0,
                anchors_json TEXT NOT NULL DEFAULT '[]',
                pack_json TEXT NOT NULL,
                answers_json TEXT NOT NULL DEFAULT '{}',
                questions_json TEXT NOT NULL DEFAULT '[]',
                gaps_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'ready',
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS previews_by_workspace ON course_previews(workspace_id, updated_at);
            CREATE TABLE IF NOT EXISTS course_podcasts (
                podcast_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                title TEXT NOT NULL,
                focus TEXT,
                style TEXT NOT NULL DEFAULT 'feynman_duo',
                turns_json TEXT NOT NULL,
                duration_min INTEGER NOT NULL DEFAULT 4,
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS podcasts_by_workspace ON course_podcasts(workspace_id, created_at);
            CREATE TABLE IF NOT EXISTS study_focus_sessions (
                session_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                topic TEXT NOT NULL DEFAULT '',
                minutes INTEGER NOT NULL DEFAULT 25,
                mode TEXT NOT NULL DEFAULT 'pomodoro',
                day_key TEXT NOT NULL,
                completed_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS focus_by_workspace ON study_focus_sessions(workspace_id, day_key);
            CREATE TABLE IF NOT EXISTS chapter_reviews (
                review_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                material_id TEXT,
                chapter_title TEXT NOT NULL,
                summary_markdown TEXT NOT NULL,
                key_formulas_json TEXT NOT NULL DEFAULT '[]',
                pitfalls_json TEXT NOT NULL DEFAULT '[]',
                checklist_json TEXT NOT NULL DEFAULT '[]',
                feynman_attempt TEXT NOT NULL DEFAULT '',
                feynman_feedback TEXT NOT NULL DEFAULT '',
                mastery_pct INTEGER NOT NULL DEFAULT 0,
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS chap_rev_by_workspace ON chapter_reviews(workspace_id, updated_at);
            CREATE TABLE IF NOT EXISTS semester_plans (
                plan_id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
                title TEXT NOT NULL,
                syllabus_source TEXT NOT NULL DEFAULT '',
                total_weeks INTEGER NOT NULL DEFAULT 16,
                weekly_hours INTEGER NOT NULL DEFAULT 6,
                weeks_json TEXT NOT NULL DEFAULT '[]',
                milestones_json TEXT NOT NULL DEFAULT '[]',
                generated_by TEXT NOT NULL DEFAULT 'offline',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS sem_plan_by_workspace ON semester_plans(workspace_id, updated_at);
        """)
        # Forward-compatible migration for existing SQLite files created before PDF caching & Ebbinghaus columns.
        existing_cols = {row[1] for row in self._db.execute("PRAGMA table_info(course_materials)")}
        for col_name, col_def in (("source_pdf_path", "TEXT"), ("page_start", "INTEGER"), ("page_end", "INTEGER")):
            if col_name not in existing_cols:
                self._db.execute(f"ALTER TABLE course_materials ADD COLUMN {col_name} {col_def}")
        rec_cols = {row[1] for row in self._db.execute("PRAGMA table_info(assessment_records)")}
        for col_name, col_def in (
            ("review_count", "INTEGER NOT NULL DEFAULT 0"),
            ("next_review_at", "TEXT"),
            ("last_reviewed_at", "TEXT"),
        ):
            if col_name not in rec_cols:
                self._db.execute(f"ALTER TABLE assessment_records ADD COLUMN {col_name} {col_def}")

    @contextmanager
    def transaction(self):
        with self.lock:
            # Compound writes (both sides of a conversation and its release proof)
            # share the caller's transaction.
            if self._db.in_transaction:
                yield self._db
            else:
                with self._db:
                    self._db.execute("BEGIN IMMEDIATE")
                    yield self._db

    def create_workspace(self, *, title, syllabus_text, course_id=None, institution_id=None,
                         discipline=None, assessment_id="course", assessment_type=None,
                         source_confirmed=False, language_mode="en_only", ui_language="en-US",
                         learner_id=None):
        key, now = uuid4().hex, _now()
        with self.transaction() as db:
            db.execute("INSERT INTO workspaces VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
                       (key, title, course_id, institution_id, discipline, assessment_id, assessment_type,
                        syllabus_text, int(source_confirmed), language_mode, ui_language, now, now,
                        learner_id or key))
            return self.get_workspace(key)

    def list_workspaces(self, limit=50):
        with self.lock:
            rows = self._db.execute("""SELECT w.*, (SELECT COUNT(*) FROM workspace_turns t
                WHERE t.workspace_id = w.workspace_id AND t.role = 'assistant') AS turn_count
                FROM workspaces w ORDER BY updated_at DESC, workspace_id LIMIT ?""", (max(0, limit),))
            return [dict(row, source_confirmed=bool(row["source_confirmed"])) for row in rows]

    def get_workspace(self, workspace_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM workspaces WHERE workspace_id=?", (workspace_id,)).fetchone()
            return dict(row, source_confirmed=bool(row["source_confirmed"])) if row else None

    def delete_workspace(self, workspace_id):
        with self.transaction() as db:
            return bool(db.execute("DELETE FROM workspaces WHERE workspace_id=?", (workspace_id,)).rowcount)

    def advance_revision(self, workspace_id, expected):
        with self.transaction() as db:
            return bool(db.execute("""UPDATE workspaces SET revision=revision+1,updated_at=?
                WHERE workspace_id=? AND revision=?""", (_now(), workspace_id, expected)).rowcount)

    def append_turn(self, workspace_id, role, content, *, decision=None, concept_id=None, critic_score=None,
                    artifact_markdown=None, telemetry=None, release=None):
        now = _now()
        with self.transaction() as db:
            cursor = db.execute("""INSERT INTO workspace_turns
                (workspace_id,role,content,decision,concept_id,critic_score,artifact_markdown,
                 telemetry_json,created_at,release_json) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (workspace_id, role, content, decision, concept_id, critic_score, artifact_markdown,
                 json.dumps(telemetry or {}), now, json.dumps(release) if release else None))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
            return cursor.lastrowid

    def list_turns(self, workspace_id, limit=100):
        with self.lock:
            rows = self._db.execute("""SELECT turn_id,workspace_id,role,content,decision,concept_id,
                critic_score,artifact_markdown,telemetry_json,created_at FROM workspace_turns
                  WHERE workspace_id=? ORDER BY turn_id DESC LIMIT ?""", (workspace_id, -1 if limit is None else max(0, limit)))
            turns = [dict(row) for row in rows]
            for turn in turns:
                turn["telemetry"] = json.loads(turn.pop("telemetry_json"))
            return turns[::-1]

    def load_releases(self, workspace_id):
        with self.lock:
            return [json.loads(row[0]) for row in self._db.execute("""SELECT release_json FROM workspace_turns
                WHERE workspace_id=? AND release_json IS NOT NULL ORDER BY turn_id""", (workspace_id,))]

    def save_preferences(self, workspace_id, mode, ui_language):
        with self.transaction() as db:
            db.execute("UPDATE workspaces SET language_mode=?, ui_language=?, updated_at=? WHERE workspace_id=?",
                       (mode, ui_language, _now(), workspace_id))

    def save_study_plan(self, workspace_id, plan):
        now = _now()
        with self.transaction() as db:
            db.execute("INSERT INTO workspace_study_plans VALUES (?,?,?,?,?,?,?)",
                       (plan["plan_id"], workspace_id, plan["title"], json.dumps(plan["detected_concepts"]),
                        plan["markdown"], now, json.dumps(plan)))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))

    def list_study_plans(self, workspace_id):
        with self.lock:
            return [dict(json.loads(row[0]), created_at=row[1]) for row in self._db.execute(
                "SELECT plan_json,created_at FROM workspace_study_plans WHERE workspace_id=? ORDER BY created_at",
                (workspace_id,))]

    def save_diagnostic(self, workspace_id, event):
        with self.transaction() as db:
            db.execute("INSERT INTO workspace_diagnostics VALUES (?,?)", (workspace_id, event.model_dump_json()))

    def load_diagnostics(self, workspace_id):
        with self.lock:
            return [json.loads(row[0]) for row in self._db.execute(
                "SELECT event_json FROM workspace_diagnostics WHERE workspace_id=? ORDER BY rowid", (workspace_id,))]

    def save_evidence(self, workspace_id, record):
        with self.transaction() as db:
            db.execute("INSERT INTO workspace_evidence VALUES (?,?)", (workspace_id, json.dumps(record)))

    def load_evidence(self, workspace_id):
        with self.lock:
            return [json.loads(row[0]) for row in self._db.execute(
                "SELECT record_json FROM workspace_evidence WHERE workspace_id=? ORDER BY rowid", (workspace_id,))]

    def save_workflow(self, workflow_dict):
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO learned_workflows VALUES (?,?,?)",
                       (workflow_dict["id"], json.dumps(workflow_dict), _now()))

    def delete_workflow(self, workflow_id):
        with self.transaction() as db:
            db.execute("DELETE FROM learned_workflows WHERE workflow_id=?", (workflow_id,))

    def load_workflows(self) -> list[dict]:
        with self.lock:
            return [json.loads(row[0]) for row in self._db.execute("SELECT payload_json FROM learned_workflows")]

    # --------------------------------------------------------- course study memory

    def list_study_courses(self, limit=50):
        with self.lock:
            rows = self._db.execute("""SELECT w.*,
                (SELECT COUNT(*) FROM course_materials m WHERE m.workspace_id = w.workspace_id) AS materials_count,
                (SELECT COUNT(*) FROM assessment_records r WHERE r.workspace_id = w.workspace_id) AS mistakes_total_count,
                (SELECT COUNT(*) FROM assessment_records r WHERE r.workspace_id = w.workspace_id AND r.status != 'mastered') AS mistakes_open_count,
                (SELECT COUNT(*) FROM study_qa_turns q WHERE q.workspace_id = w.workspace_id AND q.role = 'user') AS questions_count,
                (SELECT COUNT(*) FROM course_notes n WHERE n.workspace_id = w.workspace_id) AS notes_count
                FROM workspaces w ORDER BY updated_at DESC, workspace_id LIMIT ?""", (max(0, limit),))
            return [dict(row, source_confirmed=bool(row["source_confirmed"])) for row in rows]

    def save_pdf_blob(self, workspace_id: str, filename: str, raw_bytes: bytes) -> str | None:
        """Persist an uploaded PDF on disk alongside SQLite so large books don't need re-uploading."""
        if self.blob_dir is None:
            return None
        ws_dir = self.blob_dir / workspace_id
        ws_dir.mkdir(parents=True, exist_ok=True)
        safe_ext = Path(filename or "doc.pdf").suffix.lower() or ".pdf"
        blob_path = ws_dir / f"{uuid4().hex}{safe_ext}"
        blob_path.write_bytes(raw_bytes)
        return str(blob_path)

    def add_material(self, workspace_id, *, kind, title, content_text, filename=None, topics=None,
                     page_count=1, source_pdf_path=None, page_start=None, page_end=None):
        mid, now = uuid4().hex, _now()
        topics_list = list(topics or [])
        with self.transaction() as db:
            db.execute("""INSERT INTO course_materials
                (material_id,workspace_id,kind,title,filename,content_text,topics_json,char_count,
                 page_count,created_at,source_pdf_path,page_start,page_end)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (mid, workspace_id, kind, title, filename, content_text,
                 json.dumps(topics_list, ensure_ascii=False), len(content_text), max(1, int(page_count)),
                 now, source_pdf_path, page_start, page_end))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_material(mid)

    def get_material(self, material_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM course_materials WHERE material_id=?", (material_id,)).fetchone()
            if not row:
                return None
            out = dict(row)
            out["topics"] = json.loads(out.pop("topics_json"))
            out["has_source_pdf"] = bool(out.get("source_pdf_path") and Path(out["source_pdf_path"]).is_file())
            return out

    def list_materials(self, workspace_id, *, include_text=False):
        cols = ("material_id,workspace_id,kind,title,filename,content_text,topics_json,char_count,"
                "page_count,created_at,source_pdf_path,page_start,page_end"
                if include_text else
                "material_id,workspace_id,kind,title,filename,topics_json,char_count,"
                "page_count,created_at,source_pdf_path,page_start,page_end")
        with self.lock:
            rows = self._db.execute(f"SELECT {cols} FROM course_materials WHERE workspace_id=? ORDER BY created_at DESC",
                                    (workspace_id,))
            items = []
            for row in rows:
                d = dict(row)
                d["topics"] = json.loads(d.pop("topics_json"))
                pdf_p = d.get("source_pdf_path")
                d["has_source_pdf"] = bool(pdf_p and Path(pdf_p).is_file())
                if not include_text:
                    d.pop("source_pdf_path", None)  # Keep absolute host path internal
                items.append(d)
            return items

    def delete_material(self, workspace_id, material_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM course_materials WHERE workspace_id=? AND material_id=?",
                                 (workspace_id, material_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    def update_material(self, workspace_id, material_id, *, kind=None, title=None):
        updates = {}
        if kind is not None:
            updates["kind"] = kind
        if title is not None:
            updates["title"] = title
        if not updates:
            return self.get_material(material_id)
        now = _now()
        clauses = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [workspace_id, material_id]
        with self.transaction() as db:
            changed = db.execute(f"UPDATE course_materials SET {clauses} WHERE workspace_id=? AND material_id=?",
                                 values).rowcount
            if not changed:
                return None
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_material(material_id)

    def update_material_content(self, workspace_id, material_id, *, content_text, topics=None):
        now = _now()
        with self.transaction() as db:
            if topics is not None:
                changed = db.execute(
                    "UPDATE course_materials SET content_text=?, char_count=?, topics_json=? WHERE workspace_id=? AND material_id=?",
                    (content_text, len(content_text), json.dumps(list(topics), ensure_ascii=False), workspace_id, material_id),
                ).rowcount
            else:
                changed = db.execute(
                    "UPDATE course_materials SET content_text=?, char_count=? WHERE workspace_id=? AND material_id=?",
                    (content_text, len(content_text), workspace_id, material_id),
                ).rowcount
            if not changed:
                return None
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_material(material_id)

    def upsert_material_by_title(self, workspace_id, *, kind, title, content_text, filename=None,
                                 topics=None, page_count=1, source_pdf_path=None, page_start=None, page_end=None):
        """Update existing material with the exact same title instead of creating duplicate LaTeX copies."""
        with self.lock:
            row = self._db.execute(
                "SELECT material_id FROM course_materials WHERE workspace_id=? AND title=? ORDER BY created_at DESC LIMIT 1",
                (workspace_id, title),
            ).fetchone()
        if row:
            return self.update_material_content(workspace_id, row["material_id"], content_text=content_text, topics=topics)
        return self.add_material(
            workspace_id, kind=kind, title=title, content_text=content_text, filename=filename,
            topics=topics, page_count=page_count, source_pdf_path=source_pdf_path,
            page_start=page_start, page_end=page_end,
        )

    @staticmethod
    def _decorate_record(row):
        d = dict(row)
        now = _now()
        rc = int(d.get("review_count") or 0)
        d["review_count"] = rc
        next_at = d.get("next_review_at")
        status = d.get("status") or "open"
        d["is_due"] = bool(status != "mastered" and (not next_at or next_at <= now))
        stage_names = ("新错题 · 今日必复盘", "艾宾浩斯第 1 轮 (1天)", "艾宾浩斯第 2 轮 (3天)",
                       "艾宾浩斯第 3 轮 (7天)", "艾宾浩斯第 4 轮 (14天)")
        d["ebbinghaus_stage"] = "已巩固掌握" if status == "mastered" else stage_names[min(rc, len(stage_names) - 1)]
        return d

    def add_assessment_record(self, workspace_id, *, kind, title, topic, mistake_summary,
                              date_label=None, score_text=None, problem_ref=None,
                              root_cause=None, correction_note=None, status="open"):
        rid, now = uuid4().hex, _now()
        next_rev = None if status == "mastered" else now
        with self.transaction() as db:
            db.execute("""INSERT INTO assessment_records
                (record_id,workspace_id,kind,title,date_label,score_text,problem_ref,topic,
                 mistake_summary,root_cause,correction_note,status,created_at,updated_at,
                 review_count,next_review_at,last_reviewed_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (rid, workspace_id, kind, title, date_label, score_text, problem_ref, topic,
                 mistake_summary, root_cause, correction_note, status, now, now, 0, next_rev, None))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_assessment_record(rid)

    def get_assessment_record(self, record_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM assessment_records WHERE record_id=?", (record_id,)).fetchone()
            return self._decorate_record(row) if row else None

    def list_assessment_records(self, workspace_id):
        with self.lock:
            rows = self._db.execute("""SELECT * FROM assessment_records WHERE workspace_id=?
                ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'reviewing' THEN 1 ELSE 2 END,
                         updated_at DESC""", (workspace_id,))
            return [self._decorate_record(row) for row in rows]

    def mark_record_reviewed(self, workspace_id, record_id, *, remembered: bool = True):
        """Advance or reset an assessment mistake on the Ebbinghaus spaced-repetition curve (1/3/7/14 days)."""
        rec = self.get_assessment_record(record_id)
        if not rec or rec["workspace_id"] != workspace_id:
            return None
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        intervals_days = (1, 3, 7, 14)
        if remembered:
            next_rc = int(rec.get("review_count") or 0) + 1
            if next_rc >= len(intervals_days):
                new_status = "mastered"
                next_at = None
            else:
                new_status = "reviewing"
                next_at = (now_dt + timedelta(days=intervals_days[next_rc - 1])).isoformat()
        else:
            next_rc = 0
            new_status = "open"
            next_at = now
        with self.transaction() as db:
            db.execute("""UPDATE assessment_records
                SET review_count=?, status=?, next_review_at=?, last_reviewed_at=?, updated_at=?
                WHERE workspace_id=? AND record_id=?""",
                (next_rc, new_status, next_at, now, now, workspace_id, record_id))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_assessment_record(record_id)

    def update_assessment_record(self, workspace_id, record_id, **fields):
        allowed = {"kind", "title", "date_label", "score_text", "problem_ref", "topic",
                   "mistake_summary", "root_cause", "correction_note", "status"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_assessment_record(record_id)
        now = _now()
        updates["updated_at"] = now
        clauses = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [workspace_id, record_id]
        with self.transaction() as db:
            changed = db.execute(f"UPDATE assessment_records SET {clauses} WHERE workspace_id=? AND record_id=?",
                                 values).rowcount
            if not changed:
                return None
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_assessment_record(record_id)

    def delete_assessment_record(self, workspace_id, record_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM assessment_records WHERE workspace_id=? AND record_id=?",
                                 (workspace_id, record_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    def append_study_qa(self, workspace_id, role, content, *, mode=None, model=None,
                        cited_sources=None, recalled_mistakes=None, key_takeaway=None, latency_ms=0):
        now = _now()
        with self.transaction() as db:
            cursor = db.execute("""INSERT INTO study_qa_turns
                (workspace_id,role,content,mode,model,cited_sources_json,recalled_mistakes_json,
                 key_takeaway,latency_ms,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (workspace_id, role, content, mode, model,
                 json.dumps(list(cited_sources or []), ensure_ascii=False),
                 json.dumps(list(recalled_mistakes or []), ensure_ascii=False),
                 key_takeaway, int(latency_ms or 0), now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
            qa_id = cursor.lastrowid
        with self.lock:
            row = self._db.execute("SELECT * FROM study_qa_turns WHERE qa_id=?", (qa_id,)).fetchone()
            return self._decode_qa(row)

    @staticmethod
    def _decode_qa(row):
        d = dict(row)
        d["cited_sources"] = json.loads(d.pop("cited_sources_json"))
        d["recalled_mistakes"] = json.loads(d.pop("recalled_mistakes_json"))
        return d

    def list_study_qa(self, workspace_id, limit=120):
        with self.lock:
            rows = self._db.execute("""SELECT * FROM study_qa_turns WHERE workspace_id=?
                ORDER BY qa_id DESC LIMIT ?""", (workspace_id, -1 if limit is None else max(0, limit)))
            return [self._decode_qa(row) for row in rows][::-1]

    def save_course_note(self, workspace_id, *, title, markdown, focus=None,
                         sources_count=0, mistakes_count=0, questions_count=0, generated_by="offline"):
        nid, now = uuid4().hex, _now()
        with self.transaction() as db:
            db.execute("""INSERT INTO course_notes
                (note_id,workspace_id,title,focus,markdown,sources_count,mistakes_count,
                 questions_count,generated_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (nid, workspace_id, title, focus, markdown,
                 int(sources_count), int(mistakes_count), int(questions_count), generated_by, now, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_course_note(nid)

    def get_course_note(self, note_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM course_notes WHERE note_id=?", (note_id,)).fetchone()
            return dict(row) if row else None

    def list_course_notes(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM course_notes WHERE workspace_id=? ORDER BY updated_at DESC",
                                    (workspace_id,))
            return [dict(row) for row in rows]

    def update_course_note(self, workspace_id, note_id, *, title=None, markdown=None):
        updates = {}
        if title is not None:
            updates["title"] = title
        if markdown is not None:
            updates["markdown"] = markdown
        if not updates:
            return self.get_course_note(note_id)
        now = _now()
        updates["updated_at"] = now
        clauses = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [workspace_id, note_id]
        with self.transaction() as db:
            changed = db.execute(f"UPDATE course_notes SET {clauses} WHERE workspace_id=? AND note_id=?",
                                 values).rowcount
            if not changed:
                return None
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_course_note(note_id)

    def delete_course_note(self, workspace_id, note_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM course_notes WHERE workspace_id=? AND note_id=?",
                                 (workspace_id, note_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    # ------------------------------------------------- personal profile & mock quizzes

    def get_course_profile(self, workspace_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM course_profiles WHERE workspace_id=?", (workspace_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["weak_points"] = json.loads(d.pop("weak_points_json"))
            d["mastered_points"] = json.loads(d.pop("mastered_points_json"))
            return d

    def upsert_course_profile(self, workspace_id, *, personal_doc=None, weak_points=None,
                              mastered_points=None, agent_summary=None,
                              auto_updated=False, user_edited=False):
        existing = self.get_course_profile(workspace_id)
        now = _now()
        p_doc = existing["personal_doc"] if (personal_doc is None and existing) else (personal_doc or "")
        w_pts = existing["weak_points"] if (weak_points is None and existing) else list(weak_points or [])
        m_pts = existing["mastered_points"] if (mastered_points is None and existing) else list(mastered_points or [])
        a_sum = existing["agent_summary"] if (agent_summary is None and existing) else (agent_summary or "")
        auto_ts = now if auto_updated else (existing["auto_updated_at"] if existing else None)
        user_ts = now if user_edited else (existing["user_edited_at"] if existing else None)
        with self.transaction() as db:
            db.execute("""INSERT OR REPLACE INTO course_profiles
                (workspace_id,personal_doc,weak_points_json,mastered_points_json,agent_summary,
                 auto_updated_at,user_edited_at,updated_at) VALUES (?,?,?,?,?,?,?,?)""",
                (workspace_id, p_doc, json.dumps(w_pts, ensure_ascii=False),
                 json.dumps(m_pts, ensure_ascii=False), a_sum, auto_ts, user_ts, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_course_profile(workspace_id)

    def create_mock_quiz(self, workspace_id, *, title, questions, focus=None, generated_by="offline"):
        qid, now = uuid4().hex, _now()
        total = float(sum(float(q.get("points", 1)) for q in questions))
        with self.transaction() as db:
            db.execute("""INSERT INTO mock_quizzes
                (quiz_id,workspace_id,title,focus,questions_json,answers_json,grading_json,
                 score_earned,score_total,status,generated_by,created_at,submitted_at)
                VALUES (?,?,?,?,?,NULL,NULL,NULL,?,'ready',?,?,NULL)""",
                (qid, workspace_id, title, focus, json.dumps(questions, ensure_ascii=False),
                 total, generated_by, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_mock_quiz(qid)

    @staticmethod
    def _decode_quiz(row):
        d = dict(row)
        d["questions"] = json.loads(d.pop("questions_json"))
        d["answers"] = json.loads(d.pop("answers_json")) if d["answers_json"] else {}
        d["grading"] = json.loads(d.pop("grading_json")) if d["grading_json"] else None
        return d

    def get_mock_quiz(self, quiz_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM mock_quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
            return self._decode_quiz(row) if row else None

    def list_mock_quizzes(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM mock_quizzes WHERE workspace_id=? ORDER BY created_at DESC",
                                    (workspace_id,))
            return [self._decode_quiz(row) for row in rows]

    def submit_mock_quiz(self, workspace_id, quiz_id, *, answers, grading, score_earned, score_total):
        now = _now()
        with self.transaction() as db:
            changed = db.execute("""UPDATE mock_quizzes
                SET answers_json=?, grading_json=?, score_earned=?, score_total=?, status='graded', submitted_at=?
                WHERE workspace_id=? AND quiz_id=?""",
                (json.dumps(answers, ensure_ascii=False), json.dumps(grading, ensure_ascii=False),
                 float(score_earned), float(score_total), now, workspace_id, quiz_id)).rowcount
            if not changed:
                return None
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_mock_quiz(quiz_id)

    def delete_mock_quiz(self, workspace_id, quiz_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM mock_quizzes WHERE workspace_id=? AND quiz_id=?",
                                 (workspace_id, quiz_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    # ------------------------------------------------- pre-class preview packs

    @staticmethod
    def _decode_preview(row):
        d = dict(row)
        d["anchors"] = json.loads(d.pop("anchors_json"))
        d["pack"] = json.loads(d.pop("pack_json"))
        d["answers"] = json.loads(d.pop("answers_json"))
        d["classroom_questions"] = json.loads(d.pop("questions_json"))
        d["preview_gaps"] = json.loads(d.pop("gaps_json"))
        return d

    def create_course_preview(self, workspace_id, *, material_id=None, title, topic,
                              book_page_offset=0, anchors=None, pack=None, generated_by="offline"):
        pid, now = uuid4().hex, _now()
        with self.transaction() as db:
            db.execute("""INSERT INTO course_previews
                (preview_id,workspace_id,material_id,title,topic,book_page_offset,anchors_json,
                 pack_json,answers_json,questions_json,gaps_json,status,generated_by,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,'ready',?,?,?)""",
                (pid, workspace_id, material_id, title, topic, int(book_page_offset or 0),
                 json.dumps(list(anchors or []), ensure_ascii=False),
                 json.dumps(pack or {}, ensure_ascii=False),
                 "{}", "[]", "[]", generated_by, now, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_course_preview(pid)

    def get_course_preview(self, preview_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM course_previews WHERE preview_id=?", (preview_id,)).fetchone()
            return self._decode_preview(row) if row else None

    def list_course_previews(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM course_previews WHERE workspace_id=? ORDER BY updated_at DESC",
                                    (workspace_id,))
            return [self._decode_preview(row) for row in rows]

    def update_course_preview(self, workspace_id, preview_id, *, answers=None, classroom_questions=None,
                              preview_gaps=None, status=None):
        existing = self.get_course_preview(preview_id)
        if not existing or existing["workspace_id"] != workspace_id:
            return None
        now = _now()
        new_ans = existing["answers"] if answers is None else dict(answers)
        new_qs = existing["classroom_questions"] if classroom_questions is None else list(classroom_questions)
        new_gaps = existing["preview_gaps"] if preview_gaps is None else list(preview_gaps)
        new_status = status or existing["status"]
        with self.transaction() as db:
            db.execute("""UPDATE course_previews
                SET answers_json=?, questions_json=?, gaps_json=?, status=?, updated_at=?
                WHERE workspace_id=? AND preview_id=?""",
                (json.dumps(new_ans, ensure_ascii=False), json.dumps(new_qs, ensure_ascii=False),
                 json.dumps(new_gaps, ensure_ascii=False), new_status, now, workspace_id, preview_id))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_course_preview(preview_id)

    def delete_course_preview(self, workspace_id, preview_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM course_previews WHERE workspace_id=? AND preview_id=?",
                                 (workspace_id, preview_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    # ------------------------------------------------- audio overview podcasts

    @staticmethod
    def _decode_podcast(row):
        d = dict(row)
        d["turns"] = json.loads(d.pop("turns_json"))
        return d

    def create_course_podcast(self, workspace_id, *, title, focus=None, style="feynman_duo",
                              turns=None, duration_min=4, generated_by="offline"):
        pid, now = uuid4().hex, _now()
        with self.transaction() as db:
            db.execute("""INSERT INTO course_podcasts
                (podcast_id,workspace_id,title,focus,style,turns_json,duration_min,generated_by,created_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (pid, workspace_id, title, focus, style,
                 json.dumps(list(turns or []), ensure_ascii=False),
                 int(duration_min or 4), generated_by, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        with self.lock:
            row = self._db.execute("SELECT * FROM course_podcasts WHERE podcast_id=?", (pid,)).fetchone()
            return self._decode_podcast(row)

    def list_course_podcasts(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM course_podcasts WHERE workspace_id=? ORDER BY created_at DESC",
                                    (workspace_id,))
            return [self._decode_podcast(row) for row in rows]

    def delete_course_podcast(self, workspace_id, podcast_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM course_podcasts WHERE workspace_id=? AND podcast_id=?",
                                 (workspace_id, podcast_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    # ------------------------------------------------- pomodoro focus sessions

    def log_focus_session(self, workspace_id, *, topic="", minutes=25, mode="pomodoro"):
        sid, now = uuid4().hex, _now()
        day_key = now[:10]
        mins = max(1, min(240, int(minutes or 25)))
        with self.transaction() as db:
            db.execute("""INSERT INTO study_focus_sessions
                (session_id,workspace_id,topic,minutes,mode,day_key,completed_at)
                VALUES (?,?,?,?,?,?,?)""",
                (sid, workspace_id, (topic or "").strip()[:140], mins, mode, day_key, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        with self.lock:
            row = self._db.execute("SELECT * FROM study_focus_sessions WHERE session_id=?", (sid,)).fetchone()
            return dict(row)

    def list_focus_sessions(self, workspace_id, limit=200):
        with self.lock:
            rows = self._db.execute(
                "SELECT * FROM study_focus_sessions WHERE workspace_id=? ORDER BY completed_at DESC LIMIT ?",
                (workspace_id, max(1, int(limit))))
            return [dict(row) for row in rows]

    # ------------------------------------------------- chapter summaries & reviews

    @staticmethod
    def _decode_chapter_review(row):
        d = dict(row)
        d["key_formulas"] = json.loads(d.pop("key_formulas_json"))
        d["pitfalls"] = json.loads(d.pop("pitfalls_json"))
        d["checklist"] = json.loads(d.pop("checklist_json"))
        return d

    def create_chapter_review(self, workspace_id, *, material_id=None, chapter_title, summary_markdown,
                              key_formulas=None, pitfalls=None, checklist=None, generated_by="offline"):
        rid, now = uuid4().hex, _now()
        ck = list(checklist or [])
        done_n = sum(1 for item in ck if item.get("done"))
        pct = round(100 * done_n / len(ck)) if ck else 0
        with self.transaction() as db:
            db.execute("""INSERT INTO chapter_reviews
                (review_id,workspace_id,material_id,chapter_title,summary_markdown,
                 key_formulas_json,pitfalls_json,checklist_json,feynman_attempt,feynman_feedback,
                 mastery_pct,generated_by,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,'','',?,?,?,?)""",
                (rid, workspace_id, material_id, chapter_title, summary_markdown,
                 json.dumps(list(key_formulas or []), ensure_ascii=False),
                 json.dumps(list(pitfalls or []), ensure_ascii=False),
                 json.dumps(ck, ensure_ascii=False), pct, generated_by, now, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_chapter_review(rid)

    def get_chapter_review(self, review_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM chapter_reviews WHERE review_id=?", (review_id,)).fetchone()
            return self._decode_chapter_review(row) if row else None

    def list_chapter_reviews(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM chapter_reviews WHERE workspace_id=? ORDER BY updated_at DESC",
                                    (workspace_id,))
            return [self._decode_chapter_review(row) for row in rows]

    def update_chapter_review(self, workspace_id, review_id, *, checklist=None,
                              feynman_attempt=None, feynman_feedback=None):
        existing = self.get_chapter_review(review_id)
        if not existing or existing["workspace_id"] != workspace_id:
            return None
        now = _now()
        ck = existing["checklist"] if checklist is None else list(checklist)
        done_n = sum(1 for item in ck if item.get("done"))
        pct = round(100 * done_n / len(ck)) if ck else existing["mastery_pct"]
        attempt = existing["feynman_attempt"] if feynman_attempt is None else str(feynman_attempt)
        fb = existing["feynman_feedback"] if feynman_feedback is None else str(feynman_feedback)
        with self.transaction() as db:
            db.execute("""UPDATE chapter_reviews
                SET checklist_json=?, feynman_attempt=?, feynman_feedback=?, mastery_pct=?, updated_at=?
                WHERE workspace_id=? AND review_id=?""",
                (json.dumps(ck, ensure_ascii=False), attempt, fb, pct, now, workspace_id, review_id))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_chapter_review(review_id)

    def delete_chapter_review(self, workspace_id, review_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM chapter_reviews WHERE workspace_id=? AND review_id=?",
                                 (workspace_id, review_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    # ------------------------------------------------- semester syllabus study plans

    @staticmethod
    def _decode_semester_plan(row):
        d = dict(row)
        d["weeks"] = json.loads(d.pop("weeks_json"))
        d["milestones"] = json.loads(d.pop("milestones_json"))
        total_tasks = sum(len(w.get("tasks") or []) for w in d["weeks"])
        done_tasks = sum(1 for w in d["weeks"] for t in (w.get("tasks") or []) if t.get("done"))
        d["completion_pct"] = round(100 * done_tasks / total_tasks) if total_tasks else 0
        return d

    def create_semester_plan(self, workspace_id, *, title, syllabus_source="", total_weeks=16,
                             weekly_hours=6, weeks=None, milestones=None, generated_by="offline"):
        pid, now = uuid4().hex, _now()
        with self.transaction() as db:
            db.execute("""INSERT INTO semester_plans
                (plan_id,workspace_id,title,syllabus_source,total_weeks,weekly_hours,
                 weeks_json,milestones_json,generated_by,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (pid, workspace_id, title, syllabus_source[:12000], int(total_weeks or 16),
                 int(weekly_hours or 6),
                 json.dumps(list(weeks or []), ensure_ascii=False),
                 json.dumps(list(milestones or []), ensure_ascii=False),
                 generated_by, now, now))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_semester_plan(pid)

    def get_semester_plan(self, plan_id):
        with self.lock:
            row = self._db.execute("SELECT * FROM semester_plans WHERE plan_id=?", (plan_id,)).fetchone()
            return self._decode_semester_plan(row) if row else None

    def list_semester_plans(self, workspace_id):
        with self.lock:
            rows = self._db.execute("SELECT * FROM semester_plans WHERE workspace_id=? ORDER BY updated_at DESC",
                                    (workspace_id,))
            return [self._decode_semester_plan(row) for row in rows]

    def update_semester_plan(self, workspace_id, plan_id, *, weeks=None, milestones=None):
        existing = self.get_semester_plan(plan_id)
        if not existing or existing["workspace_id"] != workspace_id:
            return None
        now = _now()
        new_weeks = existing["weeks"] if weeks is None else list(weeks)
        new_ms = existing["milestones"] if milestones is None else list(milestones)
        with self.transaction() as db:
            db.execute("""UPDATE semester_plans
                SET weeks_json=?, milestones_json=?, updated_at=?
                WHERE workspace_id=? AND plan_id=?""",
                (json.dumps(new_weeks, ensure_ascii=False),
                 json.dumps(new_ms, ensure_ascii=False), now, workspace_id, plan_id))
            db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (now, workspace_id))
        return self.get_semester_plan(plan_id)

    def delete_semester_plan(self, workspace_id, plan_id):
        with self.transaction() as db:
            ok = bool(db.execute("DELETE FROM semester_plans WHERE workspace_id=? AND plan_id=?",
                                 (workspace_id, plan_id)).rowcount)
            if ok:
                db.execute("UPDATE workspaces SET updated_at=? WHERE workspace_id=?", (_now(), workspace_id))
            return ok

    def close(self):
        with self.lock:
            self._db.close()
