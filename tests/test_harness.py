import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from devloop.harnesses.base import AgentRequest
from devloop.harnesses.codex import CodexAdapter
from devloop.harnesses.registry import get_adapter

class HarnessTests(unittest.TestCase):
    def request(self, provider="ollama", write=False):
        return AgentRequest(provider, "test-model", "test prompt", Path.cwd(), 2, write)

    def test_local_read_only(self):
        args = CodexAdapter().argv(self.request())
        self.assertIn("--oss", args)
        self.assertIn("read-only", args)
        self.assertEqual(args[-1], "-")

    def test_cloud_write(self):
        args = CodexAdapter().argv(self.request("openai", True))
        self.assertNotIn("--oss", args)
        self.assertIn("workspace-write", args)

    def test_unsupported_provider(self):
        with self.assertRaises(ValueError):
            CodexAdapter().argv(self.request("unknown"))

    def test_unknown_harness(self):
        with self.assertRaises(ValueError):
            get_adapter("unknown")

    @patch("devloop.harnesses.codex.subprocess.run")
    def test_result(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, "", "failed")
        result = CodexAdapter().execute(self.request())
        self.assertEqual(result.status, "failed")
        self.assertEqual(run.call_args.kwargs["input"], "test prompt")
        self.assertEqual(run.call_args.kwargs["timeout"], 2)

    @patch("devloop.harnesses.codex.subprocess.run")
    def test_timeout(self, run):
        run.side_effect = subprocess.TimeoutExpired([], 2)
        self.assertEqual(CodexAdapter().execute(self.request()).status, "timeout")

    def test_reasoning_effort_is_forwarded(self):
        request = AgentRequest("openai", "gpt-6.2-sol", "plan", Path.cwd(), reasoning_effort="low")
        args = CodexAdapter().argv(request)
        self.assertEqual(args[args.index("--model")+1], "gpt-6.2-sol")
        self.assertIn('model_reasoning_effort="low"', args)
        self.assertEqual(args[-1], "-")

    @patch("devloop.harnesses.codex.subprocess.run")
    def test_invalid_reasoning_never_executes(self, run):
        with self.assertRaises(ValueError):
            request = AgentRequest("openai", "test", "test", Path.cwd(), reasoning_effort="typo")
            CodexAdapter().execute(request)
        run.assert_not_called()
