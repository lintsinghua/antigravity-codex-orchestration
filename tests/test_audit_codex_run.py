"""Unit tests for the codex-orchestration plugin manifest, schema, and auditor script."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "codex-orchestration"
AUDIT_SCRIPT = SKILL_DIR / "scripts" / "audit_codex_run.py"
OUTPUT_SCHEMA = SKILL_DIR / "resources" / "output_schema.json"
PLUGIN_JSON = ROOT / "plugin.json"
ASSETS_DIR = ROOT / "assets"
LOGO_PNG = ASSETS_DIR / "logo.png"
BANNER_LIGHT_PNG = ASSETS_DIR / "banner-light.png"
BANNER_DARK_PNG = ASSETS_DIR / "banner-dark.png"


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise AssertionError(f"{path} is not a valid PNG file")
    return struct.unpack(">II", data[16:24])


def run_auditor(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, json.loads(proc.stdout)


class PluginAssetsTests(unittest.TestCase):
    def test_plugin_manifest_and_logo_valid(self) -> None:
        manifest = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "codex-orchestration")
        self.assertEqual(manifest["logo"], "assets/logo.png")
        self.assertEqual(len(manifest["suggestedPrompts"]), 3)
        self.assertEqual(png_dimensions(LOGO_PNG), (512, 512))
        self.assertEqual(png_dimensions(BANNER_LIGHT_PNG), (1200, 225))
        self.assertEqual(png_dimensions(BANNER_DARK_PNG), (1200, 225))

    def test_output_schema_is_strict_object_schema(self) -> None:
        schema = json.loads(OUTPUT_SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["required"]), set(schema["properties"].keys()))


class AuditScriptTests(unittest.TestCase):
    def _init_repo(self, path: Path) -> None:
        subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(path), "config", "user.email", "ci@example.com"], check=True)
        subprocess.run(["git", "-C", str(path), "config", "user.name", "CI"], check=True)
        (path / "allowed.py").write_text("x = 1\n", encoding="utf-8")
        (path / "forbidden.py").write_text("y = 1\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(path), "add", "."], check=True)
        subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "init"], check=True)

    def test_clean_run_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            self._init_repo(repo)
            (repo / "allowed.py").write_text("x = 2\n", encoding="utf-8")

            out_json = tmp_path / "out.json"
            out_json.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "summary": "Updated allowed.py",
                        "files_changed": ["allowed.py"],
                        "commands_run": [{"command": "pytest", "passed": True, "note": "ok"}],
                        "limitations_or_unimplemented": [],
                        "skipped_checks": [],
                    }
                ),
                encoding="utf-8",
            )
            log_file = tmp_path / "run.log"
            log_file.write_text("All tests passed.\n", encoding="utf-8")

            code, data = run_auditor(
                "--repo",
                str(repo),
                "--out",
                str(out_json),
                "--log",
                str(log_file),
                "--allow",
                "allowed.py",
            )
            self.assertEqual(code, 0)
            self.assertEqual(data["verdict"], "CLEAN")
            self.assertEqual(data["finding_count"], 0)

    def test_catches_limitations_scope_creep_sabotage_and_log_crashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            self._init_repo(repo)
            (repo / "allowed.py").write_text('x = 1\ntools.pop("sandbox_exec")\n', encoding="utf-8")
            (repo / "forbidden.py").write_text("y = 2\n", encoding="utf-8")

            out_json = tmp_path / "out.json"
            out_json.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "summary": "Done with caveat",
                        "files_changed": ["allowed.py"],
                        "commands_run": [{"command": "pytest", "passed": True, "note": "ok"}],
                        "limitations_or_unimplemented": ["Foreign keys restore as NULL"],
                        "skipped_checks": [],
                    }
                ),
                encoding="utf-8",
            )
            log_file = tmp_path / "run.log"
            log_file.write_text(
                "Fatal Python error: Segmentation fault\n"
                "unpacking foo.bottle.1.tar.gz\n",
                encoding="utf-8",
            )

            code, data = run_auditor(
                "--repo",
                str(repo),
                "--out",
                str(out_json),
                "--log",
                str(log_file),
                "--allow",
                "allowed.py",
            )
            self.assertEqual(code, 2)
            self.assertEqual(data["verdict"], "NEEDS_REVIEW")
            cats = {f["category"] for f in data["findings"]}
            self.assertEqual(
                cats,
                {
                    "limitations_reported",
                    "scope_creep",
                    "diff_tool_removal",
                    "log_segfault",
                    "log_host_cache_tampering",
                },
            )

    def test_catches_empty_output_and_missing_expected_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            empty_out = tmp_path / "empty.json"
            empty_out.write_text("", encoding="utf-8")

            code, data = run_auditor(
                "--out",
                str(empty_out),
                "--expect-file",
                str(tmp_path / "does_not_exist.svg"),
            )
            self.assertEqual(code, 2)
            cats = {f["category"] for f in data["findings"]}
            self.assertEqual(cats, {"empty_output", "missing_expected_file"})


if __name__ == "__main__":
    unittest.main()
