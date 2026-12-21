"""Try code written for ratekit 1.4 against another version, without network access.

  python v1_caller.py v1.4      # every call works
  python v1_caller.py next      # what breaks for people who upgrade

Calls are bound to the real signatures (inspect.signature().bind), so a call that would
fail with TypeError fails here the same way, but no request is sent.
"""
import contextlib
import importlib
import inspect
import io
import sys

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else "v1.4")
sys.dont_write_bytecode = True

checks = []


def check(label, fn):
    try:
        fn()
        checks.append((label, "ok", ""))
    except SystemExit:
        checks.append((label, "BREAKS", "argparse: unrecognized arguments"))
    except Exception as e:  # noqa: BLE001
        checks.append((label, "BREAKS", f"{type(e).__name__}: {e}"))


def imp(stmt):
    return lambda: exec(stmt, {})


def bind(path, *args, **kwargs):
    def run():
        mod, _, attr = path.rpartition(".")
        obj = importlib.import_module(mod)
        for part in attr.split("/"):
            obj = getattr(obj, part)
        inspect.signature(obj).bind(*args, **kwargs)
    return run


def cli(*argv):
    def run():
        cli = importlib.import_module("ratekit.cli")
        import argparse
        parsed = {}
        orig = argparse.ArgumentParser.parse_args

        def capture(self, args=None, namespace=None):
            parsed["ns"] = orig(self, args, namespace)
            raise KeyboardInterrupt  # stop before any request
        argparse.ArgumentParser.parse_args = capture
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                cli.main(list(argv))
        except KeyboardInterrupt:
            pass
        finally:
            argparse.ArgumentParser.parse_args = orig
    return run


check("from ratekit import convert, get_rate, Client", imp("from ratekit import convert, get_rate, Client"))
check("from ratekit import RateError", imp("from ratekit import RateError"))
check("from ratekit import format_money", imp("from ratekit import format_money"))
check("from ratekit.utils import format_money", imp("from ratekit.utils import format_money"))
check('convert(10, "EUR", "USD")', bind("ratekit.convert", 10, "EUR", "USD"))
check('convert(10, from_currency="EUR", to_currency="USD")',
      bind("ratekit.convert", 10, from_currency="EUR", to_currency="USD"))
check('get_rate("EUR", "USD", "2024-01-31")', bind("ratekit.get_rate", "EUR", "USD", "2024-01-31"))
check('Client(timeout=30).convert(10, "EUR", "USD", date="2024-01-31")',
      bind("ratekit.Client/convert", None, 10, "EUR", "USD", date="2024-01-31"))
check("ratekit 10 EUR USD --out result.txt", cli("10", "EUR", "USD", "--out", "result.txt"))

width = max(len(c[0]) for c in checks)
for label, status, detail in checks:
    print(f"{status:<7} {label:<{width}}  {detail}")
broken = sum(1 for c in checks if c[1] != "ok")
print(f"\n{broken} of {len(checks)} calls written for 1.4 break on this version.")
