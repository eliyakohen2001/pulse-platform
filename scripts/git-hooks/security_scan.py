"""Pre-commit security scan.

Default (hook) mode, on staged files:
  * secrets, IPs, emails etc. are redacted in the STAGED copy only; the file on
    disk keeps its real values.
  * private files (keys, .env, credentials) are unstaged and added to .gitignore.
  * every finding is logged to security/report.md (values are never written).

--all   report only: scan tracked and untracked files, change nothing.

Add "security:allow" to a line to keep it as it is.
"""
import datetime
import fnmatch
import ipaddress
import re
import subprocess
import sys
from pathlib import Path

ALLOW_MARK = "security:allow"

PRIVATE_NAMES = [
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.ppk", "*.kdbx",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "credentials", "kubeconfig*",
    "*.kubeconfig", ".vault_pass*", "*.tfstate*", "*.tfvars", ".netrc",
]
PUBLIC_NAMES = ["*.pub", "*.example", "*.sample", "*.template"]

PRIVATE_KEY = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----\r?\n")

# Public DNS resolvers used as monitor targets.
PUBLIC_IPS = {"1.1.1.1", "1.0.0.1", "8.8.8.8", "8.8.4.4"}
HARMLESS_NETS = [
    ipaddress.ip_network(n)
    for n in ("127.0.0.0/8", "0.0.0.0/32", "255.0.0.0/8", "192.0.2.0/24",
              "198.51.100.0/24", "203.0.113.0/24", "::1/128", "::/128",
              "2001:db8::/32")
]

CONFIG_SUFFIXES = {".yaml", ".yml", ".env", ".ini", ".cfg", ".conf", ".toml",
                   ".properties", ".tf", ".sh", ".ps1"}

SECRET_KEY = (r"(?P<key>[\w.-]*(?:password|passwd|pwd|secret|token|api[_-]?key|"
              r"access[_-]?key|client[_-]?secret|private[_-]?key))[\"']?\s*[:=]\s*")
QUOTED_SECRET = re.compile(SECRET_KEY + r"(?P<q>[\"'])(?P<value>[^\"'\r\n]{4,})(?P=q)", re.I)
BARE_SECRET = re.compile(SECRET_KEY + r"(?P<value>[^\s\"'#,;()\[\]{}<>$&|`*]{6,})(?![(\[])", re.I)
PLACEHOLDER = re.compile(r"^(<.*>|\$.*|\{\{.*\}\}|x{3,}|\*{3,}|true|false|null|none|changeme|example.*)$", re.I)

# (label, regex, group to redact)
TOKEN_RULES = [
    ("AWS-ACCESS-KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), 0),
    ("GITHUB-TOKEN", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{40,})"), 0),
    ("API-KEY", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"), 0),
    ("SLACK-TOKEN", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), 0),
    ("GOOGLE-API-KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}"), 0),
    ("TAILSCALE-KEY", re.compile(r"\btskey-[A-Za-z0-9-]{10,}"), 0),
    ("JWT-OR-TUNNEL-TOKEN", re.compile(r"\beyJ[A-Za-z0-9_=-]{20,}(?:\.[A-Za-z0-9_=-]+)*"), 0),
    ("BEARER-TOKEN", re.compile(r"\bBearer\s+([A-Za-z0-9._~+/=-]{16,})"), 1),
    ("URL-PASSWORD", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@\"']*:([^/\s@\"'<>$]+)@", re.I), 1),
    ("AWS-ACCOUNT-ID", re.compile(r"\barn:aws[\w-]*:[\w-]*:[\w-]*:(\d{12}):"), 1),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"), 0),
    ("TAILNET-HOST", re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.ts\.net\b", re.I), 0),
    ("MAC-ADDRESS", re.compile(r"(?<![\w:-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![\w:-])"), 0),
]
IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\w)")
IPV6 = re.compile(r"(?<![\w:.])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:.])")


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, check=True,
                          stdout=subprocess.PIPE).stdout


def names(*args):
    return [n.decode("utf-8", "surrogateescape") for n in git(*args).split(b"\0") if n]


def is_private_name(path):
    name = Path(path).name.lower()
    if any(fnmatch.fnmatch(name, p) for p in PUBLIC_NAMES):
        return False
    return any(fnmatch.fnmatch(name, p) for p in PRIVATE_NAMES)


