# -*- coding: utf-8 -*-
"""Step 4: 生成 HTML 报告（图片 base64 内嵌，单文件自包含、可直接发给手机）"""
import base64
import os
from datetime import datetime
from config import REPORT_TITLE, OUTPUT_DIR


def _img_b64(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def build_html(data: dict, hits: dict, chart_paths: dict) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    n_stock = len(data)
    n_hit = len(hits)
    n_signal = sum(len(v) for v in hits.values())

    # 信号汇总表
    rows = ""
    for sym, signals in hits.items():
        df = data[sym]
        last_close = df["Close"].iloc[-1]
        chg = (last_close / df["Close"].iloc[-2] - 1) * 100
        up = "up" if chg >= 0 else "down"
        rows += (
            f"<tr><td>{sym}</td><td>{'、'.join(signals)}</td>"
            f"<td class='num'>{last_close:.2f}</td>"
            f"<td class='num {up}'>{chg:+.2f}%</td></tr>"
        )

    # 图表区
    charts = ""
    for sym, signals in hits.items():
        if sym not in chart_paths:
            continue
        img = _img_b64(chart_paths[sym])
        charts += (
            f"<section class='card'><h2>{sym}"
            f"<span class='tag'>{' '.join(signals)}</span></h2>"
            f"<img src='{img}' alt='{sym}' style='width:100%'/></section>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{REPORT_TITLE} {datetime.now():%Y-%m-%d}</title>
<style>
  body {{ font-family:-apple-system,'Segoe UI','Microsoft YaHei',sans-serif;
         margin:0; background:#f5f6fa; color:#2d3436; }}
  .header {{ background:#0a3d62; color:#fff; padding:24px 32px; }}
  .header h1 {{ margin:0; font-size:24px; }}
  .header p {{ margin:6px 0 0; opacity:.85; }}
  .wrap {{ max-width:960px; margin:20px auto; padding:0 16px; }}
  .card {{ background:#fff; border-radius:10px; padding:20px; margin-bottom:20px;
          box-shadow:0 1px 4px rgba(0,0,0,.08); }}
  table {{ width:100%; border-collapse:collapse; }}
  th,td {{ padding:10px 12px; text-align:left; border-bottom:1px solid #eee; }}
  th {{ background:#f0f4f8; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .up {{ color:#d63031; }} .down {{ color:#00b894; }}
  .tag {{ background:#0984e3; color:#fff; font-size:12px; padding:2px 8px;
         border-radius:10px; margin-left:8px; vertical-align:middle; }}
  .stat {{ display:flex; gap:16px; margin-bottom:20px; }}
  .stat div {{ flex:1; background:#fff; border-radius:10px; padding:16px;
              text-align:center; box-shadow:0 1px 4px rgba(0,0,0,.08); }}
  .stat b {{ font-size:28px; display:block; }}
</style>
</head>
<body>
  <div class="header">
    <h1>{REPORT_TITLE}</h1>
    <p>生成时间：{now} ｜ 扫描 {n_stock} 只 ｜ 信号命中 {n_hit} 只 ｜ 共 {n_signal} 个信号</p>
  </div>
  <div class="wrap">
    <div class="stat">
      <div><b>{n_stock}</b>扫描股票</div>
      <div><b>{n_hit}</b>信号命中</div>
      <div><b>{n_signal}</b>信号总数</div>
    </div>
    <div class="card">
      <h2>信号汇总</h2>
      <table>
        <tr><th>代码</th><th>命中信号</th><th>收盘价</th><th>涨跌幅</th></tr>
        {rows}
      </table>
    </div>
    <h2>信号股票走势</h2>
    {charts}
  </div>
</body>
</html>"""


def save_html(data: dict, hits: dict, chart_paths: dict) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    html = build_html(data, hits, chart_paths)
    path = os.path.join(OUTPUT_DIR, f"report_{datetime.now():%Y%m%d_%H%M}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
