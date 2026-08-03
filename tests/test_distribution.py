from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPOSITORY_ROOT / "plugins" / "sc-referee"
ENGINE_VERSION = "0.3.0"


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object in {path}")
    return value


class DistributionTests(unittest.TestCase):
    def test_host_manifests_describe_the_same_plugin(self) -> None:
        claude_plugin = read_json(PLUGIN_ROOT / ".claude-plugin" / "plugin.json")
        claude_marketplace = read_json(
            REPOSITORY_ROOT / ".claude-plugin" / "marketplace.json"
        )
        codex_plugin = read_json(PLUGIN_ROOT / ".codex-plugin" / "plugin.json")
        codex_marketplace = read_json(
            REPOSITORY_ROOT / ".agents" / "plugins" / "marketplace.json"
        )

        self.assertEqual(claude_plugin["name"], "sc-referee")
        self.assertEqual(claude_plugin["version"], ENGINE_VERSION)
        self.assertEqual(codex_plugin["name"], "sc-referee")
        self.assertTrue(str(codex_plugin["version"]).startswith(ENGINE_VERSION))

        for marketplace in (claude_marketplace, codex_marketplace):
            plugins = marketplace["plugins"]
            self.assertIsInstance(plugins, list)
            self.assertEqual(len(plugins), 1)
            self.assertEqual(plugins[0]["name"], "sc-referee")

        self.assertEqual(
            claude_marketplace["plugins"][0]["source"],
            "./plugins/sc-referee",
        )
        self.assertEqual(
            codex_marketplace["plugins"][0]["source"]["path"],
            "./plugins/sc-referee",
        )

    def test_runtime_manifest_binds_the_bundled_wheel(self) -> None:
        manifest = read_json(PLUGIN_ROOT / "assets" / "runtime-manifest.json")
        self.assertEqual(manifest["distribution"], "sc-referee")
        self.assertEqual(manifest["version"], ENGINE_VERSION)
        self.assertEqual(manifest["python_requires"], ">=3.11")
        self.assertEqual(
            manifest["source_commit"],
            "86792b4e3ee82ff2c3cc410f2e93eb9f675b4189",
        )

        wheel = PLUGIN_ROOT / "assets" / str(manifest["wheel"])
        actual = f"sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}"
        self.assertEqual(actual, manifest["wheel_sha256"])

        with zipfile.ZipFile(wheel) as archive:
            names = set(archive.namelist())
            metadata_name = next(
                name
                for name in names
                if name.endswith("sc_referee-0.3.0.dist-info/METADATA")
            )
            metadata = archive.read(metadata_name).decode("utf-8")
            self.assertIn("Version: 0.3.0\n", metadata)
            self.assertTrue(
                any(name.endswith("sequence_record_boundary.py") for name in names)
            )
            registry = archive.read(
                "sc_referee/resources/calculation-check-manifests-v12/registry.json"
            ).decode("utf-8")
            self.assertIn(
                "calculation-check:selected-sequence-record-boundary-v1",
                registry,
            )

    def test_bootstrap_check_verifies_without_installing(self) -> None:
        command = [
            sys.executable,
            str(PLUGIN_ROOT / "scripts" / "bootstrap_runtime.py"),
            "--check",
        ]
        result = subprocess.run(command, check=False, capture_output=True, text=True)
        if sys.version_info >= (3, 11):
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["bundle_status"], "verified")
            self.assertEqual(payload["version"], ENGINE_VERSION)
        else:
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires Python 3.11 or newer", result.stderr)

    def test_skills_use_the_verified_bootstrap(self) -> None:
        self.assertFalse((PLUGIN_ROOT / "skills" / "sc-referee").exists())
        for name in ("scientific-audit", "method-contract"):
            text = (PLUGIN_ROOT / "skills" / name / "SKILL.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("bootstrap_runtime.py --check", text)
            self.assertIn("`sc-referee` 0.3.0", text)
            self.assertNotIn("0.0.1", text)

    def test_readme_has_both_install_paths_and_first_use_boundary(self) -> None:
        text = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "/plugin marketplace add AlexanderJulianKing/sc-referee-skill", text
        )
        self.assertIn(
            "codex plugin marketplace add AlexanderJulianKing/sc-referee-skill", text
        )
        self.assertIn("third-party dependencies", text)
        self.assertIn("not executed", text)


if __name__ == "__main__":
    unittest.main()
