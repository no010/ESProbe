"""RF numbers used by every chart and readout in the article.

One source of truth: if a figure says 1.80 or 2.8 nH, it comes from here.
All examples are ideal-circuit teaching models, not measurements.
"""
from __future__ import annotations

import numpy as np

Z0 = 50.0
F0 = 2.44e9
W0 = 2 * np.pi * F0
ZL = 35.0 - 20.0j


def gamma(z: complex, z0: float = Z0) -> complex:
    return (z - z0) / (z + z0)


def vswr_from_gamma(g: complex) -> float:
    a = abs(g)
    return (1 + a) / (1 - a)


def return_loss_db(g: complex) -> float:
    return -20 * np.log10(abs(g))


def mismatch_loss_db(g: complex) -> float:
    return -10 * np.log10(1 - abs(g) ** 2)


def reflection_readout(z: complex) -> dict[str, float]:
    g = gamma(z)
    return {
        "abs_gamma": abs(g),
        "gamma_deg": float(np.degrees(np.angle(g))),
        "vswr": vswr_from_gamma(g),
        "return_loss_db": return_loss_db(g),
        "mismatch_loss_db": mismatch_loss_db(g),
        "reflected_fraction": abs(g) ** 2,
    }


def lowpass_l_match(zl: complex, z0: float = Z0, f: float = F0) -> dict:
    """Series L then shunt C, low-pass L-section.

    Normalize z = zl/z0. After series L, z1 = z + jxL.
    The shunt C sees y1 = 1/z1 and adds +jbC. We need y1 + jbC = 1.
    So Re(1/z1) = 1 and bC = -Im(1/z1).
    """
    w = 2 * np.pi * f
    z = zl / z0
    r, x = z.real, z.imag
    disc = r - r * r
    if disc < 0:
        raise ValueError("no series-L solution for this load (Re(z_norm) > 1)")
    # (x + xL)^2 = r - r^2, so xL = -x +/- sqrt(r - r^2)
    # keep the one with positive xL (series inductor)
    roots = [-x + np.sqrt(disc), -x - np.sqrt(disc)]
    positive = [v for v in roots if v > 0]
    if not positive:
        raise ValueError("only series-C solutions exist for this load")
    x_l = min(positive, key=abs)
    z1 = z + 1j * x_l
    y1 = 1 / z1
    b_c = -y1.imag
    if b_c <= 0:
        raise ValueError("shunt element would be an inductor, not a capacitor")
    L = x_l * z0 / w
    C = b_c / (w * z0)
    zin = 1 / (1 / (zl + 1j * w * L) + 1j * w * C)
    return {
        "x_l_norm": x_l,
        "L_h": L,
        "C_f": C,
        "z_after_l": z1,
        "y_after_l": y1,
        "b_c_norm": b_c,
        "zin": zin,
    }


def series_rc_load(f: np.ndarray | float, zl_at_f0: complex = ZL, f0: float = F0) -> np.ndarray:
    """A simple teaching model whose impedance is zl_at_f0 at f0.

    R is kept at Re(zl); C is chosen so -1/(w0*C) = Im(zl).
    This is not a real antenna model; it is only used to draw a sweep.
    """
    f = np.asarray(f, dtype=float)
    R = zl_at_f0.real
    X = zl_at_f0.imag
    C = -1 / (2 * np.pi * f0 * X) if X != 0 else np.inf
    return R + 1 / (1j * 2 * np.pi * f * C)


def zin_l_match(f: np.ndarray | float, L: float, C: float,
                zl_at_f0: complex = ZL, f0: float = F0) -> np.ndarray:
    f = np.asarray(f, dtype=float)
    w = 2 * np.pi * f
    zl = series_rc_load(f, zl_at_f0, f0)
    return 1 / (1 / (zl + 1j * w * L) + 1j * w * C)


def s11_of_zin(zin: np.ndarray, z0: float = Z0) -> np.ndarray:
    return (zin - z0) / (zin + z0)


if __name__ == "__main__":
    r = reflection_readout(ZL)
    m = lowpass_l_match(ZL)
    print("readout:", {k: round(v, 6) for k, v in r.items()})
    print("match:", f"L={m['L_h']*1e9:.3f} nH", f"C={m['C_f']*1e12:.3f} pF",
          "Zin=", m["zin"])
    assert abs(m["zin"] - Z0) < 1e-9
    assert abs(r["vswr"] - 1.802294614163321) < 1e-12
    fs = np.array([2.40e9, 2.44e9, 2.4835e9])
    for f in fs:
        z = zin_l_match(f, m["L_h"], m["C_f"])
        g = s11_of_zin(z)
        print(f"{f/1e9:.4f} GHz  Zin={z:.6f}  S11={20*np.log10(abs(g)):.2f} dB")
