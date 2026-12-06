"""FSK tab: FSKTab(ttk.Frame). DSP lives in fsk_dsp.py."""
import tkinter as tk
from tkinter import ttk

from fsk_dsp import FSKParams, build_fsk
from gen_common import GeneratorTabBase


class FSKTab(GeneratorTabBase):
    """Binary FSK generator at 4 kHz / 8 kHz with instantaneous or gentle continuous-phase transitions."""

    scheme = "fsk"
    default_shown = 8
    default_symbols = 500
    two_axes = True

    def build_scheme_controls(self, f):
        self.f0_var = tk.StringVar(value="4000")
        self.f1_var = tk.StringVar(value="8000")
        self.mode_var = tk.StringVar(value="gentle")
        self.trans_var = tk.StringVar(value="50")
        self.rate_var = tk.StringVar(value="500")
        self.derived_var = tk.StringVar()
        g = ttk.LabelFrame(f, text="FSK")
        g.pack(fill="x")
        ttk.Label(g, text="f0 / bit 0 (Hz):").grid(row=0, column=0, sticky="e")
        ttk.Entry(g, textvariable=self.f0_var, width=7).grid(row=0, column=1, padx=4)
        ttk.Label(g, text="f1 / bit 1 (Hz):").grid(row=0, column=2, sticky="e")
        ttk.Entry(g, textvariable=self.f1_var, width=7).grid(row=0, column=3, padx=4)
        ttk.Label(g, text="Symbol = bit rate (Hz):").grid(row=0, column=4, sticky="e", padx=(10, 0))
        ttk.Entry(g, textvariable=self.rate_var, width=7).grid(row=0, column=5, padx=4)
        ttk.Label(g, text="Transitions:").grid(row=1, column=0, sticky="e")
        ttk.Radiobutton(g, text="Gentle (continuous phase)", value="gentle", variable=self.mode_var,
                        command=self._on_mode).grid(row=1, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(g, text="Instantaneous", value="instant", variable=self.mode_var,
                        command=self._on_mode).grid(row=1, column=3, columnspan=2, sticky="w")
        ttk.Label(g, text="Transition (% of symbol):").grid(row=1, column=5, sticky="e")
        self.trans_entry = ttk.Entry(g, textvariable=self.trans_var, width=5)
        self.trans_entry.grid(row=1, column=6, padx=4)
        ttk.Label(g, textvariable=self.derived_var).grid(row=2, column=0, columnspan=8, sticky="w", padx=4)
        for v in (self.f0_var, self.f1_var, self.mode_var, self.trans_var, self.rate_var):
            self.watch(v)
        self._on_mode()

    def _on_mode(self):
        self.trans_entry.state(["!disabled" if self.mode_var.get() == "gentle" else "disabled"])

    def read_params(self):
        n, seed, bits = self.read_common()
        try:
            return FSKParams(f0=float(self.f0_var.get()), f1=float(self.f1_var.get()), mode=self.mode_var.get(),
                             transition_frac=float(self.trans_var.get()) / 100, rate=float(self.rate_var.get()),
                             n_symbols=n, seed=seed, bits=bits)
        except ValueError:
            raise ValueError("frequencies, rate and transition must be numbers") from None

    def build(self, params):
        return build_fsk(params)

    def update_readouts(self):
        try:
            r = float(self.rate_var.get())
            self.derived_var.set(f"Bit rate = symbol rate = {r:g} baud, {48000 / r:.2f} samples/symbol")
        except (ValueError, ZeroDivisionError):
            self.derived_var.set("(enter a valid rate)")

    def decorate(self, axes, lo, hi):
        import numpy as np
        from pam_dsp import FS
        ax = axes[1]
        p = self.params
        t = np.arange(lo, hi) / FS * 1000
        ax.plot(t, self.info["f_inst"][lo:hi], color="C1", lw=1.2)
        for f in (p.f0, p.f1):
            ax.axhline(f, color="gray", lw=0.6, ls="--")
        ax.set_ylabel("Inst. freq (Hz)")
        ax.set_ylim(p.f0 - 0.15 * (p.f1 - p.f0), p.f1 + 0.15 * (p.f1 - p.f0))
        ax.grid(True, alpha=0.3)

    def title(self):
        p = self.params
        mode = "instantaneous" if p.mode == "instant" else f"gentle, {p.transition_frac * 100:g} % transition"
        return f"FSK {p.f0:g}/{p.f1:g} Hz, {mode}, {p.rate:g} baud"

    def describe(self, p, info):
        return f"FSK {p.f0:g}/{p.f1:g} Hz, {p.mode}, transition {p.transition_frac * 100:g} %, seed {p.seed}"

    def suggested_name(self):
        if self.params is None:
            return "fsk.wav"
        p = self.params
        tail = "instant" if p.mode == "instant" else f"gentle{p.transition_frac * 100:g}"
        return f"fsk_{tail}_{p.rate:g}baud.wav"
