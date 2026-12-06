# Lab 4 — PAM / FSK Modulation Explorer: Design

Companion to `requirements_v2.md`. Requirement IDs (e.g. `PAM-3`) point back to it.

---

## 1. Big picture

Three tabs sit in one window. Two of them **generate** a 48 kHz WAV file (PAM, FSK); the third **analyzes** any WAV and measures the 20 dB bandwidth. The generators and the analyzer never talk to each other directly except through one narrow hook: `PowerSpecTab.load_file(path)`.

```
┌───────────────────────────── lab4_app.py (main window, ttk.Notebook) ─────────────────────────────┐
│                                                                                                   │
│   ┌──────────────┐        ┌──────────────┐        ┌──────────────────────────────────┐            │
│   │   PAM tab    │        │   FSK tab    │        │        Power Spectrum tab        │            │
│   │  (pam_tab)   │        │  (fsk_tab)   │        │        (powerspec_tab)           │            │
│   │ controls +   │        │ controls +   │        │ file/params/modes/plot/log       │            │
│   │ time plot    │        │ time plot    │        │ + 20 dB bandwidth panel          │            │
│   └──────┬───────┘        └──────┬───────┘        └───────────────▲──────────────────┘            │
│          │ "Analyze spectrum →"  │                                │ load_file(path)               │
│          └───────────────────────┴────────────────────────────────┘                               │
└──────────┬───────────────────────┬────────────────────────────────┬───────────────────────────────┘
           │ calls                 │ calls                          │ calls
   ┌───────▼────────┐      ┌───────▼────────┐             ┌─────────▼──────────┐   ┌───────────────┐
   │   pam_dsp.py   │      │   fsk_dsp.py   │             │  powerspec_dsp.py  │   │ bandwidth.py  │
   │ symbols, pulses│      │ phase, tones   │             │ T-matrix, FFT PSD, │   │ 20 dB BW from │
   │ waveform build │      │ waveform build │             │ window, blocks,avg │   │ avg spectrum  │
   └───────┬────────┘      └───────┬────────┘             └─────────┬──────────┘   └───────▲───────┘
           └───────────┬───────────┘                                │                      │
                ┌──────▼───────┐                                    └──────────────────────┘
                │  wav_io.py   │◄────── also used by powerspec_dsp for loading
                │ read/write   │
                └──────────────┘
          (everything in the bottom row is pure numpy/scipy — no tkinter)

   run_experiments.py  ──►  pam_dsp / fsk_dsp / powerspec_dsp / bandwidth   ──►  results.csv + PNGs
```

**Design rules**
1. *DSP is pure.* Arrays in, arrays out, no tkinter, no global state (NFR-4, NFR-6). Everything is unit-testable and reusable by `run_experiments.py`.
2. *Tabs are thin.* A tab reads widgets → builds a parameter object → calls DSP → draws → logs. No math in widget code.
3. *One shared helper layer* for logging, validated entries, wrapped path fields and file-save dialogs, so all three tabs behave identically (APP-3, APP-5, NFR-2).
4. *Generators are independent of tabs* so merging PAM+FSK into one tab (decision D-1) is a UI-only change.

---

## 2. File and module layout

```
Lab 4/
├─ lab4_app.py              main window, notebook, wiring of the three tabs
├─ ui_common.py             LogPane, PathField, NumberEntry, SaveDialogs, PlotPane (tk/mpl helpers)
├─ pam_tab.py               PAMTab(ttk.Frame)
├─ fsk_tab.py               FSKTab(ttk.Frame)
├─ powerspec_tab.py         PowerSpecTab(ttk.Frame)   ← per requirements_xform_powerspec_v2.txt
├─ gen_common.py            GeneratorTabBase: shared Generate/Save/Analyze/stale logic (PAM-6..12, FSK-6)
│
├─ wav_io.py                read_wav(), write_wav16()
├─ pam_dsp.py               PAMParams, make_bits, map_symbols, pulse, build_pam
├─ fsk_dsp.py               FSKParams, freq_trajectory, build_fsk
├─ powerspec_dsp.py         tmatrix, transform_fft, power_block, make_window, blockify,
│                           avg_power, to_db, spectrogram_power
├─ bandwidth.py             bw20(freq, power, mode) -> BWResult
│
├─ run_experiments.py       headless sweeps → results.csv + figures
├─ tests/
│   ├─ test_powerspec.py    E1–E13 (from the spectrum spec)
│   ├─ test_pam.py          T-P*, T-G*
│   ├─ test_fsk.py          T-F*
│   ├─ test_bandwidth.py    T-B*
│   └─ test_integration.py  T-I* (tk root created, not shown)
├─ requirements_v2.md
└─ design.md
```

