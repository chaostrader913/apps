# -*- coding: utf-8 -*-
"""Step 3: 为有信号的股票绘制 K 线图
包含：K线 + 均线 + 成交量 + 日线/周线 RSI 副图 + 价格图迪马克 9/13 标记
     + 主图叠加相对强弱 RS 曲线（个股/恒指，对齐价格起点）
（图内文字用英文标注，避免中文字体依赖）
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import mplfinance as mpf
from config import OUTPUT_DIR, MA_SHORT, MA_MID, MA_LONG
from scan_signals import _rsi, _to_weekly, _td_sequential

# 信号中文名 -> 图内英文标注
SIGNAL_EN = {
    "均线金叉": "MA Golden Cross",
    "MACD金叉": "MACD Golden Cross",
    "放量突破": "Volume Breakout",
    "周线日线超卖回升": "W+D RSI Rebound",
    "迪马克日线9或13": "Demark 9/13",
    "创60日新高": "New 60d High",
}


def _weekly_rsi_on_daily(df: pd.DataFrame) -> pd.Series:
    """把周线 RSI 广播回日线轴：每个交易日取它所在周的周线 RSI 值"""
    wk = _to_weekly(df)
    wk_rsi = _rsi(wk["Close"])
    period_map = dict(zip(wk.index.to_period("W-FRI"), wk_rsi))
    daily_week = df.index.to_period("W-FRI")
    return pd.Series(
        [period_map.get(p, np.nan) for p in daily_week],
        index=df.index, dtype=float,
    )


def _td_marker_index(close: pd.Series) -> list:
    """返回迪马克 TD Sequential 标记位置：
    Setup 恰好第 9 根（标 9）与 Countdown 13（标 13，TD 倒数 13）的 (索引, 数字) 列表"""
    raw_setup, countdown = _td_sequential(close)
    marks = []
    for i in range(len(close)):
        if raw_setup[i] == 9:
            marks.append((i, 9))
        elif countdown[i] == 13:
            marks.append((i, 13))
    return marks


def _rs_on_price(df: pd.DataFrame, df_index: pd.DataFrame = None):
    """计算相对强弱曲线并缩放到与股价同一起点（用于主图叠加对比）。

    RS = 个股收盘 / 恒指收盘；再整体缩放使 RS 曲线起点 == 股价起点。
    这样起点重合，后续若 RS 线在股价线上方，说明该股相对大盘走强。
    返回对齐 df.index 的 Series；数据不足时返回 None。
    """
    if df_index is None or len(df_index) < 30:
        return None
    stk = df["Close"].dropna()
    idx = df_index["Close"].dropna()
    common = stk.index.intersection(idx.index)
    if len(common) < 30:
        return None
    rs = stk.loc[common] / idx.loc[common]
    start_price = float(df["Close"].iloc[0])
    rs_scaled = rs / rs.iloc[0] * start_price
    return rs_scaled.reindex(df.index)


def _rs_ratio_on_daily(df: pd.DataFrame, df_index: pd.DataFrame = None):
    """RS 比价序列（个股收盘 / 恒指收盘），对齐 df.index，用于 RS 附图"""
    if df_index is None or len(df_index) < 30:
        return None
    stk = df["Close"].dropna()
    idx = df_index["Close"].dropna()
    common = stk.index.intersection(idx.index)
    if len(common) < 30:
        return None
    rs = stk.loc[common] / idx.loc[common]
    return rs.reindex(df.index)


def plot_stock(symbol: str, df: pd.DataFrame, signals: list,
               save_dir: str, df_index: pd.DataFrame = None,
               rs_rank: pd.DataFrame = None) -> str:
    """画单只股票 K 线 + 均线 + 成交量 + 日线/周线 RSI 副图
    + RS 附图（RSI 下方）+ 迪马克 9/13 标记 + 主图相对强弱 RS 曲线，
    返回图片路径。
    df_index：恒生指数 DataFrame（用于计算 RS），缺省则不叠加 RS。
    rs_rank ：相对强弱排名 DataFrame（code, rank, rs_slope...），
              用于在标题标注该股全市场 RS 排名。
    """
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, f"{symbol.replace('.', '_')}.png")

    plot_df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    plot_df.index = pd.DatetimeIndex(plot_df.index)

    # ---- RSI 副图（panel 2）：日线实线 + 周线虚线 + 30/70 参考线 ----
    rsi_d = _rsi(plot_df["Close"])
    rsi_w = _weekly_rsi_on_daily(plot_df)
    ref30 = pd.Series(30.0, index=plot_df.index)
    ref70 = pd.Series(70.0, index=plot_df.index)
    addplots = [
        mpf.make_addplot(rsi_d, panel=2, color="#0984e3", width=1.1,
                         ylabel="RSI(14)"),
        mpf.make_addplot(rsi_w, panel=2, color="#d63031", width=1.1,
                         linestyle="--"),
        mpf.make_addplot(ref30, panel=2, color="gray", width=0.7,
                         linestyle=":"),
        mpf.make_addplot(ref70, panel=2, color="gray", width=0.7,
                         linestyle=":"),
    ]

    # ---- RS 附图（panel 3，RSI 下方）：RS 比价 + 60日RS均线 ----
    rs_ratio = _rs_ratio_on_daily(plot_df, df_index)
    if rs_ratio is not None:
        addplots.append(mpf.make_addplot(
            rs_ratio, panel=3, color="#0984e3", width=1.2,
            ylabel="RS/HSI"))
        rs_ma = rs_ratio.rolling(60).mean()
        addplots.append(mpf.make_addplot(
            rs_ma, panel=3, color="#e67e22", width=0.9, linestyle="--"))

    # ---- 迪马克 9/13：用原生 scatter 在主图画倒三角标记（保证可见）----
    marks = _td_marker_index(plot_df["Close"])
    if marks:
        scatter_y = pd.Series(np.nan, index=plot_df.index)
        for i, _ in marks:
            scatter_y.iloc[i] = plot_df["Low"].iloc[i] * 0.975
        addplots.append(mpf.make_addplot(
            scatter_y, type="scatter", marker="v", markersize=110,
            color="#d63031", panel=0))

    # ---- 主图叠加相对强弱 RS 曲线（对齐价格起点，橙色）----
    rs_series = _rs_on_price(plot_df, df_index)
    if rs_series is not None:
        addplots.append(mpf.make_addplot(
            rs_series, panel=0, color="#e67e22", width=1.3, alpha=0.85,
            label="RS (vs HSI)"))

    # ---- 标题：信号 + RS 全市场排名 ----
    rank_note = ""
    if rs_rank is not None and not rs_rank.empty:
        m = rs_rank[rs_rank["code"] == symbol]
        if not m.empty:
            rank_note = f"  |  RS Rank #{int(m.iloc[0]['rank'])}"
    en_tags = " / ".join(SIGNAL_EN.get(s, s) for s in signals)
    title = f"{symbol}  |  {en_tags}{rank_note}"

    fig, axes = mpf.plot(
        plot_df,
        type="candle",
        mav=(MA_SHORT, MA_MID, MA_LONG),
        volume=True,
        addplot=addplots,
        panel_ratios=(6, 1.5, 2, 1.5),
        title=title,
        style="yahoo",
        figsize=(12, 10),
        returnfig=True,
        warn_too_much_data=10000,
    )

    # ---- 价格图（axes[0]）标注迪马克 9/13 文字 ----
    ax_main = axes[0]
    for i, cnt in marks:
        low = plot_df["Low"].iloc[i]
        ax_main.annotate(
            str(cnt),
            xy=(plot_df.index[i], low),
            xytext=(plot_df.index[i], low * 0.94),
            ha="center", va="top", color="white", fontsize=15,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", fc="#d63031", ec="none"),
        )

    # 主图图例（相对强弱 RS 线）
    ax_main.legend(loc="upper left", fontsize=9)

    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path
