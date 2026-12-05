import os
import json
import time
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf
import requests

# ========================================================
# JS STOCKPULSE 360 PRO - ALL NSE STOCKS (1 TO 4 DAYS SWING BOT)
# Coverage: Low-Price (₹15+) to High-Price Bluechips (160+ Liquid NSE Stocks)
# Strategy: Multi-Timeframe (Daily Trend + 1H SMC Sniper)
# Setups: Liquidity Sweep | Engulfing OB | FVG Retest | Fibo 61.8% |
#         EMA 9/15 Cross/Bounce | SR(10) Breakout | Supertrend & ADX
# ========================================================

BASE_DIR = Path(__file__).resolve().parent

TOKEN = os.getenv("TELEGRAM_TOKEN", "8851392127:AAED8fqkGcRk9NnqzFIxoNACHzIVI4gP8HY").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "8614440597").strip()

STATE_FILE = BASE_DIR / "stock_swing_state.json"
IST = timezone(timedelta(hours=5, minutes=30))

COOLDOWN_DAYS = 3          # Ek stock par 3 din tak repeat signal nahi aayega
MIN_STOCK_PRICE = 15.0     # ₹15 se neeche ke risky penny stocks filter
MAX_STOCK_PRICE = 60000.0  # Sabhi high-price stocks included

# A-to-Z NSE Stocks Universe (Low-Price Saste Stocks + Midcap + Smallcap + Nifty 100)
NSE_STOCKS = [
    # Low-Price & High-Volume Movers (₹15 - ₹350)
    "IDEA.NS", "YESBANK.NS", "SUZLON.NS", "VODAFONE.NS", "JPPOWER.NS", "RPOWER.NS",
    "SOUTHBANK.NS", "UCOBANK.NS", "IOB.NS", "CENTRALBK.NS", "MAHABANK.NS", "IDFCFIRSTB.NS",
    "NHPC.NS", "SJVN.NS", "NBCC.NS", "HUDCO.NS", "IRFC.NS", "RVNL.NS", "IRCON.NS",
    "RAILTEL.NS", "RITES.NS", "ENGINERSIN.NS", "GMRINFRA.NS", "NATIONALUM.NS", "SAIL.NS",
    "NMDC.NS", "HINDCOPPER.NS", "BHEL.NS", "BEL.NS", "GAIL.NS", "ONGC.NS", "IOC.NS",
    "BPCL.NS", "HPCL.NS", "PETRONET.NS", "PNB.NS", "BANKBARODA.NS", "CANBK.NS",
    "UNIONBANK.NS", "INDIANB.NS", "FEDERALBNK.NS", "RBLBANK.NS", "BANDHANBNK.NS",
    "MANAPPURAM.NS", "MOTHERSON.NS", "ASHOKLEY.NS", "TATASTEEL.NS", "TATAPOWER.NS",
    "ZOMATO.NS", "PAYTM.NS", "NYKAA.NS", "DELHIVERY.NS", "ETERNAL.NS", "SWIGGY.NS",
    "IEX.NS", "CDSL.NS", "BSE.NS", "MCX.NS", "ANGELONE.NS", "CAMS.NS",
    "HFCL.NS", "STLTECH.NS", "TEJASNET.NS", "ITI.NS", "TRIDENT.NS", "WELSPUNLIV.NS",
    "RENUKA.NS", "BALRAMCHIN.NS", "CHAMBLFERT.NS", "RCF.NS", "FACT.NS", "NFL.NS",
    "DEEPAKFERT.NS", "GNFC.NS", "GSFC.NS", "CASTROLIND.NS", "EXIDEIND.NS", "ARE&M.NS",
    "TATACHEM.NS", "BIOCON.NS", "LAURUSLABS.NS", "GRANULES.NS", "GLENMARK.NS",
    "AUROPHARMA.NS", "SYNGENE.NS", "FORTIS.NS", "MAXHEALTH.NS", "APOLLOHOSP.NS",

    # Nifty 50 & Heavyweight Bluechips (₹400 - ₹50,000+)
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "BHARTIARTL.NS",
    "SBIN.NS", "INFY.NS", "LICI.NS", "ITC.NS", "HINDUNILVR.NS", "LT.NS",
    "BAJFINANCE.NS", "BAJAJFINSV.NS", "HCLTECH.NS", "MARUTI.NS", "SUNPHARMA.NS",
    "ADANIENT.NS", "ADANIPORTS.NS", "ADANIPOWER.NS", "ADANIGREEN.NS", "ATGL.NS",
    "KOTAKBANK.NS", "AXISBANK.NS", "TITAN.NS", "ULTRACEMCO.NS", "TATAMOTORS.NS",
    "NTPC.NS", "POWERGRID.NS", "COALINDIA.NS", "ONGC.NS", "M&M.NS", "ASIANPAINT.NS",
    "WIPRO.NS", "TECHM.NS", "LTIM.NS", "PERSISTENT.NS", "COFORGE.NS", "MPHASIS.NS",
    "KPITTECH.NS", "TATAELXSI.NS", "HAL.NS", "MAZDOCK.NS", "COCHINSHIP.NS",
    "GRSE.NS", "BDL.NS", "SOLARINDS.NS", "SIEMENS.NS", "ABB.NS", "CGPOWER.NS",
    "CUMMINSIND.NS", "THERMAX.NS", "POLYCAB.NS", "HAVELLS.NS", "KEI.NS", "DIXON.NS",
    "VOLTAS.NS", "BLUESTARCO.NS", "TRENT.NS", "DMART.NS", "VBL.NS", "NESTLEIND.NS",
    "BRITANNIA.NS", "TATACONSUM.NS", "GODREJCP.NS", "DABUR.NS", "MARICO.NS",
    "COLPAL.NS", "PIDILITIND.NS", "BERGEPAINT.NS", "JSWSTEEL.NS", "HINDALCO.NS",
    "VEDL.NS", "JINDALSTEL.NS", "GRASIM.NS", "AMBUJACEM.NS", "SHREECEM.NS",
    "DLF.NS", "GODREJPROP.NS", "OBEROIRLTY.NS", "LODHA.NS", "PRESTIGE.NS",
    "INDIGO.NS", "IRCTC.NS", "CONCOR.NS", "EICHERMOT.NS", "BAJAJ-AUTO.NS",
    "HEROMOTOCO.NS", "TVSMOTOR.NS", "BHARATFORG.NS", "SONACOMS.NS", "TIINDIA.NS",
    "CIPLA.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS", "TORNTPHARM.NS",
    "ZYDUSLIFE.NS", "ALKEM.NS", "MANKIND.NS", "SBILIFE.NS", "HDFCLIFE.NS",
    "ICICIPRULI.NS", "ICICIGI.NS", "CHOLAFIN.NS", "SHRIRAMFIN.NS", "MUTHOOTFIN.NS",
    "PFC.NS", "RECLTD.NS", "IREDA.NS", "JIOFIN.NS", "MRF.NS", "BOSCHLTD.NS"
]

