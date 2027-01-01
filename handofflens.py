#!/usr/bin/env python3
"""Local, unsigned Git/test receipt runner. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

VERSION = "0.1.0"
MAX_JSON = 2 * 1024 * 1024
MAX_TASKS = 500
MAX_RECEIPTS = 2000
MAX_CHECKS = 100
MAX_ARGS = 100
JS_SAFE_INT = 2**53 - 1
MAX_LOG = 64 * 1024 * 1024
DEFAULT_LOG = 4 * 1024 * 1024
HEX_COMMIT = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\Z")
HEX_SHA = re.compile(r"[0-9a-fA-F]{64}\Z")
SAFE_EXECUTABLES = {"python", "python3", "python.exe", "python3.exe", "py", "py.exe",
                    "pytest", "pytest.exe", "node", "node.exe", "go", "go.exe",
                    "cargo", "cargo.exe", "git", "git.exe", "ruby", "ruby.exe",
                    "java", "java.exe", "dotnet", "dotnet.exe"}
ENV_ALLOW = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "HOME",
             "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "TEMP", "TMP", "TMPDIR",
             "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "TZ", "APPDATA",
             "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"}
BAD_KEYS = {"__proto__", "constructor", "prototype"}
COMMAND_STATES = {"exited", "launch_error", "timeout", "output_limit",
                  "capture_error", "capture_incomplete"}
RECEIPT_KEYS = {"id", "task_id", "agent", "commit", "origin", "checks"}
RECEIPT_OPTIONAL = {"reviewer", "tree", "repo_unchanged", "command_status"}
CHECK_KEYS = {"name", "exit_code", "elapsed_ms", "log_sha256", "argv"}
CHECK_OPTIONAL = {"output_bytes", "argv_sha256", "argv_redacted", "output_complete"}


class InputError(Exception):
    """Safe diagnostic (contains no raw imported field or command output)."""


def safe_env():
    # Credentials and arbitrary GIT_* override variables are not forwarded.
    env = {k: v for k, v in os.environ.items() if k.upper() in ENV_ALLOW}
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
                "GIT_NO_REPLACE_OBJECTS": "1"})
    return env


def js_length(v):
    # Browser String.length counts UTF-16 code units, not Unicode code points.
    return len(v.encode("utf-16-le", errors="surrogatepass")) // 2


def valid_text(v, max_len=256, exact_trim=True):
    return (isinstance(v, str) and bool(v.strip()) and js_length(v) <= max_len
            and (not exact_trim or v.strip() == v)
            and all(ord(c) >= 32 and ord(c) != 127 for c in v))


def valid_id(v):
    return valid_text(v, 100) and v not in BAD_KEYS


def strict_keys(value, required, optional=()):
    if not isinstance(value, dict) or not required.issubset(value) or set(value) - required - set(optional):
        raise InputError("Missing or unexpected JSON property.")


def valid_hex(v, pattern=HEX_COMMIT):
    return isinstance(v, str) and bool(pattern.fullmatch(v))


def git_cmd(repo, *args):
    try:
        p = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
             "-C", str(repo), *args],
            env=safe_env(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL, shell=False, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InputError("Git probe failed or timed out; Git must be available.") from exc
    if p.returncode != 0:
        raise InputError("Git probe failed; specify a trusted non-bare repository with a commit.")
    return p.stdout


def snapshot(repo):
    # git status can hide assume-unchanged and sparse/skip-worktree files.
    # Reject these states rather than label a potentially different tree clean.
    for entry in git_cmd(repo, "ls-files", "-v", "-z").split(b"\0"):
        if entry and (entry[0:1] == b"S" or entry[0:1].islower()):
            raise InputError("Assume-unchanged or skip-worktree index entries are unsupported.")
    # Gitlinks may hide nested index flags; keep the MVP's claim conservative.
    for entry in git_cmd(repo, "ls-files", "--stage", "-z").split(b"\0"):
        if entry.startswith(b"160000 "):
            raise InputError("Submodules are unsupported for strict snapshot receipts.")
    if git_cmd(repo, "for-each-ref", "--format=%(refname)", "refs/replace/").strip():
        raise InputError("Git replace refs are unsupported for snapshot receipts.")
    commit = git_cmd(repo, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    tree = git_cmd(repo, "rev-parse", "--verify", "HEAD^{tree}").decode("ascii").strip()
    if not valid_hex(commit) or not valid_hex(tree):
        raise InputError("Unexpected Git object identifier.")
    clean = not git_cmd(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                        "--ignore-submodules=none")
    return commit.lower(), tree.lower(), clean


def repo_root(path):
    try:
        source = Path(path).resolve(strict=True)
        if not source.is_dir():
            raise InputError("Repository must be a directory.")
        root = git_cmd(source, "rev-parse", "--show-toplevel").rstrip(b"\r\n")
        # Git outputs native filesystem bytes. fsdecode preserves undecodable POSIX bytes.
        return Path(os.fsdecode(root)).resolve(strict=True)
    except (OSError, UnicodeError, ValueError) as exc:
        raise InputError("Repository directory could not be resolved.") from exc


def output_path(value, repo=None):
    """Only accept a new file in an existing, explicitly selected real directory."""
    if not value:
        raise InputError("An output path is required.")
    path = Path(os.path.abspath(value))
    if path.name in {"", ".", ".."}:
        raise InputError("Output must be a file name, not a directory.")
    try:
        if path.exists() or path.is_symlink():
            raise InputError("Output exists or is a symlink; choose a new file.")
        parent = path.parent.resolve(strict=True)
        if not parent.is_dir() or path.parent != parent:
            raise InputError("Output parent must be an existing non-symlink directory.")
        if repo is not None and (parent == repo or repo in parent.parents):
            raise InputError("Output must be outside the selected Git worktree.")
        return parent / path.name
    except OSError as exc:
        raise InputError("Output directory is unavailable.") from exc


def open_new(path):
    try:
        # O_EXCL protects existing files (including symbolic links). On POSIX,
        # O_NOFOLLOW is an extra final-component safeguard.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o600)
        return os.fdopen(fd, "wb")
    except OSError as exc:
        raise InputError("Cannot create output safely; choose a new writable path.") from exc


def write_json(stream, value):
    stream.write((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
                  + "\n").encode("utf-8"))
    stream.flush()


def dump_new(path, value):
    with open_new(path) as output:
        write_json(output, value)


def reject_pairs(items):
    result = {}
    for k, v in items:
        if k in result or k in BAD_KEYS:
            raise InputError("Duplicate or unsafe JSON property.")
        result[k] = v
    return result


def load_json(path):
    try:
        with Path(path).open("rb") as f:
            data = f.read(MAX_JSON + 1)
        if len(data) > MAX_JSON:
            raise InputError("JSON input exceeds the 2 MiB limit.")
        return json.loads(data.decode("utf-8"), object_pairs_hook=reject_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(InputError("Non-finite JSON number.")))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise InputError("Cannot read valid UTF-8 JSON input.") from exc


def redact_argv(argv):
    basename = re.split(r"[\\/]", argv[0])[-1]
    first = basename if basename.lower() in SAFE_EXECUTABLES else "[executable redacted]"
    return [first] + ["[argument redacted]"] * (len(argv) - 1)


def validate_receipt(r, local=False):
    strict_keys(r, RECEIPT_KEYS, RECEIPT_OPTIONAL)
    if not valid_id(r["id"]) or not valid_id(r["task_id"]) or not valid_text(r["agent"], 160, False):
        raise InputError("Receipt IDs and agent must be nonempty safe strings.")
    if r["origin"] not in ("self_reported", "local_runner") or not valid_hex(r["commit"]):
        raise InputError("Receipt origin or commit is invalid.")
    if "reviewer" in r and not valid_text(r["reviewer"], 160, False):
        raise InputError("Reviewer is invalid.")
    if "tree" in r and not valid_hex(r["tree"]):
        raise InputError("Receipt tree is invalid.")
    if "repo_unchanged" in r and type(r["repo_unchanged"]) is not bool:
        raise InputError("Receipt repo_unchanged must be a boolean.")
    if "command_status" in r and (not isinstance(r["command_status"], str)
                                 or r["command_status"] not in COMMAND_STATES):
        raise InputError("Invalid receipt command status.")
    checks = r["checks"]
    if not isinstance(checks, list) or len(checks) > MAX_CHECKS:
        raise InputError("Receipt checks must be an array of at most 100 entries.")
    seen = set()
    for c in checks:
        strict_keys(c, CHECK_KEYS, CHECK_OPTIONAL)
        if not valid_id(c["name"]):
            raise InputError("Invalid check name.")
        if c["name"] in seen:
            raise InputError("Duplicate check name.")
        seen.add(c["name"])
        elapsed = c["elapsed_ms"]
        argv = c["argv"]
        if (type(c["exit_code"]) is not int or abs(c["exit_code"]) > JS_SAFE_INT
                or type(elapsed) not in (int, float)
                or not 0 <= elapsed <= 10**15
                or not valid_hex(c["log_sha256"], HEX_SHA)
                or not isinstance(argv, list) or not 1 <= len(argv) <= MAX_ARGS
                or not all(isinstance(a, str) and js_length(a) <= 4096 and "\0" not in a for a in argv)
                or not argv[0].strip()):
            raise InputError("Invalid check result, digest, duration or argv.")
        if ("output_bytes" in c and (type(c["output_bytes"]) is not int
                                    or not 0 <= c["output_bytes"] <= MAX_LOG)):
            raise InputError("Invalid output byte count.")
        for k in ("output_complete", "argv_redacted"):
            if k in c and type(c[k]) is not bool:
                raise InputError("Invalid check capture flag.")
        if "argv_sha256" in c and not valid_hex(c["argv_sha256"], HEX_SHA):
            raise InputError("Invalid argv digest.")
        if c.get("argv_redacted") is False and "argv_sha256" in c:
            computed = hashlib.sha256(json.dumps(argv, ensure_ascii=True, separators=(",", ":"))
                                      .encode("ascii")).hexdigest()
            if computed != c["argv_sha256"].lower():
                raise InputError("Recorded raw argv digest does not match.")
    if local:
        if r["origin"] != "local_runner" or not valid_hex(r.get("tree")) or not checks:
            raise InputError("Requires a local_runner receipt with a tree and check.")
        if type(r.get("repo_unchanged")) is not bool or r.get("command_status") not in COMMAND_STATES:
            raise InputError("Requires explicit repo_unchanged and command_status evidence.")
    return r


def executable_for(argv, repo):
    name = argv[0]
    if os.name == "nt" and re.search(r"\.(?:bat|cmd)\Z", name, re.I):
        raise InputError("Windows batch files are unsupported; use a native executable.")
    if "/" in name or "\\" in name:
        p = Path(name)
        if not p.is_absolute():
            p = repo / p
        found = str(p)
    else:
        found = shutil.which(name, path=safe_env().get("PATH"))
        if found is None:
            return name  # Popen reports a safe launch-error receipt.
    if os.name == "nt" and re.search(r"\.(?:bat|cmd)\Z", found, re.I):
        raise InputError("Windows batch files are unsupported; use a native executable.")
    return found


def kill_process(p):
    try:
        if os.name == "posix":
            # Only the newly created session/process group.
            os.killpg(p.pid, signal.SIGKILL)
        elif p.poll() is None:
            p.kill()
    except (OSError, ProcessLookupError):
        pass
    try:
        p.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def execute(argv, repo, log, timeout, max_log, executable):
    """Capture bounded bytes; kill on timeout/overflow. No raw output returned."""
    digest = hashlib.sha256()
    start = time.monotonic()
    done = threading.Event()
    cancelled = threading.Event()
    overflow = threading.Event()
    errored = threading.Event()
    guard = threading.Lock()
    stats = {"bytes": 0}
    options = {"cwd": str(repo), "env": safe_env(), "stdin": subprocess.DEVNULL,
               "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
               "shell": False, "close_fds": True, "executable": executable}
    if os.name == "posix":
        options["start_new_session"] = True
    try:
        p = subprocess.Popen(argv, **options)
    except (OSError, ValueError):
        return 127, "launch_error", 0, digest.hexdigest(), 0, False

    def consume():
        try:
            stream = p.stdout
            assert stream is not None
            while not cancelled.is_set():
                buf = stream.read1(65536)
                if not buf:
                    break
                with guard:
                    if cancelled.is_set():
                        break
                    remaining = max_log - stats["bytes"]
                    data = buf[:remaining]
                    if data:
                        if log is not None:
                            log.write(data)
                        digest.update(data)
                        stats["bytes"] += len(data)
                    if len(buf) > remaining:
                        overflow.set()
                        break
        except (OSError, ValueError):
            errored.set()
        finally:
            done.set()

    reader = threading.Thread(target=consume, daemon=True)
    reader.start()
    reason = "exited"
    deadline = start + timeout
    try:
        while p.poll() is None:
            if overflow.is_set():
                reason = "output_limit"
                break
            if errored.is_set():
                reason = "capture_error"
                break
            if time.monotonic() >= deadline:
                reason = "timeout"
                break
            time.sleep(0.025)
        if reason != "exited":
            kill_process(p)
        # A descendant can retain the pipe. Wait briefly, never indefinitely.
        reader.join(timeout=min(1.0, max(0.05, deadline - time.monotonic())))
        if not done.is_set():
            if reason == "exited":
                reason = "capture_incomplete"
            cancelled.set()
            kill_process(p)
            reader.join(timeout=0.25)
        if overflow.is_set():
            reason = "output_limit"
            kill_process(p)
        elif errored.is_set() and reason == "exited":
            reason = "capture_error"
        # No more updates to hash or output after capture finalization.
        cancelled.set()
        with guard:
            captured = stats["bytes"]
            hash_value = digest.hexdigest()
        if done.is_set() and p.stdout is not None:
            p.stdout.close()
        exit_code = (p.returncode if reason == "exited" and p.returncode is not None
                     else {"timeout": 124, "output_limit": 125,
                           "capture_error": 125, "capture_incomplete": 125}.get(reason, 125))
        elapsed = round((time.monotonic() - start) * 1000)
        return exit_code, reason, elapsed, hash_value, captured, reason == "exited"
    except KeyboardInterrupt:
        cancelled.set()
        kill_process(p)
        raise


def run_command(a):
    if not valid_id(a.task) or not valid_id(a.check) or not valid_text(a.agent, 160):
        raise InputError("Task, agent and check must be nonempty safe strings.")
    argv = list(a.argv)
    if argv[:1] != ["--"]:
        raise InputError("Explicit -- separator is required before the check command.")
    argv = argv[1:]
    if not argv or not argv[0].strip() or len(argv) > MAX_ARGS or any(js_length(x) > 4096 or "\0" in x for x in argv):
        raise InputError("Provide an explicit executable and argument list after --.")
    if not 0 < a.timeout <= 86400 or not 1 <= a.max_log_bytes <= MAX_LOG:
        raise InputError("Timeout must be >0 and <=86400 seconds; capture limit <=64 MiB.")
    repo = repo_root(a.repo)
    before = snapshot(repo)
    if not before[2]:
        raise InputError("Git worktree is dirty before execution; no check was run.")
    out = output_path(a.out, repo)
    log_path = output_path(a.log, repo) if a.log else None
    if log_path == out:
        raise InputError("Receipt and optional log must be different files.")
    exe = executable_for(argv, repo)
    if a.record_argv:
        print("Warning: recording raw argv may expose paths or sensitive arguments.", file=sys.stderr)
    if log_path:
        print("Warning: optional local log contains raw command output; keep it private.", file=sys.stderr)
    # Reserve output files before executing any command. Never overwrite.
    with open_new(out) as receipt_stream:
        log = open_new(log_path) if log_path else None
        try:
            result = execute(argv, repo, log, a.timeout, a.max_log_bytes, exe)
            if log is not None:
                try:
                    log.flush()
                except OSError:
                    result = (125, "capture_error", result[2], result[3], result[4], False)
            try:
                after = snapshot(repo)
                unchanged = before == after and after[2]
            except InputError:
                unchanged = False
            exit_code, reason, elapsed, digest, size, complete = result
            receipt = {
                "id": "run-" + uuid.uuid4().hex, "task_id": a.task, "agent": a.agent,
                "commit": before[0], "tree": before[1], "origin": "local_runner",
                "repo_unchanged": unchanged, "command_status": reason,
                "checks": [{
                    "name": a.check, "exit_code": exit_code, "elapsed_ms": elapsed,
                    "log_sha256": digest, "argv": argv if a.record_argv else redact_argv(argv),
                    "argv_sha256": hashlib.sha256(json.dumps(argv, ensure_ascii=True,
                                                separators=(",", ":")).encode("ascii")).hexdigest(),
                    "argv_redacted": not a.record_argv, "output_bytes": size,
                    "output_complete": complete,
                }],
            }
            write_json(receipt_stream, receipt)
        finally:
            if log is not None:
                log.close()
    ok = unchanged and complete and exit_code == 0
    print("Receipt written. " + ("Check passed; Git snapshot matched before/after."
                                  if ok else "Check failed, incomplete, or Git snapshot changed."))
    print("Unsigned local record; imported data is not proof of execution.")
    return 0 if ok else 1


def hash_file(path):
    h, count = hashlib.sha256(), 0
    try:
        with Path(path).open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                count += len(chunk)
                if count > MAX_LOG:
                    raise InputError("Selected log exceeds the 64 MiB limit.")
                h.update(chunk)
    except OSError as exc:
        raise InputError("Could not read selected log.") from exc
    return h.hexdigest(), count


def verify_command(a):
    r = validate_receipt(load_json(a.receipt), local=True)
    current = snapshot(repo_root(a.repo))
    ok = (current[2] and r["repo_unchanged"] and current[:2] == (
          r["commit"].lower(), r["tree"].lower()))
    print("Git snapshot: " + ("MATCH" if ok else "MISMATCH, DIRTY, OR UNVERIFIED"))
    checks = r["checks"]
    passed = r.get("command_status") == "exited" and all(
        c["exit_code"] == 0 and c.get("output_complete") is True for c in checks)
    print("Recorded checks: " + ("success recorded" if passed else "failed or incomplete"))
    log_ok = True
    if a.log:
        selected = [c for c in checks if c["name"] == a.check] if a.check else checks
        if len(selected) != 1:
            raise InputError("Select exactly one receipt check using --check when verifying a log.")
        digest, size = hash_file(a.log)
        target = selected[0]
        log_ok = digest == target["log_sha256"].lower() and (
            "output_bytes" not in target or target["output_bytes"] == size)
        print("Selected log: " + ("HASH MATCH" if log_ok else "HASH MISMATCH"))
    elif a.check:
        raise InputError("--check is only meaningful with --log for verify.")
    else:
        print("Log: NOT CHECKED (no selected local log).")
    print("Consistency checks only. Receipt and claimed execution can be forged; no argv was run.")
    return 0 if ok and passed and log_ok else 1


def combine_command(a):
    """Explicitly assemble compatible claims, never run or independently verify them."""
    if not 2 <= len(a.receipts) <= MAX_CHECKS:
        raise InputError("Combine requires 2 to 100 explicit receipt files.")
    checks, seen_ids, seen_names, nonexited = [], set(), set(), set()
    unchanged, first = True, None
    expected = None
    check_bytes = 0
    for name in a.receipts:
        r = validate_receipt(load_json(name), local=True)
        identity = (r["task_id"], r["agent"], r["commit"].lower(),
                    r["tree"].lower(), r.get("reviewer"))
        if first is None:
            first, expected = r, identity
        elif identity != expected:
            raise InputError("Combine requires the same task, agent, commit, tree and reviewer.")
        if r["id"] in seen_ids:
            raise InputError("Duplicate source receipt ID.")
        seen_ids.add(r["id"])
        unchanged = unchanged and r["repo_unchanged"]
        if r["command_status"] != "exited":
            nonexited.add(r["command_status"])
        for check in r["checks"]:
            if check["name"] in seen_names:
                raise InputError("Duplicate source check name; resolve conflicting records first.")
            if len(checks) >= MAX_CHECKS:
                raise InputError("Combined receipt exceeds 100 checks.")
            seen_names.add(check["name"])
            check_bytes += len(json.dumps(check, ensure_ascii=False, allow_nan=False,
                                          separators=(",", ":")).encode("utf-8"))
            if check_bytes > MAX_JSON:
                raise InputError("Combined checks exceed the 2 MiB input limit.")
            checks.append(check)
    assert first is not None and expected is not None
    status = ("exited" if not nonexited else next(iter(nonexited)) if len(nonexited) == 1
              else "capture_incomplete")
    if status == "exited" and any(c.get("output_complete") is not True for c in checks):
        status = "capture_incomplete"
    combined = {
        "id": "combined-" + uuid.uuid4().hex,
        "task_id": expected[0], "agent": expected[1], "commit": expected[2],
        "tree": expected[3], "origin": "local_runner", "repo_unchanged": unchanged,
        "command_status": status, "checks": checks,
    }
    if expected[4] is not None:
        combined["reviewer"] = expected[4]
    # Preserve inline check values verbatim, including explicit opt-in raw argv.
    # No log paths/extra properties are permitted and no source command is run.
    if any(c.get("argv_redacted") is not True for c in checks):
        print("Warning: source receipts may contain raw argv; review before sharing.", file=sys.stderr)
    encoded = (json.dumps(combined, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")
    if len(encoded) > MAX_JSON:
        raise InputError("Combined receipt exceeds the 2 MiB input limit.")
    with open_new(output_path(a.out)) as stream:
        stream.write(encoded)
    failed = not unchanged or status != "exited" or any(
        c["exit_code"] != 0 or c.get("output_complete") is not True for c in checks)
    print(f"Combined {len(seen_ids)} compatible source receipts into {len(checks)} recorded checks.")
    if failed:
        print("Contains failed, incomplete or unverified source records.")
    print("Assembly only; no commands were run and no claims were independently verified.")
    return 0


def validate_manifest(m):
    strict_keys(m, {"schema_version", "project", "tasks"}, {"receipts"})
    if type(m["schema_version"]) is not int or m["schema_version"] != 1:
        raise InputError("Manifest requires schema_version 1.")
    project, tasks = m["project"], m["tasks"]
    strict_keys(project, {"name", "commit"}, {"tree"})
    if not valid_text(project["name"], 180, False) or not valid_hex(project["commit"]):
        raise InputError("Project requires name and full Git commit.")
    if "tree" in project and not valid_hex(project["tree"]):
        raise InputError("Project tree is invalid.")
    if not isinstance(tasks, list) or len(tasks) > MAX_TASKS:
        raise InputError("Manifest tasks must contain at most 500 entries.")
    indexed = {}
    for t in tasks:
        strict_keys(t, {"id", "title", "owner", "depends_on", "required_checks"})
        if (not valid_id(t["id"]) or not valid_text(t["title"], 300, False)
                or not valid_text(t["owner"], 160, False)):
            raise InputError("Task is invalid.")
        if t["id"] in indexed:
            raise InputError("Duplicate task ID.")
        for k, limit in (("depends_on", MAX_TASKS), ("required_checks", MAX_CHECKS)):
            if (not isinstance(t[k], list) or len(t[k]) > limit
                    or not all(valid_id(x) for x in t[k]) or len(set(t[k])) != len(t[k])):
                raise InputError("Invalid or duplicate task dependency/check.")
        indexed[t["id"]] = t
    # Kahn's algorithm: iterative, so a long dependency chain is safe.
    children = {k: [] for k in indexed}
    indeg = {}
    for k, t in indexed.items():
        indeg[k] = len(t["depends_on"])
        for dep in t["depends_on"]:
            if dep not in indexed:
                raise InputError("Unknown task dependency.")
            children[dep].append(k)
    ready = [k for k, n in indeg.items() if n == 0]
    count = 0
    while ready:
        k = ready.pop()
        count += 1
        for child in children[k]:
            indeg[child] -= 1
            if indeg[child] == 0:
                ready.append(child)
    if count != len(indexed):
        raise InputError("Dependency cycle detected.")
    return indexed


def bundle_command(a):
    m = load_json(a.manifest)
    indexed = validate_manifest(m)
    existing = m.get("receipts", [])
    if not isinstance(existing, list):
        raise InputError("Manifest receipts must be an array.")
    if len(existing) + len(a.receipts) > MAX_RECEIPTS:
        raise InputError("Bundle contains more than 2000 receipts.")
    receipts = []
    seen = set()
    total_compact_bytes = 0

    def add_receipt(item):
        nonlocal total_compact_bytes
        r = validate_receipt(item)
        if r["id"] in seen or r["task_id"] not in indexed:
            raise InputError("Duplicate receipt ID or unknown task reference.")
        seen.add(r["id"])
        total_compact_bytes += len(json.dumps(r, ensure_ascii=False, allow_nan=False,
                                              separators=(",", ":")).encode("utf-8"))
        if total_compact_bytes > MAX_JSON:
            raise InputError("Combined receipts exceed the 2 MiB bundle input limit.")
        receipts.append(r)
    for item in existing:
        add_receipt(item)
    for p in a.receipts:
        add_receipt(load_json(p))
    bundle = {"schema_version": 1, "project": m["project"], "tasks": m["tasks"],
              "receipts": receipts}
    encoded = (json.dumps(bundle, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")
    if len(encoded) > MAX_JSON:
        raise InputError("Output bundle exceeds the 2 MiB input limit.")
    with open_new(output_path(a.out)) as stream:
        stream.write(encoded)
    print(f"Bundle written with {len(indexed)} tasks and {len(receipts)} receipts; claims not verified.")
    return 0


def snapshot_command(a):
    """Observe only explicitly selected worktrees; never record paths or branch names."""
    if not 1 <= len(a.repo) <= 16:
        raise InputError("Select between one and 16 explicit repositories.")
    expected_commit = a.expected_commit
    expected_tree = a.expected_tree
    for value in (expected_commit, expected_tree):
        if value is not None and not valid_hex(value):
            raise InputError("Expected identifiers must be full Git hashes.")
    if expected_commit and expected_tree and len(expected_commit) != len(expected_tree):
        raise InputError("Expected commit and tree must use the same Git object format.")
    expected_commit = expected_commit.lower() if expected_commit else None
    expected_tree = expected_tree.lower() if expected_tree else None

    observations = []
    roots = set()
    for number, path in enumerate(a.repo, 1):
        try:
            root = repo_root(path)
            if root in roots:
                raise InputError("The same resolved worktree was selected twice.")
            roots.add(root)
            first = snapshot(root)
            second = snapshot(root)
            if first != second:
                raise InputError("Git observations changed during the probe; retry in a stable worktree.")
        except InputError as exc:
            # Existing InputError messages are deliberately path-free.
            raise InputError(f"Selection {number}: {exc}") from exc
        commit, tree, clean = second
        observations.append({
            "selection": number,
            "commit": commit,
            "tree": tree,
            "clean": clean,
            "expected_commit_matches": commit == expected_commit if expected_commit else None,
            "expected_tree_matches": tree == expected_tree if expected_tree else None,
        })

    same_commit = len({row["commit"] for row in observations}) == 1
    same_tree = len({row["tree"] for row in observations}) == 1
    aligned = same_commit and same_tree and all(
        row["clean"] and row["expected_commit_matches"] is not False
        and row["expected_tree_matches"] is not False for row in observations
    )
    report = {
        "schema_version": 1,
        "kind": "git_snapshot_observation",
        "all_same_commit": same_commit,
        "all_same_tree": same_tree,
        "all_clean_and_aligned": aligned,
        "observations": observations,
        "scope": "Sequential local observations only; not atomic, not a receipt, "
                 "not a test result or proof of execution. No other worktrees discovered.",
    }
    write_json(sys.stdout.buffer, report)
    return 0 if aligned else 1


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="operation", required=True)
    snap = sub.add_parser("snapshot", help="Observe and compare explicitly selected trusted Git worktrees")
    snap.add_argument("--repo", required=True, action="append", help="Explicit worktree path; repeat up to 16 times")
    snap.add_argument("--expected-commit", help="Optional full expected Git commit")
    snap.add_argument("--expected-tree", help="Optional full expected Git tree")
    snap.set_defaults(func=snapshot_command)
    r = sub.add_parser("run", help="Run an explicitly trusted check and write a new local receipt")
    r.add_argument("--repo", required=True)
    r.add_argument("--task", required=True)
    r.add_argument("--agent", required=True)
    r.add_argument("--check", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--log", help="Optional new private raw output log (outside the Git worktree)")
    r.add_argument("--timeout", type=float, default=300, help="Check timeout in seconds")
    r.add_argument("--max-log-bytes", type=int, default=DEFAULT_LOG)
    r.add_argument("--record-argv", action="store_true", help="Opt in to raw argv; may reveal secrets")
    r.add_argument("argv", nargs=argparse.REMAINDER, help="Explicit command after --; trust it before running")
    r.set_defaults(func=run_command)
    v = sub.add_parser("verify", help="Verify local Git and optional log consistency without execution")
    v.add_argument("--repo", required=True)
    v.add_argument("--receipt", required=True)
    v.add_argument("--log", help="Explicitly selected local log")
    v.add_argument("--check", help="Check name for logs in receipts with multiple checks")
    v.set_defaults(func=verify_command)
    c = sub.add_parser("combine", help="Combine compatible local runner receipts without verification")
    c.add_argument("--out", required=True)
    c.add_argument("receipts", nargs="+")
    c.set_defaults(func=combine_command)
    b = sub.add_parser("bundle", help="Assemble a manifest and receipt files for offline browser import")
    b.add_argument("--manifest", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("receipts", nargs="*")
    b.set_defaults(func=bundle_command)
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        return a.func(a)
    except InputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted; an empty or partial output may have been reserved.", file=sys.stderr)
        return 130
    except (OSError, UnicodeError, ValueError, OverflowError):
        print("Error: file or process operation failed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
