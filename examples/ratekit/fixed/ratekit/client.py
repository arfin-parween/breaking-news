import json
import os
import time
import urllib.error
import urllib.request
from decimal import ROUND_HALF_UP, Decimal

API_URL = "https://api.rates.example.com/v1"
DEFAULT_PRECISION = 2
CACHE_SECONDS = 300


class RatekitError(Exception):
    """The rate service could not give a rate."""


class Client:
    def __init__(self, api_key: str | None = None, timeout: float = 10, cache: bool = True):
        self.api_key = api_key or os.environ.get("RATEKIT_API_KEY")
        self.timeout = timeout
        self._cache = {} if cache else None

    def get_rate(self, base: str, quote: str, *, on: str | None = None) -> Decimal:
        key = (base, quote, on)
        if self._cache is not None and key in self._cache:
            value, stored = self._cache[key]
            if time.monotonic() - stored < CACHE_SECONDS:
                return value
        path = f"/rates/{on or 'latest'}?base={base}&quote={quote}"
        req = urllib.request.Request(API_URL + path, headers={"Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                value = Decimal(str(json.loads(resp.read())["rate"]))
        except (urllib.error.URLError, KeyError, ValueError) as e:
            raise RatekitError(f"no rate for {base}/{quote}: {e}") from e
        if self._cache is not None:
            self._cache[key] = (value, time.monotonic())
        return value

    def convert(self, amount, source: str, target: str, *, on: str | None = None) -> Decimal:
        rate = self.get_rate(source, target, on=on)
        exp = Decimal(1).scaleb(-DEFAULT_PRECISION)
        return (Decimal(str(amount)) * rate).quantize(exp, ROUND_HALF_UP)

    def clear_cache(self) -> None:
        if self._cache is not None:
            self._cache.clear()


_default: Client | None = None


def _client() -> Client:
    global _default
    if _default is None:
        _default = Client()
    return _default


def get_rate(base: str, quote: str, *, on: str | None = None) -> Decimal:
    return _client().get_rate(base, quote, on=on)


def convert(amount, source: str, target: str, *, on: str | None = None) -> Decimal:
    return _client().convert(amount, source, target, on=on)
