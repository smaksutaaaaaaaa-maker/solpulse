"""CoinGecko API client: only the endpoints SolPulse needs.

Works with a Pro/Analyst key (COINGECKO_API_KEY + COINGECKO_PLAN=pro)
or a free Demo key (COINGECKO_PLAN=demo).
"""
import urllib.parse

from .http import request_json

BASES = {
    "pro": ("https://pro-api.coingecko.com/api/v3", "x-cg-pro-api-key"),
    "demo": ("https://api.coingecko.com/api/v3", "x-cg-demo-api-key"),
}

MEME_CATEGORY = "solana-meme-coins"


class CoinGecko:
    def __init__(self, api_key, plan="pro", fetch=request_json):
        if plan not in BASES:
            raise ValueError(f"COINGECKO_PLAN must be one of {sorted(BASES)}")
        self.base, self.header = BASES[plan]
        self.api_key = api_key
        self._fetch = fetch

    def get(self, path, **params):
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{self.base}{path}" + (f"?{query}" if query else "")
        return self._fetch(url, headers={self.header: self.api_key} if self.api_key else {})

    # --- aggregated market data -------------------------------------------------
    def solana_ecosystem_markets(self, per_page=100):
        return self.get(
            "/coins/markets",
            vs_currency="usd",
            category="solana-ecosystem",
            order="market_cap_desc",
            per_page=per_page,
            page=1,
            sparkline="true",
            price_change_percentage="24h,7d",
        )

    def categories(self):
        return self.get("/coins/categories", order="market_cap_desc")

    # --- onchain (DEX) data for the Solana network -------------------------------
    def trending_pools(self):
        return self.get("/onchain/networks/solana/trending_pools", include="base_token,dex")

    def top_pools(self):
        return self.get("/onchain/networks/solana/pools", include="base_token,dex", sort="h24_volume_usd_desc")

    def new_pools(self, pages=5):
        data, included = [], []
        for page in range(1, pages + 1):
            resp = self.get("/onchain/networks/solana/new_pools", include="base_token,dex", page=page)
            data.extend(resp.get("data") or [])
            included.extend(resp.get("included") or [])
        return {"data": data, "included": included}
