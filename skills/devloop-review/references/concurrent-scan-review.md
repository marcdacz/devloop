# Reviewing a filesystem scan that persists rows

Use this checklist when the change walks a directory tree, writes catalogue rows in batches, and reports progress from a background job. These defects survive green suites because they need a specific interleaving or a retained handle, not a different input.

## Run state and concurrency

- Is the stop or cancel flag read under the same lock that commits? A check before acquiring the lock lets a superseded run commit a batch and bump the revision after a newer run has started.
- Does the committing transaction assert ownership, e.g. `UPDATE ... WHERE id = ? AND state = 'running'` affecting exactly one row? If a zero-row update is ignored, a cancelled run still writes.
- Can finalisation overwrite a newer run's state? Decide "latest" by monotonic id, never by wall clock: a clock change inverts the order, and a crash sweep can mark a source interrupted because an old `running` row survived.
- Does cancel ever answer "cancelling" for a job that already reached a terminal state? That answer is a promise the caller will act on.
- Are totals on cancellation derived from committed work only? A cancel racing into finalisation can flip success to cancelled while keeping counts for rows that were never written.

## Renderer event ordering and recovery

- At the bridge and session boundary, deliver terminal before start/cancel replies, during reconciliation, and after the cancel handler returns. Scope pending cancellation to the job; matching terminal delivery must make Cancel available for a successor, including on another root. On `notRunning` without a terminal event, reconcile only the matching persisted run ID and recheck ownership and terminal delivery before publishing. Keep pending when the matching run is nonterminal.
- Track job ownership and navigation intent independently. Claim navigation before the first await, carry the ticket through the data reads, and gate success, errors, saved selection and cleanup on its ownership. Start the old data read before the new click, hold the new status request, then resolve or reject the old read; a test that delays only the old status request misses this window. Assert that stale results cannot update the view or saved selection, and that later registration can still open after the switch completes.
- Reopen from persisted cancelled, partial, failed and interrupted states. Distinguish an event-delivery or finalization error from a persisted terminal failure, and make Retry repeat the failed operation (including the specific folder page), not restart an unrelated picker or scan.
- Separate a conclusive missing folder from a restore stopped by a read budget, repeated cursor or cancellation. Fall back safely in both cases, but clear a saved selection only on conclusive absence; otherwise a bound or transient failure becomes permanent preference loss.

## Retained handles and identity

- Is every retained directory handle revalidated against the registered root, not just the root itself? A child moved outside the root on the same volume keeps working through its descriptor, and the stored relative path is then a fiction.
- Revalidate at both boundaries: before consuming a buffered page and before the commit that writes it. Checking only on page refill leaves already-buffered entries writable after relocation.
- Map replacement (symlink, wrong device, relocated directory) to the approved "source unavailable" outcome, not a generic IO error, or the UI offers the wrong recovery step.
- When a confirmed replacement adopts a new root identity, retire the old run in the same locked transaction. Verify both commit and finalisation refuse a retired run; a walker that already checked its origin can otherwise write after adoption.
- Test confirmation against identity transitions, not just token replay against the now-registered directory. Observe candidate A, then candidate B or the original directory, then restore A and submit its old token. Require a fresh confirmation and unchanged rows, because an identity match alone cannot prove the earlier confirmation is still current.
- Distinguish case-folded key equality from filesystem identity. Exercise distinct case-variant siblings on a real case-sensitive filesystem and valid aliases separately; a default-volume test that takes only the alias branch does not establish sibling coverage.
- When a failure can only be produced artificially (directory hard links, exotic mounts), say so and use a white-box test. Claiming end-to-end coverage for an unreachable branch is worse than naming the limit.

## Bounds and accounting

- Count descriptors per ancestry level, not per sibling. Draining a page and opening every child retains one handle per child at depth one, which exhausts the process far below any depth guard and turns readable folders into "unreadable".
- Keep the visited-identity set bounded by ancestry, or measure it in a watermark. An unbounded global set is a leak even while the depth guard holds.
- Every bound needs an asserted watermark (max open directories, max buffered entries, max page size). Without it the bound is a comment that the next refactor silently breaks.
- Persist trailing accounting: files skipped after the last batch, or a source containing only skipped files, otherwise a successful run reports zero seen.
- Keep `partial` reasons separate (unreadable, path-limited, cycle). One aggregate bucket hides the cause the owner needs to act on.

## Bounds that are the wrong unit

- Prefer the limit the operating system actually enforces (path length, name length) over an invented level count. A depth cap cuts off trees the filesystem accepts while a long-name tree hits the byte limit first.
- Check whether the arithmetic is bytes or characters, and assert the exact boundary value the code produces rather than a pair that jumps past it.

## Test sensitivity

- A helper-level test that bypasses page assembly does not prove the walker continues past a bad entry. For picker or confirmation ordering, inject a fake picker into the same command body the host registers; assert both the returned error and the side effects (picker call count, candidate preservation or invalidation). A helper-only test can stay green even if the registered command omits the guard or invokes it too late.
- A fixture with no indexable file cannot catch broken skip accounting.
- A race test that pauses before the contested step does not exercise the lock ordering the fix rests on; the test must start the competing job between the stop check and the commit.
- A test whose setup already reaches a terminal state can pass with the guard's bookkeeping deleted.
- Baseline mock calls after bootstrap, then gate the next call and assert its arguments before releasing either operation; a predicate over the entire call history can be satisfied by startup and give false evidence that the race ran. Verify ownership cleanup with a follow-up that does not claim a fresh ticket, because another explicit switch can mask leaked ownership.
