import shutil
import subprocess
import time

from .base import AgentRequest, AgentResult

class CodexAdapter:
    def __init__(self, command: str = "codex"):
        self.command = command

    def doctor(self) -> bool:
        return shutil.which(self.command) is not None

    def argv(self, request: AgentRequest) -> list[str]:
        if request.provider not in {"openai", "ollama", "lmstudio"}:
            raise ValueError("Unsupported Codex provider")
        if not request.model or request.timeout_seconds <= 0:
            raise ValueError("Model and positive timeout required")
        args = [self.command, "-a", "never", "exec", "--sandbox",
                "workspace-write" if request.write else "read-only",
                "--model", request.model]
        if request.provider == "openai":
            args.extend(["-c", 'model_provider="openai"'])
        if request.reasoning_effort is not None:
            args.extend(["-c", f'model_reasoning_effort="{request.reasoning_effort}"'])
        if request.provider != "openai":
            args.extend(["--oss", "--local-provider", request.provider])
        args.append("-")
        return args

    def execute(self, request: AgentRequest) -> AgentResult:
        args = self.argv(request)
        start = time.monotonic()
        try:
            result = subprocess.run(args, input=request.prompt, text=True,
                                    capture_output=True, cwd=request.workspace,
                                    timeout=request.timeout_seconds, check=False)
            return AgentResult("completed" if result.returncode == 0 else "failed",
                               result.returncode, time.monotonic()-start,
                               result.stdout, result.stderr)
        except subprocess.TimeoutExpired:
            return AgentResult("timeout", None, time.monotonic()-start, "", "Agent timed out")
        except OSError as exc:
            return AgentResult("failed", None, time.monotonic()-start, "", str(exc))
