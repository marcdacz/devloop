# .demoignore v0.1
Place .demoignore at the project root. The example at the DevLoop repository root is a starter policy, not a substitute for project-specific review.

## Syntax
Blank lines and lines beginning with # are ignored. Before any section, lines are repository-relative gitignore-style exclusion patterns (no negation or re-inclusion). [browser] lines are CSS selectors; [api] lines are case-insensitive header names or restricted JSON paths beginning with $. (dot-separated property names, optional array wildcard [*]); [terminal] lines are case-sensitive whole-line glob patterns. Unknown sections, invalid patterns, or unsupported syntax must block capture. No inline comments.

## Enforcement
Combine mandatory built-in rules with project rules. Exclude matching files from diff selection and evidence inputs; resolve paths and reject traversal or symlink escapes. Mask browser elements before recording any frame, including dynamic content; if masking cannot be guaranteed, do not record. Sanitize HTTP headers, URL/query parameters and structured bodies before persistence; block unsupported or opaque sensitive bodies. Replace matching terminal lines before saving; never write unsanitized PTY recordings to shareable storage. Do not use actual sensitive fixtures. Scan rendered artifacts and block publication if redaction is uncertain. A denylist cannot guarantee absence of secrets; require synthetic fixtures and review before external sharing. Record policy hash and pass/block status only.

## Minimum tests
File glob exclusion, invalid rules, case-insensitive headers, nested/array JSON fields, terminal redaction, dynamic browser content, and failure-closed behavior. Test with synthetic sentinel secrets and verify absence from saved assets and final video. The mandatory defaults, rule parsing, path confinement and redaction are implemented in `src/devloop/demo_privacy.py` and `src/devloop/demo_browser.py`, and covered by the privacy, capture and browser tests (`tests/test_demo_privacy.py`, `tests/test_demo_capture.py`, `tests/test_demo_browser.py`).
