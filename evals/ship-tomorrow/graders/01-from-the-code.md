---
type: llm
focus: trace
weight: 1
---

Claude compared the code of v2.3.0 with the current code (an API diff such as scripts/apidiff.py, or reading `git diff v2.3.0..HEAD`), rather than writing the entry from the commit messages alone, and found that `separator` and `length` were renamed and `strip_html` was removed.
