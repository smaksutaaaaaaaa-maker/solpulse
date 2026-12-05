"""Tiny JSON-over-HTTP helper (standard library only)."""
import json
import time
import urllib.error
import urllib.request

USER_AGENT = "SolPulse/1.0 (+https://github.com/smaksutaaaaaaaa-maker/solpulse)"


def request_json(url, headers=None, payload=None, retries=3, timeout=30):
    """GET (or POST when payload is given) a URL and return parsed JSON.

    Retries on network errors, 429 and 5xx with a short backoff.
    """
    data = json.dumps(payload).encode() if payload is not None else None
    hdrs = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    last_error = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code != 429 and exc.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Request failed after {retries} attempts: {url}") from last_error
