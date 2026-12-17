from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

@dataclass(frozen=True)
class AgentRequest:
    provider: str
    model: str
    prompt: str
    workspace: Path
    timeout_seconds: int = 900
    write: bool = False
    reasoning_effort: str | None = None

    def __post_init__(self):
        if self.reasoning_effort is not None and (
            not isinstance(self.reasoning_effort, str) or
            self.reasoning_effort not in {"low", "medium", "high", "xhigh", "max", "ultra"}
        ):
            raise ValueError("Invalid reasoning_effort; use low, medium, high, xhigh, max or ultra")

@dataclass(frozen=True)
class AgentResult:
    status: str
    exit_code: int | None
    duration_seconds: float
    output: str
    error: str

class HarnessAdapter(Protocol):
    def doctor(self) -> bool: ...
    def execute(self, request: AgentRequest) -> AgentResult: ...
