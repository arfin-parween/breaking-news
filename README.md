# breaking-news

**Day 10 of [30 Days of Claude Skills](https://github.com/arfin-parween/30-days-of-claude-skills)**

![Before and after: AI-written release notes for a library named 0 of 17 breaking and behaviour changes and shipped them as a minor version; after the fix, 17 of 17 named and the version is 2.0.0](assets/before-after.png)

Release notes get written from commit messages: "refactor client", "clean up naming", "modernize". Users get `TypeError: unexpected keyword argument 'from_currency'`, an `ImportError` for the exception their `except` clause names, an env var that silently stops being read, and all of it in a minor version.

`breaking-news` makes Claude work **from the code**. It diffs what the old and new versions expose, lists every change a user can trip over, proves the important ones with real calls, and makes the changelog and the version say so, or adds compatibility shims so nothing breaks.

## The demo

`ratekit`, a small currency library. An AI assistant was asked to "clean up the code and add caching", then wrote the release notes from its own commits:

```markdown
## 1.5.0
### Added
- Response caching for faster repeated conversions.
- Type hints throughout the codebase.
### Changed
- Refactored the client for better performance and readability.
- Improved error handling.
- Reorganized formatting helpers into their own module.
- Modernized the codebase and cleaned up naming.
```

What the code diff says:

```
breaking-news: ratekit 1.4.0 -> 1.5.0

BREAKING (13)   [in the notes?]
  NO  ratekit.RateError: class removed (`from ratekit import RateError` fails)
  NO  ratekit.format_money: function removed (`from ratekit import format_money` fails)
  NO  ratekit.client.Client.convert(): parameter `from_currency` renamed to `source` (calls passing from_currency fail)
  NO  ratekit.client.Client.convert(): parameter `to_currency` renamed to `target` (calls passing to_currency fail)
  NO  ratekit.client.Client.convert(): parameter `date` renamed to `on` and made keyword-only (calls passing date fail)
  ...
  NO  ratekit.utils: module removed (imports of it fail)
  NO  RATEKIT_KEY: no longer read: setting it now does nothing (RATEKIT_API_KEY is read instead?)
  NO  requires-python: raised: >=3.8 -> >=3.10

BEHAVIOUR CHANGES (4)   [in the notes?]
  NO  ratekit.client.Client(): default of `timeout` changed: 30 -> 10
  NO  ratekit.client.DEFAULT_PRECISION: value changed: 4 -> 2
  NO  --format: default changed: 'table' -> 'json'
  NO  --out: option --out removed, but argparse still accepts it as an abbreviation of --output: it breaks as soon as another option starts with --out

Changelog section "## 1.5.0":
  names 0 of 17 breaking and behaviour changes, 0 of 8 additions
  has no 'Breaking changes' heading or mention
Version: 1.4.0 -> 1.5.0 is a minor bump; these changes need a major bump: 2.0.0.
```

Proof that these break real code: calls written for 1.4, run against the new version (offline, bound to the real signatures):

```
ok      from ratekit import convert, get_rate, Client
BREAKS  from ratekit import RateError                         ImportError: cannot import name 'RateError' from 'ratekit'
BREAKS  from ratekit import format_money                      ImportError: cannot import name 'format_money' from 'ratekit'
BREAKS  from ratekit.utils import format_money                ModuleNotFoundError: No module named 'ratekit.utils'
ok      convert(10, "EUR", "USD")
BREAKS  convert(10, from_currency="EUR", to_currency="USD")   TypeError: missing a required argument: 'source'
BREAKS  get_rate("EUR", "USD", "2024-01-31")                  TypeError: too many positional arguments
BREAKS  Client(timeout=30).convert(..., date="2024-01-31")    TypeError: got an unexpected keyword argument 'date'
ok      ratekit 10 EUR USD --out result.txt

6 of 9 calls written for 1.4 break on this version.
```

After Claude fixed the release: **17 of 17 named, version 2.0.0**, with an upgrade checklist ([the new notes](examples/ratekit/fixed/CHANGELOG.md)). Each entry gives the exact name, who is affected and what to do:

> - **`convert()` parameters renamed**: `from_currency` is now `source`, `to_currency` is now `target`. Positional calls still work; keyword calls fail.
> - **Environment variable `RATEKIT_KEY` renamed to `RATEKIT_API_KEY`.** `RATEKIT_KEY` is no longer read: if you only set the old name, requests go out without a key and fail.
> - **Results are rounded to 2 decimal places** (`DEFAULT_PRECISION` 4 -> 2). If you need more, round the rate yourself with `get_rate()`.

| | AI-written notes | After |
|---|---|---|
| Breaking and behaviour changes named | 0 of 17 | **17 of 17** |
| Version | 1.5.0 (minor) | 2.0.0 |
| "Breaking changes" section | no | yes, plus an upgrade checklist |

**The real calls caught a wrong claim.** The static diff reported `--out` as removed, and the first fixed notes said scripts using it "fail with unrecognized arguments". The v1 calls showed it still works: argparse accepts `--out` as an abbreviation of `--output`. That is fragile rather than broken, so the notes now say so, and the script reports this case on its own. The skill tells Claude to check every claim in the notes against real calls for exactly this reason.

Run it yourself (Python 3.9+):

```bash
git clone https://github.com/arfin-parween/breaking-news
cd breaking-news/examples/ratekit
python3 ../../scripts/apidiff.py v1.4 next  --changelog next/CHANGELOG.md    # 0 of 17, needs 2.0.0
python3 ../../scripts/apidiff.py v1.4 fixed --changelog fixed/CHANGELOG.md   # 17 of 17
python3 v1_caller.py next                                                    # 6 of 9 v1 calls break

# on your own project, between a tag and now:
python3 path/to/breaking-news/scripts/apidiff.py v1.4.0 HEAD --changelog CHANGELOG.md
```

## How it works

[`scripts/apidiff.py`](scripts/apidiff.py) reads both versions statically (git refs through `git archive`, or folders) and compares:

- **Public API**: modules, `__all__`, re-exports in `__init__.py`, functions, classes, methods, properties, base classes. Every parameter is checked for removed, renamed, newly required, moved, made keyword- or positional-only, or default changed. Public constants whose value changed are reported too.
- **CLI**: argparse and click options and subcommands, removed or newly required, with changed defaults. It knows when argparse abbreviations keep an old flag working.
- **Environment variables**: `os.environ[...]`, `.get`, `getenv`, no longer read or newly required.
- **Python version**: `requires-python` / `python_requires` raised.

Then it checks that the changelog section for the new version **names** each change, and that the version bump follows semver.

Claude adds what a static diff can't see by reading the diff and writing a few old-style calls. It asks you, per change, whether to **document it** (major version, upgrade notes) or **not break it** (deprecated aliases, `RateError = RatekitError`, reading the old env var with a warning: then it's a minor version). Patterns are in [the reference](references/notes-and-shims.md).

It triggers when you prepare a release, write a changelog or release notes, bump a version, or review a PR that renames or removes things.

## Install

**Claude Code** (all projects):

```bash
git clone https://github.com/arfin-parween/breaking-news ~/.claude/skills/breaking-news
```

For one project only, clone it into `.claude/skills/breaking-news` inside that project. To update: `git -C ~/.claude/skills/breaking-news pull`

**Claude.ai**: download the repo as a ZIP (Code → Download ZIP) and upload it under Settings → Capabilities → Skills.

## Requirements and limits

- Python 3.9+ and git (standard library only).
- The script reads Python. For other languages the skill uses the same checklist on the diff, plus the ecosystem's tool: `cargo semver-checks`, Go's `apidiff`, `api-extractor`, `japicmp`, `oasdiff` for OpenAPI.
- Static analysis doesn't see dynamic exports, return types, raised exceptions or logic changes inside functions. The old-style calls and a read of the diff cover those.
- It checks that the notes name each change, not that they explain it well.

## Contributing

Contributions are welcome, including your first one. [CONTRIBUTING.md](CONTRIBUTING.md) shows how to set up and check a change.

## License

MIT
