"""Headless sweeps for the lab questions: writes results/results.csv and results/*.png."""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import powerspec_dsp as psd  # noqa: E402
from bandwidth import bw20  # noqa: E402
from fsk_dsp import FSKParams, build_fsk  # noqa: E402
from pam_dsp import FS, SHAPE_NAMES, PAMParams, build_pam  # noqa: E402

N, WIN, SECONDS = 4096, "Hanning", 4.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
rows = []


def measure(x):
    """Return (BWResult, average linear spectrum) using the same pipeline as the Power Spectrum tab."""
    P = psd.block_powers(x / 32768.0, N, WIN)
    avg = psd.average_power(P)
    return bw20(psd.freq_axis(N, FS), avg), avg


def pam(question, levels, shape, width, rate_mode, rate):
    p0 = PAMParams(levels=levels, shape=shape, width_frac=width, rate_mode=rate_mode, rate=rate)
    p = PAMParams(**{**p0.__dict__, "n_symbols": int(SECONDS * p0.r_sym)})
    x, info = build_pam(p)
    r, avg = measure(x)
    rows.append(dict(question=question, scheme="PAM", levels=levels, shape=shape, width_pct=width * 100,
                     transition="", r_sym=p.r_sym, r_bit=p.r_bit, lower=r.lower, upper=r.upper,
                     outer_bw=r.outer_bw, main_bw=r.main_bw, bin_width=r.bin_width))
    return r, avg


def fsk(question, mode, trans, rate):
    p0 = FSKParams(mode=mode, transition_frac=trans, rate=rate)
    p = FSKParams(**{**p0.__dict__, "n_symbols": int(SECONDS * rate)})
    x, _ = build_fsk(p)
    r, avg = measure(x)
    f = psd.freq_axis(N, FS)
    deep = {f"outer_bw_{d}dB": bw20(f, avg, d).outer_bw for d in (30, 40, 60)}
    rows.append(dict(question=question, scheme="FSK", levels=2, shape="", width_pct="",
                     transition="instant" if mode == "instant" else f"gentle{trans * 100:g}", r_sym=rate,
                     r_bit=rate, lower=r.lower, upper=r.upper, outer_bw=r.outer_bw, main_bw=r.main_bw,
                     bin_width=r.bin_width, **deep))
    return r, avg


