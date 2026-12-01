"""Render the two non-Smith-chart diagrams: RF chain and pi network / VNA."""
from __future__ import annotations

from render_html_figures import BASE_CSS, COPPER, CREAM, GRID, INK, MUTED, PAPER, TEAL, render


def html_doc(body: str, extra_css: str) -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>{BASE_CSS}{extra_css}</style></head><body>{body}</body></html>"""


CHAIN_CSS = f"""
.figure.wide {{ height: 860px; display: block; padding: 40px 52px; }}
.wide-head {{ display:flex; align-items:flex-end; justify-content:space-between; height:100px; }}
.wide-head h1 {{ margin:6px 0 0; font-size:38px; font-weight:900; }}
.wide-head .hint {{ font-size:14px; color:{MUTED}; padding-bottom:8px; }}
.chain-card {{ height:620px; margin-top:18px; background:{CREAM}; border:1.5px solid {GRID}; border-radius:26px;
              padding:34px 38px; display:flex; flex-direction:column; justify-content:space-between; }}
.chain-svg {{ width:100%; height:420px; display:block; }}
.chain-notes {{ display:grid; grid-template-columns:1fr 1fr; gap:26px; margin-top:14px; }}
.chain-note {{ border-top:1px solid {GRID}; padding-top:14px; }}
.chain-note b {{ display:block; font-size:16px; margin-bottom:5px; }}
.chain-note span {{ font-size:13.5px; line-height:1.7; color:{MUTED}; }}
"""


def chain_svg() -> str:
    return f"""
<svg viewBox="0 0 1400 380" class="chain-svg">
  <defs>
    <marker id="arrow2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="{COPPER}"/>
    </marker>
    <marker id="arrow3" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="{TEAL}"/>
    </marker>
  </defs>
  <g font-family="Noto Sans SC, Microsoft YaHei, sans-serif">
    <rect x="30" y="110" width="220" height="130" rx="18" fill="{PAPER}" stroke="{GRID}" stroke-width="2"/>
    <text x="140" y="160" text-anchor="middle" font-size="23" font-weight="900" fill="{INK}">PA / 源</text>
    <text x="140" y="192" text-anchor="middle" font-size="16" fill="{MUTED}">50Ω</text>

    <rect x="340" y="110" width="270" height="130" rx="18" fill="{PAPER}" stroke="{GRID}" stroke-width="2"/>
    <text x="475" y="160" text-anchor="middle" font-size="23" font-weight="900" fill="{INK}">50Ω 传输线</text>
    <text x="475" y="192" text-anchor="middle" font-size="16" fill="{MUTED}">同轴 / 微带</text>

    <rect x="700" y="100" width="250" height="150" rx="18" fill="#FBEDE6" stroke="{COPPER}" stroke-width="2.5"/>
    <text x="825" y="150" text-anchor="middle" font-size="23" font-weight="900" fill="{COPPER}">匹配网络</text>
    <text x="825" y="182" text-anchor="middle" font-size="16" fill="{COPPER}">L / C</text>
    <text x="825" y="212" text-anchor="middle" font-size="14" fill="{MUTED}">两个元件或 π 型</text>

    <rect x="1040" y="110" width="300" height="130" rx="18" fill="{PAPER}" stroke="{GRID}" stroke-width="2"/>
    <text x="1190" y="160" text-anchor="middle" font-size="23" font-weight="900" fill="{INK}">天线</text>
    <text x="1190" y="192" text-anchor="middle" font-size="17" fill="{COPPER}">ZL = 35 − j20Ω</text>

    <line x1="250" y1="150" x2="330" y2="150" stroke="{COPPER}" stroke-width="3" marker-end="url(#arrow2)"/>
    <line x1="610" y1="150" x2="690" y2="150" stroke="{COPPER}" stroke-width="3" marker-end="url(#arrow2)"/>
    <line x1="950" y1="150" x2="1030" y2="150" stroke="{COPPER}" stroke-width="3" marker-end="url(#arrow2)"/>
    <text x="290" y="130" text-anchor="middle" font-size="15" fill="{COPPER}" font-weight="700">入射波</text>
    <text x="650" y="130" text-anchor="middle" font-size="15" fill="{COPPER}" font-weight="700">入射波</text>
    <text x="990" y="130" text-anchor="middle" font-size="15" fill="{COPPER}" font-weight="700">入射波</text>

    <path d="M1030 268 L700 268" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="7 6" marker-end="url(#arrow3)" fill="none"/>
    <path d="M950 268 L610 268" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="7 6" marker-end="url(#arrow3)" fill="none"/>
    <path d="M610 268 L340 268" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="7 6" marker-end="url(#arrow3)" fill="none"/>
    <text x="450" y="296" text-anchor="middle" font-size="15" fill="{TEAL}" font-weight="700">反射波 ←</text>

    <line x1="700" y1="62" x2="700" y2="300" stroke="{INK}" stroke-width="2" stroke-dasharray="8 7"/>
    <circle cx="700" cy="300" r="5" fill="{INK}"/>
    <text x="714" y="76" font-size="16" font-weight="900" fill="{INK}">参考面</text>
    <text x="714" y="304" font-size="14" fill="{MUTED}">Zin 从这里看进去</text>
    <text x="640" y="82" text-anchor="end" font-size="14" fill="{TEAL}" font-weight="700">目标：Zin = 50Ω</text>

  </g>
