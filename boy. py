import requests, telebot
from datetime import datetime, timezone, timedelta

TOKEN = "9211892715:AAGMAJiQfHncdKjCdQRI-HsFO7HkJyFdyiA"
bot = telebot.TeleBot(TOKEN, parse_mode="Markdown")
SA_TZ = timezone(timedelta(hours=2))

PAIRS = {
    "gold": ("GC=F", "GOLD"),
    "us30": ("^DJI", "US30"),
    "nas100": ("^IXIC", "NAS100"),
    "eurusd": ("EURUSD=X", "EURUSD"),
    "gbpusd": ("GBPUSD=X", "GBPUSD"),
    "btc": ("BTC-USD", "BTC"),
}

def get_closes(symbol):
    # Yahoo Chart JSON - no yfinance needed, works on Termux
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=15m"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=15)
        j = r.json()
        closes = j['chart']['result'][0]['indicators']['quote'][0]['close']
        closes = [float(x) for x in closes if x is not None]
        return closes
    except Exception as e:
        print("Yahoo fail:", e)
        return None

def ema_calc(data, n):
    k = 2/(n+1)
    e = data[0]
    out = []
    for x in data:
        e = x*k + e*(1-k)
        out.append(e)
    return out

def build_signal(symbol, name):
    closes = get_closes(symbol)
    if not closes or len(closes) < 30:
        return None
    entry = closes[-1]
    ema9 = ema_calc(closes, 9)[-1]
    ema21 = ema_calc(closes, 21)[-1]

    # RSI 14 - plain python
    diffs = [closes[i+1]-closes[i] for i in range(len(closes)-1)]
    gains = [d if d>0 else 0 for d in diffs[-14:]]
    losses = [-d if d<0 else 0 for d in diffs[-14:]]
    avg_gain = sum(gains)/14
    avg_loss = sum(losses)/14
    rs = avg_gain / (avg_loss + 1e-9)
    rsi = 100 - (100/(1+rs))

    # ATR - plain python
    atrs = [abs(closes[i+1]-closes[i]) for i in range(len(closes)-1)]
    atr = sum(atrs[-14:])/14
    if atr == 0:
        atr = entry*0.001

    if ema9 > ema21:
        bias, dot = "BUY", "�"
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

    conf = "HIGH" if abs(ema9-ema21)/entry > 0.002 else "MEDIUM"
    dec = 5 if "EUR" in name or "GBP" in name else 2
    timestr = datetime.now(SA_TZ).strftime("%H:%M %d %b SA Time")
    return (
        f"🔥 {name} SIGNAL 🔥\n🕐 {timestr}\n\n"
        f"{dot} {bias} {name}\nConfidence: {conf}\n\n"
        f"🎯 ENTRY: {entry:,.{dec}f}\n🔴 SL: {sl:,.{dec}f}\n"
        f"✅ TP1: {tp1:,.{dec}f}\n✅ TP2: {tp2:,.{dec}f}\n 🚀 TP3: {tp3:,.{dec}f}\n\n"
        f"📐 RSI: {rsi:.1f} | EMA9: {ema9:,.{dec}f} | EMA21: {ema21:,.{dec}f}\n"
        f"💡 Move SL to breakeven at TP1.\n⚠️ 1-2% risk only. Not financial advice."
    )

@bot.message_handler(commands=['start'])
def start(m):
    bot.reply_to(m, "🔥 SOWETO PULSE V5+ - FINAL BOSS 🔥\n ✅ AUTO-BOT\nTry: /gold /us30 /nas100 /eurusd /gbpusd /btc /market")

@bot.message_handler(commands=['gold','us30','nas100','eurusd','gbpusd','btc'])
def handle_one(m):
    key = m.text.replace('/','').lower().split()[0].split('@')[0]
    sym, name = PAIRS[key]
    bot.send_message(m.chat.id, f"⏳ Scanning {name}...")
    msg = build_signal(sym, name)
    bot.send_message(m.chat.id, msg if msg else "⏳ Live feed busy - try again in 30s")

@bot.message_handler(commands=['market'])
def handle_market(m):
    bot.send_message(m.chat.id, "⏳ Scanning ALL...")
    for key in ["gold","us30","nas100","eurusd","gbpusd"]:
        sym, name = PAIRS[key]
        msg = build_signal(sym, name)
        if msg:
            bot.send_message(m.chat.id, msg)

print("Bot started - SOWETO PULSE V5+ on Termux")
bot.infinity_polling(skip_pending=True)