"""OHLC adaptörleri. Mum = (başlangıç epoch, düşük, yüksek, kapanış)."""

import logging, os, json
from urllib.request import Request, urlopen
from bisect import bisect_right
from datetime import datetime
from functools import lru_cache

COINS = {
    "BTC": ("XBTUSD", "bitcoin"),
    "ETH": ("ETHUSD", "ethereum"),
    "SOL": ("SOLUSD", "solana"),
}


@lru_cache
def calendar():
    import exchange_calendars as xc

    return xc.get_calendar("XIST")


def bist_open(t):
    try:
        return calendar().is_open_on_minute(
            t.replace(second=0, microsecond=0), ignore_breaks=False
        )
    except Exception as e:
        logging.warning("XIST takvim sorunu: %s", type(e).__name__)
        return False


def get(url, headers=None):
    with urlopen(Request(url, headers=headers or {}), timeout=12) as r:
        return json.load(r)


def check(rows):
    if not rows or any(not (0 < l <= c <= h < 1e15) for _, l, h, c in rows):
        raise ValueError("Bozuk OHLC")
    return sorted(rows)


def yahoo(symbol):
    import yfinance as yf

    df = yf.Ticker(symbol).history(
        period="5d", interval="5m", auto_adjust=False, timeout=12, raise_errors=True
    )
    return check(
        [
            (int(idx.timestamp()), float(x.Low), float(x.High), float(x.Close))
            for idx, x in df.iterrows()
        ]
    )


def kraken(symbol):
    v = get(
        "https://api.kraken.com/0/public/OHLC?pair=" + COINS[symbol][0] + "&interval=5"
    )
    if v["error"]:
        raise ValueError("Kraken")
    bars = next(x for k, x in v["result"].items() if k != "last")
    return check([(int(b[0]), float(b[3]), float(b[2]), float(b[4])) for b in bars])


def gecko(symbol, t):
    key = os.environ.get("COINGECKO_API_KEY")
    headers = {"x-cg-demo-api-key": key} if key else {}
    url = "https://api.coingecko.com/api/v3/coins/" + COINS[symbol][1]
    v = get(url + "/ohlc?vs_currency=usd&days=1", headers)
    bars = check(
        [(int(b[0] / 1000) - 1800, float(b[3]), float(b[2]), float(b[4])) for b in v]
    )
    price = float(
        get(
            "https://api.coingecko.com/api/v3/simple/price?ids="
            + COINS[symbol][1]
            + "&vs_currencies=usd",
            headers,
        )[COINS[symbol][1]]["usd"]
    )
    if t - bars[-1][0] > 3900:
        raise ValueError("Eski OHLC")
    return check(bars + [(t, price, price, price)])


def convert(bars, fx, div=1, step=300):
    # Aynı zaman diliminin TL kur zarfı. Hafta sonu son kur sabit.
    stamps = [x[0] for x in fx]
    out = []
    for start, l, h, c in bars:
        j = bisect_right(stamps, start + step - 1)
        if j == 0:
            continue
        window = fx[max(0, bisect_right(stamps, start) - 1) : j]
        close = window[-1][3]
        lo = min((x[1] for x in window if x[0] >= start), default=close)
        hi = max((x[2] for x in window if x[0] >= start), default=close)
        out.append(
            (start, l * min(lo, close) / div, h * max(hi, close) / div, c * close / div)
        )
    return check(out)


def quote(bars, since, step=300, continuous=False):
    if since is None:
        return (bars[-1][3],) * 3
    if since < bars[0][0] and continuous:
        raise ValueError("OHLC geçmişi yetersiz")
    window = [b for b in bars if b[0] + step > since]
    if continuous and any(y[0] - x[0] > step * 1.5 for x, y in zip(window, window[1:])):
        raise ValueError("Mum boşluğu")
    close = bars[-1][3]
    return (
        close,
        min([close] + [b[1] for b in window]),
        max([close] + [b[2] for b in window]),
    )


def prices(stocks, t, last, leveraged):
    out = {}
    now = int(t.timestamp())

    def prev(a):
        return (
            int(datetime.fromisoformat(last[a]).timestamp())
            if a in leveraged and a in last
            else None
        )

    def warn(a, e):
        logging.warning("%s fiyat sorunu: %s", a, type(e).__name__)

    fx = None
    for a, code in [
        ("USD", "USDTRY=X"),
        ("EUR", "EURTRY=X"),
        ("ALTIN", "GC=F"),
        ("XU100", "XU100.IS"),
    ] + [(s, s + ".IS") for s in stocks]:
        try:
            bars = yahoo(code)
            age = now - bars[-1][0]
            if age > 7 * 86400 or (
                (a in stocks or a == "XU100") and bist_open(t) and age > 2700
            ):
                raise ValueError("Eski piyasa")
            if (
                a in ("USD", "EUR", "ALTIN")
                and age > 3600
                and not (
                    t.weekday() >= 5 or (t.weekday() == 0 and t.hour < 5) or t.hour < 3
                )
            ):
                raise ValueError("Eski fiyat")
            if a == "USD":
                fx = bars
            if a == "ALTIN":
                bars = convert(bars, fx, 31.1035)
            since = prev(a)
            if since and since < bars[0][0] - 86400:
                raise ValueError("Geçmiş yetersiz")
            out[a] = quote(bars, since)
        except Exception as e:
            warn(a, e)
    if not fx:
        return out
    for a in COINS:
        for step in (300, 1800):
            try:
                bars = kraken(a) if step == 300 else gecko(a, now)
                if now - bars[-1][0] > 900:
                    raise ValueError("Eski kripto fiyatı")
                out[a] = quote(convert(bars, fx, step=step), prev(a), step, True)
                break
            except Exception as e:
                warn(a + (" Kraken" if step == 300 else " CoinGecko"), e)
    return out
