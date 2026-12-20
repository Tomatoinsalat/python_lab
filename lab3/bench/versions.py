from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

LAB3_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB3_ROOT.parent
VERSIONS_DIR = LAB3_ROOT / ".versions"
RESULTS_DIR = LAB3_ROOT / "bench" / "results"
FIGURES_DIR = LAB3_ROOT / "bench" / "figures"
DATA_DIR = LAB3_ROOT / "data"
RUNNER_PATH = LAB3_ROOT / "bench" / "runner.py"
LAB2_DATA_DIR = REPO_ROOT / "lab2" / "data"
GENERATOR_SCRIPT = LAB2_DATA_DIR / "generate_measurements.py"
CHECK_SCRIPT = LAB2_DATA_DIR / "check.py"


@dataclass(frozen=True)
class VersionSpec:
    name: str
    commit: str
    archive_path: str
    mode: str  # "script" or "module"
    target: str  # relative path (script) or module name (module)
    pythonpath_rel: str | None  # relative to extracted version root
    description: str


VERSIONS: list[VersionSpec] = [
    VersionSpec(
        name="v1-dict",
        commit="b3227cd",
        archive_path="lab1/src/main.py",
        mode="script",
        target="lab1/src/main.py",
        pythonpath_rel=None,
        description="ЛР №1: построчное чтение rb, словарь со списком [min, sum, max, count]",
    ),
    VersionSpec(
        name="v2-class",
        commit="4cb2687",
        archive_path="lab2/src/lab2",
        mode="module",
        target="lab2.main",
        pythonpath_rel="lab2/src",
        description="ЛР №2 v0: класс StationStats без __slots__",
    ),
    VersionSpec(
        name="v3-slots",
        commit="9346009",
        archive_path="lab2/src/lab2",
        mode="module",
        target="lab2.main",
        pythonpath_rel="lab2/src",
        description="ЛР №2 v1: __slots__, stations.get, локальный float, буфер 4 МБ, stdout.write",
    ),
    VersionSpec(
        name="v4-tempmap",
        commit="36fa5bf",
        archive_path="lab2/src/lab2",
        mode="module",
        target="lab2.main",
        pythonpath_rel="lab2/src",
        description="ЛР №2 v2: словарь температур temp_map вместо float()",
    ),
    VersionSpec(
        name="v5-chunks",
        commit="a03213f",
        archive_path="lab2/src/lab2",
        mode="module",
        target="lab2.main",
        pythonpath_rel="lab2/src",
        description="ЛР №2 v3 (tag lab2): чанки 8 МБ, temp_map, бакеты + from_values + merge",
    ),
]

VERSION_BY_NAME: dict[str, VersionSpec] = {v.name: v for v in VERSIONS}
VERSION_ORDER: list[str] = [v.name for v in VERSIONS]


def find_git() -> str:
    git_cmd = shutil.which("git")
    if git_cmd:
        return git_cmd
    fallback = Path(r"C:\Program Files\Git\cmd\git.exe")
    if fallback.exists():
        return str(fallback)
    raise RuntimeError("git executable not found on PATH or at C:\\Program Files\\Git\\cmd\\git.exe")


def make_utf8_env(extra_pythonpath: str | Path | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if extra_pythonpath is not None:
        p = str(extra_pythonpath)
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{p}{os.pathsep}{existing}" if existing else p
    return env


def ensure_version(spec: VersionSpec, force: bool = False) -> Path:
    dest = VERSIONS_DIR / spec.name
    marker = dest / ".commit"
    if not force and marker.exists() and marker.read_text(encoding="utf-8").strip() == spec.commit:
        return dest

    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    git_cmd = find_git()
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        zip_path = Path(tmp.name)
    try:
        subprocess.run(
            [
                git_cmd,
                "-C",
                str(REPO_ROOT),
                "archive",
                "--format=zip",
                "-o",
                str(zip_path),
                spec.commit,
                spec.archive_path,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(dest)
    finally:
        if zip_path.exists():
            zip_path.unlink()

    marker.write_text(spec.commit, encoding="utf-8")
    return dest


def ensure_versions(force: bool = False) -> dict[str, Path]:
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    return {spec.name: ensure_version(spec, force=force) for spec in VERSIONS}


def version_exec_spec(spec: VersionSpec) -> tuple[str, str, Path | None]:
    """Return (mode, target, pythonpath) for executing an unmodified git-archived version."""
    dest = ensure_version(spec)
    if spec.mode == "script":
        return "script", str(dest / spec.target), None
    pypath = dest / spec.pythonpath_rel if spec.pythonpath_rel else dest
    return "module", spec.target, pypath
