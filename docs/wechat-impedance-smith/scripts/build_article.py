"""Build WeChat-compatible HTML from article.md (no external Markdown library)."""
from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "article.md"

INK = "#142430"
BODY = "#333333"
MUTED = "#6F756F"
COPPER = "#B3472E"
COPPER_LIGHT = "#E7B7A8"
CREAM = "#F7F2E7"
RULE = "#E5D9C6"


def inline(text: str) -> str:
    text = html.escape(text)
    # links first (so ** inside link text still works)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        rf'<a href="\2" style="color:{COPPER};text-decoration:none;border-bottom:1px solid {COPPER_LIGHT};">\1</a>',
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*", rf'<strong style="color:#101820;font-weight:800;">\1</strong>', text)
    text = re.sub(
        r"`(.+?)`",
        rf'<code style="background:#F1EAE0;border-radius:4px;padding:2px 5px;font-family:Consolas,Menlo,monospace;font-size:90%;color:{COPPER};">\1</code>',
        text,
    )
    return text


def p(text: str, lead: bool = False) -> str:
    size = "17.5px" if lead else "16.5px"
    color = "#3A4650" if lead else BODY
    return (
        f'<p style="margin:0 0 20px;font-size:{size};line-height:1.95;'
        f'letter-spacing:.01em;color:{color};">{inline(text)}</p>'
    )


def h1(text: str) -> str:
    return (
        f'<h1 style="margin:8px 0 24px;font-size:32px;line-height:1.35;'
        f'font-weight:900;color:{INK};letter-spacing:-.01em;">{inline(text)}</h1>'
    )


def h2(text: str) -> str:
    m = re.match(r"(\d{2})\s+(.+)", text)
    num, title = (m.group(1), m.group(2)) if m else ("", text)
    num_html = (
        f'<span style="display:block;margin-bottom:4px;color:{COPPER};font-size:13px;'
        f'font-weight:800;letter-spacing:.14em;">{num}</span>'
        if num
        else ""
    )
    return (
        f'<h2 style="margin:44px 0 18px;padding-left:14px;border-left:5px solid {COPPER};'
        f'font-size:23px;line-height:1.45;font-weight:900;color:{INK};">{num_html}{inline(title)}</h2>'
    )


def figure(src: str, alt: str, caption: str = "") -> str:
    cap = (
        f'<figcaption style="margin-top:9px;text-align:center;font-size:12.5px;'
        f'line-height:1.6;color:#8A8175;">{inline(caption)}</figcaption>'
        if caption
        else ""
    )
    return (
        f'<figure style="margin:24px 0 28px;">'
        f'<img src="{html.escape(src)}" alt="{html.escape(alt)}" '
        f'style="display:block;width:100%;height:auto;border-radius:12px;'
        f'box-shadow:0 8px 24px rgba(0,0,0,.08);" />{cap}</figure>'
    )


def quote(lines: list[str]) -> str:
    raw = [ln[2:] if ln.startswith("> ") else ln[1:] for ln in lines]
    if raw and raw[0].strip().startswith("**算一遍**"):
        body = []
        for ln in raw[1:]:
            if not ln.strip():
                continue
            body.append(inline(ln.strip()))
        body_html = "<br>".join(body)
        return (
            f'<section style="margin:24px 0 28px;padding:18px 18px 16px;background:{CREAM};'
            f'border:1px solid {RULE};border-radius:12px;">'
            f'<p style="margin:0 0 8px;font-size:12px;font-weight:800;letter-spacing:.1em;'
            f'color:{COPPER};">算一遍</p>'
            f'<p style="margin:0;font-size:14.5px;line-height:1.9;color:#5A5145;'
            f'font-family:Consolas,Menlo,monospace;">{body_html}</p></section>'
        )
    text = "<br>".join(inline(ln.strip()) for ln in raw if ln.strip())
    return (
        f'<blockquote style="margin:24px 0;padding:16px 18px;background:{CREAM};'
        f'border-left:4px solid {COPPER};border-radius:6px;font-size:15.5px;'
        f'line-height:1.85;color:#5A4A3A;">{text}</blockquote>'
    )


