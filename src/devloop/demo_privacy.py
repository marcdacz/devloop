"""Restricted demo policy parser and pre-persistence sanitizers.

A denylist is not a proof of safety. Only use synthetic fixtures.
Browser capture is not enabled by this module.
"""
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from fnmatch import fnmatchcase
import hashlib
import json
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

MASK = "[REDACTED]"
COMMAND_FLAG = re.compile(r"(?<![A-Za-z0-9_-])--?([A-Za-z0-9][A-Za-z0-9_-]*)")
SECRET_FLAG_PARTS = frozenset({
    "token", "tokens", "secret", "secrets", "password", "passwords", "passwd",
    "apikey", "authorization", "auth", "cookie", "cookies", "credential",
    "credentials", "bearer", "session", "privatekey",
})
DEFAULT = """
.env
.env.*
**/secrets/**
**/credentials/**
**/*.pem
**/*.key
**/*.p12
**/*.sqlite
**/*.db
**/personal-data/**
**/customer-data/**
**/uploads/**
[browser]
input[type="password"]
[data-sensitive]
[api]
Authorization
Proxy-Authorization
Cookie
Set-Cookie
X-API-Key
$.password
$.access_token
$.refresh_token
$.email
[terminal]
*API_KEY=*
*BOT_TOKEN=*
*PASSWORD=*
*SECRET_KEY=*
"""
SECRET_FIELDS = frozenset({"password", "passwd", "secret", "token", "access_token",
    "refresh_token", "api_key", "apikey", "authorization", "cookie", "email",
    "client_secret", "private_key", "bot_token", "session_token", "credential",
    "credentials", "secret_key"})
JSON_PATH = re.compile(r"^\$\.[A-Za-z_][A-Za-z0-9_-]*(?:\[\*\])?(?:\.[A-Za-z_][A-Za-z0-9_-]*(?:\[\*\])?)*$")
HEADER = re.compile(r"^[A-Za-z0-9!#$%&'+.^_`|~-]+$")
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

def parse(text):
    sections = {"files": [], "browser": [], "api": [], "terminal": []}
    section = "files"
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if any(ord(c) < 32 for c in line):
            raise ValueError(f"Control character on line {number}")
        if line in ("[browser]", "[api]", "[terminal]"):
            section = line[1:-1]
            continue
        if section != "browser" and line.startswith("[") and line.endswith("]"):
            raise ValueError(f"Unknown section on line {number}")
        if section == "files":
            if line.startswith(("!", "/", "~")) or "\\" in line or any(
                x in ("", ".", "..") for x in line.rstrip("/").split("/")):
                raise ValueError(f"Unsupported path rule on line {number}")
            if "[" in line or "]" in line or any("**" in p and p != "**" for p in line.rstrip("/").split("/")):
                raise ValueError(f"Unsupported path glob on line {number}")
        elif section == "api":
            if not (JSON_PATH.fullmatch(line) if line.startswith("$") else HEADER.fullmatch(line)):
                raise ValueError(f"Invalid API rule on line {number}")
        elif section == "terminal":
            if "[" in line or "]" in line or "\\" in line:
                raise ValueError(f"Unsupported terminal glob on line {number}")
        # CSS selectors are validated by the browser engine before capture.
        sections[section].append(line)
    return sections

def match_path(pattern, parts):
    """Match a path or an excluded ancestor; ** consumes zero or more segments."""
    from functools import lru_cache
    pattern = pattern.rstrip("/")
    tokens = tuple(pattern.split("/"))
    parts = tuple(parts)
    if "/" not in pattern:
        return any(fnmatchcase(part, pattern) for part in parts)

    @lru_cache(maxsize=None)
    def match(i, j):
        if i == len(tokens):
            # A matched directory excludes its descendants as well.
            return True
        if tokens[i] == "**":
            return match(i + 1, j) or (j < len(parts) and match(i, j + 1))
        return (j < len(parts) and fnmatchcase(parts[j], tokens[i])
                and match(i + 1, j + 1))

    return match(0, 0)