---

## 3. Data flow (end to end)

```
 user sets controls                       DSP (pure)                          output
 ─────────────────                        ──────────                          ──────
 levels, shape, width, rate,   ──►  PAMParams ──► make_bits ──► map_symbols ──► build_pam ──► int16[ ]
 data source, seed, length                                                       │
                                                                                 ├──► time-domain plot (PAMTab)
                                                                                 └──► write_wav16() ──► file.wav
                                                                                                   │
                                      "Analyze spectrum →" ─────────► PowerSpecTab.load_file(path)◄┘
                                                                         │
                                                       read_wav ─► channel select ─► float [-1,1]
                                                                         │
                                       blockify(N) ─► window ─► transform_fft ─► power_block
                                                                         │
                                          single block │ avg_power │ spectrogram_power
                                                                         │
                                             to_db(floor) ─► matplotlib plot (TkAgg)
                                                                         │
                                               avg_power ─► bw20() ─► "20 dB bandwidth" panel
```

---

## 4. Shared plumbing

### 4.1 `ui_common.py`

| Class | Responsibility | Requirement |
|---|---|---|
| `LogPane(ttk.Frame)` | Read-only scrolled `Text`; `info(msg)`, `error(msg)`; timestamp `HH:MM:SS LEVEL`; `error` lines red tag | APP-3 |
| `PathField(ttk.Frame)` | Read-only `Label`/`Text` with `wraplength` bound to `<Configure>` width, `break` mid-word; `set(path)` | APP-5, E13 |
| `NumberEntry` | `ttk.Entry` + validation on Enter/FocusOut, bounds, int/float, on failure restores last good value and calls `log.error` | NFR-2 |
| `PlotPane(ttk.Frame)` | `Figure` + `FigureCanvasTkAgg` + `NavigationToolbar2Tk`; `figure` attribute for saving | PAM-13 |
| `ask_save(default_ext, filetypes, suggested)` | Wrapper around `asksaveasfilename`; returns `None` on cancel; **injectable** (`path=` override) so tests can bypass the dialog | PAM-9, E10 |

Logging is per tab: every tab constructs its own `LogPane` and passes it to its helpers; no shared logger.

### 4.2 `GeneratorTabBase` (`gen_common.py`)

PAM and FSK tabs have identical workflow, so the workflow is implemented once:

```
class GeneratorTabBase(ttk.Frame):
    # subclass supplies:
    def read_params(self) -> Params | None      # validates widgets; logs errors; None if invalid
    def build(self, params) -> np.ndarray       # calls pam_dsp / fsk_dsp
    def draw_time_plot(self, x, params): ...
    def suggested_filename(self, params) -> str

    # base implements:
    def on_generate(self)        # read_params → build → store → draw → log → clear stale
    def on_param_changed(self)   # mark stale (and optionally auto-regenerate if <5 s)
    def on_save(self, path=None) # ask_save → write_wav16 → log
    def on_analyze(self)         # ensure file on disk (save or temp) → analyzer.load_file(path) → notebook.select
```

State kept on the tab object (APP-4): `self.params`, `self.samples` (int16), `self.last_path`, `self.stale`. Tab switching only hides frames, so state survives.

`on_analyze` obtains the analyzer by an injected reference (`PAMTab(parent, analyzer=power_tab, notebook=nb)`), which is the only coupling between tabs.

---

## 5. PAM design (`pam_dsp.py`, `pam_tab.py`)

### 5.1 Parameters

