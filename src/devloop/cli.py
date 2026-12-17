import argparse
from pathlib import Path
import tomllib
import json
from .skills import install, version, NAMES
from .workflow import Workflow, digest

from .harnesses.base import AgentRequest
from .harnesses.registry import get_adapter

def main(argv=None):
    parser = argparse.ArgumentParser(prog="devloop")
    parser.add_argument("--config", type=Path, default=Path("devloop.toml"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    skills = sub.add_parser("skills")
    skills.add_argument("action", choices=["list", "install"])
    skills.add_argument("--harness", choices=["codex", "claude"], default="codex")
    run = sub.add_parser("exec")
    run.add_argument("--agent", default="implementer")
    run.add_argument("--prompt", required=True)
    run.add_argument("--write", action="store_true")
    run.add_argument("--dry-run", action="store_true", help="Show the resolved request and argv without calling a model")
    plan = sub.add_parser("plan")
    plan.add_argument("task")
    plan.add_argument("--request", required=True)
    approve = sub.add_parser("approve")
    approve.add_argument("task")
    approve.add_argument("--revision", required=True)
    review = sub.add_parser("review-approve")
    review.add_argument("task")
    review.add_argument("--revision", required=True)
    sub.add_parser("events")
    for name in ("run", "status"):
        command = sub.add_parser(name)
        command.add_argument("task")
    args = parser.parse_args(argv)
    try:
        if args.command == "skills":
            if args.action == "list":
                print(json.dumps({name: version(name) for name in NAMES}, indent=2))
            else:
                print("\n".join(install(Path.cwd(), args.harness)))
            return 0
        with args.config.open("rb") as f:
            config = tomllib.load(f)
        harnesses = config["harnesses"]
        agents = config["agents"]
        if not harnesses or not agents:
            raise ValueError("At least one harness and agent required")
        if args.command in {"plan", "approve", "run", "status", "review-approve", "events"}:
            workflow = Workflow(Path.cwd(), config)
            if args.command == "events":
                print(json.dumps(workflow.events(), indent=2))
            elif args.command == "review-approve":
                workflow.review_approve(args.task, args.revision)
                print("Review approved; demo and PR gates are separate")
            elif args.command == "plan":
                plan = workflow.plan(args.task, args.request)
                print(plan)
                print("Revision:", digest(plan))
            elif args.command == "approve":
                workflow.approve(args.task, args.revision)
                print("Approved")
            elif args.command == "run":
                state = workflow.run(args.task)
                print(state)
                return 0 if state == "awaiting_review" else 1
            else:
                state = workflow.status(args.task)
                state["revision"] = digest(state["plan"])
                print(json.dumps(state, indent=2))
            return 0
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
                AgentRequest(agent["provider"], agent["model"], "", Path.cwd(),
                             reasoning_effort=agent.get("reasoning_effort"))
            return 0 if healthy else 1
        agent = agents[args.agent]
        h = harnesses[agent["harness"]]
        request = AgentRequest(agent["provider"], agent["model"], args.prompt,
                               Path.cwd(), agent.get("timeout_seconds", 900), args.write,
                               agent.get("reasoning_effort"))
        adapter = get_adapter(h["type"], h.get("command"))
        if args.dry_run:
            if not hasattr(adapter, "argv"):
                raise ValueError("This harness does not support dry-run argv inspection")
            print(json.dumps({"agent": args.agent, "provider": request.provider,
                              "model": request.model, "reasoning_effort": request.reasoning_effort,
                              "write": request.write, "argv": adapter.argv(request)}, indent=2))
            return 0
        print(f"agent={args.agent}; requested_model={request.model}; reasoning_effort={request.reasoning_effort or 'harness default'}")
        result = adapter.execute(request)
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
