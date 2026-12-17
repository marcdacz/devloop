"""Sequential, explicitly approved development workflow."""
import hashlib
import uuid
import os
import json
import sqlite3
import subprocess
from pathlib import Path
from contextlib import contextmanager

from .skills import instruction, version, ROLES
from .harnesses.base import AgentRequest
from .harnesses.registry import get_adapter

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

class Workflow:
    def __init__(self, workspace, config, adapter_factory=get_adapter, validator=None):
        self.workspace = Path(workspace).resolve()
        self.config = config
        self.adapter_factory = adapter_factory
        self.validator = validator or self.validate
        folder = self.workspace / ".devloop"
        folder.mkdir(mode=0o700, exist_ok=True)
        self.db = folder / "state.sqlite"
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, state TEXT NOT NULL, plan TEXT NOT NULL,
                approved TEXT, evidence TEXT NOT NULL DEFAULT '[]')""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
            for name in ("review", "review_revision"):
                if name not in columns:
                    db.execute(f"ALTER TABLE tasks ADD COLUMN {name} TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS outbox (
                id TEXT PRIMARY KEY, task_id TEXT NOT NULL, event TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                delivered_at TEXT)""")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.db)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def emit(self, db, task, event):
        db.execute("INSERT INTO outbox(id,task_id,event) VALUES(?,?,?)",
                   (uuid.uuid4().hex, task, event))

    def events(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM outbox WHERE delivered_at IS NULL ORDER BY rowid")]

    def review_approve(self, task, revision):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            if not row or row["state"] != "awaiting_review" or not row["review_revision"] or row["review_revision"] != revision:
                raise ValueError("Current review revision required")
            if self.snapshot() != revision:
                raise ValueError("Workspace changed since review")
            db.execute("UPDATE tasks SET state='review_approved' WHERE id=?", (task,))
            self.emit(db, task, "review_approved")

    def snapshot(self):
        # Include tracked and untracked nonignored files; reject unsafe paths.
        paths = subprocess.check_output(["git","ls-files","-z","--cached","--others","--exclude-standard"],cwd=self.workspace).split(b"\0")
        h = hashlib.sha256()
        h.update(subprocess.check_output(["git","rev-parse","HEAD"],cwd=self.workspace))
        for raw in sorted(set(paths)):
            if not raw:
                continue
            p = self.workspace / os.fsdecode(raw)
            h.update(len(raw).to_bytes(8,"big") + raw)
            if p.is_symlink() or not p.resolve().is_relative_to(self.workspace):
                raise ValueError("Unsafe workspace path")
            if p.is_file():
                h.update(b"file" + p.stat().st_mode.to_bytes(8,"big"))
                h.update(hashlib.sha256(p.read_bytes()).digest())
            elif not p.exists():
                h.update(b"deleted")
            else:
                raise ValueError("Unsupported workspace entry")
        return h.hexdigest()

    def status(self, task):
        with self.connection() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            return dict(row)

    def agent(self, role, prompt, write=False):
        prompt = instruction(role) + "\n\n# Task context\n" + prompt
        a = self.config["agents"][role]
        h = self.config["harnesses"][a["harness"]]
        return self.adapter_factory(h["type"], h.get("command")).execute(
            AgentRequest(a["provider"], a["model"], prompt, self.workspace,
                         a.get("timeout_seconds", 900), write, a.get("reasoning_effort")))

    def plan(self, task, request):
        if not request.strip():
            raise ValueError("Empty request")
        result = self.agent("planner", "Create a plan and explicit acceptance criteria. Do not edit files. Request:\n"+request)
        if result.status != "completed" or not result.output.strip():
            raise ValueError("Planning failed")
        self.save_plan(task, result.output)
        return result.output

    def save_plan(self, task, plan):
        if not plan.strip():
            raise ValueError("Empty plan")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM tasks WHERE id=?", (task,)).fetchone()
            if row and row["state"] == "running":
                raise ValueError("Task is running")
            db.execute("""INSERT INTO tasks(id,state,plan) VALUES(?, 'awaiting_approval', ?)
                ON CONFLICT(id) DO UPDATE SET state='awaiting_approval',
                plan=excluded.plan, approved=NULL, evidence='[]', review=NULL, review_revision=NULL""", (task, plan))
            self.emit(db, task, "approval_required")

    def approve(self, task, revision):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            if not row or row["state"] != "awaiting_approval" or digest(row["plan"]) != revision:
                raise ValueError("Approval requires current plan revision")
            db.execute("UPDATE tasks SET state='approved', approved=? WHERE id=?", (revision, task))

    def validate(self):
        commands = self.config["workflow"]["validation_commands"]
        if not commands or any(not isinstance(c,list) or not c or not all(isinstance(x,str) for x in c) for c in commands):
            raise ValueError("Validation requires nonempty argument arrays")
        for command in commands:
            try:
                result = subprocess.run(command, cwd=self.workspace, timeout=300, check=False)
            except (OSError, subprocess.TimeoutExpired):
                return False
            if result.returncode:
                return False
        return True

    def run(self, task):
        # Claim once. An interrupted run stays running and requires explicit recovery.
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            if not row or row["state"] != "approved" or row["approved"] != digest(row["plan"]):
                raise ValueError("Current plan must be approved")
            if db.execute("SELECT 1 FROM tasks WHERE state='running'").fetchone():
                raise ValueError("Workspace already has a running task")
            db.execute("UPDATE tasks SET state='running' WHERE id=?", (task,))
        evidence = []
        state = "blocked"
        review_text = None
        revision = None
        try:
            retries = self.config["workflow"].get("local_attempts", 2)
            if type(retries) is not int or not 1 <= retries <= 5:
                raise ValueError("local_attempts must be 1–5")
            roles = ["implementer"] * retries
            if "fallback" in self.config["agents"]:
                roles.append("fallback")
            for role in roles:
                result = self.agent(role, "Implement approved plan. Inspect existing changes and run tests. Do not commit or publish.\n"+row["plan"], True)
                passed = result.status == "completed" and self.validator()
                evidence.append({"role":role, "skill_version":version(ROLES[role]), "status":result.status, "validation":passed, "duration_seconds":result.duration_seconds, "model":self.config["agents"][role]["model"], "reasoning_effort":self.config["agents"][role].get("reasoning_effort")})
                if passed:
                    before = self.snapshot()
                    review = self.agent("reviewer", "Review actual changes against approved plan. Do not edit. Return findings and acceptance evidence for human review.\n"+row["plan"])
                    evidence.append({"role":"reviewer","skill_version":version(ROLES["reviewer"]),"status":review.status,"duration_seconds":review.duration_seconds, "model":self.config["agents"]["reviewer"]["model"], "reasoning_effort":self.config["agents"]["reviewer"].get("reasoning_effort")})
                    # Never infer approval from a model exit code.
                    state = "awaiting_review" if review.status == "completed" and review.output.strip() else "blocked"
                    if state == "awaiting_review":
                        revision = self.snapshot()
                        if revision != before:
                            state = "blocked"
                            revision = None
                        else:
                            review_text = review.output
                            print(review_text)
                    break
            return state
        finally:
            with self.connection() as db:
                db.execute("UPDATE tasks SET state=?, evidence=?, review=?, review_revision=? WHERE id=?", (state,json.dumps(evidence),review_text,revision,task))
                self.emit(db, task, "review_required" if state == "awaiting_review" else "task_blocked")
