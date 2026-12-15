"""RC2 preflight serves only the local wheel. --pages uses the public URL."""

import json
import tomllib
import os
import sys
import threading
from time import perf_counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from pypdf import PdfReader
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[2]
version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
wheel = root / f"dist/notebook_pdf-{version}-py3-none-any.whl"
out = root / "build/standalone"
out.mkdir(parents=True, exist_ok=True)
site = "https://au-mbg.github.io/jupyterlite-playground/lab/index.html"
base = "https://au-mbg.github.io/notebook-pdf/wheels"
if "--pages" not in sys.argv:

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/" + wheel.name:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "https://au-mbg.github.io")
            self.send_header("Content-Length", str(wheel.stat().st_size))
            self.end_headers()
            self.wfile.write(wheel.read_bytes())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:" + str(server.server_port)

install = f'''#| eval: false
#| code-fold: true
try:
    import notebook_pdf
    print("Already installed")
except ImportError:
    %pip install -q "notebook_pdf @ {base}/{wheel.name}"'''


def run(src, markdown=False):
    p.locator(".jp-CodeCell .cm-content").last.click()
    if markdown:
        for key in ["Escape", "m", "Enter"]:
            p.keyboard.press(key)
    p.keyboard.insert_text(src)
    start = perf_counter()
    p.keyboard.press("Shift+Enter")
    if src == install:
        p.locator(".jp-CodeCell .jp-InputPrompt").first.filter(
            has_text="[1]:"
        ).wait_for(timeout=150000)
    else:
        p.wait_for_timeout(500)
    p.wait_for_function(
        "() => document.body.innerText.includes('Idle')", timeout=150000
    )
    if "Traceback" in p.locator("body").inner_text()[-1600:]:
        raise RuntimeError(p.locator("body").inner_text()[-1100:])

    return start


