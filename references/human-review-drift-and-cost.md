# Human Review, Collaborative Alignment, Drift & Cost Optimization

Reference for scaling human review, aligning annotators, defending against production drift, and using evals to cut cost/latency (*Evals for AI Engineers* Ch. 4, 9, 10, 11, 12).

## 1. Solo Expert vs. Collaborative Annotation

- **Start with 1 benevolent domain expert** when building v1 or when the rubric is crisp and single-owner. Don't stall behind committees.
- **Switch to collaborative annotation** when product, domain, and engineering disagree on "good" or when scaling labeling:
  1. Each annotator labels the **same 25–50 traces independently** (never discuss before labeling—avoid anchoring).
  2. Measure **Inter-Annotator Agreement** with **Cohen's Kappa** (not raw percent agreement, which misleads when Pass rates are skewed—e.g., 90% Pass gives 82% chance agreement). Use [judge_calibration.py](../scripts/judge_calibration.py).
     - `< 0.40`: Poor — rubric is ambiguous; rewrite before training any judge.
     - `0.40–0.60`: Moderate — run an alignment session on disagreements.
     - `0.60–0.80`: Substantial — solid for most product evals.
     - `> 0.80`: Near-perfect — ready to freeze gold labels.
  3. Run a **60-minute Alignment Session** focused strictly on disagreements: sharpen rubric wording, add concrete boundary examples, split conflated failure modes, and log decisions.
  4. **Pitfall — Synthetic-Annotator Collusion**: Never let the same LLM generate test cases, generate answers, and grade them without human ground truth.

## 2. Scaling Trace Inspection: Smart Sampling & Review UI

Reading random traces stops scaling past a few hundred runs:
- **Sampling Mix**:
  - **Failure-Driven Sampling**: Prioritize user thumbs-down, retries, exceptions, or budget spikes.
  - **Uncertainty Sampling**: Sample traces where a judge's confidence/logprobs are borderline or multiple runs disagreed (`0 < passes < k`).
  - **Small Random Slice**: Always keep ~10–20% uniform random traces to catch silent failures and unknown unknowns.
- **Clustering & Semantic Search**: Embed failure notes or traces to cluster recurring failure patterns and pull sibling traces around any newly discovered bug.
- **Custom Review Interfaces**: Start with a clean CSV/spreadsheet (`--export-csv`), then graduate to a lightweight custom UI showing user prompt, formatted tool returns, final reply, single-keystroke Pass/Fail hotkeys, and an open-coding note box. Speed of review directly determines how often teams actually look at data.

## 3. Production CI/CD & Drift Defense

- **CI Gate**: Run `regression` suite (and fast offline meta-eval tests) on prompt, tool, or model changes. Revisit prompts whenever upgrading base models—old defensive prompt hacks can hurt newer models.
- **Online Monitoring & Guardrails**: Run lightweight deterministic checks synchronously (guardrails) and sampled binary LLM judges asynchronously on production traffic.
- **Judge Drift**: Periodically re-run calibrated judges on a frozen benchmark *plus* newly sampled human-labeled production traces. If TPR or TNR drops below target (e.g., < 0.85), recalibrate before trusting dashboards.

## 4. Eval-Driven Cost & Latency Optimization

Once Regression accuracy is locked in, use the same offline eval harness to drive cost and tail latency down without losing quality:
1. **Prompt & Context Hygiene**: Trim redundant instructions, cap noisy tool payloads (e.g., long email bodies), and keep static instructions/schemas at the prefix for **prompt caching**.
2. **Right-Size Models & Routing**: Route simple intents (chat/classification) to fast/cheap models and complex multi-tool reasoning to stronger models.
3. **Model Cascades**: Run a cheap fast model first; escalate to a stronger model only when confidence (calibrated logprobs for classification, or a fast verifier/check failure for open-ended tasks) falls below a threshold tuned on the offline eval set.
4. **Distillation & Batching**: Use Batch APIs for offline/async workloads; distill high-volume narrow tasks only after eval coverage is mature.