NSE_STOCKS = list(dict.fromkeys(NSE_STOCKS))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)


# ========================================================
# STATE & TELEGRAM HELPERS
# ========================================================

def now_ist():
    return datetime.now(IST)


def load_state():
    today_str = now_ist().strftime("%Y-%m-%d")
    default_state = {
        "date": today_str,
        "daily_count": 0,
        "cooldowns": {}
    }
    if not STATE_FILE.exists():
        return default_state
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if data.get("date") != today_str:
            data["date"] = today_str
            data["daily_count"] = 0
        data.setdefault("cooldowns", {})
        return data
    except Exception:
        return default_state


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def is_in_cooldown(state, symbol):
    last_ts = state["cooldowns"].get(symbol)
    if last_ts is None:
        return False
    return (time.time() - last_ts) < (COOLDOWN_DAYS * 86400)


def send_telegram(message):
    print(message)
    if not TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            json={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"},
            timeout=15
        )
        r.raise_for_status()
    except Exception as e:
        logging.error("Telegram error: %s", e)


# ========================================================
# INDICATORS: EMA 9/15/50 + SR(10) + MACD + SUPERTREND + ADX
# ========================================================

def compute_supertrend(df, period=10, multiplier=3.0):
    hl2 = (df["high"] + df["low"]) / 2.0
    atr = df["atr"]
    upper_basic = hl2 + (multiplier * atr)
    lower_basic = hl2 - (multiplier * atr)

    upper_band = upper_basic.copy()
    lower_band = lower_basic.copy()
    st_dir = pd.Series(1, index=df.index)

    for i in range(1, len(df)):
        if upper_basic.iloc[i] < upper_band.iloc[i - 1] or df["close"].iloc[i - 1] > upper_band.iloc[i - 1]:
            upper_band.iloc[i] = upper_basic.iloc[i]
        else:
            upper_band.iloc[i] = upper_band.iloc[i - 1]

        if lower_basic.iloc[i] > lower_band.iloc[i - 1] or df["close"].iloc[i - 1] < lower_band.iloc[i - 1]:
            lower_band.iloc[i] = lower_basic.iloc[i]
        else:
            lower_band.iloc[i] = lower_band.iloc[i - 1]

        if st_dir.iloc[i - 1] == 1:
            st_dir.iloc[i] = -1 if df["close"].iloc[i] < lower_band.iloc[i] else 1
        else:
            st_dir.iloc[i] = 1 if df["close"].iloc[i] > upper_band.iloc[i] else -1

    df["supertrend_dir"] = st_dir
    return df


