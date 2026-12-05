"""Turn raw CoinGecko + Solana RPC data into a daily recap with plain-language takeaways.

Everything here is pure (no network), so it is fully covered by unit tests.
"""
from collections import Counter
from statistics import median

STABLE_HINTS = ("usd", "eur", "dai", "pyusd", "usdg", "usds")
MIN_MOVER_VOLUME = 1_000_000   # ignore illiquid coins in gainers/losers
LIQUID_POOL_USD = 10_000       # "real" liquidity threshold for brand-new pools


def _f(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def is_stable(coin):
    """Stablecoins, yield-bearing dollars and fund tokens: prices that barely move.

    They are excluded from breadth and movers, otherwise a +0.02% stable would show up as a "gainer".
    """
    sym = (coin.get("symbol") or "").lower()
    name = (coin.get("name") or "").lower()
    pegged = abs(_f(coin.get("current_price"), 0) - 1) < 0.02 and abs(_f(coin.get("price_change_percentage_24h"))) < 1
    if pegged and (any(h in sym for h in STABLE_HINTS) or "dollar" in name or "usd" in name):
        return True
    # Anything that moved less than 0.3% in 24h and less than 1% in 7 days behaves like a pegged asset.
    flat_24h = abs(_f(coin.get("price_change_percentage_24h"), 99)) < 0.3
    flat_7d = abs(_f(coin.get("price_change_percentage_7d_in_currency"), 99)) < 1
    return flat_24h and flat_7d


def pct24(coin):
    return _f(coin.get("price_change_percentage_24h_in_currency", coin.get("price_change_percentage_24h")))


def pct7d(coin):
    return _f(coin.get("price_change_percentage_7d_in_currency"))


def sol_summary(markets):
    sol = next((c for c in markets if c.get("id") == "solana"), None)
    if not sol:
        return None
    spark = ((sol.get("sparkline_in_7d") or {}).get("price") or [])
    return {
        "price": _f(sol["current_price"]),
        "change_24h": round(pct24(sol), 2),
        "change_7d": round(pct7d(sol), 2),
        "volume_24h": _f(sol.get("total_volume")),
        "sparkline_7d": [round(_f(p), 4) for p in spark[::4]],  # ~every 4h, keeps the JSON small
    }


def breadth(markets):
    """How many Solana-ecosystem coins (non-stable, non-SOL) rose in 24h, and the median move."""
    coins = [c for c in markets if c.get("id") != "solana" and not is_stable(c) and c.get("price_change_percentage_24h") is not None]
    if not coins:
        return None
    changes = [pct24(c) for c in coins]
    up = sum(1 for x in changes if x > 0)
    return {"coins": len(coins), "up": up, "up_pct": round(100 * up / len(coins)), "median_change_24h": round(median(changes), 2)}


def movers(markets, n=5):
    pool = [c for c in markets if c.get("id") != "solana" and not is_stable(c) and _f(c.get("total_volume")) >= MIN_MOVER_VOLUME]
    short = lambda c: {"name": c["name"], "symbol": c["symbol"].upper(), "change_24h": round(pct24(c), 2), "price": _f(c["current_price"]), "volume_24h": _f(c.get("total_volume"))}
    # Only real moves: a "gainer" must be up at least 1%, a "loser" down at least 1%.
    gainers = sorted((c for c in pool if pct24(c) >= 1), key=pct24, reverse=True)[:n]
    losers = sorted((c for c in pool if pct24(c) <= -1), key=pct24)[:n]
    return {"gainers": [short(c) for c in gainers], "losers": [short(c) for c in losers]}


def meme_heat(categories, sol):
    cat = next((c for c in categories if c.get("id") == "solana-meme-coins"), None)
    if not cat or cat.get("market_cap_change_24h") is None:
        return None
    change = round(_f(cat["market_cap_change_24h"]), 2)
    result = {"market_cap": _f(cat.get("market_cap")), "change_24h": change, "volume_24h": _f(cat.get("volume_24h"))}
    if sol:
        result["vs_sol_pp"] = round(change - sol["change_24h"], 2)
    return result


def _index_included(resp):
    return {(i["type"], i["id"]): i.get("attributes", {}) for i in resp.get("included") or []}


def _pool_rows(resp):
    inc = _index_included(resp)
    rows = []
    for p in resp.get("data") or []:
        a = p.get("attributes", {})
        rel = p.get("relationships", {})
        dex_id = ((rel.get("dex") or {}).get("data") or {}).get("id", "unknown")
        token_id = ((rel.get("base_token") or {}).get("data") or {}).get("id")
        token = inc.get(("token", token_id), {})
        tx = (a.get("transactions") or {}).get("h24") or {}
        rows.append({
            "name": a.get("name", "?"),
            "address": a.get("address"),
            "symbol": token.get("symbol") or a.get("name", "?").split(" / ")[0],
            "dex": inc.get(("dex", dex_id), {}).get("name", dex_id),
            "dex_id": dex_id,
            "created_at": a.get("pool_created_at"),
            "reserve_usd": _f(a.get("reserve_in_usd")),
            "volume_24h": _f((a.get("volume_usd") or {}).get("h24")),
            "change_24h": _f((a.get("price_change_percentage") or {}).get("h24")),
            "buys_24h": int(tx.get("buys") or 0),
            "sells_24h": int(tx.get("sells") or 0),
        })
    return rows


def dex_share(top_pools_resp, n=20):
    rows = sorted(_pool_rows(top_pools_resp), key=lambda r: r["volume_24h"], reverse=True)[:n]
    total = sum(r["volume_24h"] for r in rows) or 1
    by_dex = Counter()
    for r in rows:
        by_dex[r["dex"]] += r["volume_24h"]
    share = [{"dex": d, "share_pct": round(100 * v / total, 1), "volume_24h": v} for d, v in by_dex.most_common()]
    top = [{k: r[k] for k in ("name", "dex", "volume_24h", "change_24h", "address")} for r in rows[:5]]
    return {"pools": len(rows), "volume_24h": total, "by_dex": share, "top": top}


def trending(trending_resp, now_ts):
    from datetime import datetime
    rows = _pool_rows(trending_resp)
    if not rows:
        return None
    young = 0
    for r in rows:
        if r["created_at"]:
            created = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).timestamp()
            if now_ts - created < 86400:
                young += 1
    buys = sum(r["buys_24h"] for r in rows)
    sells = sum(r["sells_24h"] for r in rows)
    return {
        "pools": len(rows),
        "younger_than_24h": young,
        "buy_sell_ratio": round(buys / sells, 2) if sells else None,
        "top": [{k: r[k] for k in ("symbol", "dex", "volume_24h", "change_24h", "address")} for r in rows[:5]],
    }


