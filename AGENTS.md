# DevLoop agent instructions
Read docs/mvp-backlog.md and relevant docs/decisions before implementation. Keep workflows harness-independent. Use Python 3.11+ standard library where practical. Run make validate; never weaken tests or bypass permissions. Report unverified behavior. No automatic push, merge, external demo publication or credential capture. See skills/devloop-demo for privacy.

After editing canonical skills in skills/ (including through local live links), run make sync-skills to refresh src/devloop/skill_assets/, then make validate. Local development links are installed explicitly with scripts/sync_skills.py --link-local <local-skills-directory>; never overwrite an existing local skill or unrelated link.