def add_indicators(df):
    c = df["close"]

    df["ema9"] = c.ewm(span=9, adjust=False).mean()
    df["ema15"] = c.ewm(span=15, adjust=False).mean()
    df["ema50"] = c.ewm(span=50, adjust=False).mean()

    df["res_channel"] = df["high"].rolling(10).max().shift(1)
    df["sup_channel"] = df["low"].rolling(10).min().shift(1)

    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    df["macd"] = ema12 - ema26
    df["macd_sig"] = df["macd"].ewm(span=9, adjust=False).mean()

    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    prev_c = c.shift(1)
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_c).abs(),
        (df["low"] - prev_c).abs()
    ], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()

    df = compute_supertrend(df, period=10, multiplier=3.0)

    up = df["high"].diff()
    dn = -df["low"].diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / df["atr"].replace(0, np.nan)
    mdi = 100 * mdm.ewm(alpha=1 / 14, adjust=False).mean() / df["atr"].replace(0, np.nan)
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    df["adx"] = dx.ewm(alpha=1 / 14, adjust=False).mean()

    df["vol_ma"] = df["volume"].rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["vol_ma"].replace(0, np.nan)

    return df


# ========================================================
# PRO SMC DETECTORS (BULLISH 1-4 DAYS SWING SETUPS)
# ========================================================

def ema_9_15_crossed_bull(df, lookback=4):
    for i in range(1, lookback + 1):
        cur = df.iloc[-i]
        prev = df.iloc[-i - 1]
        if prev["ema9"] <= prev["ema15"] and cur["ema9"] > cur["ema15"]:
            return True
    return False


def detect_bull_liquidity_sweep(df):
    c1 = df.iloc[-1]
    c2 = df.iloc[-2]
    sup = c1["sup_channel"]
    return (
        ((c1["low"] < sup and c1["close"] > sup) or (c2["low"] < sup and c2["close"] > sup))
        and c1["close"] > c1["open"]
    )


def detect_bull_engulfing(df):
    c = df.iloc[-1]
    p = df.iloc[-2]
    p_body = abs(p["close"] - p["open"])
    c_body = abs(c["close"] - c["open"])
    if p_body <= 0:
        return False
    return (
        p["close"] < p["open"]
        and c["close"] > c["open"]
        and c["open"] <= p["close"]
        and c["close"] >= p["open"]
        and c_body >= (1.1 * p_body)
    )


def detect_bull_fvg_retest(df):
    c = df.iloc[-1]
    for idx in range(len(df) - 7, len(df) - 2):
        if idx < 2:
            continue
        c1_fvg = df.iloc[idx - 2]
        c3_fvg = df.iloc[idx]
        if c3_fvg["low"] > c1_fvg["high"]:
            gap_low = c1_fvg["high"]
            gap_high = c3_fvg["low"]
            if c["low"] <= gap_high and c["close"] > gap_low and c["close"] > c["open"]:
                return True
    return False


def detect_bull_fibo_pocket(df):
    recent = df.iloc[-25:-1]
    c = df.iloc[-1]
    swing_high = recent["high"].max()
    swing_low = recent["low"].min()
    swing_range = swing_high - swing_low
    if swing_range <= 0:
        return False
    fib_top = swing_high - (0.382 * swing_range)
    fib_bot = swing_high - (0.650 * swing_range)
    return (
        c["ema9"] > c["ema15"]
        and fib_bot <= c["low"] <= fib_top
        and c["close"] > c["open"]
        and c["close"] >= c["ema15"]
    )


def classify_stock_tier(price):
    if price < 150:
        return "Low-Price Stock (₹15–₹150)"
    elif price < 1000:
        return "Mid-Price Stock (₹150–₹1,000)"
    else:
        return "High-Price Bluechip (₹1,000+)"


# ========================================================
# BATCH DATA ENGINE & 1-4 DAYS SWING ANALYZER
# ========================================================

