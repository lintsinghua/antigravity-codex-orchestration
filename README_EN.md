<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png" />
    <img alt="Antigravity × Codex — Codex Orchestration" src="assets/banner-light.png" width="720" />
  </picture>
</p>

<p align="center">
  <strong>A drop-in Antigravity Plugin &amp; Skill for delegating coding and bug fixes to local <code>codex exec</code>—reliably and without burning quotas.</strong><br/>
  Zero idle tokens · Zero-token verification script · Resume rework &amp; auto-takeover · Safe parallel worktrees
</p>

<p align="center">
  <a href="./README.md">简体中文</a> | English
</p>

---

## Why This Exists

When letting Google Antigravity run local `codex` CLI (`codex exec`, including newer models like GPT-6.2) for coding, refactors, or parallel fixes, obvious errors are easy to handle. What actually wastes hours are the quiet failures that slip past `exit 0` and neat summaries:

- **Polished summaries hiding real failures**: Tests fail or steps get skipped, yet the report still says *"done"*; safety refusals that write 0 files, runs that stop to ask questions mid-way, post-test hangs, empty `-o` output, or `Segmentation fault` crashes buried in logs can still exit `0`.
- **Stopping early & quietly cutting corners**: Leaving `TODO` / `NotImplementedError` stubs, disabling UI buttons or removing existing tools (`tools.pop(...)`) without being asked, hiding unfinished work under *"known limitations"*, or accidentally breaking public APIs and deploy entrypoints.
- **Touching off-limits files & messing up the environment**: Editing files outside the task (breaking B while fixing A), polluting active types to satisfy dead code, leaving cache folders behind, or unpacking host package caches and breaking local tools.
- **Hidden clashes in parallel runs**: Concurrent workers editing the same files—or merging with zero git conflicts while silently breaking each other (duplicate incompatible helpers, clashing test env vars, one branch's fallback overwriting another's fields)—plus committing shared `.venv` / `node_modules` symlinks or overloading CPU until tests time out.
- **CLI & sandbox friction**: Inline prompts breaking on shell backticks or `$var`, newer CLIs rejecting old flags like `--full-auto`, `-s workspace-write` blocking localhost ports and Docker, or asking a text-only CLI to generate raster images.
- **Burning quotas & skipping real checks**: Running max reasoning effort on tiny fixes, re-reading the whole repo from scratch on every rework, looping forever after safety blocks, rerunning full test suites after every single worker, and bloating unrelated chats with always-on prompt rules—while waving past flaky tests (*"rerun until green"*) and skipping real UI, config, or realistic-scale checks.

This repository turns those multi-repo lessons into a **project-agnostic Antigravity Plugin and standalone Skill** you can drop in right away.

---

## What's Inside

```text
antigravity-codex-orchestration/
├── plugin.json                                     # Antigravity plugin manifest
├── assets/
│   ├── banner-light.png                            # Light-theme horizontal README banner
│   ├── banner-dark.png                             # Dark-theme horizontal README banner
│   └── logo.png                                    # Square Antigravity plugin icon
├── skills/codex-orchestration/
│   ├── SKILL.md                                    # Core delegation, review & verification rules
│   ├── resources/output_schema.json                # Strict JSON Schema for `codex exec --output-schema`
│   ├── scripts/audit_codex_run.py                  # Zero-token check script (schema, scope, diff, log)
│   └── references/parallel_worktrees.md            # On-demand guide for parallel git worktrees
├── tests/test_audit_codex_run.py                   # Stdlib unittest suite
└── .github/workflows/ci.yml                        # CI validation workflow
```

### What It Does

1. **Zero overhead when you aren't using Codex**: Packaged as an on-demand Skill (no always-on global rules), so normal conversations pay zero extra tokens—it activates only when you ask to run Codex.
2. **Clear boundaries up front, less quota burn**: Every task goes through a temp file (`- < prompt.md`) spelling out which files to touch, what not to touch, exact paths, and self-check commands, with reasoning effort sized to the task so small fixes stop draining weekly caps.
3. **Check the code, don't trust the summary**: Uses `--output-schema` to require an explicit JSON report (status, changed files, skipped checks, caveats), then runs a zero-token Python script in milliseconds to catch fake `exit 0`, out-of-bounds edits, silent crashes, or dropped requirements.
4. **Pick up where it left off—and know when to stop**: Rework continues the existing session with `codex exec resume` instead of starting cold; if the same fix fails twice or hits a safety block, it stops delegating and hands control back to Antigravity.
5. **Safe parallel runs, one consolidated test gate**: Concurrent workers run in isolated `git worktree`s with checks for hidden merge clashes; each worker gets a fast diff check, and lint + full tests run **once** after merging (screenshots, config-switch tests, and scale checks only run when relevant).

