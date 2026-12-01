"""Write the standalone, offline Smith chart lab (single HTML file)."""
from __future__ import annotations

from pathlib import Path

import smith_svg as S
from rf_model import ZL, lowpass_l_match

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "smith-chart.html"
ASSETS = ROOT / "assets"

DARK = "#0C1721"
PANEL = "#101F2B"
CREAM = "#F7F0E2"
MUTED = "#93A8B5"
GRID = "#2A3D4C"
OUTER = "#6F8797"
ORANGE = "#FF6A3D"
TEAL = "#35B8B4"

m = lowpass_l_match(ZL)
grid = S.grid_svg(show_labels=True)
defs = S.defs_svg()

HTML = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smith Chart Lab · 把点拉回圆心</title>
<style>
  :root {{
    --bg:{DARK}; --panel:{PANEL}; --cream:{CREAM}; --muted:{MUTED};
    --grid:#33505f; --outer:{OUTER}; --orange:{ORANGE}; --teal:{TEAL};
  }}
  * {{ box-sizing:border-box; }}
  html,body {{ margin:0; padding:0; background:var(--bg); color:var(--cream); }}
  body {{
    font-family:"Noto Sans SC","Microsoft YaHei",sans-serif;
    background:
      radial-gradient(1000px 700px at 75% 30%, rgba(53,184,180,.10), transparent 65%),
      radial-gradient(700px 500px at 10% 90%, rgba(255,106,61,.08), transparent 60%),
      var(--bg);
    min-height:100vh;
  }}
  .wrap {{ max-width:1280px; margin:0 auto; padding:38px 28px 48px; }}
  header {{ display:flex; align-items:flex-end; justify-content:space-between; gap:24px; margin-bottom:26px; }}
  .kicker {{ color:var(--teal); font-size:13px; font-weight:900; letter-spacing:.18em; }}
  h1 {{ margin:6px 0 8px; font-size:38px; line-height:1.2; font-weight:900; letter-spacing:-.02em; }}
  .lede {{ margin:0; color:var(--muted); font-size:15px; line-height:1.7; max-width:620px; }}
  .badge {{ font-size:12px; color:var(--muted); border:1px solid #29404f; border-radius:999px; padding:8px 14px; white-space:nowrap; }}
  main {{ display:grid; grid-template-columns:minmax(0,1fr) 390px; gap:26px; align-items:start; }}
  .chart-card {{ position:relative; background:var(--panel); border:1px solid #203543; border-radius:26px; padding:14px; box-shadow:0 30px 70px rgba(0,0,0,.35); }}
  .chart-hud {{ position:absolute; z-index:3; left:28px; top:28px; background:rgba(12,23,33,.82); border:1px solid #29404f; border-radius:12px; padding:9px 13px; font-family:Consolas,monospace; font-size:14px; color:var(--cream); pointer-events:none; }}
  .chart-hud b {{ color:var(--orange); }}
  svg#chart {{ width:100%; height:auto; display:block; touch-action:none; cursor:crosshair; }}
  svg#chart .disk {{ fill:none; }}
  svg#chart .outer {{ fill:none; stroke:var(--outer); stroke-width:2.2; }}
  svg#chart .axis {{ stroke:var(--grid); stroke-width:1.2; stroke-dasharray:6 7; }}
  svg#chart .grid {{ fill:none; stroke:var(--grid); stroke-width:1.05; }}
  svg#chart .grid-label {{ fill:#6F8797; font-size:12px; font-family:Consolas,monospace; }}
  svg#chart .edge {{ fill:var(--muted); font-size:14px; }}
  .vswr-circle {{ fill:none; stroke:var(--teal); stroke-width:1.8; stroke-dasharray:7 6; opacity:.55; }}
  .vswr-label {{ fill:var(--teal); font-size:12.5px; font-weight:800; opacity:.85; paint-order:stroke; stroke:var(--panel); stroke-width:5px; }}
  .gamma-disk {{ fill:var(--orange); fill-opacity:.05; stroke:var(--orange); stroke-opacity:.40; stroke-width:1.3; }}
  .radial {{ stroke:var(--orange); stroke-width:2; opacity:.8; }}
  .point {{ fill:var(--orange); stroke:var(--panel); stroke-width:2.5; }}
  .start-point {{ fill:none; stroke:var(--orange); stroke-width:2; opacity:.7; }}
  .center-point {{ fill:var(--teal); stroke:var(--panel); stroke-width:2.5; }}
  .trace {{ fill:none; stroke:var(--orange); stroke-width:5.5; stroke-linecap:round; stroke-linejoin:round; }}
  .badge-c {{ fill:var(--panel); stroke:var(--orange); stroke-width:1.8; }}
  .badge-t {{ fill:var(--orange); font-size:12px; font-weight:900; }}
  .chart-label {{ fill:var(--cream); font-size:17px; font-weight:900; paint-order:stroke; stroke:var(--panel); stroke-width:6px; }}
  .chart-label-teal {{ fill:var(--teal); font-size:16px; font-weight:900; paint-order:stroke; stroke:var(--panel); stroke-width:6px; }}
  aside {{ background:var(--panel); border:1px solid #203543; border-radius:26px; padding:26px 26px 22px; }}
  .read-title {{ color:var(--muted); font-size:12px; letter-spacing:.12em; font-weight:800; }}
  .zline {{ display:flex; align-items:baseline; gap:8px; margin:8px 0 2px; }}
  .zline .z {{ font-family:Consolas,monospace; font-size:32px; font-weight:800; color:var(--orange); }}
  .zline .u {{ color:var(--muted); font-size:15px; }}
  .gamma {{ color:var(--muted); font-size:13px; margin-bottom:18px; }}
  .rows {{ display:flex; flex-direction:column; border-top:1px solid #203543; }}
  .row {{ display:flex; justify-content:space-between; align-items:center; padding:10px 0; border-bottom:1px solid #1b2e3b; font-size:14px; }}
  .row .k {{ color:var(--muted); }}
  .row .v {{ font-family:Consolas,monospace; font-size:17px; color:var(--cream); }}
  .controls {{ margin-top:22px; }}
  .control {{ margin-bottom:14px; }}
  .control .top {{ display:flex; justify-content:space-between; font-size:13px; color:var(--muted); margin-bottom:6px; }}
  .control .top b {{ color:var(--cream); font-family:Consolas,monospace; font-size:14px; }}
  input[type=range] {{ width:100%; height:4px; appearance:none; background:#29404f; border-radius:2px; outline:none; }}
  input[type=range]::-webkit-slider-thumb {{ appearance:none; width:17px; height:17px; border-radius:50%; background:var(--orange); border:2px solid var(--panel); cursor:grab; }}
  input[type=range]::-moz-range-thumb {{ width:15px; height:15px; border-radius:50%; background:var(--orange); border:2px solid var(--panel); cursor:grab; }}
  .match {{ margin-top:20px; border:1px solid #2c4c4b; background:#0d2226; border-radius:16px; padding:14px 16px; }}
  .match .lab {{ color:var(--teal); font-size:12px; font-weight:900; letter-spacing:.08em; }}
  .match .line {{ display:flex; justify-content:space-between; margin-top:8px; font-size:14px; }}
  .match .line span:first-child {{ color:var(--muted); }}
  .match .line span:last-child {{ font-family:Consolas,monospace; color:var(--cream); }}
  .match .final {{ margin-top:10px; font-family:Consolas,monospace; font-size:19px; color:var(--teal); }}
  .buttons {{ display:flex; gap:10px; margin-top:18px; flex-wrap:wrap; }}
  button {{ appearance:none; border:1px solid #2d4a5a; background:#132836; color:var(--cream); font:inherit; font-size:14px; font-weight:800; padding:10px 14px; border-radius:12px; cursor:pointer; }}
  button.primary {{ background:var(--orange); border-color:var(--orange); color:#1a120e; }}
  button:hover {{ filter:brightness(1.08); }}
  .status {{ min-height:22px; margin-top:12px; font-size:12.5px; color:var(--muted); line-height:1.6; }}
  footer {{ margin-top:26px; color:var(--muted); font-size:12.5px; line-height:1.8; }}
  @media (max-width: 980px) {{
    main {{ grid-template-columns:1fr; }}
    h1 {{ font-size:30px; }}
    header {{ align-items:flex-start; flex-direction:column; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="kicker">SMITH CHART LAB · 2.44 GHz</div>
      <h1>把点拉回圆心</h1>
      <p class="lede">拖动圆点，或调 R / X。匹配演示用两元件 L 网络：先串联电感，再并联电容。读数会跟着当前阻抗走，不只看最后那个 50Ω。</p>
    </div>
    <div class="badge">Z0 = 50Ω　·　单频教学模型</div>
  </header>

  <main>
    <div class="chart-card">
      <div class="chart-hud" id="hud">当前点 <b>35.0 − j20.0Ω</b></div>
      <svg id="chart" viewBox="0 0 720 720" role="img" aria-label="可交互史密斯圆图">
        {defs}
        {grid}
        <g id="vswr"></g>
        <g id="gamma"></g>
        <g id="trace"></g>
        <line id="radial" class="radial" x1="360" y1="360" x2="360" y2="360"></line>
        <circle id="startPoint" class="start-point" r="6" cx="-100" cy="-100"></circle>
        <circle id="point" class="point" r="7" cx="360" cy="360"></circle>
        <circle cx="360" cy="360" r="4.5" class="center-point"></circle>
        <text class="chart-label-teal" x="382" y="390">50Ω</text>
        <text class="edge" x="52" y="344" text-anchor="end">短路</text>
        <text class="edge" x="52" y="366" text-anchor="end">0Ω</text>
        <text class="edge" x="668" y="344" text-anchor="start">开路</text>
        <text class="edge" x="668" y="366" text-anchor="start">∞</text>
        <text class="edge" x="360" y="36" text-anchor="middle">感性 +jX</text>
        <text class="edge" x="360" y="700" text-anchor="middle">容性 −jX</text>
      </svg>
    </div>

    <aside>
      <div class="read-title">负载读数 ZL</div>
      <div class="zline"><span class="z" id="zText">35.0 − j20.0</span><span class="u">Ω</span></div>
      <div class="gamma" id="gText">Γ = 0.286 ∠ −113.6°</div>
      <div class="rows">
        <div class="row"><span class="k">VSWR</span><span class="v" id="vswrText">1.80</span></div>
        <div class="row"><span class="k">回波损耗</span><span class="v" id="rlText">10.9 dB</span></div>
        <div class="row"><span class="k">反射功率</span><span class="v" id="refText">8.2 %</span></div>
        <div class="row"><span class="k">失配损耗</span><span class="v" id="mlText">0.37 dB</span></div>
      </div>

      <div class="controls">
        <div class="control">
          <div class="top"><span>实部 R</span><b id="rVal">35 Ω</b></div>
          <input id="rSlider" type="range" min="5" max="150" step="1" value="35">
        </div>
        <div class="control">
          <div class="top"><span>虚部 X</span><b id="xVal">−20 Ω</b></div>
          <input id="xSlider" type="range" min="-100" max="100" step="1" value="-20">
        </div>
      </div>

      <div class="match">
        <div class="lab">两元件 L 匹配 · f = 2.44 GHz</div>
        <div class="line"><span>① 串联 L</span><span id="lVal">2.8 nH</span></div>
        <div class="line"><span>② 并联 C</span><span id="cVal">0.85 pF</span></div>
        <div class="final" id="finalVal">Zin = 50.0 Ω　VSWR = 1.00</div>
      </div>

      <div class="buttons">
        <button class="primary" id="play">播放匹配</button>
        <button id="example">示例 35 − j20</button>
        <button id="clear">清除轨迹</button>
      </div>
      <div class="status" id="status">拖动图上的橙色圆点，或直接调滑块。</div>
    </aside>
  </main>

  <footer>
    教学模型：理想元件、单频点、Z0 = 50Ω。真实天线还要看频段内轨迹、外壳、手和地平面；匹配到圆心不等于天线效率高。
    <br>单文件离线版，可直接双击打开；无需网络。
  </footer>
</div>

<script>
const Z0 = 50;
const F = 2.44e9;
const W = 2 * Math.PI * F;
const CX = 360, CY = 360, RR = 300;

const $ = id => document.getElementById(id);
const rSlider = $('rSlider'), xSlider = $('xSlider');
const point = $('point'), startPoint = $('startPoint'), radial = $('radial');
const traceG = $('trace'), gammaG = $('gamma'), vswrG = $('vswr');

let current = {{ r: 35, x: -20 }};
let anim = {{ raf: 0, running: false }};
let matchedOnce = false;

function gamma(r, x) {{
  const zr = r / Z0, zi = x / Z0;
  const den = (zr + 1) * (zr + 1) + zi * zi;
  return {{ re: (zr * zr + zi * zi - 1) / den, im: (2 * zi) / den }};
}}
function zFromGamma(gr, gi) {{
  const den = (1 - gr) * (1 - gr) + gi * gi;
  return {{ r: Z0 * (1 - gr * gr - gi * gi) / den, x: Z0 * (2 * gi) / den }};
}}
function fmt(v, n = 1) {{
  const s = Math.abs(v).toFixed(n);
  return v < 0 ? '−' + s : s;
}}
function pos(g) {{ return [CX + g.re * RR, CY - g.im * RR]; }}

function readout(r, x) {{
  const g = gamma(r, x);
  const ag = Math.hypot(g.re, g.im);
  const vswr = ag >= 0.9999 ? 999 : (1 + ag) / (1 - ag);
  const rl = ag < 1e-4 ? Infinity : -20 * Math.log10(ag);
  const ml = ag >= 0.9999 ? Infinity : -10 * Math.log10(1 - ag * ag);
  return {{
    g, ag, vswr, rl, ml,
    zText: `${{fmt(r)}} ${{x < 0 ? '−' : '+'}} j${{Math.abs(x).toFixed(1)}}`,
    gText: `Γ = ${{ag.toFixed(3)}} ∠ ${{(Math.atan2(g.im, g.re) * 180 / Math.PI).toFixed(1)}}°`,
    vswrText: vswr > 99 ? '> 99' : vswr.toFixed(2),
    rlText: rl === Infinity ? '> 40 dB' : rl.toFixed(1) + ' dB',
    refText: (ag * ag * 100).toFixed(1) + ' %',
    mlText: ml === Infinity ? '> 20 dB' : ml.toFixed(2) + ' dB'
  }};
}}

function paintPoint(r, x) {{
  const g = gamma(r, x);
  const [px, py] = pos(g);
  point.setAttribute('cx', px); point.setAttribute('cy', py);
  radial.setAttribute('x2', px); radial.setAttribute('y2', py);
  $('hud').innerHTML = `当前点 <b>${{fmt(r)}} ${{x < 0 ? '−' : '+'}} j${{Math.abs(x).toFixed(1)}}Ω</b>`;
  // gamma disk
  gammaG.innerHTML = `<circle cx="360" cy="360" r="${{Math.max(0.1, Math.hypot(g.re, g.im) * RR)}}" class="gamma-disk"></circle>`;
}}

function updateReadout(r, x) {{
  const o = readout(r, x);
  $('zText').textContent = o.zText;
  $('gText').textContent = o.gText;
  $('vswrText').textContent = o.vswrText;
  $('rlText').textContent = o.rlText;
  $('refText').textContent = o.refText;
  $('mlText').textContent = o.mlText;
}}

function drawVswr() {{
  let html = '';
  [[1.5, 0.2], [2.0, 1 / 3], [3.0, 0.5]].forEach(([v, rad]) => {{
    html += `<circle cx="360" cy="360" r="${{rad * RR}}" class="vswr-circle"></circle>`;
    html += `<text x="364" y="${{CY - rad * RR - 4}}" class="vswr-label">VSWR ${{v.toFixed(1)}}</text>`;
  }});
  vswrG.innerHTML = html;
}}

function update(r, x, keepTrace = false) {{
  current.r = r; current.x = x;
  rSlider.value = Math.round(r); xSlider.value = Math.round(x);
  $('rVal').textContent = Math.round(r) + ' Ω';
  $('xVal').textContent = (x < 0 ? '−' : '') + Math.abs(Math.round(x)) + ' Ω';
  paintPoint(r, x);
  updateReadout(r, x);
  if (!keepTrace) {{ traceG.innerHTML = ''; startPoint.setAttribute('cx', -100); matchedOnce = false; }}
}}

function match(r, x) {{
  const zn = {{ r: r / Z0, x: x / Z0 }};
  const disc = zn.r - zn.r * zn.r;
  if (disc < 0) return null;
  const roots = [-zn.x + Math.sqrt(disc), -zn.x - Math.sqrt(disc)].filter(v => v > 1e-9);
  if (!roots.length) return null;
  const xl = roots.reduce((a, b) => Math.abs(a) <= Math.abs(b) ? a : b);
  const z1 = {{ r: zn.r, x: zn.x + xl }};
  const den = z1.r * z1.r + z1.x * z1.x;
  const y1 = {{ re: z1.r / den, im: -z1.x / den }};
  const bc = -y1.im;
  if (bc <= 0) return null;
  const L = xl * Z0 / W;
  const C = bc / (W * Z0);
  return {{ xl, z1, y1, bc, L, C }};
}}

function showSolution(sol) {{
  $('lVal').textContent = (sol.L * 1e9).toFixed(2) + ' nH';
  $('cVal').textContent = (sol.C * 1e12).toFixed(2) + ' pF';
  $('finalVal').textContent = 'Zin = 50.0 Ω　VSWR = 1.00';
}}

function pathSvg(sol) {{
  const z0 = {{ r: current.r / Z0, x: current.x / Z0 }};
  const g0 = gamma(current.r, current.x);
  const z1 = sol.z1;
  const g1 = gamma(z1.r * Z0, z1.x * Z0);
  const n = 48;
  let p1 = '';
  for (let i = 0; i <= n; i++) {{
    const t = i / n;
    const zz = {{ r: z0.r, x: z0.x + sol.xl * t }};
    const g = gamma(zz.r * Z0, zz.x * Z0);
    const [px, py] = pos(g);
    p1 += (i === 0 ? 'M' : 'L') + px.toFixed(1) + ',' + py.toFixed(1) + ' ';
  }}
  let p2 = '';
  for (let i = 0; i <= n; i++) {{
    const t = i / n;
    const y = {{ re: sol.y1.re, im: sol.y1.im + sol.bc * t }};
    const den = y.re * y.re + y.im * y.im;
    const z = {{ r: y.re / den, x: -y.im / den }};
    const g = gamma(z.r * Z0, z.x * Z0);
    const [px, py] = pos(g);
    p2 += (i === 0 ? 'M' : 'L') + px.toFixed(1) + ',' + py.toFixed(1) + ' ';
  }}
  return {{ p1, p2, g0, g1 }};
}}

function drawTrace(sol) {{
  const {{ p1, p2, g0, g1 }} = pathSvg(sol);
  const [x0, y0] = pos(g0);
  const [x1, y1] = pos(g1);
  traceG.innerHTML = `
    <path d="${{p1}}" class="trace"></path>
    <path d="${{p2}}" class="trace"></path>
    <circle cx="${{x1}}" cy="${{y1}}" r="5.5" class="point"></circle>
    <circle cx="${{x0}}" cy="${{y0}}" r="6" class="start-point"></circle>
    <circle cx="${{(x0 + x1) / 2 - 18}}" cy="${{(y0 + y1) / 2}}" r="11" class="badge-c"></circle>
    <text x="${{(x0 + x1) / 2 - 18}}" y="${{(y0 + y1) / 2 + 4}}" text-anchor="middle" class="badge-t">1</text>
    <circle cx="${{(x1 + 360) / 2 + 14}}" cy="${{(y1 + 360) / 2 - 12}}" r="11" class="badge-c"></circle>
    <text x="${{(x1 + 360) / 2 + 14}}" y="${{(y1 + 360) / 2 - 8}}" text-anchor="middle" class="badge-t">2</text>
  `;
}}

function clearTrace() {{
  cancelAnimationFrame(anim.raf);
  anim.running = false;
  traceG.innerHTML = '';
  startPoint.setAttribute('cx', -100);
  matchedOnce = false;
  $('status').textContent = '轨迹已清除。拖动圆点或调滑块继续。';
}}

function play() {{
  const sol = match(current.r, current.x);
  if (!sol) {{
    $('status').textContent = '这个负载用“串联 L + 并联 C”两元件拓扑无解；点“示例 35 − j20”再试。';
    return;
  }}
  cancelAnimationFrame(anim.raf);
  showSolution(sol);
  drawTrace(sol);
  anim.running = true;
  $('status').textContent = '正在匹配：先串联电感，再并联电容。橙色圆点是当前输入阻抗。';
  const z0 = {{ r: current.r / Z0, x: current.x / Z0 }};
  const start = performance.now();
  const dur = 2600;
  function frame(now) {{
    if (!anim.running) return;
    const t = Math.min(1, (now - start) / dur);
    // 0..0.45 series L; 0.45..0.9 shunt C; 0.9..1 settle
    let z;
    if (t < 0.45) {{
      const u = t / 0.45;
      z = {{ r: z0.r, x: z0.x + sol.xl * u }};
    }} else if (t < 0.9) {{
      const u = (t - 0.45) / 0.45;
      const y = {{ re: sol.y1.re, im: sol.y1.im + sol.bc * u }};
      const den = y.re * y.re + y.im * y.im;
      z = {{ r: y.re / den, x: -y.im / den }};
    }} else {{
      z = {{ r: 1, x: 0 }};
    }}
    const rr = Math.max(1, z.r * Z0);
    const xx = z.x * Z0;
    paintPoint(rr, xx);
    if (t < 1) {{
      anim.raf = requestAnimationFrame(frame);
    }} else {{
      anim.running = false;
      matchedOnce = true;
      $('hud').innerHTML = 'Zin <b>50.0Ω</b> · VSWR <b>1.00</b>';
      $('status').textContent = '到了圆心：Zin = 50Ω，VSWR = 1.00。换一个负载，再走一遍。';
    }}
  }}
  anim.raf = requestAnimationFrame(frame);
}}

function setLoad(r, x) {{
  cancelAnimationFrame(anim.raf);
  anim.running = false;
  update(r, x);
}}

rSlider.addEventListener('input', e => setLoad(+e.target.value, +xSlider.value));
xSlider.addEventListener('input', e => setLoad(+rSlider.value, +e.target.value));
$('play').addEventListener('click', play);
$('example').addEventListener('click', () => {{
  setLoad(35, -20);
  $('status').textContent = '示例负载：35 − j20Ω。点“播放匹配”看两个元件怎么把点走回圆心。';
}});
$('clear').addEventListener('click', clearTrace);

// drag on chart
const svg = $('chart');
let dragging = false;
function svgPoint(evt) {{
  const pt = svg.createSVGPoint();
  pt.x = evt.clientX; pt.y = evt.clientY;
  return pt.matrixTransform(svg.getScreenCTM().inverse());
}}
function dragTo(evt) {{
  const p = svgPoint(evt);
  let gr = (p.x - CX) / RR;
  let gi = (CY - p.y) / RR;
  const ag = Math.hypot(gr, gi);
  if (ag > 0.95) {{ gr *= 0.95 / ag; gi *= 0.95 / ag; }}
  const z = zFromGamma(gr, gi);
  const r = Math.min(150, Math.max(5, z.r));
  const x = Math.min(100, Math.max(-100, z.x));
  setLoad(r, x);
}}
svg.addEventListener('pointerdown', e => {{ dragging = true; svg.setPointerCapture(e.pointerId); dragTo(e); }});
svg.addEventListener('pointermove', e => {{ if (dragging) dragTo(e); }});
svg.addEventListener('pointerup', e => {{ dragging = false; }});
svg.addEventListener('pointercancel', () => {{ dragging = false; }});

drawVswr();
update(35, -20);
</script>
</body>
</html>
"""

def main():
    OUT.write_text(HTML, encoding="utf-8")
    print("wrote", OUT, len(HTML), "bytes")

if __name__ == "__main__":
    main()