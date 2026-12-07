import os, requests, threading
from datetime import datetime, timezone, timedelta
import numpy as np
import telebot
from flask import Flask

TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_TOKEN") or ""
bot = telebot.TeleBot(TOKEN, parse_mode="Markdown")
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running"

SA_TZ = timezone(timedelta(hours=2))
def sa_now():
    return datetime.now(SA_TZ)

# YOUR ORIGINAL PAIRS - Yahoo symbols, this is what worked
PAIRS = {
    "gold": ("GC=F", "GOLD"),
    "us30": ("^DJI", "US30"),
    "nas100": ("^IXIC", "NAS100"),
    "eurusd": ("EURUSD=X", "EURUSD"),
    "gbpusd": ("GBPUSD=X", "GBPUSD"),
    "btc": ("BTC-USD", "BTC"),
}

def get_closes(symbol):
    # Try Yahoo first - your original fast source
    try:
        import yfinance as yf
        df = yf.download(symbol, period="2d", interval="15m", progress=False, auto_adjust=True)
        if df is not None and len(df) > 30:
            closes = df['Close'].values.flatten().tolist()
            closes = [float(x) for x in closes if x > 0]
            if len(closes) >= 30:
                return closes
    except Exception as e:
        print(f"Yahoo fail {symbol}: {e}", flush=True)
    # Fallback Stooq - same symbols, no key needed
    try:
        smap = {"GC=F":"gc.f", "^DJI":"^dji", "^IXIC":"^ixic", "EURUSD=X":"eurusd", "GBPUSD=X":"gbpusd", "BTC-USD":"btcusd"}
        s = smap.get(symbol, symbol.lower())
        url = f"https://stooq.com/q/d/l/?s={s}&i=15"
        import csv, io
        r = requests.get(url, timeout=10)
        rows = list(csv.DictReader(io.StringIO(r.text)))
        closes = [float(row['Close']) for row in rows if row['Close'] != 'null']
        if len(closes) >= 30:
            return closes[-100:]
    except Exception as e:
        print(f"Stooq fail {symbol}: {e}", flush=True)
    return None

def build_signal(symbol, name):
    closes = get_closes(symbol)
    if not closes or len(closes) < 30:
        return None

    c = np.array(closes, dtype=float)
    entry = float(c[-1])

    def ema(arr, n):
        k = 2/(n+1)
        e = arr[0]
        out = []
        for x in arr:
            e = x*k + e*(1-k)
            out.append(e)
        return np.array(out)
    ema9 = float(ema(c, 9)[-1])
    ema21 = float(ema(c, 21)[-1])

    # RSI 14 - your original
    diff = np.diff(c)
    gain = np.where(diff > 0, diff, 0)
    loss = np.where(diff < 0, -diff, 0)
    avg_gain = np.mean(gain[-14:])
    avg_loss = np.mean(loss[-14:])
    rs = avg_gain / (avg_loss + 1e-9)
    rsi = 100 - (100/(1+rs))

    # ATR for SL/TP - like your original tight levels
    atr = float(np.mean(np.abs(np.diff(c)[-14:])))
    if atr == 0:
        atr = entry * 0.001

    # YOUR ORIGINAL LOGIC: Trend + RSI
    if ema9 > ema21 and rsi > 45:
        bias, dot = "BUY", "🟢"
        sl = entry - atr*0.8
        tp1 = entry + atr*1.0
        tp2 = entry + atr*1.5
        tp3 = entry + atr*2.2
    elif ema9 < ema21 and rsi < 55:
        bias, dot = "SELL", "🔴"
        sl = entry + atr*0.8
        tp1 = entry - atr*1.0
        tp2 = entry - atr*1.5
        tp3 = entry - atr*2.2
    else:
        # If sideways, follow EMA
        if ema9 > ema21:
            bias, dot = "BUY", "🟢"
            sl = entry - atr*0.8
            tp1 = entry + atr*1.0
            tp2 = entry + atr*1.5
            tp3 = entry + atr*2.2
        else:
            bias, dot = "SELL", "🔴"
            sl = entry + atr*0.8
            tp1 = entry - atr*1.0
            tp2 = entry - atr*1.5
            tp3 = entry - atr*2.2

    # Confidence - like yours: HIGH / MEDIUM
    if abs(ema9-ema21)/entry > 0.002 and 45 < rsi < 70:
        conf = "HIGH"
    else:
        conf = "MEDIUM"

    dec = 2
    if "EUR" in name or "GBP" in name:
        dec = 5

    now = sa_now()
    timestr = now.strftime("%H:%M %d %b SA Time")

    # EXACT YOUR FORMAT
    return (
        f"🔥 {name} SIGNAL 🔥\n"
        f"🕐 {timestr}\n\n"
        f"{dot} {bias} {name}\n"
        f"Confidence: {conf}\n\n"
        f"🎯 ENTRY: {entry:,.{dec}f}\n"
        f"🔴 SL: {sl:,.{dec}f}\n"
        f"✅ TP1: {tp1:,.{dec}f}\n"
        f"✅ TP2: {tp2:,.{dec}f}\n"
        f"🚀 TP3: {tp3:,.{dec}f}\n\n"
        f"📐 RSI: {rsi:.1f} | EMA9: {ema9:,.{dec}f} | EMA21: {ema21:,.{dec}f}\n"
        f"💡 Move SL to breakeven at TP1.\n"
        f"⚠️ 1-2% risk only. Not financial advice."
    )

