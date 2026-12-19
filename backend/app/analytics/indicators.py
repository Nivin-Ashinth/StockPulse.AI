from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import ta


def _num(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return round(f, 4)
    except Exception:
        return None


def compute_technical_indicators(bars: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate RSI, MACD, SMA(20/50/200), EMA(20), Bollinger Bands, VWAP, ATR,
    relative volume, historical volatility, support/resistance, and technical observations.
    """
    if not bars or len(bars) < 5:
        return {
            "insufficient_data": True,
            "observations": ["Insufficient historical price bars to compute full technical indicator suite."],
        }

    df = pd.DataFrame(bars)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close", "high", "low"]).reset_index(drop=True)
    if len(df) < 5:
        return {"insufficient_data": True, "observations": ["Insufficient valid OHLCV rows."]}

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"].fillna(0.0)

    rsi_series = ta.momentum.RSIIndicator(close=close, window=min(14, len(df))).rsi()
    macd_ind = ta.trend.MACD(close=close)
    sma_20 = close.rolling(window=min(20, len(df))).mean()
    sma_50 = close.rolling(window=min(50, len(df))).mean() if len(df) >= 20 else pd.Series([np.nan] * len(df))
    sma_200 = close.rolling(window=min(200, len(df))).mean() if len(df) >= 60 else pd.Series([np.nan] * len(df))
    ema_20 = ta.trend.EMAIndicator(close=close, window=min(20, len(df))).ema_indicator()

    bb = ta.volatility.BollingerBands(close=close, window=min(20, len(df)), window_dev=2)
    atr = ta.volatility.AverageTrueRange(high=high, low=low, close=close, window=min(14, len(df))).average_true_range()

    typical_price = (high + low + close) / 3.0
    cum_vol = volume.tail(20).sum()
    vwap = float((typical_price.tail(20) * volume.tail(20)).sum() / cum_vol) if cum_vol > 0 else float(typical_price.iloc[-1])

    avg_vol_20 = float(volume.iloc[:-1].tail(20).mean()) if len(df) > 1 else float(volume.mean())
    rel_vol = float(volume.iloc[-1] / avg_vol_20) if avg_vol_20 > 0 else 1.0

    log_ret = np.log(close / close.shift(1)).dropna()
    hist_vol = float(log_ret.tail(20).std() * np.sqrt(252) * 100.0) if len(log_ret) >= 5 else None

    recent_window = df.tail(min(30, len(df)))
    support = float(recent_window["low"].min())
    resistance = float(recent_window["high"].max())

    latest_close = float(close.iloc[-1])
    prev_close = float(close.iloc[-2]) if len(close) >= 2 else latest_close
    latest_rsi = _num(rsi_series.iloc[-1])
    latest_macd = _num(macd_ind.macd().iloc[-1])
    latest_macd_sig = _num(macd_ind.macd_signal().iloc[-1])
    latest_macd_hist = _num(macd_ind.macd_diff().iloc[-1])
    latest_sma20 = _num(sma_20.iloc[-1])
    latest_sma50 = _num(sma_50.iloc[-1])
    latest_sma200 = _num(sma_200.iloc[-1])
    latest_ema20 = _num(ema_20.iloc[-1])
    latest_bb_upper = _num(bb.bollinger_hband().iloc[-1])
    latest_bb_lower = _num(bb.bollinger_lband().iloc[-1])
    latest_atr = _num(atr.iloc[-1])

    signals: Dict[str, Any] = {
        "breakout": False,
        "breakdown": False,
        "overbought": bool(latest_rsi is not None and latest_rsi >= 70),
        "oversold": bool(latest_rsi is not None and latest_rsi <= 30),
        "unusual_volume": rel_vol >= 2.0,
        "momentum_bias": "Neutral",
    }

    observations: List[str] = []
    if latest_rsi is not None:
        if latest_rsi >= 70:
            observations.append(f"RSI(14) at {latest_rsi:.1f} indicates overbought momentum conditions.")
        elif latest_rsi <= 30:
            observations.append(f"RSI(14) at {latest_rsi:.1f} indicates oversold momentum conditions.")
        else:
            observations.append(f"RSI(14) is neutral at {latest_rsi:.1f}.")

    if latest_macd is not None and latest_macd_sig is not None:
        if latest_macd > latest_macd_sig:
            signals["momentum_bias"] = "Bullish"
            observations.append("MACD line is above its signal line, reflecting positive short-term trend momentum.")
        else:
            signals["momentum_bias"] = "Bearish"
            observations.append("MACD line is below its signal line, reflecting cautious or negative momentum.")

    if len(df) >= 10:
        prior_res = float(df.iloc[-21:-1]["high"].max()) if len(df) > 21 else float(df.iloc[:-1]["high"].max())
        prior_sup = float(df.iloc[-21:-1]["low"].min()) if len(df) > 21 else float(df.iloc[:-1]["low"].min())
        if latest_close > prior_res and prev_close <= prior_res:
            signals["breakout"] = True
            observations.append(f"Price broke above prior 20-bar resistance ({prior_res:.2f}).")
        elif latest_close < prior_sup and prev_close >= prior_sup:
            signals["breakdown"] = True
            observations.append(f"Price broke below prior 20-bar support ({prior_sup:.2f}).")

    if latest_sma20 is not None:
        rel = "above" if latest_close >= latest_sma20 else "below"
        observations.append(f"Price ({latest_close:.2f}) is trading {rel} SMA-20 ({latest_sma20:.2f}).")

    if rel_vol >= 2.0:
        observations.append(f"Relative volume surged to {rel_vol:.2f}x the 20-session average.")

    observations.append("Note: Technical indicators describe price/volume structure and do not independently prove fundamental causation.")

    return {
        "insufficient_data": False,
        "latest_close": round(latest_close, 2),
        "rsi_14": latest_rsi,
        "macd": latest_macd,
        "macd_signal": latest_macd_sig,
        "macd_hist": latest_macd_hist,
        "sma_20": latest_sma20,
        "sma_50": latest_sma50,
        "sma_200": latest_sma200,
        "ema_20": latest_ema20,
        "bb_upper": latest_bb_upper,
        "bb_lower": latest_bb_lower,
        "vwap": _num(vwap),
        "atr_14": latest_atr,
        "relative_volume": round(rel_vol, 2),
        "historical_volatility": _num(hist_vol),
        "support_level": round(support, 2),
        "resistance_level": round(resistance, 2),
        "signals": signals,
        "observations": observations,
    }
