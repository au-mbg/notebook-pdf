"""Request a browser download over the executing cell's live IOPub channel."""

from IPython.display import display

MIME = "application/vnd.au.notebook-pdf+json"


def request_pdf() -> None:
    # Plain text also works on sites lacking the companion frontend. Never
    # claim success here, since the renderer runs after the cell finishes.
    display(
        {
            MIME: {"version": 1},
            "text/plain": (
                "PDF requested. Check Downloads. If no file appears, use File → "
                "Download PDF (AU). If that command is missing, save your notebook "
                "and open it on a JupyterLite site with notebook-pdf-jupyterlite."
            ),
        },
        raw=True,
    )
