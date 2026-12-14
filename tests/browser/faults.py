"""Inject faults only into an isolated Playwright context, never into dist."""

import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "frontend/test/build"
URL = os.environ.get("LITE_URL", "http://127.0.0.1:8860/lab/index.html")
OUT = ROOT / "build/results"
OUT.mkdir(exist_ok=True, parents=True)


def exercise(browser, missing):
    page = browser.new_page()
    page.on("pageerror", lambda e: print(e))
    downloads = []
    page.on("download", lambda d: downloads.append(d.suggested_filename))

    def manifest(route):
        response = route.fetch()
        data = response.json()
        extensions = data["jupyter-config-data"].get("federated_extensions")
        if extensions:
            if missing:
                extensions[:] = [
                    e for e in extensions if e["name"] != "jupyterlite-pdf-exporter"
                ]
            else:
                package = json.loads((GATE / "package.json").read_text())
                extensions.insert(
                    0, {"name": package["name"], **package["jupyterlab"]["_build"]}
                )
        route.fulfill(response=response, json=data)

    page.route("**/jupyter-lite.json*", manifest)
    page.route(
        "**/extensions/au-pdf-registry-test/static/*",
        lambda route: route.fulfill(
            path=GATE / "static" / route.request.url.split("?")[0].split("/")[-1]
        ),
    )
    page.goto(URL)
    page.locator(".jp-LauncherCard").filter(has_text="Python").first.click()
    cell = page.locator(".jp-CodeCell .cm-content").first
    cell.click()
    page.keyboard.insert_text('print("Saved result", 6 * 7)')
    page.keyboard.press("Shift+Enter")
    page.get_by_text("Saved result 42", exact=True).last.wait_for(timeout=120000)
    page.get_by_text("File", exact=True).first.click()
    page.get_by_text("Save and Export Notebook As", exact=True).first.hover()
    page.get_by_text("Notebook (ipynb)", exact=True).first.wait_for()
    assert page.locator(".lm-Menu").get_by_text("PDF", exact=True).count() == 0
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    print("Native PDF menu absent", "missing" if missing else "delayed")
    page.locator(".jp-CodeCell .cm-content").last.click()
    page.keyboard.insert_text("from notebook_pdf import notebook2pdf\nnotebook2pdf()")
    page.keyboard.press("Shift+Enter")
    if missing:
        page.get_by_text("No PDF renderer registered", exact=False).first.wait_for(
            timeout=25000
        )
        assert not downloads
        print("PASS missing extension diagnosed, no download")
    else:
        page.wait_for_function("window.pdfLookups >= 3", timeout=20000)
        assert not downloads
        with page.expect_download(timeout=60000) as ev:
            page.evaluate("window.releasePDF()")
        ev.value.save_as(OUT / "delayed.pdf")
        text = PdfReader(str(OUT / "delayed.pdf")).pages[0].extract_text()
        assert "Saved result 42" in text and "notebook2pdf" not in text
        print("PASS delayed registration, lookups", page.evaluate("window.pdfLookups"))

        def menu():
            page.get_by_text("File", exact=True).first.click()
            page.get_by_text("Download PDF (AU)", exact=True).first.click()

        page.evaluate("window.breakPDF()")
        menu()
        page.get_by_text("Simulated rendering failure", exact=False).first.wait_for()
        assert len(downloads) == 1
        page.evaluate("window.releasePDF()")
        with page.expect_download(timeout=30000) as ev:
            menu()
        ev.value.save_as(OUT / "recovered.pdf")
        assert (
            "Saved result 42"
            in PdfReader(str(OUT / "recovered.pdf")).pages[0].extract_text()
        )
        print("PASS AU menu and recovery after rendering failure")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("CHANNEL", "chrome"))
        exercise(browser, missing=False)
        exercise(browser, missing=True)
