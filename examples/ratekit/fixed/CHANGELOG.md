# Changelog

## 2.0.0

This release adds caching and cleans up names. Several of those renames break existing code: read **Breaking changes** before upgrading.

### Breaking changes

- **Python 3.10 or newer** is required (was 3.8).
- **`convert()` parameters renamed**: `from_currency` is now `source`, `to_currency` is now `target`. This applies to `ratekit.convert()` and `Client.convert()`. Positional calls still work; keyword calls fail:
  ```python
  convert(10, from_currency="EUR", to_currency="USD")   # 1.x
  convert(10, source="EUR", target="USD")               # 2.0
  ```
- **`date` is now the keyword-only `on`** in `convert()` and `get_rate()` (module functions and `Client` methods): `get_rate("EUR", "USD", "2024-01-31")` becomes `get_rate("EUR", "USD", on="2024-01-31")`.
- **`RateError` renamed to `RatekitError`**. Update `except RateError:` clauses: with the old name the import fails.
- **`format_money()` moved and renamed** to `format_amount()` in `ratekit.formatting` (also exported as `ratekit.format_amount`). The `ratekit.utils` module is gone.
- **Environment variable `RATEKIT_KEY` renamed to `RATEKIT_API_KEY`.** `RATEKIT_KEY` is no longer read: if you only set the old name, requests go out without a key and fail.
- **CLI: `--out` renamed to `--output`** (short form `-o`). `--out` still works for now only because argparse accepts abbreviations of `--output`; it will stop working as soon as another option starting with `--out` is added. Update scripts and cron jobs now.

### Behaviour changes (same call, different result)

- **Results are rounded to 2 decimal places** (`DEFAULT_PRECISION` 4 -> 2). `convert(1, "EUR", "JPY")` that returned `161.2345` now returns `161.23`. If you need more, round the rate yourself with `get_rate()`.
- **`Client` timeout is now 10 seconds** (was 30). Pass `Client(timeout=30)` to keep the old value.
- **CLI output defaults to JSON** (`--format` default `table` -> `json`). Pass `--format table` for the old output.

### Added

- Rate caching for 5 minutes (`CACHE_SECONDS`), on by default: `Client(cache=False)` to turn it off, `Client.clear_cache()` to empty it, `--no-cache` on the command line.
- `RatekitError`, `format_amount()`, `--output`, and the `RATEKIT_API_KEY` variable, as described above.
- Type hints.

### Upgrading from 1.x

1. Rename `RATEKIT_KEY` to `RATEKIT_API_KEY` wherever it is set (shell profiles, CI secrets, deployment config).
2. Search your code for `from_currency=`, `to_currency=`, `date=`, `RateError`, `format_money` and `ratekit.utils`, and update them as shown above.
3. Replace `--out` with `--output` in scripts, and add `--format table` where something parses the table output.
4. Check anything that depends on 4-decimal results.

## 1.4.0

### Added
- `--out` option to write the result to a file.
- Historical rates with `date=` / `--date`.

## 1.3.0

### Added
- `format_money()` with symbols for USD, EUR, GBP, INR and JPY.
