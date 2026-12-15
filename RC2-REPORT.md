# RC2 implementation and verification

15 December 2026 · local branch `feature/standalone-rc2` starting from `ff56443`

## Scope

The single Python wheel carries the JS bridge and a small adapter that verifies upstream renderer downloads. The existing public API routes Emscripten to a short-lived internal anywidget and compiles PDFs in a separate worker. The original Quarto and Colab backends retain their source. The AU playground and Fysisk Biokemi repositories were untouched. Publication of the versioned wheel is separate from the feature branch. Both RC1 wheel checksums still pass. The feasibility files and original report were archived in `build/standalone/research.tgz` before development.

Read [STANDALONE.md](STANDALONE.md) for reproduction, restrictions, build dependencies and approval-gated Pages publication. The release wheel is `notebook_pdf-0.4.0rc2-py3-none-any.whl`. Its sibling SHA-256 file identifies the exact preflight build.

## Changed areas

- Python dispatch documentation and the one-shot kernel handshake are in `src/notebook_pdf/notebook2pdf.py` and `src/notebook_pdf/_jupyterlite.py`. The bridge, filters, table handling and download are in `src/notebook_pdf/bridge.js`.
- `standalone/` holds the worker, npm manifest and lock, license, browser unit tests and packaging scripts. Generated files in `src/notebook_pdf/_assets/` are ignored, as are local builds, test PDFs and node_modules.
- `pyproject.toml` and `uv.lock` add only the Pyodide-specific dependency and its missing transitive dependency. `README.md`, `JUPYTERLITE.md` and `STANDALONE.md` separate RC2 and RC1 instructions.
- `tests/test_jupyterlite.py`, `tests/browser/standalone.py` and `standalone/bridge.test.mjs` exercise the two sides of the bridge. The GitHub composite action and tests and release workflows now target a single verified wheel. The publication step requires a version tag.

## Verification method

The browser test opens a fresh Chrome profile at https://au-mbg.github.io/jupyterlite-playground/lab/index.html. It enters the install cell, synthetic exam content and the two-line export call via the notebook UI. It uses no initialization cell, browser injection, menu command or custom build. The wheel URL points to a loopback server and Playwright grants local network access in this preflight only. Use --pages for the separate public installation gate. This distinction matters because browser fetch, MIME, caching and CORS behavior can differ.

## Quality comparison

The archived RC1 PDF and RC2 exam sample use the same Exam.ipynb content. Both have one A4 page, the same native mathematics, highlighting, Danish characters, six data rows, kinetic plot and conclusion. The archived RC1 output has a contents section and monospaced DataFrame text. RC2 omits that section, uses a typeset table and retains the figure. The smaller example grew from 59,963 to 62,832 bytes. The exercise is representative synthetic material. No real student submission was used.

Two defects emerged during visual review. Long code tokens extended beyond the right margin, and an oversized table initially stacked the final rows together. PDF text extraction alone missed both. RC2 wraps displayed code at 80 characters and splits wide and tall DataFrames with repeated index and headers. The test checks the number and vertical separation of table rows.

## Results for the final wheel

- 61,130 bytes. SHA-256 `fc6b21394791ce6161ac1ac66e165a6645720dc27d62151ec82e68848fbfabe3`.
- 68 Python tests passed on the installed wheel using local dependencies, including local Quarto integration. Eight JavaScript tests passed. The source suite also passed. Colab coverage is automated regression coverage only. No live Colab session was run.
- The browser preflight exited successfully with four actual downloads. The second export retained an unsaved edit and the previous numerical output. The long exercise includes 60 numbered answers, inline and aligned math, a Markdown table, 420 DataFrame values across four sections, two figures, long code and a terminal marker. All nine pages are A4. The test confirmed 84 distinct table rows with five data entries each and checked vertical spacing. The conservative splits leave some blank space and the final marker occupies its own page.
- A second uploaded notebook with an embedded PNG exported as Besvarelse.pdf while the first tab was selected. Its PDF contained the correct calculation and attachment. The browser logged an unknown URL scheme during attachment display and an unload policy warning. The PDF image was independently verified. No additional downloads occurred during the reload observation window.
- Timeout, replay, incompatible manager, wrong document and disconnected transport behavior have unit coverage. An actual outage, every browser policy and every possible notebook format were not simulated. The widget manager dependency and the memory cost of the compilers remain important compatibility risks. This run does not certify universal completeness.
- See REDISTRIBUTION.md for the decision to download versioned upstream archives directly. Verify the Pages wheel and inspect a real course notebook on exam devices before adoption.
