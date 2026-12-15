"""One-shot browser export. No compiler bytes or usable request in saved state."""

import asyncio
from pathlib import Path
from time import monotonic

from IPython.display import display

ROOT = Path(__file__).parent
ASSETS = [ROOT / "_assets" / "worker.gz"]


def request_pdf() -> None:
    try:
        from anywidget import AnyWidget
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires anywidget. Reinstall the standalone wheel."
        ) from exc
    if not all(path.is_file() for path in ASSETS):
        raise RuntimeError("Missing PDF renderer. Install the built standalone wheel.")

    class Export(AnyWidget):
        _esm = (ROOT / "bridge.js").read_text()

        def __repr__(self):
            return "PDF unavailable without a compatible JupyterLab anywidget frontend."

    widget = Export()
    expires = monotonic() + 60

    def send_once(sender, message, buffers):
        nonlocal expires
        if message.get("action") != "prepare":
            return
        if monotonic() >= expires:
            sender.send({"error": "Expired PDF request. Run notebook2pdf() again."})
            return
        expires = 0
        try:
            sender.send(
                {"ready": True, "id": sender.model_id},
                buffers=[p.read_bytes() for p in ASSETS],
            )
        except Exception as exc:
            sender.send({"error": f"Cannot load PDF renderer: {exc}"})

    widget.on_msg(send_once)
    handle = display(widget, display_id=True)

    def expire():
        nonlocal expires
        if expires and handle:
            expires = 0
            handle.update(
                {
                    "text/plain": "PDF export failed. No response from the anywidget frontend "
                    "within 60 seconds. Check widget support and run notebook2pdf() again."
                },
                raw=True,
            )

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # Synchronous IPython shells have no browser event loop.
        return
    loop.call_later(60, expire)