@dataclass(frozen=True)
class DemoPolicy:
    root: Path
    rules: dict

    @classmethod
    def load(cls, root):
        root = Path(root).resolve()
        path = root / ".demoignore"
        if path.is_symlink():
            raise ValueError("Symlink policy is unsupported")
        custom = parse(path.read_text(encoding="utf-8")) if path.exists() else parse("")
        defaults = parse(DEFAULT)
        return cls(root, {key: tuple(dict.fromkeys(defaults[key]+custom[key])) for key in defaults})

    @property
    def revision(self):
        return hashlib.sha256(json.dumps(self.rules,sort_keys=True).encode()).hexdigest()

    @property
    def browser_selectors(self):
        return self.rules["browser"]

    def excluded(self, relative):
        raw = str(relative)
        p = PurePosixPath(raw)
        if p.is_absolute() or not p.parts or ".." in p.parts or "\\" in raw:
            raise ValueError("Unsafe evidence path")
        candidate = self.root
        for part in p.parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise ValueError("Symlink evidence is unsupported")
        if not candidate.resolve().is_relative_to(self.root):
            raise ValueError("Evidence path escapes workspace")
        return any(match_path(rule, p.parts) for rule in self.rules["files"])

    def url(self, url):
        """Only local HTTP(S) URLs; mask every query value, omit fragment."""
        parsed = urlsplit(url)
        if (parsed.scheme not in {"http", "https"} or
                parsed.hostname not in {"localhost", "127.0.0.1", "::1"} or
                parsed.username is not None or parsed.password is not None):
            raise ValueError("Unsafe demo URL")
        # Validate port and reject control characters before display.
        _ = parsed.port
        if any(ord(c) < 32 or ord(c) == 127 for c in url):
            raise ValueError("Unsafe demo URL")
        query = urlencode([(key, MASK) for key, _ in parse_qsl(
            parsed.query, keep_blank_values=True, strict_parsing=True)])
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, ""))

    def headers(self, headers):
        if not isinstance(headers, dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in headers.items()):
            raise ValueError("Unsupported headers")
        # Only expose explicitly safe header names; unknown values may be credentials.
        safe = {"content-type", "accept", "content-length"}
        denied = {x.lower() for x in self.rules["api"] if not x.startswith("$")}
        return {k: v if k.lower() in safe and k.lower() not in denied else MASK for k,v in headers.items()}

    def body(self, value):
        # A JSON object or array only; opaque bodies fail closed.
        if not isinstance(value,(dict,list)):
            raise ValueError("Unsupported opaque body")
        def clean(v):
            if isinstance(v,dict):
                if any(not isinstance(k,str) for k in v):
                    raise ValueError("Invalid JSON key")
                return {k: MASK if k.lower().replace("-","_") in SECRET_FIELDS else clean(x) for k,x in v.items()}
            if isinstance(v,list):
                return [clean(x) for x in v]
            if v is None or type(v) in (str,int,float,bool):
                return v
            raise ValueError("Invalid JSON value")
        result = clean(value)
        def redact(node, tokens):
            if not tokens:
                return
            key = tokens[0].removesuffix("[*]")
            array = tokens[0].endswith("[*]")
            if not isinstance(node,dict) or key not in node:
                return
            if array:
                if not isinstance(node[key],list):
                    raise ValueError("Expected array at redaction path")
                if len(tokens)==1:
                    node[key] = [MASK for _ in node[key]]
                else:
                    for item in node[key]:
                        redact(item,tokens[1:])
            elif len(tokens)==1:
                node[key] = MASK
            else:
                redact(node[key],tokens[1:])
        for rule in self.rules["api"]:
            if rule.startswith("$"):
                # Also apply rooted rules to individual records in root arrays.
                for item in result if isinstance(result,list) else [result]:
                    redact(item,rule[2:].split("."))
        return result

    def terminal(self, output):
        if not isinstance(output,str):
            raise ValueError("Unsupported terminal output")
        text = ANSI.sub("",output)
        if any(ord(c)<32 and c not in "\n\t" for c in text) or "\x7f" in text:
            raise ValueError("Unsupported terminal control sequences")
        return "\n".join(MASK if any(fnmatchcase(line,rule) for rule in self.rules["terminal"])
            or re.search(r"(?i)\b(?:password|passwd|token|secret|api[_-]?key|authorization|cookie)\s*[:=]",line)
            else line for line in text.split("\n"))

    def command(self, command):
        """Fail closed on command display text that may disclose arguments."""
        if not isinstance(command, str):
            raise ValueError("Unsupported command text")
        if self.terminal(command) != command:
            raise ValueError("Unsafe command display text")
        for match in COMMAND_FLAG.finditer(command):
            parts = [part for part in re.split(r"[-_]", match.group(1).lower()) if part]
            if any(part in SECRET_FLAG_PARTS for part in parts):
                raise ValueError("Unsafe command arguments")
            if ("api" in parts and "key" in parts) or ("private" in parts and "key" in parts):
                raise ValueError("Unsafe command arguments")
        return command
