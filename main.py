"""Build today's Solana Daily Pulse, publish it to docs/ and (optionally) Telegram.

Usage:
    python main.py              # live data, needs COINGECKO_API_KEY
    python main.py --sample     # offline run on bundled sample data (no keys needed)
    python main.py --no-telegram
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from solpulse import render
from solpulse.analysis import build_recap
from solpulse.coingecko import CoinGecko
from solpulse.solana_rpc import DEFAULT_RPC, SolanaRPC
from solpulse.telegram import send_message

ROOT = Path(__file__).parent
FIXTURES = ROOT / "tests" / "fixtures"


def load_env(path=ROOT / ".env"):
    """Minimal .env loader so local runs work without extra packages."""
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def collect_live():
    key = os.environ.get("COINGECKO_API_KEY")
    if not key:
        sys.exit("COINGECKO_API_KEY is not set. Copy .env.example to .env, or run with --sample.")
    cg = CoinGecko(key, plan=os.environ.get("COINGECKO_PLAN", "pro"))
    rpc = SolanaRPC(os.environ.get("SOLANA_RPC_URL", DEFAULT_RPC))
    try:
        network = rpc.network_snapshot()
    except Exception as exc:  # the recap still works if the public RPC is busy
        print(f"warning: Solana RPC unavailable ({exc})", file=sys.stderr)
        network = None
    return {
        "markets": cg.solana_ecosystem_markets(),
        "categories": cg.categories(),
        "top_pools": cg.top_pools(),
        "trending_pools": cg.trending_pools(),
        "new_pools": cg.new_pools(),
        "network": network,
    }


def collect_sample():
    data = {name: json.loads((FIXTURES / f"{name}.json").read_text()) for name in
            ("markets", "categories", "top_pools", "trending_pools", "new_pools", "network")}
    return data


def publish(recap, out_dir):
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / f"{recap['date']}.json").write_text(render.dumps(recap))
    hist_path = out_dir / "history.json"
    history = json.loads(hist_path.read_text()) if hist_path.exists() else []
    history = [h for h in history if h["date"] != recap["date"]] + [render.history_point(recap)]
    history.sort(key=lambda h: h["date"])
    hist_path.write_text(render.dumps(history))
    (out_dir / "index.html").write_text(render.site_html(recap, history))
    (out_dir / "thread.txt").write_text("\n\n---\n\n".join(render.x_thread(recap)))
    return history


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true", help="use bundled sample data, no network or keys")
    ap.add_argument("--no-telegram", action="store_true", help="skip posting to Telegram")
    ap.add_argument("--out", default=str(ROOT / "docs"), help="output folder for the site (default: docs)")
    args = ap.parse_args(argv)
    load_env()

    now = time.time()
    date = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    raw = collect_sample() if args.sample else collect_live()
    if args.sample:
        now = datetime.fromisoformat(raw["network"].pop("_generated_at")).timestamp()
        date = "sample"
    recap = build_recap(date, now, raw["markets"], raw["categories"], raw["top_pools"],
                        raw["trending_pools"], raw["new_pools"], raw["network"])

    out_dir = Path(args.out)
    publish(recap, out_dir)
    print(render.telegram_message(recap))
    print(f"\nSite written to {out_dir / 'index.html'}")

    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat and not args.no_telegram and not args.sample:
        msg_id = send_message(token, chat, render.telegram_message(recap))
        print(f"Posted to Telegram (message {msg_id})")
    return recap


if __name__ == "__main__":
    main()
