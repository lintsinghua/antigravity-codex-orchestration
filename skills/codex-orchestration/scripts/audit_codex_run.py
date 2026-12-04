#!/usr/bin/env python3
"""Zero-token post-run auditor for `codex exec` tasks.

Checks:
1. `-o` output file exists, is non-empty, and (when JSON) reports status/limitations.
2. `git status` / `git diff --name-only` stays strictly within authorized paths (if specified).
3. Task log contains no hidden crashes, safety refusals, or host-cache tampering.
4. Added lines in `git diff` contain no suspicious covert-emasculation patterns.

Exit codes:
  0 = CLEAN (no findings)
  2 = NEEDS_REVIEW (findings printed as compact JSON; coordinator must inspect)
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

LOG_RED_FLAGS: list[tuple[str, re.Pattern[str]]] = [
    ("segfault", re.compile(r"Segmentation fault|Fatal Python error|SIGSEGV|exited 245", re.I)),
    ("cyber_safety_block", re.compile(r"flagged for possible cybersecurity risk|safety classifier", re.I)),
    ("refusal_or_interactive_question", re.compile(r"cannot assist with|unable to fulfill|please clarify before|which option would you prefer", re.I)),
    ("host_cache_tampering", re.compile(r"Library/Caches/Homebrew/downloads|\.bottle\..*tar\.gz", re.I)),
    ("sandbox_policy_rejection", re.compile(r"rm -f style commands are not permitted|Rejected\(", re.I)),
]

DIFF_RED_FLAGS: list[tuple[str, re.Pattern[str]]] = [
    ("tool_removal", re.compile(r"^\+.*\btools\.pop\s*\(", re.M)),
    ("unrequested_safety_veto", re.compile(r"^\+.*(disabled for safety|blocked by policy|refused.*security|not permitted in this mode)", re.I | re.M)),
    ("hardcoded_stub_return", re.compile(r"^\+.*(return\s+(None|null)\s*(#|//)\s*(stub|placeholder)|disabled=\{true\}\s*//\s*safety)", re.I | re.M)),
    ("stray_todo_placeholder", re.compile(r"^\+.*(TODO:\s*implement|NotImplementedError\()", re.I | re.M)),
]


def run_git(repo: str, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout if proc.returncode == 0 else ""


def path_allowed(path: str, allowed_patterns: list[str]) -> bool:
    norm = path.strip("/")
    for pat in allowed_patterns:
        p = pat.strip("/")
        if not p:
            continue
        if norm == p or norm.startswith(p + "/") or fnmatch.fnmatch(norm, p):
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit a completed `codex exec` run.")
    ap.add_argument("--repo", help="Git repository or worktree path to inspect.")
    ap.add_argument("--base", help="Optional git base ref (e.g. HEAD~1 or master) when Codex committed.")
    ap.add_argument("--out", help="Path to Codex `-o` output file.")
    ap.add_argument("--log", help="Path to Codex stdout/stderr log file.")
    ap.add_argument("--allow", action="append", default=[], help="Allowed repo-relative file/dir/glob (repeatable).")
    ap.add_argument("--expect-file", action="append", default=[], help="Expected output file path that must exist and be non-empty.")
    args = ap.parse_args()

    findings: list[dict[str, str]] = []
    report_summary: dict[str, object] = {}

    if args.out:
        out_path = Path(args.out)
        if not out_path.exists():
            findings.append({"category": "missing_output", "detail": f"-o file missing: {out_path}"})
        else:
            raw = out_path.read_text(errors="replace").strip()
            if not raw:
                findings.append({"category": "empty_output", "detail": f"-o file is 0 bytes (possible hang/crash): {out_path}"})
            else:
                try:
                    data = json.loads(raw)
                    report_summary["codex_report"] = {
                        "status": data.get("status"),
                        "files_changed": data.get("files_changed", []),
                        "limitations_or_unimplemented": data.get("limitations_or_unimplemented", []),
                        "skipped_checks": data.get("skipped_checks", []),
                    }
                    if data.get("status") != "completed":
                        findings.append({"category": "non_completed_status", "detail": f"status={data.get('status')!r}"})
                    lims = data.get("limitations_or_unimplemented") or []
                    if lims:
                        findings.append({"category": "limitations_reported", "detail": "; ".join(map(str, lims))})
                    failed_cmds = [c for c in (data.get("commands_run") or []) if not c.get("passed")]
                    if failed_cmds:
                        findings.append({"category": "failed_self_check", "detail": json.dumps(failed_cmds, ensure_ascii=False)})
                except json.JSONDecodeError:
                    report_summary["out_bytes"] = len(raw)
                    if re.search(r"cannot assist|cannot create|I can't|please clarify|limitation|remain incomplete|remain open", raw, re.I):
                        findings.append({"category": "prose_warning", "detail": "Plain-text -o output mentions refusal/limitation/incomplete items."})

    for exp in args.expect_file:
        p = Path(exp)
        if not p.exists() or p.stat().st_size == 0:
            findings.append({"category": "missing_expected_file", "detail": f"Missing or empty: {exp}"})

    if args.repo:
        status_lines = [l for l in run_git(args.repo, ["status", "--porcelain"]).splitlines() if l.strip()]
        untracked = [l[3:].strip() for l in status_lines if l.startswith("?? ")]
        if args.base:
            changed = [l.strip() for l in run_git(args.repo, ["diff", "--name-only", args.base]).splitlines() if l.strip()]
            diff_text = run_git(args.repo, ["diff", "--unified=0", args.base])
        else:
            changed = [l.strip() for l in run_git(args.repo, ["diff", "--name-only", "HEAD"]).splitlines() if l.strip()]
            diff_text = run_git(args.repo, ["diff", "--unified=0", "HEAD"])
        all_touched = sorted(set(changed + untracked))
        report_summary["touched_files"] = all_touched

        for f in all_touched:
            if any(tok in f for tok in (".pnpm-store", ".pytest_cache/", "__pycache__/")):
                findings.append({"category": "repo_pollution", "detail": f"Stray cache/store path in repo: {f}"})

        if args.allow:
            outside = [f for f in all_touched if not path_allowed(f, args.allow)]
            if outside:
                findings.append({"category": "scope_creep", "detail": f"Modified outside --allow: {outside}"})

        for name, pat in DIFF_RED_FLAGS:
            m = pat.search(diff_text)
            if m:
                findings.append({"category": f"diff_{name}", "detail": m.group(0).strip()[:160]})

    if args.log:
        log_path = Path(args.log)
        if log_path.exists():
            txt = log_path.read_text(errors="replace")
            for name, pat in LOG_RED_FLAGS:
                m = pat.search(txt)
                if m:
                    findings.append({"category": f"log_{name}", "detail": m.group(0)[:160]})

    result = {
        "verdict": "CLEAN" if not findings else "NEEDS_REVIEW",
        "finding_count": len(findings),
        "findings": findings,
        **report_summary,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not findings else 2


if __name__ == "__main__":
    sys.exit(main())
