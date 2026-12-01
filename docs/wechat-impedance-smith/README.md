# 50Ω 不是电阻：公众号多媒体素材包

一期面向 FunIO 公众号的阻抗匹配 / 史密斯圆图讲解。正文、封面、六张原创配图、一张匹配动图，以及一个可离线交互的史密斯圆图。

## 成品

| 内容 | 文件 | 规格 |
|---|---|---|
| 正文源稿 | `article.md` | Markdown，含 frontmatter |
| 微信兼容正文 | `article.html` | 内联样式，可直接预览 |
| 仅正文片段 | `article_body.html` | 复制到公众号编辑器更方便 |
| 本地手机预览 | `preview.html` | 420–720 px 宽预览 |
| 封面 2.35:1 | `assets/cover-235.png` | 2350×1000 |
| 封面 1:1 | `assets/cover-1x1.png` | 1080×1080 |
| 系统 / 参考面图 | `assets/fig-01-rf-chain-mobile.png` | 900×900，移动版 |
| 反射系数读数图 | `assets/fig-02-reflection.png` | 1600×1000 |
| 圆图基础图 | `assets/fig-03-smith-basics.png` | 1600×1000 |
| 匹配路径图 | `assets/fig-04-matching-path.png` | 1600×1000 |
| π 网络 / VNA 图 | `assets/fig-05-pi-vna-mobile.png` | 900×1240，移动版 |
| VSWR 扫频图 | `assets/fig-06-vswr-mobile.png` | 900×1100，移动版 |
| 匹配动图 | `assets/matching-loop.gif` | 720×720，12 fps，约 0.5 MB |
| 匹配动画 | `video/matching-loop.mp4` | 900×900，9 s，24 fps |
| 交互圆图 | `smith-chart.html` | 单文件离线，无 CDN |

桌面宽版备选：`assets/fig-01-rf-chain.png`、`assets/fig-05-pi-vna.png`、`assets/fig-06-vswr.png`。正文使用移动版；宽版适合桌面阅读或导出 PDF。

## 预览与发布

1. 双击 `preview.html` 看手机排版；双击 `smith-chart.html` 玩交互圆图，拖动圆点或点“播放匹配”。
2. 发布时打开 `article_body.html`，全选复制到公众号编辑器；按正文顺序上传 `assets/` 下的 7 张图/动图。
3. 封面用 `cover-235.png`；`cover-1x1.png` 用于资料页/朋友圈。
4. 标题、摘要和分享文案以 `article.md` 的 frontmatter 与正文为准。

## 复现

依赖：Python 3.13、matplotlib、Pillow、Playwright（Chromium）、ffmpeg。

```bash
cd scripts
python rf_model.py                 # 数值与断言
python make_charts.py              # 图 2/3/4/6 的 matplotlib 底稿（图 6 已由移动版替代）
python render_html_figures.py      # 图 2/3/4 的 HTML/SVG 成品
python render_diagrams.py          # 图 1 宽版、图 5
python render_mobile_figs.py       # 图 1 移动版、图 6 移动版
python render_cover.py             # 两张封面
python render_interactive.py       # smith-chart.html
python render_animation.py         # animation.html + 帧 + MP4/GIF
python build_article.py            # article.html / article_body.html / preview.html
```

所有数值来自 `scripts/rf_model.py`：35 − j20Ω、Γ、VSWR、回波损耗、失配损耗，以及 2.44 GHz 下串联 L = 2.8 nH、并联 C = 0.85 pF 的匹配解。图 6 的扫频使用等效 R-C 负载模型，不是实测。

## 说明

- 正文是外部稿，不写工具链或内部路径；构建与渲染脚本见 `scripts/`。
- 所有配图为原创示意图/计算图；没有把示意图当实拍，也没有编造 VNA 读数。
- 图 2/3/4 信息密度高，手机上建议点开查看；图 1、5、6 已提供移动版，正文优先保证可读。
- ESProbe 当前使用带板载 PCB 天线的 ESP32-C3-WROOM-02，网表中没有外置匹配网络；正文的“那三个位置”是通用模块/外置天线场景，不是对 ESProbe 板子的实测描述。
