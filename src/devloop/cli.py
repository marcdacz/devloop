import argparse
from pathlib import Path
import tomllib

from .harnesses.base import AgentRequest
from .harnesses.registry import get_adapter

def main(argv=None):
    parser = argparse.ArgumentParser(prog="devloop")
    parser.add_argument("--config", type=Path, default=Path("devloop.toml"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    run = sub.add_parser("exec")
    run.add_argument("--agent", default="implementer")
    run.add_argument("--prompt", required=True)
    run.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        with args.config.open("rb") as f:
            config = tomllib.load(f)
        harnesses = config["harnesses"]
        agents = config["agents"]
        if not harnesses or not agents:
            raise ValueError("At least one harness and agent required")
        if args.command == "doctor":
            healthy = True
            for name, h in harnesses.items():
                available = get_adapter(h["type"], h.get("command")).doctor()
                print(f"{name}: {'available' if available else 'missing'}")
                healthy &= available
            for agent in agents.values():
                h = harnesses[agent["harness"]]
                if agent["provider"] not in {"openai", "ollama", "lmstudio"}:
                    raise ValueError("Unsupported provider")
                if not agent["model"] or agent.get("timeout_seconds", 900) <= 0:
                    raise ValueError("Invalid model or timeout")
            return 0 if healthy else 1
        agent = agents[args.agent]
        h = harnesses[agent["harness"]]
        request = AgentRequest(agent["provider"], agent["model"], args.prompt,
                               Path.cwd(), agent.get("timeout_seconds", 900), args.write)
        result = get_adapter(h["type"], h.get("command")).execute(request)
        print(f"{result.status} ({result.duration_seconds:.2f}s; exit={result.exit_code})")
        if result.output:
            print(result.output)
        if result.error:
            print(result.error)
        return 0 if result.status == "completed" else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"devloop: {exc}\n")

if __name__ == "__main__":
    raise SystemExit(main())
