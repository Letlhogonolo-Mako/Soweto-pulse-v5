import os, requests, telebot
from datetime import datetime
import pytz

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
SA_TZ = pytz.timezone("Africa/Johannesburg")

PAIRS = {
    "GOLD": ("GC=F", 0.1),
    "US30": ("^DJI", 1),
    "NAS100": ("^NDX", 1),
    "USTECH": ("^NDX", 1),
    "EURUSD": ("EURUSD=X", 0.0001),
    "GBPUSD": ("GBPUSD=X", 0.0001),
}

def get_data(symbol, range_="5d", interval="15m"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_}&interval={interval}"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15).json()
    res = r["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    closes = [c for c in q["close"] if c is not None]
    highs = [h for h in q["high"] if h is not None]
    lows = [l for l in q["low"] if l is not None]
    vols = [v for v in q.get("volume", []) if v is not None] if q.get("volume") else []
    return closes, highs, lows, vols

def ema(closes, p):
    if len(closes) < p: return closes[-1]
    k = 2/(p+1)
    e = closes[-p]
    for price in closes[-p:]:
        e = price*k + e*(1-k)
    return e

def rsi_calc(closes, p=14):
    if len(closes) < p+1: return 50
    gains = []; losses = []
    for i in range(1, p+1):
        d = closes[-i] - closes[-i-1]
        (gains if d > 0 else losses).append(abs(d))
    ag = sum(gains)/p if gains else 0
    al = sum(losses)/p if losses else 0.0001
    return 100 - (100/(1+ag/al))

def atr_calc(highs, lows, closes, p=14):
    trs = []
    for i in range(1, min(len(closes), p+1)):
        trs.append(max(highs[-i]-lows[-i], abs(highs[-i]-closes[-i-1]), abs(lows[-i]-closes[-i-1])))
    return sum(trs)/len(trs) if trs else closes[-1]*0.001

def get_signal(name):
    symbol, pip = PAIRS[name]
    closes, highs, lows, vols = get_data(symbol)
    try:
        closes_h, _, _, _ = get_data(symbol, "5d", "1h")
        htf = "UP" if closes_h[-1] > ema(closes_h, 50) else "DOWN"
    except:
        htf = "UNKNOWN"

    price = closes[-1]
    r = rsi_calc(closes)
    e9 = ema(closes, 9); e21 = ema(closes, 21)
    macd_val = ema(closes, 12) - ema(closes, 26)
    a = atr_calc(highs, lows, closes)
    support = min(lows[-50:]); resistance = max(highs[-50:])
    sma20 = sum(closes[-20:])/20
    vol_avg = sum(vols[-20:])/len(vols[-20:]) if len(vols) >= 20 and sum(vols[-20:]) > 0 else 0
    vol_strong = vols[-1] > vol_avg*1.2 if vol_avg > 0 else False

    # --- 7 SMART CHECKS ---
    buy = 0; sell = 0
    reasons_buy = []; reasons_sell = []

    # 1. EMA Trend
    if price > e9 > e21: buy+=1; reasons_buy.append("EMA Bullish")
    if price < e9 < e21: sell+=1; reasons_sell.append("EMA Bearish")
    # 2. MACD
    if macd_val > 0: buy+=1; reasons_buy.append("MACD +")
    if macd_val < 0: sell+=1; reasons_sell.append("MACD -")
    # 3. RSI
    if 50 < r < 68: buy+=1; reasons_buy.append("RSI Bull")
    if 32 < r < 50: sell+=1; reasons_sell.append("RSI Bear")
    # 4. Trend vs SMA20
    if price > sma20: buy+=1
    if price < sma20: sell+=1
    # 5. HTF 1H
    if htf == "UP": buy+=1; reasons_buy.append("HTF UP")
    if htf == "DOWN": sell+=1; reasons_sell.append("HTF DOWN")
    # 6. Support / Resistance Breakout
    if price > resistance: buy+=1; reasons_buy.append("Breakout!")
    if price < support: sell+=1; reasons_sell.append("Breakdown!")
    # 7. Volume
    if vol_strong and price > closes[-2]: buy+=1; reasons_buy.append("Volume Strong")
    if vol_strong and price < closes[-2]: sell+=1; reasons_sell.append("Volume Strong")

    sl_dist = a*1.5; tp1_dist = a*2.0; tp2_dist = a*3.0; tp3_dist = a*4.5
    now = datetime.now(SA_TZ).strftime('%H:%M %d %b')

    if buy >= sell:
        action = "BUY"; direction = "🟢 BUY"; entry = price


On Wed, 9 Dec 2026, 08:45 Letlhogonolo Mako, <hlonimako0612@gmail.com> wrote:
import os, requests, telebot
from datetime import datetime
import pytz

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
SA_TZ = pytz.timezone("Africa/Johannesburg")

PAIRS = {
    "GOLD": ("GC=F", 0.1),
    "US30": ("^DJI", 1),
    "NAS100": ("^NDX", 1),
    "USTECH": ("^NDX", 1),
    "EURUSD": ("EURUSD=X", 0.0001),
    "GBPUSD": ("GBPUSD=X", 0.0001),
}

def get_data(symbol, range_="5d", interval="15m"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_}&interval={interval}"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15).json()
    res = r["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    closes = [c for c in q["close"] if c is not None]
    highs = [h for h in q["high"] if h is not None]
    lows = [l for l in q["low"] if l is not None]
    vols = [v for v in q.get("volume", []) if v is not None] if q.get("volume") else []
    return closes, highs, lows, vols

def ema(closes, p):
    if len(closes) < p: return closes[-1]
    k = 2/(p+1)
    e = closes[-p]
    for price in closes[-p:]:
        e = price*k + e*(1-k)
    return e

def rsi_calc(closes, p=14):
    if len(closes) < p+1: return 50
    gains = []; losses = []
    for i in range(1, p+1):
        d = closes[-i] - closes[-i-1]
        (gains if d > 0 else losses).append(abs(d))
    ag = sum(gains)/p if gains else 0
    al = sum(losses)/p if losses else 0.0001
    return 100 - (100/(1+ag/al))

def atr_calc(highs, lows, closes, p=14):
    trs = []
    for i in range(1, min(len(closes), p+1)):
        trs.append(max(highs[-i]-lows[-i], abs(highs[-i]-closes[-i-1]), abs(lows[-i]-closes[-i-1])))
    return sum(trs)/len(trs) if trs else closes[-1]*0.001

def get_signal(name):
    symbol, pip = PAIRS[name]
    closes, highs, lows, vols = get_data(symbol)
    try:
        closes_h, _, _, _ = get_data(symbol, "5d", "1h")
        htf = "UP" if closes_h[-1] > ema(closes_h, 50) else "DOWN"
    except:
        htf = "UNKNOWN"

    price = closes[-1]
    r = rsi_calc(closes)
    e9 = ema(closes, 9); e21 = ema(closes, 21)
    macd_val = ema(closes, 12) - ema(closes, 26)
    a = atr_calc(highs, lows, closes)
    support = min(lows[-50:]); resistance = max(highs[-50:])
    sma20 = sum(closes[-20:])/20
    vol_avg = sum(vols[-20:])/len(vols[-20:]) if len(vols) >= 20 and sum(vols[-20:]) > 0 else 0
    vol_strong = vols[-1] > vol_avg*1.2 if vol_avg > 0 else False

    # --- 7 SMART CHECKS ---
    buy = 0; sell = 0
    reasons_buy = []; reasons_sell = []

    # 1. EMA Trend
    if price > e9 > e21: buy+=1; reasons_buy.append("EMA Bullish")
    if price < e9 < e21: sell+=1; reasons_sell.append("EMA Bearish")
    # 2. MACD
    if macd_val > 0: buy+=1; reasons_buy.append("MACD +")
    if macd_val < 0: sell+=1; reasons_sell.append("MACD -")
    # 3. RSI
    if 50 < r < 68: buy+=1; reasons_buy.append("RSI Bull")
    if 32 < r < 50: sell+=1; reasons_sell.append("RSI Bear")
    # 4. Trend vs SMA20
    if price > sma20: buy+=1
    if price < sma20: sell+=1
    # 5. HTF 1H
    if htf == "UP": buy+=1; reasons_buy.append("HTF UP")
    if htf == "DOWN": sell+=1; reasons_sell.append("HTF DOWN")
    # 6. Support / Resistance Breakout
    if price > resistance: buy+=1; reasons_buy.append("Breakout!")
    if price < support: sell+=1; reasons_sell.append("Breakdown!")
    # 7. Volume
    if vol_strong and price > closes[-2]: buy+=1; reasons_buy.append("Volume Strong")
    if vol_strong and price < closes[-2]: sell+=1; reasons_sell.append("Volume Strong")

    sl_dist = a*1.5; tp1_dist = a*2.0; tp2_dist = a*3.0; tp3_dist = a*4.5
    now = datetime.now(SA_TZ).strftime('%H:%M %d %b')

    if buy >= sell:
        action = "BUY"; direction = "🟢 BUY"; entry = price
