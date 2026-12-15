import os, logging, yfinance as yf, pandas as pd, numpy as np
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from datetime import datetime

TOKEN = os.environ.get("TELEGRAM_TOKEN")
logging.basicConfig(level=logging.INFO)

# --- INDICATORS ---
def rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    rs = gain / (loss + 1e-9)
    return 100 - (100 / (1 + rs))

def get_smart(symbol):
    # 1M - FAST - 1 day of 1m candles
    df = yf.download(symbol, period="1d", interval="1m", progress=False, auto_adjust=True)
    if df.empty or len(df) < 50:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df['Close']
    # LIVE price = last tick, not closed candle
    live = float(close.iloc[-1])
    # 1M indicators on forming candle
    r = float(rsi(close, 14).iloc[-1])
    ema9 = float(close.ewm(span=9).mean().iloc[-1])
    ema21 = float(close.ewm(span=21).mean().iloc[-1])
    # MACD fast
    e12 = close.ewm(span=12).mean()
    e26 = close.ewm(span=26).mean()
    macd = float((e12 - e26).iloc[-1])
    # Support / Resistance last 1 hour (60 candles)
    recent = df.tail(60)
    sup = float(recent['Low'].min())
    res = float(recent['High'].max())
    # SMART LOGIC - momentum + trend
    # BUY if live > ema9 > ema21 and RSI not overbought
    # SELL if live < ema9 < ema21 and RSI not oversold
    if live > ema9 and ema9 > ema21 and r < 70:
        sig, score = "BUY 🟢", 7
        entry = live
        pull = live - (live - ema9) * 0.5  # pullback to EMA9
        sl = live - abs(live - sup) * 0.3 - 2
        tp1 = live + (live - sl) * 1.5
        tp2 = live + (live - sl) * 2.5
    elif live < ema9 and ema9 < ema21 and r > 30:
        sig, score = "SELL 🔴", 7
        entry = live
        pull = live + (ema9 - live) * 0.5
        sl = live + abs(res - live) * 0.3 + 2
        tp1 = live - (sl - live) * 1.5
        tp2 = live - (sl - live) * 2.5
    else:
        sig, score = "WAIT ⏸️ NO TRADE", 3
        entry = live; pull = live; sl = live; tp1 = live; tp2 = live
    conf = "HIGH" if score >= 7 else "MEDIUM" if score >= 5 else "LOW"
    return {"live": live, "rsi": r, "ema9": ema9, "ema21": ema21, "macd": macd, "sup": sup, "res": res, "sig": sig, "score": score, "conf": conf, "entry": entry, "pull": pull, "sl": sl, "tp1": tp1, "tp2": tp2}

def fmt(name, sym, dec):
    d = get_smart(sym)
    if not d: return f"{name}: No data - Yahoo slow, try again in 1 min"
    now = datetime.now().strftime("%H:%M")
    if "WAIT" in d['sig']:
        return (f"⏸️ {name} V7 SMART FAST - 1M\n"
                f"Time: {now} - LIVE Price: {d['live']:.{dec}f}\n"
                f"RSI: {d['rsi']:.1f} | EMA9: {d['ema9']:.{dec}f} | EMA21: {d['ema21']:.{dec}f}\n"
                f"NO TRADE - Price stuck between EMAs\n"
                f"Wait for breakout. Check again in 1 min.")
    direction = "BUY" if "BUY" in d['sig'] else "SELL"
    return (f"⚡ {name} V7 SMART FAST - 1M\n"
            f"Time: {now} - LIVE Price: {d['live']:.{dec}f}\n"
            f"Signal: {d['sig']} | Confidence: {d['conf']} {d['score']}/9\n"
            f"RSI: {d['rsi']:.1f} | MACD: {d['macd']:.2f}\n"
            f"EMA9: {d['ema9']:.{dec}f} | EMA21: {d['ema21']:.{dec}f}\n"
            f"---\n"
            f"SMART ENTRY (LIMIT ORDER NOW):\n"
            f"PULLBACK: {d['pull']:.{dec}f} <- PLACE LIMIT HERE\n"
            f"MARKET: {d['entry']:.{dec}f}\n"
            f"SL: {d['sl']:.{dec}f}\n"
            f"TP1: {d['tp1']:.{dec}f} | TP2: {d['tp2']:.{dec}f}\n"
            f"Sup: {d['sup']:.{dec}f} | Res: {d['res']:.{dec}f}\n"
            f"---\n"
            f"⚡ FAST RULE: Place LIMIT at PULLBACK immediately. Don't market-order. If price runs 20+ pips past PULLBACK, SKIP.")

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⚡ SOWETO PULSE V7 SMART FAST - 1M\n\n/gold - GOLD 1M LIVE\n/us30 - US30 1M LIVE\n\nSmart = Uses live price, not closed candle.\nFast = 1M, place LIMIT at PULLBACK now.")

async def gold_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(fmt("GOLD", "GC=F", 2))

async def us30_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(fmt("US30", "^DJI", 0))

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start_cmd))
app.add_handler(CommandHandler("gold", gold_cmd))
app.add_handler(CommandHandler("us30", us30_cmd))
print("V7 SMART FAST LIVE")
app.run_polling()
