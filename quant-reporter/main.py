# -*- coding: utf-8 -*-
"""港股信号日报主流程：
   1) 抓取 Yahoo 港股数据 -> 2) 扫描多信号 -> 3) 信号股票绘图 -> 4) 生成 HTML 报告
"""
import os
from config import OUTPUT_DIR
from fetch_data import fetch_all
from scan_signals import scan_all
from plot_charts import plot_stock
from report import save_html


def main() -> str:
    print("=" * 60)
    print("[1/4] 抓取 Yahoo 港股数据 ...")
    data = fetch_all()
    if not data:
        print("数据抓取全部失败，流程终止。")
        return ""

    print("[2/4] 扫描多信号 ...")
    hits = scan_all(data)

    print("[3/4] 绘制信号股票图表 ...")
    chart_dir = os.path.join(OUTPUT_DIR, "charts")
    chart_paths = {}
    for sym, signals in hits.items():
        try:
            chart_paths[sym] = plot_stock(sym, data[sym], signals, chart_dir)
            print(f"  [OK] {sym} 图表已生成")
        except Exception as e:
            print(f"[WARN] 绘图失败 {sym}: {e}")

    print("[4/4] 生成 HTML 报告 ...")
    report_path = save_html(data, hits, chart_paths)
    print(f"报告已生成: {report_path}")
    print(f"信号命中: {hits}")
    return report_path


if __name__ == "__main__":
    main()
