import tempfile
import unittest
from pathlib import Path
from devloop.workflow import Workflow, digest
from devloop.harnesses.base import AgentResult

class Fake:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.calls = []
    def execute(self, request):
        self.calls.append(request)
        return AgentResult(next(self.outcomes), 0, 0.1, "evidence", "")

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = {"harnesses":{"fake":{"type":"fake"}},
            "agents":{role:{"harness":"fake","provider":"test","model":role}
                      for role in ("planner","implementer","fallback","reviewer")},
            "workflow":{"local_attempts":2}}
    def workflow(self, outcomes, checks):
        self.fake = Fake(outcomes)
        checks = iter(checks)
        w = Workflow(Path(self.temp.name),self.config,lambda *a:self.fake,lambda:next(checks))
        w.snapshot = lambda: "test-revision"
        return w
    def approved(self,w):
        w.save_plan("1","plan")
        w.approve("1",digest("plan"))
    def test_approval_required(self):
        w=self.workflow([],[])
        w.save_plan("1","plan")
        with self.assertRaises(ValueError): w.run("1")
    def test_stale_approval(self):
        w=self.workflow([],[])
        self.approved(w)
        w.save_plan("1","changed")
        with self.assertRaises(ValueError): w.approve("1",digest("plan"))
        with self.assertRaises(ValueError): w.run("1")
    def test_success(self):
        w=self.workflow(["completed","completed"],[True])
        self.approved(w)
        self.assertEqual(w.run("1"),"awaiting_review")
        self.assertEqual([r.write for r in self.fake.calls],[True,False])
        self.assertEqual(w.status("1")["state"],"awaiting_review")
    def test_fallback(self):
        w=self.workflow(["completed","failed","completed","completed"],[False,True])
        self.approved(w)
        self.assertEqual(w.run("1"),"awaiting_review")
        self.assertEqual([r.model for r in self.fake.calls],["implementer","implementer","fallback","reviewer"])
    def test_blocked(self):
        w=self.workflow(["completed"]*3,[False]*3)
        self.approved(w)
        self.assertEqual(w.run("1"),"blocked")
    def test_persistence(self):
        w=self.workflow([],[])
        self.approved(w)
        other=self.workflow([],[])
        self.assertEqual(other.status("1")["state"],"approved")
    def test_review_failure(self):
        w=self.workflow(["completed","failed"],[True])
        self.approved(w)
        self.assertEqual(w.run("1"),"blocked")

    def test_review_approval(self):
        w=self.workflow(["completed","completed"],[True])
        self.approved(w)
        self.assertEqual(w.run("1"),"awaiting_review")
        self.assertEqual(w.status("1")["review"],"evidence")
        w.review_approve("1","test-revision")
        self.assertEqual(w.status("1")["state"],"review_approved")

    def test_changed_workspace_blocks_approval(self):
        w=self.workflow(["completed","completed"],[True])
        self.approved(w)
        w.run("1")
        w.snapshot=lambda:"changed"
        with self.assertRaises(ValueError):
            w.review_approve("1","test-revision")

    def test_outbox_persistence(self):
        w=self.workflow(["completed","completed"],[True])
        self.approved(w)
        w.run("1")
        other=self.workflow([],[])
        self.assertEqual([e["event"] for e in other.events()],
                         ["approval_required","review_required"])

    def test_reasoning_survives_workflow_and_is_recorded(self):
        import json
        self.config["agents"]["implementer"]["reasoning_effort"] = "low"
        self.config["agents"]["reviewer"]["reasoning_effort"] = "medium"
        w = self.workflow(["completed", "completed"], [True])
        self.approved(w)
        self.assertEqual(w.run("1"), "awaiting_review")
        self.assertEqual([r.reasoning_effort for r in self.fake.calls], ["low", "medium"])
        evidence = json.loads(w.status("1")["evidence"])
        self.assertEqual([(e["model"], e["reasoning_effort"]) for e in evidence],
                         [("implementer", "low"), ("reviewer", "medium")])
