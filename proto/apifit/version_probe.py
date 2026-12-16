"""Report source, installation and local wheel evidence independently."""

import json
import subprocess
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def _installed():
    try:
        package = distribution("apifit")
        if (
            Path(package.locate_file("apifit")).resolve() == Path(__file__).resolve().parent
            and Path(__file__).resolve().parent.parent.name == "proto"
        ):
            return None
        direct = json.loads(package.read_text("direct_url.json") or "{}")
        return {"version": package.version, "editable": direct.get("dir_info", {}).get("editable", False)}
    except PackageNotFoundError:
        return None


def _head(root):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=3, check=True
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _matches(wheel, source):
    modules = {f"apifit/{p.name}": p for p in source.glob("*.py")}
    try:
        with ZipFile(wheel) as archive:
            names = [n for n in archive.namelist() if n.startswith("apifit/") and n.endswith(".py")]
            return (
                len(names) == len(modules)
                and set(names) == set(modules)
                and all(
                    archive.getinfo(n).file_size == p.stat().st_size and archive.read(n) == p.read_bytes()
                    for n, p in modules.items()
                )
            )
    except (OSError, BadZipFile, RuntimeError):
        return False


def _wheel(folder, source):
    wheels = folder.glob("apifit-*.whl")
    wheel = max(wheels, key=lambda p: p.stat().st_mtime_ns, default=None)
    if wheel is None:
        return None
    facts = wheel.stat()
    return {
        "name": wheel.name,
        "bytes": facts.st_size,
        "mtime": facts.st_mtime,
        "matches": _matches(wheel, source),
    }


def _issues(version, installed, built):
    issues = []
    if version and installed and version != installed["version"]:
        issues.append("version_mismatch")
    if built and not built["matches"]:
        issues.append("build_content_differs")
    if version and built and built["name"].split("-")[1] != version:
        issues.append("build_version_mismatch")
    return issues


def probe(dist=None):
    """Report unknown facts explicitly when running outside a source checkout."""
    source = Path(__file__).resolve().parent
    root = source.parent.parent
    checkout = source.parent.name == "proto" and (root / "VERSION").is_file() and (root / ".git").exists()
    version = (root / "VERSION").read_text().strip() if checkout else None
    installed = _installed()
    built = _wheel(Path(dist) if dist else root / "dist", source) if checkout or dist else None
    return {
        "source": version,
        "head": _head(root) if checkout else None,
        "installed": installed,
        "built": built,
        "issues": _issues(version, installed, built),
    }
