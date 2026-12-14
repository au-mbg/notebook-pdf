"""Verify that the browser route never touches native dependencies."""

from notebook_pdf import notebook2pdf
from notebook_pdf._env import is_pyodide
from notebook_pdf._jupyterlite import MIME


def test_browser_request(mocker):
    mocker.patch("notebook_pdf._env.sys.platform", "emscripten")
    assert is_pyodide()
    locale = mocker.patch("notebook_pdf.notebook2pdf.locale.setlocale")
    quarto = mocker.patch("notebook_pdf.notebook2pdf.ensure_quarto")
    display = mocker.patch("notebook_pdf._jupyterlite.display")
    assert notebook2pdf() is None
    locale.assert_not_called()
    quarto.assert_not_called()
    display.assert_called_once()
    assert display.call_args.kwargs["raw"]
    data = display.call_args.args[0]
    assert data[MIME] == {"version": 1}
    assert "notebook-pdf-jupyterlite" in data["text/plain"]
