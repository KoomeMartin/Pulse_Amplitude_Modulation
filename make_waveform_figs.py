"""Time-domain example figures for the report: results/wave_pam.png and results/wave_fsk.png."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from fsk_dsp import FSKParams, build_fsk  # noqa: E402
from pam_dsp import A_PEAK, FS, SHAPE_NAMES, PAMParams, build_pam  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
BITS = "1101001011"


def pam_fig():
    cases = [("rect", 0.5, 2), ("tri", 1.0, 2), ("halfsine", 1.0, 2), ("tri", 1.0, 4)]
    fig, axs = plt.subplots(len(cases), 1, figsize=(7, 6.4), sharex=True)
    for ax, (shape, w, lv) in zip(axs, cases):
        nb = 10 if lv == 2 else 20
        p = PAMParams(levels=lv, shape=shape, width_frac=w, rate=1000, n_symbols=32,
                      bits=(BITS * 2)[:nb] if lv == 4 else BITS)
        x, info = build_pam(p)
        n = info["starts"][10]
        t = np.arange(n) / FS * 1000
        ax.plot(t, x[:n], lw=1)
        for s in info["starts"][:11]:
            ax.axvline(s / FS * 1000, color="gray", lw=0.5, ls=":")
        for v in ([1, -1] if lv == 2 else [1, 1 / 3, -1 / 3, -1]):
            ax.axhline(v * A_PEAK, color="C3", lw=0.5, ls="--")
        ax.set_ylabel("int16")
        ax.set_title(f"{lv}-level, {SHAPE_NAMES[shape]}, width {w * 100:g}%", fontsize=9, loc="left")
    axs[-1].set_xlabel("Time (ms)")
    fig.tight_layout()
    fig.savefig(f"{OUT}/wave_pam.png", dpi=150)
    plt.close(fig)


def fsk_fig():
    fig, axs = plt.subplots(4, 1, figsize=(7, 6.4), sharex=True,
                            gridspec_kw=dict(height_ratios=[2, 1, 2, 1]))
    for k, (mode, t) in enumerate([("instant", 0.5), ("gentle", 1.0)]):
        p = FSKParams(mode=mode, transition_frac=t, rate=700, n_symbols=32, bits=BITS)
        x, info = build_fsk(p)
        n = info["starts"][8]
        tt = np.arange(n) / FS * 1000
        a, b = axs[2 * k], axs[2 * k + 1]
        a.plot(tt, x[:n], lw=0.8)
        b.plot(tt, info["f_inst"][:n], color="C1")
        a.set_title("Instantaneous" if mode == "instant" else "Gentle, 100% transition", fontsize=9, loc="left")
        a.set_ylabel("int16")
        b.set_ylabel("f (Hz)")
        for ax in (a, b):
            for s in info["starts"][:9]:
                ax.axvline(s / FS * 1000, color="gray", lw=0.5, ls=":")
    axs[-1].set_xlabel("Time (ms)")
    fig.tight_layout()
    fig.savefig(f"{OUT}/wave_fsk.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    pam_fig()
    fsk_fig()
    print("ok")
