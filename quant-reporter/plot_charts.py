# -*- coding: utf-8 -*-
"""Step 3: 为有信号的股票绘制 K 线图（图内用英文标注，避免中文字体依赖）"""
import os
import mplfinance as mpf
import pandas as pd
from config import OUTPUT_DIR, MA_SHORT, MA_MID, MA_LONG

# 信号中文名 -> 图内英文标注
SIGNAL_EN = {
    "均线金叉": "MA Golden Cross",
    "MACD金叉": "MACD Golden Cross",
    "放量突破": "Volume Breakout",
    "周线日线超卖回升": "W+D RSI Rebound",
    "迪马克日线9或13": "Demark 9/13",
    "创60日新高": "New 60d High",
}


def plot_stock(symbol: str, df: pd.DataFrame, signals: list,
               save_dir: str) -> str:
    """画单只股票 K 线 + 均线 + 成交量副图，返回图片路径"""
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, f"{symbol.replace('.', '_')}.png")

    # mplfinance 需要标准的 OHLCV 列 + DatetimeIndex
    plot_df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    plot_df.index = pd.DatetimeIndex(plot_df.index)

    en_tags = " / ".join(SIGNAL_EN.get(s, s) for s in signals)
    title = f"{symbol}  |  {en_tags}"

    mpf.plot(
        plot_df,
        type="candle",
        mav=(MA_SHORT, MA_MID, MA_LONG),
        volume=True,
        title=title,
        style="yahoo",
        figsize=(12, 8),
        savefig=dict(fname=path, dpi=120, bbox_inches="tight"),
        warn_too_much_data=10000,
    )
    return path