</svg>
"""


def fig_chain():
    body = f"""
<div class="figure wide">
  <div class="wide-head">
    <div><div class="kicker">RF CHAIN / 00</div><h1>匹配发生在哪个面上？</h1></div>
    <div class="hint">同一根天线，参考面换一个位置，读数就会变。</div>
  </div>
  <div class="chain-card">
    {chain_svg()}
    <div class="chain-notes">
      <div class="chain-note"><b>参考面之前：50Ω 的世界</b><span>仪器、电缆、PCB 走线都按 50Ω 设计；这里的“匹配”是让反射尽量小。</span></div>
      <div class="chain-note"><b>参考面之后：天线的世界</b><span>天线阻抗随频率、外壳、手和地平面变化；匹配网络负责把它变换回 50Ω。</span></div>
    </div>
  </div>
</div>"""
    render(html_doc(body, CHAIN_CSS), "fig-01-rf-chain.png", 1600, 860)


PI_CSS = f"""
.figure.two {{ height: 1000px; display: block; padding: 40px 52px; }}
.two-head {{ height:100px; }}
.two-head h1 {{ margin:6px 0 0; font-size:38px; font-weight:900; }}
.two-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:34px; height:790px; margin-top:16px; }}
.two-card {{ background:{CREAM}; border:1.5px solid {GRID}; border-radius:26px; padding:32px 34px; display:flex; flex-direction:column; }}
.two-card h2 {{ margin:0 0 6px; font-size:26px; font-weight:900; color:{COPPER}; }}
.two-card .sub {{ margin:0 0 18px; font-size:14.5px; color:{MUTED}; }}
.two-card svg {{ width:100%; height:320px; display:block; }}
.two-card .note {{ margin-top:auto; border-top:1px solid {GRID}; padding-top:16px; font-size:14px; line-height:1.8; color:{MUTED}; }}
.mini {{ margin-top:12px; background:{PAPER}; border:1px solid {GRID}; border-radius:14px; padding:12px 18px 10px; }}
.mini span {{ display:block; font-size:12px; font-weight:800; letter-spacing:.08em; color:{TEAL}; margin-bottom:4px; }}
.mini ol {{ margin:0; padding-left:18px; }}
.mini li {{ font-size:13.5px; line-height:1.75; color:{MUTED}; }}
.two-card .note b {{ color:{INK}; }}
"""


def pi_svg() -> str:
    return f"""
