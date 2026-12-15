"""Refuse incomplete builds and checksum only the wheel for this version."""

from hashlib import sha256
from pathlib import Path
import tomllib
from zipfile import ZipFile

version = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
wheel = Path(f"dist/notebook_pdf-{version}-py3-none-any.whl")
with ZipFile(wheel) as archive:
    if (
        any(name.endswith((".wasm", "pandoc.gz")) for name in archive.namelist())
        or sum(item.file_size for item in archive.infolist()) > 1_000_000
    ):
        raise ValueError("Unexpected bundled renderer or oversized wheel")
    if archive.testzip():
        raise ValueError("Invalid wheel")
    for name in (
        "bridge.js",
        "portable.js",
        "_assets/worker.gz",
        "_assets/GPL.txt",
        "_assets/Pandoc.txt",
        "_assets/Typst.txt",
        "_assets/WASI.txt",
        "_assets/Pandoc-COPYRIGHT.txt",
        "_assets/Typst-assets-NOTICE.txt",
    ):
        if (
            archive.read("notebook_pdf/" + name)
            != (Path("src/notebook_pdf") / name).read_bytes()
        ):
            raise ValueError(name)
digest = sha256(wheel.read_bytes()).hexdigest()
wheel.with_suffix(".whl.sha256").write_text(f"{digest}  {wheel.name}\n")
print(wheel, digest)