def ul(items: list[str]) -> str:
    lis = "".join(
        f'<li style="margin:8px 0;font-size:16px;line-height:1.9;color:{BODY};">{inline(x)}</li>'
        for x in items
    )
    return f'<ul style="margin:0 0 22px;padding-left:22px;">{lis}</ul>'


def pre(lines: list[str]) -> str:
    code = html.escape("\n".join(lines))
    return (
        f'<pre style="margin:20px 0 26px;padding:14px 16px;background:#132836;'
        f'color:#E7F1F7;border-radius:8px;overflow-x:auto;font-size:14px;'
        f'line-height:1.7;font-family:Consolas,Menlo,monospace;"><code>{code}</code></pre>'
    )


def parse(md: str):
    lines = md.splitlines()
    if lines and lines[0].strip() == "---":
        end = lines[1:].index("---") + 1
        front = lines[1:end]
        lines = lines[end + 1:]
    else:
        front = []
    meta = {}
    for ln in front:
        if ":" in ln:
            k, v = ln.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')

    out = []
    first_p = True
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("# "):
            out.append(h1(s[2:].strip()))
            i += 1
        elif s.startswith("## "):
            out.append(h2(s[3:].strip()))
            i += 1
        elif s.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", s)
            alt, src = (m.group(1), m.group(2)) if m else ("", "")
            caption = ""
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                nxt = lines[j].strip()
                if nxt.startswith("*") and nxt.endswith("*") and not nxt.startswith("**"):
                    caption = nxt.strip("*").strip()
                    i = j
            out.append(figure(src, alt, caption))
            i += 1
        elif s.startswith(">"):
            qlines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                qlines.append(lines[i].strip())
                i += 1
            out.append(quote(qlines))
        elif s.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:])
                i += 1
            out.append(ul(items))
        elif s.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(pre(code))
        elif s == "---":
            out.append(
                f'<p style="margin:34px 0;text-align:center;color:#C9BFAE;font-size:14px;'
                f'letter-spacing:.5em;">· · ·</p>'
            )
            i += 1
        else:
            para = [s]
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if (not nxt or nxt.startswith("#") or nxt.startswith("![")
                        or nxt.startswith(">") or nxt.startswith("- ")
                        or nxt.startswith("```") or nxt == "---"):
                    break
                para.append(nxt)
                i += 1
            joined = " ".join(para)
            lead = first_p
            first_p = False
            out.append(p(joined, lead=lead))
    return meta, "".join(out)


def page(body: str, *, notice: bool = False, max_width: int = 720) -> str:
    notice_html = (
        f'<p style="margin:0;padding:10px 18px;background:#E4F0F4;color:#426074;'
        f'text-align:center;font-size:13px;">本地排版预览，公众号编辑器效果需另行核对</p>'
        if notice
        else ""
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(body_title)}</title>
</head>
<body style="margin:0;padding:0;background:{'#E9EDF0' if notice else '#FFFFFF'};">
{notice_html}
<main style="max-width:{max_width}px;margin:{'24px auto' if notice else '0 auto'};
padding:{'22px 20px 46px' if notice else '28px 22px 56px'};
background:#FFFFFF;{'box-shadow:0 12px 40px rgba(0,0,0,.08);border-radius:10px;' if notice else ''}
font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;">
{body}
</main>
</body></html>"""


if __name__ == "__main__":
    md = MD.read_text(encoding="utf-8")
    meta, body = parse(md)
    body_title = meta.get("title", "50Ω 不是电阻")
    kicker = (
        f'<p style="margin:0 0 8px;color:{COPPER};font-size:12.5px;font-weight:800;'
        f'letter-spacing:.16em;">FunIO · 射频笔记</p>'
    )
    article = (
        f'<section style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\','
        f'\'Microsoft YaHei\',sans-serif;color:{BODY};">{kicker}{body}'
        f'<p style="margin:30px 0 0;font-size:12px;letter-spacing:.08em;color:#B0A695;">'
        f'FunIO · 射频笔记　|　把点拉回圆心</p></section>'
    )
    (ROOT / "article_body.html").write_text(article, encoding="utf-8")
    (ROOT / "article.html").write_text(page(article), encoding="utf-8")
    (ROOT / "preview.html").write_text(page(article, notice=True, max_width=720), encoding="utf-8")
    print("wrote article_body.html, article.html, preview.html")
    print("title:", body_title)
    print("meta:", meta)