def plot_spectra(path, title, curves, xmax):
    f = psd.freq_axis(N, FS)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for label, avg in curves:
        db, _ = psd.to_db(avg, -80)
        ax.plot(f, db, lw=0.9, label=label)
    ax.axhline(-20, color="gray", ls="--", lw=0.8)
    ax.set(xlim=(0, xmax), ylim=(-81, 1), xlabel="Frequency (Hz)", ylabel="Power (dB re max)", title=title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    shapes = [("rect", 0.5), ("rect", 0.9), ("tri", 1.0), ("halfsine", 1.0)]

    # Q1a: pulse shape (2-level, 1000 baud)
    curves = []
    for s, w in shapes:
        _, avg = pam("1a", 2, s, w, "symbol", 1000)
        curves.append((f"{SHAPE_NAMES[s]} {w * 100:g}%", avg))
    plot_spectra(f"{OUT}/q1a_shapes.png", "PAM 2-level, 1000 baud: pulse shape", curves, 12000)

    # Q1b: pulse rate
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for s, w in shapes:
        rates = [500, 1000, 2000, 4000]
        vals = [pam("1b", 2, s, w, "symbol", r)[0].outer_bw for r in rates]
        ax.plot(rates, vals, "o-", label=f"{SHAPE_NAMES[s]} {w * 100:g}%")
    ax.set(xlabel="Symbol rate (baud)", ylabel="Outer 20 dB BW (Hz)", title="PAM: BW20 vs pulse rate")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(f"{OUT}/q1b_rate.png", dpi=150); plt.close(fig)

    # Q1c: 2 vs 4 level at constant bit rate (and, for contrast, constant symbol rate)
    for s, w in shapes:
        for rb in (2000, 4000):
            pam("1c-fixed-bit-rate", 2, s, w, "bit", rb)
            pam("1c-fixed-bit-rate", 4, s, w, "bit", rb)
            pam("1c-fixed-symbol-rate", 2, s, w, "symbol", rb)
            pam("1c-fixed-symbol-rate", 4, s, w, "symbol", rb)
    curves = [(f"{lv}-level @ 4000 bit/s", pam("1c-plot", lv, "tri", 1.0, "bit", 4000)[1]) for lv in (2, 4)]
    plot_spectra(f"{OUT}/q1c_levels.png", "Triangular pulses, constant 4000 bit/s", curves, 12000)

    # Q5: gentle vs instantaneous. 450 and 700 baud do NOT hold a whole number of 4/8 kHz cycles per
    # symbol, so the instantaneous switch is a true phase jump (at 500/1000 baud it is accidentally smooth).
    variants = [("instant", 0.5), ("gentle", 0.25), ("gentle", 0.5), ("gentle", 1.0)]
    for rate in (450, 700):
        curves = []
        for mode, t in variants:
            _, avg = fsk("5", mode, t, rate)
            curves.append(("instantaneous" if mode == "instant" else f"gentle {t * 100:g}%", avg))
        plot_spectra(f"{OUT}/q5_fsk_transitions_{rate}.png",
                     f"FSK 4/8 kHz, {rate} baud: transition type", curves, 14000)
    # Q5 deep-threshold view: outer BW vs threshold depth
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for mode, t in variants:
        pts = [r for r in rows if r["question"] == "5" and r["r_sym"] == 700 and
               r["transition"] == ("instant" if mode == "instant" else f"gentle{t * 100:g}")][0]
        ax.plot([20, 30, 40, 60], [pts["outer_bw"], pts["outer_bw_30dB"], pts["outer_bw_40dB"],
                                   pts["outer_bw_60dB"]], "o-",
                label="instantaneous" if mode == "instant" else f"gentle {t * 100:g}%")
    ax.set(xlabel="Threshold below peak (dB)", ylabel="Outer bandwidth (Hz)",
           title="FSK 700 baud: bandwidth vs threshold depth")
    ax.grid(alpha=0.3); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(f"{OUT}/q5_threshold_depth.png", dpi=150); plt.close(fig)

    # Q6: FSK rate (rates chosen so the instantaneous switch is a genuine phase jump)
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    for mode, t in [("instant", 0.5), ("gentle", 0.5)]:
        rr = [150, 300, 600, 1200, 2400]
        res = [fsk("6", mode, t, r)[0] for r in rr]
        lab = "instantaneous" if mode == "instant" else "gentle 50%"
        axs[0].plot(rr, [x.outer_bw for x in res], "o-", label=lab)
        axs[1].plot(rr, [x.main_bw for x in res], "o-", label=lab)
    axs[0].set(xlabel="Symbol = bit rate (baud)", ylabel="Outer 20 dB BW (Hz)", title="Outer 20 dB bandwidth")
    axs[1].set(xlabel="Symbol = bit rate (baud)", ylabel="Main-lobe 20 dB BW (Hz)", title="Main-lobe 20 dB bandwidth")
    for a in axs:
        a.set_xscale("log"); a.grid(alpha=0.3, which="both"); a.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(f"{OUT}/q6_fsk_rate.png", dpi=150); plt.close(fig)

    with open(f"{OUT}/results.csv", "w", newline="") as fh:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(fh, fieldnames=keys, restval='')
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()})
    print(f"{len(rows)} rows -> {OUT}\\results.csv")
    for r in rows:
        if r["question"] != "1c-plot":
            print(f"{r['question']:22s} {r['scheme']} L={r['levels']} {r['shape']:8s} w={r['width_pct']!s:5} "
                  f"{r['transition']:10s} Rsym={r['r_sym']:<7g} Rbit={r['r_bit']:<7g} "
                  f"low={r['lower']:7.1f} up={r['upper']:8.1f} outer={r['outer_bw']:8.1f} main={r['main_bw']:8.1f}"
                  + (f" | 30/40/60: {r['outer_bw_30dB']:.0f}/{r['outer_bw_40dB']:.0f}/{r['outer_bw_60dB']:.0f}"
                     if r.get('outer_bw_30dB') not in (None, '') else ""))


if __name__ == "__main__":
    main()
