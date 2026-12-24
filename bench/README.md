# The benchmark

Four small Python codebases the agent reviews, one at a time, each as its own folder:

| Codebase | What it is | Planted bugs |
| --- | --- | --- |
| `invoicing` | Customers, invoices and coupons in SQLite | 5 |
| `filesync` | A backup command line: sync, pack, restore, push with rsync | 5 |
| `metrics` | A nightly job turning a request log into a latency report | 5 |
| `ratelimit` | A token-bucket rate limiter | none: the clean codebase |

The 15 bugs span correctness (4), security (5), reliability (3) and performance (3). They're the
kind an engineer really writes, with no hints in names or comments, and nothing a linter would
flag. Every codebase runs, and its own tests pass, bugs and all.

**The answers** are in [`answer_key.json`](answer_key.json): each bug's file, line range,
category and description. The agent can't see them: it reviews `codebases/<name>/` only, and its
guard refuses anything outside that folder.

**Each bug is real.** `tests/test_planted_bugs_are_real.py` makes every one of them go wrong: the
SQL injection leaks every customer, the restore writes outside its folder, the push retries
forever, and so on.

**Frozen.** The key and the codebases are fingerprinted in [`frozen.json`](frozen.json), and
`tests/test_frozen.py` fails if either changes: editing the answers (or the code they point at)
after seeing a score would make the score meaningless. A genuine mistake can be fixed, with its
reason in the build log and every earlier run re-scored.

**Why a clean codebase?** Catching bugs is half the job. A reviewer that flags problems in sound
code wastes people's time, so every finding in `ratelimit` counts as a false alarm.
