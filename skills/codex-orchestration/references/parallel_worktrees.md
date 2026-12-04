# Parallel Codex Worktree Guide

Read this file only when launching 2+ concurrent `codex exec` authors on the same Git repository.

## 1. Design Out Collisions Before Starting
- **Two workers editing the same file is a design failure, not a merge task.** Partition ownership cleanly by directory/module BEFORE launching any worker.
- **Never retrofit parallelism**: Never launch a second author alongside an already-running unbounded worker.
- **Prefer isolated `git worktree`s** for concurrent authors; shared working tree is safe only for `read-only` review workers or strictly non-overlapping standalone files.

## 2. Worktree Setup Checklist
1. Create branches from the target base without tracking remote (`git worktree add -b tmp/<task> <wt_dir> <base>`).
2. If the repo uses shared local dependencies (e.g., `node_modules` symlink or main-repo `.venv`):
   - Add any symlinked dependency paths to the worktree's `.git/info/exclude` so Codex cannot accidentally commit them.
   - Note that `-s workspace-write` blocks accessing files outside the worktree (such as main repo `.venv` or symlinked `node_modules`), so worktrees that need them require `-s danger-full-access`.
3. Cap host concurrency (typically 3–5 concurrent heavy workers) so parallel test suites do not starve CPU and trigger spurious timeouts.

## 3. Merge & Reconciliation Gate
1. Run `scripts/audit_codex_run.py` on each worktree BEFORE cherry-picking/merging.
2. When resolving merge conflicts between two Codex workers, check for **semantic traps**, not just syntax:
   - Duplicate utility files with incompatible APIs (e.g., two workers creating the same helper module).
   - Conflicting constants/env names monkeypatched in tests.
   - Trailing catch-all blocks from Worker A silently overwriting fields populated earlier by Worker B.
3. Clean up all temporary worktrees (`git worktree remove`) and temp branches after integration, and run ONE consolidated lint/format + full regression gate on the integrated branch.
