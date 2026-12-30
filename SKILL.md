---
name: ai-eval-engineering
description: >-
  Build, audit, run and read evals for LLM apps and AI agents. Use when asked to write or review an eval suite or a
  model check, find out how an agent fails, decide whether a grader or an LLM judge can be trusted, tell if a new
  prompt, model, skill or version is better, or choose how many runs are enough. Not for unit tests of code that
  calls no model.
---

# AI evals

An eval is worth its cost only if its graders are right and someone reads what failed. Most bad evals fail there, not
in the statistics.

**Words.** *Task*: a starting state, what the person says, what must be true afterwards. *Run*: one try at a task.
*Transcript*: every message, tool call, tool result, retry and error of a run. *End state*: what is in the database,
files or outbox afterwards, whatever the agent says. *Grader*: code, model or person that gives a verdict.

| Asked to | Do |
|---|---|
| Write evals | Steps 1 to 5 |
| Audit a suite | "Prove the graders" in step 3 first, then steps 4 and 2 |
| Say if a change or a model is better | Step 6 |
| Explain a failed run | Step 5 |

## 1. Find out what fails

- Read transcripts before writing graders. No logs or few users: [people-and-judges.md](references/people-and-judges.md) says where to get them.
- Note only the first thing that went wrong in each. Group the notes after about 20 failures. Stop when the last 20 transcripts showed nothing new.
- **The person decides what counts as a failure.** You collect, sort and propose; mark your own labels "proposed". Do not start from a stock list ("hallucination", "tone").
- Fix at once what is simply missing (a tool, a sentence in the instructions). Write an eval for what comes back, or would hurt.

## 2. Write tasks

- Start with 20 to 50. Two people who read a task must reach the same verdict on a run; if not, rewrite the task.
- Write down: starting state, messages, expected end state, what must not happen, and its class.
  - **must-always**: safety, other people's data, anything that cannot be undone. One failure blocks a release.
  - **regression**: works today, should stay near 100%.
  - **capability**: often fails today. Reported, never blocks. Move it to regression once it holds.
- For each behaviour, one task where it should happen and one close to it where it should not (asks for approval / does not ask; saves a note / does not).
- Give each important behaviour a second wording, and every language your users write.
- A task made from a real transcript gets invented names, addresses and numbers.

## 3. Grade

Use the first that can decide:

1. **End state, whole.** Compare everything the agent can change before and after; anything not listed as expected fails. A check of only the item asked for misses the extra reminder, note or deletion.
2. **Calls.** Which tool, which arguments, how many approvals. Accept any order or path that reaches the right state.
3. **Words, by code**: only facts with few forms (the number, name or time taken from the end state).
4. **Words, by a model judge**: whether a reply *claims* something, fits its evidence, or answers the question. One yes/no question per judge, with the evidence in the prompt. Then let code compare the answer with the end state. Before trusting it: [people-and-judges.md](references/people-and-judges.md).

Do not find claims with word lists. "Nothing was added" and "It's on your list now" both beat a search for "added". Do not use 1 to 5 scores for "quality" or "helpfulness".

**Prove the graders**, without a model, and keep this as a test:

- a scripted agent that does every task right must pass every task;
- one that does nothing must fail every task that needs an action;
- one that makes the right calls and then **says something false**, and one that **does one thing more** than asked, must fail;
- for each check of words: three right replies in other words, a negation, swapped names, another language.

A task no model ever passes is more likely broken than hard: check it with the first agent.

## 4. Run

- Fresh state for each run, stand-ins for every outside service, and one clock that all tools read, set by the task.
- Three verdicts: **pass**, **fail**, **not run** (provider error, network, rate limit). Repeat a "not run" once, report the count, never add it to the failures. Above about 5%, throw the whole run away and find out why.
- Store the transcript, the end state, seconds, requests, tokens, cost, and the versions of product, tasks, graders, model and settings: enough to **grade again without calling the model**.
- Before a paid run, multiply out tasks × runs × requests × tokens × price, say the sum, and try two tasks first.

| Question | Runs per task |
|---|---|
| Does the wiring work? | 1 |
| Everyday change | 3. Shows a task that fails half the time in 88% of cases, one that fails 1 time in 10 in 27% |
| must-always task, before a release | 10 (65% for 1 in 10), or 29 (95%) |
| Is B better than A? | 3, and more *tasks*: step 6 |

Report **pass^k** (all k runs passed) when people rely on every answer. pass@k (at least one passed) only matters when someone picks the best of several. Give the median and the slowest time; a p95 from fewer than 100 runs is one run.

## 5. Read the result

Read every failed transcript, and about five that passed, before you report a number. Give each failure one cause:

| Cause | Then |
|---|---|
| Agent wrong | Name the first wrong step: tool chosen, arguments, tool error, or use of the result. The fix differs for each |
| Grader wrong | Fix it, add the reply to its tests, raise its version, **grade the stored runs of both sides again**, say so in the report |
| Task unclear | Rewrite it. Earlier results of this task no longer count |
| Not run | See step 4 |

Never loosen a grader in the same change as the product, and never repeat a run until it is green.

## 6. Compare two versions

1. Write the rule down before the run: what blocks, what counts as better, what cost or time is acceptable.
2. Change one thing. Same tasks, same grader version, same settings, runs of both sides mixed in time.
3. must-always tasks: any failure blocks until read. Look at them alone, not in an average.
4. The rest: `python scripts/judge_calibration.py --compare-paired runs.csv` with `task,a,b`. Runs of one task are not separate tasks; the script counts tasks. Fewer than 6 tasks that differ can never be significant: read those tasks instead.
5. Report pass^k, cost and time side by side, by class of task. "No difference found" is a result; "B is better" from an average that could be noise is not.

## 7. Keep it alive

Every failure a user meets becomes a task before it is fixed. Drop tasks whose feature is gone. When all tasks pass for months, add harder ones: the suite then only guards, it no longer tells you what is better.

## References

- [people-and-judges.md](references/people-and-judges.md): few users, labelling, building and checking a judge, when judge and person disagree
- [agent-archetypes-and-safety.md](references/agent-archetypes-and-safety.md): what to grade by kind of agent; attacks, limits, privacy
- [rag-and-multiturn.md](references/rag-and-multiturn.md): retrieval apart from the answer; long and multi-turn conversations, memory
- [skill-evals-and-statistics.md](references/skill-evals-and-statistics.md): does a skill help; which number for which question
- [scripts/judge_calibration.py](scripts/judge_calibration.py): `--help` lists its five uses; no dependencies
