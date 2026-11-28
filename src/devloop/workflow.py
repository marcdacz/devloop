"""Sequential, explicitly approved development workflow."""
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path
from contextlib import contextmanager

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

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.db)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def status(self, task):
        with self.connection() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            return dict(row)

    def agent(self, role, prompt, write=False):
        a = self.config["agents"][role]
        h = self.config["harnesses"][a["harness"]]
        return self.adapter_factory(h["type"], h.get("command")).execute(
            AgentRequest(a["provider"], a["model"], prompt, self.workspace,
                         a.get("timeout_seconds", 900), write))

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
                plan=excluded.plan, approved=NULL, evidence='[]'""", (task, plan))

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
                evidence.append({"role":role, "status":result.status, "validation":passed, "duration_seconds":result.duration_seconds})
                if passed:
                    review = self.agent("reviewer", "Review actual changes against approved plan. Do not edit. Return findings and acceptance evidence for human review.\n"+row["plan"])
                    evidence.append({"role":"reviewer","status":review.status,"duration_seconds":review.duration_seconds})
                    # Never infer approval from a model exit code.
                    state = "awaiting_review" if review.status == "completed" and review.output.strip() else "blocked"
                    if state == "awaiting_review":
                        print(review.output)
                    break
            return state
        finally:
            with self.connection() as db:
                db.execute("UPDATE tasks SET state=?, evidence=? WHERE id=?", (state,json.dumps(evidence),task))
