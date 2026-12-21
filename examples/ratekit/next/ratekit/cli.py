import argparse
import json
import sys

from .client import Client, RatekitError
from .formatting import format_amount


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ratekit", description="Convert an amount between currencies.")
    ap.add_argument("amount", type=float)
    ap.add_argument("source", metavar="FROM")
    ap.add_argument("target", metavar="TO")
    ap.add_argument("--date", help="historical rate for this date (YYYY-MM-DD)")
    ap.add_argument("--format", choices=["table", "json"], default="json")
    ap.add_argument("--output", "-o", help="write the result to this file instead of stdout")
    ap.add_argument("--no-cache", action="store_true", help="always fetch a fresh rate")
    a = ap.parse_args(argv)
    try:
        result = Client(cache=not a.no_cache).convert(a.amount, a.source, a.target, on=a.date)
    except RatekitError as e:
        print(f"ratekit: {e}", file=sys.stderr)
        return 1
    text = json.dumps({"amount": str(result), "currency": a.target}) if a.format == "json" \
        else format_amount(result, a.target)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
