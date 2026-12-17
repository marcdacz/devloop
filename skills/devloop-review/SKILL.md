---
name: devloop-review
description: Independently review actual changes against an approved spike, implementation acceptance criteria and demonstration evidence.
---

# Review the implemented outcome
Read project instructions and the task's approved spike/design and acceptance criteria from the designated task store. Independently inspect the actual diff and behavior. Report actionable findings with severity and file references, criterion evidence and unresolved risks. Pair each open finding with a recommendation without waiting to be asked: fix now with the smallest meaningful check, defer to a named follow-up with rationale, or propose accepting the residual risk explicitly. Distinguish design-review readiness from engineering sign-off. At handoff, say whether the owner has anything left to verify. Give a direct story link and a short interaction only for behavior they can meaningfully judge; keep timing-sensitive regressions in automated checks, and do not ask for another visual review when the approved layout is unchanged. Do not edit source or infer acceptance from a successful process exit.

Review after the implementer completes applicable checks. Read the bounded diff, approved criteria and evidence rather than reconstructing unrelated chat history. Check the diff against the amendment list as well as the plan text: where they disagree the later owner decision wins, so a change that matches the plan while contradicting an amendment is a finding, not compliance. After fixes, review the affected diff and invalidated evidence; broaden only when new changes or risks justify it. Check related constraints together, including native window minimums versus responsive breakpoints, browser versus native behavior and development versus packaged assets when relevant.

Check reuse of approved components and contracts, complete criteria and applicable Definition of Done evidence. Verify the recorded recording disposition: required needs an inspected backend/frontend video; waived needs explicit task-specific owner evidence and agreed alternative verification; deferred required recording remains incomplete. Never initiate recording preparation during review without explicit task authorisation. Missing required evidence or an unverified criterion keeps implementation incomplete. Verify that task status, its mini-feature diagram and evidence agree with the observed revision. Keep confidential plans and future scope out of public findings and PR descriptions. Review approval does not authorise a push, merge or external publication. If the owner separately authorises merging with named gaps open, keep acceptance and merge status distinct. Verify the staged diff matches the reviewed snapshot and the merged tree matches the reviewed implementation; if push is separately authorised, verify the remote ref. Record the exception, revision and remaining checks without marking the task done.

## Run the reviewer in a fresh, read-only context
- Launch the project's configured reviewer command as a separate process. Never label the implementing worker, or the chat that coordinated the work, as the independent reviewer.
- Non-interactive CLI reviewers default to asking for approval and abort when they cannot get it. Pass the read-only sandbox and switch approval prompts off explicitly for that invocation; do not weaken or bypass the sandbox instead.
- Send the repository path, the bounded diff identity, the task/plan paths and the evidence directory, then ask for a bounded deliverable: findings with severity and file references, per-criterion disposition, remaining gates. "Review this" alone returns prose instead of dispositions.
- If implementation is changing concurrently, freeze the bounded diff with `git diff --binary -- <paths>`, verify its resolved absolute path and hash before launch, and pass that exact artifact to the reviewer. Do not assume the shell's temporary directory matches the configured scratch directory. Tie evidence to the reviewed snapshot and label later changes as requiring follow-up.
- Write the report to a file and discard the process stdout. A full review transcript runs to tens of thousands of characters and buries the findings; read the saved report and carry only the findings forward.
- The banner's model and effort are self-reported. Record them as reported unless the runtime independently exposes them; configuration stating a model is not attestation that it ran.
- Follow up on a fixed diff with a second bounded pass over the changed hunks and the invalidated evidence only. Do not re-run the whole review, and never let the reviewer edit files, launch the product, prepare recordings, commit or publish.

## When you disagree with a finding
A reviewer can be conservative about a benign case, and it can also be right about something you believe is fine. Resolve it with the product, not with seniority.

- Reproduce the exact scenario before accepting or dismissing it — the two spellings, the two clocks, the long name the finding turns on — and keep the output as evidence.
- If the result is benign, record why with that evidence and leave the original finding in place. A silent reversal makes the record look as though the reviewer never raised it.
- Ask the same reviewer for a bounded closure pass on that single question. Its withdrawal is worth more than a coordinator's judgement, and closing a task is a separate act from review approval.
- If it is real, fix it and re-run the focused pass. Never negotiate severity downwards to finish.

## Check that the evidence could fail
A passing suite is not a verdict. For each criterion, ask what would change if the protection under test were removed:

- A fixture that already violates an earlier constraint proves nothing about the later one — an insert that fails on missing foreign keys never exercises the extension allowlist, and a uniqueness case that also collides on a different unique key passes with the index it claims to test deleted. Require valid prerequisites and one isolated constraint per case.
- Inject failures and fakes through the real entry point. A rollback test that opens its own transaction bypasses the production boundary; a picker-helper test stays green if the command skips the helper. Exercise the actual command path with an injected picker and assert side effects and follow-up behavior, not just helper return values.
- What the writer admits, the reader must be able to serve. When one layer decides what enters the store and another decides what can be read back, check the two rules against each other: a scan that indexes hard links while the read path requires link count 1, or a format the decoder refuses, produces entries that can never open. Treat the mismatch as a design question for the owner — index-and-fail versus skip-and-count — not as a footnote under a passing criterion.
- Contracts break at edges the tests never reach: an opaque cursor or token accepted at one length and rejected at another turns a green suite into a failed criterion. Exercise the boundary values the encoder can actually produce.
- A fix is confirmed at the interleaving that produced the defect, not on the coarse path. "Revalidates on page refill" does not cover entries already buffered; "checks the stop flag" does not cover the window before the lock. Say which window the fix actually closes and which remains open.
- Directory walks that persist rows, background jobs and cancellation have their own recurring defects; use [concurrent-scan-review.md](references/concurrent-scan-review.md) as the checklist.
- Verdicts are per criterion against the observed revision, stated as pass/open/fail with the file that establishes it. Never convert "tests pass" into "criteria pass".
- When the recording is waived in favour of owner testing, review that substitute surface too: it must be documented, must assert its own exit codes rather than print them, and must cover the hard paths (continuation, refusal, recovery) instead of only the happy one.

## Assigned model and effort
Follow the current task/project's approved model-routing policy. State the work category and verify actual model/effort when observable before substantive work; do not claim that instructions switched the current chat. Use explicit settings on an authorised new chat or the configured launcher. Honour task-specific owner overrides. Record why escalation is needed and obtain any required approval; do not silently upgrade or spawn a supervising agent. This skill does not prescribe models globally.

For the approved Pixierge trial, independent review defaults to Sol low/Light. Elevate review effort only on an explicit owner instruction. Report uncertainty or recommend elevation when needed; neither complexity nor a recommendation authorises an automatic increase. Other projects retain their own approved model policy.
