# Third-party code, model and asset intake

Use this checklist before introducing third-party code, model weights, runtime
libraries, datasets or bundled binary assets. The goal is a redistributable,
auditable artifact: licenses and provenance are requirements, not afterthoughts.

## Inventory and provenance

- Record every added component separately: name, version/tag/commit, upstream
  URL, artifact filename, size and SHA-256 hash. A package name alone is not
  provenance.
- Distinguish source code, model weights, runtime binaries and sample/test data.
  Their licenses can differ even when they come from the same project.
- Prefer official upstream releases and documented conversions. For converted
  or repackaged models, record the conversion path and each upstream model card
  or license; do not assume a community conversion inherits redistribution
  rights. If provenance cannot be established, do not ship it.
- Keep test/sample assets in an attribution manifest with source URL, author,
  license and any share-alike/attribution requirements. Do not commit private or
  personal media without explicit permission.

## License and redistribution check

For each component, capture the actual license text or model-card license and
record: commercial use allowed, redistribution/modification allowed, attribution
or NOTICE obligations, share-alike/copyleft implications, and any separate
acceptable-use or model-terms restrictions.

- Include required license texts and a third-party notices file in the
  repository and in release artifacts when redistribution requires them.
- Reject or replace components with unclear, non-commercial-only or
  incompatible redistribution terms unless the owner approves a separate
  license/exception.
- Verify license obligations for transitive runtime binaries and their bundled
  dependencies, not just the top-level crate or model repository.

## Runtime, privacy and network behavior

- State whether acquisition happens at build time, explicit install time or
  processing time. Processing must not silently download models or assets unless
  the approved product contract explicitly allows it.
- Disable vendor telemetry where possible and verify the runtime/library makes
  no network calls during analysis using the actual binary or configuration.
- Check the runtime's cache/telemetry/network defaults rather than assuming a
  library is offline because the model itself is local.
- Document whether builds require network access and how a pinned/vendored or
  offline build can be reproduced.

## Footprint, performance and platform evidence

- Measure installed artifact size, additional peak memory, cold/warm latency on
  the named hardware and representative inputs, and record model/runtime
  versions. Do not substitute synthetic estimates for measured results.
- Test the target platforms or clearly record unverified platforms. Check
  architecture-specific runtime binaries, CPU feature requirements and optional
  hardware acceleration claims.
- For model behavior, include both pure logic tests (geometry, scoring,
  decoding) and real-asset tests with legally usable samples; document
  calibration limitations and sample provenance.

## Review artifacts

Before shipping, verify:

- third-party notices/license files are present in the repository and release;
- hashes and versions match the actual bundled artifacts;
- no credentials, private data or unlicensed samples are included;
- offline/zero-network behavior and packaging size claims are backed by
  evidence;
- a licence or provenance blocker stops the integration rather than being
  hidden behind a fallback assumption.
