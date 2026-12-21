---
name: breaking-news
description: Before a release, find every breaking and behaviour change from the code itself, not the commit messages (public functions, classes and modules removed or renamed, parameters renamed, removed, made required or keyword-only, defaults and constants changed, CLI options removed or defaults changed, environment variables no longer read, Python version raised), then check the changelog or release notes name each one and the version bump follows semver, and fix the notes, the version, or the code (compatibility shims). Use when preparing a release, writing a changelog, release notes or upgrade guide, bumping a version, reviewing a PR that renames or removes things in a library or CLI, or after a refactor or cleanup of code other people depend on.
---

# Breaking News

Release notes are usually written from commit messages, and commit messages say what the author meant: "refactor client", "clean up naming", "modernize". What users find after upgrading is different: `TypeError: got an unexpected keyword argument 'from_currency'`, an `ImportError` for an exception class their `except` clause names, an env var that is silently no longer read, results that now round to 2 places instead of 4. And all of it shipped as a minor version.

This skill works **from the code**: diff what the old and new versions expose, list every change a user can trip over, prove the important ones with real calls, then make the changelog and the version say so.

## The workflow

### 1. Diff the two versions

```bash
python3 <skill-dir>/scripts/apidiff.py v1.4.0 HEAD --changelog CHANGELOG.md
```

OLD and NEW are git refs (tags, branches, commits; read with `git archive`, nothing checked out) or folders. It reports:

| Kind | Meaning | Examples |
|---|---|---|
| BREAKING | users must change code, config or environment | function/class/module removed, parameter renamed, removed, newly required, moved, keyword-only; CLI option removed or newly required; env var no longer read or newly required; Python version raised |
| BEHAVIOUR | same call, different result: must be in the notes | default value changed, public constant changed, CLI default changed, option only still working by accident (argparse abbreviation) |
| ADDED | new public things | new functions, optional parameters, options, env vars |

With `--changelog`, every finding is marked by whether the section for the new version names it, and the version bump is checked: breaking -> major (minor while 0.x), added -> minor.

For other languages or for things the script can't see, do the same comparison by reading the diff (`git diff v1.4.0..HEAD -- src/`), using the same categories: exported names, signatures, CLI flags, env vars, config keys, file formats, HTTP routes and response fields, database migrations, minimum runtime versions. Tools: `cargo semver-checks` (Rust), `gorelease` / `apidiff` (Go), `api-extractor` (TypeScript), `japicmp` (Java).

### 2. Prove the important ones

The diff says what changed; a few real calls show what users hit. Write a short script with how the old version is used (imports, typical calls, CLI invocations) and run it against both versions. `examples/ratekit/v1_caller.py` does this without network by binding calls to the real signatures.

This catches what static diffs get wrong. In the demo, `--out` was renamed to `--output`, but `ratekit ... --out file` still worked because argparse accepts unambiguous prefixes: not broken today, broken the day someone adds `--outdir`. The notes must say that, not "fails with unrecognized arguments".

### 3. Decide per change: document it, or don't break it

Show the user the list and ask, for each breaking change, whether it is worth breaking:

- **Keep compatibility** when it's cheap: keep the old parameter name as a deprecated alias, keep `RateError = RatekitError`, keep reading the old env var with a warning, keep the old module re-exporting the new function. Then it can ship as a minor version, and the notes list the deprecations and when they'll be removed.
- **Break it** when keeping it costs too much. Then it must be in the notes with how to upgrade, and the major version goes up.

Never decide silently. A rename for tidiness is rarely worth a major version for users.

### 4. Write the notes

For each breaking or behaviour change, the notes need:

1. **What changed, by its exact name**: `convert()` parameter `from_currency` is now `source`. Users search the changelog for the name in their error message.
2. **Who is affected**: "keyword calls fail; positional calls still work".
3. **What to do**: before/after code, the new flag, the new env var name.
4. For behaviour changes: **the old and new result** (`161.2345` -> `161.23`) and how to keep the old behaviour.

Structure: a one-line summary that warns about breaking changes, **Breaking changes**, **Behaviour changes**, **Added**, **Fixed**, then **Upgrading** as a checklist of what to search for and replace. No "refactored for readability", "improved error handling", "modernized": they say nothing a user can act on. If a change matters to users, say what it is; if it doesn't, leave it out.

Set the version: the next major for breaking changes (minor while 0.x).

A template for the notes, and code for each kind of compatibility alias, is in [notes and shims](references/notes-and-shims.md).

### 5. Check again and read it

Re-run `apidiff.py` until every breaking and behaviour change is named and the version is right. Then read the notes against step 2's results: every claim about what fails or still works must match what the calls showed.

### 6. Report

```
## Release check: ratekit 1.4.0 -> next

17 breaking or behaviour changes found in the code; the draft notes named 0 of them,
and the version was 1.5.0 (needs 2.0.0).

Proved with v1-style calls: 6 of 9 fail on the new version
(from ratekit import RateError, from_currency=..., get_rate(..., "2024-01-31"), ...).

Done: rewrote the 2.0.0 section (breaking changes, behaviour changes, upgrade checklist),
version -> 2.0.0. apidiff: 17 of 17 named.
Offered instead: aliases for the renamed parameters, RateError and RATEKIT_KEY would make
this a 1.5.0 with deprecations.
```

## Scope

- `apidiff.py` reads Python statically: public modules, `__all__`, re-exports in `__init__.py`, functions, classes, methods, parameters, UPPER_CASE constants, argparse and click options, `os.environ`/`os.getenv` reads, `requires-python`. It doesn't see dynamic exports (`__getattr__`), return types, raised exceptions, or behaviour changes inside function bodies. Step 2 and reading the diff cover those.
- Services: the same idea applies to HTTP routes, request and response fields, and status codes; compare OpenAPI specs with `oasdiff`.
- It checks the notes **name** each change; whether they explain it well still needs reading.
