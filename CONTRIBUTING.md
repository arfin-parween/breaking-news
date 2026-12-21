# Contributing

Thanks for helping out! First-time contributors are welcome.

## Pick something to work on

- Look for issues labelled [`good first issue`](https://github.com/arfin-parween/breaking-news/issues?q=is%3Aopen+label%3A%22good+first+issue%22) or [`help wanted`](https://github.com/arfin-parween/breaking-news/issues?q=is%3Aopen+label%3A%22help+wanted%22). If there are none, open one with your idea or the bug you found.
- Comment on the issue before you start, so two people don't do the same work.
- For anything bigger than a small fix, wait for an answer before you write the code.

## Set up

You need Python 3.9 or newer. If `python3` isn't found, use `python`, or the other way round. There's nothing to install. Fork the repo on GitHub, then:

```bash
git clone https://github.com/<your-username>/breaking-news
cd breaking-news
git switch -c my-change
```

## Check your change

The example has a broken version and a fixed one. Run the check on both, each time from the top folder of the repo.

The broken version:

```bash
cd examples/ratekit
python3 ../../scripts/apidiff.py v1.4 next  --changelog next/CHANGELOG.md
```

You should see **0 of 17** changes named, and the version needs 2.0.0.

The fixed version:

```bash
cd examples/ratekit
python3 ../../scripts/apidiff.py v1.4 fixed --changelog fixed/CHANGELOG.md
```

You should see **17 of 17** named, 2.0.0 is enough.

Then run `git status` to confirm that only the files you meant to change have changed.

## Open a pull request

- Keep each PR to one fix or feature.
- Write `Fixes #<issue number>` in the description if it closes an issue.
- Say what you changed and paste the last lines of both checks.
- If you change an option or the output, update `SKILL.md` and `README.md` too.

## Guidelines

- It reads code without running it. Please keep it that way.
- The scripts use only what comes with Python. Please don't add dependencies.
- Keep it working on Windows, macOS and Linux.

## Where things are

| Path | What it is |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `scripts/apidiff.py` | Compares the public code of two versions |
| `references/` | Details Claude reads when it needs them |
| `examples/ratekit` | The demo from the README |
| `evals/` | Test cases for the skill itself |