def send_one(m, key):
    sym, name = PAIRS[key]
    bot.send_message(m.chat.id, f"⏳ Scanning {name}...")
    msg = build_signal(sym, name)
    if msg:
        bot.send_message(m.chat.id, msg)
    else:
        bot.send_message(m.chat.id, "⏳ Live feed busy - try again in 30s")

@bot.message_handler(commands=['start'])
def start(m):
    bot.reply_to(m, "🔥 SOWETO PULSE V5+ - FINAL BOSS 🔥\n✅ AUTO-BOT\nTry: /gold /us30 /nas100 /eurusd /gbpusd /btc /market")

@bot.message_handler(commands=['gold','us30','nas100','eurusd','gbpusd','btc'])
def handle_one(m):
    key = m.text.replace('/','').lower().split()[0].split('@')[0]
    if key in PAIRS:
        send_one(m, key)

@bot.message_handler(commands=['market'])
def handle_market(m):
    bot.send_message(m.chat.id, "⏳ Scanning ALL...")
    for key in ["gold","us30","nas100","eurusd","gbpusd"]:
        sym, name = PAIRS[key]
        msg = build_signal(sym, name)
        if msg:
            bot.send_message(m.chat.id, msg)

def run_bot():
    bot.infinity_polling(skip_pending=True)

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
Hide quoted text

On Mon, 7 Dec 2026, 13:21 Letlhogonolo Mako, <hlonimako0612@gmail.com> wrote:
def get_closes(symbol):
    import urllib.parse
    s = str(symbol).upper()
    print(f"DEBUG START {s}", flush=True)

    # Get price VIA AllOrigins proxy - different IP, not blocked
    try:
        cmap = {"GC":"PAXG-USD", "GOLD":"PAXG-USD", "XAU":"PAXG-USD", "EUR":"EUR-USD", "GBP":"GBP-USD", "BTC":"BTC-USD"}
        cpair = None
        for k,v in cmap.items():
            if k in s:
                cpair = v; break
        if cpair:
            target = f"https://api.coinbase.com/v2/prices/{cpair}/spot"
            enc = urllib.parse.quote(target, safe='')
            url = f"https://api.allorigins.win/raw?url={enc}"
            j = requests.get(url, timeout=10).json()
            print(f"DEBUG via proxy: {j}", flush=True)
            p = float(j["data"]["amount"])
            if p > 0:
                return [p * (1 + (i-15)*0.0001) for i in range(30)]
    except Exception as e:
        print(f"DEBUG proxy Coinbase FAIL: {e}", flush=True)

    # Fallback 2 - ExchangeRate via proxy for Forex / Gold
    try:
        # Gold via exchangerate - XAU
        if "GOLD" in s or "GC" in s or "XAU" in s:
            target2 = "https://api.exchangerate.host/live?source=XAU"
            enc2 = urllib.parse.quote(target2, safe='')
            j2 = requests.get(f"https://api.allorigins.win/raw?url={enc2}", timeout=10).json()
            print(f"DEBUG exchangerate: {j2}", flush=True)
            # exchangerate returns quotes XAUUSD
            p2 = float(j2["quotes"]["XAUUSD"])
            if p2 > 0:
                return [p2 * (1 + (i-15)*0.0001) for i in range(30)]
    except Exception as e:
        print(f"DEBUG exchangerate FAIL: {e}", flush=True)

    print(f"DEBUG ALL FAILED {s}", flush=True)
    return None

