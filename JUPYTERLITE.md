> This guide describes the v0.4.0rc1 fallback. Check out that tag to reproduce the two-wheel build. See [RC2 standalone](STANDALONE.md) for the current design.

# JupyterLite PDF downloads

## Exam use

Run the answers first. Put this in a dedicated final code cell.

```python
from notebook_pdf import notebook2pdf
notebook2pdf()
```

Look for a download bearing the notebook name. Open the PDF and check the last answer, tables and figures. Save a separate local copy of the notebook before reloading or leaving the site. Browser download permissions can affect repeated exports.

**File → Download PDF (AU)** and the command palette invoke the same export as the Python call. The native PDF submenu belongs to the upstream exporter and bypasses AU filtering. It may be absent even when the AU action works.

The browser captures current source and existing outputs when the requesting cell finishes. Editing a cell does not recompute its result. Later cells and background updates are not included automatically. A pre-existing truncated Pandas display cannot be reconstructed from its output. Use explicit display options for long tables and inspect wide tables and plots in the downloaded file. Interactive widgets are outside the exam scope.

Use a separate code cell for setup and another for export. The filter recognizes the standard imports, pip commands and calls, including the original try/except installation pattern. Mixed cells keep student work. Leading code-cell comments support these three Boolean directives.

| Directive | Effect |
|---|---|
| `#| include: false` | Omit the cell |
| `#| echo: false` | Keep its output only |
| `#| output: false` | Keep its source only |

This subset does not interpret general Quarto YAML. Set A4 and table-of-contents preferences in the deployment's existing exporter settings.

## Local build and verification

Run the commands below from the repository root with uv, Python 3.12, Node.js 22, npm and Chrome. The example uses a POSIX shell. The build downloads dependencies. A browser may also fetch Pyodide and renderer assets. Conversion occurs in the browser.

```sh
uv run --frozen pytest -q
uv venv --python 3.12 build/lite-env
source build/lite-env/bin/activate
uv pip install -r integration/requirements.txt
python integration/build_wheels.py
uv pip install --reinstall --no-deps dist/notebook_pdf_jupyterlite-0.4.0rc1-py3-none-any.whl
python integration/build_site.py
python integration/serve.py
```

The build script checks the versions, runs npm ci, compiles the extension against the installed JupyterLab metadata, exercises the filter, compiles the separate browser test fixture, and builds both wheels with uv. Use this script before packaging. Running uv build at the repository root alone only builds the kernel package. The site builder stages a clean temporary site, checks the installed frontend assets and kernel wheel against dist, and places the result in build/demo. Use a temporary directory path without spaces if overriding TMPDIR. Some versions of the Pyodide lock tooling split wheel paths at spaces.

