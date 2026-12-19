from datetime import datetime, timedelta, timezone
import hashlib
import math
from sqlalchemy.orm import Session
from app.core.security import hash_password
from app.models.entities import (
    AgentExecution,
    AgentReport,
    Company,
    CompanyFundamental,
    DetectedMovement,
    InstitutionalActivity,
    Investigation,
    InvestigationEvidence,
    MacroeconomicEvent,
    MarketIndex,
    NewsArticle,
    NewsSentiment,
    Notification,
    Sector,
    SectorPerformance,
    Stock,
    StockPrice,
    TechnicalIndicator,
    User,
    UserAlert,
    Watchlist,
)
from app.services.embedding_service import compute_text_embedding

SEED_SECTORS = [
    ("Energy", "^CNXENERGY", "Oil, gas, refining, petrochemicals, and integrated energy conglomerates."),
    ("Financial Services", "^NSEBANK", "Commercial banks, NBFCs, insurance, and capital markets."),
    ("Information Technology", "^CNXIT", "Enterprise IT services, digital engineering, and cloud consulting."),
    ("Automobiles", "^CNXAUTO", "Passenger vehicles, commercial vehicles, EVs, and auto components."),
    ("Healthcare & Pharma", "^CNXPHARMA", "Pharmaceuticals, specialty generics, hospitals, and diagnostics."),
    ("Technology", "^IXIC", "US global software, semiconductors, cloud platforms, and consumer tech."),
]

SEED_COMPANIES = [
    # (symbol, exchange, name, ticker_root, sector_name, industry, country, currency, base_price, prev_close, volume, avg_vol, mcap_cr_or_usd)
    ("RELIANCE.NS", "NSE", "Reliance Industries Limited", "RELIANCE", "Energy", "Oil & Gas Refining & Marketing", "India", "INR", 1318.40, 1253.20, 18450000, 8200000, 17840000000000.0),
    ("TCS.NS", "NSE", "Tata Consultancy Services Limited", "TCS", "Information Technology", "IT Consulting & Services", "India", "INR", 4125.60, 4088.10, 2410000, 2100000, 14920000000000.0),
    ("HDFCBANK.NS", "NSE", "HDFC Bank Limited", "HDFCBANK", "Financial Services", "Private Sector Banking", "India", "INR", 1742.30, 1719.40, 14200000, 13100000, 13260000000000.0),
    ("ICICIBANK.NS", "NSE", "ICICI Bank Limited", "ICICIBANK", "Financial Services", "Private Sector Banking", "India", "INR", 1304.80, 1288.20, 11800000, 10200000, 9180000000000.0),
    ("INFY.NS", "NSE", "Infosys Limited", "INFY", "Information Technology", "IT Consulting & Services", "India", "INR", 1846.50, 1918.40, 14950000, 6400000, 7660000000000.0),
    ("TATAMOTORS.NS", "NSE", "Tata Motors Limited", "TATAMOTORS", "Automobiles", "Automobiles & EVs", "India", "INR", 792.40, 826.90, 22400000, 10800000, 2910000000000.0),
    ("ONGC.NS", "NSE", "Oil and Natural Gas Corporation Limited", "ONGC", "Energy", "Oil & Gas Exploration & Production", "India", "INR", 268.90, 259.60, 19600000, 12500000, 3380000000000.0),
    ("BPCL.NS", "NSE", "Bharat Petroleum Corporation Limited", "BPCL", "Energy", "Oil & Gas Refining & Marketing", "India", "INR", 312.75, 303.40, 11200000, 7600000, 1350000000000.0),
    ("SBIN.NS", "NSE", "State Bank of India", "SBIN", "Financial Services", "Public Sector Banking", "India", "INR", 834.10, 821.75, 16500000, 14300000, 7440000000000.0),
    ("MARUTI.NS", "NSE", "Maruti Suzuki India Limited", "MARUTI", "Automobiles", "Passenger Vehicles", "India", "INR", 11680.00, 11590.00, 480000, 420000, 3670000000000.0),
    ("SUNPHARMA.NS", "NSE", "Sun Pharmaceutical Industries Limited", "SUNPHARMA", "Healthcare & Pharma", "Specialty Pharmaceuticals", "India", "INR", 1812.40, 1794.00, 2300000, 2150000, 4340000000000.0),
    ("RELIANCE.BO", "BSE", "Reliance Industries Limited (BSE)", "RELIANCE_BO", "Energy", "Oil & Gas Refining & Marketing", "India", "INR", 1317.90, 1253.00, 1420000, 710000, 17830000000000.0),
    ("AAPL", "NASDAQ", "Apple Inc.", "AAPL", "Technology", "Consumer Hardware & Ecosystem", "United States", "USD", 246.80, 243.10, 46200000, 41000000, 3720000000000.0),
    ("NVDA", "NASDAQ", "NVIDIA Corporation", "NVDA", "Technology", "Semiconductors & AI Compute", "United States", "USD", 138.45, 132.20, 285000000, 195000000, 3390000000000.0),
    ("MSFT", "NASDAQ", "Microsoft Corporation", "MSFT", "Technology", "Enterprise Software & Cloud", "United States", "USD", 446.20, 441.50, 21500000, 19800000, 3310000000000.0),
    ("JPM", "NYSE", "JPMorgan Chase & Co.", "JPM", "Financial Services", "Diversified Banking", "United States", "USD", 241.30, 238.90, 9200000, 8600000, 681000000000.0),
]

