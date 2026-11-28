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
