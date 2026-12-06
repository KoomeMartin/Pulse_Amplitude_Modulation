"""GeneratorTabBase: workflow shared by the PAM and FSK tabs (generate, plot, save WAV, analyze)."""
import os
import tempfile
import tkinter as tk
from tkinter import filedialog, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

import audio_io
from pam_dsp import A_PEAK, FS
from ui_common import LogPane, PathField, guarded


class GeneratorTabBase(ttk.Frame):
    """Subclasses add scheme controls in self.scheme_frame and implement read_params/build/decorate."""

    scheme = "gen"
    default_shown = 20
    two_axes = False

    def __init__(self, master, analyzer=None, notebook=None):
        super().__init__(master)
        self.analyzer, self.notebook = analyzer, notebook
        self.params = self.samples = self.info = None
        self.saved_path = None
        self.seed_var = tk.StringVar(value="1")
        self.nsym_var = tk.StringVar(value=str(self.default_symbols))
        self.src_var = tk.StringVar(value="random")
        self.bits_var = tk.StringVar(value="1011 0010")
        self.shown_var = tk.StringVar(value=str(self.default_shown))
        self.start_var = tk.StringVar(value="1")
        self.bound_var = tk.BooleanVar(value=True)
        self.stale_var = tk.StringVar(value="")
        self.duration_var = tk.StringVar(value="")
        self._build_common()
        self.log = self.log_pane
        self._redraw()

    # ------------------------------------------------------------------ UI
    def _build_common(self):
        self.scheme_frame = ttk.Frame(self)
        self.scheme_frame.pack(fill="x", padx=4, pady=2)
        self.build_scheme_controls(self.scheme_frame)

        g = ttk.LabelFrame(self, text="Data and length")
        g.pack(fill="x", padx=4, pady=2)
        ttk.Radiobutton(g, text="Random bits", value="random", variable=self.src_var,
                        command=self._mark_stale).grid(row=0, column=0, padx=4)
        ttk.Radiobutton(g, text="Custom bits:", value="custom", variable=self.src_var,
                        command=self._mark_stale).grid(row=0, column=1)
        ttk.Entry(g, textvariable=self.bits_var, width=24).grid(row=0, column=2, padx=4)
        ttk.Label(g, text="Seed:").grid(row=0, column=3, sticky="e")
        ttk.Entry(g, textvariable=self.seed_var, width=7).grid(row=0, column=4, padx=4)
        ttk.Label(g, text="Symbols:").grid(row=0, column=5, sticky="e")
        ttk.Entry(g, textvariable=self.nsym_var, width=7).grid(row=0, column=6, padx=4)
        ttk.Label(g, textvariable=self.duration_var).grid(row=0, column=7, padx=6)
        for v in (self.seed_var, self.nsym_var, self.src_var, self.bits_var):
            self.watch(v)

        b = ttk.Frame(self)
        b.pack(fill="x", padx=4, pady=2)
        ttk.Button(b, text="Generate", command=self.on_generate).pack(side="left", padx=2)
        self.save_btn = ttk.Button(b, text="Save WAV...", command=self.on_save)
        self.save_btn.pack(side="left", padx=2)
        self.an_btn = ttk.Button(b, text="Analyze spectrum →", command=self.on_analyze)
        self.an_btn.pack(side="left", padx=2)
        ttk.Label(b, textvariable=self.stale_var, foreground="#b36b00").pack(side="left", padx=8)
        self.path_field = PathField(b, on_browse=None, button_text="Last file", width=30)
        self.path_field.button.state(["disabled"])
        self.path_field.pack(side="left", fill="x", expand=True, padx=4)
        self.save_btn.state(["disabled"])
        self.an_btn.state(["disabled"])

        self.fig = Figure(figsize=(6, 3.4), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        tb = ttk.Frame(self)
        tb.pack(fill="x")
        NavigationToolbar2Tk(self.canvas, tb, pack_toolbar=True).update()

        v = ttk.Frame(self)
        v.pack(fill="x", padx=4)
        ttk.Label(v, text="Symbols shown:").pack(side="left")
        e = ttk.Entry(v, textvariable=self.shown_var, width=6)
        e.pack(side="left", padx=2)
        ttk.Label(v, text="Start at symbol:").pack(side="left")
        e2 = ttk.Entry(v, textvariable=self.start_var, width=7)
        e2.pack(side="left", padx=2)
        for w in (e, e2):
            w.bind("<Return>", lambda ev: self._redraw())
            w.bind("<FocusOut>", lambda ev: self._redraw())
        ttk.Button(v, text="Show all", command=self.show_all).pack(side="left", padx=4)
        ttk.Checkbutton(v, text="Symbol boundaries", variable=self.bound_var,
                        command=self._redraw).pack(side="left", padx=4)
        self.extra_var = tk.StringVar(value="")
        ttk.Label(v, textvariable=self.extra_var).pack(side="left", padx=8)

        self.log_pane = LogPane(self, height=6)
        self.log_pane.pack(fill="x", padx=4, pady=4)

    # --------------------------------------------------------- subclass API
    default_symbols = 1000

    def build_scheme_controls(self, parent):
        raise NotImplementedError

    def read_params(self):
        """Validate widgets and return a params object (raise ValueError with a message if invalid)."""
        raise NotImplementedError

    def build(self, params):
        raise NotImplementedError

    def decorate(self, axes, lo, hi):
        """Add scheme-specific annotation to the plotted axes."""

    def title(self):
        return ""

    def suggested_name(self):
        return f"{self.scheme}.wav"

    def describe(self, params, info):
        return ""

    # ---------------------------------------------------------------- state
    def watch(self, var):
        var.trace_add("write", lambda *a: self._mark_stale())

    def _mark_stale(self):
        if self.samples is not None:
            self.stale_var.set("⚠ settings changed - press Generate")
        self.update_readouts()

    def update_readouts(self):
        """Hook for subclasses to refresh derived read-outs."""

    def read_common(self):
        """Return (n_symbols, seed, custom_bits_or_None); raise ValueError if invalid."""
        try:
            n = int(self.nsym_var.get())
        except ValueError:
            raise ValueError("symbols must be an integer") from None
        try:
            seed = int(self.seed_var.get())
        except ValueError:
            raise ValueError("seed must be an integer") from None
        bits = self.bits_var.get() if self.src_var.get() == "custom" else None
        return n, seed, bits

    # -------------------------------------------------------------- actions
    @guarded
    def on_generate(self):
        try:
            params = self.read_params()
            x, info = self.build(params)
        except ValueError as exc:
            self.log.error(str(exc))
            return False
        self.params, self.samples, self.info = params, x, info
        self.saved_path = None
        self.stale_var.set("")
        self.save_btn.state(["!disabled"])
        self.an_btn.state(["!disabled"])
        self.start_var.set("1")
        self._redraw()
        self.log.info(f"generated: {self.describe(params, info)}; Rsym={info['r_sym']:g} baud, "
                      f"Rbit={info['r_bit']:g} bit/s, {info['n_samples']} samples "
                      f"({info['duration']:.3f} s), peak={info['peak']} (limit {A_PEAK})")
        if not info["integer_ns"]:
            self.log.info(f"INFO: {info['ns']:.4f} samples/symbol is not an integer; "
                          "symbol starts are floor(k*Fs/R) so the average rate is exact")
        self.duration_var.set(f"= {info['duration']:.2f} s")
        return True

    @guarded
    def on_save(self, path=None):
        """Save the generated waveform as 48 kHz 16-bit WAV (dialog if path is None)."""
        if self.samples is None:
            self.log.error("nothing to save: press Generate first")
            return False
        if path is None:
            path = filedialog.asksaveasfilename(title="Save WAV", defaultextension=".wav",
                                                filetypes=[("WAV audio (*.wav)", "*.wav")],
                                                initialfile=self.suggested_name())
            if not path:
                self.log.info("save cancelled")
                return False
        if not path.lower().endswith(".wav"):
            path += ".wav"
        try:
            audio_io.save_wav_int16(path, self.samples, FS)
        except Exception as exc:  # noqa: BLE001
            self.log.error(f"save failed: {exc}")
            return False
        self.saved_path = os.path.abspath(path)
        self.path_field.set(self.saved_path)
        self.log.info(f"file saved: {self.saved_path}")
        return True

    @guarded
    def on_analyze(self):
        """Write the waveform (if not saved yet) and load it into the Power Spectrum tab."""
        if self.samples is None or self.analyzer is None:
            self.log.error("nothing to analyze: press Generate first")
            return False
        path = self.saved_path
        if path is None:
            path = os.path.join(tempfile.gettempdir(), self.suggested_name())
            try:
                audio_io.save_wav_int16(path, self.samples, FS)
            except Exception as exc:  # noqa: BLE001
                self.log.error(f"could not write temporary file: {exc}")
                return False
            self.path_field.set(path)
        if self.analyzer.load_file(path):
            self.log.info(f"sent to Power Spectrum: {path}")
            if self.notebook is not None:
                self.notebook.select(self.analyzer)
            return True
        self.log.error("Power Spectrum tab could not load the file (see its log)")
        return False

    def show_all(self):
        if self.info is not None:
            self.shown_var.set(str(len(self.info["starts"]) - 1))
            self.start_var.set("1")
            self._redraw()

    # ------------------------------------------------------------- drawing
    def _view_range(self):
        starts = self.info["starts"]
        n = len(starts) - 1
        try:
            shown = max(1, min(int(self.shown_var.get()), n))
            first = max(1, min(int(self.start_var.get()), n))
        except ValueError:
            self.log.error("symbols shown / start must be integers")
            shown, first = self.default_shown, 1
        last = min(n, first + shown - 1)
        return first, last, int(starts[first - 1]), int(starts[last])

    def _redraw(self):
        self.fig.clf()
        if self.samples is None:
            ax = self.fig.add_subplot(111)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.text(0.5, 0.5, "Set the controls and press Generate", ha="center", va="center",
                    transform=ax.transAxes)
            self.canvas.draw_idle()
            return
        first, last, lo, hi = self._view_range()
        if self.two_axes:
            axes = list(self.fig.subplots(2, 1, sharex=True, gridspec_kw=dict(height_ratios=[3, 2])))
        else:
            axes = [self.fig.add_subplot(111)]
        t = np.arange(lo, hi) / FS * 1000
        ax = axes[0]
        ax.plot(t, self.samples[lo:hi], lw=1)
        if hi - lo < 400:
            ax.plot(t, self.samples[lo:hi], "o", ms=2.5)
        ax.set_ylabel("Sample value (int16)")
        ax.grid(True, alpha=0.3)
        for a in axes:
            if self.bound_var.get():
                for s in self.info["starts"][first - 1:last + 1]:
                    a.axvline(s / FS * 1000, color="gray", lw=0.5, ls=":")
        self.decorate(axes, lo, hi)
        axes[-1].set_xlabel("Time (ms)")
        ax.set_title(self.title(), fontsize=9)
        ax.set_xlim(lo / FS * 1000, max(hi, lo + 1) / FS * 1000)
        self.fig.tight_layout()
        self.canvas.draw_idle()
