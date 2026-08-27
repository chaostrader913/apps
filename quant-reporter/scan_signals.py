# -*- coding: utf-8 -*-
"""Step 2: 多信号扫描，返回命中股票 -> [信号名]"""
import numpy as np
import pandas as pd
from config import (MA_SHORT, MA_MID, MA_LONG, RSI_PERIOD, RSI_OVERSOLD,
                    RSI_OVERBOUGHT, VOLUME_MULT, BREAKOUT_PCT, NEW_HIGH_DAYS)


# ---------- 指标计算 ----------
def _ma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n).mean()


def _rsi(close: pd.Series, n: int = RSI_PERIOD) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(n).mean()
    loss = (-delta.clip(upper=0)).rolling(n).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _macd(close: pd.Series, fast=12, slow=26, signal=9):
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    return dif, dea


# ---------- 各信号判定（均基于最新一根 K 线）----------
def check_ma_golden_cross(df):
    """均线金叉：MA短 上穿 MA中（今日刚发生）"""
    c = df["Close"]
    s, m = _ma(c, MA_SHORT), _ma(c, MA_MID)
    if len(s) < 2 or np.isnan(s.iloc[-1]) or np.isnan(s.iloc[-2]):
        return False
    return s.iloc[-2] <= m.iloc[-2] and s.iloc[-1] > m.iloc[-1]


def check_volume_breakout(df):
    """放量突破：量 > N倍 20日均量 且 涨幅 > 阈值"""
    v = df["Volume"].iloc[-1]
    v_avg = df["Volume"].iloc[-21:-1].mean()
    if v_avg <= 0 or v < VOLUME_MULT * v_avg:
        return False
    pct = (df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1) * 100
    return pct >= BREAKOUT_PCT


def _td_sequential(close: pd.Series):
    """TD Sequential 完整计算，返回 (raw_setup, countdown_counts) 两个数组。
    - raw_setup：收盘 < 4根前收盘的连续计数（原始值，用于精确判定"恰好第9根"）。
    - countdown：Setup 9 完成后，收盘 < 2根前收盘，累计计数（不满足时保持），
      累计达 13 为最终反转信号（TD 倒数 13）。
    """
    c = close.values
    n = len(c)
    raw_setup = [0] * n
    for i in range(4, n):
        raw_setup[i] = raw_setup[i - 1] + 1 if c[i] < c[i - 4] else 0
    setup_cap = [min(s, 9) for s in raw_setup]   # 仅用于判断 setup 是否已完成
    countdown = [0] * n
    cd = 0
    started = False
    for i in range(n):
        if setup_cap[i] == 9 and not started:
            started = True                        # Setup 9 完成，进入倒计时
        elif started and i >= 2 and c[i] < c[i - 2]:
            cd += 1
            countdown[i] = cd
            if cd == 13:                          # 倒数 13 完成，重新开始
                started = False
                cd = 0
        elif started:
            countdown[i] = cd                     # 条件不满足时保持累计（不重置）
    return raw_setup, countdown


def check_demark_9_13(df):
    """迪马克 TD Sequential：当日恰好处于 Setup 9（第 9 根）或 Countdown 13（倒数 13）。
    9 = 设置阶段完成日；13 = TD 序列倒计时完成日（更强反转确认）。
    """
    raw_setup, countdown = _td_sequential(df["Close"])
    return raw_setup[-1] == 9 or countdown[-1] == 13


def _to_weekly(df: pd.DataFrame) -> pd.DataFrame:
    """日线 -> 周线（按周五收盘聚合），基于已下载的日线数据重采样"""
    return df.resample("W-FRI").agg({
        "Open": "first", "High": "max", "Low": "min",
        "Close": "last", "Volume": "sum",
    }).dropna()


def check_weekly_daily_oversold_rebound(df):
    """周线 + 日线均 RSI 超卖回升（双周期确认，过滤日线假反弹）"""
    # 日线：昨 RSI < 阈值 且 今回升
    r_d = _rsi(df["Close"])
    if len(r_d) < 2 or np.isnan(r_d.iloc[-1]) or np.isnan(r_d.iloc[-2]):
        return False
    if not (r_d.iloc[-2] < RSI_OVERSOLD and r_d.iloc[-1] > r_d.iloc[-2]):
        return False
    # 周线：上周 RSI < 阈值 且 本周回升
    wk = _to_weekly(df)
    r_w = _rsi(wk["Close"])
    if len(r_w) < 2 or np.isnan(r_w.iloc[-1]) or np.isnan(r_w.iloc[-2]):
        return False
    return r_w.iloc[-2] < RSI_OVERSOLD and r_w.iloc[-1] > r_w.iloc[-2]


def check_macd_golden_cross(df):
    """MACD 金叉：DIF 上穿 DEA"""
    dif, dea = _macd(df["Close"])
    if len(dif) < 2 or np.isnan(dif.iloc[-2]):
        return False
    return dif.iloc[-2] <= dea.iloc[-2] and dif.iloc[-1] > dea.iloc[-1]


def check_new_high(df):
    """创 N 日新高"""
    c = df["Close"]
    if len(c) < NEW_HIGH_DAYS + 1:
        return False
    return c.iloc[-1] >= c.iloc[-(NEW_HIGH_DAYS + 1):-1].max()


# 注册全部信号（顺序即报告中的优先级）
SIGNAL_CHECKS = [
    ("均线金叉", check_ma_golden_cross),
    ("MACD金叉", check_macd_golden_cross),
    ("放量突破", check_volume_breakout),
    ("周线日线超卖回升", check_weekly_daily_oversold_rebound),
    ("迪马克日线9或13", check_demark_9_13),
    ("创60日新高", check_new_high),
]


def scan_one(symbol: str, df: pd.DataFrame) -> list:
    """扫描单只股票，返回命中的信号名列表"""
    hits = []
    for name, fn in SIGNAL_CHECKS:
        try:
            if fn(df):
                hits.append(name)
        except Exception:
            continue
    return hits


def scan_all(data: dict) -> dict:
    """扫描全部股票，返回 {symbol: [信号名, ...]}（仅含命中的）"""
    result = {}
    for sym, df in data.items():
        hits = scan_one(sym, df)
        if hits:
            result[sym] = hits
            print(f"[SIGNAL] {sym}: {', '.join(hits)}")
    return result
