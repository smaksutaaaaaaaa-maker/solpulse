# ☀️ Solana Daily Pulse

**A daily, plain-language recap of the Solana market: what moved in the last 24 hours, and what it means.**

Every morning a GitHub Action pulls fresh data from the CoinGecko API and Solana mainnet RPC, turns it into
seven short takeaways, posts them to a Telegram channel and publishes a web report with trend charts and a ready-to-post X thread.

- 🌐 Live report: https://smaksutaaaaaaaa-maker.github.io/solpulse/
- 📣 Telegram channel: _link added after the first live run_
- 🎥 Demo video: _link added before submission_

Built for the **CoinGecko API × Superteam Solana Hackathon — Long Tail track: Analytics, Data & Media** (December 2026).
This is a new project: everything in this repo was written from 5 December 2026.

## Who it is for

People who hold or trade Solana tokens but don't have time to watch dashboards all day:
community managers, newsletter writers, small funds and curious holders.
They get the five-minute version every morning: *Is it a risk-on day? Are memecoins beating SOL?
Where is the trading actually happening? How many brand-new pools are real?*

## What a recap contains

| Section | Question it answers | Source |
|---|---|---|
| **SOL** | Price, 24h and 7d change, 7-day sparkline | CoinGecko `/coins/markets` |
| **Ecosystem breadth** | How many of the top Solana-ecosystem tokens rose, and did the median token beat SOL? | CoinGecko `/coins/markets?category=solana-ecosystem` |
| **Memecoin heat** | Did the Solana memecoin sector beat or trail SOL (in percentage points)? | CoinGecko `/coins/categories` |
| **Top movers** | Biggest gainers and losers, only tokens with > $1M daily volume (no illiquid noise) | CoinGecko `/coins/markets` |
| **Where Solana trades** | DEX share of volume across the 20 busiest pools | CoinGecko onchain `/onchain/networks/solana/pools` |
| **Trending pools** | How many trending pools are under 24 hours old, and whether buyers or sellers lead | CoinGecko onchain `/onchain/networks/solana/trending_pools` |
| **Launch funnel** | Of the 100 newest pools, which launchpad they came from and how many hold > $10K liquidity | CoinGecko onchain `/onchain/networks/solana/new_pools` |
| **Network** | User (non-vote) TPS vs total TPS, epoch progress | Solana RPC `getRecentPerformanceSamples`, `getEpochInfo` |
| **Trends across days** | Breadth, memecoins vs SOL, launch-funnel quality over time | Daily archive in `docs/history.json` |

The takeaways are rule-based: every sentence is computed from the numbers shown next to it, so nothing is invented.

## How CoinGecko API is used

CoinGecko data drives every section except network health:

- **Aggregated market data:** `/coins/markets` (Solana-ecosystem category, with 7-day sparkline) for SOL, breadth and top movers; `/coins/categories` for the memecoin sector.
- **Onchain DEX data for the `solana` network:** `/onchain/networks/solana/pools` (sorted by 24h volume), `/onchain/networks/solana/trending_pools` and `/onchain/networks/solana/new_pools` (5 pages, 100 pools), with `include=base_token,dex`.
- Works with an Analyst/Pro key (`pro-api.coingecko.com`) or a free Demo key (`COINGECKO_PLAN=demo`).
- Every output shows **"Data by CoinGecko"** with a link to the CoinGecko API, following the attribution guide.

## How Solana is used

- **Solana onchain data** in two ways: CoinGecko's onchain endpoints for Solana DEX pools (Raydium, Orca, Meteora, PumpSwap, Pump.fun…), and direct calls to **Solana mainnet JSON-RPC** for live network health:
  `getRecentPerformanceSamples` (total vs non-vote transactions → real user TPS) and `getEpochInfo` (epoch progress).
- The whole report is about the Solana market: ecosystem tokens, Solana memecoins, Solana DEXes and Solana launchpads.

## Run it yourself

Requirements: Python 3.10+ only (standard library, no packages to install).

```bash
git clone https://github.com/smaksutaaaaaaaa-maker/solpulse
cd solpulse

# 1) Try it offline on bundled sample data (no keys needed)
python main.py --sample --out /tmp/pulse && open /tmp/pulse/index.html

# 2) Live data
cp .env.example .env        # then put your CoinGecko key into .env
python main.py --no-telegram

# 3) Tests (15 unit tests, offline)
python -m unittest -v tests.test_solpulse
```

### Daily automation (GitHub Actions + Pages)

1. Fork the repo. In **Settings → Secrets and variables → Actions** add the secret `COINGECKO_API_KEY`
   (and optionally `TELEGRAM_BOT_TOKEN`), plus variables `COINGECKO_PLAN` (`pro` or `demo`) and `TELEGRAM_CHAT_ID` (e.g. `@yourchannel`).
2. In **Settings → Pages**, deploy from branch `main`, folder `/docs`.
3. Run the **Daily Solana Pulse** workflow once from the Actions tab. After that it runs every day at 07:17 UTC.

Keys live only in GitHub secrets or your local `.env` (git-ignored). Never commit them.

## Project layout

```
main.py                    # collect → analyse → publish (site, JSON archive, X thread) → Telegram
solpulse/coingecko.py      # CoinGecko API client (pro/demo)
solpulse/solana_rpc.py     # Solana JSON-RPC network snapshot
solpulse/analysis.py       # pure functions that compute the recap and takeaways
solpulse/render.py         # Telegram HTML, X thread, static web page with SVG charts
solpulse/telegram.py       # Telegram Bot API sender
tests/                     # unit tests + sample fixtures
docs/                      # the published site (index.html, history.json, data/YYYY-MM-DD.json)
.github/workflows/daily.yml
```

## Screenshots

_Added after the first live runs._

---

Data by CoinGecko: prices, market data and onchain DEX data from the [CoinGecko API](https://www.coingecko.com/en/api).
Network data from Solana mainnet RPC. Not financial advice. MIT License.
