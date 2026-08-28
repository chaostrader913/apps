# -*- coding: utf-8 -*-
"""港股信号日报主流程：
   1) 抓取 Yahoo 港股数据（带增量缓存）
   2) 扫描多信号
   3) 计算相对强弱 RS 排序
   4) 信号股票绘图（含主图 RS 曲线）
   5) 生成 HTML 报告（含 RS 排名表）
"""
import os
from config import OUTPUT_DIR
from fetch_data import fetch_all
from scan_signals import scan_all
from plot_charts import plot_stock
from report import save_html
from data_cache import get_daily
from relative_strength import (compute_rs_rank, compute_rs_rank_history,
                               rs_status_map, BENCHMARK)


def main() -> str:
    print("=" * 60)
    print("[1/5] 抓取 Yahoo 港股数据 ...")
    data = fetch_all()
    if not data:
        print("数据抓取全部失败，流程终止。")
        return ""

    print("[2/5] 获取恒生指数基准（增量缓存）...")
    df_index = get_daily(BENCHMARK)
    if df_index is None or df_index.empty:
        print("[WARN] 恒生指数获取失败，本次报告不含相对强弱。")

    print("[3/5] 扫描多信号 ...")
    hits = scan_all(data)

    print("[3.5/5] 计算相对强弱 RS 排序 ...")
    rs_rank = compute_rs_rank(data, df_index)
    if not rs_rank.empty:
        rs_csv = os.path.join(OUTPUT_DIR, "rs_rank.csv")
        rs_rank.to_csv(rs_csv, index=False, encoding="utf-8-sig")
        print(f"  RS 排名已保存: {rs_csv}")
        print(f"  相对强弱 Top5: {', '.join(rs_rank['code'].head(5))}")

    print("[3.7/5] 计算全市场每日 RS 排名时间序列 ...")
    rs_history = compute_rs_rank_history(data, df_index)
    rs_status = {}
    if not rs_history.empty:
        print(f"  RS 排名时间序列: {len(rs_history)} 个交易日 x "
              f"{len(rs_history.columns)} 只")
        rs_status = rs_status_map(rs_history)
        n_up = sum(1 for v in rs_status.values() if v == "改善")
        n_dn = sum(1 for v in rs_status.values() if v == "恶化")
        print(f"  RS 状态: 改善 {n_up} 只 / 恶化 {n_dn} 只")

    print("[4/5] 绘制信号股票图表 ...")
    chart_dir = os.path.join(OUTPUT_DIR, "charts")
    chart_paths = {}
    for sym, signals in hits.items():
        try:
            chart_paths[sym] = plot_stock(
                sym, data[sym], signals, chart_dir,
                df_index=df_index, rs_rank=rs_rank,
                rs_history=rs_history)
            print(f"  [OK] {sym} 图表已生成")
        except Exception as e:
            print(f"[WARN] 绘图失败 {sym}: {e}")

    print("[5/5] 生成 HTML 报告 ...")
    report_path = save_html(data, hits, chart_paths, rs_rank=rs_rank,
                                rs_status=rs_status)
    print(f"报告已生成: {report_path}")
    print(f"信号命中: {hits}")
    return report_path


if __name__ == "__main__":
    main()
