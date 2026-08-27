# -*- coding: utf-8 -*-
"""Step 1: 抓取港股历史日线数据
主数据源：Yahoo Finance（用户指定）
备用数据源：腾讯财经港股接口（Yahoo 限流/失败时自动切换，保证流程不中断）
统一输出标准 OHLCV DataFrame。
"""
import os
import time
import requests
import yfinance as yf
import pandas as pd
from config import (STOCK_POOL, FETCH_PERIOD, FETCH_INTERVAL,
                    SAVE_CSV, OUTPUT_DIR)


# ---------- 主源：Yahoo Finance ----------
def fetch_yahoo(symbol: str, retries: int = 2) -> pd.DataFrame:
    for attempt in range(retries):
        try:
            df = yf.download(
                symbol, period=FETCH_PERIOD, interval=FETCH_INTERVAL,
                auto_adjust=True, progress=False, threads=False, timeout=15,
            )
            if df is None or df.empty:
                raise ValueError("empty data")
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
            return df
        except Exception as e:
            print(f"  [Yahoo] {symbol} 第{attempt + 1}次失败: {type(e).__name__}")
            time.sleep(2 * (attempt + 1))
    return pd.DataFrame()


# ---------- 备用源：腾讯财经港股日K ----------
def fetch_tencent(symbol: str) -> pd.DataFrame:
    """腾讯港股接口。Yahoo 代码 0700.HK -> hk00700（5位补零，前复权）"""
    code = symbol.replace(".HK", "").replace(".hk", "").zfill(5)
    hk = f"hk{code}"
    url = (f"https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get"
           f"?param={hk},day,,,300,qfq")
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        js = r.json()
        node = js["data"][hk]
        kline = node.get("qfqday") or node.get("day")
        if not kline:
            return pd.DataFrame()
        # 腾讯格式: [日期, 开, 收, 高, 低, 量, ...]
        rows = [{"Open": float(it[1]), "Close": float(it[2]),
                 "High": float(it[3]), "Low": float(it[4]),
                 "Volume": float(it[5])} for it in kline]
        idx = pd.to_datetime([it[0] for it in kline])
        return pd.DataFrame(rows, index=idx)[
            ["Open", "High", "Low", "Close", "Volume"]]
    except Exception as e:
        print(f"  [Tencent] {symbol} 失败: {type(e).__name__}: {e}")
        return pd.DataFrame()


def fetch_one(symbol: str) -> pd.DataFrame:
    """取数入口。数据源由环境变量 DATA_SOURCE 控制：
       auto   （默认）= Yahoo 优先，失败切腾讯（部署用）
       yahoo  = 只用 Yahoo
       tencent= 只用腾讯（本地快速验证 / 调试用）
    """
    src = os.environ.get("DATA_SOURCE", "auto").lower()
    if src in ("auto", "yahoo"):
        df = fetch_yahoo(symbol)
        if not df.empty:
            print(f"  [源:Yahoo] {symbol}: {len(df)} 行, "
                  f"最新 {df.index[-1].date()}, 收盘 {df['Close'].iloc[-1]:.2f}")
            return df
    if src in ("auto", "tencent"):
        df = fetch_tencent(symbol)
        if not df.empty:
            print(f"  [源:Tencent] {symbol}: {len(df)} 行, "
                  f"最新 {df.index[-1].date()}, 收盘 {df['Close'].iloc[-1]:.2f}")
            return df
    print(f"  [FAIL] {symbol} 取数失败")
    return pd.DataFrame()


def fetch_all() -> dict:
    """抓取全部股票，返回 {symbol: DataFrame}"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    data = {}
    for sym in STOCK_POOL:
        df = fetch_one(sym)
        if not df.empty:
            data[sym] = df
            if SAVE_CSV:
                df.to_csv(os.path.join(
                    OUTPUT_DIR, f"{sym.replace('.', '_')}.csv"))
        time.sleep(1)  # 温和限速，降低触发反爬概率
    print(f"成功抓取 {len(data)}/{len(STOCK_POOL)} 只")
    return data