<svg viewBox="0 0 620 320">
  <g font-family="Noto Sans SC, Microsoft YaHei, sans-serif">
    <text x="30" y="46" font-size="16" fill="{MUTED}">50Ω</text>
    <line x1="30" y1="110" x2="120" y2="110" stroke="{INK}" stroke-width="3"/>
    <text x="75" y="96" text-anchor="middle" font-size="14" fill="{MUTED}">源</text>

    <line x1="120" y1="110" x2="120" y2="150" stroke="{INK}" stroke-width="3"/>
    <line x1="98" y1="150" x2="142" y2="150" stroke="{COPPER}" stroke-width="4"/>
    <line x1="98" y1="166" x2="142" y2="166" stroke="{COPPER}" stroke-width="4"/>
    <line x1="120" y1="166" x2="120" y2="196" stroke="{INK}" stroke-width="3"/>
    <line x1="106" y1="196" x2="134" y2="196" stroke="{INK}" stroke-width="3"/>
    <line x1="112" y1="204" x2="128" y2="204" stroke="{INK}" stroke-width="3"/>
    <line x1="117" y1="212" x2="123" y2="212" stroke="{INK}" stroke-width="3"/>
    <text x="158" y="160" font-size="18" font-weight="900" fill="{COPPER}">C1</text>

    <line x1="120" y1="110" x2="210" y2="110" stroke="{INK}" stroke-width="3"/>
    <path d="M210 110 q14 -26 28 0 q14 -26 28 0 q14 -26 28 0 q14 -26 28 0" fill="none" stroke="{COPPER}" stroke-width="4"/>
    <line x1="322" y1="110" x2="390" y2="110" stroke="{INK}" stroke-width="3"/>
    <text x="270" y="70" text-anchor="middle" font-size="18" font-weight="900" fill="{COPPER}">L</text>

    <line x1="390" y1="110" x2="390" y2="150" stroke="{INK}" stroke-width="3"/>
    <line x1="368" y1="150" x2="412" y2="150" stroke="{COPPER}" stroke-width="4"/>
    <line x1="368" y1="166" x2="412" y2="166" stroke="{COPPER}" stroke-width="4"/>
    <line x1="390" y1="166" x2="390" y2="196" stroke="{INK}" stroke-width="3"/>
    <line x1="376" y1="196" x2="404" y2="196" stroke="{INK}" stroke-width="3"/>
    <line x1="382" y1="204" x2="398" y2="204" stroke="{INK}" stroke-width="3"/>
    <line x1="387" y1="212" x2="393" y2="212" stroke="{INK}" stroke-width="3"/>
    <text x="424" y="160" font-size="18" font-weight="900" fill="{COPPER}">C2</text>

    <line x1="390" y1="110" x2="500" y2="110" stroke="{INK}" stroke-width="3"/>
    <line x1="500" y1="110" x2="500" y2="60" stroke="{INK}" stroke-width="3"/>
    <line x1="470" y1="60" x2="530" y2="60" stroke="{INK}" stroke-width="3"/>
    <line x1="500" y1="60" x2="500" y2="30" stroke="{INK}" stroke-width="3"/>
    <text x="516" y="96" font-size="15" fill="{MUTED}">天线</text>
    <text x="310" y="270" text-anchor="middle" font-size="14" fill="{MUTED}">匹配焊盘：三个位置，先焊 0Ω / 空贴</text>
  </g>
</svg>
"""


def vna_svg() -> str:
    return f"""
