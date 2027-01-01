"""Smoke tests ensuring built apifit wheels include read_choice and uribus."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tomllib
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_WHEEL_MODULES = (
    "apifit/read_choice.py",
    "apifit/uribus.py",
)


def test_version_and_setuptools_layout_declare_required_modules() -> None:
    version_file = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == version_file
    assert pyproject["tool"]["setuptools"]["package-dir"] == {"": "proto"}
    assert "apifit" in pyproject["tool"]["setuptools"]["packages"]
    for rel in REQUIRED_WHEEL_MODULES:
        assert (ROOT / "proto" / rel).is_file(), f"missing source module proto/{rel}"


def test_built_wheel_contains_read_choice_and_uribus(tmp_path: Path) -> None:
    if (
        importlib.util.find_spec("setuptools") is None
        or importlib.util.find_spec("setuptools.build_meta") is None
    ):
        pytest.skip("setuptools.build_meta is not installed in this environment")
    result_file = tmp_path / "wheel-name.txt"
    script = (
        "import pathlib, setuptools.build_meta as bm; "
        f"pathlib.Path({str(result_file)!r}).write_text(bm.build_wheel({str(tmp_path)!r}), encoding='utf-8')"
    )
    subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    wheel_name = result_file.read_text(encoding="utf-8").strip()
    wheel_path = tmp_path / wheel_name
    assert wheel_path.is_file()
    with zipfile.ZipFile(wheel_path) as archive:
        names = set(archive.namelist())
    for rel in REQUIRED_WHEEL_MODULES:
        assert rel in names, f"{rel} missing from built wheel {wheel_name}"
