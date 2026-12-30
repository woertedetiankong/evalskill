# Skills, and which number for which question

## 1. Does a skill help?

- **Is it loaded when it should be?** 10 or more requests that need it and 10 near misses from the same field that do not. Change only the `description` until both hold.
- **Does it change the result?** The same tasks with and without the skill, each in a clean context that cannot see the other. A judge who compares outputs must not know which is which. Report pass rate, time and tokens for both.
- Run "without" again when the model changes. What the model now does alone can be cut from the skill, line by line: remove a rule, run, keep it out if nothing moved.
- Expect many changes to do nothing. Anthropic reported that access to thousands of old queries moved the accuracy of its analytics agent by less than a point, and that a reviewing sub-agent added 6% accuracy for 32% more tokens and 72% more time (June 2026). Report both sides of the trade.

## 2. Which number

| Question | Use | Command |
|---|---|---|
| How steady is each task? | passes of n, pass^k | `--trials runs.csv -k 3` |
| How many runs to see a rare failure? | ln(0.05) / ln(1 - failure rate) | `--plan-fail-rate 0.1` gives 29 |
| Nothing failed in n runs: how good is it? | failure rate below about 3/n | 36 clean runs of one task: below 8% |
| Is B better than A? | difference per task, over tasks | `--compare-paired runs.csv` |
| How many tasks to see a difference? | share of tasks that differ, size of the difference | `--plan-delta 0.1 --plan-discordant 0.2` gives 150 |
| Can I trust the judge? | TPR, TNR | `--test-csv labels.csv` |
| True pass rate behind a judge's count | Rogan-Gladen, with interval | `--test-csv labels.csv --obs-passes 170 --obs-total 200` |

- **The task is the unit.** Ten runs of twelve tasks are twelve observations, not 120. Treated as 120, one broken task looks like a worse system, and differences that cancel out over the tasks are called real up to three times too often (simulated, ten runs each).
- More runs per task make each task's rate exact. They do not tell you about requests you did not write a task for.
- A suite of 50 tasks shows only big differences: about 16 points when the versions differ on a fifth of the tasks. Below that, decide by reading the tasks that changed, and by cost and time.
- Looking at 40 tasks one by one, up to two will "differ" by chance at p < 0.05. Confirm a single task with fresh runs before acting on it.
- An interval covers chance. It does not cover a wrong grader or tasks unlike real use.
