# -*- coding: utf-8 -*-
"""股票相对强弱（Relative Strength, RS）排序与可视化。

定义：
  RS = 个股收盘 / 恒生指数收盘（逐日）
  RS 斜率 = 对 RS 序列做线性回归（默认最近 60 个交易日），衡量一段时间内相对大盘强弱
    - 斜率 > 0：跑赢大盘（相对强势）
    - 斜率 < 0：弱于大盘（相对弱势）

产出：
  1) compute_rs_rank()  -> 全成份股相对强弱排序 DataFrame（按 RS 斜率降序）
  2) 保存 rs_rank.csv
  3) plot_rs_chart()    -> 单只股票相对强弱对比图（价格归一化 + RS 曲线）
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import OUTPUT_DIR
from data_cache import get_daily

BENCHMARK = "^HSI"      # 对标：恒生指数
RS_PERIOD = 60          # 相对强弱计算窗口（交易日）

plt.rcParams["axes.unicode_minus"] = False


def _align_rs(stk_close: pd.Series, idx_close: pd.Series):
    """对齐时间轴，返回 RS = 个股/指数 序列（按交易日交集）"""
    common = stk_close.index.intersection(idx_close.index)
    if len(common) < RS_PERIOD:
        return None
    rs = stk_close.loc[common] / idx_close.loc[common]
    return rs.dropna()


def rs_slope(rs: pd.Series, period: int = RS_PERIOD) -> float:
    """RS 序列线性回归斜率，归一化为「每日 % 变化」，便于横向比较"""
    s = rs.dropna().tail(period)
    if len(s) < period:
        return np.nan
    y = s.values.astype(float)
    x = np.arange(len(y))
    slope = np.polyfit(x, y, deg=1)[0]
    base = y[0]
    return slope / base * 100.0 if base else np.nan


def compute_rs_rank(stock_data: dict,
                    df_index: pd.DataFrame = None) -> pd.DataFrame:
    """计算全股票池相对强弱排名（按 RS 斜率降序）。

    stock_data: {symbol: DataFrame(OHLCV)}
    df_index  : 恒生指数 DataFrame；缺省时自动从缓存获取
    返回列: code, rs_slope, rs_last, rank
    """
    if df_index is None:
        df_index = get_daily(BENCHMARK)
    idx_close = df_index["Close"].dropna()

    rows = []
    for sym, df in stock_data.items():
        rs = _align_rs(df["Close"].dropna(), idx_close)
        if rs is None or len(rs) < RS_PERIOD:
            continue
        slope = rs_slope(rs)
        if np.isnan(slope):
            continue
        rows.append({"code": sym, "rs_slope": slope, "rs_last": rs.iloc[-1]})

    out = pd.DataFrame(rows).sort_values("rs_slope", ascending=False)
    out = out.reset_index(drop=True)
    out["rank"] = out.index + 1
    return out


def plot_rs_chart(symbol: str, df_stock: pd.DataFrame,
                  df_index: pd.DataFrame, save_dir: str,
                  period: int = 250) -> str:
    """绘制单只股票相对强弱对比图。

    上图：个股 vs 恒指（价格归一化，起点=1）
    下图：RS 曲线（个股/恒指）+ 60日斜率
    """
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, f"rs_{symbol.replace('.', '_')}.png")

    stk_close = df_stock["Close"].dropna().tail(period)
    idx_close = df_index["Close"].dropna().tail(period)
    common = stk_close.index.intersection(idx_close.index)
    s_stk = stk_close.loc[common]
    s_idx = idx_close.loc[common]

    rs = s_stk / s_idx
    slope = rs_slope(rs)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    ax1.plot(s_stk.index, s_stk / s_stk.iloc[0], label=symbol, color="#d63028")
    ax1.plot(s_idx.index, s_idx / s_idx.iloc[0], label="HSI", color="#1f77b4")
    ax1.set_title(f"{symbol} vs HSI (normalized)")
    ax1.legend()
    ax1.grid(alpha=0.3)

    ax2.plot(rs.index, rs, color="#2ca02c", label="RS (stock/HSI)")
    ax2.axhline(rs.iloc[0], color="gray", linestyle="--", alpha=0.7)
    ax2.set_title(f"{symbol} RS curve  |  60d slope = {slope:.3f}%/day")
    ax2.legend()
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


if __name__ == "__main__":
    from config import STOCK_POOL
    from data_cache import get_daily

    idx = get_daily(BENCHMARK)
    # 为快速验证，只取前 10 只用缓存数据
    sample = {}
    for sym in STOCK_POOL[:10]:
        df_s = get_daily(sym)
        if not df_s.empty:
            sample[sym] = df_s

    rank = compute_rs_rank(sample, idx)
    print("=== 相对强弱排序（前10只）===")
    print(rank.to_string(index=False))
    rank.to_csv(os.path.join(OUTPUT_DIR, "rs_rank_test.csv"),
                index=False, encoding="utf-8-sig")
    if not rank.empty:
        top = rank.iloc[0]["code"]
        p = plot_rs_chart(top, sample[top], idx, os.path.join(OUTPUT_DIR, "charts"))
        print("已生成:", p)
