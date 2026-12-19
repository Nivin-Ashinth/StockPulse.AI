import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import yfinance as yf
from app.core.cache import cache_client
from app.services.providers.base import FundamentalData, MarketDataProvider, OHLCVBar, QuoteData

logger = logging.getLogger("stockpulse.providers.yfinance")

PERIOD_TO_YF = {
    "intraday": ("1d", "5m"),
    "1D": ("5d", "15m"),
    "5D": ("5d", "30m"),
    "1M": ("1mo", "1d"),
    "3M": ("3mo", "1d"),
    "6M": ("6mo", "1d"),
    "1Y": ("1y", "1d"),
    "5Y": ("5y", "1wk"),
}


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if f != f:  # NaN check
            return None
        return f
    except Exception:
        return None


class YFinanceProvider(MarketDataProvider):
    name = "Yahoo Finance (yfinance)"

    def get_quote(self, symbol: str) -> Optional[QuoteData]:
        cache_key = f"yf:quote:{symbol}"
        cached = cache_client.get_json(cache_key)
        if cached:
            cached["timestamp"] = datetime.fromisoformat(cached["timestamp"])
            return QuoteData(**cached)

        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="5d", interval="1d", auto_adjust=False)
            if hist is None or hist.empty:
                return None

            closes = hist["Close"].dropna()
            if closes.empty:
                return None
            current_price = float(closes.iloc[-1])
            previous_close = float(closes.iloc[-2]) if len(closes) >= 2 else float(hist["Open"].iloc[-1])
            latest_bar = hist.iloc[-1]

            info: Dict[str, Any] = {}
            try:
                info = ticker.info or {}
            except Exception:
                info = {}

            fast_info = {}
            try:
                fi = ticker.fast_info
                if fi:
                    fast_info = dict(fi)
            except Exception:
                fast_info = {}

            exch = "NSE" if symbol.endswith(".NS") else "BSE" if symbol.endswith(".BO") else str(info.get("exchange", "NASDAQ"))
            if exch in ("NMS", "NGM", "NCM"):
                exch = "NASDAQ"
            elif exch in ("NYQ",):
                exch = "NYSE"

            avg_vol = _safe_float(info.get("averageVolume"))
            if avg_vol is None and len(hist["Volume"]) > 1:
                avg_vol = float(hist["Volume"].mean())

            quote = QuoteData(
                symbol=symbol,
                exchange=exch,
                company_name=info.get("longName") or info.get("shortName"),
                current_price=round(_safe_float(fast_info.get("lastPrice")) or current_price, 4),
                previous_close=round(_safe_float(fast_info.get("previousClose")) or previous_close, 4),
                day_high=_safe_float(latest_bar.get("High")),
                day_low=_safe_float(latest_bar.get("Low")),
                week_52_high=_safe_float(info.get("fiftyTwoWeekHigh") or fast_info.get("yearHigh")),
                week_52_low=_safe_float(info.get("fiftyTwoWeekLow") or fast_info.get("yearLow")),
                volume=float(_safe_float(latest_bar.get("Volume")) or 0.0),
                avg_volume=avg_vol,
                market_cap=_safe_float(info.get("marketCap") or fast_info.get("marketCap")),
                sector=info.get("sector"),
                industry=info.get("industry"),
                currency=str(info.get("currency") or ("INR" if symbol.endswith((".NS", ".BO")) else "USD")),
                data_mode="delayed",
                data_source=self.name,
                timestamp=datetime.now(timezone.utc),
            )
            cache_client.set_json(cache_key, {**quote.__dict__, "timestamp": quote.timestamp.isoformat()}, ttl_seconds=90)
            return quote
        except Exception as exc:
            logger.warning("yfinance quote failed for %s: %s", symbol, exc)
            return None

    def get_history(self, symbol: str, period: str = "3M", interval: str = "1d") -> List[OHLCVBar]:
        yf_period, yf_interval = PERIOD_TO_YF.get(period, (period.lower(), interval))
        cache_key = f"yf:hist:{symbol}:{yf_period}:{yf_interval}"
        cached = cache_client.get_json(cache_key)
        if cached:
            return [
                OHLCVBar(
                    timestamp=datetime.fromisoformat(b["timestamp"]),
                    open=b["open"],
                    high=b["high"],
                    low=b["low"],
                    close=b["close"],
                    volume=b["volume"],
                )
                for b in cached
            ]

        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=yf_period, interval=yf_interval, auto_adjust=False)
            if df is None or df.empty:
                return []
            bars: List[OHLCVBar] = []
            for idx, row in df.iterrows():
                c = _safe_float(row.get("Close"))
                o = _safe_float(row.get("Open"))
                h = _safe_float(row.get("High"))
                l = _safe_float(row.get("Low"))
                if c is None or o is None or h is None or l is None:
                    continue
                ts = idx.to_pydatetime()
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                bars.append(
                    OHLCVBar(
                        timestamp=ts,
                        open=round(o, 4),
                        high=round(h, 4),
                        low=round(l, 4),
                        close=round(c, 4),
                        volume=float(_safe_float(row.get("Volume")) or 0.0),
                    )
                )
            cache_client.set_json(
                cache_key,
                [{**b.__dict__, "timestamp": b.timestamp.isoformat()} for b in bars],
                ttl_seconds=180,
            )
            return bars
        except Exception as exc:
            logger.warning("yfinance history failed for %s: %s", symbol, exc)
            return []

    def get_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        cache_key = f"yf:fund:{symbol}"
        cached = cache_client.get_json(cache_key)
        if cached:
            return FundamentalData(**cached)

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info or {}
            if not info:
                return None

            quarterly_comp: List[Dict[str, Any]] = []
            try:
                q_inc = ticker.quarterly_income_stmt
                if q_inc is not None and not q_inc.empty:
                    for col in list(q_inc.columns)[:4]:
                        rev = _safe_float(q_inc.loc["Total Revenue", col]) if "Total Revenue" in q_inc.index else None
                        ni = _safe_float(q_inc.loc["Net Income", col]) if "Net Income" in q_inc.index else None
                        ebitda = _safe_float(q_inc.loc["EBITDA", col]) if "EBITDA" in q_inc.index else None
                        quarterly_comp.append({
                            "period": col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col),
                            "revenue": rev,
                            "net_profit": ni,
                            "ebitda": ebitda,
                        })
            except Exception:
                pass

            dte = _safe_float(info.get("debtToEquity"))
            if dte is not None and dte > 10:
                dte = round(dte / 100.0, 3)

            roe = _safe_float(info.get("returnOnEquity"))
            if roe is not None and abs(roe) <= 2:
                roe = round(roe * 100.0, 2)

            op_m = _safe_float(info.get("operatingMargins"))
            if op_m is not None and abs(op_m) <= 2:
                op_m = round(op_m * 100.0, 2)

            prof_m = _safe_float(info.get("profitMargins"))
            if prof_m is not None and abs(prof_m) <= 2:
                prof_m = round(prof_m * 100.0, 2)

            div_y = _safe_float(info.get("dividendYield"))
            if div_y is not None and div_y < 1:
                div_y = round(div_y * 100.0, 2)

            fund = FundamentalData(
                symbol=symbol,
                period_label="TTM / Latest Reported",
                revenue=_safe_float(info.get("totalRevenue")),
                net_profit=_safe_float(info.get("netIncomeToCommon")),
                ebitda=_safe_float(info.get("ebitda")),
                eps=_safe_float(info.get("trailingEps")),
                pe_ratio=_safe_float(info.get("trailingPE")),
                pb_ratio=_safe_float(info.get("priceToBook")),
                roe=roe,
                roce=None,  # Yahoo Finance does not directly provide ROCE; do not fabricate
                debt_to_equity=dte,
                operating_margin=op_m,
                profit_margin=prof_m,
                dividend_yield=div_y,
                quarterly_comparison=quarterly_comp,
                source=self.name,
                data_mode="historical",
            )
            cache_client.set_json(cache_key, fund.__dict__, ttl_seconds=1800)
            return fund
        except Exception as exc:
            logger.warning("yfinance fundamentals failed for %s: %s", symbol, exc)
            return None

    def get_institutional(self, symbol: str) -> Optional[Dict[str, Any]]:
        cache_key = f"yf:inst:{symbol}"
        cached = cache_client.get_json(cache_key)
        if cached:
            return cached

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info or {}
            inst_pct = _safe_float(info.get("heldPercentInstitutions"))
            insider_pct = _safe_float(info.get("heldPercentInsiders"))
            if inst_pct is not None and inst_pct <= 1.0:
                inst_pct = round(inst_pct * 100.0, 2)
            if insider_pct is not None and insider_pct <= 1.0:
                insider_pct = round(insider_pct * 100.0, 2)

            top_holders: List[Dict[str, Any]] = []
            try:
                mh = ticker.institutional_holders
                if mh is not None and not mh.empty:
                    for _, row in mh.head(5).iterrows():
                        top_holders.append({
                            "holder": str(row.get("Holder", "Institutional Holder")),
                            "shares": _safe_float(row.get("Shares")),
                            "pct_held": _safe_float(row.get("pctHeld")),
                            "date_reported": str(row.get("Date Reported", "")),
                        })
            except Exception:
                pass

            insider_tx: List[Dict[str, Any]] = []
            try:
                it = ticker.insider_transactions
                if it is not None and not it.empty:
                    for _, row in it.head(5).iterrows():
                        insider_tx.append({
                            "insider": str(row.get("Insider", "Unknown")),
                            "relation": str(row.get("Position", "")),
                            "shares": _safe_float(row.get("Shares")),
                            "transaction": str(row.get("Text", "")),
                            "date": str(row.get("Start Date", "")),
                        })
            except Exception:
                pass

            if inst_pct is None and insider_pct is None and not top_holders and not insider_tx:
                return None

            result = {
                "reporting_date": top_holders[0]["date_reported"] if top_holders and top_holders[0].get("date_reported") else "Latest Reported Filing",
                "data_frequency": "Quarterly / Delayed Filing",
                "institutional_ownership_pct": inst_pct,
                "promoter_or_insider_pct": insider_pct,
                "top_holders": top_holders,
                "insider_transactions": insider_tx,
                "source": self.name,
                "note": "Institutional ownership reflects delayed quarterly/exchange disclosures, not real-time intraday trading flows.",
            }
            cache_client.set_json(cache_key, result, ttl_seconds=3600)
            return result
        except Exception as exc:
            logger.warning("yfinance institutional failed for %s: %s", symbol, exc)
            return None