```
@dataclass(frozen=True)
class PAMParams:
    levels: int            # 2 or 4
    shape: str             # "rect" | "tri" | "halfsine"
    width_frac: float      # 0.10 .. 0.90 (rect) / 1.00 (tri, halfsine)
    rate_mode: str         # "symbol" | "bit"
    rate: float            # Hz meaning depends on rate_mode
    n_symbols: int
    seed: int
    bits: str | None       # custom bit string or None for random
    fs: int = 48000
    # derived (properties): bits_per_symbol, r_sym, r_bit, ns (=fs/r_sym)
```

### 5.2 Algorithm — `build_pam(params) -> (int16 samples, info)`

1. **Bits.** `make_bits(n_bits, seed, custom)`: `numpy.random.default_rng(seed).integers(0,2,n_bits)` or custom string repeated cyclically. `n_bits = n_symbols × bits_per_symbol`.
2. **Symbols.** `map_symbols(bits, levels)` → float array in {−1, −1/3, +1/3, +1}.
   - 2-level: `2*b − 1`.
   - 4-level: pair bits `(b1 b0)` → lookup `[−1, −1/3, +1/3, +1]` indexed by Gray order: `00→0, 01→1, 11→2, 10→3`.
3. **Pulse table.** `pulse(shape, W)`:
   - rect `ones(W)`, tri `1−|2n/W−1|`, halfsine `sin(πn/W)`, with `n = arange(W)`; peak normalised to 1.
4. **Timing.** `starts[k] = floor(k·fs/r_sym)`; `W_k = round(width_frac·fs/r_sym)` for the symbols. For integer `ns` all `W_k` are equal (one pulse table reused). For non-integer `ns` the width pattern repeats with a short period (at most 3 distinct widths in practice) → build a dict of pulse tables keyed by `W`. Total length `total = starts[-1] + ns_ceil`.
5. **Place pulses, vectorised.**
   ```
   out = zeros(total)
   for each distinct W:                         # 1–3 iterations, not per-symbol
       idx   = starts[ W_k == W ]
       cols  = idx[:,None] + arange(W)[None,:]  # (K × W) sample indices
       out[cols] = symbols[W_k==W][:,None] * pulse_W[None,:]
   ```
   (Slots never overlap because `W ≤ ns` floors; verified by test T-P3.)
6. **Scale and quantise.** `x = round(out / max|out| · A_PEAK)` cast to `int16`. Peak is forced to exactly `A_PEAK` (GLB-1). For 4-level the ±1/3 symbols then land at ±7 282 (`round(21845/3)`).
7. **Return** samples plus an `info` dict (`r_sym, r_bit, ns, n_samples, duration, peak`) used for logging (PAM-8) and the plot title.

### 5.3 PAM tab layout

```
┌ PAM ─────────────────────────────────────────────────────────────────────────┐
│ Levels ◉2 ○4   Shape [Rectangular ▾]  Width [ 50 ]%        Rate mode ○Symbol ◉Bit │
│ Rate [1000] Hz  [──slider──]   → Ns = 48.0, R_sym = 1000, R_bit = 1000       │
│ Data ◉Random ○Custom [..............]  Seed [1]   Symbols [2000] / Dur [2.0] s │
│ [Generate]  [Save WAV…]  [Analyze spectrum →]        (stale ⚠)               │
│ ┌───────────────────── time-domain plot (toolbar) ────────────────────────┐   │
│ │ first N symbols, level lines, symbol boundaries, dots if <400 samples   │   │
│ └─────────────────────────────────────────────────────────────────────────┘   │
│ Symbols shown [20] [Show all]  Start symbol [1]   ☑ boundaries   Theory: null ≈ … Hz │
│ ┌ Log ────────────────────────────────────────────────────────────────────┐   │
└──────────────────────────────────────────────────────────────────────────────┘
```

Width control limits are re-applied whenever `shape` changes (PAM-3). The Rate mode radio re-labels the entry ("Symbol rate" / "Bit rate") and recomputes the derived read-outs.

---

## 6. FSK design (`fsk_dsp.py`, `fsk_tab.py`)

### 6.1 Parameters
```
@dataclass(frozen=True)
class FSKParams:
    f0: float = 4000.0; f1: float = 8000.0
    mode: str                # "instant" | "gentle"
    transition_frac: float   # 0.1 .. 1.0 (gentle only)
    rate: float              # symbols = bits per second (50 .. 4000)
    n_symbols: int; seed: int; bits: str | None
    fs: int = 48000
```

