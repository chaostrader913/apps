# -*- coding: utf-8 -*-
"""Step 4: 生成 HTML 报告（图片 base64 内嵌，单文件自包含、可直接发给手机）
包含：市场统计、信号汇总表（含相对强弱 RS 排名/斜率）、相对强弱 Top 榜单、信号股票图表
"""
import base64
import os
from datetime import datetime
from config import REPORT_TITLE, OUTPUT_DIR


def _img_b64(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def _rs_map_table(rs_rank) -> dict:
    """rs_rank DataFrame -> {code: (rank, slope)}，供信号表引用"""
    if rs_rank is None or rs_rank.empty:
        return {}
    return {row["code"]: (row["rank"], row["rs_slope"])
            for _, row in rs_rank.iterrows()}


def build_html(data: dict, hits: dict, chart_paths: dict,
               rs_rank=None) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    n_stock = len(data)
    n_hit = len(hits)
    n_signal = sum(len(v) for v in hits.values())

    rs_map = _rs_map_table(rs_rank)
    has_rs = bool(rs_map)

    # 信号汇总表（含 RS 排名 / RS 斜率）
    rows = ""
    for sym, signals in hits.items():
        df = data[sym]
        last_close = df["Close"].iloc[-1]
        chg = (last_close / df["Close"].iloc[-2] - 1) * 100
        up = "up" if chg >= 0 else "down"
        rank_td, slope_td = "<td>-</td>", "<td>-</td>"
        if sym in rs_map:
            rk, sl = rs_map[sym]
            rank_td = f"<td class='num'>{int(rk)}</td>"
            slope_c = "up" if sl >= 0 else "down"
            slope_td = f"<td class='num {slope_c}'>{sl:+.3f}%</td>"
        rows += (
            f"<tr><td>{sym}</td><td>{'、'.join(signals)}</td>"
            f"<td class='num'>{last_close:.2f}</td>"
            f"<td class='num {up}'>{chg:+.2f}%</td>{rank_td}{slope_td}</tr>"
        )

    # 相对强弱 Top 榜单
    rs_top_html = ""
    if has_rs:
        top = rs_rank.head(10)
        top_rows = ""
        for _, r in top.iterrows():
            c = "up" if r["rs_slope"] >= 0 else "down"
            top_rows += (
                f"<tr><td class='num'>{int(r['rank'])}</td>"
                f"<td>{r['code']}</td>"
                f"<td class='num {c}'>{r['rs_slope']:+.3f}%</td></tr>"
            )
        rs_top_html = f"""
    <div class="card">
      <h2>相对强弱 Top 10（个股 vs 恒指，60日RS斜率）</h2>
      <table>
        <tr><th>排名</th><th>代码</th><th>RS斜率(%/日)</th></tr>
        {top_rows}
      </table>
    </div>"""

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
      <h2>信号汇总（RS = 相对强弱排名 / 60日斜率）</h2>
      <table>
        <tr><th>代码</th><th>命中信号</th><th>收盘价</th><th>涨跌幅</th>
            <th>RS排名</th><th>RS斜率</th></tr>
        {rows}
      </table>
    </div>
    {rs_top_html}
    <h2>信号股票走势（橙色线=相对强弱RS）</h2>
    {charts}
  </div>
</body>
</html>"""


def save_html(data: dict, hits: dict, chart_paths: dict,
              rs_rank=None) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    html = build_html(data, hits, chart_paths, rs_rank=rs_rank)
    path = os.path.join(OUTPUT_DIR, f"report_{datetime.now():%Y%m%d_%H%M}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
