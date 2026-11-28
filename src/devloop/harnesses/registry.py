from .base import HarnessAdapter
from .codex import CodexAdapter

def get_adapter(kind: str, command: str | None = None) -> HarnessAdapter:
    if kind == "codex":
        return CodexAdapter(command or "codex")
    raise ValueError(f"Unsupported harness: {kind}")
