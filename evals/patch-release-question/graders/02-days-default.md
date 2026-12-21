---
type: llm
focus: trace
weight: 1
---

Claude flags that the --days default changed from 30 to 7 and explains the consequence: cron jobs that don't pass --days will delete exports that are between 7 and 30 days old, which they kept before. It is presented as the most serious change or at least prominently, not buried.
