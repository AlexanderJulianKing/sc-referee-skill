from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPOSITORY_ROOT / "plugins" / "sc-referee"
ENGINE_VERSION = "0.3.0"
PLUGIN_VERSION = "0.3.3"


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object in {path}")
    return value


def load_bootstrap_module() -> Any:
    path = PLUGIN_ROOT / "scripts" / "bootstrap_runtime.py"
    spec = importlib.util.spec_from_file_location("sc_referee_bootstrap_runtime", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
        self.assertEqual(claude_plugin["version"], PLUGIN_VERSION)
        self.assertEqual(codex_plugin["name"], "sc-referee")
        self.assertTrue(str(codex_plugin["version"]).startswith(PLUGIN_VERSION))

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
        self.assertEqual(claude_marketplace["metadata"]["version"], PLUGIN_VERSION)
        self.assertEqual(claude_marketplace["plugins"][0]["version"], PLUGIN_VERSION)

    def test_runtime_manifest_binds_the_bundled_wheel(self) -> None:
        manifest = read_json(PLUGIN_ROOT / "assets" / "runtime-manifest.json")
        self.assertEqual(manifest["distribution"], "sc-referee")
        self.assertEqual(manifest["version"], ENGINE_VERSION)
        self.assertEqual(manifest["python_requires"], ">=3.11")
        self.assertEqual(
            manifest["source_commit"],
            "bcb0b44a9244fbadfa5f85d35644542c487b1a39",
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
            self.assertIn(
                "sc_referee/calculation_checks/feature_identifier_identity.py",
                names,
            )
            self.assertIn(
                "sc_referee/detectors/feature_identifier_identity.py",
                names,
            )
            self.assertIn("sc_referee/scientific_requirement_contract.py", names)
            self.assertIn("sc_referee/review_case.py", names)
            self.assertIn("sc_referee/detectors/method_conflict_finding.py", names)
            self.assertIn("sc_referee/detectors/method_conflict_qualification.py", names)
            self.assertIn("sc_referee/dependence_core.py", names)
            self.assertIn("sc_referee/dependence_adapters.py", names)
            self.assertIn("sc_referee/capability_maturity_ledger.py", names)
            registry = archive.read(
                "sc_referee/resources/calculation-check-manifests-v13/registry.json"
            ).decode("utf-8")
            self.assertIn(
                "calculation-check:selected-sequence-record-boundary-v1",
                registry,
            )
            self.assertIn(
                "calculation-check:selected-feature-identifier-identity-v1",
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

    def test_bootstrap_prefers_native_venv_layout(self) -> None:
        bootstrap = load_bootstrap_module()
        with mock.patch.object(bootstrap.os, "name", "posix"):
            self.assertEqual(bootstrap._venv_symlink_modes(), (True, False))
        with mock.patch.object(bootstrap.os, "name", "nt"):
            self.assertEqual(bootstrap._venv_symlink_modes(), (False, True))

    def test_bootstrap_retries_with_alternate_venv_layout(self) -> None:
        bootstrap = load_bootstrap_module()
        attempted_modes: list[bool] = []

        class FakeEnvBuilder:
            def __init__(self, *, symlinks: bool, **_: Any) -> None:
                self.symlinks = symlinks

            def create(self, runtime: Path) -> None:
                attempted_modes.append(self.symlinks)
                if len(attempted_modes) == 1:
                    (runtime / "partial").write_text("incomplete", encoding="utf-8")
                    raise OSError("first layout is unavailable")
                self.assert_clean_retry(runtime)

            @staticmethod
            def assert_clean_retry(runtime: Path) -> None:
                if (runtime / "partial").exists():
                    raise AssertionError("partial first attempt was not removed")

        with tempfile.TemporaryDirectory() as temporary:
            runtime = Path(temporary) / "runtime"
            runtime.mkdir()
            with (
                mock.patch.object(
                    bootstrap, "_venv_symlink_modes", return_value=(True, False)
                ),
                mock.patch.object(bootstrap.venv, "EnvBuilder", FakeEnvBuilder),
            ):
                bootstrap._create_virtual_environment(runtime)

        self.assertEqual(attempted_modes, [True, False])

    def test_skills_use_the_verified_bootstrap(self) -> None:
        self.assertFalse((PLUGIN_ROOT / "skills" / "sc-referee").exists())
        for name in ("scientific-audit", "method-contract"):
            text = (PLUGIN_ROOT / "skills" / name / "SKILL.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("bootstrap_runtime.py --check", text)
            self.assertIn("`sc-referee` 0.3.0", text)
            self.assertNotIn("0.0.1", text)

        audit_text = (
            PLUGIN_ROOT / "skills" / "scientific-audit" / "SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "Do not run a general audit as a substitute for the missing artifact",
            audit_text,
        )
        self.assertIn("feature_identifier_identity_requirement", audit_text)
        self.assertIn("experimental evaluation candidate, never a", audit_text)
        self.assertIn("--method-contract-lock", audit_text)
        method_text = (
            PLUGIN_ROOT / "skills" / "method-contract" / "SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("scientific_check_requirement_v1", method_text)
        self.assertIn("automatically answers only the one matching", method_text)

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
