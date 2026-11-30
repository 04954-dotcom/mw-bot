import os
from datetime import datetime, timezone
import requests

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = "7865166337"

SYMBOLS = {
    "GC=F": "XAU/USD (ทองคำ)",
    "EURUSD=X": "EUR/USD",
    "GBPUSD=X": "GBP/USD",
    "USDJPY=X": "USD/JPY",
    "AUDUSD=X": "AUD/USD",
}

PIVOT_LEN = 4
TOLERANCE = 0.0035
TP_RATIO = 0.0025
SL_RATIO = 0.0015

def send_telegram(message: str):
    if not BOT_TOKEN:
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": message}, timeout=10)

def fetch_5m_candles(symbol_code: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol_code}?range=2d&interval=5m"
    res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10).json()
    result = res["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    highs, lows, closes, times = [], [], [], []
    for ts, h, l, c in zip(result["timestamp"], quote["high"], quote["low"], quote["close"]):
        if h is not None and l is not None and c is not None:
            highs.append(float(h))
            lows.append(float(l))
            closes.append(float(c))
            times.append(datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    return highs, lows, closes, times

def check_mw_pattern(symbol_code: str, display_name: str):
    highs, lows, closes, times = fetch_5m_candles(symbol_code)
    if len(closes) < 30:
        return
    p_high1 = p_high2 = p_low1 = p_low2 = neck_high = neck_low = 0.0
    w_ready = m_ready = False
    win = PIVOT_LEN * 2 + 1

    for i in range(win, len(closes) - 1):
        idx = i - PIVOT_LEN
        if highs[idx] == max(highs[i - win + 1 : i + 1]):
            p_high1, p_high2 = p_high2, highs[idx]
            if p_high1 > 0 and abs(p_high2 - p_high1) / p_high1 <= TOLERANCE:
                m_ready = True
                neck_low = min(lows[max(0, i - PIVOT_LEN * 3) : i + 1])
        if lows[idx] == min(lows[i - win + 1 : i + 1]):
            p_low1, p_low2 = p_low2, lows[idx]
            if p_low1 > 0 and abs(p_low2 - p_low1) / p_low1 <= TOLERANCE:
                w_ready = True
                neck_high = max(highs[max(0, i - PIVOT_LEN * 3) : i + 1])

    curr_close, prev_close, bar_time = closes[-2], closes[-3], times[-2]
    decimals = 2 if "GC" in symbol_code or "JPY" in symbol_code else 5

    if w_ready and neck_high > 0 and curr_close > neck_high and prev_close <= neck_high:
        send_telegram(f"🟢 BUY (W) | 5m\nคู่เงิน: {display_name}\nEntry: {curr_close:.{decimals}f}\nTP: {curr_close*(1+TP_RATIO):.{decimals}f}\nSL: {curr_close*(1-SL_RATIO):.{decimals}f}\nเวลา: {bar_time}")
    elif m_ready and neck_low > 0 and curr_close < neck_low and prev_close >= neck_low:
        send_telegram(f"🔴 SELL (M) | 5m\nคู่เงิน: {display_name}\nEntry: {curr_close:.{decimals}f}\nTP: {curr_close*(1-TP_RATIO):.{decimals}f}\nSL: {curr_close*(1+SL_RATIO):.{decimals}f}\nเวลา: {bar_time}")

if __name__ == "__main__":
    for code, name in SYMBOLS.items():
        try:
            check_mw_pattern(code, name)
        except Exception as e:
            print(f"Error {name}: {e}")
