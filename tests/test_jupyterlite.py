"""One-shot browser bridge, independent of any installed frontend."""

import sys
from types import SimpleNamespace
import pytest
from notebook_pdf import notebook2pdf, _jupyterlite as lite


@pytest.fixture
def browser(mocker, tmp_path):
    class Widget:
        model_id = "one"

        def on_msg(self, callback):
            self.receive = lambda: callback(self, {"action": "prepare"}, [])

        send = mocker.Mock()

    mocker.patch.dict(sys.modules, anywidget=SimpleNamespace(AnyWidget=Widget))
    mocker.patch("notebook_pdf._env.sys.platform", "emscripten")
    file = tmp_path / "asset"
    file.write_bytes(b"test")
    mocker.patch.object(lite, "ASSETS", [file])
    return mocker.patch.object(lite, "display")


def test_browser_request(browser, mocker):
    locale = mocker.patch("notebook_pdf.notebook2pdf.locale.setlocale")
    quarto = mocker.patch("notebook_pdf.notebook2pdf.ensure_quarto")
    assert notebook2pdf() is None
    locale.assert_not_called()
    quarto.assert_not_called()
    widget = browser.call_args.args[0]
    assert "unavailable" in repr(widget)
    widget.receive()
    widget.send.assert_called_once_with({"ready": True, "id": "one"}, buffers=[b"test"])
    widget.receive()
    assert "Expired" in widget.send.call_args.args[0]["error"]


def test_stale_request(browser, mocker):
    mocker.patch.object(lite, "monotonic", side_effect=[10, 100])
    notebook2pdf()
    widget = browser.call_args.args[0]
    widget.receive()
    assert "Expired" in widget.send.call_args.args[0]["error"]


def test_missing_widget(browser, mocker):
    mocker.patch.dict(sys.modules, anywidget=None)
    with pytest.raises(RuntimeError, match="anywidget"):
        notebook2pdf()


def test_missing_assets(browser):
    lite.ASSETS[0].unlink()
    with pytest.raises(RuntimeError, match="renderer"):
        notebook2pdf()


def test_unresponsive_widget(browser, mocker):
    loop = mocker.patch.object(lite.asyncio, "get_running_loop").return_value
    notebook2pdf()
    seconds, expire = loop.call_later.call_args.args
    assert seconds == 60
    expire()
    assert "No response" in browser.return_value.update.call_args.args[0]["text/plain"]
    widget = browser.call_args.args[0]
    widget.receive()
    assert "Expired" in widget.send.call_args.args[0]["error"]
