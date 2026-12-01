"""Mobile-first versions of the two densest figures (RF chain and VSWR)."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
from PIL import Image
from playwright.sync_api import sync_playwright

from rf_model import ZL, lowpass_l_match, series_rc_load, zin_l_match, s11_of_zin
from render_diagrams import pi_svg, vna_svg

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

PAPER = "#F7F3EA"
INK = "#18222C"
MUTED = "#6F756F"
GRID = "#D6CDBD"
GRID_SOFT = "#E4DCCC"
TEAL = "#167C86"
TEAL_LIGHT = "#8DC3C3"
COPPER = "#D2603A"
CREAM = "#FBF8F1"


def fp(size, weight="normal"):
    return FontProperties(family="Noto Sans SC", size=size, weight=weight)


# ---------- mobile RF chain ----------
CHAIN_HTML = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>
  * {{ box-sizing:border-box; }}
  html,body {{ margin:0; padding:0; background:{PAPER}; }}
  body {{ font-family:"Noto Sans SC","Microsoft YaHei",sans-serif; color:{INK}; }}
  .fig {{ width:900px; height:900px; padding:44px 40px; background:{PAPER}; }}
  .kicker {{ color:{COPPER}; font-size:16px; font-weight:900; letter-spacing:.16em; }}
  h1 {{ margin:8px 0 10px; font-size:40px; line-height:1.2; font-weight:900; }}
  .sub {{ color:{MUTED}; font-size:18px; line-height:1.6; margin-bottom:20px; }}
  .stack {{ background:{CREAM}; border:1.5px solid {GRID}; border-radius:24px; padding:26px 30px; height:620px; position:relative; }}
  .block {{ height:104px; border-radius:16px; border:2px solid {GRID}; background:{PAPER};
            display:flex; flex-direction:column; align-items:center; justify-content:center; }}
  .block .t {{ font-size:27px; font-weight:900; }}
  .block .s {{ font-size:17px; color:{MUTED}; margin-top:4px; }}
  .block.match {{ border:2.5px solid {COPPER}; background:#FBEDE6; }}
  .block.match .t {{ color:{COPPER}; }}
  .block.match .s {{ color:{COPPER}; }}
  .arrow {{ height:42px; display:flex; align-items:center; justify-content:center; color:{COPPER}; font-size:16px; font-weight:800; gap:10px; }}
  .arrow .line {{ width:2px; height:22px; background:{COPPER}; position:relative; }}
  .arrow .line:after {{ content:""; position:absolute; left:-4px; bottom:-1px; border-left:5px solid transparent; border-right:5px solid transparent; border-top:7px solid {COPPER}; }}
  .plane {{ position:absolute; left:30px; right:30px; top:318px; border-top:2px dashed {INK}; }}
  .plane .lab {{ position:absolute; right:0; top:-32px; background:{PAPER}; padding:2px 8px; font-size:15px; font-weight:900; }}
  .plane .zin {{ position:absolute; right:0; top:8px; color:{TEAL}; font-size:15px; font-weight:800; background:{PAPER}; padding:2px 8px; }}
  .refl {{ position:absolute; left:44px; top:170px; bottom:220px; border-left:2px dashed {TEAL}; }}
  .refl .lab {{ position:absolute; left:10px; top:-28px; color:{TEAL}; font-size:15px; font-weight:800; white-space:nowrap; }}
  .foot {{ color:{MUTED}; font-size:15px; line-height:1.7; margin-top:16px; }}
</style></head><body>
<div class="fig">
  <div class="kicker">RF CHAIN / 00</div>
  <h1>匹配发生在哪个面上？</h1>
  <div class="sub">同一根天线，参考面换一个位置，读数就会变。</div>
  <div class="stack">
    <div class="block"><div class="t">PA / 源</div><div class="s">50Ω</div></div>
    <div class="arrow"><span>入射波</span><span class="line"></span></div>
    <div class="block"><div class="t">50Ω 传输线</div><div class="s">同轴 / 微带</div></div>
    <div class="arrow"><span>入射波</span><span class="line"></span></div>
    <div class="block match"><div class="t">匹配网络</div><div class="s">L / C</div></div>
    <div class="arrow"><span>入射波</span><span class="line"></span></div>
    <div class="block"><div class="t">天线</div><div class="s" style="color:{COPPER};font-weight:800;">ZL = 35 − j20Ω</div></div>
    <div class="plane"><span class="lab">参考面</span><span class="zin">目标 Zin = 50Ω</span></div>
    <div class="refl"><span class="lab">反射波 ↑</span></div>
  </div>
  <div class="foot">参考面之前是 50Ω 的世界；参考面之后是天线的世界。匹配网络做的，是在参考面上把两者接起来。</div>
</div>
</body></html>"""


