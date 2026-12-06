"""Pure PAM generator (no tkinter): bits -> symbols -> RZ pulses -> int16 samples at 48 kHz."""
from dataclasses import dataclass
from typing import Optional

import numpy as np

FS = 48000
A_PEAK = round(2 / 3 * 32767)   # 21845
SHAPES = ("rect", "tri", "halfsine")
SHAPE_NAMES = {"rect": "Rectangular", "tri": "Triangular", "halfsine": "Half-wave sinusoid"}
DEFAULT_WIDTH = {"rect": 0.5, "tri": 1.0, "halfsine": 1.0}
RATE_MIN, RATE_MAX = 100.0, 12000.0
MIN_SYMBOLS = 32
GRAY4 = np.array([-1.0, -1 / 3, 1.0, 1 / 3])   # indexed by 2*b1 + b0: 00,01,10,11


@dataclass(frozen=True)
class PAMParams:
    """All PAM settings; rate means symbol rate or bit rate depending on rate_mode."""
    levels: int = 2
    shape: str = "rect"
    width_frac: float = 0.5
    rate_mode: str = "symbol"      # 'symbol' | 'bit'
    rate: float = 1000.0
    n_symbols: int = 2000
    seed: int = 1
    bits: Optional[str] = None
    fs: int = FS

    @property
    def bits_per_symbol(self):
        return 1 if self.levels == 2 else 2

    @property
    def r_sym(self):
        return self.rate / self.bits_per_symbol if self.rate_mode == "bit" else self.rate

    @property
    def r_bit(self):
        return self.r_sym * self.bits_per_symbol


def validate(p):
    """Raise ValueError with a readable message if the parameters are not allowed."""
    if p.levels not in (2, 4):
        raise ValueError("levels must be 2 or 4")
    if p.shape not in SHAPES:
        raise ValueError(f"unknown pulse shape {p.shape!r}")
    top = min(RATE_MAX, p.fs / 4)
    if not RATE_MIN <= p.r_sym <= top:
        raise ValueError(f"symbol rate {p.r_sym:g} out of range {RATE_MIN:g}..{top:g} baud")
    hi = 0.9 if p.shape == "rect" else 1.0
    if not 0.1 - 1e-12 <= p.width_frac <= hi + 1e-12:
        raise ValueError(f"pulse width must be 10..{round(hi * 100)} % for {SHAPE_NAMES[p.shape]}")
    if p.n_symbols < MIN_SYMBOLS or p.n_symbols / p.r_sym > 60:
        raise ValueError(f"need at least {MIN_SYMBOLS} symbols and at most 60 s of signal")


def parse_bits(text):
    """Convert a '0101 ...' string (spaces ignored) to a uint8 array; ValueError if not binary."""
    s = "".join(text.split())
    if not s or set(s) - {"0", "1"}:
        raise ValueError("custom bits must be a non-empty string of 0 and 1")
    return np.frombuffer(s.encode(), dtype=np.uint8) - ord("0")


def make_bits(n_bits, seed, custom=None):
    """Return n_bits bits: seeded random, or a custom string repeated cyclically."""
    if custom:
        return np.resize(parse_bits(custom), n_bits)
    return np.random.default_rng(seed).integers(0, 2, n_bits).astype(np.uint8)


def map_symbols(bits, levels):
    """Map bits to levels: 2-level 0/1 -> -1/+1; 4-level Gray 00,01,11,10 -> -1,-1/3,+1/3,+1."""
    bits = np.asarray(bits)
    if levels == 2:
        return 2.0 * bits - 1.0
    pairs = bits.reshape(-1, 2)
    return GRAY4[2 * pairs[:, 0].astype(int) + pairs[:, 1]]


def pulse(shape, W):
    """Return one pulse of W samples, starting at 0, with its peak sample normalised to 1."""
    n = np.arange(W, dtype=float)
    if shape == "rect":
        p = np.ones(W)
    elif shape == "tri":
        p = 1 - np.abs(2 * n / W - 1)
    else:
        p = np.sin(np.pi * n / W)
    return p / p.max() if p.max() > 0 else p


def symbol_starts(n_symbols, r_sym, fs=FS):
    """Return n_symbols+1 slot boundaries floor(k*fs/r_sym) (no cumulative timing drift)."""
    return np.floor(np.arange(n_symbols + 1) * fs / r_sym + 1e-9).astype(np.int64)


def build_pam(p):
    """Return (int16 samples, info dict) for PAMParams p; ValueError on invalid settings."""
    validate(p)
    bits = make_bits(p.n_symbols * p.bits_per_symbol, p.seed, p.bits)
    sym = map_symbols(bits, p.levels)
    starts = symbol_starts(p.n_symbols, p.r_sym, p.fs)
    slot = np.diff(starts)
    W = np.maximum(1, np.round(p.width_frac * slot).astype(np.int64))
    if p.shape == "rect":
        W = np.minimum(W, slot - 1)          # rectangular must return to zero inside its slot
    W = np.minimum(W, slot)
    out = np.zeros(starts[-1])
    for w in np.unique(W):
        sel = W == w
        cols = starts[:-1][sel][:, None] + np.arange(w)[None, :]
        out[cols] = sym[sel][:, None] * pulse(p.shape, int(w))[None, :]
    x = np.round(out * A_PEAK).astype(np.int16)
    info = dict(r_sym=p.r_sym, r_bit=p.r_bit, ns=p.fs / p.r_sym, n_samples=len(x),
                duration=len(x) / p.fs, peak=int(np.abs(x).max()), starts=starts, bits=bits,
                symbols=sym, integer_ns=abs(p.fs / p.r_sym - round(p.fs / p.r_sym)) < 1e-9)
    return x, info


def theory_first_null(p):
    """Theoretical first spectral null (Hz) of the pulse for random zero-mean data."""
    return {"rect": 1.0, "tri": 2.0, "halfsine": 1.5}[p.shape] * p.r_sym / p.width_frac
