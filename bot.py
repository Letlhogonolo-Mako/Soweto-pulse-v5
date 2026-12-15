import os, requests, telebot, threading
from datetime import datetime
import pytz
from http.server import BaseHTTPRequestHandler, HTTPServer
BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
SA_TZ = pytz.timezone("Africa/Johannesburg")
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive")
    def log_message(self, *a):
        pass
def _run_web():
    try:
        port = int(os.getenv("PORT", "10000"))
        HTTPServer(("0.0.0.0", port), H).serve_forever()
    except Exception as e:
        print("Web server error:", e)
threading.Thread(target=_run_web, daemon=True).start()
PAIRS = {
    "GOLD": ("GC=F", 0.1),
    "SILVER": ("SI=F", 0.01),
    "US30": ("^DJI", 1),
    "NAS100": ("^NDX", 1),
    "USTECH": ("^NDX", 1),
    "SPX500": ("^GSPC", 1),
    "EURUSD": ("EURUSD=X", 0.0001),
    "GBPUSD": ("GBPUSD=X", 0.0001),
    "USDJPY": ("USDJPY=X", 0.01),
    "AUDUSD": ("AUDUSD=X", 0.0001),
    "USDCAD": ("USDCAD=X", 0.0001),
    "USDZAR": ("USDZAR=X", 0.0001),
    "BTC": ("BTC-USD", 1),
    "ETH": ("ETH-USD", 1),
    "OIL": ("CL=F", 0.01),
}
def get_data(symbol, range_="5d", interval="5m"):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "?range=" + range_ + "&interval=" + interval
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15).json()
    res = r["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    closes = [c for c in q["close"] if c is not None]
    highs = [h for h in q["high"] if h is not None]
    lows = [l for l in q["low"] if l is not None]
    vols = []
    if q.get("volume"):
        vols = [v for v in q["volume"] if v is not None]
    return closes, highs, lows, vols
def ema(closes, p):
    if len(closes) < p:
        return closes[-1]
    k = 2 / (p + 1)
    e = closes[-p]
    for price in closes[-p:]:
        e = price * k + e * (1 - k)
    return e
def rsi_calc(closes, p=14):
    if len(closes) < p + 1:
        return 50
    gains = []
    losses = []
    for i in range(1, p + 1):
        d = closes[-i] - closes[-i-1]
        if d > 0:
            gains.append(abs(d))
        else:
            losses.append(abs(d))
    ag = sum(gains) / p if gains else 0
    al = sum(losses) / p if losses else 0.0001
    rs = ag / al if al != 0 else 100
    return 100 - (100 / (1 + rs))
def atr_calc(highs, lows, closes, p=14):
    trs = []
    limit = min(len(closes), p + 1)
    for i in range(1, limit):
        tr1 = highs[-i] - lows[-i]
        tr2 = abs(highs[-i] - closes[-i-1])
        tr3 = abs(lows[-i] - closes[-i-1])
        trs.append(max(tr1, tr2, tr3))
    if not trs:
        return closes[-1] * 0.001
    return sum(trs) / len(trs)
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
    e9 = ema(closes, 9)
    e21 = ema(closes, 21)
    e50 = ema(closes, 50)
    macd_val = ema(closes, 12) - ema(closes, 26)
    a = atr_calc(highs, lows, closes)
    support = min(lows[-50:])
    resistance = max(highs[-50:])
    sma20 = sum(closes[-20:]) / 20
    vol_strong = False
    if len(vols) >= 20 and sum(vols[-20:]) > 0:
        vol_avg = sum(vols[-20:]) / len(vols[-20:])
        vol_strong = vols[-1] > vol_avg * 1.2
    hour = datetime.now(SA_TZ).hour
    if 10 <= hour <= 15:
        session = "London"
    elif 15 < hour <= 19:
        session = "London+NY"
    elif 19 < hour <= 23:
        session = "NY"
    else:
        session = "Asian"
    buy = 0
    sell = 0
    reasons_buy = []
    reasons_sell = []
    if price > e9 > e21:
        buy += 1
        reasons_buy.append("EMA Bullish")
    if price < e9 < e21:
        sell += 1
        reasons_sell.append("EMA Bearish")
    if macd_val > 0:
        buy += 1
        reasons_buy.append("MACD +")
    if macd_val < 0:
        sell += 1
        reasons_sell.append("MACD -")
    if 50 < r < 68:
        buy += 1
        reasons_buy.append("RSI Bull")
    if 32 < r < 50:
        sell += 1
        reasons_sell.append("RSI Bear")
    if price > sma20:
        buy += 1
    if price < sma20:
        sell += 1
    if htf == "UP":
        buy += 1
        reasons_buy.append("HTF UP")
    if htf == "DOWN":
        sell += 1
        reasons_sell.append("HTF DOWN")
    if price > e50:
        buy += 1
        reasons_buy.append("Above EMA50")
    if price < e50:
        sell += 1
        reasons_sell.append("Below EMA50")
    if price > resistance:
        buy += 1
        reasons_buy.append("Breakout")
    if price < support:
        sell += 1
        reasons_sell.append("Breakdown")
    if vol_strong and price > closes[-2]:
        buy += 1
        reasons_buy.append("Volume Strong")
    if vol_strong and price < closes[-2]:
        sell += 1
        reasons_sell.append("Volume Strong")
    if session in ["London", "London+NY"] and price > closes[-20]:
        buy += 1
        reasons_buy.append("London Confirmed")
    if session in ["London", "London+NY"] and price < closes[-20]:
        sell += 1
        reasons_sell.append("London Confirmed")
    sl_dist = a * 1.5
    tp1_dist = a * 2.0
    tp2_dist = a * 3.0
    tp3_dist = a * 4.5
    now = datetime.now(SA_TZ).strftime('%H:%M %d %b')
    overbought = r > 70
    oversold = r < 30
    if buy >= sell:
        direction = "BUY"
        entry = price
        sl = entry - sl_dist
        tp1 = entry + tp1_dist
        tp2 = entry + tp2_dist
        tp3 = entry + tp3_dist
        score = buy
        reasons = reasons_buy
    else:
        direction = "SELL"
        entry = price
        sl = entry + sl_dist
        tp1 = entry - tp1_dist
        tp2 = entry - tp2_dist
        tp3 = entry - tp3_dist
        score = sell
        reasons = reasons_sell
    if score >= 8:
        conf = "HIGH - FULL LOT"
    elif score >= 6:
        conf = "HIGH"
    elif score >= 5:
        conf = "MEDIUM - HALF LOT"
    elif score >= 3:
        conf = "MEDIUM"
    else:
        conf = "LOW - SKIP OR TINY LOT"
    chase_warning = ""
    if overbought and direction == "BUY":
        chase_warning = "WARNING: RSI OVERBOUGHT - DO NOT CHASE. Wait for pullback to ENTRY."
        conf = "MEDIUM - WAIT PULLBACK"
    if oversold and direction == "SELL":
        chase_warning = "WARNING: RSI OVERSOLD - DO NOT CHASE. Wait for pullback to ENTRY."
        conf = "MEDIUM - WAIT PULLBACK"
    if session == "Asian":
        chase_warning += " ASIAN SESSION - LOW VOLUME - SKIP OR TINY LOT ONLY."
    def pips(v):
        return abs(v - entry) / pip
    vol_txt = "Volume: STRONG" if vol_strong else "Volume: Normal"
    reason_txt = ", ".join(reasons) if reasons else "Trend"
    pullback = entry - (a * 0.5) if direction == "BUY" else entry + (a * 0.5)
    msg = ""
    msg += "SOWETO PULSE V6 EARLY - 5M\n"
    msg += now + " | " + session + " | HTF: " + htf + "\n"
    msg += "VALID FOR 5 MINS ONLY - After that, ask again for fresh price.\n\n"
    msg += direction + " " + name + "\n"
    msg += "Confidence: " + conf + " | Score: " + str(score) + "/9\n"
    msg += "Reasons: " + reason_txt + "\n"
    msg += vol_txt + "\n"
    if chase_warning:
        msg += chase_warning + "\n"
    msg += "\n"
    msg += "ENTRY: " + format(entry, ",.5f") + "\n"
    msg += "PULLBACK ENTRY (BEST): " + format(pullback, ",.5f") + " - Use LIMIT order here if price ran away\n"
    msg += "SL: " + format(sl, ",.5f") + " (" + format(pips(sl), ".0f") + " pips)\n"
    msg += "TP1: " + format(tp1, ",.5f") + " (+" + format(pips(tp1), ".0f") + " pips)\n"
    msg += "TP2: " + format(tp2, ",.5f") + " (+" + format(pips(tp2), ".0f") + " pips)\n"
    msg += "TP3: " + format(tp3, ",.5f") + " (+" + format(pips(tp3), ".0f") + " pips)\n\n"
    msg += "RSI: " + format(r, ".1f") + " | MACD: " + format(macd_val, ".5f") + "\n"
    msg += "Support: " + format(support, ",.5f") + " | Resistance: " + format(resistance, ",.5f") + "\n\n"
    msg += "RULE: If price is already 20+ pips past ENTRY, DO NOT CHASE. Use PULLBACK ENTRY or SKIP."
    return msg
def send_one(m, name):
    bot.reply_to(m, "V6 Scanning " + name + "... 5M Fast")
    try:
        bot.reply_to(m, get_signal(name))
    except Exception as e:
        bot.reply_to(m, name + " error: " + str(e))
@bot.message_handler(commands=['start'])
def start_cmd(m):
    txt = "SOWETO PULSE V6 EARLY - 5M\n\n"
    txt += "FOREX: /eurusd /gbpusd /usdjpy /audusd /usdcad /usdzar\n"
    txt += "GOLD & METALS: /gold /silver /oil\n"
    txt += "INDICES: /us30 /nas100 /ustech /spx500\n"
    txt += "CRYPTO: /btc /eth\n\n"
    txt += "/market - Scan ALL\n"
    txt += "/forex - Scan Forex Only\n"
    txt += "/crypto - Scan Crypto Only\n"
    txt += "/briefing - Morning Plan\n"
    txt += "/money - How To Make Money\n"
    txt += "/risk - Risk Rules"
    bot.reply_to(m, txt)
@bot.message_handler(commands=['gold'])
def gold(m):
    send_one(m, "GOLD")
@bot.message_handler(commands=['silver'])
def silver(m):
    send_one(m, "SILVER")
@bot.message_handler(commands=['oil'])
def oil(m):
    send_one(m, "OIL")
@bot.message_handler(commands=['us30'])
def us30(m):
    send_one(m, "US30")
@bot.message_handler(commands=['nas100'])
def nas100(m):
    send_one(m, "NAS100")
@bot.message_handler(commands=['ustech'])
def ustech(m):
    send_one(m, "USTECH")
@bot.message_handler(commands=['spx500'])
def spx500(m):
    send_one(m, "SPX500")
@bot.message_handler(commands=['eurusd'])
def eurusd(m):
    send_one(m, "EURUSD")
@bot.message_handler(commands=['gbpusd'])
def gbpusd(m):
    send_one(m, "GBPUSD")
@bot.message_handler(commands=['usdjpy'])
def usdjpy(m):
    send_one(m, "USDJPY")
@bot.message_handler(commands=['audusd'])
def audusd(m):
    send_one(m, "AUDUSD")
@bot.message_handler(commands=['usdcad'])
def usdcad(m):
    send_one(m, "USDCAD")
@bot.message_handler(commands=['usdzar'])
def usdzar(m):
    send_one(m, "USDZAR")
@bot.message_handler(commands=['btc'])
def btc(m):
    send_one(m, "BTC")
@bot.message_handler(commands=['eth'])
def eth(m):
    send_one(m, "ETH")
@bot.message_handler(commands=['market', 'signal'])
def market(m):
    bot.reply_to(m, "Scanning ALL 15 markets - 5M...")
    for n in ["GOLD", "SILVER", "US30", "NAS100", "SPX500", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDZAR", "BTC", "ETH", "OIL"]:
        try:
            bot.reply_to(m, get_signal(n))
        except Exception as e:
            bot.reply_to(m, n + " error: " + str(e))
@bot.message_handler(commands=['forex'])
def forex(m):
    bot.reply_to(m, "Scanning FOREX - 5M...")
    for n in ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDZAR"]:
        try:
            bot.reply_to(m, get_signal(n))
        except Exception as e:
            bot.reply_to(m, n + " error: " + str(e))
@bot.message_handler(commands=['crypto'])
def crypto(m):
    bot.reply_to(m, "Scanning CRYPTO - 5M...")
    for n in ["BTC", "ETH"]:
        try:
            bot.reply_to(m, get_signal(n))
        except Exception as e:
            bot.reply_to(m, n + " error: " + str(e))
@bot.message_handler(commands=['briefing'])
def briefing(m):
    bot.reply_to(m, "MORNING BRIEFING - V6 EARLY\nScanning top 6 for today...")
    for n in ["GOLD", "US30", "NAS100", "EURUSD", "GBPUSD", "BTC"]:
        try:
            bot.reply_to(m, get_signal(n))
        except Exception as e:
            bot.reply_to(m, n + " error: " + str(e))
@bot.message_handler(commands=['money'])
def money(m):
    txt = "HOW TO MAKE MONEY - V6\n"
    txt += "1. ONLY trade 8/9 or 9/9 = FULL LOT\n"
    txt += "2. 6/9 or 7/9 = HALF LOT\n"
    txt += "3. Below 5/9 = SKIP\n"
    txt += "4. Best time: 10:00-19:00 SA time\n"
    txt += "5. If price ran 20+ pips past ENTRY, DO NOT CHASE - Use PULLBACK ENTRY\n"
    txt += "6. Signal valid 5 mins only - ask again for fresh price\n"
    txt += "7. Risk 1-2% only\n"
    txt += "8. Take 50% at TP1, move SL to breakeven\n"
    txt += "9. Max 2 trades per day"
    bot.reply_to(m, txt)
@bot.message_handler(commands=['risk'])
def risk(m):
    bot.reply_to(m, "RISK RULES: 1-2% per trade. R1000 account = R10-R20 risk. 2 losses = STOP today.")
print("V6 EARLY started...")
bot.infinity_polling()
    
