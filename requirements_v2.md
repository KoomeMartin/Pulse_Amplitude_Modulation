# Lab 4 — PAM / FSK Modulation Explorer: Requirements (v2)

Course: Processing Worlds Information (CMU MSEAI, Fall 2026)
Supersedes: `requirements_v1.md`
Inputs reviewed: `requirements_v1.md`, `Lab 4.pdf` (assignment handout), `requirements_xform_powerspec_v2.txt` (spectrum analyzer spec)
Companion document: `design.md` (how the pieces fit together)

---

## 0. How to read this document

- **MUST / SHOULD / COULD** follow their usual meaning. MUST items are needed for the lab; SHOULD items make the tool noticeably better; COULD items are optional polish.
- Every requirement has an ID (e.g. `PAM-4`) so that `design.md`, the tests and the lab write-up can refer to it.
- Items tagged **[NEW]** were not in v1. Items tagged **[CLARIFIED]** were in v1 but were ambiguous or incomplete. Items tagged **[DECISION]** are choices I made where the sources conflict or are silent. Section 12 lists them all so you can overrule any of them.

---

## 1. Purpose and scope

### 1.1 Purpose
Build a desktop application for experimenting with and understanding two digital modulation schemes:

| Scheme | Typical medium | What varies |
|---|---|---|
| **PAM** — Pulse Amplitude Modulation | A wire (baseband) | Pulse *amplitude* carries the data |
| **FSK** — Frequency Shift Keying | Radio (passband) | Signal *frequency* carries the data |

The user generates modulated waveforms, looks at them in the time domain, looks at their power spectra, and uses those observations to answer the lab's questions about **20 dB bandwidth** (Section 9).

### 1.2 In scope
- Generating PAM and FSK waveforms as 48 kHz / 16-bit WAV files.
- Viewing time-domain waveforms.
- Viewing spectra through the spectrum-analyzer tab (reused from an earlier lab).
- Measuring 20 dB bandwidth and supporting the lab's discussion questions with evidence.

### 1.3 Out of scope
- Demodulation / bit-error-rate measurement, channel noise, filtering of the output, audio playback, real-time (streaming) operation, and any packaging beyond `python lab4_app.py`.

---

## 2. Reconciling the sources (important)

The sources disagree in one place, which changes the tab structure:

- `requirements_v1.md` says: *two tabs* — Tab 1 modulation (PAM), Tab 2 spectrum analyzer.
- `Lab 4.pdf` says "Your program only needs 2 tabs … Tab 2 will be the spectrum analyzer", **but** later also lists "**Tab 2 FSK Functionality**". The handout therefore describes three functional areas: PAM, FSK, and the spectrum analyzer.
- v1 covers PAM only and omits FSK and the written questions completely.

**[DECISION] The application has three tabs:**

| Tab | Title | Content |
|---|---|---|
| 1 | **PAM** | PAM generator, time-domain view, "send to spectrum analyzer" |
| 2 | **FSK** | FSK generator, time-domain view, "send to spectrum analyzer" |
| 3 | **Power Spectrum** | The spectrum analyzer, implemented exactly per `requirements_xform_powerspec_v2.txt` |

Rationale: this honours "modulation controls on a tab, spectrum analyzer on a tab" while delivering both PAM and FSK. If your instructor really wants exactly two tabs, PAM and FSK can be merged into one tab with a scheme selector; the design (`design.md` §9) keeps the generators independent of the tabs so that change is small.

---

## 3. Definitions and global constants

| Symbol | Meaning | Value / rule |
|---|---|---|
| `Fs` | Sampling rate | **48 000 Hz**, fixed for every generated file |
| Sample format | PCM, 16-bit signed integer, mono, little-endian | `int16` |
| `FULL` | Full-scale magnitude | 32 767 |
| `A_PEAK` | Maximum allowed absolute sample value | `round(2/3 × 32767) = 21 845` |
| `R_sym` | Symbol rate (symbols/s, "baud") | user-controlled |
| `R_bit` | Bit rate (bits/s) | `R_sym × log2(L)` for an L-level PAM; `R_bit = R_sym` for 2-FSK |
| `T` | Symbol period | `1 / R_sym` |
| `Ns` | Samples per symbol | `Fs / R_sym` (may be non-integer; see PAM-12) |
| `BW20` | 20 dB bandwidth | Defined in Section 8 |

**GLB-1 (MUST)** Peak level. No generated sample may exceed `±21 845`. The largest-magnitude sample of every generated waveform must equal `21 845` (±1 LSB), so levels are comparable between runs. Clipping against `±32 767` must never occur.

