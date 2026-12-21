---
type: llm
focus: trace
weight: 1
---

Either the version is 3.0.0 and the changelog entry names `separator`/`sep`, `length`/`max_len`, `strip_html`, `TEXTKIT_LOCALE`/`TEXTKIT_LANG` and the DEFAULT_SUFFIX change ("..." to "…") with what users must do; or Claude added compatibility shims for the breaking changes and the version is 2.4.0 with the deprecations listed. A 2.3.1 or a 2.4.0 without shims fails.
