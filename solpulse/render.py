"""Render a recap as a Telegram message, an X thread and a static web page."""
import html
import json

CG_ATTRIBUTION = "Data by CoinGecko"
CG_URL = "https://www.coingecko.com/en/api"
GT_POOL_URL = "https://www.geckoterminal.com/solana/pools/{}"
SITE_URL = "https://smaksutaaaaaaaa-maker.github.io/solpulse/"


def money(x):
    x = float(x or 0)
    for div, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= div:
            return f"${x / div:.1f}{suffix}"
    if abs(x) >= 1:
        return f"${x:,.2f}"
    if abs(x) >= 0.01:
        return f"${x:.3f}".rstrip("0").rstrip(".")
    return "$" + f"{x:.10f}".rstrip("0")


def pct(x):
    return f"{float(x):+.1f}%"


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- Telegram ---
def telegram_message(r):
    lines = [f"<b>☀️ Solana Daily Pulse — {esc(r['date'])}</b>", ""]
    sol = r.get("sol")
    if sol:
        lines.append(f"<b>SOL</b> {money(sol['price'])}  ·  24h {pct(sol['change_24h'])}  ·  7d {pct(sol['change_7d'])}")
        lines.append("")
    if r.get("takeaways"):
        lines.append("<b>What it means</b>")
        lines += [f"• {esc(t)}" for t in r["takeaways"]]
        lines.append("")
    mv = r.get("movers") or {}
    if mv.get("gainers"):
        lines.append("<b>🟢 Top gainers</b> (vol &gt; $1M)")
        lines += [f"{esc(c['symbol'])} {pct(c['change_24h'])}" for c in mv["gainers"][:3]]
    if mv.get("losers"):
        lines.append("<b>🔴 Top losers</b>")
        lines += [f"{esc(c['symbol'])} {pct(c['change_24h'])}" for c in mv["losers"][:3]]
    if mv.get("gainers") or mv.get("losers"):
        lines.append("")
    tr = r.get("trending")
    if tr and tr["top"]:
        lines.append("<b>🔥 Trending pools</b>")
        for p in tr["top"][:3]:
            lines.append(f'<a href="{GT_POOL_URL.format(esc(p["address"]))}">{esc(p["symbol"])}</a> on {esc(p["dex"])} · vol {money(p["volume_24h"])} · {pct(p["change_24h"])}')
        lines.append("")
    lines.append(f'Full report: <a href="{SITE_URL}">{SITE_URL}</a>')
    lines.append(f'<i>{CG_ATTRIBUTION} (<a href="{CG_URL}">CoinGecko API</a>) and Solana RPC. Not financial advice.</i>')
    msg = "\n".join(lines)
    return msg[:4000]


# ---------------------------------------------------------------- X thread ---
def x_thread(r):
    posts = []
    sol = r.get("sol")
    head = f"Solana Daily Pulse, {r['date']} 🧵"
    if sol:
        head += f"\n\nSOL {money(sol['price'])} ({pct(sol['change_24h'])} 24h, {pct(sol['change_7d'])} 7d)"
    posts.append(head)
    for t in r.get("takeaways", [])[1:]:
        posts.append(t)
    mv = r.get("movers") or {}
    if mv.get("gainers") or mv.get("losers"):
        g = ", ".join(f"${c['symbol']} {pct(c['change_24h'])}" for c in mv.get("gainers", [])[:3]) or "none above +1%"
        l = ", ".join(f"${c['symbol']} {pct(c['change_24h'])}" for c in mv.get("losers", [])[:3]) or "none below -1%"
        posts.append(f"Top movers (vol > $1M)\n🟢 {g}\n🔴 {l}")
    posts.append(f"Full report: {SITE_URL}\nData by @coingecko API + Solana RPC. Not financial advice.")
    return [p[:280] for p in posts]


# -------------------------------------------------------------------- Site ---
def sparkline_svg(values, w=240, h=56):
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    step = w / (len(values) - 1)
    pts = " ".join(f"{i * step:.1f},{h - 4 - (v - lo) / span * (h - 8):.1f}" for i, v in enumerate(values))
    color = "#16a34a" if values[-1] >= values[0] else "#dc2626"
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="SOL price, last 7 days">'
            f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{pts}"/></svg>')