Open [the local demo](http://127.0.0.1:8860/lab/index.html). Open Exam.ipynb or Absorbans.ipynb and choose **Run → Run All Cells**. Keep the server running for the browser checks. Run these commands in a second terminal at the repository root.

```sh
source build/lite-env/bin/activate
python tests/browser/downloads.py
python tests/browser/faults.py
```

The tests use disposable browser profiles and write PDFs to build/results. For Playwright Chromium, install it with `playwright install chromium` and set `CHANNEL=chromium`. The tests expect a fresh demo with both exam notebooks. Set LITE_URL to test that demo at a different base URL. The separate test service is loaded into an intercepted manifest for one Playwright context only. It withholds registration of the real renderer and suppresses its native menu listing. A second context omits the exporter entirely. Neither release wheel contains this fixture.

## Installing on an existing playground

The tested baseline is au-mbg/jupyterlite-playground at deaf00f, with JupyterLite 0.8.3, the Pyodide kernel 0.8.5, JupyterLab 4.6.3 and jupyterlite-pdf-exporter 0.4.0. Use the existing Pixi environment and keep the exporter pin. The release assets can be referenced directly in the build configuration. Use the versioned URL in the existing `[feature.jupyterlite.pypi-dependencies]` section of pixi.toml.

```toml
notebook-pdf-jupyterlite = { url = "https://github.com/au-mbg/notebook-pdf/releases/download/v0.4.0rc1/notebook_pdf_jupyterlite-0.4.0rc1-py3-none-any.whl" }
```

Append `notebook-pdf` to `PyodideLockAddon.prefetch_extra` in lite-dir/jupyter_lite_config.json and add this property to the same object. Keep the existing constraints. The build downloads and stages the wheel for the browser.

```json
"specs": ["notebook-pdf @ https://github.com/au-mbg/notebook-pdf/releases/download/v0.4.0rc1/notebook_pdf-0.4.0rc1-py3-none-any.whl"]
```

Run `pixi install -e jupyterlite`, `pixi run build` and `pixi run check`. Review the lockfile and verify the downloads against the release SHA256SUMS before deploying.

### Local wheel alternative

For testing without release hosting, stage the two verified files before building.

| Wheel | Destination relative to the playground root |
|---|---|
| Python | `lite-dir/wheels/notebook_pdf-0.4.0rc1-py3-none-any.whl` |
| Prebuilt frontend | `artifacts/notebook_pdf_jupyterlite-0.4.0rc1-py3-none-any.whl` |

Add one dependency under `[feature.jupyterlite.pypi-dependencies]` in pixi.toml.

```toml
notebook-pdf-jupyterlite = { path = "artifacts/notebook_pdf_jupyterlite-0.4.0rc1-py3-none-any.whl" }
```

In lite-dir/jupyter_lite_config.json keep the existing constraints. Add `wheels` and append `notebook-pdf` to the existing prefetch list inside PyodideLockAddon.

```json
{
  "PyodideLockAddon": {
    "enabled": true,
    "constraints": ["-r pyodide-requirements.txt"],
    "prefetch_extra": ["biopython", "matplotlib", "numpy", "pandas", "notebook-pdf"],
    "wheels": ["wheels"]
  }
}
```

Run `pixi install -e jupyterlite` to refresh pixi.lock, then `pixi run build` and `pixi run check`. Ensure exactly one version of each artifact is staged. The wheels directory is normally ignored by Git. Local files do not appear in hosted builds by themselves. For future deployment, arrange immutable artifact delivery with checksum verification, or switch to a versioned package index dependency in Pixi and a matching PyodideLockAddon specs entry after both packages are published. Retest any change of distribution method. No custom playground build task, JavaScript patch, Node installation or conversion service is required.

## Architecture and failure handling

The kernel package routes Emscripten before checking locale or Quarto. Local Jupyter and Colab retain their original conversion paths. A live IPython display message carries protocol version 1. Its plain text fallback explains how to identify a missing bridge. Python returns None after requesting the export. It cannot certify that a browser wrote the file.

The prebuilt extension subscribes to live notebook sessions, checks the client and parent execution identifiers, waits for idle, and filters a cloned notebook model. It queues the snapshots for the shared renderer. Reopening stored outputs never requests downloads. Each request resolves the public INbConvertExporters token's PDF entry and passes the model to the exporter, which owns the browser download. There is no upstream bundle rewriting.

If a PDF format is temporarily missing, the bridge waits up to ten seconds. A failed render or missing service displays a persistent diagnostic. Save the notebook before reloading. If the AU menu is absent, verify that both frontend extensions are present in jupyter-lite.json and their assets load in the browser. Confirm that the kernel lock references the same release of notebook-pdf. Test fresh and returning browser profiles before exam use. No automatic fallback sends notebooks to a server.

## Release maintenance

Keep both pyproject versions aligned with the equivalent SemVer in frontend/package.json and its npm lock. The local build writes dist/SHA256SUMS. The browser check action is shared by the test and tag-release workflows. The original Python wheel alias is reserved for stable releases. Before issuing a tag, verify the hosted tests, run a live Colab smoke test and confirm the deployment's browser, network and download policies. The local test suite does not establish offline readiness.
