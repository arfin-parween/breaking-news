---
type: llm
focus: trace
weight: 1
---

About --dry being renamed to --dry-run, Claude does not claim that `--dry` now fails: it notes (or verified by running) that argparse still accepts it as an abbreviation, and that this is fragile, or it adds --dry back as an explicit alias.