def download(name):
    with p.expect_download(timeout=140000) as event:
        start = run("from notebook_pdf import notebook2pdf\n\nnotebook2pdf()")

    path = out / (name + ".pdf")
    event.value.save_as(path)
    print(f"{name} execution to saved PDF: {perf_counter() - start:.2f} s")
    pdf = PdfReader(path)
    text = " ".join(page.extract_text() for page in pdf.pages)
    print(
        event.value.suggested_filename, len(pdf.pages), path.stat().st_size, text[:1100]
    )

    assert event.value.suggested_filename == "Untitled.pdf"
    assert all(
        abs(float(page.mediabox.width) - 595.28) < 1
        and abs(float(page.mediabox.height) - 841.89) < 1
        for page in pdf.pages
    )
    for expected in [
        "Øvelse",
        "æøå ÆØÅ",
        "𝑘",
        "9.99 min",
        "Målt",
        "5.63",
        "1.412",
        "Kontrol",
        "Konklusion",
    ]:
        assert expected in text, expected
    for hidden in [
        "notebook_pdf",
        "notebook2pdf",
        "HIDDEN",
        "Kontrol 56",
        "pd.DataFrame",
        "ax.plot",
        "%pip",
    ]:
        assert hidden not in text, hidden
    images = sum(
        x.get_object().get("/Subtype") == "/Image"
        for page in pdf.pages
        for x in page["/Resources"].get("/XObject", {}).values()
    )
    assert images >= 1
    if name == "long":
        assert len(pdf.pages) >= 4 and images >= 2
        assert text.count("VALUE") == 420
        # Text extraction alone passes even if the last rows overlap.
        row_count = 0
        for page in pdf.pages:
            positions = []

            def record(value, cm, tm, font, size):
                if "VALUE" in value:
                    positions.append(round(tm[5] * cm[3] + cm[5], 1))

            page.extract_text(visitor_text=record)
            ys = sorted(set(positions))
            assert len(positions) == len(ys) * 5
            assert all(b - a > 8 for a, b in zip(ys, ys[1:]))
            row_count += len(ys)
        assert row_count == 84
        for marker in ["SLUTMARKØR", "VALUE419", "Langt svar", "LINEEND", "TABELTEST"]:
            assert marker in text, marker
    if name == "repeat":
        assert "UNSAVED" in text


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("CHANNEL", "chrome"))
    p = browser.new_page()
    if "--pages" not in sys.argv:
        p.context.grant_permissions(
            ["local-network-access"], origin="https://au-mbg.github.io"
        )
    p.on(
        "console",
        lambda m: (
            print(m.text[:280]) if m.type == "error" and "404" not in m.text else None
        ),
    )
    p.on("pageerror", lambda e: print(str(e)[:250]))
    p.goto(site)
    p.locator(".jp-LauncherCard").filter(has_text="Python").first.click()
    p.wait_for_function(
        "() => document.body.innerText.includes('Idle')", timeout=150000
    )
    print("Installing", base)
    with p.expect_response(
        lambda r: r.url == f"{base}/{wheel.name}", timeout=150000
    ) as fetch:
        start = run(install)
    assert fetch.value.ok, fetch.value.status
    print(f"Install execution to idle: {perf_counter() - start:.2f} s")
    cells = json.loads((root / "integration/content/Exam.ipynb").read_text())["cells"]
    for i, cell in enumerate(cells[:-1]):
        if i != 1:
            run(cell["source"], cell["cell_type"] == "markdown")
    download("exam")
    first = (
        p.locator(".jp-CodeCell .cm-content").filter(has_text="k = -np.polyfit").first
    )
    first.click()
    first.press("ControlOrMeta+End")
    p.keyboard.insert_text("  # UNSAVED")
    download("repeat")
    run(
        r"""## Langt svar

- Reaktionens hastighed er proportional med $c(t)$.
- Vi antager konstant temperatur.

$$
\begin{aligned}
\frac{dc}{dt}&=-kc \\
\ln \frac{c(t)}{c_0}&=-kt \\
t_{1/2}&=\frac{\ln 2}{k}
\end{aligned}
$$

| TABELTEST | Enhed |
|---|---|
| Tid | min |
| Stof | mol |

"""
        + "\n\n".join(
            f"{i}. Forsøget viser, at koncentrationen falder eksponentielt. Vi sammenligner de målte værdier med den beregnede kurve og vurderer afvigelserne."
            for i in range(60)
        ),
        True,
    )
    run(
        '#| echo: false\ndisplay(pd.DataFrame([["VALUE"+str(10*i+j) for j in range(10)] for i in range(42)]))'
    )
    run('answer = "' + "x" * 180 + 'LINEEND"')
    run(cells[6]["source"])
    run("### SLUTMARKØR", True)
    download("long")

    # Existing notebook stays open while a second document is run.
    def code(source):
        return dict(
            cell_type="code",
            source=source,
            outputs=[],
            metadata={},
            execution_count=None,
        )

    nb = json.loads((root / "integration/content/Exam.ipynb").read_text())
    nb["cells"] = [
        code(install),
        dict(
            cell_type="markdown",
            metadata={},
            source="![Diagram](attachment:figure.png)",
            attachments={
                "figure.png": {
                    "image/png": "iVBORw0KGgoAAAANSUhEUgAAACoAAAAqCAIAAABKoV4MAAAAQUlEQVR4nO3NQQEAIACEsJPkRjcGD1mBnd07D+K9ehX1HsR79SrqPYj36lXUexDv1auo9yDeq1dR70G8V6/i6/4BVNoBVKJHHzMAAAAASUVORK5CYII="
                }
            },
        ),
        code('print("SECOND", 3*7)'),
        code("from notebook_pdf import notebook2pdf\n\nnotebook2pdf()"),
    ]
    with p.expect_file_chooser(timeout=6000) as picker:
        p.locator('[title*="Upload Files"]').first.click(timeout=5500)
    picker.value.set_files(
        dict(
            name="Besvarelse.ipynb",
            mimeType="application/json",
            buffer=json.dumps(nb).encode(),
        )
    )
    p.locator(".jp-DirListing-item").filter(has_text="Besvarelse.ipynb").dblclick()
    p.locator(".jp-NotebookPanel:visible .jp-CodeCell").first.wait_for()
    p.wait_for_function(
        "() => document.body.innerText.includes('Idle')", timeout=150000
    )
    p.get_by_text("Run", exact=True).first.click()
    with p.expect_download(timeout=130000) as event:
        p.get_by_text("Run All Cells", exact=True).first.click()
        p.get_by_text("SECOND 21", exact=True).last.wait_for(timeout=90000)
        p.locator(".lm-TabBar-tabLabel").filter(has_text="Untitled.ipynb").first.click()
    assert event.value.suggested_filename == "Besvarelse.pdf"
    path = out / "Besvarelse.pdf"
    event.value.save_as(path)
    text = PdfReader(path).pages[0].extract_text()
    assert "SECOND 21" in text and "Øvelse" not in text
    assert any(
        x.get_object().get("/Subtype") == "/Image"
        for x in PdfReader(path).pages[0]["/Resources"].get("/XObject", {}).values()
    )
    print("Correct background notebook:", text)
    p.locator(".lm-TabBar-tabLabel").filter(has_text="Besvarelse.ipynb").first.click()
    p.keyboard.press("ControlOrMeta+s")
    p.wait_for_timeout(2000)
    unexpected = []
    p.on("download", lambda d: unexpected.append(d.suggested_filename))
    p.reload()
    p.locator(".lm-TabBar-tabLabel").filter(has_text="Besvarelse.ipynb").first.wait_for(
        timeout=90000
    )
    p.wait_for_timeout(10000)
    assert not unexpected, unexpected
    print("No replay after reload")
    browser.close()