def sensitive_ip(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False
    return text not in PUBLIC_IPS and not any(ip in net for net in HARMLESS_NETS)


def harmless_email(text):
    low = text.lower()
    return (low.startswith(("git@", "noreply@"))
            or low.endswith(("@example.com", "@example.org", "@users.noreply.github.com")))


def line_spans(line, is_config):
    """Return (start, end, label) for every sensitive value in one line."""
    spans = []
    for label, rule, group in TOKEN_RULES:
        for m in rule.finditer(line):
            if label != "EMAIL" or not harmless_email(m.group()):
                spans.append((*m.span(group), label))
    for rule in (IPV4, IPV6):
        spans += [(*m.span(), "IP") for m in rule.finditer(line) if sensitive_ip(m.group())]
    for rule in [QUOTED_SECRET] + ([BARE_SECRET] if is_config else []):
        for m in rule.finditer(line):
            if not PLACEHOLDER.match(m["value"]) and not m["key"].lower().startswith("existing"):
                spans.append((*m.span("value"), "SECRET"))
    return spans


def redact(text, path):
    """Return (new_text, [(line_number, label)])."""
    is_config = Path(path).suffix.lower() in CONFIG_SUFFIXES
    out, found = [], []
    for number, line in enumerate(text.split("\n"), 1):
        if ALLOW_MARK not in line:
            merged = []
            for start, end, label in sorted(line_spans(line, is_config)):
                if merged and start < merged[-1][1]:
                    merged[-1][1] = max(end, merged[-1][1])
                else:
                    merged.append([start, end, label])
            for start, end, label in reversed(merged):
                line = f"{line[:start]}<REDACTED-{label}>{line[end:]}"
            found += [(number, label) for _, _, label in merged]
        out.append(line)
    return "\n".join(out), found


def decode(blob):
    """Return (text, encoding), or (None, None) for binary content."""
    if blob.startswith((b"\xff\xfe", b"\xfe\xff")):
        return blob.decode("utf-16", "replace"), "utf-16"
    if b"\0" in blob:
        return None, None
    return blob.decode("utf-8", "surrogateescape"), "utf-8"


def stage(path, mode, content):
    sha = git("hash-object", "-w", "--stdin", "--no-filters", data=content).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}")


def index_entry(path):
    out = git("ls-files", "-s", "-z", "--", f":(literal){path}")
    if not out:
        return None, None
    mode, sha = out.split(b"\t", 1)[0].decode().split()[:2]
    return mode, sha


def ignore_file(path):
    """Unstage a private file and add it to .gitignore (on disk and staged)."""
    git("rm", "--cached", "--quiet", "--force", "--", f":(literal){path}")
    entry = "/" + re.sub(r"([*?\[\\])", r"\\\1", path)

    def append(content):
        if entry.encode("utf-8", "surrogateescape") in content.splitlines():
            return content
        if content and not content.endswith(b"\n"):
            content += b"\n"
        return content + entry.encode("utf-8", "surrogateescape") + b"\n"

    gitignore = Path(".gitignore")
    on_disk = gitignore.read_bytes() if gitignore.exists() else b""
    gitignore.write_bytes(append(on_disk))
    mode, sha = index_entry(".gitignore")
    staged = git("cat-file", "blob", sha) if sha else b""
    stage(".gitignore", mode or "100644", append(staged))


def write_report(title, entries):
    folder = Path("security")
    folder.mkdir(exist_ok=True)
    branch = git("branch", "--show-current").decode().strip()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(folder / "report.md", "a", encoding="utf-8", errors="replace") as f:
        f.write(f"\n## {stamp} | {title} | branch {branch}\n\n")
        f.write("\n".join(f"- {e}" for e in entries) if entries else "- No issues found.")
        f.write("\n")


def scan_all():
    entries = []
    for path in names("ls-files", "-z", "--cached", "--others", "--exclude-standard"):
        if not Path(path).is_file():
            continue
        blob = Path(path).read_bytes()
        if is_private_name(path) or PRIVATE_KEY.search(blob):
            entries.append(f"`{path}`: private file (would be added to .gitignore)")
            continue
        text, _ = decode(blob)
        if text is None:
            entries.append(f"`{path}`: binary file, not scanned")
            continue
        entries += [f"`{path}:{n}`: {label} (would be redacted)" for n, label in redact(text, path)[1]]
    write_report("full scan, nothing changed", entries)
    print("\n".join(entries) or "No issues found.")


def scan_staged():
    entries, changed = [], False
    for path in names("diff", "--cached", "--name-only", "-z", "--no-renames", "--diff-filter=ACMT"):
        mode, sha = index_entry(path)
        if mode not in ("100644", "100755"):
            continue  # symlinks and submodules
        blob = git("cat-file", "blob", sha)
        if is_private_name(path) or PRIVATE_KEY.search(blob):
            ignore_file(path)
            entries.append(f"`{path}`: private file, unstaged and added to .gitignore")
            changed = True
            continue
        text, encoding = decode(blob)
        if text is None:
            entries.append(f"`{path}`: binary file, committed without scanning")
            continue
        new_text, found = redact(text, path)
        if found:
            stage(path, mode, new_text.encode(encoding, "surrogateescape"))
            entries += [f"`{path}:{n}`: {label} redacted in the commit" for n, label in found]
            changed = True

    write_report("commit", entries)
    for e in entries:
        print(f"security: {e}", file=sys.stderr)
    if changed and not git("diff", "--cached", "--name-only"):
        print("security: nothing left to commit after cleanup, commit stopped.", file=sys.stderr)
        return 1
    return 0


def main():
    import os
    os.chdir(git("rev-parse", "--show-toplevel").decode().strip())
    if "--all" in sys.argv:
        scan_all()
        return 0
    return scan_staged()


if __name__ == "__main__":
    sys.exit(main())