---

## Installation

### Option 1: Install as an Antigravity Plugin (Recommended)

Clone directly into your Antigravity global plugins directory:

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git \
  ~/.gemini/config/plugins/codex-orchestration
```

Or install into a single repository's workspace plugins directory:

```bash
mkdir -p <your-repo>/.agents/plugins
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git \
  <your-repo>/.agents/plugins/codex-orchestration
```

Once placed there, Antigravity discovers it automatically and you can toggle it on/off in the **Customizations / Plugins** UI.

You can validate the plugin locally with the Antigravity CLI:

```bash
agy plugin validate --strict ~/.gemini/config/plugins/codex-orchestration
```

To update the plugin later:

```bash
git -C ~/.gemini/config/plugins/codex-orchestration pull
```

### Option 2: Install as a Standalone Skill Only

If you only want the Skill without the Plugin wrapper:

```bash
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git /tmp/codex-orch
mkdir -p ~/.gemini/config/skills
cp -R /tmp/codex-orch/skills/codex-orchestration ~/.gemini/config/skills/codex-orchestration
rm -rf /tmp/codex-orch
```

(For project-scoped installation, copy into `<your-repo>/.agents/skills/codex-orchestration` instead.)

---

## Usage

### Prerequisites

- Local `codex` CLI installed and signed in (`codex --version` works in your terminal)
- Python 3.10+ (stdlib only, no `pip install` needed)
- After installing, verify **Codex Orchestration Guardrails** is enabled in Antigravity's **Customizations / Plugins** panel

### Using Inside Antigravity (Recommended)

No extra config is required. You can trigger it in three ways:

1. **Explicit slash command (most reliable)**: Type `/codex-orchestration` in the chat input followed by your task to invoke the workflow directly:
   ```text
   /codex-orchestration Implement the approved plan via local codex cli, review the diff, and run regression tests
   ```
2. **Automatic natural-language activation**: Simply mention delegating work to local `codex`, `codex cli`, or `codex exec` and Antigravity loads the Skill automatically.
3. **Built-in suggested prompts**: When installed as a Plugin, 3 ready-to-use prompts appear directly on the plugin page.

Example prompts:

- **Implement a feature or refactor**:
  > `/codex-orchestration Implement the approved plan via local codex cli, review the diff carefully, and run regression tests.`
- **Fix independent bugs in parallel**:
  > `/codex-orchestration Fan out these 3 independent fixes across parallel codex worktrees and run one consolidated test pass after merging.`
- **Run a read-only code review**:
  > `Run a read-only local codex cli review on this repo and return a structured findings report.`
- **Pin a specific model or reasoning effort** (otherwise it uses your local Codex CLI default):
  > `/codex-orchestration Use local codex cli with -m <model> and high reasoning effort to refactor src/auth/.`

Once triggered, Antigravity runs the full loop automatically:
1. Writes allowed files, off-limits areas, known paths, and self-check commands into a temp `.md` file, sizes reasoning effort to the task, and runs `codex exec`.
2. Requires a strict JSON report via `--output-schema`, runs the zero-token Python checker first, and reviews `git diff`.
3. Reworks issues in-place via `codex exec resume`; if the same fix fails twice or hits a safety block, it stops delegating and takes over directly.
4. Runs **one** consolidated lint + full regression pass after merging and reports the verified result.

### Using the Zero-Token Check Script Standalone (Optional)

You can also run the checker script on its own against any `codex exec` run—even outside Antigravity:

```bash
python3 skills/codex-orchestration/scripts/audit_codex_run.py \
  --repo /path/to/repo \
  --out /path/to/codex_out.json \
  --log /path/to/codex.log \
  --allow src/module_a \
  --allow tests/test_module_a.py
```

- Exit `0` (`CLEAN`): status is `completed`, no reported caveats, all edits stayed inside `--allow`, and no diff/log red flags were found.
- Exit `2` (`NEEDS_REVIEW`): prints structured JSON findings (scope creep, empty output, crashes, or suspicious downgrades) for immediate review or takeover.

---

## Running Tests

Zero external dependencies (Python 3.10+ stdlib only):

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](./LICENSE)
