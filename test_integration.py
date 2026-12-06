"""Integration smoke tests: the real Tk app with a hidden root (skipped if no display)."""
import os
import tempfile
import tkinter as tk

import pytest

from lab4_app import Lab4App


@pytest.fixture()
def app():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    a = Lab4App(root)
    yield a
    root.destroy()


def test_three_tabs(app):
    names = [app.notebook.tab(t, "text") for t in app.notebook.tabs()]
    assert names == ["PAM", "FSK", "Power Spectrum"]


def test_pam_to_spectrum_and_bandwidth(app):
    assert app.pam.on_generate()
    assert app.pam.on_analyze()
    ps = app.ps
    assert ps.fs == 48000 and ps.path.lower().endswith(".wav")
    ps.mode_var.set("average")
    ps._on_mode()
    ps.n_var.set("4096")
    ps.win_var.set("Hanning")
    ps._on_params()
    assert ps.bw is not None and ps.bw.main_bw > 0


def test_fsk_generate_and_analyze(app):
    assert app.fsk.on_generate()
    path = os.path.join(tempfile.mkdtemp(), "f.wav")
    assert app.fsk.on_save(path)
    assert app.fsk.on_analyze()


def test_bad_input_logs_error_and_keeps_state(app):
    app.pam.rate_var.set("50")
    app.pam.mode_var.set("symbol")
    assert app.pam.on_generate() is False
    assert "ERROR" in app.pam.log_pane.text.get("1.0", "end")
    assert app.pam.samples is None


def test_state_survives_tab_switch(app):
    app.pam.on_generate()
    n = len(app.pam.samples)
    app.notebook.select(app.fsk)
    app.notebook.select(app.pam)
    assert len(app.pam.samples) == n