### 6.2 Common step — symbol timing
Same `starts[k] = floor(k·fs/rate)` as PAM, giving a per-sample symbol index `sym_idx[n]` (via `numpy.searchsorted(starts, arange(total), 'right') − 1`). The bit stream is mapped to the per-sample sequence `b[n] = bits[sym_idx[n]]` ∈ {0,1}.

### 6.3 Instantaneous mode
```
f_k      = where(b[n]==0, f0, f1)
x[n]     = A_PEAK · sin(2π f_k[n] · n / fs)
```
Two free-running oscillators evaluated at the global sample time and gated by the bit: the waveform may jump at boundaries (decision D-6). This is the "instantaneous frequency transition" case.

### 6.4 Gentle (continuous phase) mode
1. Frequency target `s[n] = b[n]` (0/1 steps).
2. Smooth with a raised-cosine ramp. For each boundary at sample index `m` between differing bits, replace the step with
   `s = s_prev + (s_next − s_prev)·½(1 − cos(π u))`, `u = clip((n − (m − h))/(2h), 0, 1)`, with half-width `h = transition_frac · ns / 2` samples. Vectorised equivalently as a convolution of the step sequence with a normalised raised-cosine kernel of length `2h` (sum = 1): `s = np.convolve(b, kernel, mode='same')` (edge handled by padding with the first/last bit). The kernel is a unit-area raised-cosine pulse so `s ∈ [0,1]`.
3. `f_inst[n] = f0 + (f1 − f0)·s[n]`.
4. Phase `φ[n] = 2π/fs · cumsum(f_inst)`; `x[n] = A_PEAK · sin(φ[n])`.

Properties used by tests: phase is continuous and monotonic; `f_inst ∈ [f0, f1]`; no sample step exceeds `2π·f1/fs·A_PEAK`. When `transition_frac → 0` the kernel degenerates to a delta and the output is classical continuous-phase FSK with abrupt frequency steps.

### 6.5 Scaling
Amplitude is exactly `A_PEAK`, round-to-nearest to `int16` (FSK-7).

### 6.6 FSK tab layout
Same layout as PAM minus Levels/Shape/Width, plus `f0`, `f1`, a "Transition" radio (Gentle / Instantaneous), a "Transition %" slider (disabled when Instantaneous), and an instantaneous-frequency sub-plot (`f_inst(t)` with lines at f0, f1 — available because `fsk_dsp` returns it alongside the samples).

---

## 7. Spectrum analyzer design (`powerspec_dsp.py`, `powerspec_tab.py`)

The analyzer follows `requirements_xform_powerspec_v2.txt`; this section only records implementation structure and the two additions (`load_file`, bandwidth panel).

### 7.1 DSP functions (pure)

| Function | Spec | Notes |
|---|---|---|
| `tmatrix(N)` | B2–B6 | Test only (E1, E2) |
| `transform_fft(x_blocks)` | B7 | `rfft` along axis 1; returns `(M, N)` real coefficients |
| `power_block(c, N)` | B8 | `(M, N/2+1)` |
| `make_window(name, N)` | B9 | `scipy.signal.get_window(..., fftbins=True)`; returns window and `sum(w²)/N` |
| `blockify(x, N)` | B10 | zero-pad to `M·N`, reshape `(M, N)`; `M = ceil(L/N)` |
| `spectra(x, N, window)` | B8–B10 | blockify → window → rfft → power ÷ `sum(w²)/N`; **linear** `(M, N/2+1)` |
| `avg_power(P)` | B12 | `P.mean(axis=0)` (linear) |
| `to_db(P, floor)` | C6 | `10 log10(P/Pmax)`, clipped to floor; handles `Pmax == 0` |
| `freq_axis(N, fs)` | B11 | `arange(N/2+1)·fs/N` |
| `load_samples(path, ...)` | C1 | uses `wav_io.read_wav` or Pillow for images |

