"""Notebook preparation before rendering."""

import re

import nbformat
import requests


def validate_image_urls(notebook: nbformat.NotebookNode) -> None:
    """Raise if any image URL in markdown cells returns a non-200 status.

    Raises:
        Exception: Listing all unreachable URLs.
    """
    bad_urls = [
        url
        for cell in notebook.cells
        if cell.get("cell_type") == "markdown"
        for url in re.findall(r"!\[.*?\]\((https?://.*?)\)", cell["source"])
        if requests.head(url, timeout=5).status_code != 200
    ]
    if bad_urls:
        raise Exception(f"Bad Image URLs: {','.join(bad_urls)}")


def _pdf_helper(source: str) -> bool:
    """Hide dedicated setup/export cells, never a calculation sharing the cell."""
    lines = [
        line.strip()
        for line in source.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return (
        bool(lines)
        and all(
            re.fullmatch(
                r"(?:from notebook_pdf import notebook2pdf|import notebook_pdf|"
                r"(?:notebook_pdf\.)?notebook2pdf\s*\(.*\)|%notebook2pdf(?:\s+.*)?|"
                r"[%!]pip\s+install\b.*notebook[-_]pdf.*|try:|except(?: ImportError)?:)",
                line,
            )
            for line in lines
        )
        and any("notebook" in line for line in lines)
    )


def prepare_notebook(notebook: nbformat.NotebookNode) -> nbformat.NotebookNode:
    """Strip notebook2pdf cells and normalise the notebook structure.

    Returns:
        A new NotebookNode ready to be written to disk.
    """
    cells = [
        cell
        for cell in notebook.cells
        if "--Colab2PDF" not in cell.source
        and not (cell.cell_type == "code" and _pdf_helper(cell.source))
    ]
    prepared = nbformat.v4.new_notebook(cells=cells or [nbformat.v4.new_code_cell("#")])
    nbformat.validator.normalize(prepared)
    return prepared
