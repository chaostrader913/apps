# -*- coding: utf-8 -*-
"""日线数据增量缓存模块。

用途：避免每次扫描全量重新下载历史K线（93只成份股 + 恒指指数），
     降低网络耗时与 Yahoo 限流概率。

策略（get_daily 主入口）：
  1. 有缓存且缓存最后日期 >= 今日  ->  直接读缓存（最快，不联网）
  2. 有缓存但缺最新几日            ->  用 Yahoo 按 start=缓存次日 增量补拉，合并去重
  3. 增量失败 / 无缓存             ->  回退 fetch_data.fetch_one 全量拉取并存缓存

缓存目录：output/cache/（output/ 已被 .gitignore 忽略，缓存不会进仓库）
"""
import os

import pandas as pd
import yfinance as yf

from config import OUTPUT_DIR
from fetch_data import fetch_one

CACHE_DIR = os.path.join(OUTPUT_DIR, "cache")
_COLS = ["Open", "High", "Low", "Close", "Volume"]


def _cache_path(symbol: str) -> str:
    """缓存文件名：0700.HK -> output/cache/0700_HK.csv"""
    return os.path.join(CACHE_DIR, f"{symbol.replace('.', '_')}.csv")


def load_cache(symbol: str):
    """读缓存；损坏或空时返回 None"""
    fp = _cache_path(symbol)
    if not os.path.exists(fp):
        return None
    try:
        df = pd.read_csv(fp, index_col=0, parse_dates=True)
        df = df[_COLS].sort_index()
        return df if len(df) else None
    except Exception:
        return None


def save_cache(symbol: str, df: pd.DataFrame) -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)
    df.sort_index().to_csv(_cache_path(symbol))


def _fetch_incremental_yahoo(symbol: str, last_date) -> pd.DataFrame:
    """用 Yahoo 按 start=缓存次日 增量拉取缺失K线"""
    start = (last_date + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        df = yf.download(symbol, start=start, auto_adjust=True,
                         progress=False, threads=False, timeout=15)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[_COLS].dropna()
        return df
    except Exception:
        return pd.DataFrame()


# 腾讯指数代码映射（Yahoo 代码 -> 腾讯接口代码）
_INDEX_MAP = {"^HSI": "hkHSI", "^HSCE": "hkHSCEI", "^HSTECH": "hkHSTECH"}


def _fetch_tencent_index(symbol: str) -> pd.DataFrame:
    """腾讯财经恒生指数日K（^HSI -> hkHSI），前复权，最多300根"""
    code = _INDEX_MAP.get(symbol)
    if not code:
        return pd.DataFrame()
    url = (f"https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get"
           f"?param={code},day,,,300,qfq")
    try:
        import requests
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        js = r.json()
        node = js["data"].get(code)
        if not node:
            return pd.DataFrame()
        kline = node.get("qfqday") or node.get("day")
        if not kline:
            return pd.DataFrame()
        # 腾讯格式: [日期, 开, 收, 高, 低, 量, ...]
        rows = [{"Open": float(it[1]), "Close": float(it[2]),
                 "High": float(it[3]), "Low": float(it[4]),
                 "Volume": float(it[5])} for it in kline]
        idx = pd.to_datetime([it[0] for it in kline])
        return pd.DataFrame(rows, index=idx)[_COLS]
    except Exception as e:
        print(f"  [TencentIndex] {symbol} 失败: {type(e).__name__}: {e}")
        return pd.DataFrame()


def _fetch_full(symbol: str) -> pd.DataFrame:
    """全量获取：指数走腾讯指数接口，个股走 fetch_one（Yahoo/腾讯双源）"""
    if symbol.startswith("^"):
        df = _fetch_tencent_index(symbol)
        if not df.empty:
            return df
    return fetch_one(symbol)


def get_daily(symbol: str, refresh: bool = False) -> pd.DataFrame:
    """带增量缓存的日线获取（主入口）。

    refresh=True 时强制全量刷新缓存（例如每月复权校正一次）。
    返回标准 OHLCV DataFrame（Index=DatetimeIndex）。
    """
    df = None if refresh else load_cache(symbol)

    if df is not None and len(df) > 5:
        last_date = df.index[-1].date()
        today = pd.Timestamp.today().normalize().date()
        if last_date >= today:
            return df                       # 缓存已是最新

        # 增量补拉
        inc = _fetch_incremental_yahoo(symbol, last_date)
        if inc is not None and len(inc):
            merged = pd.concat([df, inc])
            merged = merged[~merged.index.duplicated(keep="last")].sort_index()
            save_cache(symbol, merged)
            return merged

        # 增量失败 -> 回退全量覆盖缓存
        full = _fetch_full(symbol)
        if not full.empty:
            save_cache(symbol, full)
            return full
        return df                           # 用旧缓存兜底

    # 无缓存 -> 全量下载并缓存
    full = _fetch_full(symbol)
    if not full.empty:
        save_cache(symbol, full)
    return full


if __name__ == "__main__":
    # 自测：拉取恒生指数并打印缓存信息
    df = get_daily("^HSI")
    print(f"恒生指数: {len(df)} 行, 最新 {df.index[-1].date()}, "
          f"收盘 {df['Close'].iloc[-1]:.2f}")
    print("缓存文件:", _cache_path("^HSI"))
