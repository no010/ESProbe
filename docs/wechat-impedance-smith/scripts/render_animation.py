"""Build the matching animation page and export frames / MP4 / GIF."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

import smith_svg as S
from rf_model import ZL, lowpass_l_match

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "animation.html"
VIDEO = ROOT / "video"
FRAMES = VIDEO / "frames"
ASSETS = ROOT / "assets"
VIDEO.mkdir(exist_ok=True)
FRAMES.mkdir(exist_ok=True)

DARK = "#0C1721"
PANEL = "#101F2B"
CREAM = "#F7F0E2"
MUTED = "#93A8B5"
ORANGE = "#FF6A3D"
TEAL = "#35B8B4"

m = lowpass_l_match(ZL)
grid = S.grid_svg(show_labels=True)
defs = S.defs_svg()

HTML = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Smith chart matching loop</title>
<style>
  * {{ box-sizing:border-box; }}
  html,body {{ margin:0; padding:0; background:{DARK}; }}
  body {{ font-family:"Noto Sans SC","Microsoft YaHei",sans-serif; }}
  .stage {{
    width:900px; height:900px; position:relative; overflow:hidden;
    background:
      radial-gradient(760px 560px at 72% 36%, rgba(53,184,180,.14), transparent 65%),
      radial-gradient(500px 400px at 10% 92%, rgba(255,106,61,.10), transparent 60%),
      {DARK};
  }}
  .card {{ position:absolute; left:40px; top:40px; width:820px; height:820px; background:{PANEL}; border:1px solid #203543; border-radius:28px; padding:14px; box-shadow:0 30px 80px rgba(0,0,0,.4); }}
  svg#chart {{ width:100%; height:100%; display:block; }}
  svg#chart .disk {{ fill:none; }}
  svg#chart .outer {{ fill:none; stroke:#6F8797; stroke-width:2.2; }}
  svg#chart .axis {{ stroke:#33505f; stroke-width:1.2; stroke-dasharray:6 7; }}
  svg#chart .grid {{ fill:none; stroke:#33505f; stroke-width:1.05; }}
  svg#chart .grid-label {{ fill:#6F8797; font-size:12px; font-family:Consolas,monospace; }}
  svg#chart .edge {{ fill:{MUTED}; font-size:14px; }}
  .vswr-circle {{ fill:none; stroke:{TEAL}; stroke-width:1.8; stroke-dasharray:7 6; opacity:.5; }}
  .vswr-label {{ fill:{TEAL}; font-size:12.5px; font-weight:800; opacity:.8; paint-order:stroke; stroke:{PANEL}; stroke-width:5px; }}
  .gamma-disk {{ fill:{ORANGE}; fill-opacity:.05; stroke:{ORANGE}; stroke-opacity:.35; stroke-width:1.3; }}
  .radial {{ stroke:{ORANGE}; stroke-width:2; opacity:.75; }}
  .point {{ fill:{ORANGE}; stroke:{PANEL}; stroke-width:2.5; }}
  .start-point {{ fill:none; stroke:{ORANGE}; stroke-width:2; opacity:.75; }}
  .center-point {{ fill:{TEAL}; stroke:{PANEL}; stroke-width:2.5; }}
  .trace {{ fill:none; stroke:{ORANGE}; stroke-width:5.5; stroke-linecap:round; stroke-linejoin:round; filter:drop-shadow(0 0 7px rgba(255,106,61,.35)); }}
  .badge-c {{ fill:{PANEL}; stroke:{ORANGE}; stroke-width:1.8; }}
  .badge-t {{ fill:{ORANGE}; font-size:12px; font-weight:900; }}
  .hud {{ position:absolute; left:66px; top:66px; background:rgba(12,23,33,.82); border:1px solid #29404f; border-radius:12px; padding:9px 14px; font-family:Consolas,monospace; font-size:15px; color:{CREAM}; }}
  .hud b {{ color:{ORANGE}; }}
  .vswr-hud {{ position:absolute; right:66px; top:66px; text-align:right; }}
  .vswr-hud .lab {{ color:{MUTED}; font-size:12px; letter-spacing:.12em; }}
  .vswr-hud .val {{ color:{TEAL}; font-family:Consolas,monospace; font-size:26px; font-weight:800; }}
  .caption {{ position:absolute; left:0; right:0; bottom:34px; text-align:center; color:{CREAM}; font-size:26px; font-weight:900; letter-spacing:.01em; }}
  .caption span {{ color:{TEAL}; }}
  .bar {{ position:absolute; left:170px; right:170px; bottom:20px; height:3px; background:#203543; border-radius:2px; overflow:hidden; }}
  .bar i {{ display:block; height:100%; width:0; background:linear-gradient(90deg,{ORANGE},{TEAL}); }}
</style>
</head>
<body>
<div class="stage">
  <div class="card">
    <svg id="chart" viewBox="0 0 720 720">
      {defs}
      {grid}
      <g id="vswrCircles"></g>
      <g id="gamma"></g>
      <g id="trace"></g>
      <line id="radial" class="radial" x1="360" y1="360" x2="360" y2="360"></line>
      <circle id="startPoint" class="start-point" r="6" cx="-100" cy="-100"></circle>
      <circle id="point" class="point" r="7" cx="360" cy="360"></circle>
      <circle cx="360" cy="360" r="4.5" class="center-point"></circle>
      <text class="edge" x="52" y="344" text-anchor="end">短路</text>
      <text class="edge" x="52" y="366" text-anchor="end">0Ω</text>
      <text class="edge" x="668" y="344" text-anchor="start">开路</text>
      <text class="edge" x="668" y="366" text-anchor="start">∞</text>
      <text class="edge" x="360" y="36" text-anchor="middle">感性 +jX</text>
      <text class="edge" x="360" y="700" text-anchor="middle">容性 −jX</text>
    </svg>
  </div>
  <div class="hud" id="hud">当前点 <b>35.0 − j20.0Ω</b></div>
  <div class="vswr-hud"><div class="lab">VSWR</div><div class="val" id="vswrValue">1.80</div></div>
  <div class="caption" id="caption">起点：<span>35 − j20Ω</span></div>
  <div class="bar"><i id="bar"></i></div>
</div>
<script>
const Z0 = 50, F = 2.44e9, W = 2 * Math.PI * F;
const CX = 360, CY = 360, RR = 300;
const R = 35, X = -20;
const $ = id => document.getElementById(id);

function gamma(r, x) {{
  const zr = r / Z0, zi = x / Z0;
  const den = (zr + 1) * (zr + 1) + zi * zi;
  return {{ re: (zr * zr + zi * zi - 1) / den, im: (2 * zi) / den }};
}}
function pos(g) {{ return [CX + g.re * RR, CY - g.im * RR]; }}
function fmt(v) {{ return (v < 0 ? '−' : '') + Math.abs(v).toFixed(1); }}

const sol = (() => {{
  const zn = {{ r: R / Z0, x: X / Z0 }};
  const disc = zn.r - zn.r * zn.r;
  const roots = [-zn.x + Math.sqrt(disc), -zn.x - Math.sqrt(disc)].filter(v => v > 1e-9);
  const xl = roots.reduce((a, b) => Math.abs(a) <= Math.abs(b) ? a : b);
  const z1 = {{ r: zn.r, x: zn.x + xl }};
  const den = z1.r * z1.r + z1.x * z1.x;
  const y1 = {{ re: z1.r / den, im: -z1.x / den }};
  return {{ z0: zn, xl, z1, y1, bc: -y1.im, L: xl * Z0 / W, C: (-y1.im) / (W * Z0) }};
}})();

const g0 = gamma(R, X);
const g1 = gamma(sol.z1.r * Z0, sol.z1.x * Z0);
const p0 = pos(g0);

// full path point arrays
function seriesPath() {{
  const pts = [];
  for (let i = 0; i <= 80; i++) {{
    const zx = sol.z0.x + sol.xl * i / 80;
    pts.push(gamma(sol.z0.r * Z0, zx * Z0));
  }}
  return pts;
}}
function shuntPath() {{
  const pts = [];
  for (let i = 0; i <= 80; i++) {{
    const y = {{ re: sol.y1.re, im: sol.y1.im + sol.bc * i / 80 }};
    const den = y.re * y.re + y.im * y.im;
    const z = {{ r: y.re / den, x: -y.im / den }};
    pts.push(gamma(z.r * Z0, z.x * Z0));
  }}
  return pts;
}}
const P1 = seriesPath(), P2 = shuntPath();

function polyline(pts, count) {{
  let d = '';
  for (let i = 0; i < count && i < pts.length; i++) {{
    const [x, y] = pos(pts[i]);
    d += (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1) + ' ';
  }}
  return d;
}}

function drawVswr() {{
  let html = '';
  [[1.5, 0.2], [2.0, 1 / 3], [3.0, 0.5]].forEach(([v, rad]) => {{
    html += `<circle cx="360" cy="360" r="${{rad * RR}}" class="vswr-circle"></circle>`;
    html += `<text x="364" y="${{CY - rad * RR - 4}}" class="vswr-label">VSWR ${{v.toFixed(1)}}</text>`;
  }});
  $('vswrCircles').innerHTML = html;
}}

function renderAt(t) {{
  t = Math.max(0, Math.min(1, t));
  // point
  let g, label;
  if (t <= 0.45) {{
    const u = t / 0.45;
    const zx = sol.z0.x + sol.xl * u;
    g = gamma(sol.z0.r * Z0, zx * Z0);
    label = `${{fmt(R)}} ${{zx * Z0 < 0 ? '−' : '+'}} j${{Math.abs(zx * Z0).toFixed(1)}}Ω`;
  }} else if (t <= 0.9) {{
    const u = (t - 0.45) / 0.45;
    const y = {{ re: sol.y1.re, im: sol.y1.im + sol.bc * u }};
    const den = y.re * y.re + y.im * y.im;
    const z = {{ r: y.re / den, x: -y.im / den }};
    g = gamma(z.r * Z0, z.x * Z0);
    label = `${{fmt(z.r * Z0)}} ${{z.x < 0 ? '−' : '+'}} j${{Math.abs(z.x * Z0).toFixed(1)}}Ω`;
  }} else {{
    g = {{ re: 0, im: 0 }};
    label = '50.0 + j0.0Ω';
  }}
  const [px, py] = pos(g);
  $('point').setAttribute('cx', px); $('point').setAttribute('cy', py);
  $('radial').setAttribute('x2', px); $('radial').setAttribute('y2', py);
  $('hud').innerHTML = '当前点 <b>' + label + '</b>';
  $('gamma').innerHTML = `<circle cx="360" cy="360" r="${{Math.max(0.1, Math.hypot(g.re, g.im) * RR)}}" class="gamma-disk"></circle>`;
  $('startPoint').setAttribute('cx', p0[0]); $('startPoint').setAttribute('cy', p0[1]);

  const ag = Math.hypot(g.re, g.im);
  const vswr = ag > 0.9999 ? 99 : (1 + ag) / (1 - ag);
  $('vswrValue').textContent = vswr.toFixed(2);

  // trace
  const n1 = t <= 0.45 ? Math.floor(81 * t / 0.45) : 81;
  const n2 = t <= 0.45 ? 0 : Math.min(81, Math.floor(81 * (t - 0.45) / 0.45));
  let trace = '';
  if (n1 > 1) trace += `<path d="${{polyline(P1, n1)}}" class="trace"></path>`;
  if (n2 > 1) trace += `<path d="${{polyline(P2, n2)}}" class="trace"></path>`;
  if (n1 > 1) {{
    trace += `<circle cx="${{p0[0]}}" cy="${{p0[1]}}" r="6" class="start-point"></circle>`;
    trace += `<circle cx="${{(p0[0] + 360) / 2 - 18}}" cy="${{(p0[1] + 360) / 2}}" r="11" class="badge-c"></circle>`;
    trace += `<text x="${{(p0[0] + 360) / 2 - 18}}" y="${{(p0[1] + 360) / 2 + 4}}" text-anchor="middle" class="badge-t">1</text>`;
  }}
  if (n2 > 1) {{
    trace += `<circle cx="${{(360 + p0[0]) / 2 + 30}}" cy="${{(360 + p0[1]) / 2 - 6}}" r="11" class="badge-c"></circle>`;
    trace += `<text x="${{(360 + p0[0]) / 2 + 30}}" y="${{(360 + p0[1]) / 2 - 2}}" text-anchor="middle" class="badge-t">2</text>`;
  }}
  $('trace').innerHTML = trace;

  let cap;
  if (t < 0.08) cap = '起点：<span>35 − j20Ω</span>';
  else if (t < 0.45) cap = '① 串联 <span>2.8 nH</span>　沿等电阻圆走';
  else if (t < 0.9) cap = '② 并联 <span>0.85 pF</span>　沿等电导圆走';
  else cap = '圆心：<span>50Ω</span>　反射消失';
  $('caption').innerHTML = cap;
  $('bar').style.width = (t * 100).toFixed(1) + '%';
}}

drawVswr();
renderAt(0);
window.renderAt = renderAt;
</script>
</body>
</html>
"""


def build_html():
    OUT.write_text(HTML, encoding="utf-8")
    print("wrote", OUT, len(HTML), "bytes")


def frames():
    # 9 seconds at 24 fps
    n = 216
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 900}, device_scale_factor=1)
        page.set_content(HTML, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(200)
        for i in range(n):
            page.evaluate("(t)=>window.renderAt(t)", i / (n - 1))
            page.wait_for_timeout(8)
            page.screenshot(path=str(FRAMES / f"frame_{i:04d}.png"))
            if i % 24 == 0:
                print("frame", i)
        browser.close()
    print("frames", n)


def encode():
    mp4 = VIDEO / "matching-loop.mp4"
    gif = ASSETS / "matching-loop.gif"
    subprocess.run([
        "ffmpeg", "-y", "-framerate", "24", "-i", str(FRAMES / "frame_%04d.png"),
        "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(mp4),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-y", "-framerate", "24", "-i", str(FRAMES / "frame_%04d.png"),
        "-vf", "fps=12,scale=720:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=160[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3",
        "-loop", "0", str(gif),
    ], check=True)
    for path in (mp4, gif):
        print(path.name, round(path.stat().st_size / 1024 / 1024, 2), "MB")


if __name__ == "__main__":
    build_html()
    frames()
    encode()