<svg viewBox="0 0 620 320">
  <g font-family="Noto Sans SC, Microsoft YaHei, sans-serif">
    <rect x="30" y="90" width="150" height="120" rx="16" fill="{PAPER}" stroke="{GRID}" stroke-width="2"/>
    <text x="105" y="140" text-anchor="middle" font-size="22" font-weight="900" fill="{INK}">VNA</text>
    <text x="105" y="168" text-anchor="middle" font-size="14" fill="{MUTED}">PORT 1</text>

    <line x1="180" y1="150" x2="300" y2="150" stroke="{INK}" stroke-width="4"/>
    <text x="240" y="136" text-anchor="middle" font-size="14" fill="{MUTED}">测试电缆</text>

    <line x1="300" y1="70" x2="300" y2="240" stroke="{COPPER}" stroke-width="2.5" stroke-dasharray="8 7"/>
    <circle cx="300" cy="150" r="5" fill="{COPPER}"/>
    <text x="312" y="82" font-size="16" font-weight="900" fill="{COPPER}">校准面</text>
    <text x="312" y="104" font-size="13" fill="{MUTED}">天线焊盘 / 参考面</text>

    <line x1="300" y1="150" x2="360" y2="150" stroke="{INK}" stroke-width="3"/>
    <rect x="360" y="120" width="100" height="60" rx="10" fill="#FBEDE6" stroke="{COPPER}" stroke-width="2"/>
    <text x="410" y="148" text-anchor="middle" font-size="16" font-weight="900" fill="{COPPER}">匹配网络</text>
    <text x="410" y="168" text-anchor="middle" font-size="12" fill="{MUTED}">C1 / L / C2</text>
    <line x1="460" y1="150" x2="520" y2="150" stroke="{INK}" stroke-width="3"/>
    <text x="540" y="155" font-size="15" fill="{MUTED}">天线</text>

    <text x="30" y="262" font-size="13" fill="{MUTED}">校准件：OPEN / SHORT / LOAD，依次接在校准面</text>
    <rect x="30" y="276" width="62" height="24" rx="7" fill="{PAPER}" stroke="{GRID}"/>
    <text x="61" y="293" text-anchor="middle" font-size="12" fill="{MUTED}">OPEN</text>
    <rect x="102" y="276" width="62" height="24" rx="7" fill="{PAPER}" stroke="{GRID}"/>
    <text x="133" y="293" text-anchor="middle" font-size="12" fill="{MUTED}">SHORT</text>
    <rect x="174" y="276" width="62" height="24" rx="7" fill="{PAPER}" stroke="{GRID}"/>
    <text x="205" y="293" text-anchor="middle" font-size="12" fill="{MUTED}">LOAD</text>
  </g>
</svg>
"""


def fig_pi_vna():
    body = f"""
<div class="figure two">
  <div class="two-head">
    <div class="kicker">ON THE BOARD / 04</div>
    <h1>板上那三个位置，和一条校准面</h1>
  </div>
  <div class="two-grid">
    <div class="two-card">
      <h2>π 型网络：多一个自由度</h2>
      <div class="sub">常见于模块天线旁：并联 C1、串联 L、并联 C2</div>
      {pi_svg()}
      <div class="mini"><span>调试顺序</span><ol><li>先只焊 0Ω，扫一遍 S11</li><li>先并 C，再串 L，最后补 C2</li><li>装壳、贴手、换批次再复测</li></ol></div>
      <div class="note"><b>多一个元件，多一个可调量。</b>两元件 L 网络只能在一个频点把点拉到圆心；π 型网络可以在带宽、匹配深度和布局寄生之间做取舍。代价是损耗、成本和调试变量都多一份。</div>
    </div>
    <div class="two-card">
      <h2>VNA：先把参考面校准对</h2>
      <div class="sub">校准面落在哪里，读数就从哪里算起</div>
      {vna_svg()}
      <div class="mini"><span>读图顺序</span><ol><li>校准件接在电缆末端</li><li>端口延伸推到天线焊盘</li><li>看频段内轨迹，不只看一个点</li></ol></div>
      <div class="note"><b>校准件要接在电缆末端，而不是仪器端口。</b>否则电缆的相位和损耗会被算进天线阻抗里。校准后再做端口延伸，把参考面推到天线焊盘；这是读圆图之前最容易被跳过的一步。</div>
    </div>
  </div>
</div>"""
    render(html_doc(body, PI_CSS), "fig-05-pi-vna.png", 1600, 1000)


if __name__ == "__main__":
    fig_chain()
    fig_pi_vna()