"""Build a static demo from the two release wheels, without modifying either."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "build/demo"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
NAME = "notebook-pdf-jupyterlite"


def verify(site: Path, kernel: Path, frontend: Path):
    # Check shipped files rather than relying on local import paths or metadata.
    manifest = json.loads((site / "jupyter-lite.json").read_text())[
        "jupyter-config-data"
    ]
    entries = {item["name"]: item for item in manifest["federated_extensions"]}
    for name in (NAME, "jupyterlite-pdf-exporter"):
        if name not in entries:
            raise RuntimeError(f"Missing extension {name}")
    prefix = f"share/jupyter/labextensions/{NAME}/"
    with zipfile.ZipFile(frontend) as wheel:
        files = {
            path.split(prefix)[1]: wheel.read(path)
            for path in wheel.namelist()
            if prefix in path and not path.endswith("/")
        }
    if entries[NAME]["load"] not in files:
        raise RuntimeError("The installed extension did not come from this wheel")
    for path, data in files.items():
        if (site / "extensions" / NAME / path).read_bytes() != data:
            raise RuntimeError(f"Frontend asset mismatch: {path}")
    directory = site / "static/pyodide-lock"
    lock = json.loads((directory / "pyodide-lock.json").read_text())
    spec = lock["packages"]["notebook-pdf"]
    if (
        spec["sha256"] != hashlib.sha256(kernel.read_bytes()).hexdigest()
        or (directory / spec["file_name"]).read_bytes() != kernel.read_bytes()
    ):
        raise RuntimeError("Pyodide wheel mismatch")
    print(f"Verified both {VERSION} wheels in {site}")


def main():
    kernel = ROOT / f"dist/notebook_pdf-{VERSION}-py3-none-any.whl"
    frontend = ROOT / f"dist/notebook_pdf_jupyterlite-{VERSION}-py3-none-any.whl"
    if not (kernel.is_file() and frontend.is_file()):
        raise RuntimeError("Build the coordinated wheels first (see JUPYTERLITE.md)")
    # Some versions of pyodide-lock split local wheel paths at spaces.
    with tempfile.TemporaryDirectory(prefix="au-lite-") as work:
        staging = Path(work)
        for file in (
            "jupyter_lite_config.json",
            "overrides.json",
            "pyodide-requirements.txt",
        ):
            shutil.copy2(HERE / file, staging)
        shutil.copytree(HERE / "content", staging / "content")
        wheels = staging / "wheels"
        wheels.mkdir()
        shutil.copy2(kernel, wheels)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "jupyterlite_core",
                "build",
                "--contents",
                "content",
                "--output-dir",
                "dist",
            ],
            cwd=staging,
            check=True,
        )
        output = staging / "dist"
        verify(output, kernel, frontend)
        # Keep older builds intact until the new site has passed verification.
        SITE.parent.mkdir(exist_ok=True)
        if SITE.exists():
            previous = Path(tempfile.mkdtemp(dir=SITE.parent, prefix="previous-demo-"))
            SITE.rename(previous / "site")
        shutil.move(output, SITE)
        print(f"Demo ready at {SITE}")


if __name__ == "__main__":
    main()