def download_batch_data(symbols, interval, period):
    try:
        raw = yf.download(
            tickers=symbols,
            interval=interval,
            period=period,
            group_by="ticker",
            auto_adjust=True,
            progress=False,
            threads=True
        )
        return raw
    except Exception as e:
        logging.error("Batch download error (%s): %s", interval, e)
        return None


def extract_symbol_df(batch_df, symbol, single_mode=False):
    try:
        if batch_df is None or batch_df.empty:
            return None
        if single_mode:
            df = batch_df.copy()
        else:
            if symbol not in batch_df.columns.get_level_values(0):
                return None
            df = batch_df[symbol].copy()
        df.columns = [str(c).lower() for c in df.columns]
        req = ["open", "high", "low", "close", "volume"]
        if not all(c in df.columns for c in req):
            return None
        df = df[req].dropna()
        if len(df) < 55:
            return None
        return df.reset_index(drop=True)
    except Exception:
        return None


def analyze_stock(symbol, df_1h, df_1d):
    df_1h = add_indicators(df_1h)
    df_1d = add_indicators(df_1d)

    c1h = df_1h.iloc[-1]
    p1h = df_1h.iloc[-2]
    c1d = df_1d.iloc[-1]

    req = ["ema9", "ema15", "ema50", "res_channel", "sup_channel", "macd", "macd_sig", "supertrend_dir", "rsi", "atr", "adx", "vol_ratio"]
    if any(pd.isna(c1h[k]) for k in req) or pd.isna(c1d["ema50"]) or pd.isna(c1d["supertrend_dir"]):
        return None

    entry = float(c1h["close"])
    if not (MIN_STOCK_PRICE <= entry <= MAX_STOCK_PRICE):
        return None

    daily_bullish = (c1d["close"] > c1d["ema50"]) or (c1d["supertrend_dir"] == 1)
    if not daily_bullish:
        return None

    c_range = c1h["high"] - c1h["low"]
    c_body = abs(c1h["close"] - c1h["open"])
    if c_range <= 0 or (c_body / c_range) < 0.35:
        return None
    if c_body > (2.0 * c1h["atr"]):
        return None

    ema_cross = ema_9_15_crossed_bull(df_1h, lookback=4) and (c1h["ema9"] > c1h["ema15"])
    sr_break = (c1h["close"] > c1h["res_channel"]) and (p1h["close"] <= p1h["res_channel"])
    ema_push = (c1h["ema9"] > c1h["ema15"]) and (c1h["close"] > c1h["ema9"]) and (p1h["close"] <= p1h["ema9"])

    bull_sweep = detect_bull_liquidity_sweep(df_1h)
    bull_engulf = detect_bull_engulfing(df_1h)
    bull_fvg = detect_bull_fvg_retest(df_1h)
    bull_fibo = detect_bull_fibo_pocket(df_1h)

    smc_trigger = bull_sweep or bull_engulf or bull_fvg or bull_fibo
    classic_trigger = ema_cross or sr_break or ema_push

    if not (smc_trigger or classic_trigger):
        return None

    macd_ok = (c1h["macd"] > c1h["macd_sig"]) or bull_sweep or bull_engulf
    trend_1h_ok = (c1h["supertrend_dir"] == 1) and (c1h["close"] > c1h["ema50"])
    adx_ok = c1h["adx"] >= 17.5
    vol_ok = c1h["vol_ratio"] >= 0.85

    if not (macd_ok and trend_1h_ok and adx_ok and vol_ok):
        return None
    if not (c1h["close"] > c1h["open"] and 45 <= c1h["rsi"] <= 72):
        return None

    setups = []
    score = 8.2
    if bull_sweep:
        setups.append("Liquidity Sweep")
        score += 0.6
    if bull_engulf:
        setups.append("SMC Engulfing OB")
        score += 0.5
    if bull_fvg:
        setups.append("FVG Retest")
        score += 0.5
    if bull_fibo:
        setups.append("Fibo 61.8% Pullback")
        score += 0.5
    if ema_cross or ema_push:
        setups.append("EMA 9/15 Cross")
        score += 0.3
    if sr_break:
        setups.append("SR(10) Breakout")
        score += 0.4

    if c1h["vol_ratio"] >= 1.4:
        setups.append(f"Volume Spike ({c1h['vol_ratio']:.1f}x)")
        score += 0.3
    if c1h["adx"] >= 23:
        score += 0.2

    accuracy = min(round(score, 1), 9.8)

    atr = float(c1h["atr"])
    sl_dist = max(1.6 * atr, entry * 0.015)
    t1_dist = max(2.2 * atr, entry * 0.025)
    t2_dist = max(3.8 * atr, entry * 0.045)
    t3_dist = max(5.5 * atr, entry * 0.070)

    sl = round(entry - sl_dist, 2)
    t1 = round(entry + t1_dist, 2)
    t2 = round(entry + t2_dist, 2)
    t3 = round(entry + t3_dist, 2)

    t1_pct = round(((t1 - entry) / entry) * 100, 1)
    t2_pct = round(((t2 - entry) / entry) * 100, 1)
    t3_pct = round(((t3 - entry) / entry) * 100, 1)
    sl_pct = round(((entry - sl) / entry) * 100, 1)

    clean_name = symbol.replace(".NS", "")
    return {
        "symbol": clean_name,
        "tier": classify_stock_tier(entry),
        "accuracy": accuracy,
        "entry": round(entry, 2),
        "t1": t1,
        "t1_pct": t1_pct,
        "t2": t2,
        "t2_pct": t2_pct,
        "t3": t3,
        "t3_pct": t3_pct,
        "sl": sl,
        "sl_pct": sl_pct,
        "setup_text": " + ".join(setups[:3]),
        "adx": round(float(c1h["adx"]), 1),
        "rsi": round(float(c1h["rsi"]), 1)
    }


