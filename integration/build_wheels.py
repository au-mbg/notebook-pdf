"""Build both wheels from a checked-out repository and verify their versions."""

import hashlib
import json
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

from packaging.version import Version

root = Path(__file__).resolve().parents[1]
frontend = root / "frontend"
dist = root / "dist"


def run(*args, cwd=root):
    subprocess.run(args, cwd=cwd, check=True)


def version(project):
    return tomllib.loads((project / "pyproject.toml").read_text())["project"]["version"]


release = version(root)
js = json.loads((frontend / "package.json").read_text())
if release != version(frontend) or Version(js["version"]) != Version(release):
    raise SystemExit("Align the kernel, frontend wheel and JavaScript versions first")

run("npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", cwd=frontend)
run("npm", "run", "build", cwd=frontend)
run(
    "node",
    "--experimental-default-type=module",
    "--test",
    "test/filter.test.mjs",
    cwd=frontend,
)
# Jupyter Builder walks up to the parent project's npm dependencies. A local
# module directory prevents the builder from running a separate yarn install.
test = frontend / "test"
(test / "node_modules").mkdir(exist_ok=True)
run(sys.executable, "../build.py", cwd=test)

hashes = []
for project, name in [(root, "notebook_pdf"), (frontend, "notebook_pdf_jupyterlite")]:
    run("uv", "build", "--wheel", "--out-dir", dist, cwd=project)
    wheel = dist / f"{name}-{release}-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as archive:
        files = archive.namelist()
        if archive.testzip() or any("au-pdf-registry-test" in p for p in files):
            raise RuntimeError(f"Unexpected wheel contents in {wheel}")
        if project == frontend and not any("static/remoteEntry." in p for p in files):
            raise RuntimeError("Prebuilt frontend assets missing")
    hashes.append(f"{hashlib.sha256(wheel.read_bytes()).hexdigest()}  {wheel.name}\n")
(dist / "SHA256SUMS").write_text("".join(hashes))
