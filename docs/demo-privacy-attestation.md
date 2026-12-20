# Local demo evidence privacy review

Capture sanitization records `applied_not_verified`; it is not a privacy approval. Before rendering, a reviewer must inspect each sanitized capture and all referenced browser frames against the applicable policy. After that review, save a sibling `<capture-name>.review.json` with the exact fields below. Do not include secrets, raw output or credentials in this file. The reviewer name identifies the person or process that actually performed the review; do not create an approval for an unreviewed capture.

```json
{"decision":"approved","reviewer":"reviewer identity","capture_sha256":"SHA-256 of capture JSON bytes","source_revision":"capture source_revision","policy_revision":"capture policy_revision"}
```

The gate rejects missing, malformed, denied or stale attestations, including a changed source, capture or policy. Browser frame digests are bound by the capture and checked against the actual frame bytes. Any change requires review again. This local assertion records a review; it cannot prove the reviewer inspected the evidence or establish that every possible secret was found.
