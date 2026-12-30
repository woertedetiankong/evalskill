# People and judges

## 1. Finding failures with few users

In this order; stop when you have about 20 failures you can name:

1. **Signs already stored**, which need no reading of private text: an answer stopped, an approval denied or left to expire, the same request sent again in other words, something undone within minutes, a tool error, a run at its limit, "sorry, that failed". Pull the conversations around them, with the person's consent.
2. **The team's own use.** Three to five people, 10 to 15 real errands each, over a few days. Ask them to write one line whenever something felt wrong.
3. **Made-up requests, built from a grid.** Write 3 or 4 dimensions where you expect trouble (feature, how clear the request is, language, length of conversation, what is already in the state), write 15 to 20 combinations by hand, then one request for each. Asking a model for "50 user queries" gives 50 versions of one query. Write down what you expect before running.
4. **Small changes to runs that passed**: change the goal midway, contradict the agent, leave out a detail, make a typo, switch language.
5. **Replay from the middle.** Cut a real conversation before the turn that went wrong and run the next answer 10 times. It shows how often it fails, and whether the conversation is to blame at all.

With many logs, read a mix: half with a sign of failure, a third where graders disagree or repeated runs differ, a fifth at random. With few failures (under 5%) read more at random. Only the random part says how good the product is.

## 2. Labels

- One person who knows the product labels. Pass or fail, plus one line why. Let them change earlier labels: people's rule sharpens as they read.
- Two people only if they would disagree about what is good. Both label the same 25 to 50 alone, then compare with `judge_calibration.py --test-csv`. Below a kappa of 0.6, rewrite the rule with them before anything is automated. Do not quote agreement in percent: with 90% passes, 82% comes by chance.
- Never let one model write the tasks, answer them and grade them with no person's label anywhere.

## 3. Building a judge

Only for what code cannot decide. A judge that reads replies for one yes/no fact ("does it say the item was added?") needs far less work than one for tone.

- **Prompt:** one question; what counts as pass and as fail; two to six labelled examples; the evidence (tool results, end state) and the reply, marked as data; first the quote it relies on, then `pass`, `fail` or `unclear`. Do not show it which version wrote the reply or what you hope for.
- **`unclear` goes to a person.** Never count it as a pass.
- Use a pinned model version, and another model than the one being tested.
- **Check it** on examples that are not in the prompt: aim for 30 or more human passes and 30 or more human fails, half to improve the prompt, half untouched for the final number. Rare failures: make some by changing good replies (swap a name, negate, add a claim).
- Look at TPR (good replies it passes) and TNR (bad ones it fails), not agreement. About 0.9 for both is a usual target; for a must-always task raise TNR and let people look at the false alarms.
- Run it three times on the same replies. A verdict that flips means an unclear rule, not bad luck.
- Not good enough: split the question, then a stronger model, then more examples.
- **Correcting a pass rate** (`--obs-passes`, `--obs-total`) matters when a judge reads many unlabelled transcripts. In a suite of 50 tasks, read the failures instead.

## 4. When the grader and a person disagree

Show the person the transcript and the grader's quote. Ask for one line of reason. Then:

| What it was | Do |
|---|---|
| The person missed something | Keep the grader; correct the label, note why |
| The grader misread | Change the grader; add this reply to its tests |
| The rule does not cover the case | The person decides the rule; write it into the task; check earlier labels it touches |
| Two people disagree | The rule is not ready. Take the check out of the verdict until it is |

The person's label wins until they change it themselves. Do not change labels because the judge was confident. A held-out example you used to fix the judge is no longer held out: move it over and label a new one. Count these cases; if the grader was wrong in more than 1 of 10 failures, repair it before the next run.

## 5. When a judge goes stale

Check it again on the labelled set, plus about 20 fresh transcripts, when its model, its prompt, the product's way of answering or the rule changes, and otherwise every few weeks while it is in use. Results from two judge versions cannot be compared: grade the stored transcripts again with the new one.