def render_chain():
    html_path = ASSETS / "fig-01-rf-chain-mobile.html"
    html_path.write_text(CHAIN_HTML, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 900}, device_scale_factor=2)
        pg.set_content(CHAIN_HTML, wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(150)
        tmp = ASSETS / "_fig-01-mobile.png"
        pg.locator(".fig").screenshot(path=str(tmp))
        b.close()
    im = Image.open(tmp).convert("RGB").resize((900, 900), Image.LANCZOS)
    im.save(ASSETS / "fig-01-rf-chain-mobile.png", quality=95)
    tmp.unlink(missing_ok=True)
    print("wrote fig-01-rf-chain-mobile.png")


# ---------- mobile VSWR ----------
def render_vswr():
    m = lowpass_l_match(ZL)
    fs = np.linspace(2.30e9, 2.60e9, 601)
    zl = series_rc_load(fs)
    s_un = s11_of_zin(zl)
    s_m = s11_of_zin(zin_l_match(fs, m["L_h"], m["C_f"]))
    v_un = (1 + np.abs(s_un)) / (1 - np.abs(s_un))
    v_m = (1 + np.abs(s_m)) / (1 - np.abs(s_m))

    fig = plt.figure(figsize=(9, 11), dpi=100, facecolor=PAPER)
    fig.text(0.07, 0.945, "同一个天线，匹配前 vs 匹配后", color=INK, fontproperties=fp(27, "bold"))
    fig.text(0.07, 0.905, "等效 R-C 负载模型 · 非实测", color=MUTED, fontproperties=fp(14))
    ax = fig.add_axes([0.12, 0.34, 0.82, 0.50])
    ax.set_facecolor(PAPER)
    ax.axvspan(2.400, 2.4835, color=TEAL_LIGHT, alpha=0.18, lw=0)
    ax.axhline(2.0, color=COPPER, lw=1.2, ls=(0, (5, 4)))
    ax.axhline(1.5, color="#A8A092", lw=1.0, ls=(0, (2, 3)))
    ax.plot(fs / 1e9, v_un, color=COPPER, lw=3.0, ls=(0, (6, 3)), label="未匹配")
    ax.plot(fs / 1e9, v_m, color=TEAL, lw=3.4, label="匹配后")
    ax.set_xlim(2.30, 2.60)
    ax.set_ylim(0.98, 2.02)
    ax.set_xlabel("频率 / GHz", color=MUTED, fontproperties=fp(14), labelpad=8)
    ax.set_ylabel("驻波比 VSWR", color=MUTED, fontproperties=fp(14), labelpad=8)
    ax.set_xticks([2.30, 2.35, 2.40, 2.44, 2.48, 2.52, 2.56, 2.60])
    ax.set_yticks([1.0, 1.2, 1.4, 1.6, 1.8, 2.0])
    ax.tick_params(colors=MUTED, labelsize=13, length=4, width=0.8)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.grid(axis="y", color=GRID_SOFT, lw=0.9)
    ax.grid(axis="x", color=GRID_SOFT, lw=0.6, alpha=0.6)
    ax.text(2.4415, 1.90, "Wi-Fi 2.4G\n2400–2483.5 MHz", color=TEAL,
            fontproperties=fp(11.5, "bold"), ha="center", va="center", linespacing=1.4,
            bbox=dict(boxstyle="round,pad=0.25", fc=PAPER, ec="none", alpha=0.9))
    ax.legend(loc="upper right", frameon=False, prop=fp(13), handlelength=2.6)
    ax.annotate("VSWR 2.0 及格线", xy=(2.31, 2.0), xytext=(2.302, 1.93),
                color=COPPER, fontproperties=fp(11.5), va="center",
                arrowprops=dict(arrowstyle="-", color=COPPER, lw=0.8))
    v_un_244 = float(np.interp(2.44e9, fs, v_un))
    v_m_244 = float(np.interp(2.44e9, fs, v_m))
    ax.scatter([2.44, 2.44], [v_un_244, v_m_244], s=70, color=[COPPER, TEAL],
               zorder=8, edgecolor=PAPER, linewidth=1.5)
    ax.plot([2.44, 2.44], [v_m_244 + 0.03, v_un_244 - 0.03], color="#8E8678",
            lw=1.0, ls=(0, (2, 3)))
    ax.text(2.424, v_un_244 + 0.04, f"{v_un_244:.2f}", color=COPPER,
            fontproperties=fp(13, "bold"), ha="right", va="bottom")
    ax.text(2.448, v_m_244 + 0.02, "1.00", color=TEAL,
            fontproperties=fp(13, "bold"), ha="left", va="bottom")

    # bottom readouts
    fig.text(0.07, 0.245, "未匹配", color=COPPER, fontproperties=fp(12, "bold"))
    fig.text(0.07, 0.190, "VSWR 1.80", color=INK, fontproperties=fp(24, "bold"))
    fig.text(0.07, 0.150, "反射 8.2%", color=MUTED, fontproperties=fp(12))

    fig.text(0.37, 0.245, "匹配后", color=TEAL, fontproperties=fp(12, "bold"))
    fig.text(0.37, 0.190, "VSWR ≤ 1.03", color=INK, fontproperties=fp(24, "bold"))
    fig.text(0.37, 0.150, "Wi-Fi 频段 · 2.44 GHz 处 1.00", color=MUTED, fontproperties=fp(12))

    fig.text(0.72, 0.245, "代价", color=MUTED, fontproperties=fp(12, "bold"))
    fig.text(0.72, 0.190, "2.8 nH + 0.85 pF", color=INK, fontproperties=fp(18, "bold"))
    fig.text(0.72, 0.150, "理想元件", color=MUTED, fontproperties=fp(12))

    fig.text(0.07, 0.055,
             "真实天线的电阻和电抗随频率变化更复杂，带宽通常比这条曲线窄。",
             color="#8B857A", fontproperties=fp(11))
    fig.savefig(ASSETS / "fig-06-vswr-mobile.png", dpi=100, facecolor=PAPER)
    plt.close(fig)
    print("wrote fig-06-vswr-mobile.png")


def render_pi_vna_mobile():
    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>
  * {{ box-sizing:border-box; }}
  html,body {{ margin:0; padding:0; background:{PAPER}; }}
  body {{ font-family:"Noto Sans SC","Microsoft YaHei",sans-serif; color:{INK}; }}
  .fig {{ width:900px; height:1240px; padding:42px 40px; background:{PAPER}; }}
  .kicker {{ color:{COPPER}; font-size:16px; font-weight:900; letter-spacing:.16em; }}
  h1 {{ margin:8px 0 18px; font-size:36px; line-height:1.2; font-weight:900; }}
  .card {{ background:{CREAM}; border:1.5px solid {GRID}; border-radius:22px; padding:20px 26px; height:505px; margin-bottom:18px; }}
  .card h2 {{ margin:0 0 4px; font-size:28px; color:{COPPER}; font-weight:900; }}
  .card .sub {{ font-size:17px; color:{MUTED}; margin-bottom:6px; }}
  .card svg {{ width:100%; height:330px; display:block; }}
  .card .note {{ font-size:17px; line-height:1.65; color:{MUTED}; border-top:1px solid {GRID}; padding-top:8px; }}
  .card .note b {{ color:{INK}; }}
</style></head><body>
<div class="fig">
  <div class="kicker">ON THE BOARD / 04</div>
  <h1>板上那三个位置，和一条校准面</h1>
  <div class="card">
    <h2>π 型网络：多一个自由度</h2>
    <div class="sub">并联 C1 · 串联 L · 并联 C2</div>
    {pi_svg()}
    <div class="note"><b>三个元件，两个可调量。</b>先焊 0Ω，再逐步补 C / L / C；多一个自由度，也多一份损耗和寄生。</div>
  </div>
  <div class="card">
    <h2>VNA：先把参考面校准对</h2>
    <div class="sub">校准面落在哪里，读数就从哪里算起</div>
    {vna_svg()}
    <div class="note"><b>校准件接在电缆末端。</b>校准后做端口延伸，把参考面推到天线焊盘；这是读圆图前最容易被跳过的一步。</div>
  </div>
</div>
</body></html>"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 1240}, device_scale_factor=2)
        pg.set_content(html, wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(150)
        tmp = ASSETS / "_fig-05-mobile.png"
        pg.locator(".fig").screenshot(path=str(tmp))
        b.close()
    im = Image.open(tmp).convert("RGB").resize((900, 1240), Image.LANCZOS)
    im.save(ASSETS / "fig-05-pi-vna-mobile.png", quality=95)
    tmp.unlink(missing_ok=True)
    print("wrote fig-05-pi-vna-mobile.png")


if __name__ == "__main__":
    render_chain()
    render_vswr()
    render_pi_vna_mobile()