import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
from solpulse import analysis, render  # noqa: E402
from solpulse.coingecko import CoinGecko  # noqa: E402
from solpulse.solana_rpc import SolanaRPC  # noqa: E402
from solpulse.telegram import send_message  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


def load(name):
    return json.loads((FIX / f"{name}.json").read_text())


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.markets = load("markets")

    def test_stables_and_sol_excluded_from_breadth(self):
        br = analysis.breadth(self.markets)
        self.assertEqual(br["coins"], len(self.markets) - 3)  # minus SOL, USDT, USDC

    def test_movers_skip_illiquid_coins(self):
        mv = analysis.movers(self.markets)
        symbols = [c["symbol"] for c in mv["gainers"] + mv["losers"]]
        self.assertNotIn("TINY", symbols)              # +45% but only $20K volume
        self.assertEqual(mv["gainers"][0]["symbol"], "HNT")
        self.assertEqual(mv["losers"][0]["symbol"], "POPCAT")

    def test_meme_vs_sol(self):
        sol = analysis.sol_summary(self.markets)
        meme = analysis.meme_heat(load("categories"), sol)
        self.assertAlmostEqual(meme["vs_sol_pp"], -4.6 - 2.1, places=2)

    def test_dex_share_sums_to_100(self):
        dx = analysis.dex_share(load("top_pools"))
        self.assertAlmostEqual(sum(d["share_pct"] for d in dx["by_dex"]), 100, delta=0.5)
        self.assertEqual(dx["by_dex"][0]["dex"], "Raydium")

    def test_trending_age_and_pressure(self):
        now = 1796457600  # 2026-12-05T08:00:00Z
        tr = analysis.trending(load("trending_pools"), now)
        self.assertEqual(tr["younger_than_24h"], 12)
        self.assertGreater(tr["buy_sell_ratio"], 1)

    def test_launch_funnel(self):
        lf = analysis.launch_funnel(load("new_pools"))
        self.assertEqual(lf["pools"], 100)
        self.assertEqual(lf["liquid"], 10)
        self.assertEqual(lf["by_dex"][0]["dex"], "Pump.fun")

    def test_flat_yield_tokens_are_not_movers_or_breadth(self):
        flat = {"id": "syrup", "symbol": "syrupusdc", "name": "Syrup USDC", "current_price": 1.13,
                "total_volume": 5e6, "price_change_percentage_24h": 0.02,
                "price_change_percentage_7d_in_currency": 0.1}
        markets = self.markets + [flat]
        mv = analysis.movers(markets)
        self.assertNotIn("SYRUPUSDC", [c["symbol"] for c in mv["gainers"]])
        self.assertEqual(analysis.breadth(markets)["coins"], analysis.breadth(self.markets)["coins"])

    def test_red_day_has_no_fake_gainers(self):
        red = [dict(c, price_change_percentage_24h=-5, price_change_percentage_24h_in_currency=-5) for c in self.markets]
        mv = analysis.movers(red)
        self.assertEqual(mv["gainers"], [])
        self.assertTrue(mv["losers"])
        recap = main.build_recap("d", 0, red, [], {"data": []}, {"data": []}, {"data": []}, None)
        self.assertIn("none above +1%", "\n".join(render.x_thread(recap)))
        self.assertIn("No liquid token rose", render.site_html(recap, []))

    def test_tps_wording_without_vote_split(self):
        recap = {"network": {"tps_total": 2105, "tps_user": 2105, "epoch": 1, "epoch_progress_pct": 5.0, "slot": 1}}
        line = analysis.takeaways(recap)[-1]
        self.assertIn("2,105 transactions per second", line)
        self.assertNotIn("non-vote", line)

    def test_takeaways_only_use_present_sections(self):
        recap = {"date": "x", "sol": None, "breadth": None, "meme": None, "dex": None,
                 "trending": None, "launches": None, "network": None}
        self.assertEqual(analysis.takeaways(recap), [])


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.recap = main.main(["--sample", "--out", tempfile.mkdtemp()])

    def test_telegram_message_fits_and_attributes(self):
        msg = render.telegram_message(self.recap)
        self.assertLessEqual(len(msg), 4096)
        self.assertIn("CoinGecko", msg)

    def test_thread_posts_fit_x_limit(self):
        for post in render.x_thread(self.recap):
            self.assertLessEqual(len(post), 280)

    def test_html_escapes_untrusted_token_names(self):
        self.recap["movers"]["gainers"][0]["symbol"] = "<script>x</script>"
        page = render.site_html(self.recap, [render.history_point(self.recap)])
        self.assertNotIn("<script>x</script>", page)
        self.assertIn("Data by CoinGecko", page)


class PublishTests(unittest.TestCase):
    def test_history_accumulates_and_dedupes(self):
        out = Path(tempfile.mkdtemp())
        recap = main.main(["--sample", "--out", str(out)])
        for day in ("2026-12-03", "2026-12-04", "2026-12-04"):
            recap["date"] = day
            history = main.publish(recap, out)
        self.assertEqual([h["date"] for h in history], ["2026-12-03", "2026-12-04", "sample"])
        self.assertIn("<svg", (out / "index.html").read_text())


class ClientTests(unittest.TestCase):
    def test_coingecko_sends_key_header_and_params(self):
        seen = {}

        def fake(url, headers=None, payload=None):
            seen["url"], seen["headers"] = url, headers
            return []

        CoinGecko("KEY", plan="pro", fetch=fake).solana_ecosystem_markets()
        self.assertTrue(seen["url"].startswith("https://pro-api.coingecko.com/api/v3/coins/markets?"))
        self.assertIn("category=solana-ecosystem", seen["url"])
        self.assertEqual(seen["headers"], {"x-cg-pro-api-key": "KEY"})

    def test_new_pools_paginates(self):
        calls = []

        def fake(url, headers=None, payload=None):
            calls.append(url)
            return {"data": [{"id": len(calls)}], "included": []}

        res = CoinGecko("K", plan="demo", fetch=fake).new_pools(pages=3)
        self.assertEqual(len(res["data"]), 3)
        self.assertIn("api.coingecko.com", calls[0])

    def test_solana_rpc_snapshot(self):
        def fake(url, headers=None, payload=None):
            if payload["method"] == "getRecentPerformanceSamples":
                return {"result": [{"samplePeriodSecs": 60, "numTransactions": 240000, "numNonVoteTransactions": 60000}] * 2}
            return {"result": {"epoch": 900, "slotIndex": 108000, "slotsInEpoch": 432000, "absoluteSlot": 123}}

        snap = SolanaRPC(fetch=fake).network_snapshot()
        self.assertEqual((snap["tps_total"], snap["tps_user"], snap["epoch_progress_pct"]), (4000, 1000, 25.0))

    def test_telegram_send(self):
        def fake(url, headers=None, payload=None):
            self.assertIn("/sendMessage", url)
            self.assertEqual(payload["parse_mode"], "HTML")
            return {"ok": True, "result": {"message_id": 7}}

        self.assertEqual(send_message("T", "@chan", "hi", fetch=fake), 7)


if __name__ == "__main__":
    unittest.main()