def launch_funnel(new_pools_resp):
    rows = _pool_rows(new_pools_resp)
    if not rows:
        return None
    by_dex = Counter(r["dex"] for r in rows)
    liquid = [r for r in rows if r["reserve_usd"] >= LIQUID_POOL_USD]
    return {
        "pools": len(rows),
        "liquid": len(liquid),
        "liquid_pct": round(100 * len(liquid) / len(rows)),
        "by_dex": [{"dex": d, "count": c, "share_pct": round(100 * c / len(rows))} for d, c in by_dex.most_common(4)],
    }


def takeaways(r):
    """Rule-based, verifiable sentences: every claim comes straight from the numbers above."""
    out = []
    sol, br, meme = r.get("sol"), r.get("breadth"), r.get("meme")
    if sol:
        direction = "up" if sol["change_24h"] >= 0 else "down"
        out.append(f"SOL is {direction} {abs(sol['change_24h']):.1f}% in 24h ({sol['change_7d']:+.1f}% over 7 days).")
    if br and sol:
        diff = br["median_change_24h"] - sol["change_24h"]
        if abs(diff) < 0.5:
            rel = "moved in line with SOL"
        elif diff > 0:
            rel = f"outperformed SOL by {diff:.1f} pp"
        else:
            rel = f"lagged SOL by {abs(diff):.1f} pp"
        mood = "broad risk-on" if br["up_pct"] >= 60 else "broad risk-off" if br["up_pct"] <= 40 else "a mixed tape"
        out.append(f"{br['up']} of {br['coins']} top Solana-ecosystem tokens rose ({br['up_pct']}%), {mood}; the median token {rel}.")
    if meme and "vs_sol_pp" in meme:
        if abs(meme["vs_sol_pp"]) < 0.5:
            out.append(f"Solana memecoins moved in line with SOL (sector market cap {meme['change_24h']:+.1f}%).")
        else:
            verb = "beat" if meme["vs_sol_pp"] > 0 else "trailed"
            out.append(f"Solana memecoins {verb} SOL by {abs(meme['vs_sol_pp']):.1f} pp (sector market cap {meme['change_24h']:+.1f}%).")
    dx = r.get("dex")
    if dx and dx["by_dex"]:
        lead = dx["by_dex"][0]
        out.append(f"{lead['dex']} handled {lead['share_pct']:.0f}% of volume across the 20 busiest Solana pools.")
    tr = r.get("trending")
    if tr:
        msg = f"{tr['younger_than_24h']} of {tr['pools']} trending pools are less than a day old"
        if tr["buy_sell_ratio"]:
            side = "buyers" if tr["buy_sell_ratio"] >= 1 else "sellers"
            msg += f"; {side} lead with a {tr['buy_sell_ratio']:.2f} buy/sell ratio"
        out.append(msg + ".")
    lf = r.get("launches")
    if lf:
        top = lf["by_dex"][0]
        out.append(f"Of the {lf['pools']} newest pools, {top['share_pct']}% launched on {top['dex']} and only {lf['liquid']} ({lf['liquid_pct']}%) hold over ${LIQUID_POOL_USD:,} in liquidity.")
    net = r.get("network")
    if net and net["tps_total"]:
        if net["tps_user"] and net["tps_user"] < net["tps_total"]:
            tps = f"{net['tps_user']:,} user TPS of {net['tps_total']:,} total ({round(100 * net['tps_user'] / net['tps_total'])}% non-vote)"
        else:
            tps = f"{net['tps_total']:,} transactions per second"
        out.append(f"Network: {tps}, epoch {net['epoch']} at {net['epoch_progress_pct']}%.")
    return out


def build_recap(date, now_ts, markets, categories, top_pools, trending_pools, new_pools, network):
    sol = sol_summary(markets)
    recap = {
        "date": date,
        "sol": sol,
        "breadth": breadth(markets),
        "movers": movers(markets),
        "meme": meme_heat(categories, sol),
        "dex": dex_share(top_pools),
        "trending": trending(trending_pools, now_ts),
        "launches": launch_funnel(new_pools),
        "network": network,
    }
    recap["takeaways"] = takeaways(recap)
    return recap