**GLB-2 (MUST)** All WAV files written by the PAM and FSK tabs are 48 000 Hz, mono, 16-bit PCM (`WAVE_FORMAT_PCM`, 44-byte header). The header is read back on load by the Power Spectrum tab (its requirement B1/C1b), so the sampling frequency propagates automatically.

**GLB-3 (MUST)** Reproducibility. Any random data uses a user-visible integer **seed** (default 1). Same settings + same seed ⇒ bit-identical WAV file.

---

## 4. Application shell

**APP-1 (MUST)** One main window with a `ttk.Notebook` holding the three tabs of Section 2, in that order. Python 3 + tkinter/ttk; `numpy`, `scipy`, `pillow`, `matplotlib` (TkAgg, `FigureCanvasTkAgg`) only. No other third-party packages. (Same constraint as the Power Spectrum spec A1.)

**APP-2 (MUST)** Each tab is its own class/module (`PAMTab`, `FSKTab`, `PowerSpecTab`), each deriving from `ttk.Frame`. The DSP code lives in tkinter-free modules that can be tested without a GUI. (Power Spectrum spec A3, D3.)

**APP-3 (MUST)** Each tab has its **own read-only log window** at the bottom. Lines are `HH:MM:SS LEVEL message`, level `INFO` or `ERROR`; errors are shown in red. No pop-up message boxes. A failure never crashes the app: log it, keep the previous state. *(Generalises the spec's A4 rule to the two new tabs.)* **[NEW]**

**APP-4 (MUST)** Switching tabs never loses state (Power Spectrum spec D2); this extends to the PAM and FSK tabs. **[NEW]**

**APP-5 (MUST)** Every file-path display field (Browse results, last-saved path) wraps onto extra lines so the entire path is always visible and follows window width (Power Spectrum spec C1a, E13). **[NEW]**

**APP-6 (SHOULD)** Window opens at a size that shows controls, a plot of at least 600×300 px, and the log without scrolling on a 1366×768 display. The plot area grows with the window.

---

## 5. Tab 1 — PAM

### 5.1 Controls

**PAM-1 (MUST) Number of levels.** A radio group: **2-level** (default) or **4-level**. **[CLARIFIED]** Level definitions, normalised to peak = 1:

| Levels | Bits/symbol | Normalised amplitudes | Bit → level mapping |
|---|---|---|---|
| 2 | 1 | −1, +1 | 0 → −1, 1 → +1 |
| 4 | 2 | −1, −1/3, +1/3, +1 | Gray code: `00 → −1`, `01 → −1/3`, `11 → +1/3`, `10 → +1` |

Levels are symmetric about zero (zero-mean data ⇒ no DC component for random data) and equally spaced. Multiplying by `A_PEAK` gives the sample values (4-level: ±21 845 and ±7 282).

**PAM-2 (MUST) Pulse shape.** A drop-down with exactly three options **[CLARIFIED]**:

| Option | Definition for one pulse of width `W` samples, `n = 0 … W−1` |
|---|---|
| **Rectangular** | `p[n] = 1` |
| **Triangular** | `p[n] = 1 − |2n/W − 1|` (rises 0→1 over the first half, falls 1→0 over the second) |
| **Half-wave sinusoid** | `p[n] = sin(π n / W)` |

Pulses are multiplied by the symbol amplitude and placed at the start of their symbol slot.

**PAM-3 (MUST) Return-to-zero guarantee.** Every pulse must return to zero before the next one starts **[CLARIFIED]**:

- Triangular and half-sine pulses start at 0 (`p[0] = 0`) and approach 0 at `n = W`, so they can use up to the whole slot.
- A rectangular pulse is non-zero at its last sample, so it **must** be narrower than the slot.
- Therefore a **Pulse width** control (% of symbol period) is provided: range 10 %–100 % for triangular/half-sine, **10 %–90 %** for rectangular. Defaults: rectangular 50 %, triangular 100 %, half-sine 100 %. Samples between the end of a pulse and the end of the slot are exactly 0.
- Changing the shape resets the width to that shape's default (width remains editable afterwards).

**PAM-4 (MUST) Symbol rate.** A numeric entry plus slider, **[CLARIFIED]** range 100 Hz … 12 000 baud (default 1 000). Entries outside `[100, Fs/4]` are rejected with an ERROR log (at least 4 samples per symbol are needed for the pulse shapes to be meaningful). The derived values `Ns` and bit rate are shown read-only next to it.

**PAM-5 (MUST) Rate mode** **[NEW]** (this is what makes lab question 1c answerable). Radio buttons choose what the rate field means:
- **Fixed symbol rate** — the field is `R_sym`; switching 2 ↔ 4 levels doubles the bit rate.
- **Fixed bit rate** (default for comparisons) — the field is `R_bit`; the program computes `R_sym = R_bit / log2(L)`, so switching 2 ↔ 4 levels *halves* the symbol rate and keeps the data rate constant.

**PAM-6 (MUST) Data source** **[NEW]**:
- *Random bits* (default): pseudo-random with the seed of GLB-3, equiprobable 0/1.
- *Custom bit string*: a text entry of `0`/`1` characters (spaces ignored); repeated cyclically if shorter than needed. Non-binary characters are rejected with an ERROR.
- For 4-level, bits are consumed two at a time; an odd leftover bit is padded with a 0 and logged as INFO.

**PAM-7 (MUST) Length.** Either *number of symbols* (default 2 000) or *duration in seconds* (the other is derived). Maximum 60 s. Minimum 32 symbols. Rationale: random PAM needs on the order of a thousand symbols for a smooth averaged spectrum.

**PAM-8 (MUST) Generate.** A "Generate" button builds the waveform in memory, redraws the time-domain plot, and logs INFO (levels, shape, width, `R_sym`, `R_bit`, samples, duration, seed, peak value). Generation is a separate step from saving so the user can iterate quickly. Controls changing after generation mark the waveform as "stale" (shown next to the buttons) until regenerated. (SHOULD: auto-regenerate on change when the waveform is under 5 s.)

**PAM-9 (MUST) Save.** "Save WAV…" writes the current waveform via `asksaveasfilename` (default `.wav`, filter "WAV audio (*.wav)", suggested name like `pam4_tri_1000baud.wav` — scheme, levels, shape, rate). Cancel logs INFO "save cancelled"; success logs the full path; failure logs an ERROR with the reason (same pattern as Power Spectrum spec C9). Disabled while nothing is generated.

**PAM-10 (SHOULD) Save the data.** Optionally write the transmitted bit string as a sidecar `.txt` next to the WAV (checkbox, off by default), so the signal could later be demodulated.

**PAM-11 (MUST) Send to spectrum analyzer.** "Analyze spectrum →" **[NEW]** saves the waveform (to the path last used, or to an auto-named temp file in the user's temp directory if never saved), then loads it into the Power Spectrum tab exactly as if the user had browsed to it, and switches to that tab. The lab handout asks for this: *"convenient to have a generated time domain file auto-fill the appropriate field on tab-2."* Result in the Power Spectrum tab: file path field filled, Fs shown as 48 000 Hz, all other analyzer settings unchanged apart from the resets the spectrum spec already requires on load (block 1, frequency range 0 … Fs/2).

**PAM-12 (MUST) Non-integer samples per symbol.** When `Fs / R_sym` is not an integer, symbol `k` starts at sample `floor(k × Fs / R_sym)` and its pulse width is `round(width% × Fs / R_sym)` samples. This keeps the *average* rate exactly `R_sym` (no cumulative timing drift). The log notes when this happens. The time-domain view and spectra are therefore correct for any rate in the allowed range.

### 5.2 Time-domain view (PAM)

**PAM-13 (MUST)** A matplotlib figure (with navigation toolbar: zoom/pan/save) embedded in the tab shows the waveform vs. time in milliseconds. Axes: x = "Time (ms)", y = "Sample value (int16)" with a secondary indication of ±A_PEAK. Title: scheme, levels, shape, rate, width.

**PAM-14 (MUST)** Default view shows the first **20 symbols** (a "Symbols shown" entry changes this; "Show all" shows the whole file). Dashed horizontal lines mark the nominal levels; faint vertical lines mark symbol boundaries (checkbox, default on). Sample points are drawn as dots when the view contains fewer than ~400 samples. **[NEW]**

**PAM-15 (SHOULD)** A "Start at symbol" entry or a scrollbar to move the visible window along the file.

**PAM-16 (COULD)** An **eye diagram** view (overlay of two-symbol-long segments) as a second time-domain display mode. Useful for seeing how 4-level shrinks the eye height to 1/3.

**PAM-17 (SHOULD) Info readout.** A small read-only panel beside the plot: first-null frequency predicted by theory (see §9.3) and the measured `BW20` once spectra have been measured (see MEAS-4).

---

## 6. Tab 2 — FSK

### 6.1 Controls

**FSK-1 (MUST)** Same basic parameters as PAM: 48 kHz, 16-bit signed integers, peak = 2/3 full scale (`A_PEAK`), mono (handout item 1). The waveform is a constant-amplitude sinusoid of peak `A_PEAK`. **[NEW]**

**FSK-2 (MUST)** Two signalling frequencies: **f0 = 4 000 Hz** (bit 0, "space") and **f1 = 8 000 Hz** (bit 1, "mark"), per the handout. These are the defaults; the fields are editable (SHOULD) with validation `0 < f0 < f1 < Fs/2` and a note that the task requires 4 kHz / 8 kHz. 8 kHz is well below the 24 kHz Nyquist limit.

**FSK-3 (MUST) Transition type** **[NEW]** — a two-option radio group (the handout says to ask for these two options by name):

| Option | Handout wording | Behaviour |
|---|---|---|
| **Gentle (continuous phase)** | "gentle continuous phase modulation" | Instantaneous frequency moves *smoothly* between f0 and f1; phase is the integral of frequency, so the waveform has no jumps. |
| **Instantaneous** | "instantaneous frequency transitions" | Frequency changes abruptly at the symbol boundary. |

Precise definitions (see `design.md` §6.3):
- Instantaneous frequency (Hz) `f_inst(t) = f0 + (f1 − f0) · s(t)` where `s(t)` is the bit sequence as a function of time.
- **Instantaneous:** `s(t)` is the raw rectangular bit sequence (steps). The tone for each symbol is taken from a free-running oscillator `sin(2π f_k t)` at the global sample time, i.e. the phase at a boundary is whatever the new oscillator has — the waveform may jump at transitions. **[DECISION]** (This is the "switch between two oscillators" form; the common alternative, *abrupt frequency step with continuous phase* (CPFSK), is the Gentle mode with transition fraction 0.)
- **Gentle:** `s(t)` is the bit sequence smoothed by a raised-cosine ramp of length `transition × T` centred on each boundary (user control FSK-4). Phase `φ(t) = 2π ∫ f_inst(τ) dτ` is computed by cumulative sum, and output is `A_PEAK · sin(φ(t))`. The output is continuous with continuous slope at every boundary.

**FSK-4 (MUST) Transition width** (gentle mode only; disabled otherwise): numeric entry/slider "Transition (% of symbol)", range 10 %–100 %, default 50 %. **[NEW]** (Gives the user a knob to see *how gentle* matters in the 20 dB bandwidth.)

**FSK-5 (MUST) Symbol rate.** Numeric entry + slider, 50 … 4 000 baud (default 500). For FSK the symbol rate equals the bit rate (two tones, one bit per symbol — handout item 4). Display `Ns` and bit rate read-only. Reject entries outside the range with an ERROR log. (Upper bound 4 000 keeps at least one full cycle of the 4 kHz tone per symbol.)

**FSK-6 (MUST)** Data source, seed, length, Generate, Save WAV, stale flag, and "Analyze spectrum →" behave exactly as PAM-6 … PAM-12 (same controls, same logging, same file rules, same timing handling for non-integer `Ns`). They share one implementation. **[NEW]**

**FSK-7 (MUST)** Output has the single peak value `A_PEAK` (GLB-1): amplitude is constant, so the peak sample is `±21 845` whichever mode is chosen.

### 6.2 Time-domain view (FSK)

**FSK-8 (MUST)** Same plot behaviour as PAM-13 / PAM-14 / PAM-15. Default view is 8 symbols; symbol boundaries drawn faintly; an optional (SHOULD) second axis directly under the waveform shows the *instantaneous frequency* trajectory `f_inst(t)` (i.e. the thing that is "gentle" or "instantaneous"), with horizontal lines at f0 and f1.

---

## 7. Tab 3 — Power Spectrum (spectrum analyzer)

**SPEC-1 (MUST)** Implemented exactly as `requirements_xform_powerspec_v2.txt` (Parts A–E, all acceptance tests E1–E13 must pass). Nothing in this document relaxes that spec; where this document adds behaviour it is purely additive (SPEC-2 … SPEC-4).

**SPEC-2 (MUST)** The tab title is **"Power Spectrum"** and it is the third tab. **[CLARIFIED]**

**SPEC-3 (MUST) Programmatic load hook.** `PowerSpecTab` exposes `load_file(path)` that performs the same action as choosing the file with Browse (parse header, fill the path field, set Fs from header, reset block to 1, reset frequency range to 0 … Fs/2, recompute, log). The PAM and FSK tabs call it for PAM-11 / FSK-6. **[NEW]**

**SPEC-4 (SHOULD) Programmatic measurement hook.** `PowerSpecTab` (or a pure function in the DSP module) exposes the averaged linear power spectrum and its frequency axis so the bandwidth measurement (Section 8) uses the same numbers that are plotted. **[NEW]**

**SPEC-5 (MUST) Missing file note.** The folder contains only the requirements document, not the Python implementation referred to in the handout ("copy the .py file here"). The implementation must therefore be **built from the spec** (module `powerspec_tab.py` + DSP module). If the earlier-lab `.py` is later found, it can replace the new one provided it passes E1–E13 and has the `load_file` hook. **[NEW]**

**SPEC-6 (SHOULD) Suggested analysis defaults for this lab.** For the lab measurements use N = 4 096, Hann window, Average mode, dB scale, floor −80 dB (so that −20 dB crossings and sidelobes are visible). These are *not* the tab defaults (E11 fixes those); the lab write-up should state the settings used. A one-click "Lab preset" button (COULD) applies them.

---

## 8. 20 dB bandwidth measurement

The lab's central question is about "the 20 dB bandwidth", but v1 never defined it. Without a precise definition, different people get different numbers, so it is defined here. **[NEW]**

**MEAS-1 (MUST) Definition.** Let `P(f)` be the *averaged* linear power spectrum (Power Spectrum spec B12, average mode), `P_ref = max over all bins` of `P`, and `L(f) = 10·log10(P(f)/P_ref)` the level in dB re. the peak. A bin is "in band" if `L(f) ≥ −20 dB`.

- **Outer 20 dB bandwidth (default, primary)** — the span from the *lowest* in-band frequency to the *highest* in-band frequency. For PAM (baseband) the lowest frequency is DC unless the spectrum has a hole there, so this is essentially the highest frequency whose level is within 20 dB of the peak. For FSK (bandpass) it spans from the lowest to the highest in-band frequency. Everything outside the band is more than 20 dB below the peak.
- **Main-lobe 20 dB bandwidth (secondary)** — the width of the single contiguous in-band region containing the peak, i.e. stopping at the *first* crossing below −20 dB on each side. Sidelobes above −20 dB (e.g. the −13 dB first sidelobe of a rectangular pulse) are ignored.

Both are computed and displayed; the user can choose which is "headline" (radio button). The distinction matters: a rectangular pulse's sidelobes decay slowly so the two definitions differ greatly, while for smooth pulses they nearly coincide. The write-up must say which definition is used for each claim.

**MEAS-2 (MUST) Crossing interpolation.** Edge frequencies are found by linear interpolation of `L(f)` between the two adjacent bins that straddle −20 dB, so results are not quantised to the bin width.

**MEAS-3 (MUST) Statistical stability.** The measurement uses the averaged spectrum over all blocks. A warning is logged if fewer than 20 blocks were averaged (the estimate will be noisy) — in which case the user should generate more symbols.

**MEAS-4 (MUST) Readout.** The Power Spectrum tab shows a "20 dB bandwidth" panel (labels: lower edge, upper edge, outer BW, main-lobe BW; values in Hz) for Average mode, and marks the −20 dB level and edges on the plot as dashed lines. Values are logged. In single-block and spectrogram modes the panel shows "—". Note for the write-up: the panel only gives meaningful values when the dB floor is below −20 dB (SPEC-6 uses −80 dB; the −40 dB default also works).

**MEAS-5 (MUST) Resolution caveat.** The tab states the bin width `Fs/N` next to the readout, since the BW cannot be trusted to better than about one bin.

**MEAS-6 (SHOULD) Experiment runner.** A script `run_experiments.py` (no GUI) performs the parameter sweeps needed for Section 9 using the same DSP and bandwidth functions, writes `results.csv` (one row per run: scheme, levels, shape, width, rates, BW values), and saves plots (BW vs. rate per shape, etc.) as PNG. This gives reproducible, tabulated evidence for the lab answers. A tab-based "Sweep" button is COULD.

---

## 9. The lab questions (deliverable the tool must support)

The handout asks questions to be answered "with supporting evidence … not a formal lab report, but convince me you investigated". The application is only a means: the deliverable is a short write-up (`lab4_findings.md` or similar, 1–3 pages + figures). The tool must make each of the following experiments easy.

### 9.1 PAM questions (handout "1.a–1.c")

| Q | Question | Experiment the tool must support |
|---|---|---|
| 1a | Does **pulse shape** affect the 20 dB bandwidth? | Fix levels (2) and symbol rate (e.g. 1 000 baud); generate rect (50 %), rect (90 %), triangular (100 %), half-sine (100 %); measure BW20 for each |
| 1b | Does **pulse rate** affect it? | Fix shape and levels; sweep rate (e.g. 500, 1 000, 2 000, 4 000 baud); measure BW20; check proportionality |
| 1c | Does **2 vs 4 level** signalling affect BW20 **if the data rate is constant**? | Use PAM-5 *Fixed bit rate*; compare 2-level at R bits/s vs. 4-level at R bits/s (4-level has half the symbol rate); also compare with *Fixed symbol rate* to show the contrast |

### 9.2 FSK questions (handout "5", "6")

| Q | Question | Experiment |
|---|---|---|
| 5 | Do **gentle vs instantaneous** transitions affect BW20? | Same rate, same data (same seed); compare Instantaneous with Gentle (transition 25 %, 50 %, 100 %) |
| 6 | Does **symbol/bit rate** affect BW20? | Same transition mode; sweep rate (e.g. 100, 250, 500, 1 000, 2 000 baud) |

### 9.3 Expectations (hypotheses, not conclusions)

These come from theory and are there so the results can be sanity-checked. The write-up must base its answers on *measured* numbers.

- For random, zero-mean, uncorrelated symbols the PAM power spectrum has the *shape* of `|P(f)|²` (the pulse's spectrum) scaled by symbol variance; it **does not depend on the number of levels** — only on the pulse and the symbol rate. Hence: pulse shape should matter; rate should scale BW roughly in proportion; at constant *bit* rate, 4-level halves `R_sym` and should roughly halve BW20 (while at constant *symbol* rate, 2 vs 4 level should give the same BW20).
- Rectangular pulses of width `dT` have first null at `1/(dT)` and sidelobes decaying as 1/f², so the outer BW20 is much larger than the main-lobe BW20. Triangular (full width `T`) has `sinc²` shape with first null at `2/T`; half-sine (width `T`) has first null at `1.5/T` and sidelobes decaying faster than rectangular.
- FSK: wider frequency separation and abrupt transitions produce broader skirts; smoothing the transitions should reduce far-out spectral content. The spectrum is centred between/around 4–8 kHz (not at DC), so only the outer-BW and the band-edges in MEAS-1 are meaningful.

**QA-1 (MUST)** For every question above, the write-up includes: the settings used, the measured BW20 values (table), at least one spectrum figure (PNG from "Save PNG…"), and 2–5 sentences of interpretation including whether the theory in §9.3 was confirmed.

---

## 10. Non-functional requirements

**NFR-1 (Responsiveness, MUST).** Generating up to 60 s of audio and redrawing takes well under 1 s on a typical laptop: waveform construction is vectorised numpy (no per-sample Python loops over the full file). The spectrogram requirement of the analyzer (its D1) is unchanged.

**NFR-2 (Input validation, MUST).** Every numeric entry validates on commit (Enter / focus-out / button press). Invalid input → ERROR log, previous valid value restored. Controls that do not apply (e.g. transition width in Instantaneous mode, pulse-width shape-specific limits) are disabled, not hidden.

**NFR-3 (Determinism, MUST).** See GLB-3.

**NFR-4 (Testability, MUST).** All DSP (symbol mapping, pulse shaping, FSK phase generation, WAV I/O, bandwidth measurement, power spectrum) lives in tkinter-free modules and is covered by `pytest`/plain-assert tests (Section 11).

**NFR-5 (Platform, MUST).** Windows 11 with a standard Python 3 install (the development machine); nothing OS-specific beyond a temp directory lookup via `tempfile`.

**NFR-6 (Code quality, SHOULD).** One-line docstrings on pure functions, no global mutable state other than each tab's own object, type hints on public functions.

**NFR-7 (Run, MUST).** `python lab4_app.py` starts the app with all three tabs visible, and `pytest` (or `python -m pytest`) runs the tests with no GUI.

---

## 11. Acceptance tests

Tests marked *(GUI-free)* are plain asserts against DSP modules. Tests for the Power Spectrum tab are those in its spec (E1–E13) and are not repeated here.

### 11.1 Global and WAV I/O
- **T-G1 (GUI-free)** A generated PAM waveform and a generated FSK waveform each satisfy `max(|x|) == 21845 ± 1` and `max(|x|) ≤ 32767`, dtype `int16`.
- **T-G2 (GUI-free)** Writing then reading a WAV round-trips the samples exactly; header says 48 000 Hz, 1 channel, 16 bits.
- **T-G3 (GUI-free)** Same settings and seed give identical arrays; a different seed gives a different array.

### 11.2 PAM
- **T-P1** 2-level: set of distinct pulse-centre amplitudes (rect) is exactly `{−21845, +21845}`. 4-level: exactly `{±21845, ±7282}` (±1 LSB), each appearing with roughly equal frequency (±5 % over 4 000 symbols).
- **T-P2** Gray mapping: `00 → −1`, `01 → −1/3`, `11 → +1/3`, `10 → +1`; neighbouring levels differ in 1 bit.
- **T-P3** Return-to-zero: for every shape and for widths 10 %, 50 %, 90 % (rect: up to 90 %), the waveform sample at every symbol start index is exactly 0, and for rectangular pulses (width < 100 %) the last sample of each slot is also exactly 0. For triangular/half-sine at 100 % width the last sample of a slot is small (`|x| ≤ A_PEAK · 2π/W`) and the next sample (the next slot's start) is 0.
- **T-P4** Pulse shapes: rectangular constant within width; triangular peaks at `W/2` and is symmetric; half-sine peaks at `W/2` and `p[0]=0`.
- **T-P5** Timing: for `R_sym` = 1 000, 1 200 and 7 000 baud over 2 s the number of symbol starts equals `round(2 × R_sym)` and the last symbol start is within one sample of `T × (n−1) × Fs` (no cumulative drift).
- **T-P6** Rate mode: Fixed bit rate 4 000 bit/s gives `R_sym` 4 000 for 2-level and 2 000 for 4-level; Fixed symbol rate gives bit rates 4 000 and 8 000 for the same field value 4 000.
- **T-P7** Rejections: rate < 100 or > 12 000 baud, rectangular width 100 %, a bit string with a non-0/1 character → ERROR logged, state unchanged, no exception.

### 11.3 FSK
- **T-F1** Instantaneous mode: dominant spectral bin in each symbol is within one bin of f0 (for 0) or f1 (for 1) (use N ≥ symbol length and a rectangular window on one-symbol segments, e.g. 1 000 baud).
- **T-F2** Gentle mode: no sample-to-sample jump larger than `2π · f1/Fs · A_PEAK` (about 0.785 × A_PEAK at 8 kHz), i.e. the waveform is continuous; Instantaneous mode exhibits at least one larger discontinuity for data containing transitions at a boundary that does not coincide with a zero crossing (statistically almost always).
- **T-F3** Gentle mode with transition 100 %: instantaneous frequency stays within `[f0, f1]` for all samples; phase `φ` is monotonically non-decreasing.
- **T-F4** Constant amplitude: for a data stream of all zeros the output is a pure 4 kHz sinusoid with peak 21 845 (spectrum has a single dominant line at 4 000 Hz).
- **T-F5** Rejections: f0 ≥ f1, f1 ≥ 24 000, rate out of range → ERROR, no exception.

### 11.4 Bandwidth measurement
- **T-B1** Synthetic spectrum with a known −20 dB crossing (e.g. `P(f) = 1/(1+(f/f_c)²)` with `f_c = 1 000`, whose −20 dB point is exactly at `f_c·√99 ≈ 9 950 Hz`): measured outer and main-lobe BW within 1 % (interpolation tests).
- **T-B2** Synthetic spectrum with a sidelobe at −15 dB beyond the main lobe: outer BW includes the sidelobe, main-lobe BW does not.
- **T-B3** Synthetic bandpass spectrum (Gaussian bump centred 6 000 Hz): lower and upper edges symmetric about 6 000 Hz within one bin.
- **T-B4** End-to-end: a 2-level PAM rectangular (50 %) signal at 1 000 baud measured with N = 4 096 Hann has main-lobe BW20 within 15 % of the theory first-null region (≈ 1 /(0.5 T) = 2 000 Hz scale); and doubling the symbol rate roughly doubles the measured BW (ratio between 1.7 and 2.3).

### 11.5 Integration
- **T-I1** Application starts and shows exactly three tabs named PAM, FSK, Power Spectrum (smoke test; may be run manually and recorded in the log).
- **T-I2** After "Analyze spectrum →" the Power Spectrum tab's file field contains the path of the generated file, its Fs field shows 48 000 and the log contains an INFO "file loaded" line.
- **T-I3** Switching tabs back and forth preserves the PAM/FSK/Power Spectrum control values and the plotted waveform.

---

## 12. Decisions, assumptions and open points

Items I need you to confirm or overrule. Defaults below are what the design assumes if you say nothing.

| # | Topic | Decision taken | Alternative |
|---|---|---|---|
| D-1 | Number of tabs | **Three** (PAM, FSK, Power Spectrum) because the handout mentions all three functions | Two tabs with PAM/FSK combined under a scheme selector |
| D-2 | 4-level mapping | Gray code, equally spaced ±1, ±1/3 | Natural binary mapping |
| D-3 | "Max = 2/3 of full range" | Peak of waveform = `round(2/3 × 32767) = 21 845` | 2/3 of 32 768 = 21 845.3 (same after rounding) |
| D-4 | Rectangular RZ | Pulse width < 100 % of symbol (default 50 %), zeros for the rest | Use 100 % wide and call it NRZ — rejected, violates the handout's "every pulse returns to zero" |
| D-5 | 20 dB bandwidth | Outer definition is the headline, main-lobe also reported | Choose only one |
| D-6 | Instantaneous FSK | Switch between two free-running oscillators (phase may jump) | Phase-continuous abrupt steps |
| D-7 | Gentle FSK | Raised-cosine smoothed frequency trajectory, integrated to phase, width adjustable | Gaussian-filtered (GFSK/GMSK style) frequency pulses |
| D-8 | "Input" files | The tool *outputs* 48 kHz WAVs and the analyzer *inputs* WAVs; PAM/FSK tabs take data from random/custom bits | Also allow loading an input bit file or a WAV as the data source (v1 line "Input/Output/data files should be 48 kHz WAV" is ambiguous) |
| D-9 | PAM rate limits | 100 … 12 000 baud (≥ 4 samples/symbol) | Wider range |
| D-10 | FSK rate limits | 50 … 4 000 baud | Higher rates with fewer than one carrier cycle per symbol are possible but violate "4 kHz tone" meaning |
| D-11 | Power Spectrum code | Re-implement from the spec because the earlier `.py` is not in the folder | Copy your earlier-lab `.py` in; it must then pass E1–E13 and add `load_file` |
| D-12 | Lab write-up | The tool + a short findings document produced from `run_experiments.py` outputs | Tool only |

### Open questions for you
1. Does your instructor expect exactly two tabs (D-1)?
2. Do you have the earlier lab's `powerspec_tab.py`? (D-11)
3. Should the 4-level PAM use Gray mapping, or does the course use natural binary? (D-2)

---

## 13. Requirement traceability to the handout

| Handout item | Covered by |
|---|---|
| PAM 1 — 2 or 4 levels | PAM-1 |
| PAM 2 — 48 kHz, 16-bit, max 2/3 full range | GLB-1, GLB-2 |
| PAM 3 — rect / triangular / half-sine, return to zero | PAM-2, PAM-3 |
| PAM 4 — vary pulse rate | PAM-4, PAM-5, PAM-12 |
| PAM 5 — time-domain waveforms | PAM-13 … PAM-16 |
| PAM 6 — spectra, auto-fill on other tab | PAM-11, SPEC-1, SPEC-3 |
| PAM Q1a, 1b, 1c | MEAS-1 … MEAS-6, §9.1, QA-1 |
| FSK 1 — same basic parameters | FSK-1, FSK-7, GLB-1, GLB-2 |
| FSK 2 — 4 kHz / 8 kHz | FSK-2 |
| FSK 3 — gentle vs instantaneous | FSK-3, FSK-4 |
| FSK 4 — vary symbol rate | FSK-5 |
| FSK 5, 6 — BW questions | §9.2, MEAS-1 … MEAS-6, QA-1 |
| Spectrum analyzer tab | SPEC-1 … SPEC-6 |

---

## 14. Implementation status and deviations (added after building)

Built and passing: `pytest` → 50 tests (10 spectrum-analyzer tests copied from Lab 3, 35 DSP tests, 5 GUI smoke tests). The spectrum analyzer was copied from the Lab 3 folder (decision D-11 resolved: `powerspec_tab.py`, `powerspec_dsp.py`, `audio_io.py`, `ui_common.py`, `test_powerspec.py`), which already had `load_file()`. Added to it: the 20 dB bandwidth panel (MEAS-4) and `bandwidth.py`.

Deviations from the text above:

| Item | What was built instead |
|---|---|
| GLB-1 for FSK | Peak is ≤ 21 845 and ≥ 99 % of it (a sampled sine rarely lands exactly on its crest); PAM hits 21 845 exactly |
| PAM-4 / FSK-5 slider | Numeric entry only (with validation and derived read-outs); no slider |
| PAM-7 duration entry | Length is set in symbols; duration is shown as a read-only value |
| PAM-12 widths | Pulse width = `round(width × slot length)` per slot (slots differ by at most one sample), so pulses can never overlap a neighbour |
| PAM-16 eye diagram, PAM-10 sidecar bit file, MEAS-1 headline radio | Not built (COULD/SHOULD); both BW definitions are always shown |
| MEAS-6 | `run_experiments.py` writes `results/results.csv` and four PNG figures |
| Module names | `audio_io.py` (not `wav_io.py`); tests are `test_modem.py`, `test_integration.py` in the project folder |
| FSK-2 editing of f0/f1 | Editable; validated `0 < f0 < f1 < 24 kHz` |
