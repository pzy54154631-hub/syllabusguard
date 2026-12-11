"""Local SQLite storage for course workspaces and reviewed learning activity."""
from contextlib import contextmanager
from datetime import datetime, timezone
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
        """)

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

    def close(self):
        with self.lock:
            self._db.close()