SEED_INDICES = [
    ("^NSEI", "NIFTY 50", "India", 24685.40, 24512.10),
    ("^BSESN", "SENSEX", "India", 81492.75, 80948.30),
    ("^NSEBANK", "BANK NIFTY", "India", 52840.20, 52390.50),
    ("^INDIAVIX", "INDIA VIX", "India", 13.82, 14.45),
    ("^CNXIT", "NIFTY IT", "India", 43610.80, 44120.15),
    ("^CNXAUTO", "NIFTY AUTO", "India", 23490.60, 23765.40),
    ("^CNXENERGY", "NIFTY ENERGY", "India", 38420.15, 37510.80),
    ("^GSPC", "S&P 500", "United States", 6051.20, 6018.40),
    ("^IXIC", "NASDAQ Composite", "United States", 19895.30, 19710.10),
]


def seed_database(db: Session) -> None:
    now = datetime.now(timezone.utc)

    # 1. Demo Analyst User
    demo_user = db.query(User).filter(User.email == "analyst@stockpulse.ai").first()
    if not demo_user:
        demo_user = User(
            email="analyst@stockpulse.ai",
            full_name="Arjun Mehta (Senior Analyst)",
            hashed_password=hash_password("StockPulse@2026"),
            role="admin",
            theme_preference="dark",
            default_exchange="NSE",
            movement_threshold_pct=3.0,
            volume_multiplier_threshold=2.0,
        )
        db.add(demo_user)
        db.flush()

    # 2. Sectors
    sector_map = {}
    for name, benchmark, desc in SEED_SECTORS:
        sec = db.query(Sector).filter(Sector.name == name).first()
        if not sec:
            sec = Sector(name=name, benchmark_index=benchmark, description=desc)
            db.add(sec)
            db.flush()
        sector_map[name] = sec

        if not db.query(SectorPerformance).filter(SectorPerformance.sector_id == sec.id).first():
            day_pct = {"Energy": 2.42, "Financial Services": 0.94, "Information Technology": -1.15, "Automobiles": -1.16, "Healthcare & Pharma": 0.78, "Technology": 1.38}.get(name, 0.5)
            db.add(SectorPerformance(
                sector_id=sec.id,
                benchmark_symbol=benchmark,
                day_change_pct=day_pct,
                week_change_pct=round(day_pct * 1.8, 2),
                month_change_pct=round(day_pct * 3.1 + 1.2, 2),
                advancers=8 if day_pct > 0 else 3,
                decliners=2 if day_pct > 0 else 7,
                notes="Seeded baseline sector snapshot; refreshed automatically during live scans.",
            ))

    # 3. Companies, Stocks, Price History, Fundamentals, Institutional
    stock_map = {}
    for sym, exch, name, root, sec_name, ind, country, curr, price, prev, vol, avg_vol, mcap in SEED_COMPANIES:
        comp = db.query(Company).filter(Company.ticker_root == root).first()
        if not comp:
            comp = Company(
                name=name,
                ticker_root=root,
                sector_id=sector_map[sec_name].id,
                sector_name=sec_name,
                industry=ind,
                country=country,
                currency=curr,
                description=f"{name} operates in the {ind} segment within the {sec_name} sector.",
            )
            db.add(comp)
            db.flush()

        stock = db.query(Stock).filter(Stock.symbol == sym).first()
        if not stock:
            stock = Stock(
                symbol=sym,
                exchange=exch,
                company_id=comp.id,
                current_price=price,
                previous_close=prev,
                day_high=round(max(price, prev) * 1.012, 2),
                day_low=round(min(price, prev) * 0.988, 2),
                week_52_high=round(price * 1.18, 2),
                week_52_low=round(price * 0.78, 2),
                volume=float(vol),
                avg_volume=float(avg_vol),
                market_cap=mcap,
                data_mode="demo",
                data_source="StockPulse Seed Baseline",
                last_updated=now,
            )
            db.add(stock)
            db.flush()

            # 90-day synthetic historical baseline so technical charts work immediately offline
            for d in range(90, 0, -1):
                ts = now - timedelta(days=d)
                wave = math.sin(d * 0.18) * 0.025 + math.cos(d * 0.07) * 0.015
                trend = (90 - d) * ((price - prev * 0.92) / 90.0)
                base_c = round(max(10.0, prev * 0.92 + trend + prev * wave), 2)
                if d == 1:
                    base_c = prev
                o = round(base_c * (1 - 0.004 * math.sin(d)), 2)
                h = round(max(o, base_c) * 1.011, 2)
                l = round(min(o, base_c) * 0.989, 2)
                v = float(avg_vol * (0.85 + 0.35 * abs(math.sin(d * 0.5))))
                db.add(StockPrice(stock_id=stock.id, timestamp=ts, interval="1d", open=o, high=h, low=l, close=base_c, volume=v, source="seed_demo"))

            # Latest bar
            db.add(StockPrice(
                stock_id=stock.id,
                timestamp=now,
                interval="1d",
                open=round(prev * 1.003, 2),
                high=stock.day_high,
                low=stock.day_low,
                close=price,
                volume=float(vol),
                source="seed_demo",
            ))

            # Fundamentals baseline
            db.add(CompanyFundamental(
                company_id=comp.id,
                period_label="TTM / Latest Quarter (Demo Baseline)",
                fiscal_date=now - timedelta(days=45),
                revenue=round(mcap * 0.42, 2),
                net_profit=round(mcap * 0.048, 2),
                ebitda=round(mcap * 0.089, 2),
                eps=round(price / 24.5, 2),
                pe_ratio=24.5 if sec_name != "Technology" else 31.2,
                pb_ratio=3.8,
                roe=16.4,
                roce=14.9,
                debt_to_equity=0.42 if sec_name != "Financial Services" else 1.85,
                operating_margin=19.8,
                profit_margin=11.4,
                dividend_yield=1.15,
                source="seed_demo",
            ))

            # Institutional activity baseline (explicitly labeled Quarterly)
            db.add(InstitutionalActivity(
                stock_id=stock.id,
                reporting_date=(now - timedelta(days=45)).strftime("%Y-%m-%d"),
                data_frequency="Quarterly",
                fii_holding_pct=21.4,
                dii_holding_pct=16.8,
                mutual_fund_pct=9.4,
                promoter_holding_pct=50.3 if country == "India" else 0.0,
                promoter_pledge_pct=0.0,
                institutional_ownership_pct=38.2 if country == "India" else 68.5,
                recent_bulk_block_deals=[],
                insider_transactions=[],
                source="Exchange Quarterly Filing Baseline (Demo)",
            ))

        stock_map[sym] = stock

    # 4. Market Indices
    for sym, name, region, val, prev in SEED_INDICES:
        if not db.query(MarketIndex).filter(MarketIndex.symbol == sym).first():
            chg = round(val - prev, 2)
            chg_pct = round((chg / prev) * 100.0, 2)
            db.add(MarketIndex(
                symbol=sym,
                name=name,
                region=region,
                value=val,
                previous_close=prev,
                change=chg,
                change_pct=chg_pct,
                data_mode="demo",
                source="StockPulse Seed Baseline",
                last_updated=now,
            ))

    # 5. Macroeconomic Events (clearly tagged demo baseline; live RSS/FRED replaces when available)
    if db.query(MacroeconomicEvent).count() == 0:
        macro_seed = [
            ("Brent Crude Oil Volatility Impacts Refining Margins", "Commodities", "Global", "$74.80/bbl (+1.9%)", "Mixed", "Crude oil price movements directly influence upstream realizations and downstream refining margins across energy stocks.", "EIA / Market Summary", "https://www.eia.gov/", True),
            ("RBI Monetary Policy Stance Holds Repo Rate Steady", "Central Bank", "India", "6.50% Repo Rate", "Neutral", "RBI maintained policy continuity while highlighting domestic liquidity management and core inflation moderation.", "Reserve Bank of India", "https://www.rbi.org.in/", True),
            ("US Treasury 10Y Yield Moderates Ahead of Fed Commentary", "Interest Rates", "United States", "4.24% (-4 bps)", "Positive", "Lower US yields ease foreign institutional outflow pressure on emerging market equities and support growth multiples.", "FRED / US Treasury", "https://fred.stlouisfed.org/", True),
        ]
        for title, cat, reg, val, imp, summ, src, url, is_demo in macro_seed:
            db.add(MacroeconomicEvent(
                title=title, category=cat, region=reg, indicator_value=val,
                impact_direction=imp, summary=summ, source=src, source_url=url,
                event_date=now - timedelta(hours=6), is_demo_data=is_demo,
            ))

    # 6. Watchlist & Alerts for Demo User
    for sym in ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "TATAMOTORS.NS", "NVDA"]:
        if not db.query(Watchlist).filter(Watchlist.user_id == demo_user.id, Watchlist.symbol == sym).first():
            db.add(Watchlist(user_id=demo_user.id, symbol=sym, notes="Core market tracker"))

    if db.query(UserAlert).filter(UserAlert.user_id == demo_user.id).count() == 0:
        db.add(UserAlert(user_id=demo_user.id, symbol="RELIANCE.NS", alert_type="pct_move", threshold_value=3.0))
        db.add(UserAlert(user_id=demo_user.id, symbol="INFY.NS", alert_type="volume_spike", threshold_value=2.0))
        db.add(UserAlert(user_id=demo_user.id, symbol="TATAMOTORS.NS", alert_type="pct_move", threshold_value=3.0))

    # 7. Seed one clearly labeled demo News + Investigation so historical views are immediately rich
    if db.query(NewsArticle).count() == 0:
        seed_news = [
            ("https://example.com/demo/reliance-refining-expansion", "Reliance Industries advances new energy & petrochemical margin outlook amid strong refining spreads", "Demo Market Wire (Synthetic)", "RELIANCE.NS", "Energy", "corporate_strategy", 0.91, "Very Positive", 0.78, 0.86, "company_specific", "Bullish", "Bullish", "Demo article illustrating how positive refining margin commentary aligns with upward price action."),
            ("https://example.com/demo/infosys-guidance-caution", "IT sector faces cautious discretionary enterprise spend outlook from US BFSI clients", "Demo Tech Wire (Synthetic)", "INFY.NS", "Information Technology", "sector_outlook", 0.84, "Negative", -0.58, 0.81, "sector_specific", "Bearish", "Neutral", "Demo article illustrating sector-wide headwind weighing on IT exporters."),
            ("https://example.com/demo/tatamotors-ev-margin-pressure", "Auto sector tracks European luxury demand softness and EV incentive adjustments", "Demo Auto Dispatch (Synthetic)", "TATAMOTORS.NS", "Automobiles", "demand_update", 0.82, "Negative", -0.52, 0.79, "company_specific", "Bearish", "Neutral", "Demo article highlighting international demand headwinds impacting auto valuations."),
        ]
        for url, headline, pub, sym, sec, cat, rel, cls, score, conf, scope, st_imp, lt_imp, expl in seed_news:
            chash = hashlib.sha256(headline.encode()).hexdigest()
            art = NewsArticle(
                url=url,
                content_hash=chash,
                headline=headline,
                summary=expl,
                publisher=pub,
                published_at=now - timedelta(hours=3),
                related_symbol=sym,
                sector_name=sec,
                category=cat,
                relevance_score=rel,
                is_full_text_available=False,
                is_demo_data=True,
                embedding=compute_text_embedding(f"{headline}. {expl}"),
            )
            db.add(art)
            db.flush()
            db.add(NewsSentiment(
                article_id=art.id,
                classification=cls,
                sentiment_score=score,
                confidence_score=conf,
                scope=scope,
                short_term_impact=st_imp,
                long_term_impact=lt_imp,
                explanation=expl,
                analyzer_method="seed_demo_baseline",
            ))

    if db.query(Notification).count() == 0:
        db.add(Notification(
            user_id=demo_user.id,
            symbol="RELIANCE.NS",
            title="Movement Monitor Ready",
            message="StockPulse AI initialized. Click 'Investigate Price Movement' on any stock or run a live scan to trigger the 10-agent LangGraph pipeline.",
            severity="info",
        ))

    db.commit()
