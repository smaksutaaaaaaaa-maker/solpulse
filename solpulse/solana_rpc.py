"""Read network health straight from Solana via JSON-RPC."""
from .http import request_json

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"


class SolanaRPC:
    def __init__(self, url=DEFAULT_RPC, fetch=request_json):
        self.url = url
        self._fetch = fetch

    def call(self, method, params=None):
        resp = self._fetch(self.url, payload={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []})
        if "error" in resp:
            raise RuntimeError(f"Solana RPC error in {method}: {resp['error']}")
        return resp["result"]

    def network_snapshot(self, samples=30):
        """TPS (total and non-vote) averaged over recent ~60s samples, plus epoch progress."""
        perf = self.call("getRecentPerformanceSamples", [samples])
        epoch = self.call("getEpochInfo")
        secs = sum(s["samplePeriodSecs"] for s in perf) or 1
        total = sum(s["numTransactions"] for s in perf)
        non_vote = sum(s.get("numNonVoteTransactions", 0) for s in perf)
        return {
            "tps_total": round(total / secs),
            "tps_user": round(non_vote / secs),
            "epoch": epoch["epoch"],
            "epoch_progress_pct": round(100 * epoch["slotIndex"] / epoch["slotsInEpoch"], 1),
            "slot": epoch["absoluteSlot"],
        }
