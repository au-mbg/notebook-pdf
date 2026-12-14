"""Use the build environment's JupyterLab metadata, never a floating core."""

import subprocess
from pathlib import Path

import jupyterlab

core = Path(jupyterlab.__file__).parent / "staging/package.json"
subprocess.run(
    ["jupyter-builder", "build", "--core-package-file", str(core), "."], check=True
)
