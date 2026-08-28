# -*- coding: utf-8 -*-
"""Step 4: 生成 HTML 报告（图片 base64 内嵌，单文件自包含、可直接发给手机）
包含：市场统计、信号汇总表（RS排名/斜率/状态）、相对强弱 Top10 榜单、信号股票图表
"""
import base64
import os
from datetime import datetime
from config import REPORT_TITLE, OUTPUT_DIR

# RS 状态 -> 徽章样式
_STATUS_CLS = {"改善": "st-up", "震荡": "st-flat", "恶化": "st-down"}


def _img_b64(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def _rs_map_table(rs_rank) -> dict:
    """rs_rank DataFrame -> {code: (rank, slope)}，供信号表引用"""
    if rs_rank is None or rs_rank.empty:
        return {}
    return {row["code"]: (row["rank"], row["rs_slope"])
            for _, row in rs_rank.iterrows()}


def _stars(n_sig: int) -> str:
    """按信号数量打分（1~5 星）"""
    n = max(1, min(n_sig, 5))
    return "★" * n + "☆" * (5 - n)


def _status_badge(sym: str, rs_status) -> str:
    """RS 状态徽章 HTML"""
    if not rs_status or sym not in rs_status:
        return "<td class='num'>-</td>"
    st = rs_status[sym]
    cls = _STATUS_CLS.get(st, "st-flat")
    return f"<td><span class='badge {cls}'>{st}</span></td>"


def build_html(data: dict, hits: dict, chart_paths: dict,
               rs_rank=None, rs_status=None) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    n_stock = len(data)
    n_hit = len(hits)
    n_signal = sum(len(v) for v in hits.values())
    n_improve = sum(1 for v in (rs_status or {}).values() if v == "改善")
    n_worse = sum(1 for v in (rs_status or {}).values() if v == "恶化")

    rs_map = _rs_map_table(rs_rank)
    has_rs = bool(rs_map)

    # 信号汇总表
    rows = ""
    for sym, signals in hits.items():
        df = data[sym]
        last_close = df["Close"].iloc[-1]
        chg = (last_close / df["Close"].iloc[-2] - 1) * 100
        up = "up" if chg >= 0 else "down"
        rank_td, slope_td = "<td class='num'>-</td>", "<td class='num'>-</td>"
        if sym in rs_map:
            rk, sl = rs_map[sym]
            rank_td = f"<td class='num'>{int(rk)}</td>"
            slope_c = "up" if sl >= 0 else "down"
            slope_td = f"<td class='num {slope_c}'>{sl:+.3f}%</td>"
        badge = _status_badge(sym, rs_status)
        rows += (
            f"<tr><td class='sym'>{sym}</td>"
            f"<td>{'、'.join(signals)}</td>"
            f"<td class='num'>{last_close:.2f}</td>"
            f"<td class='num {up}'>{chg:+.2f}%</td>"
            f"<td class='stars'>{_stars(len(signals))}</td>"
            f"{rank_td}{slope_td}{badge}</tr>"
        )

    # 相对强弱 Top10 榜单（含状态）
    rs_top_html = ""
    if has_rs:
        top = rs_rank.head(10)
        top_rows = ""
        for i, (_, r) in enumerate(top.iterrows()):
            c = "up" if r["rs_slope"] >= 0 else "down"
            top3 = " class='top3'" if i < 3 else ""
            badge = _status_badge(r["code"], rs_status)
            top_rows += (
                f"<tr{top3}><td class='num'>{int(r['rank'])}</td>"
                f"<td class='sym'>{r['code']}</td>"
                f"<td class='num {c}'>{r['rs_slope']:+.3f}%</td>"
                f"{badge}</tr>"
            )
        rs_top_html = f"""
    <div class="card">
      <div class="card-title">🏆 相对强弱 Top10 <span class="sub">（60日RS斜率，1=最强）</span></div>
      <table>
        <tr><th>排名</th><th>代码</th><th>RS斜率(%/日)</th><th>RS状态</th></tr>
        {top_rows}
      </table>
    </div>"""

    # 图表区
    charts = ""
    for sym, signals in hits.items():
        if sym not in chart_paths:
            continue
        img = _img_b64(chart_paths[sym])
        badge = ""
        if rs_status and sym in rs_status:
            st = rs_status[sym]
            cls = _STATUS_CLS.get(st, "st-flat")
            badge = f"<span class='badge {cls}'>{st}</span>"
        charts += (
            f"<section class='card chart-card'><h2>{sym}{badge}"
            f"<span class='tag'>{' '.join(signals)}</span></h2>"
            f"<img src='{img}' alt='{sym}'/></section>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{REPORT_TITLE} {datetime.now():%Y-%m-%d}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:#eef1f6;
         font-family:-apple-system,'Segoe UI','Microsoft YaHei',sans-serif;
         color:#2d3436; }}
  .header {{ background:linear-gradient(135deg,#0a3d62 0%,#0984e3 100%);
            color:#fff; padding:28px 20px; text-align:center; }}
  .header h1 {{ margin:0; font-size:26px; letter-spacing:1px; }}
  .header p {{ margin:8px 0 0; opacity:.88; font-size:13px; }}
  .wrap {{ max-width:1080px; margin:-18px auto 30px; padding:0 16px; }}
  .stat {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
  .stat div {{ background:#fff; border-radius:12px; padding:16px 8px; text-align:center;
              box-shadow:0 2px 8px rgba(0,0,0,.06); }}
  .stat b {{ font-size:26px; display:block; color:#0a3d62; }}
  .stat span {{ font-size:12px; color:#7f8c9b; }}
  .card {{ background:#fff; border-radius:14px; padding:22px; margin:18px 0;
          box-shadow:0 2px 10px rgba(0,0,0,.06); }}
  .card-title {{ font-size:18px; font-weight:700; margin-bottom:14px; color:#0a3d62; }}
  .card-title .sub {{ font-size:12px; color:#95a5a6; font-weight:400; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th {{ background:#eef3fa; color:#0a3d62; padding:10px 12px; text-align:left;
       font-weight:600; white-space:nowrap; }}
  td {{ padding:10px 12px; border-bottom:1px solid #eef1f5; }}
  tr:nth-child(even) td {{ background:#fafcfe; }}
  tr:hover td {{ background:#f0f7ff; }}
  tr.top3 td {{ background:#fff8e1; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .sym {{ font-weight:600; }}
  .up {{ color:#d63031; }} .down {{ color:#00a86b; }}
  .stars {{ color:#f39c12; letter-spacing:1px; white-space:nowrap; }}
  .badge {{ display:inline-block; padding:2px 10px; border-radius:12px;
           font-size:12px; font-weight:600; white-space:nowrap; }}
  .st-up {{ background:#d4edda; color:#155724; }}
  .st-flat {{ background:#e9ecef; color:#495057; }}
  .st-down {{ background:#f8d7da; color:#842029; }}
  .tag {{ background:#0984e3; color:#fff; font-size:11px; padding:2px 8px;
         border-radius:10px; margin-left:8px; vertical-align:middle; }}
  .chart-card h2 {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap;
                   font-size:17px; margin:0 0 14px; color:#0a3d62; }}
  .chart-card img {{ width:100%; height:auto; border-radius:8px; }}
  .legend {{ margin-top:14px; font-size:12px; color:#7f8c9b; line-height:1.8; }}
  @media (max-width:640px) {{
    .stat {{ grid-template-columns:repeat(2,1fr); }}
    table {{ font-size:12px; }}
  }}
</style>
</head>
<body>
  <div class="header">
    <h1>📊 {REPORT_TITLE}</h1>
    <p>生成时间：{now} ｜ 扫描 {n_stock} 只 ｜ 信号命中 {n_hit} 只 ｜ 共 {n_signal} 个信号</p>
  </div>
  <div class="wrap">
    <div class="stat">
      <div><b>{n_stock}</b><span>扫描股票</span></div>
      <div><b>{n_hit}</b><span>信号命中</span></div>
      <div><b>{n_signal}</b><span>信号总数</span></div>
      <div><b>{n_improve}<span style='font-size:12px'>/</span>{n_worse}</b>
          <span>RS改善/恶化</span></div>
    </div>
    <div class="card">
      <div class="card-title">📈 信号汇总 <span class="sub">（RS=相对强弱排名/斜率/状态；★=信号共振数）</span></div>
      <table>
        <tr><th>代码</th><th>命中信号</th><th>收盘价</th><th>涨跌幅</th>
            <th>共振</th><th>RS排名</th><th>RS斜率</th><th>RS状态</th></tr>
        {rows}
      </table>
    </div>
    {rs_top_html}
    <div class="card">
      <div class="card-title">📉 信号股票走势 <span class="sub">（橙色线=相对强弱RS；最下附图=全市场RS排名时序）</span></div>
      {charts}
      <div class="legend">
        RS状态说明：🟢 改善 = 近20日全市场RS排名提升≥15名 ｜ ⚪ 震荡 = 排名变化小 ｜ 🔴 恶化 = 近20日排名下滑≥15名<br>
        图表自上而下：K线主图(含归一化RS曲线) → 成交量 → RSI(日线/周线) → RS-Rank历史时序（Y轴倒置，上方=强势）
      </div>
    </div>
  </div>
</body>
</html>"""


def save_html(data: dict, hits: dict, chart_paths: dict,
              rs_rank=None, rs_status=None) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    html = build_html(data, hits, chart_paths, rs_rank=rs_rank,
                      rs_status=rs_status)
    path = os.path.join(OUTPUT_DIR, f"report_{datetime.now():%Y%m%d_%H%M}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
