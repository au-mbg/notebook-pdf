"""Exercise installed wheels on the local JupyterLite site."""

import json
import os
from pypdf import PdfReader
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/results"
OUT.mkdir(exist_ok=True, parents=True)
call = "from notebook_pdf import notebook2pdf\nnotebook2pdf()"


def run(code):
    p.keyboard.insert_text(code)
    p.keyboard.press("Shift+Enter")


def download(name):
    with p.expect_download(timeout=90000) as event:
        run(call)
    save(event, name)


def save(event, name):
    file = OUT / (name + ".pdf")
    event.value.save_as(file)
    print(file, event.value.suggested_filename, file.stat().st_size)
    assert event.value.suggested_filename == (
        "Besvarelse.pdf" if name == "uploaded" else "Untitled.pdf"
    )
    pdf = PdfReader(str(file))
    text = " ".join(page.extract_text() for page in pdf.pages)
    assert all(
        abs(float(page.mediabox.width) - 595.28) < 1
        and abs(float(page.mediabox.height) - 841.89) < 1
        for page in pdf.pages
    )
    assert not any(
        word in text
        for word in ("notebook2pdf", "notebook_pdf", "%pip", "PDF requested")
    )
    if name == "uploaded":
        assert all(
            word in text
            for word in (
                "Øvelse",
                "æøå ÆØÅ",
                "𝑘",
                "Halveringstid = 9.99 min",
                "Målt",
                "5.63",
                "1.412",
                "Kontrol",
                "Konklusion",
            )
        ), text
        assert not any(
            word in text
            for word in (
                "FRESH",
                "HIDDEN",
                "tabel =",
                "Kontrol 56",
                "#|",
                "plt.subplots",
            )
        )
        assert any(
            x.get_object().get("/Subtype") == "/Image"
            for page in pdf.pages
            for x in page["/Resources"].get("/XObject", {}).values()
        )
    else:
        assert "FRESH 42" in text and "Øvelse" not in text
        assert ("UNSAVED" in text) == (name != "first")
        assert ("SECOND 21" in text) == (name != "first")
    assert file.read_bytes().startswith(b"%PDF-") and file.stat().st_size > 1000


with sync_playwright() as pw:
    b = pw.chromium.launch(channel=os.getenv("CHANNEL", "chrome"))
    p = b.new_page()
    p.on(
        "console",
        lambda m: (
            print(m.type, m.text[:280])
            if "Failed to load resource" not in m.text
            and m.type in ("warning", "error", "log")
            else None
        ),
    )
    p.on("pageerror", lambda e: print("ERROR", e))
    p.on("dialog", lambda d: (print(d.message), d.accept()))
    p.goto(os.getenv("LITE_URL", "http://127.0.0.1:8860/lab/index.html"))
    p.locator(".jp-LauncherCard").filter(has_text="Python").first.click()
    p.locator(".jp-CodeCell .cm-content").first.click()
    run('print("FRESH", 6*7)')
    p.get_by_text("FRESH 42", exact=True).last.wait_for(timeout=120000)
    p.locator(".jp-CodeCell .cm-content").last.click()
    download("first")
    p.get_by_text("File", exact=True).first.click()
    p.get_by_text("Save and Export Notebook As", exact=True).first.hover()
    p.get_by_text("Notebook (ipynb)", exact=True).first.wait_for()
    native = p.locator(".lm-Menu").get_by_text("PDF", exact=True).count()
    print("Native PDF entries", native)
    assert native == 1
    p.keyboard.press("Escape")
    p.keyboard.press("Escape")
    p.locator(".jp-CodeCell .cm-content").last.click()
    run('print("SECOND", 3*7)')
    p.get_by_text("SECOND 21", exact=True).last.wait_for()
    # Edit the source without executing it or asking the file manager to save.
    first = p.locator(".jp-CodeCell .cm-content").first
    first.click()
    first.press("ControlOrMeta+End")
    p.keyboard.insert_text("  # UNSAVED")
    p.locator(".jp-CodeCell .cm-content").last.click()
    download("second")

    nb = json.loads((ROOT / "integration/content/Exam.ipynb").read_text())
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
    p.get_by_text("Run", exact=True).first.click()

    with p.expect_download(timeout=90000) as event:
        p.get_by_text("Run All Cells", exact=True).first.click()
        p.wait_for_timeout(500)
        p.locator(".lm-TabBar-tabLabel").filter(has_text="Untitled.ipynb").first.click()
    save(event, "uploaded")
    with p.expect_download(timeout=15000) as event:
        p.get_by_text("File", exact=True).first.click()
        p.get_by_text("Download PDF (AU)", exact=True).first.click()
    save(event, "menu")
    # Restore a saved notebook, check for accidental replay, then request again.
    p.locator(".jp-NotebookPanel:visible").get_by_role(
        "button", name="Save and create checkpoint"
    ).first.click()
    p.wait_for_timeout(1200)

    def settle_dialog():
        dialog = p.locator("dialog.jp-Dialog:visible").first
        if dialog.is_visible():
            print("Jupyter dialog", dialog.inner_text())
            dialog.locator(".jp-mod-accept").last.click(timeout=5000)

    settle_dialog()
    p.wait_for_timeout(800)
    replayed = []
    p.on("download", lambda d: replayed.append(d.suggested_filename))
    p.reload()
    p.locator(".jp-DirListing-item").first.wait_for()
    p.wait_for_timeout(3000)

    settle_dialog()
    p.locator(".jp-DirListing-item").filter(has_text="Untitled.ipynb").dblclick()
    cell = (
        p.locator(".jp-NotebookPanel:visible .jp-CodeCell .cm-content")
        .filter(has_text="from notebook_pdf")
        .first
    )
    cell.wait_for()
    p.wait_for_timeout(1500)
    assert not replayed, replayed
    cell.click()
    with p.expect_download(timeout=60000) as event:
        p.keyboard.press("Shift+Enter")
        p.wait_for_timeout(1500)

    save(event, "restored")
    assert len(replayed) == 1
    p.locator(".jp-DirListing-item").filter(has_text="Absorbans.ipynb").dblclick()
    p.locator(".jp-NotebookPanel:visible .jp-CodeCell").first.wait_for()
    p.get_by_text("Run", exact=True).first.click()
    with p.expect_download(timeout=90000) as event:
        p.get_by_text("Run All Cells", exact=True).first.click()
    assert event.value.suggested_filename == "Absorbans.pdf"
    file = OUT / "Absorbans.pdf"
    event.value.save_as(file)
    pdf = PdfReader(str(file))
    text = " ".join(page.extract_text() for page in pdf.pages)
    assert "Ukendt prøve: 3.50 mmol/L" in text, text
    assert "notebook2pdf" not in text and "FRESH" not in text
    assert any(page["/Resources"].get("/XObject") for page in pdf.pages)
    print("Second exam", file.stat().st_size)
    print("PASS")
