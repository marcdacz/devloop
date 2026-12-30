# DevLoop

DevLoop provides reusable, harness-independent development skills and small utilities for planning, implementation, validation, review and privacy-safe demos. Your agent harness runs the work; your project controls its tasks, approvals and evidence. See the [skills-only architecture](docs/decisions/0002-skills-only-architecture.md).

```mermaid
flowchart TD
    A["Understand<br/>Onboard · Ticket · Plan · Design<br/>Clarify the work"] --> B["Build<br/>Implement<br/>Make the approved change"]
    B --> C["Prove<br/>Validate · Review · Demo<br/>Check and show the result"]
    C --> D["Learn<br/>Retro<br/>Improve the workflow"]
    classDef understand fill:#eeeeee,stroke:#bdbdbd,color:#333333
    classDef build fill:#e3f2e5,stroke:#a8c8ac,color:#293f2e
    classDef prove fill:#e4f1fa,stroke:#a9c5d8,color:#253b4b
    classDef learn fill:#ffffff,stroke:#c2c2c2,color:#333333
    class A understand
    class B build
    class C prove
    class D learn
```

Skills are instructions, not an enforced lifecycle. Use the steps that fit your project and its approval rules. Planning scales from a lightweight preflight to an implementation plan or a full spike; see [devloop-plan](skills/devloop-plan/SKILL.md).

## Quick start

Requirements: Python 3.11+ and Git. Clone DevLoop, then run the installer from your project workspace:

```sh
git clone https://github.com/marcdacz/devloop.git
cd /path/to/your-project
python3 /path/to/devloop/scripts/install_skills.py --harness codex
```

Replace the paths with your own. Use `--harness claude` or `--harness opencode` for those harnesses. Start with [devloop-onboard](skills/devloop-onboard/SKILL.md) to review your project's instructions and verification, then approve any proposed changes before applying them.

## Install

The installer copies complete skills from `skills/` into the current workspace: `.agents/skills` for Codex, `.claude/skills` for Claude, or `.opencode/skills` for OpenCode. Pass `--target /path/to/skills` for another destination. Hermes requires an explicit `--target`. Existing differing files, custom data and unrelated links are preserved; conflicts stop installation before writing. Add `--link` for explicit development symlinks instead of portable copies.

To copy and later restore **skills only**, use explicit paths:

```sh
python3 /path/to/devloop/scripts/install_skills.py --target /path/to/skills-copy
python3 /path/to/devloop/scripts/install_skills.py --source /path/to/skills-copy --target /path/to/skills-directory
python3 /path/to/devloop/scripts/install_skills.py --source /path/to/skills-copy --verify /path/to/skills-directory
```

This does not back up settings, models, roles, workflow instructions or other workspace data. Existing project state and configuration are not deleted automatically. Review and privately back up the complete `.devloop/` directory before any manual cleanup.

Installing the package with `pip install -e .` also provides `devloop skills list` and `devloop skills install`. Run `make validate` from the checkout to validate changes.

## Documentation

### Skills and workflow

- [Onboard a project](skills/devloop-onboard/SKILL.md) and [plan work](skills/devloop-plan/SKILL.md)
- [Ticket](skills/devloop-ticket/SKILL.md), [design](skills/devloop-design/SKILL.md), [implement](skills/devloop-implement/SKILL.md), [validate](skills/devloop-validate/SKILL.md), [review](skills/devloop-review/SKILL.md), [demo](skills/devloop-demo/SKILL.md) and [retro](skills/devloop-retro/SKILL.md)
- [Distribute the global workflow](workflow/README.md)
- [OpenCode integration and skill restore](harnesses/opencode/README.md)
- [Synthetic benchmarks](evals/README.md): 13 cases across 9 skills, including a planning profile

### Demos and development

- [Demo rendering contract and requirements](skills/devloop-demo/references/demo-contract.md)
- [Demo privacy and attestations](docs/demo-privacy-attestation.md)
- [Demo Storybook gallery](storybook/README.md)
- [Ticket resolver configuration](skills/devloop-ticket/references/project-config.md)
- [Architecture decision](docs/decisions/0002-skills-only-architecture.md)

## License

DevLoop is licensed under [Apache License 2.0](LICENSE).
