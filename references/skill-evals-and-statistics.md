# Skill Evals, Statistical Significance & Ablation Discipline

Reference for evaluating Agent Skills, testing whether score differences are real or sampling noise, and running clean offline ablations (Anthropic's *Improving skill-creator*, *How Anthropic enables self-service data analytics with Claude*, and *A statistical approach to model evaluations*).

## 1. Evaluating Agent Skills (`skill-creator` Workflow)

When authoring or maintaining an Agent Skill (`SKILL.md`), evaluate **three distinct dimensions**:

### A. Trigger Reliability (Metadata / Description Tuning)
A skill only helps if activated when needed and ignored when irrelevant:
- Build a small trigger eval set with **positive prompts** (should activate) and **near-miss negative prompts** (related domain, should *not* activate).
- Watch for **undertriggering** (agent skips the skill on real tasks) and **overtriggering** (agent loads the skill unnecessarily, wasting context/tokens).
- Tune the `description` frontmatter concisely—clear trigger conditions beat vague marketing prose.

### B. Blind A/B Comparison (`with-skill` vs `without-skill`)
- Run identical tasks in **completely isolated contexts** (no shared chat history, no cross-directory visibility):
  - Control A: Without the skill.
  - Treatment B: With the skill.
- Measure **both** quality and cost:
  - Objective binary checklist / trap-catch rate (e.g., feeding known-broken outputs or ground-truth failure modes);
  - Pass rate, `pass^k`, execution time, token usage, and total tool/API calls.
- **Model Outgrowth Check**: Re-run `with-skill` vs `without-skill` whenever upgrading to a stronger base model. If the newer model achieves equal accuracy/reliability *without* the skill (or specific rules inside it), prune or retire obsolete rules to avoid context bloat ("prose is liability").

## 2. Offline Ablation Discipline

Treat agent improvements as controlled experiments against a **frozen offline eval suite**:
1. **Change one variable at a time** (prompt edit OR new skill OR new tool OR model swap OR adversarial reviewer sub-agent).
2. **Expect and respect null results**: Giving an agent raw access to thousands of unstructured historical files/docs often yields <1% accuracy gain while spiking tokens; concise, human-curated procedural skills typically move the needle far more.
3. **Report the full trade-off ledger**: Never report accuracy alone. Always log:
   - Regression pass rate & Capability pass rate;
   - `pass@k` and `pass^k`;
   - Median + **p95 tail latency**;
   - Total requests, input/output tokens, and USD cost.
   *(Example trade-off: an extra verification sub-agent that adds +6% accuracy at +32% tokens and +72% latency may only be justified for high-stakes tasks.)*
4. **Prevent Ground-Truth Drift**: Keep fixtures, synthetic data, and reference clocks frozen inside the eval harness; version-control eval datasets alongside code and run Regression gates on PRs.

## 3. Statistical Significance (Signal vs. Sampling Noise)

Small differences (e.g., 78% vs. 82% on 40 tasks) are frequently just sampling noise. Before claiming System B beats System A:
- **Use Paired Comparisons** on the exact same task set (`(a_i, b_i)` per task): paired tests have far higher statistical power than unpaired comparisons because task difficulty cancels out.
- Use [judge_calibration.py](../scripts/judge_calibration.py) `--compare-paired` to run:
  - **Paired Bootstrap 95% CI** on the pass-rate delta (`B - A`);
  - **Exact McNemar's Test** on discordant pairs (`A failed & B passed` vs. `A passed & B failed`).
- If the 95% CI of `B - A` straddles `0` (or McNemar `p >= 0.05`), treat the difference as inconclusive—either expand the eval set, increase `--repeat k`, or inspect discordant transcripts qualitatively.
