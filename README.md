# PAM / FSK Explorer — Lab 4

A small Python/Tkinter app for **experimenting with Pulse Amplitude Modulation (PAM, as on a wire) and Frequency Shift Keying (FSK, as on radio)** and measuring the **20 dB bandwidth** of their spectra (CMU MSEAI, Processing Worlds Information, Lab 4).

It has three tabs:

| Tab | Purpose |
|---|---|
| **PAM** | Generate 2- or 4-level PAM with rectangular, triangular or half-sine return-to-zero pulses at a chosen rate. View the time-domain waveform, save a 48 kHz WAV. |
| **FSK** | Generate binary FSK at 4 kHz / 8 kHz with gentle (continuous phase) or instantaneous transitions at a chosen rate. View the waveform and instantaneous frequency, save a 48 kHz WAV. |
| **Power Spectrum** | The Lab 3 spectrum analyzer (single block, average, spectrogram) plus a **20 dB bandwidth** panel. |

**Typical workflow:** set the controls on PAM or FSK, **Generate**, look at the waveform, press **Analyze spectrum →** (writes the WAV and opens it in the Power Spectrum tab), choose *Average of all blocks* with N = 4096 and a Hanning window, and read the 20 dB bandwidth panel.

## Run it

```
python lab4_app.py
```

Needs Python 3 with `numpy`, `scipy`, `pillow` and `matplotlib` (Tkinter comes with Python).

Tests (the GUI tests open a hidden window and skip themselves if there is no display):

```
python -m pytest
```

Regenerate the results and figures used in the report:

```
python run_experiments.py       # sweeps -> results/results.csv and spectrum figures
python make_waveform_figs.py    # time-domain figures -> results/wave_*.png
```

After changing figures, copy them into `latex/images/` (see `latex/` below).

## Where the lab's requirements are (Lab 4.pdf)

| Handout item | Where it is done |
|---|---|
| Spectrum analyzer as its own tab (from the earlier lab) | [powerspec_tab.py](powerspec_tab.py), [powerspec_dsp.py](powerspec_dsp.py), tested by [test_powerspec.py](test_powerspec.py) |
| **PAM 1** 2- or 4-level | [pam_dsp.py](pam_dsp.py) (`map_symbols`), UI in [pam_tab.py](pam_tab.py) |
| **PAM 2** 48 kHz, 16-bit WAV, peak = 2/3 of full range (21845) | [pam_dsp.py](pam_dsp.py) (`A_PEAK`, `build_pam`), [audio_io.py](audio_io.py) (`save_wav_int16`); checked in `test_modem.py` |
| **PAM 3** rectangular / triangular / half-sine pulses that return to zero | [pam_dsp.py](pam_dsp.py) (`pulse`, `build_pam`) |
| **PAM 4** vary the pulse rate (symbol rate or constant bit rate) | [pam_tab.py](pam_tab.py), [pam_dsp.py](pam_dsp.py) (`PAMParams`) |
| **PAM 5** time-domain waveforms | [gen_common.py](gen_common.py) (shared plot), [pam_tab.py](pam_tab.py) |
| **PAM 6** spectra, generated file auto-fills the spectrum tab | **Analyze spectrum →** button in [gen_common.py](gen_common.py) calling `PowerSpecTab.load_file` |
| **FSK 1** same sampling, 16-bit, peak as PAM | [fsk_dsp.py](fsk_dsp.py) |
| **FSK 2** 4 kHz and 8 kHz | [fsk_dsp.py](fsk_dsp.py) (`FSKParams`: `f0`, `f1`) |
| **FSK 3** gentle (continuous phase) and instantaneous transitions | [fsk_dsp.py](fsk_dsp.py) (`freq_trajectory`, `build_fsk`), [fsk_tab.py](fsk_tab.py) |
| **FSK 4** vary the symbol (bit) rate | [fsk_tab.py](fsk_tab.py), [fsk_dsp.py](fsk_dsp.py) |
| **PAM Q1 a, b, c** (20 dB bandwidth: shape, rate, 2 vs 4 level at constant data rate) | Report [latex/main.tex](latex/main.tex) section "Part I: PAM"; data in [results/results.csv](results/results.csv); figures `results/q1a_shapes.png`, `q1b_rate.png`, `q1c_levels.png` |
| **FSK Q5** gentle vs instantaneous | Report section "Part II: FSK"; figures `results/q5_fsk_transitions_450.png`, `q5_fsk_transitions_700.png`, `q5_threshold_depth.png` |
| **FSK Q6** symbol/bit rate | Report section "Part II: FSK"; figure `results/q6_fsk_rate.png` |
| 20 dB bandwidth measurement (used for all questions) | [bandwidth.py](bandwidth.py); shown in the Power Spectrum tab's "20 dB bandwidth" panel |

## Where everything is

**Code**

