"""Render the article figures as HTML/SVG so typography and layout are exact."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

import smith_svg as S
from rf_model import Z0, ZL, gamma, reflection_readout, lowpass_l_match

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

PAPER = S.PAPER
INK = S.INK
MUTED = S.MUTED
TEAL = S.TEAL
COPPER = S.COPPER
CREAM = S.CREAM
GRID = S.GRID

BASE_CSS = f"""
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: {PAPER}; }}
body {{ font-family: "Noto Sans SC", "Microsoft YaHei", sans-serif; color: {INK}; }}
.figure {{
  width: 1600px; height: 1000px; padding: 44px 52px; background: {PAPER};
  display: flex; align-items: stretch; gap: 40px; overflow: hidden;
}}
.chart-col {{ width: 900px; display: flex; flex-direction: column; }}
.kicker {{ font-size: 17px; font-weight: 800; letter-spacing: .14em; color: {COPPER}; }}
.chart-head {{ height: 74px; flex: none; }}
.chart-head h1 {{ margin: 8px 0 0; font-size: 38px; line-height: 1.2; font-weight: 900; letter-spacing: -.01em; }}
.chart-wrap {{ flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; }}
.chart-wrap svg {{ width: 820px; height: 820px; display: block; }}
.panel {{
  flex: 1; background: {CREAM}; border: 1.5px solid {GRID}; border-radius: 26px;
  padding: 38px 38px 32px; display: flex; flex-direction: column;
}}
.panel h2 {{ margin: 0 0 6px; font-size: 27px; line-height: 1.3; font-weight: 900; color: {COPPER}; }}
.panel .sub {{ margin: 0 0 26px; font-size: 15px; color: {MUTED}; }}
.big {{ font-size: 60px; line-height: 1.05; font-weight: 900; letter-spacing: -.02em; margin: 14px 0 8px; }}
.big small {{ font-size: 26px; font-weight: 800; }}
.norm {{ font-size: 16px; color: {MUTED}; margin: 0 0 24px; }}
.rows {{ display: flex; flex-direction: column; }}
.row {{ display: grid; grid-template-columns: 1.1fr 1fr 1.35fr; align-items: center;
       padding: 11px 0; border-bottom: 1px solid {S.GRID_SOFT}; font-size: 15px; }}
