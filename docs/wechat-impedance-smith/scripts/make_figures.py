"""Generate the article figures. All values come from rf_model.py."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch
from matplotlib.font_manager import FontProperties

from rf_model import (
    Z0, F0, ZL, gamma, reflection_readout, lowpass_l_match,
    series_rc_load, zin_l_match, s11_of_zin,
)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

# ---------- design system ----------
PAPER = "#F7F3EA"
INK = "#18222C"
MUTED = "#6F756F"
GRID = "#D6CDBD"
GRID_SOFT = "#E4DCCC"
TEAL = "#167C86"
TEAL_LIGHT = "#8DC3C3"
COPPER = "#D2603A"
COPPER_LIGHT = "#F0B39D"
CREAM = "#FBF8F1"
DARK = "#101C26"

FONT_CN = "Noto Sans SC"
FONT_MONO = "Consolas"

plt.rcParams.update({
    "font.family": FONT_CN,
    "axes.unicode_minus": False,
    "figure.facecolor": PAPER,
    "savefig.facecolor": PAPER,
    "text.color": INK,
    "axes.edgecolor": INK,
    "figure.dpi": 200,
})


def _fp(size, weight="normal"):
    return FontProperties(family=FONT_CN, size=size, weight=weight)


def _fpm(size):
    return FontProperties(family=FONT_MONO, size=size)


# ---------- Smith chart geometry ----------
def gamma_of_z(z: complex) -> complex:
    return (z - 1) / (z + 1)


def r_circle(r: float, n=600):
    c = r / (1 + r)
    rad = 1 / (1 + r)
    t = np.linspace(0, 2 * np.pi, n)
    return c + rad * np.cos(t), rad * np.sin(t)


def x_arc(x: float, n=1400):
    """Return the part of the constant-reactance circle inside |Gamma| <= 1."""
    if abs(x) < 1e-12:
        return np.array([]), np.array([])
    cx, cy = 1.0, 1.0 / x
    rad = 1.0 / abs(x)
    t = np.linspace(0, 2 * np.pi, n)
    u = cx + rad * np.cos(t)
    v = cy + rad * np.sin(t)
    inside = (u * u + v * v) <= 1.0005
    runs = []
    start = None
    for i, ok in enumerate(inside):
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(inside) - 1))
    if len(runs) > 1 and inside[0] and inside[-1]:
        first = runs.pop(0)
        last = runs.pop()
        runs.append((last[0], first[1] + len(inside)))
    out_u, out_v = [], []
    for a, b in runs:
        idx = np.arange(a, b + 1) % len(inside)
        out_u.extend(u[idx])
        out_v.extend(v[idx])
        out_u.append(np.nan)
        out_v.append(np.nan)
    return np.array(out_u), np.array(out_v)


def g_circle(g: float, n=600):
    c = -g / (1 + g)
    rad = 1 / (1 + g)
    t = np.linspace(0, 2 * np.pi, n)
    return c + rad * np.cos(t), rad * np.sin(t)


def draw_smith_base(ax, labels=True, full_grid=True, lw=0.65):
    ax.set_xlim(-1.28, 1.28)
    ax.set_ylim(-1.28, 1.28)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Circle((0, 0), 1, fill=False, ec=INK, lw=1.8, zorder=5))
    ax.plot([-1, 1], [0, 0], color=GRID, lw=0.8, ls=(0, (4, 4)), zorder=1)

    r_values = [0.2, 0.5, 1.0, 2.0, 5.0] if full_grid else [0.7, 1.0]
    x_values = [0.2, 0.5, 1.0, 2.0, 5.0] if full_grid else [0.5, 1.0]
    for r in r_values:
        u, v = r_circle(r)
        ax.plot(u, v, color=GRID, lw=lw, zorder=1)
        if labels and full_grid:
            xpos = (r - 1) / (r + 1)
            ax.text(xpos, -0.035, f"{r:g}", color=MUTED, size=7.2,
                    ha="center", va="top", fontproperties=_fp(7.2), zorder=8)
    for x in x_values:
        for s in (1, -1):
            u, v = x_arc(s * x)
            if len(u):
                ax.plot(u, v, color=GRID, lw=lw, zorder=1)
    if labels:
        ax.text(1.14, 0, "开路\n∞", ha="left", va="center", color=MUTED,
                fontproperties=_fp(9.5), linespacing=1.4)
        ax.text(-1.14, 0, "短路\n0Ω", ha="right", va="center", color=MUTED,
                fontproperties=_fp(9.5), linespacing=1.4)
        ax.text(0, 1.12, "感性  +jX", ha="center", va="bottom", color=MUTED,
                fontproperties=_fp(10))
        ax.text(0, -1.12, "容性  −jX", ha="center", va="top", color=MUTED,
                fontproperties=_fp(10))
    return ax


def point(ax, z: complex, color=COPPER, size=62, zorder=10):
    # z is in ohms; the chart is normalized to Z0
    g = gamma_of_z(z / Z0)
    ax.scatter([g.real], [g.imag], s=size, color=color, edgecolor=CREAM,
               linewidth=1.4, zorder=zorder, clip_on=False)


def callout(ax, xy, xytext, text, color=COPPER, fc=CREAM, fs=10.5, ha="left"):
    ax.annotate(text, xy=xy, xytext=xytext, textcoords="data",
                fontproperties=_fp(fs), color=INK, ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.45,rounding_size=0.12",
                          fc=fc, ec=color, lw=1.1),
                arrowprops=dict(arrowstyle="-", color=color, lw=1.2,
                                shrinkA=4, shrinkB=6,
                                connectionstyle="arc3,rad=0.12"),
                zorder=20)


def rounded_panel(fig, rect, fc=CREAM, ec=GRID, lw=1.0):
    ax = fig.add_axes(rect)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.012, 0.012), 0.976, 0.976,
                                boxstyle="round,pad=0.012,rounding_size=0.03",
                                transform=ax.transAxes, fc=fc, ec=ec, lw=lw,
                                clip_on=False, zorder=0))
    return ax


# ---------- Figure: reflection readout ----------
def fig_reflection():
    r = reflection_readout(ZL)
    fig = plt.figure(figsize=(12.2, 7.6))
    ax = fig.add_axes([0.035, 0.06, 0.58, 0.84])
    draw_smith_base(ax, labels=True, full_grid=True)
    ax.text(0.02, 0.965, "反射系数平面  Γ = u + jv", transform=ax.transAxes,
            color=MUTED, fontproperties=_fp(9.5))

    for vswr, rad, label in [(1.5, 0.2, "VSWR 1.5"), (2.0, 1 / 3, "VSWR 2.0"), (3.0, 0.5, "VSWR 3.0")]:
        ax.add_patch(Circle((0, 0), rad, fill=False, ec=TEAL, lw=1.4,
                            ls=(0, (5, 3)), alpha=0.9, zorder=4))
        ax.text(0.015, rad + 0.006, label, color=TEAL,
                fontproperties=_fp(8.4, "bold"), ha="left", va="bottom",
                bbox=dict(boxstyle="round,pad=0.18", fc=PAPER, ec="none"),
                zorder=9)
    g = gamma(ZL)
    ax.add_patch(Circle((0, 0), abs(g), fc=COPPER_LIGHT, ec=COPPER, lw=1.2,
                        alpha=0.20, zorder=2))
    ax.plot([0, g.real], [0, g.imag], color=COPPER, lw=1.6, zorder=8)
    ax.scatter([0], [0], s=20, color=INK, zorder=9)
    point(ax, ZL, color=COPPER, size=75)
    ax.text(g.real, g.imag - 0.075, "35 − j20Ω", color=COPPER,
            fontproperties=_fp(12, "bold"), ha="center", va="top", zorder=15)
    ax.text(g.real / 2 - 0.04, g.imag / 2 + 0.02, "|Γ|", color=COPPER,
            fontproperties=_fp(11, "bold"), ha="right", va="bottom",
            bbox=dict(boxstyle="round,pad=0.15", fc=PAPER, ec="none"))
    ax.text(0.02, 0.02, "虚线：等驻波圆　·　圆心：50Ω", transform=ax.transAxes,
            color=TEAL, fontproperties=_fp(8.8), ha="left", va="bottom")

    panel = rounded_panel(fig, [0.625, 0.075, 0.34, 0.80])
    panel.text(0.07, 0.94, "读数  @ 2.44 GHz", color=COPPER,
               fontproperties=_fp(11, "bold"), transform=panel.transAxes)
    panel.text(0.07, 0.845, "Z0 = 50Ω", color=MUTED,
               fontproperties=_fp(9.5), transform=panel.transAxes)
    panel.text(0.07, 0.755, "35 − j20 Ω", color=INK,
               fontproperties=_fp(28, "bold"), transform=panel.transAxes)
    panel.text(0.07, 0.695, "归一化  z = 0.70 − j0.40", color=MUTED,
               fontproperties=_fp(9.6), transform=panel.transAxes)

    rows = [
        ("|Γ|", f"{r['abs_gamma']:.3f}", "反射系数模"),
        ("Γ 相角", f"{r['gamma_deg']:.1f}°", "由参考面决定"),
        ("VSWR", f"{r['vswr']:.2f}", "驻波比"),
        ("回波损耗", f"{r['return_loss_db']:.1f} dB", "越大越好"),
        ("反射功率", f"{r['reflected_fraction'] * 100:.1f} %", "入射功率的占比"),
        ("失配损耗", f"{r['mismatch_loss_db']:.2f} dB", "相对理想匹配的损失"),
    ]
    y = 0.61
    for label, value, note in rows:
        panel.text(0.07, y, label, color=MUTED, fontproperties=_fp(9.3),
                   transform=panel.transAxes, va="center")
        panel.text(0.43, y, value, color=INK, fontproperties=_fpm(11.5),
                   transform=panel.transAxes, va="center")
        panel.text(0.73, y, note, color="#9A9488", fontproperties=_fp(8.0),
                   transform=panel.transAxes, va="center")
        panel.plot([0.07, 0.93], [y - 0.037, y - 0.037], color=GRID_SOFT, lw=0.7,
                   transform=panel.transAxes, clip_on=False)
        y -= 0.086

    panel.text(0.07, 0.115, "功率去向", color=MUTED, fontproperties=_fp(9.0),
               transform=panel.transAxes)
    bar_y, bar_h = 0.055, 0.030
    panel.add_patch(FancyBboxPatch((0.07, bar_y), 0.86 * (1 - r['reflected_fraction']), bar_h,
                                   boxstyle="round,pad=0,rounding_size=0.006",
                                   transform=panel.transAxes, fc=TEAL, ec="none"))
    panel.add_patch(FancyBboxPatch((0.07 + 0.86 * (1 - r['reflected_fraction']), bar_y),
                                   0.86 * r['reflected_fraction'], bar_h,
                                   boxstyle="round,pad=0,rounding_size=0.006",
                                   transform=panel.transAxes, fc=COPPER, ec="none"))
    panel.text(0.07, 0.015, f"进入天线 {100 * (1 - r['reflected_fraction']):.1f}%", color=TEAL,
               fontproperties=_fp(8.4, "bold"), transform=panel.transAxes)
    panel.text(0.93, 0.015, f"反射 {100 * r['reflected_fraction']:.1f}%", color=COPPER,
               fontproperties=_fp(8.4, "bold"), transform=panel.transAxes, ha="right")

    fig.text(0.035, 0.012,
             "示意图：Z0 = 50Ω，负载为 2.44 GHz 下的单频教学示例。VSWR 圆半径 r = (VSWR−1)/(VSWR+1)。",
             color="#8B857A", fontproperties=_fp(8.0))
    fig.savefig(ASSETS / "fig-02-reflection.png", dpi=200, bbox_inches="tight",
                pad_inches=0.18)
    plt.close(fig)


# ---------- Figure: Smith chart basics ----------
def fig_basics():
    fig = plt.figure(figsize=(12.2, 8.2))
    ax = fig.add_axes([0.03, 0.05, 0.60, 0.85])
    draw_smith_base(ax, labels=True, full_grid=True)
    ax.text(0.02, 0.965, "阻抗圆图（Z 平面）", transform=ax.transAxes,
            color=MUTED, fontproperties=_fp(9.5))

    ax.scatter([0], [0], s=70, color=TEAL, edgecolor=CREAM, linewidth=1.4, zorder=12)
    ax.text(0.065, -0.02, "50Ω\n圆心", color=TEAL, fontproperties=_fp(10.2, "bold"),
            ha="left", va="top", linespacing=1.35)
    point(ax, ZL, color=COPPER, size=70)
    g_load = gamma_of_z(ZL / Z0)
    ax.text(g_load.real, g_load.imag - 0.07, "35 − j20Ω", color=COPPER,
            fontproperties=_fp(11.5, "bold"), ha="center", va="top")

    u, v = r_circle(1.0)
    ax.plot(u, v, color=TEAL, lw=2.0, alpha=0.75, zorder=6)
    u, v = x_arc(-1.0)
    ax.plot(u, v, color=TEAL, lw=2.0, alpha=0.75, zorder=6)
    ax.text(0.62, 0.36, "r = 1", color=TEAL, fontproperties=_fp(9.0, "bold"),
            ha="left", va="center",
            bbox=dict(boxstyle="round,pad=0.18", fc=PAPER, ec="none"))
    ax.text(0.50, -0.55, "x = −1", color=TEAL, fontproperties=_fp(9.0, "bold"),
            ha="left", va="center",
            bbox=dict(boxstyle="round,pad=0.18", fc=PAPER, ec="none"))

    panel = rounded_panel(fig, [0.635, 0.07, 0.335, 0.82])
    panel.text(0.07, 0.95, "这张图怎么读", color=COPPER,
               fontproperties=_fp(12, "bold"), transform=panel.transAxes)
    steps = [
        ("01", "先归一化", "z = ZL / Z0。\n圆心就是 z = 1，也就是 50Ω。"),
        ("02", "看反射系数", "Γ = (z − 1)/(z + 1)。\n离圆心越远，反射越大。"),
        ("03", "串联元件", "沿等电阻圆走：\n电感向上，电容向下。"),
        ("04", "并联元件", "换成导纳看：\n沿等电导圆走。"),
    ]
    y = 0.87
    for num, head, body in steps:
        panel.text(0.07, y, num, color=COPPER, fontproperties=_fp(9.0, "bold"),
                   transform=panel.transAxes, va="top")
        panel.text(0.17, y, head, color=INK, fontproperties=_fp(10.8, "bold"),
                   transform=panel.transAxes, va="top")
        panel.text(0.17, y - 0.052, body, color=MUTED, fontproperties=_fp(9.0),
                   transform=panel.transAxes, va="top", linespacing=1.65)
        y -= 0.185

    panel.text(0.07, 0.085, "一句话", color=TEAL, fontproperties=_fp(8.6, "bold"),
               transform=panel.transAxes)
    panel.text(0.07, 0.035, "圆心 = 匹配；圆周 = 全反射。", color=INK,
               fontproperties=_fp(11.0, "bold"), transform=panel.transAxes)

    fig.text(0.03, 0.012,
             "阻抗圆图与导纳圆图是同一张 Γ 平面：并联元件在 Z 图上走的是等电导圆。",
             color="#8B857A", fontproperties=_fp(8.0))
    fig.savefig(ASSETS / "fig-03-smith-basics.png", dpi=200, bbox_inches="tight",
                pad_inches=0.18)
    plt.close(fig)


# ---------- Figure: matching path ----------
def fig_matching():
    m = lowpass_l_match(ZL)
    g0 = gamma_of_z(ZL / Z0)
    g1 = gamma_of_z(m["z_after_l"])
    fig = plt.figure(figsize=(12.2, 8.0))
    ax = fig.add_axes([0.03, 0.05, 0.60, 0.85])
    draw_smith_base(ax, labels=True, full_grid=False)
    ax.text(0.02, 0.965, "匹配路径：从 35 − j20Ω 到圆心", transform=ax.transAxes,
            color=MUTED, fontproperties=_fp(9.5))

    u, v = r_circle(0.7)
    ax.plot(u, v, color=TEAL_LIGHT, lw=2.4, alpha=0.9, zorder=3)
    u, v = g_circle(1.0)
    ax.plot(u, v, color=TEAL, lw=1.8, alpha=0.65, ls=(0, (4, 3)), zorder=3)

    ax.annotate("", xy=(g1.real, g1.imag), xytext=(g0.real, g0.imag),
                arrowprops=dict(arrowstyle="-|>", color=COPPER, lw=3.0,
                                shrinkA=6, shrinkB=6, mutation_scale=18), zorder=9)
    ang0 = np.angle(g1 - (-0.5 + 0j))
    ang1 = np.angle(0 - (-0.5 + 0j))
    delta = (ang1 - ang0 + np.pi) % (2 * np.pi) - np.pi
    ts = np.linspace(0, 1, 80)
    angs = ang0 + delta * ts
    arc_u = -0.5 + 0.5 * np.cos(angs)
    arc_v = 0.5 * np.sin(angs)
    ax.plot(arc_u, arc_v, color=COPPER, lw=3.0, zorder=9)
    ax.annotate("", xy=(arc_u[-1], arc_v[-1]), xytext=(arc_u[-4], arc_v[-4]),
                arrowprops=dict(arrowstyle="-|>", color=COPPER, lw=3.0,
                                mutation_scale=18), zorder=10)

    point(ax, ZL, color=COPPER, size=85)
    ax.scatter([g1.real], [g1.imag], s=85, color=COPPER, edgecolor=CREAM,
               linewidth=1.4, zorder=12)
    ax.scatter([0], [0], s=110, color=TEAL, edgecolor=CREAM, linewidth=1.6, zorder=13)

    mid1 = (g0 + g1) / 2
    ax.scatter([mid1.real - 0.075], [mid1.imag], s=170, color=CREAM,
               edgecolor=COPPER, linewidth=1.2, zorder=14)
    ax.text(mid1.real - 0.075, mid1.imag, "1", color=COPPER, fontproperties=_fp(9.5, "bold"),
            ha="center", va="center", zorder=15)
    mid2 = (arc_u[38], arc_v[38])
    ax.scatter([mid2[0] + 0.02], [mid2[1] + 0.075], s=170, color=CREAM,
               edgecolor=COPPER, linewidth=1.2, zorder=14)
    ax.text(mid2[0] + 0.02, mid2[1] + 0.075, "2", color=COPPER,
            fontproperties=_fp(9.5, "bold"), ha="center", va="center", zorder=15)

    ax.text(g0.real - 0.06, g0.imag - 0.02, "起点\n35 − j20Ω", color=COPPER,
            fontproperties=_fp(10.2, "bold"), ha="right", va="center", linespacing=1.4,
            bbox=dict(boxstyle="round,pad=0.18", fc=PAPER, ec="none"))
    ax.text(0.06, -0.03, "50Ω", color=TEAL, fontproperties=_fp(10.5, "bold"),
            ha="left", va="top")
    ax.text(0.02, 0.02, "实线：r = 0.7 等电阻圆　·　虚线：g = 1 等电导圆",
            transform=ax.transAxes, color=TEAL, fontproperties=_fp(8.4),
            ha="left", va="bottom")

    panel = rounded_panel(fig, [0.635, 0.07, 0.335, 0.82])
    panel.text(0.07, 0.95, "把点走回圆心", color=COPPER,
               fontproperties=_fp(12, "bold"), transform=panel.transAxes)
    panel.text(0.07, 0.885, "f = 2.44 GHz  ·  Z0 = 50Ω", color=MUTED,
               fontproperties=_fp(8.8), transform=panel.transAxes)

    rows = [
        ("起点", "0.70 − j0.40", "35 − j20Ω"),
        ("① 串联 L", "+ j0.858", "2.8 nH"),
        ("② 并联 C", "+ j0.655", "0.85 pF"),
        ("终点", "1.00 + j0.00", "50.0Ω"),
    ]
    y = 0.79
    for label, zval, extra in rows:
        emph = "①" in label or "②" in label
        panel.text(0.07, y, label, color=COPPER if emph else MUTED,
                   fontproperties=_fp(9.2, "bold" if emph else "normal"),
                   transform=panel.transAxes, va="center")
        panel.text(0.31, y, zval, color=INK, fontproperties=_fpm(10.0),
                   transform=panel.transAxes, va="center")
        panel.text(0.68, y, extra, color=INK, fontproperties=_fp(9.2, "bold"),
                   transform=panel.transAxes, va="center")
        panel.plot([0.07, 0.93], [y - 0.038, y - 0.038], color=GRID_SOFT, lw=0.7,
                   transform=panel.transAxes, clip_on=False)
        y -= 0.088

    panel.add_patch(FancyBboxPatch((0.07, 0.33), 0.86, 0.16,
                                   boxstyle="round,pad=0.01,rounding_size=0.012",
                                   transform=panel.transAxes, fc="#E7F0EE", ec=TEAL, lw=0.8))
    panel.text(0.11, 0.445, "校验", color=TEAL, fontproperties=_fp(8.4, "bold"),
               transform=panel.transAxes)
    panel.text(0.11, 0.385, "Zin = 50.0 Ω   VSWR = 1.00", color=INK,
               fontproperties=_fpm(10.0), transform=panel.transAxes)

    panel.text(0.07, 0.245, "为什么不是 15Ω 电阻？", color=INK,
               fontproperties=_fp(10.3, "bold"), transform=panel.transAxes)
    panel.text(0.07, 0.185,
               "串联电阻能把实部凑到 50Ω，\n但 −j20Ω 还在，而且电阻会发热。\nLC 匹配把能量留在路上。",
               color=MUTED, fontproperties=_fp(8.9), transform=panel.transAxes,
               va="top", linespacing=1.65)

    fig.text(0.03, 0.012,
             "理想元件、单频点计算；实际板上还要算焊盘寄生、元件 Q 和铜箔公差。",
             color="#8B857A", fontproperties=_fp(8.0))
    fig.savefig(ASSETS / "fig-04-matching-path.png", dpi=200, bbox_inches="tight",
                pad_inches=0.18)
    plt.close(fig)


# ---------- Figure: VSWR vs frequency ----------
def fig_return_loss():
    m = lowpass_l_match(ZL)
    fs = np.linspace(2.30e9, 2.60e9, 601)
    zl = series_rc_load(fs)
    s_un = s11_of_zin(zl)
    s_m = s11_of_zin(zin_l_match(fs, m["L_h"], m["C_f"]))
    v_un = (1 + np.abs(s_un)) / (1 - np.abs(s_un))
    v_m = (1 + np.abs(s_m)) / (1 - np.abs(s_m))

    fig = plt.figure(figsize=(12.2, 6.8))
    ax = fig.add_axes([0.075, 0.16, 0.88, 0.70])
    ax.set_facecolor(PAPER)
    ax.axvspan(2.400, 2.4835, color=TEAL_LIGHT, alpha=0.16, lw=0)
    ax.axhline(2.0, color=COPPER, lw=1.0, ls=(0, (5, 4)), alpha=0.85)
    ax.axhline(1.5, color="#A8A092", lw=0.9, ls=(0, (2, 3)), alpha=0.8)
    ax.annotate("VSWR 2.0：很多产品的及格线", xy=(2.31, 2.0), xytext=(2.302, 1.94),
                textcoords="data", color=COPPER, fontproperties=_fp(8.8),
                va="center", ha="left",
                arrowprops=dict(arrowstyle="-", color=COPPER, lw=0.8, shrinkA=2, shrinkB=1))
    ax.text(2.302, 1.512, "VSWR 1.5", color="#8E8678",
            fontproperties=_fp(8.4), va="bottom")

    ax.plot(fs / 1e9, v_un, color=COPPER, lw=2.4, ls=(0, (6, 3)),
            label="未匹配：35 − j20Ω")
    ax.plot(fs / 1e9, v_m, color=TEAL, lw=3.0, label="两元件 L 匹配后")

    ax.set_xlim(2.30, 2.60)
    ax.set_ylim(0.98, 2.02)
    ax.set_xlabel("频率 / GHz", color=MUTED, fontproperties=_fp(10.5), labelpad=8)
    ax.set_ylabel("驻波比 VSWR", color=MUTED, fontproperties=_fp(10.5), labelpad=8)
    ax.set_xticks([2.30, 2.35, 2.40, 2.44, 2.48, 2.52, 2.56, 2.60])
    ax.set_yticks([1.0, 1.2, 1.4, 1.6, 1.8, 2.0])
    ax.tick_params(colors=MUTED, labelsize=9, length=3, width=0.8)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.grid(axis="y", color=GRID_SOFT, lw=0.8)
    ax.grid(axis="x", color=GRID_SOFT, lw=0.5, alpha=0.6)
    ax.text(2.4415, 1.90, "Wi-Fi 2.4G\n2400–2483.5 MHz", color=TEAL,
            fontproperties=_fp(8.6, "bold"), ha="center", va="center", linespacing=1.4,
            bbox=dict(boxstyle="round,pad=0.25", fc=PAPER, ec="none", alpha=0.9))
    ax.legend(loc="upper right", bbox_to_anchor=(0.995, 0.985), frameon=False,
              prop=_fp(9.5), handlelength=2.6, ncol=2, columnspacing=1.2)

    # 2.44 GHz markers and the improvement arrow
    v_un_244 = float(np.interp(2.44e9, fs, v_un))
    v_m_244 = float(np.interp(2.44e9, fs, v_m))
    ax.scatter([2.44, 2.44], [v_un_244, v_m_244], s=52, color=[COPPER, TEAL],
               zorder=8, edgecolor=PAPER, linewidth=1.2)
    ax.plot([2.44, 2.44], [v_m_244 + 0.035, v_un_244 - 0.035], color="#8E8678",
            lw=1.0, ls=(0, (2, 3)), zorder=7)
    ax.text(2.424, v_un_244 + 0.03, f"{v_un_244:.2f}", color=COPPER,
            fontproperties=_fp(9.2, "bold"), ha="right", va="bottom")
    ax.text(2.424, v_m_244 - 0.03, f"{v_m_244:.2f}", color=TEAL,
            fontproperties=_fp(9.2, "bold"), ha="right", va="top")

    fig.text(0.075, 0.935, "同一个天线，匹配前 vs 匹配后", color=INK,
             fontproperties=_fp(18, "bold"))
    fig.text(0.075, 0.895,
             "等效 R-C 负载模型：R = 35Ω，C 使 2.44 GHz 处 X = −20Ω；匹配网络 L = 2.8 nH、C = 0.85 pF。",
             color=MUTED, fontproperties=_fp(9.0))
    fig.text(0.075, 0.035,
             "教学模型，不是实测。真实天线的电阻和电抗随频率变化更复杂，带宽通常比这条曲线窄。",
             color="#8B857A", fontproperties=_fp(8.2))
    fig.savefig(ASSETS / "fig-06-return-loss.png", dpi=200, bbox_inches="tight",
                pad_inches=0.18)
    plt.close(fig)


if __name__ == "__main__":
    fig_reflection()
    fig_basics()
    fig_matching()
    fig_return_loss()
    print("figures written to", ASSETS)