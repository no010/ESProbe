"""Minimal, dependency-free Smith chart renderer to SVG.

Coordinates are the reflection-coefficient plane (u, v). The SVG has a
fixed 720x720 viewBox with the unit circle at (360, 360), radius 300.
"""
from __future__ import annotations

import math

CX = CY = 360.0
R = 300.0
PAPER = "#F7F3EA"
INK = "#18222C"
MUTED = "#6F756F"
GRID = "#D3CABA"
GRID_SOFT = "#E6DECD"
TEAL = "#167C86"
TEAL_LIGHT = "#8DC3C3"
COPPER = "#D2603A"
COPPER_LIGHT = "#F0B39D"
CREAM = "#FBF8F1"

R_VALUES = (0.2, 0.5, 1.0, 2.0, 5.0)
X_VALUES = (0.2, 0.5, 1.0, 2.0, 5.0)


def sx(u: float) -> float:
    return CX + u * R


def sy(v: float) -> float:
    return CY - v * R


def gamma_of_z(z: complex) -> complex:
    return (z - 1) / (z + 1)


def r_circle_points(r: float, n: int = 500):
    c = r / (1 + r)
    rad = 1 / (1 + r)
    return [(c + rad * math.cos(2 * math.pi * i / n),
             rad * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


def x_arc_points(x: float, n: int = 1200):
    """Constant-reactance arc clipped to |Gamma| <= 1. Returns list of runs."""
    if abs(x) < 1e-12:
        return []
    cx, cy = 1.0, 1.0 / x
    rad = 1.0 / abs(x)
    runs = []
    current = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        u = cx + rad * math.cos(t)
        v = cy + rad * math.sin(t)
        if u * u + v * v <= 1.0004:
            current.append((u, v))
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    # join wrap-around runs
    if len(runs) > 1 and runs[0][0] == runs[0][0] and runs[-1][-1] == runs[-1][-1]:
        first = runs[0]
        last = runs[-1]
        if len(first) > 1 and len(last) > 1:
            d0 = (first[0][0] - last[-1][0]) ** 2 + (first[0][1] - last[-1][1]) ** 2
            if d0 < 1e-8:
                runs = [last + first] + runs[1:-1]
    return runs


def g_circle_points(g: float, n: int = 500):
    c = -g / (1 + g)
    rad = 1 / (1 + g)
    return [(c + rad * math.cos(2 * math.pi * i / n),
             rad * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


def points_to_path(points, move=True) -> str:
    if not points:
        return ""
    parts = []
    for i, (u, v) in enumerate(points):
        cmd = "M" if (i == 0 and move) else "L"
        parts.append(f"{cmd}{sx(u):.2f},{sy(v):.2f}")
    return " ".join(parts)


def circle_el(cx: float, cy: float, r: float, cls: str = "grid", extra: str = "") -> str:
    return f'<circle cx="{sx(cx):.2f}" cy="{sy(cy):.2f}" r="{r * R:.2f}" class="{cls}" {extra}/>'


def grid_svg(*, show_labels: bool = True, grid_class: str = "grid") -> str:
    """Return the Smith chart grid as an SVG fragment."""
    out = [
        '<g class="smith-grid">',
        '<circle cx="360" cy="360" r="300" class="disk"/>',
        '<circle cx="360" cy="360" r="300" class="outer"/>',
        '<line x1="60" y1="360" x2="660" y2="360" class="axis"/>',
    ]
    for r in R_VALUES:
        out.append(circle_el(r / (1 + r), 0, 1 / (1 + r), grid_class))
        if show_labels:
            u = (r - 1) / (r + 1)
            out.append(f'<text x="{sx(u):.2f}" y="382" class="grid-label" text-anchor="middle">{r:g}</text>')
    for x in X_VALUES:
        for sign in (1, -1):
            for run in x_arc_points(sign * x):
                out.append(f'<path d="{points_to_path(run)}" class="{grid_class}"/>')
    out.append("</g>")
    return "".join(out)


def vswr_circles_svg() -> str:
    out = []
    labels = [(1.5, 0.2), (2.0, 1 / 3), (3.0, 0.5)]
    for vswr, rad in labels:
        out.append(
            f'<circle cx="360" cy="360" r="{rad * R:.2f}" class="vswr-circle"/>'
            f'<text x="364" y="{sy(rad) - 4:.2f}" class="vswr-label">VSWR {vswr:.1f}</text>'
        )
    return "".join(out)


def text_block(x: float, y: float, lines, cls: str, anchor: str = "middle",
               line_height: float = 21.0) -> str:
    if isinstance(lines, str):
        lines = lines.replace("\\n", "\n").split("\n")
    tspans = []
    for i, line in enumerate(lines):
        dy = 0 if i == 0 else line_height
        tspans.append(f'<tspan x="{x:.2f}" dy="{dy:.2f}">{line}</tspan>')
    return f'<text x="{x:.2f}" y="{y:.2f}" class="{cls}" text-anchor="{anchor}">{"".join(tspans)}</text>'


def load_point_svg(z_norm: complex, label: str = "", cls: str = "point-copper") -> str:
    g = gamma_of_z(z_norm)
    out = [f'<circle cx="{sx(g.real):.2f}" cy="{sy(g.imag):.2f}" r="5.6" class="{cls}"/>']
    if label:
        out.append(text_block(sx(g.real), sy(g.imag) + 23, label, "point-label", "middle"))
    return "".join(out)


def matching_path_svg(zl_norm: complex, z_after_l: complex) -> str:
    """Series-L segment plus shunt-C arc, with arrowheads and step badges."""
    g0 = gamma_of_z(zl_norm)
    g1 = gamma_of_z(z_after_l)
    # series segment
    seg = (
        f'<line x1="{sx(g0.real):.2f}" y1="{sy(g0.imag):.2f}" '
        f'x2="{sx(g1.real):.2f}" y2="{sy(g1.imag):.2f}" class="trace" marker-end="url(#arrow)"/>'
    )
    # shunt-C arc on the g=1 circle, center (-0.5, 0), radius 0.5
    ang0 = math.atan2(g1.imag - 0, g1.real + 0.5)
    ang1 = math.atan2(0 - 0, 0 + 0.5)
    delta = (ang1 - ang0 + math.pi) % (2 * math.pi) - math.pi
    pts = []
    for i in range(81):
        a = ang0 + delta * i / 80
        pts.append((-0.5 + 0.5 * math.cos(a), 0.5 * math.sin(a)))
    arc = f'<path d="{points_to_path(pts)}" class="trace" marker-end="url(#arrow)"/>'
    # badges
    mid = ((g0.real + g1.real) / 2, (g0.imag + g1.imag) / 2)
    mid2 = pts[38]
    badges = (
        f'<circle cx="{sx(mid[0]) - 20:.2f}" cy="{sy(mid[1]):.2f}" r="11" class="badge"/>'
        f'<text x="{sx(mid[0]) - 20:.2f}" y="{sy(mid[1]) + 4:.2f}" class="badge-text" text-anchor="middle">1</text>'
        f'<circle cx="{sx(mid2[0]) + 11:.2f}" cy="{sy(mid2[1]) - 18:.2f}" r="11" class="badge"/>'
        f'<text x="{sx(mid2[0]) + 11:.2f}" y="{sy(mid2[1]) - 14:.2f}" class="badge-text" text-anchor="middle">2</text>'
    )
    return seg + arc + badges


def defs_svg() -> str:
    return f'''
<defs>
  <clipPath id="disk"><circle cx="360" cy="360" r="300"/></clipPath>
  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto-start-reverse">
    <path d="M 0 0 L 10 5 L 0 10 z" fill="{COPPER}"/>
  </marker>
</defs>'''


def chart_open(cls: str = "smith") -> str:
    return f'<svg viewBox="0 0 720 720" class="{cls}" role="img" aria-label="Smith chart">'


def chart_close() -> str:
    return "</svg>"