# ========================================================
# MAIN SCANNER RUNNER (RUNS VIA GITHUB ACTIONS)
# ========================================================

def run_scanner():
    state = load_state()
    abhi = now_ist()
    time_str = abhi.strftime("%d %b %Y, %I:%M %p IST")

    logging.info("🚀 JS StockPulse 360 Pro Scan Started (%d NSE Stocks)...", len(NSE_STOCKS))

    chunk_size = 55
    signals_found = []

    for i in range(0, len(NSE_STOCKS), chunk_size):
        chunk = NSE_STOCKS[i:i + chunk_size]
        raw_1h = download_batch_data(chunk, interval="60m", period="30d")
        raw_1d = download_batch_data(chunk, interval="1d", period="6mo")

        single_mode = len(chunk) == 1
        for sym in chunk:
            if is_in_cooldown(state, sym):
                continue
            df_1h = extract_symbol_df(raw_1h, sym, single_mode=single_mode)
            df_1d = extract_symbol_df(raw_1d, sym, single_mode=single_mode)
            if df_1h is None or df_1d is None:
                continue

            res = analyze_stock(sym, df_1h, df_1d)
            if res:
                signals_found.append(res)

    signals_found.sort(key=lambda x: x["accuracy"], reverse=True)
    top_picks = signals_found[:4]

    for sig in top_picks:
        state["daily_count"] += 1
        state["cooldowns"][f"{sig['symbol']}.NS"] = time.time()

        msg = (
            f"📈 <b>JS STOCKPULSE 360 PRO — SWING BUY (1–4 DAYS)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🏢 Stock: <b>{sig['symbol']}</b> (NSE)\n"
            f"🏷️ Category: <i>{sig['tier']}</i>\n"
            f"⭐ Accuracy: <b>{sig['accuracy']}/10</b>\n"
            f"🎯 Buy Entry: <b>₹{sig['entry']:,.2f}</b>\n\n"
            f"⚡ <b>FAST TARGET 1 (1–2 Days): ₹{sig['t1']:,.2f} (+{sig['t1_pct']}%)</b>\n"
            f"✅ Target 2 (2–3 Days): <b>₹{sig['t2']:,.2f} (+{sig['t2_pct']}%)</b>\n"
            f"✅ Target 3 (3–4 Days): <b>₹{sig['t3']:,.2f} (+{sig['t3_pct']}%)</b>\n"
            f"🛡️ Stop-Loss: <b>₹{sig['sl']:,.2f} (-{sig['sl_pct']}%)</b>\n\n"
            f"📐 Setup: <i>{sig['setup_text']}</i>\n"
            f"📊 Confirm: <i>Daily + 1H Supertrend & EMA 50 | ADX {sig['adx']} | RSI {sig['rsi']}</i>\n"
            f"⏰ Time: <b>{time_str}</b>\n"
            f"💡 <i>Delivery / CNC mein buy karein — Target 1 hit hote hi profit book karein!</i>"
        )
        send_telegram(msg)
        time.sleep(1.2)

    save_state(state)
    logging.info("✅ Scan Complete! %d Top Swing Stocks Telegram par bheje gaye.", len(top_picks))


if __name__ == "__main__":
    run_scanner()
