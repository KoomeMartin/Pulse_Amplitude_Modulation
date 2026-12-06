"""GUI-free tests for PAM, FSK, WAV output and bandwidth measurement (run: python -m pytest)."""
import os
import tempfile

import numpy as np
import pytest

import audio_io
import powerspec_dsp as psd
from bandwidth import bw20
from fsk_dsp import FSKParams, build_fsk
from pam_dsp import A_PEAK, PAMParams, build_pam, map_symbols, pulse


def spec_bw(x, N=4096, win="Hanning"):
    P = psd.block_powers(x / 32768.0, N, win)
    return bw20(psd.freq_axis(N, 48000), psd.average_power(P)), P.shape[0]


# ---------------------------------------------------------------- global / wav
def test_peak_and_dtype():
    for p in (PAMParams(levels=2), PAMParams(levels=4, shape="tri", width_frac=1.0)):
        x, info = build_pam(p)
        assert x.dtype == np.int16 and abs(int(np.abs(x).max()) - A_PEAK) <= 1
    x, _ = build_fsk(FSKParams(mode="instant"))
    assert 0.99 * A_PEAK <= np.abs(x).max() <= A_PEAK


def test_wav_roundtrip_and_header():
    x, _ = build_pam(PAMParams())
    path = os.path.join(tempfile.mkdtemp(), "t.wav")
    audio_io.save_wav_int16(path, x)
    w = audio_io.load_wav(path)
    assert w.fs == 48000 and w.n_channels == 1 and w.bits == 16
    assert np.array_equal(np.round(w.samples[0] * 32768).astype(np.int16), x)


def test_determinism():
    a, _ = build_pam(PAMParams(seed=3))
    b, _ = build_pam(PAMParams(seed=3))
    c, _ = build_pam(PAMParams(seed=4))
    assert np.array_equal(a, b) and not np.array_equal(a, c)


# ------------------------------------------------------------------------ PAM
def test_levels():
    x, info = build_pam(PAMParams(levels=2, n_symbols=400))
    assert set(np.unique(x)) == {-A_PEAK, 0, A_PEAK}
    x, info = build_pam(PAMParams(levels=4, n_symbols=4000))
    assert set(np.unique(x)) == {-A_PEAK, -7282, 0, 7282, A_PEAK}
    counts = [np.mean(np.isclose(info["symbols"], v)) for v in (-1, -1 / 3, 1 / 3, 1)]
    assert all(abs(c - 0.25) < 0.05 for c in counts)


def test_gray_mapping():
    got = map_symbols(np.array([0, 0, 0, 1, 1, 1, 1, 0]), 4)
    assert np.allclose(got, [-1, -1 / 3, 1 / 3, 1])


@pytest.mark.parametrize("shape,widths", [("rect", (0.1, 0.5, 0.9)), ("tri", (0.1, 0.5, 1.0)),
                                          ("halfsine", (0.1, 0.5, 1.0))])
@pytest.mark.parametrize("rate", [1000, 1200, 7000])
def test_return_to_zero(shape, widths, rate):
    for w in widths:
        x, info = build_pam(PAMParams(shape=shape, width_frac=w, rate=rate, n_symbols=200))
        s = info["starts"][:-1]
        if shape == "rect":
            assert np.all(x[info["starts"][1:] - 1] == 0)   # zero before the next pulse starts
        else:
            assert np.all(x[s] == 0)


def test_pulse_shapes():
    assert np.all(pulse("rect", 10) == 1)
    t = pulse("tri", 48)
    assert t[0] == 0 and t.argmax() == 24 and np.allclose(t[1:24], t[47:24:-1])
    h = pulse("halfsine", 48)
    assert h[0] == 0 and h.argmax() == 24


@pytest.mark.parametrize("rate", [1000, 1200, 7000])
def test_timing_no_drift(rate):
    _, info = build_pam(PAMParams(rate=rate, n_symbols=2 * rate))
    s = info["starts"]
    assert len(s) - 1 == 2 * rate
    assert abs(s[-1] - 2 * 48000) <= 1


