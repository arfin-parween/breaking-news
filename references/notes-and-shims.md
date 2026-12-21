# Release notes template, and compatibility shims

## Template

```markdown
## 2.0.0 - 2026-12-19

One line: what this release is for, and "read Breaking changes before upgrading" if there are any.

### Breaking changes
- **<exact name> <what happened>.** Who is affected. What to do:
  ```python
  old_call(...)   # 1.x
  new_call(...)   # 2.0
  ```

### Behaviour changes
- **<what> now <new behaviour>** (was <old>). Example: `f(1)` returned `X`, now returns `Y`.
  To keep the old behaviour: <how>.

### Deprecated
- `<old name>` still works and warns; it will be removed in <version>. Use `<new name>`.

### Added
### Fixed

### Upgrading from 1.x
1. Search for `<old names>` and replace them as above.
2. Rename env var / config key / flag `<old>` to `<new>` wherever it is set.
3. Check anything that depends on <behaviour change>.
```

Write names exactly as users see them in their code and error messages: `from_currency`, `RateError`, `--out`, `RATEKIT_KEY`. That is what they search for.

Leave out what users can't act on: "refactored", "improved performance" (unless measured: "conversions are 3x faster with caching"), "code cleanup", "modernized".

## Semver

| Change | Version |
|---|---|
| anything in Breaking changes | major (`1.4.0` -> `2.0.0`); while `0.x`, minor (`0.4.0` -> `0.5.0`) |
| new features, deprecations, behaviour changes users opted into | minor |
| bug fixes only | patch |

A behaviour change users didn't opt into (a default changed) is breaking for anyone relying on the old value. Treat it as breaking unless the old behaviour was a bug.

## Shims: break nothing, deprecate instead

### Renamed parameter

```python
import functools, warnings

def renamed(**old_to_new):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for old, new in old_to_new.items():
                if old in kwargs:
                    warnings.warn(f"{fn.__name__}(): '{old}' is deprecated, use '{new}'",
                                  DeprecationWarning, stacklevel=2)
                    kwargs[new] = kwargs.pop(old)
            return fn(*args, **kwargs)
        return wrapper
    return deco

@renamed(from_currency="source", to_currency="target", date="on")
def convert(amount, source, target, *, on=None): ...
```

### Positional argument made keyword-only

Accept `*args` for one release and warn when the old position is used, or keep it positional-or-keyword until the next major.

### Renamed class or exception

```python
class RatekitError(Exception): ...
RateError = RatekitError   # deprecated alias: except RateError keeps working
```

### Moved function or module

```python
# ratekit/utils.py (kept for one major version)
import warnings
from .formatting import format_amount

def format_money(*args, **kwargs):
    warnings.warn("ratekit.utils.format_money is deprecated, use ratekit.format_amount",
                  DeprecationWarning, stacklevel=2)
    return format_amount(*args, **kwargs)
```

For many moved names, a module-level `__getattr__` (PEP 562) can warn and forward.

### Renamed environment variable

```python
key = os.environ.get("RATEKIT_API_KEY")
if key is None and "RATEKIT_KEY" in os.environ:
    warnings.warn("RATEKIT_KEY is deprecated, set RATEKIT_API_KEY", DeprecationWarning)
    key = os.environ["RATEKIT_KEY"]
```

### Renamed CLI option

```python
ap.add_argument("--output", "-o", "--out", dest="output", help="...")  # --out kept as an alias
```

Don't rely on argparse abbreviations to keep an old flag working: adding any option with the same prefix breaks it. Set `allow_abbrev=False` on new parsers.

### Changed default

Keep the old default for one release and warn when the caller didn't pass the argument explicitly (use a sentinel default), then switch in the next major.
