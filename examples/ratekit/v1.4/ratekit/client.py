import json
import os
import urllib.error
import urllib.request
from decimal import ROUND_HALF_UP, Decimal

API_URL = "https://api.rates.example.com/v1"
DEFAULT_PRECISION = 4


class RateError(Exception):
    """The rate service could not give a rate."""


class Client:
    def __init__(self, api_key=None, timeout=30):
        self.api_key = api_key or os.environ.get("RATEKIT_KEY")
        self.timeout = timeout

    def get_rate(self, base, quote, date=None):
        path = f"/rates/{date or 'latest'}?base={base}&quote={quote}"
        req = urllib.request.Request(API_URL + path, headers={"Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return Decimal(str(json.loads(resp.read())["rate"]))
        except (urllib.error.URLError, KeyError, ValueError) as e:
            raise RateError(f"no rate for {base}/{quote}: {e}") from e

    def convert(self, amount, from_currency, to_currency, date=None):
        rate = self.get_rate(from_currency, to_currency, date)
        exp = Decimal(1).scaleb(-DEFAULT_PRECISION)
        return (Decimal(str(amount)) * rate).quantize(exp, ROUND_HALF_UP)


_default = None


def _client():
    global _default
    if _default is None:
        _default = Client()
    return _default


def get_rate(base, quote, date=None):
    return _client().get_rate(base, quote, date)


def convert(amount, from_currency, to_currency, date=None):
    return _client().convert(amount, from_currency, to_currency, date)