| File | Purpose |
|---|---|
| [lab4_app.py](lab4_app.py) | Entry point. Window with the three tabs. |
| [pam_tab.py](pam_tab.py) | PAM tab (controls). |
| [fsk_tab.py](fsk_tab.py) | FSK tab (controls). |
| [gen_common.py](gen_common.py) | Workflow shared by both generator tabs: Generate, plot, Save WAV, Analyze spectrum. |
| [powerspec_tab.py](powerspec_tab.py) | Power Spectrum tab (copied from Lab 3, with the 20 dB bandwidth panel added). |
| [pam_dsp.py](pam_dsp.py) | PAM maths: bits, levels, pulses, waveform. No UI code. |
| [fsk_dsp.py](fsk_dsp.py) | FSK maths: frequency trajectory, phase, waveform. No UI code. |
| [bandwidth.py](bandwidth.py) | 20 dB bandwidth measurement (outer and main-lobe). No UI code. |
| [powerspec_dsp.py](powerspec_dsp.py) | Spectrum maths: transform, windows, blocks, dB (from Lab 3). |
| [audio_io.py](audio_io.py) | Reading and writing WAV files and images (from Lab 3, plus `save_wav_int16`). |
| [ui_common.py](ui_common.py) | Shared widgets: log window and wrapping file-path field (from Lab 3). |
| [run_experiments.py](run_experiments.py) | Runs every sweep for the lab questions; writes `results/`. |
| [make_waveform_figs.py](make_waveform_figs.py) | Makes the time-domain example figures for the report. |
| [test_modem.py](test_modem.py) | Tests for PAM, FSK, WAV output and the bandwidth measurement. |
| [test_integration.py](test_integration.py) | Smoke tests of the real app (tabs, generate, analyze, errors). |
| [test_powerspec.py](test_powerspec.py) | Tests for the spectrum maths and the Power Spectrum tab (from Lab 3). |

**Documents**

| File | Purpose |
|---|---|
| [Lab 4.pdf](Lab%204.pdf) | The assignment. |
| [requirements_xform_powerspec_v2.txt](requirements_xform_powerspec_v2.txt) | The provided specification for the Power Spectrum tab. |
| [requirements_v1.md](requirements_v1.md) | The original brief (PAM only). |
| [requirements_v2.md](requirements_v2.md) | What the app must do, in detail, including the 20 dB bandwidth definition and the lab questions. Section 14 lists what was built differently. |
| [design.md](design.md) | How the app is built: architecture, modules, data flow. Written before the code, so some names differ (for example it says `wav_io.py`; the code uses `audio_io.py`, and the tests are `test_modem.py` and `test_integration.py`). |
| [interrogation.md](interrogation.md) | Log of the questions asked while working and the answers, with a status for each. |

**Results and report**

| Folder | Contents |
|---|---|
| `results/` | `results.csv` (every measured bandwidth) and the figures made by `run_experiments.py` and `make_waveform_figs.py`. |
| `latex/` | The Lab 4 report: [latex/main.tex](latex/main.tex) with its figures in `latex/images/` (copies of the `results/` figures). Build from that folder with `pdflatex main.tex`, run twice. |
| `Submission/` | Spectrum screenshots saved from the app (`pam2_rect_1000baud_block1.png`, `pam2_rect_2000baud_block1.png`, `pam2_tri_1000baud_block1.png`). |

## How the signals are made (short)

- **Format:** 48 kHz, mono, 16-bit signed integers. The largest sample is 21845 (2/3 of 32767).
- **PAM:** `s(t) = Σ a_k p(t − kT)`. 2-level: ±1. 4-level (Gray coded): ±1, ±1/3. Triangular and half-sine pulses use the whole symbol period. A rectangle is narrower (default 50 %), so every pulse is back at zero before the next one starts. Rate can mean *symbol rate* or *bit rate* (constant data rate: 4-level then uses half the symbol rate).
- **FSK:** bit 0 = 4 kHz, bit 1 = 8 kHz. *Instantaneous* switches between two oscillators at the symbol boundary. *Gentle* ramps the frequency with a raised cosine and integrates it, so the phase is continuous. The ramp length is 10 to 100 % of the symbol.
- **Repeatable:** random data uses a seed (default 1), so the same settings give the same file.
- **20 dB bandwidth:** from the averaged power spectrum of the whole file. *Outer* = lowest to highest frequency within 20 dB of the peak. *Main lobe* = the region around the peak, stopping at the first drop below −20 dB. Edges are interpolated between bins. Details in the report.

## Limits to know about

- The Power Spectrum tab keeps its Lab 3 rules (for example it loads `.wav` and image files, frequency resolution `Fs/N`).
- FSK **main-lobe** bandwidth is not meaningful (there are two peaks); use the outer bandwidth. One result is excluded in the report (instantaneous FSK at 2400 baud).
- Not built (not required by the handout): sliders for the rate, an eye diagram, saving the transmitted bits to a file.
- The LaTeX report was written but not compiled on the machine where it was made. If it fails to build, check `latex/main.tex` first.
