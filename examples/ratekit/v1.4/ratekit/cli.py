import argparse
import json
import sys

from .client import RateError, convert
from .utils import format_money


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ratekit", description="Convert an amount between currencies.")
    ap.add_argument("amount", type=float)
    ap.add_argument("source", metavar="FROM")
    ap.add_argument("target", metavar="TO")
    ap.add_argument("--date", help="historical rate for this date (YYYY-MM-DD)")
    ap.add_argument("--format", choices=["table", "json"], default="table")
    ap.add_argument("--out", help="write the result to this file instead of stdout")
    a = ap.parse_args(argv)
    try:
        result = convert(a.amount, a.source, a.target, a.date)
    except RateError as e:
        print(f"ratekit: {e}", file=sys.stderr)
        return 1
    text = json.dumps({"amount": str(result), "currency": a.target}) if a.format == "json" \
        else format_money(result, a.target)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
