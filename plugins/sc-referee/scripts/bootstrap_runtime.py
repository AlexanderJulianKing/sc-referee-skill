#!/usr/bin/env python3
"""Install the bundled sc-referee wheel into an isolated, content-bound runtime."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path
from typing import Any

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_REQUIRED_MANIFEST_KEYS = {
    "distribution",
    "python_requires",
    "schema_version",
    "source_commit",
    "source_repository",
    "version",
    "wheel",
    "wheel_sha256",
}


class BootstrapError(RuntimeError):
    """Raised when the bundled runtime cannot be verified or installed safely."""


def _canonical_json(value: dict[str, Any]) -> str:
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def _load_manifest(plugin_root: Path) -> tuple[dict[str, str], Path]:
    manifest_path = plugin_root / "assets" / "runtime-manifest.json"
    try:
        value = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BootstrapError(
            f"Runtime manifest is unavailable or invalid: {manifest_path}"
        ) from error
    if not isinstance(value, dict) or set(value) != _REQUIRED_MANIFEST_KEYS:
        raise BootstrapError("Runtime manifest has an unexpected shape.")
    if not all(isinstance(item, str) and item for item in value.values()):
        raise BootstrapError("Runtime manifest values must be nonempty strings.")
    manifest = {str(key): str(item) for key, item in value.items()}
    if manifest["schema_version"] != "1.0.0":
        raise BootstrapError("Unsupported runtime-manifest version.")
    if manifest["distribution"] != "sc-referee" or manifest["version"] != "0.3.0":
        raise BootstrapError("Unexpected bundled distribution identity.")
    if manifest["python_requires"] != ">=3.11" or sys.version_info < (3, 11):
        raise BootstrapError(
            f"sc-referee requires Python 3.11 or newer; found {platform.python_version()}."
        )
    if not _DIGEST.fullmatch(manifest["wheel_sha256"]):
        raise BootstrapError("Runtime manifest contains an invalid wheel digest.")
    wheel_name = manifest["wheel"]
    if Path(wheel_name).name != wheel_name or not wheel_name.endswith(".whl"):
        raise BootstrapError("Runtime manifest contains an unsafe wheel path.")
    wheel = plugin_root / "assets" / wheel_name
    if not wheel.is_file() or wheel.is_symlink():
        raise BootstrapError(f"Bundled runtime wheel is unavailable: {wheel}")
    actual_digest = f"sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}"
    if actual_digest != manifest["wheel_sha256"]:
        raise BootstrapError(
            "Bundled runtime wheel digest does not match its manifest."
        )
    return manifest, wheel


def _runtime_root(argument: Path | None) -> Path:
    if argument is not None:
        return argument.expanduser().resolve()
    override = os.environ.get("SC_REFEREE_SKILL_RUNTIME_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".cache" / "sc-referee-skill").resolve()


def _runtime_path(root: Path, manifest: dict[str, str], profile: str) -> Path:
    digest = manifest["wheel_sha256"].removeprefix("sha256:")[:12]
    interpreter = (
        sys.implementation.cache_tag
        or f"python-{sys.version_info.major}.{sys.version_info.minor}"
    )
    platform_tag = "-".join(
        part.casefold().replace(" ", "-")
        for part in (interpreter, platform.system(), platform.machine())
        if part
    )
    return root / f"{manifest['version']}-{digest}" / platform_tag / profile


def _runtime_executable(runtime: Path) -> Path:
    if os.name == "nt":
        return runtime / "Scripts" / "sc-referee.exe"
    return runtime / "bin" / "sc-referee"


def _runtime_python(runtime: Path) -> Path:
    if os.name == "nt":
        return runtime / "Scripts" / "python.exe"
    return runtime / "bin" / "python"


def _expected_receipt(manifest: dict[str, str], profile: str) -> dict[str, Any]:
    return {
        "distribution": manifest["distribution"],
        "install_profile": profile,
        "python": platform.python_version(),
        "runtime_schema_version": "1.0.0",
        "source_commit": manifest["source_commit"],
        "version": manifest["version"],
        "wheel_sha256": manifest["wheel_sha256"],
    }


def _probe(executable: Path, expected_version: str) -> None:
    if not executable.is_file() or executable.is_symlink():
        raise BootstrapError(
            f"Installed sc-referee executable is unavailable: {executable}"
        )
    result = subprocess.run(
        [str(executable), "version"],
        check=False,
        capture_output=True,
        text=True,
    )
    combined = f"{result.stdout}\n{result.stderr}"
    if result.returncode != 0 or expected_version not in combined:
        raise BootstrapError("Installed sc-referee runtime failed its version probe.")


def _existing_runtime_is_current(
    runtime: Path,
    manifest: dict[str, str],
    profile: str,
) -> bool:
    receipt_path = runtime / "sc-referee-install-receipt.json"
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if receipt != _expected_receipt(manifest, profile):
        return False
    try:
        _probe(_runtime_executable(runtime), manifest["version"])
    except BootstrapError:
        return False
    return True


def _venv_symlink_modes() -> tuple[bool, bool]:
    """Return the native venv layout first, then its portability fallback."""

    native_mode = os.name != "nt"
    return native_mode, not native_mode


def _reset_empty_runtime(runtime: Path) -> None:
    if runtime.is_symlink():
        raise BootstrapError(
            f"Refusing to replace a symlink at the runtime path: {runtime}"
        )
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir()


def _create_virtual_environment(runtime: Path) -> None:
    """Create a venv using the host-native layout with one safe fallback.

    POSIX Python distributions managed by tools such as uv and pyenv are often not
    relocatable when copied, while Windows normally requires copy mode unless the
    user has symlink privileges. Try the platform-native layout first and rebuild
    the empty runtime once with the alternate layout if venv creation fails.
    """

    failures: list[str] = []
    for attempt, symlinks in enumerate(_venv_symlink_modes()):
        if attempt:
            _reset_empty_runtime(runtime)
        mode = "symlink" if symlinks else "copy"
        try:
            venv.EnvBuilder(
                with_pip=True,
                clear=False,
                symlinks=symlinks,
            ).create(runtime)
            return
        except (OSError, subprocess.CalledProcessError) as error:
            failures.append(f"{mode} mode: {error}")
    detail = "; ".join(failures)
    raise BootstrapError(
        "Could not create an isolated Python environment in either supported "
        f"venv layout ({detail})."
    )


def _install_runtime(
    runtime: Path,
    wheel: Path,
    manifest: dict[str, str],
    profile: str,
) -> Path:
    if runtime.exists() or runtime.is_symlink():
        if _existing_runtime_is_current(runtime, manifest, profile):
            return _runtime_executable(runtime)
        raise BootstrapError(
            "A nonmatching runtime already occupies the content-bound install path. "
            "Set SC_REFEREE_SKILL_RUNTIME_ROOT to a new empty directory and retry."
        )
    runtime.parent.mkdir(parents=True, exist_ok=True)
    runtime.mkdir()
    created = True
    try:
        _create_virtual_environment(runtime)
        python = _runtime_python(runtime)
        requirement = str(wheel)
        if profile == "single-cell-recompute":
            requirement = f"{wheel}[single-cell-recompute]"
        environment = dict(os.environ)
        environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-input",
                requirement,
            ],
            check=True,
            env=environment,
        )
        executable = _runtime_executable(runtime)
        _probe(executable, manifest["version"])
        receipt = _expected_receipt(manifest, profile)
        (runtime / "sc-referee-install-receipt.json").write_text(
            _canonical_json(receipt),
            encoding="utf-8",
        )
        created = False
        return executable
    except (OSError, subprocess.CalledProcessError) as error:
        raise BootstrapError(
            f"Could not install the bundled sc-referee runtime: {error}"
        ) from error
    finally:
        if created and runtime.exists() and not runtime.is_symlink():
            shutil.rmtree(runtime)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify or install the bundled sc-referee runtime in an isolated cache."
    )
    parser.add_argument(
        "--plugin-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Plugin root containing assets/runtime-manifest.json.",
    )
    parser.add_argument(
        "--runtime-root",
        type=Path,
        help="Override the user-cache runtime root.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify the bundled artifact without creating or installing a runtime.",
    )
    parser.add_argument(
        "--with-single-cell-recompute",
        action="store_true",
        help="Install the separately optional single-cell recomputation dependencies.",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    try:
        plugin_root = args.plugin_root.expanduser().resolve()
        manifest, wheel = _load_manifest(plugin_root)
        profile = "single-cell-recompute" if args.with_single_cell_recompute else "core"
        runtime = _runtime_path(_runtime_root(args.runtime_root), manifest, profile)
        if args.check:
            print(
                json.dumps(
                    {
                        "bundle_status": "verified",
                        "install_profile": profile,
                        "runtime_path": str(runtime),
                        "source_commit": manifest["source_commit"],
                        "version": manifest["version"],
                        "wheel_sha256": manifest["wheel_sha256"],
                    },
                    sort_keys=True,
                )
            )
            return 0
        executable = _install_runtime(runtime, wheel, manifest, profile)
        print(executable)
        return 0
    except BootstrapError as error:
        print(f"sc-referee bootstrap failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
