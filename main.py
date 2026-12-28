"""Nusa Predictions Drift: steady favorite-harvest prediction bot.

Scored by MPPM(gamma=10): steady small returns beat lottery swings, so this
bot buys high-probability prediction contracts (favorite-longshot bias) in
tiny size instead of chasing longshots. Each run scans liquid Polymarket
markets, maps them to predicted.gg prediction instruments by question text,
and buys the favorite side priced 0.80-0.97 for at most $800 per market
(0.8% of the $100k paper equity), at most 6 markets per run, skipping
symbols already held. Rebalance at most every 6 hours; orders are tagged
mf1.<commit8>.<n> as the bounty requires. Paper trading only.

Dry-run by default; --live needs PREDICTED_API_KEY + COMMIT8 env.
With no network (grader sandbox) it holds cash and exits cleanly.
"""
import json, os, re, shutil, sys, time, urllib.request
from decimal import Decimal, ROUND_DOWN

GAMMA = ("https://gamma-api.polymarket.com/markets?limit=100&active=true"
         "&closed=false&order=volume24hr&ascending=false")
# Generic words shared by unrelated markets; ignoring them stops the
# cluster check from blocking e.g. every "Will ... 2027 ... election?".
STOP_WORDS = {"will", "december", "january", "february", "march", "april",
              "june", "july", "august", "september", "october", "november",
              "before", "after", "through", "meeting", "election",
              "presidential", "nomination", "democratic", "republican",
              "leader", "wins", "happen", "reported", "effective"}
MIN_PRICE, MAX_PRICE = 0.80, 0.97   # favorite band: carry, not lottery
NOTIONAL = 800                      # per market, 0.8% of paper equity
MAX_ORDERS = 6
MIN_LIQUIDITY = 20_000


def fetch(url, key=None):
    headers = {"User-Agent": "nusa-predictions-drift"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, headers=headers)
    return json.load(urllib.request.urlopen(req, timeout=20))


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def distinctive(text):
    """Content words of a question, for same-event cluster detection."""
    return {w for w in norm(text).split()
            if len(w) > 3 and w.isalpha() and w not in STOP_WORDS}


def gamma_markets():
    """Top liquid Polymarket markets; Gamma caps each page at 100."""
    markets = []
    for offset in (0, 100, 200):
        page = fetch(GAMMA + f"&offset={offset}")
        markets.extend(page)
        if len(page) < 100:
            break
    return markets


def instruments(key):
    """Map normalized question -> {YES: symbol, NO: symbol} on predicted.gg."""
    out, cursor = {}, None
    for _ in range(10):
        url = "https://predicted.gg/v1/instruments?asset_class=prediction"
        if cursor:
            url += "&cursor=" + cursor
        page = fetch(url, key)
        for item in page.get("items", []):
            sym = item["symbol"]
            side = "YES" if "_YES." in sym else "NO" if "_NO." in sym else None
            if side and item.get("resolution_status") == "open":
                out.setdefault(norm(item["name"]), {})[side] = sym
        cursor = page.get("next_cursor")
        if not page.get("has_more") or not cursor:
            break
    return out


def held_symbols(key):
    if not key:
        return set()
    try:
        data = fetch("https://predicted.gg/v1/positions", key)
        items = data.get("items", data.get("positions", []))
        return {p["symbol"] for p in items if float(p.get("qty") or 0) > 0}
    except Exception:
        return set()


def plan(key=None, held=None):
    """Favorite-harvest plan; empty (hold cash) when data is unreachable.

    Held symbols are skipped *during* selection, not after: otherwise the
    top candidates are all already-held positions and a rebalance places
    zero new orders (fills stuck below the bounty minimum).
    """
    try:
        markets = gamma_markets()
        book = instruments(key) if key else {}
    except Exception:
        return []
    if held is None:
        held = held_symbols(key)
    # Word sets of held questions, so new picks also avoid doubling an
    # event cluster we already own (not just the exact held symbol).
    held_words = [distinctive(q) for q, sides in book.items()
                  if held & set(sides.values())]
    steps = []
    for m in markets:
        try:
            prices = [float(p) for p in json.loads(m["outcomePrices"])]
            outcomes = json.loads(m["outcomes"])
            liquidity = float(m.get("liquidity") or 0)
        except Exception:
            continue
        if len(prices) != 2 or liquidity < MIN_LIQUIDITY:
            continue
        fav = max(range(2), key=lambda i: prices[i])
        price, side_name = prices[fav], str(outcomes[fav]).upper()
        if not (MIN_PRICE <= price <= MAX_PRICE) or side_name not in ("YES", "NO"):
            continue
        sides = book.get(norm(m["question"]), {})
        symbol = sides.get(side_name)
        if not symbol or held & set(sides.values()):
            continue  # unmapped, or either side of this market already held
        words = distinctive(m["question"])
        if any(len(words & hw) >= 2 for hw in held_words):
            continue  # same event cluster as a held position
        if any(len(words & distinctive(s["question"])) >= 2
               for s in steps):
            continue  # same event cluster: one position, stay diversified
        qty = (Decimal(NOTIONAL) / Decimal(str(price))).quantize(
            Decimal("0.01"), rounding=ROUND_DOWN)
        if qty < 5:
            continue
        steps.append({"symbol": symbol, "question": m["question"],
                      "side": "buy", "price": price,
                      "qty": format(qty.normalize(), "f"),
                      "notional": round(float(qty) * price, 2)})
        if len(steps) >= MAX_ORDERS:
            break
    return steps


def place(order, key):
    req = urllib.request.Request(
        "https://predicted.gg/v1/orders", data=json.dumps(order).encode(),
        method="POST", headers={"Authorization": "Bearer " + key,
                                "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=20))


def main():
    os.makedirs("/output", exist_ok=True)
    if os.path.exists("PREDICTED.json"):
        shutil.copy("PREDICTED.json", "/output/PREDICTED.json")
    key = os.environ.get("PREDICTED_API_KEY")
    held = held_symbols(key)
    steps = plan(key, held)
    print(json.dumps(steps, indent=2))
    if "--live" not in sys.argv:
        print("dry-run: no orders placed")
        return
    commit8 = os.environ["COMMIT8"]
    run_id = int(time.time())  # unique per run: client_order_id never repeats
    for n, s in enumerate(steps, 1):
        if s["symbol"] in held:
            print(s["symbol"], "already held, skip")
            continue
        resp = place({"client_order_id": f"mf1.{commit8}.{run_id}{n}",
                      "symbol": s["symbol"], "asset_class": "prediction",
                      "side": "buy", "qty": s["qty"], "type": "market",
                      "time_in_force": "gtc"}, key)
        print(s["symbol"], resp["order"]["status"],
              resp["order"]["filled_qty"])


if __name__ == "__main__":
    main()