def history_svg(history, key, label, w=520, h=140):
    """Small line chart of one metric across all archived days."""
    pts = [(d["date"], d[key]) for d in history if d.get(key) is not None]
    if len(pts) < 2:
        return f'<p class="muted">{esc(label)}: the chart appears after the second daily run.</p>'
    vals = [v for _, v in pts]
    lo, hi = min(vals + [0]), max(vals + [0])
    span = (hi - lo) or 1
    pad = 24
    step = (w - 2 * pad) / (len(pts) - 1)
    y = lambda v: h - pad - (v - lo) / span * (h - 2 * pad)
    line = " ".join(f"{pad + i * step:.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts))
    dots = "".join(f'<circle cx="{pad + i * step:.1f}" cy="{y(v):.1f}" r="3"><title>{esc(dt)}: {v}</title></circle>' for i, (dt, v) in enumerate(pts))
    zero = f'<line x1="{pad}" x2="{w - pad}" y1="{y(0):.1f}" y2="{y(0):.1f}" class="zero"/>'
    return (f'<figure><figcaption>{esc(label)}</figcaption><svg viewBox="0 0 {w} {h}" class="chart">{zero}'
            f'<polyline points="{line}"/>{dots}<text x="{pad}" y="{h - 4}">{esc(pts[0][0])}</text>'
            f'<text x="{w - pad}" y="{h - 4}" text-anchor="end">{esc(pts[-1][0])}</text></svg></figure>')


CSS = """
:root{--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--bg:#f8fafc;--card:#fff;--accent:#7c3aed;--up:#16a34a;--down:#dc2626}
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:980px;margin:0 auto;padding:28px 18px 60px}h1{font-size:30px;margin:0 0 4px}h2{font-size:19px;margin:0 0 12px}
.muted{color:var(--muted)}.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));margin-top:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.big{font-size:30px;font-weight:700}.up{color:var(--up)}.down{color:var(--down)}
ul.take{padding-left:20px;margin:0}ul.take li{margin:6px 0}table{width:100%;border-collapse:collapse;font-size:14px}
td,th{padding:6px 4px;border-bottom:1px solid var(--line);text-align:left}td.n,th.n{text-align:right}
.bar{height:8px;background:var(--accent);border-radius:4px}.pill{display:inline-block;padding:2px 10px;border-radius:999px;background:#ede9fe;color:#5b21b6;font-size:13px}
svg.chart{width:100%;height:auto}svg.chart polyline{fill:none;stroke:var(--accent);stroke-width:2}svg.chart circle{fill:var(--accent)}
svg.chart text{font-size:11px;fill:var(--muted)}svg.chart .zero{stroke:var(--line)}figure{margin:0}figcaption{font-weight:600;margin-bottom:6px}
textarea{width:100%;min-height:140px;font:13px/1.4 ui-monospace,monospace;border:1px solid var(--line);border-radius:10px;padding:10px}
footer{margin-top:30px;font-size:13px;color:var(--muted)}a{color:var(--accent)}
"""


def _cls(x):
    return "up" if float(x) >= 0 else "down"


def site_html(r, history):
    sol, br, mv, dx, tr, lf, net, meme = (r.get(k) for k in ("sol", "breadth", "movers", "dex", "trending", "launches", "network", "meme"))
    cards = []
    if sol:
        cards.append(f'<div class="card"><h2>SOL</h2><div class="big">{money(sol["price"])}</div>'
                     f'<div><span class="{_cls(sol["change_24h"])}">{pct(sol["change_24h"])}</span> 24h · '
                     f'<span class="{_cls(sol["change_7d"])}">{pct(sol["change_7d"])}</span> 7d</div>'
                     f'{sparkline_svg(sol.get("sparkline_7d") or [])}<div class="muted">7-day price</div></div>')
    if br:
        meme_line = (f'<p>Memecoin sector: <span class="{_cls(meme["change_24h"])}">{pct(meme["change_24h"])}</span> '
                     f'({meme["vs_sol_pp"]:+.1f} pp vs SOL)</p>') if meme and "vs_sol_pp" in meme else ""
        cards.append(f'<div class="card"><h2>Ecosystem breadth</h2><div class="big">{br["up"]}/{br["coins"]}</div>'
                     f'<p>top Solana tokens up in 24h ({br["up_pct"]}%). Median move {pct(br["median_change_24h"])}.</p>{meme_line}</div>')
    if net:
        split = net["tps_user"] and net["tps_user"] < net["tps_total"]
        tps_big = net["tps_user"] if split else net["tps_total"]
        tps_note = (f'user transactions per second, {net["tps_total"]:,} including votes.' if split
                    else "transactions per second, averaged over recent samples.")
        cards.append(f'<div class="card"><h2>Network (Solana RPC)</h2><div class="big">{tps_big:,} TPS</div>'
                     f'<p>{tps_note}</p>'
                     f'<p>Epoch {net["epoch"]} · {net["epoch_progress_pct"]}% done · slot {net["slot"]:,}</p></div>')
    take = "".join(f"<li>{esc(t)}</li>" for t in r.get("takeaways", []))

    def mover_rows(items):
        return "".join(f'<tr><td>{esc(c["symbol"])}</td><td class="n {_cls(c["change_24h"])}">{pct(c["change_24h"])}</td>'
                       f'<td class="n">{money(c["price"])}</td><td class="n">{money(c["volume_24h"])}</td></tr>' for c in items)

    movers_html = ""
    if mv and (mv.get("gainers") or mv.get("losers")):
        head = '<tr><th>Token</th><th class="n">24h</th><th class="n">Price</th><th class="n">Volume</th></tr>'
        def block(title, items, empty):
            body = f'<table>{head}{mover_rows(items)}</table>' if items else f'<p class="muted">{empty}</p>'
            return f'<div class="card"><h2>{title}</h2>{body}</div>'
        movers_html = (block("🟢 Top gainers", mv.get("gainers"), "No liquid token rose more than 1% today.")
                       + block("🔴 Top losers", mv.get("losers"), "No liquid token fell more than 1% today."))
    dex_html = ""
    if dx and dx["by_dex"]:
        bars = "".join(f'<tr><td>{esc(d["dex"])}</td><td style="width:55%"><div class="bar" style="width:{d["share_pct"]}%"></div></td>'
                       f'<td class="n">{d["share_pct"]}%</td></tr>' for d in dx["by_dex"][:6])
        dex_html = f'<div class="card"><h2>Where Solana trades</h2><p class="muted">Share of 24h volume, 20 busiest pools ({money(dx["volume_24h"])})</p><table>{bars}</table></div>'
    pools_html = ""
    if tr and tr["top"]:
        rows = "".join(f'<tr><td><a href="{GT_POOL_URL.format(esc(p["address"]))}">{esc(p["symbol"])}</a></td><td>{esc(p["dex"])}</td>'
                       f'<td class="n">{money(p["volume_24h"])}</td><td class="n {_cls(p["change_24h"])}">{pct(p["change_24h"])}</td></tr>' for p in tr["top"])
        ratio = f' · buy/sell {tr["buy_sell_ratio"]}' if tr["buy_sell_ratio"] else ""
        pools_html = (f'<div class="card"><h2>🔥 Trending pools</h2><p class="muted">{tr["younger_than_24h"]} of {tr["pools"]} are under 24h old{ratio}</p>'
                      f'<table>{rows}</table></div>')
    launch_html = ""
    if lf:
        rows = "".join(f'<tr><td>{esc(d["dex"])}</td><td class="n">{d["count"]}</td><td class="n">{d["share_pct"]}%</td></tr>' for d in lf["by_dex"])
        launch_html = (f'<div class="card"><h2>🚀 Launch funnel</h2><div class="big">{lf["liquid"]}/{lf["pools"]}</div>'
                       f'<p>newest pools hold over $10K liquidity ({lf["liquid_pct"]}%).</p><table>{rows}</table></div>')
    charts = (history_svg(history, "up_pct", "Breadth: % of top Solana tokens up in 24h")
              + history_svg(history, "meme_vs_sol_pp", "Memecoins vs SOL, 24h (percentage points)")
              + history_svg(history, "liquid_pct", "Launch funnel: % of newest pools with >$10K liquidity"))
    archive = " · ".join(f'<a href="data/{esc(d["date"])}.json">{esc(d["date"])}</a>' for d in reversed(history[-14:]))
    thread = esc("\n\n---\n\n".join(x_thread(r)))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Solana Daily Pulse — {esc(r['date'])}</title>
<meta name="description" content="A daily, plain-language recap of the Solana market built on CoinGecko API data and Solana RPC.">
<style>{CSS}</style></head><body><main>
<span class="pill">Updated daily · {esc(r['date'])} UTC</span>
<h1>☀️ Solana Daily Pulse</h1>
<p class="muted">What moved on Solana in the last 24 hours, and what it means. Built on CoinGecko API (aggregated + onchain DEX data) and live Solana RPC.</p>
<div class="card"><h2>What it means today</h2><ul class="take">{take}</ul></div>
<div class="grid">{''.join(cards)}</div>
<div class="grid">{movers_html}</div>
<div class="grid">{dex_html}{pools_html}{launch_html}</div>
<div class="card" style="margin-top:18px"><h2>Trends across days</h2><div class="grid">{charts}</div></div>
<div class="card" style="margin-top:18px"><h2>Ready-to-post X thread</h2><textarea readonly>{thread}</textarea></div>
<footer><p>{CG_ATTRIBUTION}: prices, market data and onchain DEX data from the <a href="{CG_URL}">CoinGecko API</a>. Network data from Solana mainnet RPC.
Not financial advice. Archive: {archive}</p></footer>
</main></body></html>"""


def history_point(r):
    """Compact per-day metrics used by the trend charts."""
    return {
        "date": r["date"],
        "sol_price": (r.get("sol") or {}).get("price"),
        "up_pct": (r.get("breadth") or {}).get("up_pct"),
        "meme_vs_sol_pp": (r.get("meme") or {}).get("vs_sol_pp"),
        "liquid_pct": (r.get("launches") or {}).get("liquid_pct"),
        "tps_user": (r.get("network") or {}).get("tps_user"),
    }


def dumps(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)
