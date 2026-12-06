"""PAM tab: PAMTab(ttk.Frame). DSP lives in pam_dsp.py."""
import tkinter as tk
from tkinter import ttk

from gen_common import GeneratorTabBase
from pam_dsp import (A_PEAK, DEFAULT_WIDTH, SHAPE_NAMES, SHAPES, PAMParams, build_pam, theory_first_null)

NAME_TO_SHAPE = {v: k for k, v in SHAPE_NAMES.items()}


class PAMTab(GeneratorTabBase):
    """Pulse Amplitude Modulation generator: 2/4 levels, RZ rect/triangular/half-sine pulses."""

    scheme = "pam"
    default_shown = 20
    default_symbols = 2000

    def build_scheme_controls(self, f):
        self.levels_var = tk.StringVar(value="2")
        self.shape_var = tk.StringVar(value=SHAPE_NAMES["rect"])
        self.width_var = tk.StringVar(value="50")
        self.mode_var = tk.StringVar(value="bit")
        self.rate_var = tk.StringVar(value="1000")
        self.derived_var = tk.StringVar()
        g = ttk.LabelFrame(f, text="PAM")
        g.pack(fill="x")
        ttk.Label(g, text="Levels:").grid(row=0, column=0, sticky="e")
        for i, v in enumerate(("2", "4")):
            ttk.Radiobutton(g, text=f"{v}-level", value=v, variable=self.levels_var).grid(row=0, column=1 + i)
        ttk.Label(g, text="Pulse shape:").grid(row=0, column=3, sticky="e", padx=(10, 0))
        box = ttk.Combobox(g, textvariable=self.shape_var, values=[SHAPE_NAMES[s] for s in SHAPES],
                           width=18, state="readonly")
        box.grid(row=0, column=4, padx=4)
        box.bind("<<ComboboxSelected>>", lambda e: self._on_shape())
        ttk.Label(g, text="Pulse width (% of symbol):").grid(row=0, column=5, sticky="e", padx=(10, 0))
        ttk.Entry(g, textvariable=self.width_var, width=5).grid(row=0, column=6, padx=4)
        ttk.Label(g, text="Rate means:").grid(row=1, column=0, sticky="e")
        ttk.Radiobutton(g, text="Symbol rate", value="symbol", variable=self.mode_var).grid(row=1, column=1)
        ttk.Radiobutton(g, text="Bit rate (constant data rate)", value="bit",
                        variable=self.mode_var).grid(row=1, column=2, columnspan=2, sticky="w")
        ttk.Label(g, text="Rate (Hz):").grid(row=1, column=4, sticky="e")
        ttk.Entry(g, textvariable=self.rate_var, width=8).grid(row=1, column=5, sticky="w", padx=4)
        ttk.Label(g, textvariable=self.derived_var).grid(row=2, column=0, columnspan=7, sticky="w", padx=4)
        for v in (self.levels_var, self.shape_var, self.width_var, self.mode_var, self.rate_var):
            self.watch(v)
        self.update_readouts()

    def _on_shape(self):
        self.width_var.set(str(round(DEFAULT_WIDTH[NAME_TO_SHAPE[self.shape_var.get()]] * 100)))

    def read_params(self):
        n, seed, bits = self.read_common()
        try:
            rate = float(self.rate_var.get())
            width = float(self.width_var.get()) / 100
        except ValueError:
            raise ValueError("rate and pulse width must be numbers") from None
        return PAMParams(levels=int(self.levels_var.get()), shape=NAME_TO_SHAPE[self.shape_var.get()],
                         width_frac=width, rate_mode=self.mode_var.get(), rate=rate,
                         n_symbols=n, seed=seed, bits=bits)

    def build(self, params):
        x, info = build_pam(params)
        if params.bits_per_symbol == 2 and info["bits"].size % 2:
            self.log.info("odd number of bits padded")
        return x, info

    def update_readouts(self):
        try:
            p = self.read_params()
            self.derived_var.set(f"Symbol rate {p.r_sym:g} baud, bit rate {p.r_bit:g} bit/s, "
                                 f"{p.fs / p.r_sym:.2f} samples/symbol   |   theory: first spectral null "
                                 f"≈ {theory_first_null(p):.0f} Hz")
        except (ValueError, KeyError, ZeroDivisionError):
            self.derived_var.set("(enter valid numbers to see derived rates)")

    def decorate(self, axes, lo, hi):
        ax = axes[0]
        p = self.params
        levels = [1, -1] if p.levels == 2 else [1, 1 / 3, -1 / 3, -1]
        for v in levels:
            ax.axhline(v * A_PEAK, color="C3", lw=0.6, ls="--")
        ax.set_ylim(-1.15 * A_PEAK, 1.15 * A_PEAK)
        self.extra_var.set(f"theory first null ≈ {theory_first_null(p):.0f} Hz")

    def title(self):
        p = self.params
        return (f"PAM {p.levels}-level, {SHAPE_NAMES[p.shape]}, width {p.width_frac * 100:g} %, "
                f"{p.r_sym:g} baud ({p.r_bit:g} bit/s)")

    def describe(self, p, info):
        return f"{p.levels}-level PAM, {SHAPE_NAMES[p.shape]}, width {p.width_frac * 100:g} %, seed {p.seed}"

    def suggested_name(self):
        if self.params is None:
            return "pam.wav"
        p = self.params
        return f"pam{p.levels}_{p.shape}_{p.r_sym:g}baud.wav"
