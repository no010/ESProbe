"""Render the two WeChat cover images with a dark Smith chart."""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

import smith_svg as S
from rf_model import ZL, lowpass_l_match

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

DARK = "#0C1721"
DARK_2 = "#122430"
CREAM = "#F7F0E2"
MUTED = "#9BB0BC"
ORANGE = "#FF6A3D"
TEAL = "#35B8B4"
GRID = "#2A3D4C"

m = lowpass_l_match(ZL)
g0 = S.gamma_of_z(ZL / 50)
g1 = S.gamma_of_z(m["z_after_l"])


def chart() -> str:
    return f"""
{S.chart_open("cover-chart")}
<defs>
  <clipPath id="disk"><circle cx="360" cy="360" r="300"/></clipPath>
  <radialGradient id="glow">
    <stop offset="0%" stop-color="{TEAL}" stop-opacity=".55"/>
    <stop offset="55%" stop-color="{TEAL}" stop-opacity=".14"/>
    <stop offset="100%" stop-color="{TEAL}" stop-opacity="0"/>
  </radialGradient>
  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="{ORANGE}"/>
  </marker>
</defs>
{S.grid_svg(show_labels=False)}
<circle cx="{S.sx(0.5):.2f}" cy="360" r="150" class="cover-highlight"/>
<path d="{S.points_to_path(S.x_arc_points(-1.0)[0])}" class="cover-highlight-thin"/>
{S.matching_path_svg(ZL / 50, m["z_after_l"])}
<circle cx="360" cy="360" r="38" fill="url(#glow)"/>
<circle cx="{S.sx(g0.real):.2f}" cy="{S.sy(g0.imag):.2f}" r="7" class="cover-point-start"/>
<circle cx="360" cy="360" r="8" class="cover-point-center"/>
<text x="{S.sx(g0.real) + 12:.2f}" y="{S.sy(g0.imag) + 30:.2f}" class="cover-chart-label" fill="{CREAM}">35 − j20Ω</text>
<text x="382" y="398" class="cover-chart-label" fill="{TEAL}">50Ω</text>
{S.chart_close()}
"""


BASE = f"""
* {{ box-sizing: border-box; }}
html, body {{ margin:0; padding:0; background:{DARK}; }}
body {{ font-family:"Noto Sans SC","Microsoft YaHei",sans-serif; }}
.cover {{ position:relative; overflow:hidden; background:{DARK}; color:{CREAM}; }}
.cover:before {{
  content:""; position:absolute; inset:0;
  background:
    radial-gradient(900px 700px at 78% 45%, rgba(53,184,180,.14), transparent 65%),
    radial-gradient(700px 500px at 10% 90%, rgba(255,106,61,.10), transparent 60%),
    linear-gradient(135deg, {DARK} 0%, {DARK_2} 100%);
}}
.cover .grain {{ position:absolute; inset:0; opacity:.18;
  background-image: radial-gradient(rgba(255,255,255,.18) .6px, transparent .6px);
  background-size: 4px 4px; }}
.kicker {{ position:absolute; color:{TEAL}; font-weight:900; letter-spacing:.18em; }}
.title-50 {{ position:absolute; font-weight:900; line-height:.86; letter-spacing:-.04em; color:{CREAM}; }}
.title-rest {{ position:absolute; font-weight:900; line-height:1.05; letter-spacing:.01em; }}
.title-rest em {{ color:{ORANGE}; font-style:normal; }}
.subtitle {{ position:absolute; color:#D9CFC0; font-weight:500; line-height:1.55; }}
.meta {{ position:absolute; color:{MUTED}; letter-spacing:.06em; }}
.rule {{ position:absolute; height:1px; background:linear-gradient(90deg, rgba(247,240,226,.38), rgba(247,240,226,.04)); }}
.chart-wrap {{ position:absolute; overflow:hidden; }}
.cover-chart {{ width:100%; height:100%; display:block; }}
.cover .disk {{ fill:none; }}
.cover .grid {{ fill:none; stroke:{GRID}; stroke-width:1.1; }}
.cover .outer {{ fill:none; stroke:#6F8797; stroke-width:2.4; }}
.cover .axis {{ stroke:{GRID}; stroke-width:1.1; stroke-dasharray:6 7; }}
.cover .cover-highlight {{ fill:none; stroke:{TEAL}; stroke-width:4; opacity:.85; }}
.cover .cover-highlight-thin {{ fill:none; stroke:#2A8F91; stroke-width:2.2; opacity:.75; }}
.cover .trace {{ fill:none; stroke:{ORANGE}; stroke-width:6.5; stroke-linecap:round; filter:drop-shadow(0 0 8px rgba(255,106,61,.45)); }}
.cover .badge {{ fill:{DARK}; stroke:{ORANGE}; stroke-width:2; }}
.cover .badge-text {{ fill:{ORANGE}; font-size:13px; font-weight:900; }}
.cover .cover-point-start {{ fill:{ORANGE}; stroke:{DARK}; stroke-width:2.5; }}
.cover .cover-point-center {{ fill:{TEAL}; stroke:{DARK}; stroke-width:2.5; }}
.cover .cover-chart-label {{ font-size:19px; font-weight:900; paint-order:stroke; stroke:{DARK}; stroke-width:5px; }}
.cover .readout {{ position:absolute; border:1px solid rgba(247,240,226,.16); background:rgba(12,23,33,.55);
  backdrop-filter: blur(2px); border-radius:18px; color:{CREAM}; }}
.cover .readout .lab {{ color:{MUTED}; font-size:13px; letter-spacing:.1em; }}
.cover .readout .big {{ font-family:Consolas,monospace; font-size:28px; color:{ORANGE}; }}
.cover .readout .small {{ font-size:12px; color:{MUTED}; }}
"""


