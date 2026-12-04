---
name: codex-orchestration
description: >-
  Use whenever the user asks to delegate coding, refactoring, review, scripting,
  or asset-generation work to the local `codex` CLI (`codex exec`). Enforces
  invocation hygiene, structured output auditing, anti-sabotage diff review, and
  cost-effective tiered verification across any repository or task type.
---

# Codex CLI Orchestration & Verification Guardrails

Follow this procedure whenever delegating work to local `codex exec`. Keep your verification proportional to risk so you catch real defects without wasting tokens or time.

## 1. Brief & Invocation Contract

Every `codex exec` worker starts cold with zero parent-conversation context. Always write the prompt to a temp `.md` file and include four explicit sections:
1. **Owns**: exact files/directories it may create or edit.
2. **Must Not Touch**: forbidden paths, external contracts, and git rules (e.g., no `git push`).
3. **Known Paths & Gotchas**: exact verified file paths, runtime/venv locations, and repo conventions (prevents path guessing and host-cache rummaging).
4. **Done & Self-Check Commands**: exact lint/format and targeted test commands Codex must run before exiting.

Standard invocation pattern:

```bash
codex exec \
  [-m <model>] \
  -c 'model_reasoning_effort="<low|medium|high|xhigh>"' \
  [--disable hooks] \
  -s workspace-write \
  -C <workdir> \
  --output-schema <skill_dir>/resources/output_schema.json \
  -o <out.json> \
  - < <prompt.md>
```

Schema file: [resources/output_schema.json](./resources/output_schema.json) (`<skill_dir>` is the directory containing this `SKILL.md`).

- **Model & effort sizing**: Respect the user's configured default Codex CLI model unless they explicitly specify `-m <model>` (or service-tier flags supported by their installed CLI). Reserve highest reasoning effort (`high` / `xhigh` / `max` depending on model support) for complex architecture or multi-file refactors; use `low` or `medium` for small fixes, styling, docs, or tests.
- **Reuse context on rework**: Omit `--ephemeral` on coding tasks so review fixes can run `codex exec resume <session_id>` instead of cold-starting; keep `--ephemeral` for one-off reviews or asset generation.
- **Parallelism**: For 2+ concurrent authors on one repo, read [references/parallel_worktrees.md](./references/parallel_worktrees.md) first.

## 2. Post-Run Audit (Never Trust `exit 0` Alone)

Immediately after each Codex run finishes, execute the zero-token auditor ([scripts/audit_codex_run.py](./scripts/audit_codex_run.py)) before reading long logs:

```bash
python3 <skill_dir>/scripts/audit_codex_run.py \
  --repo <workdir> --out <out.json> --log <task_log> --allow <path1> [--allow <path2> ...]
```

Then inspect `git diff` directly. Immediately reject, rework (`codex exec resume`), or **take over yourself** if you detect:
- **Silent refusal / false success**: `status != "completed"`, 0-byte `-o`, missing expected files, copyright/safety refusal exiting `0`, or interactive questions emitted in headless mode.
- **Covert emasculation / soft degradation**: unrequested safety vetoes, disabled UI controls, fabricated backend error strings, stripped tools (`tools.pop(...)`), or unapproved compromises buried in `limitations_or_unimplemented` (never silently accept dropped functionality).
- **Scope creep & pollution**: edits outside `--allow`, dead-code-driven pollution of live types, stray repo caches, or unasked host-OS cache tampering (e.g., unpacking system package caches).
- **Stop-and-takeover rule**: If Codex hits a server-side safety/cybersecurity classifier block, refuses a legitimate requirement twice, or fails the same fix across 2 rework passes, stop delegating and implement it yourself.

## 3. Cost-Effective Tiered Verification

- **Per-worker (fast)**: Rely on Codex's self-check commands + `audit_codex_run.py` + focused `git diff` review. Do NOT run full test suites after every single worker.
- **Integrated final gate (run ONCE after merging/finishing)**:
  - Run repo linter/formatter/type-check on all touched & newly created files + `git diff --check`.
  - Run ONE full relevant regression pass. Any failure or timeout in touched modules MUST be root-caused and fixed (never "rerun once and ship"). Unrelated host-prerequisite skips (e.g., Docker stopped, missing OS libs) should be reported honestly without hacking host libraries.
- **Conditional heavy checks (skip if not triggered)**:
  - *Visible UI / visual outputs changed*: Visually inspect only the 1–2 affected views/outputs via real render/screenshot (switch theme/locale only if changed).
  - *Config / env-var parsing changed*: Re-run targeted config tests with non-default env vars to verify isolation from host `.env`.
  - *Explicit quantitative targets (perf/size/scale)*: Spot-check at realistic scale, not tiny toy fixtures.
  - *Zero-cost external contract freeze*: Never change existing public APIs, production image/package names, deployment entrypoints, CI release targets, or backward compatibility without explicit user approval.

## 4. Things That Will Bite

- **Sandbox & flag compatibility**: Check `codex exec --help` once per environment if unsure — newer CLI versions reject removed flags (e.g., `--full-auto` under `codex exec`); prefer `-s workspace-write` (or `-s danger-full-access` when worktrees need external `.venv`/symlinks).
- **`workspace-write` blocks** localhost port binding (`listen EPERM` for Playwright/Vite), Docker sockets, and writes outside workdir (e.g., global package-manager stores). Expect those checks to be skipped inside Codex and run them yourself in the final gate.
- **Post-test hang**: If task logs show commands/tests finished yet the process stays silent >2 minutes (or `-o` stays 0 bytes), kill the task and verify the working tree directly.
- **No native raster image generation**: Do not delegate raster art/diagrams expecting native image-gen from `codex exec`; use a dedicated image-generation tool instead.
- **Inline shell prompts break on backticks**: Always pipe prompts via `- < prompt.md`.