.row .lab {{ color: {MUTED}; }}
.row .val {{ font-family: Consolas, "SFMono-Regular", monospace; font-size: 20px; color: {INK}; }}
.row .note {{ color: #9A9488; font-size: 12.5px; text-align: right; }}
.bar-label {{ margin: 22px 0 8px; font-size: 13px; color: {MUTED}; }}
.bar {{ display: flex; height: 14px; border-radius: 7px; overflow: hidden; }}
.bar .in {{ background: {TEAL}; }}
.bar .ref {{ background: {COPPER}; }}
.bar-foot {{ display: flex; justify-content: space-between; margin-top: 8px; font-size: 13px; font-weight: 700; }}
.bar-foot .in {{ color: {TEAL}; }}
.bar-foot .ref {{ color: {COPPER}; }}
.steps {{ display: flex; flex-direction: column; gap: 22px; }}
.step {{ display: grid; grid-template-columns: 44px 1fr; gap: 8px; }}
.step .num {{ color: {COPPER}; font-weight: 900; font-size: 15px; padding-top: 3px; }}
.step h3 {{ margin: 0 0 5px; font-size: 19px; font-weight: 900; }}
.step p {{ margin: 0; font-size: 14.5px; line-height: 1.75; color: {MUTED}; }}
.quote {{ margin-top: auto; padding-top: 26px; }}
.quote .q {{ font-size: 13px; font-weight: 800; color: {TEAL}; letter-spacing: .08em; }}
.quote .text {{ margin-top: 6px; font-size: 24px; line-height: 1.4; font-weight: 900; }}
.result {{ margin-top: 24px; padding: 20px 22px; border: 1.5px solid {TEAL}; background: #E7F0EE; border-radius: 16px; }}
.result .lab {{ font-size: 13px; font-weight: 800; color: {TEAL}; letter-spacing: .06em; }}
.result .val {{ margin-top: 8px; font-family: Consolas, monospace; font-size: 24px; }}
.why {{ margin-top: auto; }}
.why h3 {{ margin: 0 0 10px; font-size: 19px; }}
.why p {{ margin: 0; color: {MUTED}; font-size: 14.5px; line-height: 1.8; }}
.foot {{ margin-top: 12px; font-size: 12.5px; color: #8B857A; line-height: 1.7; }}

.smith .outer {{ fill: none; stroke: {INK}; stroke-width: 2.2; }}
.smith .disk {{ fill: none; }}
.smith .axis {{ stroke: {GRID}; stroke-width: 1.2; stroke-dasharray: 6 6; }}
.smith .grid {{ fill: none; stroke: {GRID}; stroke-width: 1.1; }}
.smith .grid-label {{ fill: {MUTED}; font-size: 12.5px; font-family: Consolas, monospace; }}
.smith .edge {{ fill: {MUTED}; font-size: 14px; }}
.smith .vswr-circle {{ fill: none; stroke: {TEAL}; stroke-width: 2; stroke-dasharray: 8 6; opacity: .9; }}
.smith .vswr-label {{ fill: {TEAL}; font-size: 13.5px; font-weight: 800; }}
.smith .highlight {{ fill: none; stroke: {TEAL}; stroke-width: 5; opacity: .9; }}
.smith .highlight-soft {{ fill: none; stroke: {S.TEAL_LIGHT}; stroke-width: 6; opacity: .95; }}
.smith .highlight-dash {{ fill: none; stroke: {TEAL}; stroke-width: 3.5; stroke-dasharray: 9 7; opacity: .8; }}
.smith .trace {{ fill: none; stroke: {COPPER}; stroke-width: 6.5; stroke-linecap: round; }}
.smith .point-copper {{ fill: {COPPER}; stroke: {CREAM}; stroke-width: 2.6; }}
.smith .point-teal {{ fill: {TEAL}; stroke: {CREAM}; stroke-width: 2.6; }}
.smith .badge {{ fill: {CREAM}; stroke: {COPPER}; stroke-width: 2; }}
.smith .badge-text {{ fill: {COPPER}; font-size: 13px; font-weight: 900; }}
.smith .point-label {{ fill: {COPPER}; font-size: 18px; font-weight: 900; }}
.smith .point-label-teal {{ fill: {TEAL}; font-size: 17px; font-weight: 900; }}
.smith .chart-note {{ fill: {TEAL}; font-size: 13.5px; font-weight: 700; }}
.smith .chart-note-soft {{ fill: {MUTED}; font-size: 13px; }}
.smith .gamma-disk {{ fill: {S.COPPER_LIGHT}; opacity: .20; }}
.smith .gamma-line {{ stroke: {COPPER}; stroke-width: 2.4; }}
"""


def html_doc(body: str) -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>{BASE_CSS}</style></head><body>{body}</body></html>"""


def side_panel_reflection() -> str:
    r = reflection_readout(ZL)
    rows = [
        ("|Γ|", f"{r['abs_gamma']:.3f}", "反射系数模"),
        ("Γ 相角", f"{r['gamma_deg']:.1f}°", "由参考面决定"),
        ("VSWR", f"{r['vswr']:.2f}", "驻波比"),
        ("回波损耗", f"{r['return_loss_db']:.1f} dB", "越大越好"),
        ("反射功率", f"{r['reflected_fraction'] * 100:.1f} %", "入射功率占比"),
        ("失配损耗", f"{r['mismatch_loss_db']:.2f} dB", "相对理想匹配"),
    ]
    row_html = "".join(
        f'<div class="row"><div class="lab">{a}</div><div class="val">{b}</div><div class="note">{c}</div></div>'
        for a, b, c in rows
    )
    inside = 100 * (1 - r["reflected_fraction"])
    refl = 100 * r["reflected_fraction"]
    return f"""
    <div class="panel">
      <h2>读数 @ 2.44 GHz</h2>
      <div class="sub">Z0 = 50Ω　·　单频教学示例</div>
      <div class="big">35 <small>− j</small>20 <small>Ω</small></div>
      <div class="norm">归一化　z = 0.70 − j0.40</div>
      <div class="rows">{row_html}</div>
      <div class="bar-label">功率去向</div>
      <div class="bar"><div class="in" style="width:{inside:.1f}%"></div><div class="ref" style="width:{refl:.1f}%"></div></div>
      <div class="bar-foot"><span class="in">进入天线 {inside:.1f}%</span><span class="ref">反射 {refl:.1f}%</span></div>
      <div class="foot">虚线圆为等驻波比圆，圆心是 50Ω。VSWR 1.8 的失配损耗只有 0.37 dB，这正是很多天线“看起来不匹配、实际还能用”的原因。</div>
    </div>"""


def chart_reflection() -> str:
    g = gamma(ZL)
    u, v = g.real, g.imag
    return f"""
{S.chart_open()}
{S.defs_svg()}
{S.grid_svg()}
{S.vswr_circles_svg()}
<circle cx="360" cy="360" r="{abs(g) * S.R:.2f}" class="gamma-disk"/>
<line x1="360" y1="360" x2="{S.sx(u):.2f}" y2="{S.sy(v):.2f}" class="gamma-line"/>
<circle cx="360" cy="360" r="4" fill="{S.INK}"/>
{S.load_point_svg(ZL / Z0, "35 − j20Ω")}
<text x="{S.sx(u):.2f}" y="{S.sy(v) + 46:.2f}" class="chart-note-soft" text-anchor="middle">|Γ| = 0.286</text>
{S.text_block(48, 338, ["短路", "0Ω"], "edge", "end", 22)}
{S.text_block(672, 338, ["开路", "∞"], "edge", "start", 22)}
<text x="360" y="36" class="edge" text-anchor="middle">感性 +jX</text>
<text x="360" y="700" class="edge" text-anchor="middle">容性 −jX</text>
{S.chart_close()}
"""


def fig_reflection():
    body = f"""
<div class="figure">
  <div class="chart-col">
    <div class="chart-head">
      <div class="kicker">SMITH CHART / 01</div>
      <h1>反射系数平面：一张图读出失配</h1>
    </div>
    <div class="chart-wrap">{chart_reflection()}</div>
  </div>
  {side_panel_reflection()}
</div>"""
    render(html_doc(body), "fig-02-reflection.png", 1600, 1000)


def chart_basics() -> str:
    g = gamma(ZL / Z0)
    return f"""
{S.chart_open()}
{S.defs_svg()}
{S.grid_svg()}
<circle cx="{S.sx(0.5):.2f}" cy="360" r="{S.R * 0.5:.2f}" class="highlight"/>
<path d="{S.points_to_path(S.x_arc_points(-1.0)[0])}" class="highlight"/>
<circle cx="360" cy="360" r="6" class="point-teal"/>
{S.text_block(382, 386, ["50Ω", "圆心"], "point-label-teal", "start", 22)}
{S.load_point_svg(ZL / Z0, "35 − j20Ω")}
<text x="{S.sx(0.62):.2f}" y="{S.sy(0.36):.2f}" class="chart-note">r = 1</text>
<text x="{S.sx(0.50):.2f}" y="{S.sy(-0.55):.2f}" class="chart-note">x = −1</text>
{S.text_block(48, 338, ["短路", "0Ω"], "edge", "end", 22)}
{S.text_block(672, 338, ["开路", "∞"], "edge", "start", 22)}
<text x="360" y="36" class="edge" text-anchor="middle">感性 +jX</text>
<text x="360" y="700" class="edge" text-anchor="middle">容性 −jX</text>
{S.chart_close()}
"""


def side_panel_basics() -> str:
    return f"""
    <div class="panel">
      <h2>这张图怎么读</h2>
      <div class="sub">阻抗圆图（Z 平面）</div>
      <div class="steps">
        <div class="step"><div class="num">01</div><div><h3>先归一化</h3><p>z = Z<sub>L</sub> / Z<sub>0</sub>。圆心就是 z = 1，也就是 50Ω。</p></div></div>
        <div class="step"><div class="num">02</div><div><h3>看反射系数</h3><p>Γ = (z − 1)/(z + 1)。离圆心越远，反射越大；圆周就是全反射。</p></div></div>
        <div class="step"><div class="num">03</div><div><h3>串联元件</h3><p>沿等电阻圆走：串联电感向上，串联电容向下。</p></div></div>
        <div class="step"><div class="num">04</div><div><h3>并联元件</h3><p>换成导纳看：并联电容/电感沿等电导圆走。</p></div></div>
      </div>
      <div class="quote">
        <div class="q">一句话</div>
        <div class="text">圆心 = 匹配；</div>
        <div class="text">圆周 = 全反射。</div>
      </div>
      <div class="foot">细线是等电阻圆与等电抗弧；粗线是文中举的两条。圆图不是另一套公式，它是 Γ 的极坐标纸。</div>
    </div>"""


def fig_basics():
    body = f"""
<div class="figure">
  <div class="chart-col">
    <div class="chart-head">
      <div class="kicker">SMITH CHART / 02</div>
      <h1>阻抗圆图：把复平面折进一个圆</h1>
    </div>
    <div class="chart-wrap">{chart_basics()}</div>
  </div>
  {side_panel_basics()}
</div>"""
    render(html_doc(body), "fig-03-smith-basics.png", 1600, 1000)


def chart_matching() -> str:
    m = lowpass_l_match(ZL)
    g0 = gamma(ZL / Z0)
    return f"""
{S.chart_open()}
{S.defs_svg()}
{S.grid_svg(show_labels=True)}
<circle cx="{S.sx(0.7 / 1.7):.2f}" cy="360" r="{S.R / 1.7:.2f}" class="highlight-soft"/>
<circle cx="{S.sx(-0.5):.2f}" cy="360" r="{S.R * 0.5:.2f}" class="highlight-dash"/>
{S.matching_path_svg(ZL / Z0, m["z_after_l"])}
{S.load_point_svg(ZL / Z0, "起点\n35 − j20Ω")}
<circle cx="360" cy="360" r="7" class="point-teal"/>
<text x="382" y="392" class="point-label-teal" text-anchor="start">50Ω</text>
{S.text_block(48, 338, ["短路", "0Ω"], "edge", "end", 22)}
{S.text_block(672, 338, ["开路", "∞"], "edge", "start", 22)}
<text x="360" y="36" class="edge" text-anchor="middle">感性 +jX</text>
<text x="360" y="700" class="edge" text-anchor="middle">容性 −jX</text>
{S.chart_close()}
"""


def side_panel_matching() -> str:
    return f"""
    <div class="panel">
      <h2>把点走回圆心</h2>
      <div class="sub">f = 2.44 GHz　·　Z0 = 50Ω</div>
      <div class="rows">
        <div class="row"><div class="lab">起点</div><div class="val">0.70 − j0.40</div><div class="note">35 − j20Ω</div></div>
        <div class="row"><div class="lab" style="color:{COPPER};font-weight:800">① 串联 L</div><div class="val">+ j0.858</div><div class="note" style="color:{INK};font-weight:800">2.8 nH</div></div>
        <div class="row"><div class="lab" style="color:{COPPER};font-weight:800">② 并联 C</div><div class="val">+ j0.655</div><div class="note" style="color:{INK};font-weight:800">0.85 pF</div></div>
        <div class="row"><div class="lab">终点</div><div class="val">1.00 + j0.00</div><div class="note" style="color:{INK};font-weight:800">50.0Ω</div></div>
      </div>
      <div class="result"><div class="lab">校验</div><div class="val">Zin = 50.0 Ω　VSWR = 1.00</div></div>
      <div class="why">
        <h3>为什么不是 15Ω 电阻？</h3>
        <p>串联电阻能把实部凑到 50Ω，但 −j20Ω 还在，而且电阻会发热。LC 匹配把能量留在路上，而不是变成热。</p>
      </div>
      <div class="foot">理想元件、单频点计算；实际板上还要算焊盘寄生、元件 Q 和铜箔公差。</div>
    </div>"""


def fig_matching():
    body = f"""
<div class="figure">
  <div class="chart-col">
    <div class="chart-head">
      <div class="kicker">SMITH CHART / 03</div>
      <h1>两个元件，把 35 − j20Ω 拉回圆心</h1>
    </div>
    <div class="chart-wrap">{chart_matching()}</div>
  </div>
  {side_panel_matching()}
</div>"""
    render(html_doc(body), "fig-04-matching-path.png", 1600, 1000)


def render(html: str, name: str, width: int, height: int, scale: int = 2):
    html_path = ASSETS / name.replace(".png", ".html")
    html_path.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=scale)
        page.set_content(html, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(150)
        el = page.locator(".figure")
        tmp = ASSETS / ("_" + name)
        el.screenshot(path=str(tmp))
        browser.close()
    im = Image.open(tmp).convert("RGB")
    im = im.resize((width, height), Image.LANCZOS)
    im.save(ASSETS / name, quality=95)
    tmp.unlink(missing_ok=True)
    print("wrote", name, im.size)


if __name__ == "__main__":
    fig_reflection()
    fig_basics()
    fig_matching()