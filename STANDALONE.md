# Standalone browser export · 0.4.0rc2

This is a prerelease. See the [student cells](README.md#jupyterlite).
Use a fresh kernel. The requested import guard leaves an older installed version in place.
The two-wheel fallback and its build remain available at tag `v0.4.0rc1`.

## How the export works

The public function detects Emscripten before Quarto. Only Emscripten gets the
additional Python requirement anywidget 0.11.0. Its dependencies include ipywidgets
and psygnal. The existing generic anywidget and JupyterLab widget manager plugins
on AU's site run the module delivered by Python. The PDF menu and any site-specific
PDF extension play no role. A site with Python alone cannot supply this capability.

The widget sends a one-time request to its live kernel. Only the first request
within 60 seconds can receive the renderer buffers. The kernel responds with the
widget ID and compressed assets via a transient message. The frontend requires a
live notebook context, a document model with toJSON, an ipynb path and a matching
widget ID in that document. It snapshots all cells and existing outputs at that
point, including unsaved edits. It never executes a student cell. Run the separate
export cell after all computations finish. Editing after the snapshot requires a
new export. Reopening an old widget cannot reproduce the live kernel response.

The widget manager's [context getter](https://github.com/jupyter-widgets/ipywidgets/blob/8.1.8/python/jupyterlab_widgets/src/manager.ts#L557)
is implementation-dependent. The [anywidget module contract](https://anywidget.dev/en/afm/)
does not guarantee this path. Re-run the live tests after host upgrades. Do not
substitute a saved file, visible DOM cells or execution history when access fails.

The bridge applies directives to a detached copy. It removes dedicated setup and
export cells. Put `#| include: false`, `#| echo: false` or `#| output: false` in
leading code comments to suppress a whole cell, its code or its results. Visible
DataFrames become tables with the index repeated in groups of up to five data
columns. The PDF wraps code and stream text at 80 characters. Keep the notebook
as the original source for copying code.

The compressed adapter loads the same renderer versions as
[jupyterlite-pdf-exporter 0.4.0](https://github.com/agriyakhetarpal/jupyterlite-pdf-exporter/tree/v0.4.0).
The build locks pandoc-wasm 1.1.0 (Pandoc 3.10), Typst all-in-one 0.7.0 and
esbuild 0.25.12. We use the pinned Pandoc core module directly. Its internal
path needs checking on upgrades. A fresh worker maps the extracted media and
Typst source into a private filesystem and compiles A4 PDF bytes. Blob downloads
use the originating notebook's basename. The status reports generation only
after the PDF header check. Browser policy still controls saving. Always open the
file and check every answer. No remote conversion service receives notebook data.

## Boundaries for examination use

- Requires a modern browser with WebAssembly, structuredClone, DecompressionStream,
  blob workers and downloads permitted by site and browser policy. The first export downloads
  about 46 MB directly from registry.npmjs.org. Each export checks SHA-512 before
  unpacking both archives. Repeat downloads depend on browser caching.
  Decompression and WASM compilation consume substantial memory. A fresh
  worker is started for each export. Wait for one export to finish before the next.
- Missing widget support, stale requests, unknown notebook identity, malformed
  cells, visible errors, unsupported widgets, merged or visibly truncated Pandas
  tables, compiler failures and timeouts can stop the export. An incompatible
  frontend may only show its native widget error. If rendering exceeds two
  minutes, check the browser and retry. Never rely on a request as proof of saving.
- The PDF represents saved-in-model outputs, including stale values if inputs
  were edited without rerunning. Use plain text, Markdown, supported LaTeX,
  simple DataFrames, PNG plots and attached images. External files, interactive
  HTML, complex table spans, styling, arbitrary TeX packages, giant unbroken
  table values and exceptional glyphs are outside the verified scope. Compiler
  checks cannot establish semantic completeness or detect every layout overflow.
- Only use trusted notebooks and wheels. Widget modules execute in the frontend.
  DataFrame HTML is read inside an inert template. The renderer runs in a worker,
  which is not a security sandbox for hostile code.
- See [redistribution review](REDISTRIBUTION.md) for the licensing boundary.
  Keep the lockfile and build recipe with the bridge.

## Build and verification

Run from the repository root with Node 22, npm, uv, Chrome and Python 3.12.
This checkout already has local Node wrappers under build/tools/bin. A plain
uv build from a clean clone omits generated renderer assets. Use the script.

```bash
export PATH="$PWD/build/tools/bin:$PATH"
bash standalone/build.sh
uv sync --locked --group dev
uv run --locked pytest -q
node --experimental-default-type=module --test standalone/bridge.test.mjs
uv venv --python 3.12 build/rc2-check
uv pip install --python build/rc2-check/bin/python playwright==1.60.0 pypdf==6.21.4
build/rc2-check/bin/python tests/browser/standalone.py
```

The preflight loads the live AU playground in a new Chrome profile. A temporary
loopback server exposes only the wheel to the AU origin. This mode grants the test
profile local network access. The Pages mode below has no server, permission
override, intercepted requests, helper cells or custom deployment. Tests write to
build/standalone. The original two-wheel scripts and tests in integration and
tests/browser are historical. Run those from the RC1 tag.

## Publish to Pages only after approval

Use the reviewed wheel and its checksum. These commands assume the existing
sibling gh-pages worktree. Confirm the working trees and branch before publishing.
The commands refuse to overwrite an existing RC2. Leave the RC1 files intact.

```bash
set -eu
wheel=notebook_pdf-0.4.0rc2-py3-none-any.whl
pages=../notebook-pdf-pages
(cd dist && shasum -a 256 -c "$wheel.sha256")
test "$(git -C "$pages" branch --show-current)" = gh-pages
test -z "$(git -C "$pages" status --porcelain)"
git -C "$pages" pull --ff-only origin gh-pages
test ! -e "$pages/wheels/$wheel"
test ! -e "$pages/wheels/$wheel.sha256"
cp "dist/$wheel" "dist/$wheel.sha256" "$pages/wheels/"
git -C "$pages" add -- "wheels/$wheel" "wheels/$wheel.sha256"
git -C "$pages" commit -m "Stage notebook-pdf 0.4.0rc2 for browser acceptance"
git -C "$pages" push origin gh-pages
```

After the Pages build completes, verify the bytes and run the acceptance test.

```bash
set -eu
wheel=notebook_pdf-0.4.0rc2-py3-none-any.whl
mkdir -p build/rc2-download
curl -fLsS "https://au-mbg.github.io/notebook-pdf/wheels/$wheel" -o "build/rc2-download/$wheel"
cmp "dist/$wheel" "build/rc2-download/$wheel"
build/rc2-check/bin/python tests/browser/standalone.py --pages
```

Repeat the README cells manually on an exam device using a fresh notebook at
[AU JupyterLite](https://au-mbg.github.io/jupyterlite-playground/lab/index.html).
Check the calculated values, plots, final page, accents and pagination before
approving exam use. No playground change is required. Pushing a version tag
triggers the separate GitHub Release workflow. Do not push a tag as part of
Pages testing. A release build may differ byte-for-byte from a local build,
so compare before distributing a second artifact under the same version.