def cover_wide() -> str:
    return f"""
<div class="cover" style="width:2350px;height:1000px;">
  <div class="grain"></div>
  <div class="chart-wrap" style="left:1280px;top:-120px;width:1240px;height:1240px;">{chart()}</div>
  <div class="kicker" style="left:120px;top:118px;font-size:22px;">FunIO · 射频笔记 01</div>
  <div class="title-50" style="left:112px;top:176px;font-size:260px;">50Ω</div>
  <div class="title-rest" style="left:120px;top:452px;font-size:112px;">不是<em>电阻</em></div>
  <div class="subtitle" style="left:124px;top:620px;width:820px;font-size:34px;">用一张史密斯圆图，<br>把天线拉回圆心。</div>
  <div class="rule" style="left:120px;top:780px;width:820px;"></div>
  <div class="meta" style="left:124px;top:812px;font-size:20px;">2.44 GHz　·　35 − j20Ω → 50Ω　·　VSWR 1.80 → 1.00</div>
  <div class="readout" style="left:120px;top:872px;padding:12px 22px;">
    <span class="lab">失配损耗</span>　<span class="big">0.37 dB</span>　<span class="small">反射功率 8.2%</span>
  </div>
</div>"""


def cover_square() -> str:
    return f"""
<div class="cover" style="width:1080px;height:1080px;">
  <div class="grain"></div>
  <div class="chart-wrap" style="left:330px;top:410px;width:920px;height:920px;">{chart()}</div>
  <div class="kicker" style="left:72px;top:70px;font-size:18px;">FunIO · 射频笔记 01</div>
  <div class="title-50" style="left:66px;top:110px;font-size:190px;">50Ω</div>
  <div class="title-rest" style="left:72px;top:310px;font-size:78px;">不是<em>电阻</em></div>
  <div class="subtitle" style="left:74px;top:430px;width:560px;font-size:27px;">用一张史密斯圆图，<br>把天线拉回圆心。</div>
  <div class="rule" style="left:74px;top:560px;width:500px;"></div>
  <div class="meta" style="left:74px;top:584px;font-size:15px;">2.44 GHz　·　35 − j20Ω → 50Ω</div>
</div>"""


def render_cover(html: str, name: str, width: int, height: int):
    html_path = ASSETS / (name.replace(".png", ".html"))
    html_path.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
        page.set_content(html, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(200)
        tmp = ASSETS / ("_" + name)
        page.locator(".cover").screenshot(path=str(tmp))
        browser.close()
    im = Image.open(tmp).convert("RGB").resize((width, height), Image.LANCZOS)
    im.save(ASSETS / name, quality=95)
    tmp.unlink(missing_ok=True)
    print("wrote", name, im.size)


def page(body: str) -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>{BASE}</style></head><body>{body}</body></html>"""


if __name__ == "__main__":
    render_cover(page(cover_wide()), "cover-235.png", 2350, 1000)
    render_cover(page(cover_square()), "cover-1x1.png", 1080, 1080)