def test_rate_modes():
    assert PAMParams(levels=2, rate_mode="bit", rate=4000).r_sym == 4000
    assert PAMParams(levels=4, rate_mode="bit", rate=4000).r_sym == 2000
    assert PAMParams(levels=4, rate_mode="symbol", rate=4000).r_bit == 8000


@pytest.mark.parametrize("bad", [PAMParams(rate=50), PAMParams(rate=13000), PAMParams(width_frac=1.0),
                                 PAMParams(bits="01x1")])
def test_pam_rejections(bad):
    with pytest.raises(ValueError):
        build_pam(bad)


# ------------------------------------------------------------------------ FSK
def _dominant(seg):
    return np.argmax(np.abs(np.fft.rfft(seg))) * 48000 / len(seg)


def test_instant_tones():
    x, info = build_fsk(FSKParams(mode="instant", rate=1000, n_symbols=64))
    s = info["starts"]
    for k in range(20):
        f = 8000 if info["bits"][k] else 4000
        assert abs(_dominant(x[s[k]:s[k + 1]].astype(float)) - f) <= 48


def test_gentle_continuous_vs_instant():
    bound = 2 * A_PEAK * np.sin(np.pi * 8000 / 48000)      # largest step of an 8 kHz sine
    xg, _ = build_fsk(FSKParams(mode="gentle", transition_frac=1.0, rate=1100))
    assert np.abs(np.diff(xg.astype(float))).max() <= bound + 2
    xi, _ = build_fsk(FSKParams(mode="instant", rate=1100))
    assert np.abs(np.diff(xi.astype(float))).max() > bound + 2


def test_gentle_freq_range_and_phase():
    _, info = build_fsk(FSKParams(mode="gentle", transition_frac=1.0))
    f = info["f_inst"]
    assert f.min() >= 4000 - 1e-6 and f.max() <= 8000 + 1e-6


def test_constant_tone():
    x, _ = build_fsk(FSKParams(mode="gentle", bits="0", n_symbols=100))
    assert abs(_dominant(x[:48000].astype(float)) - 4000) <= 1
    assert 0.99 * A_PEAK <= np.abs(x).max() <= A_PEAK


@pytest.mark.parametrize("bad", [FSKParams(f0=8000, f1=4000), FSKParams(f1=24000), FSKParams(rate=10),
                                 FSKParams(rate=5000)])
def test_fsk_rejections(bad):
    with pytest.raises(ValueError):
        build_fsk(bad)


# ------------------------------------------------------------------ bandwidth
def test_bw_synthetic_lorentzian():
    f = np.linspace(0, 24000, 24001)
    r = bw20(f, 1 / (1 + (f / 1000) ** 2))
    assert abs(r.upper - 1000 * np.sqrt(99)) / (1000 * np.sqrt(99)) < 0.01
    assert abs(r.main_hi - r.upper) < 1


def test_bw_sidelobe():
    f = np.linspace(0, 10000, 10001)
    P = np.where(f < 1000, 1.0, 0.0) + np.where((f > 3000) & (f < 3500), 10 ** -1.5, 0.0) + 1e-9
    r = bw20(f, P)
    assert r.outer_bw > 3400 and r.main_bw < 1100


def test_bw_bandpass_symmetric():
    f = np.linspace(0, 24000, 2401)
    P = np.exp(-0.5 * ((f - 6000) / 500) ** 2)
    r = bw20(f, P)
    assert abs((r.lower + r.upper) / 2 - 6000) <= 10


def test_bw_end_to_end_pam():
    r1, m = spec_bw(build_pam(PAMParams(rate=1000, n_symbols=4000))[0])
    r2, _ = spec_bw(build_pam(PAMParams(rate=2000, n_symbols=8000))[0])
    assert m >= 20
    assert 1000 < r1.main_bw < 2400          # first null of a 50 %-wide rectangle is at 2000 Hz
    assert 1.7 < r2.main_bw / r1.main_bw < 2.3