`spectra()` is called once per parameter change and cached on the tab (`self._P`), so switching between single/average/spectrogram views, scale, or frequency range redraws without recomputation (the spec's "range is display only").

### 7.2 Tab state and callbacks
State: `path, kind(wav|image), samples, fs, channel/row/col, N, window, mode, block, scale, floor, f_lo, f_hi, _P`. Every control callback → validate → update state → `self._recompute_if_needed()` → `self._redraw()` → log. Defaults per E11.

### 7.3 Added hook: `load_file(path)` (SPEC-3)
```
def load_file(self, path):
    # identical to Browse's success path
    self.path_field.set(path)
    self._load_and_parse(path)     # header, samples, fs read-only, channel selector state
    self.block = 1; self.f_lo, self.f_hi = 0, fs/2
    self._recompute(); self._redraw(); self.log.info("file loaded: ...")
```
`on_browse()` simply calls `ask_open()` then `load_file(path)`, so there is a single load path.

### 7.4 Added panel: 20 dB bandwidth (MEAS-4)
After every redraw in **Average** mode: `res = bandwidth.bw20(freq, avg_power)`; update labels (lower edge, upper edge, outer BW, main-lobe BW), draw dashed −20 dB line and edge markers on the axes, log INFO. In other modes the labels show "—". Headline selection (outer/main-lobe) is a radio button bound to the displayed headline value only.

---

## 8. Bandwidth measurement (`bandwidth.py`)

```
@dataclass
class BWResult:
    lower: float; upper: float          # outer edges (Hz)
    outer_bw: float                     # upper − lower
    main_lo: float; main_hi: float      # contiguous region around the peak
    main_bw: float
    bin_width: float; n_blocks: int | None
    ref_db: float                       # 0 dB reference (peak)
    ok: bool; note: str
```

Algorithm `bw20(freq, P)`:
1. `L = 10 log10(P / P.max())`  (zeros → −inf; fine).
2. `inband = L >= −20`.
3. **Outer:** `i_lo = first True`, `i_hi = last True`.
   Edge refinement by linear interpolation of `L` between bin `i_hi` and `i_hi+1` for the upper edge (and `i_lo−1`, `i_lo` for the lower), solving `L = −20` (MEAS-2). If `i_hi` is the last bin the spectrum never falls below −20 dB → `ok=False`, note "no upper crossing: raise Fs or lower rate".
4. **Main lobe:** `ip = argmax(P)`; walk left/right from `ip` until `inband` turns False; interpolate both crossings.
5. For baseband PAM the lower edge is generally 0; the lower-edge line is reported as 0 Hz and BW equals upper edge.

Because bin width is `Fs/N`, results carry `bin_width` and the UI shows it (MEAS-5).

---

## 9. Application shell (`lab4_app.py`)

```
root = tk.Tk(); root.title("Lab 4 — PAM / FSK Explorer")
nb   = ttk.Notebook(root)
power = PowerSpecTab(nb)
pam   = PAMTab(nb, analyzer=power, notebook=nb)
fsk   = FSKTab(nb, analyzer=power, notebook=nb)
nb.add(pam, text="PAM"); nb.add(fsk, text="FSK"); nb.add(power, text="Power Spectrum")
nb.pack(fill="both", expand=True)
root.mainloop()
```

Merging PAM and FSK into one tab (decision D-1 alternative) means constructing one `ModTab` containing a scheme selector that swaps in the PAM or FSK parameter panel and the matching `build` function; `GeneratorTabBase` and the DSP modules are untouched.

---

## 10. Experiment runner (`run_experiments.py`)

Headless; imports only the DSP modules.

```
for each experiment in EXPERIMENTS:          # Q1a, Q1b, Q1c, Q5, Q6 from requirements §9
    x   = build_pam(...) / build_fsk(...)
    P   = spectra(x/32768, N=4096, window="hann")      # same pipeline as the tab
    res = bw20(freq_axis(4096, 48000), avg_power(P))
    rows.append({scheme, levels, shape, width, rate_mode, r_sym, r_bit, mode, transition,
                 lower, upper, outer_bw, main_bw, n_blocks})
write results.csv
make figures:  BW vs rate (per shape), 2- vs 4-level at fixed bit rate, FSK gentle vs instant overlaid spectra
```

The same `spectra`/`bw20` functions are used by the GUI, so table values match what a user sees in the tab. The figures and table feed straight into the findings write-up (QA-1).

Planned sweeps (all N = 4096, Hann, ≥ 2 000 symbols, seed 1):

| Question | Sweep | Metric |
|---|---|---|
| 1a | shape ∈ {rect50, rect90, tri100, sine100}, 2-level, 1 000 baud | outer & main-lobe BW |
| 1b | rate ∈ {500, 1000, 2000, 4000} × shape | BW vs rate; slope |
| 1c | bit rate ∈ {2000, 4000, 8000}; levels ∈ {2, 4} (fixed bit rate) and symbol rate fixed (contrast) | BW ratios |
| 5 | mode ∈ {instant, gentle 25/50/100 %}, 500 baud | outer & band edges |
| 6 | rate ∈ {100, 250, 500, 1000, 2000} for both modes | BW vs rate |

---

## 11. Error handling and logging

| Situation | Behaviour |
|---|---|
| Invalid numeric entry | `NumberEntry` restores last good value; `log.error("rate must be 100..12000, got 50")` |
| Bad bit string | `log.error`; no state change |
| Save dialog cancelled | `log.info("save cancelled")` |
| WAV write fails (permission, path) | `log.error(reason)`; waveform stays in memory |
| Analyzer cannot open/parse a file | `log.error` in the Power Spectrum tab's log; previous state kept (spec A4) |
| Unexpected exception inside a callback | Each public callback wrapped by `@safe` decorator: catches `Exception`, logs `ERROR` with the message, never re-raises into Tk |

Each tab logs to its own pane. "Analyze spectrum →" logs a line in the **generator's** log ("sent to Power Spectrum: path") and the analyzer logs its own load result.

---

## 12. Test strategy

| Layer | File | Covers |
|---|---|---|
| Spectrum spec | `test_powerspec.py` | E1–E13 |
| WAV + PAM | `test_pam.py` | T-G1–G3, T-P1–P7 |
| FSK | `test_fsk.py` | T-F1–F5 |
| Bandwidth | `test_bandwidth.py` | T-B1–B4 |
| Integration | `test_integration.py` | T-I1–I3 (a hidden `tk.Tk()`; skipped automatically if no display) |

Build order is chosen so that each step is verifiable on its own:

1. `wav_io` + tests → 2. `powerspec_dsp` + E1–E10 → 3. `bandwidth` + T-B → 4. `pam_dsp` + T-P → 5. `fsk_dsp` + T-F → 6. `ui_common` → 7. `powerspec_tab` (E11–E13) → 8. `gen_common` + `pam_tab` → 9. `fsk_tab` → 10. `lab4_app` + integration tests → 11. `run_experiments` → write findings.

---

## 13. Requirement-to-module map

| Requirement | Module(s) |
|---|---|
| GLB-1, GLB-2, GLB-3 | `pam_dsp`, `fsk_dsp`, `wav_io` |
| APP-1 … APP-6 | `lab4_app`, `ui_common` |
| PAM-1 … PAM-12 | `pam_dsp`, `pam_tab`, `gen_common` |
| PAM-13 … PAM-17 | `pam_tab`, `ui_common.PlotPane` |
| FSK-1 … FSK-8 | `fsk_dsp`, `fsk_tab`, `gen_common` |
| SPEC-1 … SPEC-6 | `powerspec_dsp`, `powerspec_tab` |
| MEAS-1 … MEAS-5 | `bandwidth`, `powerspec_tab` (panel) |
| MEAS-6, QA-1 | `run_experiments`, findings document |
| NFR-1 … NFR-7 | all; `tests/` |

---

## 14. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Ambiguity in "20 dB bandwidth" gives inconsistent answers | Two explicit definitions, both shown; write-up must name which is used (MEAS-1) |
| Rect pulse sidelobes make outer BW huge and floor-dependent | Floor default in lab preset −80 dB; `bw20` independent of the plot floor (computed from linear power) |
| Spectrum estimate noisy with few symbols | ≥ 2 000 symbols default; warning if < 20 blocks (MEAS-3) |
| Resolution `Fs/N` limits low-rate measurements (e.g. FSK at 100 baud) | N = 4096 → 11.7 Hz bins; can raise to 16 384 (2.9 Hz) |
| Earlier-lab analyzer code missing | Implement from the spec (SPEC-5); acceptance tests guard equivalence |
| tkinter not testable headless | All logic in pure modules; GUI tests minimal and skippable |
