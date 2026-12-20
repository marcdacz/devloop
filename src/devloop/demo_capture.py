"""Capture real, synthetic-only demo evidence without saving raw output."""
import http.client
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from .demo_privacy import DemoPolicy

LIMIT = 1024 * 1024

class CaptureError(ValueError):
    pass

class Capture:
    def __init__(self, root, *, synthetic=False, track_revision=False):
        if synthetic is not True:
            raise CaptureError("Synthetic fixture confirmation required")
        self.policy = DemoPolicy.load(root)
        self.root = self.policy.root
        self.source_revision = None
        if track_revision:
            self.source_revision = self._snapshot()

    def _snapshot(self):
        from .git_snapshot import snapshot
        try:
            return snapshot(self.root)
        except (OSError, ValueError, subprocess.SubprocessError):
            raise CaptureError("Cannot fingerprint source workspace") from None

    def record(self, kind, **data):
        if self.source_revision is not None and self._snapshot() != self.source_revision:
            raise CaptureError("Source changed during capture")
        provenance = ({"source_revision": self.source_revision}
                      if self.source_revision is not None else {})
        return {"type": kind, "policy_revision": self.policy.revision,
                "redaction": "applied_not_verified", **provenance, **data}

    def decode(self, data):
        if len(data) > LIMIT:
            raise CaptureError("Capture exceeds size limit")
        try:
            return data.decode("utf-8", errors="strict")
        except UnicodeError:
            raise CaptureError("Unsupported binary evidence") from None

    def command(self, argv):
        if not isinstance(argv, (list, tuple)) or not argv or not all(
                isinstance(x, str) and x and "\x00" not in x for x in argv):
            raise CaptureError("Command must be an argument array")
        # No inherited API credentials; callers must use trusted fixture commands.
        env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL") if k in os.environ}
        env.update({"TERM": "dumb", "NO_COLOR": "1"})
        try:
            result = subprocess.run(argv, cwd=self.root, env=env,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise CaptureError("Command could not complete") from None
        # Arguments can carry secrets, so never persist them.
        return self.record("terminal", exit_code=result.returncode,
            passed=result.returncode == 0,
            output=self.policy.terminal(self.decode(result.stdout)))

    def git(self, *args):
        try:
            return subprocess.check_output(["git", "--literal-pathspecs", *args],
                cwd=self.root, stderr=subprocess.DEVNULL, timeout=30)
        except (OSError, subprocess.SubprocessError):
            raise CaptureError("Git capture failed") from None

    def diff(self):
        # HEAD vs working tree, including staged changes. Untracked files are not
        # captured; report their count so this cannot imply complete coverage.
        if self.git("rev-parse", "--show-prefix").strip():
            raise CaptureError("Capture must run at repository root")
        raw = self.git("diff", "--name-only", "-z", "--no-renames", "HEAD", "--")
        paths = self.decode(raw).split("\0")
        patches = []
        excluded = 0
        for path in filter(None, paths):
            if self.policy.excluded(path):
                excluded += 1
                continue
            # Reject symlinks, submodules and binary changes even if deleted.
            modes = self.git("ls-tree", "HEAD", "--", path)
            staged = self.git("ls-files", "--stage", "--", path)
            if any(line.startswith((b"120000 ", b"160000 ")) for line in
                   (modes + staged).splitlines()):
                raise CaptureError("Unsupported Git entry")
            data = self.git("diff", "--no-ext-diff", "--no-textconv",
                "--no-renames", "--no-color", "HEAD", "--", path)
            if b"Binary files " in data or b"GIT binary patch" in data:
                raise CaptureError("Unsupported binary diff")
            # Strip diff prefixes temporarily so terminal rules can match.
            lines = []
            for line in self.decode(data).split("\n"):
                prefix = line[:1] if line.startswith(("+", "-", " ")) else ""
                clean = self.policy.terminal(line[len(prefix):])
                lines.append(prefix + clean)
            patches.append("\n".join(lines))
        if sum(len(p.encode()) for p in patches) > LIMIT:
            raise CaptureError("Diff exceeds size limit")
        untracked = self.git("ls-files", "--others", "--exclude-standard", "-z")
        return self.record("diff", base="HEAD", patches=patches,
            excluded_count=excluded, untracked_count=untracked.count(b"\0"))

    def api(self, method, url, *, headers=None, body=None):
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
            raise CaptureError("Unsupported HTTP method")
        display_url = self.policy.url(url)
        parsed = urlsplit(url)
        # Resolve localhost to a numeric loopback; never use environment proxies.
        host = "127.0.0.1" if parsed.hostname == "localhost" else parsed.hostname
        if parsed.scheme != "http":
            raise CaptureError("Only local HTTP fixture capture is enabled")
        headers = dict(headers or {})
        safe_headers = self.policy.headers(headers)
        safe_body = self.policy.body(body) if body is not None else None
        payload = json.dumps(body, allow_nan=False).encode() if body is not None else None
        if payload is not None and len(payload) > LIMIT:
            raise CaptureError("Request exceeds size limit")
        if payload is not None and not any(k.lower() == "content-type" for k in headers):
            headers["Content-Type"] = "application/json"
            safe_headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection(host, parsed.port or 80, timeout=10)
        try:
            target = parsed.path or "/"
            if parsed.query:
                target += "?" + parsed.query
            connection.request(method, target, body=payload, headers=headers)
            response = connection.getresponse()
            if 300 <= response.status < 400:
                raise CaptureError("Redirect capture blocked")
            if response.getheader("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise CaptureError("Only JSON responses supported")
            raw = response.read(LIMIT + 1)
            safe_response = self.policy.body(json.loads(self.decode(raw)))
            # Mask duplicated headers individually before recording.
            response_headers = [self.policy.headers({k:v}) for k,v in response.getheaders()]
            return self.record("api", method=method, url=display_url,
                request_headers=safe_headers, request_body=safe_body,
                status=response.status, passed=200 <= response.status < 300,
                response_headers=response_headers, response_body=safe_response)
        except (OSError, http.client.HTTPException, UnicodeError, json.JSONDecodeError):
            raise CaptureError("HTTP capture failed") from None
        finally:
            connection.close()

    def save(self, record, task, scene):
        # Only internally constructed records should be passed here.
        import re
        if not all(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}",x)
                   for x in (task, scene)):
            raise CaptureError("Invalid task or scene identifier")
        if record.get("policy_revision") != self.policy.revision:
            raise CaptureError("Evidence policy mismatch")
        folder = self.root / ".devloop" / task / "demo" / "captures"
        for parent in (folder, *folder.parents):
            if parent == self.root:
                break
            if parent.is_symlink():
                raise CaptureError("Unsafe artifact directory")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = folder / (scene + ".json")
        data = json.dumps(record, indent=2, allow_nan=False).encode()
        if len(data) > LIMIT * 4:
            raise CaptureError("Evidence exceeds size limit")
        with target.open("xb") as f:
            f.write(data)
        target.chmod(0o600)
        return target
