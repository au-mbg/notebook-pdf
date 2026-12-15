"""Portable JupyterLite export using a fresh saved notebook snapshot."""
import asyncio
import gzip
import json
import secrets
from pathlib import Path
from IPython import get_ipython
from IPython.display import display, Javascript

ROOT = Path(__file__).parent
ASSETS = [ROOT / "_assets" / "worker.gz"]
_active = None


def find_snapshot(directory, token, cell_id):
    matches = []
    for path in directory.glob("*.ipynb"):
        try:
            doc = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        for cell in doc.get("cells", []):
            for output in cell.get("outputs", []):
                value = output.get("data", {}).get("application/javascript", "")
                if isinstance(value, list):
                    value = "".join(value)
                if token not in value:
                    continue
                if cell_id and cell.get("id", cell_id) != cell_id:
                    raise RuntimeError("Wrong invoking cell")
                matches.append((path, doc))
    if len(matches) > 1:
        raise RuntimeError("Ambiguous notebook snapshot")
    return matches[0] if matches else None


async def _export():
    import js
    from pyodide.ffi import create_proxy
    token = "rc3-" + secrets.token_hex(16)
    cell_id = get_ipython().kernel.get_parent().get("metadata", {}).get("cellId")
    channel = js.BroadcastChannel.new(token)
    events = []
    callback = create_proxy(lambda e: events.append(str(e.data)))
    channel.onmessage = callback
    handle = None
    try:
        handle = display(Javascript((ROOT / "portable.js").read_text().replace("TOKEN", token)), display_id=True)
        async def wait_for(predicate, seconds):
            for _ in range(seconds * 10):
                for event in events:
                    if event == "inactive":
                        raise RuntimeError("Keep the originating notebook active and run export again.")
                    if event.startswith("error:"):
                        raise RuntimeError(event[6:])
                result = predicate()
                if result:
                    return result
                await asyncio.sleep(.1)
            raise RuntimeError("Timed out waiting for browser or saved notebook. Save the named notebook and retry.")
        await wait_for(lambda: "ready" in events, 10)
        channel.postMessage("save")
        path, doc = await wait_for(lambda: find_snapshot(Path.cwd(), token, cell_id), 30)
        # Remove the transient JavaScript output from the PDF copy, not the live notebook.
        for cell in doc["cells"]:
            if cell.get("cell_type") == "code":
                cell["outputs"] = [o for o in cell.get("outputs", []) if token not in json.dumps(o)]
        channel.postMessage(json.dumps({"name": path.stem + ".pdf", "doc": doc,
            "bridge": (ROOT / "bridge.js").read_text(),
            "adapter": gzip.decompress(ASSETS[0].read_bytes()).decode()}))
        await wait_for(lambda: "sent" in events, 120)
        message = "PDF generated. Check Downloads for " + path.stem + ".pdf."
    except Exception as exc:
        message = "PDF export failed: " + str(exc)
    finally:
        channel.close()
        callback.destroy()
    if handle:
        handle.update({"text/plain": message}, raw=True)
    else:
        print(message)


def request_pdf() -> None:
    global _active
    if not all(path.is_file() for path in ASSETS):
        raise RuntimeError("Missing PDF renderer. Install the built standalone wheel.")
    if _active is not None and not _active.done():
        raise RuntimeError("A PDF export is already running.")
    _active = asyncio.get_running_loop().create_task(_export())
