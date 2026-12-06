"""Pure binary-FSK generator (no tkinter): instantaneous or gentle continuous-phase, int16 at 48 kHz."""
from dataclasses import dataclass
from typing import Optional

import numpy as np

from pam_dsp import A_PEAK, FS, MIN_SYMBOLS, make_bits, symbol_starts

RATE_MIN, RATE_MAX = 50.0, 4000.0


@dataclass(frozen=True)
class FSKParams:
    """FSK settings; mode is 'instant' (two gated oscillators) or 'gentle' (continuous phase)."""
    f0: float = 4000.0
    f1: float = 8000.0
    mode: str = "gentle"
    transition_frac: float = 0.5
    rate: float = 500.0            # symbols/s == bits/s
    n_symbols: int = 500
    seed: int = 1
    bits: Optional[str] = None
    fs: int = FS


def validate(p):
    """Raise ValueError with a readable message if the parameters are not allowed."""
    if not 0 < p.f0 < p.f1 < p.fs / 2:
        raise ValueError(f"need 0 < f0 < f1 < {p.fs / 2:g} Hz")
    if p.mode not in ("instant", "gentle"):
        raise ValueError("mode must be 'instant' or 'gentle'")
    if not RATE_MIN <= p.rate <= RATE_MAX:
        raise ValueError(f"rate {p.rate:g} out of range {RATE_MIN:g}..{RATE_MAX:g} baud")
    if not 0.1 - 1e-12 <= p.transition_frac <= 1.0 + 1e-12:
        raise ValueError("transition must be 10..100 % of the symbol")
    if p.n_symbols < MIN_SYMBOLS or p.n_symbols / p.rate > 60:
        raise ValueError(f"need at least {MIN_SYMBOLS} symbols and at most 60 s of signal")


def freq_trajectory(b, ns, mode, transition_frac, f0, f1):
    """Per-sample instantaneous frequency (Hz) from the per-sample bit sequence b."""
    b = np.asarray(b, dtype=float)
    if mode == "instant":
        return f0 + (f1 - f0) * b
    L = min(max(1, int(round(transition_frac * ns))), max(1, int(ns)))
    k = 0.5 * (1 - np.cos(2 * np.pi * (np.arange(L) + 0.5) / L))
    k /= k.sum()
    padded = np.pad(b, (L // 2, L - 1 - L // 2), mode="edge")
    s = np.convolve(padded, k, mode="valid")
    return f0 + (f1 - f0) * s


def build_fsk(p):
    """Return (int16 samples, info dict incl. f_inst) for FSKParams p; ValueError if invalid."""
    validate(p)
    bits = make_bits(p.n_symbols, p.seed, p.bits)
    starts = symbol_starts(p.n_symbols, p.rate, p.fs)
    b = np.repeat(bits, np.diff(starts))
    ns = p.fs / p.rate
    f_inst = freq_trajectory(b, ns, p.mode, p.transition_frac, p.f0, p.f1)
    if p.mode == "instant":
        y = np.sin(2 * np.pi * f_inst * np.arange(len(b)) / p.fs)  # two free-running oscillators, gated
    else:
        y = np.sin(2 * np.pi / p.fs * np.cumsum(f_inst))           # integrate frequency: continuous phase
    x = np.round(y * A_PEAK).astype(np.int16)
    info = dict(r_sym=p.rate, r_bit=p.rate, ns=ns, n_samples=len(x), duration=len(x) / p.fs,
                peak=int(np.abs(x).max()), starts=starts, bits=bits, f_inst=f_inst,
                integer_ns=abs(ns - round(ns)) < 1e-9)
    return x, info
