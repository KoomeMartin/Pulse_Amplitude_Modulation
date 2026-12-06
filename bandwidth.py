"""20 dB bandwidth measurement from an averaged linear power spectrum (no tkinter)."""
from dataclasses import dataclass

import numpy as np

_FLOOR_DB = -300.0


@dataclass
class BWResult:
    """Edges (Hz) of the outer and main-lobe -drop dB regions."""
    lower: float
    upper: float
    outer_bw: float
    main_lo: float
    main_hi: float
    main_bw: float
    bin_width: float
    ok: bool
    note: str = ""


def _cross(freq, L, a, b, level):
    """Frequency where the dB curve L crosses `level` between bins a and b (linear interpolation)."""
    la, lb = L[a], L[b]
    if lb == la:
        return float(freq[a])
    t = (level - la) / (lb - la)
    return float(freq[a] + min(max(t, 0.0), 1.0) * (freq[b] - freq[a]))


def bw20(freq, P, drop_db=20.0):
    """Return BWResult for spectrum P (linear power) on bins `freq`, relative to max(P)."""
    freq = np.asarray(freq, dtype=float)
    P = np.asarray(P, dtype=float)
    bin_w = float(freq[1] - freq[0]) if len(freq) > 1 else 0.0
    pmax = P.max()
    if pmax <= 0:
        return BWResult(0, 0, 0, 0, 0, 0, bin_w, False, "all-zero spectrum")
    with np.errstate(divide="ignore"):
        L = 10 * np.log10(np.maximum(P, 0) / pmax)
    L = np.maximum(np.where(np.isfinite(L), L, _FLOOR_DB), _FLOOR_DB)
    level = -float(drop_db)
    inband = L >= level
    idx = np.flatnonzero(inband)
    i_lo, i_hi = int(idx[0]), int(idx[-1])
    last = len(P) - 1
    notes = []
    upper = _cross(freq, L, i_hi, i_hi + 1, level) if i_hi < last else float(freq[-1])
    if i_hi == last:
        notes.append("spectrum never falls below -20 dB at the top (upper edge >= Fs/2)")
    lower = _cross(freq, L, i_lo - 1, i_lo, level) if i_lo > 0 else float(freq[0])
    ip = int(np.argmax(P))
    jl = ip
    while jl > 0 and inband[jl - 1]:
        jl -= 1
    jr = ip
    while jr < last and inband[jr + 1]:
        jr += 1
    main_lo = _cross(freq, L, jl - 1, jl, level) if jl > 0 else float(freq[0])
    main_hi = _cross(freq, L, jr, jr + 1, level) if jr < last else float(freq[-1])
    return BWResult(lower, upper, upper - lower, main_lo, main_hi, main_hi - main_lo,
                    bin_w, i_hi < last, "; ".join(notes))