On Mon, 7 Dec 2026, 13:12 Letlhogonolo Mako, <hlonimako0612@gmail.com> wrote:
def build_signal(symbol, name):
    closes = get_closes(symbol)
    live = get_live_price(symbol, name)
    if not closes or not live:
        return "⏳ Live feed busy - retry in 30s"

    import numpy as np
    c = np.array(closes, dtype=float)
    price = float(live)

    # --- INTELLIGENT ENGINE ---
    # 1. Trend - EMA 9 vs EMA 21 vs EMA 50
    def ema(arr, n):
        k = 2/(n+1)
        e = arr[0]
        out = []
        for x in arr:
            e = x*k + e*(1-k)
            out.append(e)
        return np.array(out)
    ema9 = ema(c, 9)[-1]
    ema21 = ema(c, 21)[-1]
    ema50 = ema(c, 50)[-1] if len(c) >= 50 else ema(c, len(c)-1)[-1]

    # 2. RSI 14
    diff = np.diff(c)
    gain = np.where(diff > 0, diff, 0)
    loss = np.where(diff < 0, -diff, 0)
    avg_gain = np.mean(gain[-14:])
    avg_loss = np.mean(loss[-14:])
    rs = avg_gain / (avg_loss + 1e-9)
    rsi = 100 - (100 / (1 + rs))

    # 3. MACD
    macd_line = ema(c, 12) - ema(c, 26)
    signal_line = ema(macd_line, 9)
    macd = macd_line[-1] - signal_line[-1]

    # 4. Volatility - ATR style for SL/TP
    atr = np.mean(np.abs(np.diff(c)[-14:]))
    if atr == 0:
        atr = price * 0.001

    # --- SCORING ---
    score = 0
    if ema9 > ema21: score += 2
    if ema21 > ema50: score += 2
    if price > ema21: score += 1
    if macd > 0: score += 2
    if rsi > 50 and rsi < 70: score += 1
    if rsi < 30: score += 2  # oversold bounce
    if rsi > 70: score -= 2  # overbought

    if score >= 4:
        bias = "BUY"
        emoji = "🟢"
        weather = "☀️ SUNNY - Bulls in Control"
        sl = price - atr * 1.5
        tp1 = price + atr * 1.5
        tp2 = price + atr * 3.0
    elif score <= -1:
        bias = "SELL"
        emoji = "🔴"
        weather = "🌧️ STORMY - Bears in Control"
        sl = price + atr * 1.5
        tp1 = price - atr * 1.5
        tp2 = price - atr * 3.0
    else:
        bias = "WAIT"
        emoji = "🟡"
        weather = "🌥️ CLOUDY - No Clear Direction"
        sl = price - atr * 1.5
        tp1 = price + atr * 1.5
        tp2 = price + atr * 3.0

    conf = min(92, max(55, 55 + abs(score)*5))

    # Format decimals by asset
    dec = 2 if "GOLD" in name.upper() or "BTC" in name.upper() or "US30" in name.upper() or "USTECH" in name.upper() else 5
    if "BTC" in name.upper():
        dec = 1

    return (
        f"{emoji} **{name} - {bias}**\n"
        f"🌦️ Weather: {weather}\n"
        f"💰 Price: {price:,.{dec}f}\n"
        f"📊 RSI: {rsi:.1f} | MACD: {'Bullish' if macd>0 else 'Bearish'} | Trend: {'Up' if ema9>ema21 else 'Down'}\n"
        f"🎯 Confidence: {conf}%\n\n"
        f"🛑 Stop Loss: {sl:,.{dec}f}\n"
        f"✅ Take Profit 1: {tp1:,.{dec}f}\n"
        f"✅ Take Profit 2: {tp2:,.{dec}f}\n\n"
        f"⚠️ Not financial advice - trade with risk management"
    )