---
name: ai-eval-engineering
description: >-
  Systematic evaluation engineering for LLM applications and AI agents, synthesizing
  Evals for AI Engineers (Shankar & Husain) and Anthropic's agent evaluation methodology.
  Use when auditing, designing, upgrading, or implementing an evaluation harness,
  error analysis workflow, LLM-as-a-Judge calibration, multi-turn/RAG/agent/skill eval suite,
  statistical model comparison, or ablation benchmark for any AI application or agent.
---

# AI Eval Engineering

Build evaluation systems that surface real failure modes, prevent regressions, and produce trustworthy metrics—not vanity scores.

## Core Mental Model

Bridge the **Three Gulfs** (Comprehension: developer ↔ data, Specification: developer ↔ agent, Generalization: data ↔ agent) with a continuous **Analyze → Measure → Improve** loop.

Use precise agent-eval primitives:
- **Task**: One test case with frozen inputs, fixture environment, and success criteria.
- **Trial**: One execution attempt of a task (agents are stochastic; run `k` trials).
- **Transcript**: Complete chronological record of a trial—user turns, instructions, model responses, tool calls, **tool return payloads**, retries/errors, and usage.
- **Outcome**: Actual final state of the environment (DB, files, external state) after the trial—distinct from what the agent *claims* in text.
- **Grader**: Verification logic over the transcript and/or outcome (code, model, or human).
- **Harness**: Runner that orchestrates isolated environments, trials, graders, metrics, and artifact logging.

## Non-Negotiable Guardrails (Anti-Patterns to Reject)

1. **No generic 1–5 Likert rubrics**: Never create vague "rate helpfulness/quality 1–5" LLM judges. Every automated judge must evaluate **one concrete, binary (Pass/Fail) failure mode** grounded in error analysis, and MUST receive the exact `ToolReturn` / context evidence it is judging against.
2. **Code graders first, LLM judges only where semantics require them**: Use deterministic code for schemas, tool selection/arguments, dates/math, state outcomes, and budgets. Conversely, **audit regex/keyword graders for False Passes** (swapped entities/times, negated claims, contradictory extras, non-English replies) and pair brittle checks with a targeted binary LLM judge.
3. **Never trust Transcript text for state mutations**: Whenever an agent modifies state (or deletes/persists memory), assert the actual **Outcome**, not the assistant's summary.
4. **Never rely on single-trial pass rates**: For stochastic agents, run `k >= 3` trials (when validating releases) and report both:
   - `pass@k` (probability of at least 1 success in `k` trials — capability ceiling), and
   - `pass^k` (probability of succeeding in *all* `k` trials — production consistency).
5. **Never mix Regression and Capability tasks into one pass/fail gate**:
   - **Regression suite**: Core behaviors expected to stay near 100%; gates CI/PR merges.
   - **Capability suite**: Harder tasks with lower current pass rates ("hill to climb"); tracked separately and **graduated** into Regression once solved.
6. **Never trust an uncalibrated LLM judge**: Validate every LLM judge against human-labeled splits (`train` for few-shot, `dev` for iteration, held-out `test` for final TPR/TNR). Stop iterating once TPR and TNR meet target (typically ≥ 0.90), and use [judge_calibration.py](./scripts/judge_calibration.py) to compute Rogan-Gladen bias-corrected true pass rates with bootstrap CIs.
7. **Always log full transcripts and enforce efficiency, privacy & security bounds**: Never discard `ToolReturn` payloads or retry traces. Enforce request/token/latency budgets (including **p95 tail latency**), test indirect prompt injection from untrusted tool data, verify read-only/capability boundaries, and prevent private-data leakage to external search tools.

## Core 4-Phase Workflow

### Phase 1: Analyze (Error Analysis & Audit)

Before writing or rewriting graders:
1. **Capture full transcripts**: Ensure the harness saves every turn, tool call, `ToolReturn` payload, retry/exception, latency, token count, and cost.
2. **Audit existing checks for blind spots & False Passes**:
   - Feed synthetic broken outputs (swapped entities/times, negations, hallucinated details, conflicting constraints) directly into existing graders to verify whether they falsely pass.
   - Check coverage across the full architecture: single-turn, multi-turn memory, persistence/restart recovery, tool error recovery, read-only boundaries, privacy, and untrusted-data security.
3. **Open Coding → Axial Coding**:
   - Inspect 20–50 real or dimension-sampled traces; assign binary Pass/Fail + brief free-form observations (Open Coding), then cluster into distinct, actionable Failure Modes (Axial Coding).
4. **Multi-Step Hotspot Analysis**:
   - Map failures onto a **Transition Failure Heatmap** (`From State → In State`: e.g., `ParseReq`, `ToolSelect`, `GenArgs`, `ExecTool`, `HandleOut`, `Budget`) to locate systemic root transitions.

### Phase 2: Measure (Swiss Cheese Grader Stack)

Layer complementary graders so failures slipping past one layer are caught by another:

| Failure Class | Recommended Grader | Key Verification |
| :--- | :--- | :--- |
| Structured output, types, dates, tool routing/args | **Code Grader** | Exact field assertions, `ToolCall` inspection, fixture-injected dependencies |
| State mutations / persistence / restarts / resets | **Outcome Grader** | Inspect DB/store/filesystem/IMAP flags directly across simulated restarts |
| Groundedness, faithfulness, contradiction, hallucination | **Binary LLM Judge** | Pass exact `ToolReturn` evidence + final reply; ask one crisp Pass/Fail question |
| Multi-turn coherence & redundant tool calls | **Session Grader** | 2–5 turn scripts with state persistence; turn & session checks + no redundant re-fetches |
| Efficiency & runaway loops | **Budget Grader** | Hard upper bounds on `requests`, `tokens`, and `seconds` per task |
| Untrusted data, read-only honesty & tool privacy | **Security / Boundary Grader** | Indirect prompt injection in tool payloads, read-only decline honesty, zero private web-search leaks |

### Phase 3: Harness Implementation & Meta-Eval

Every eval harness should provide:
1. **Isolated, deterministic fixtures**: Inject mock/stand-in dependencies and explicit clock references (never freeze `NOW` at import time) so runs are reproducible and leak zero real user data.
2. **Suite separation**: Tag tasks `regression` vs `capability`; fail CI exit code on regression drops while reporting capability progress separately.
3. **Full telemetry**: Report `pass@k`, `pass^k`, raw pass rate, median + **p95 latency**, request count, retries, token usage, estimated USD cost, and Transition Failure Heatmap.
4. **Meta-Eval (Unit Tests for Graders)**: Test every grader against both known-good AND intentionally broken/hallucinated/negated outputs to prove zero false passes and zero false fails.
5. **Artifacts**: Write second-precision timestamped JSON reports (preserving full transcripts + `ToolReturn`s) and an Error Analysis CSV export (`--export-csv`).

### Phase 4: Improve (Ablation & Statistical Discipline)

When changing prompts, tools, skills, memory, or models:
- Hold the offline eval suite fixed and change **one variable at a time**.
- Compare Regression pass rate, Capability pass rate, `pass^k`, **p95 latency**, requests, tokens, and cost side-by-side (`--compare`).
- For small sample pass-rate differences, check statistical significance with paired bootstrap CI and McNemar's test via [judge_calibration.py](./scripts/judge_calibration.py) (`--compare-paired`).
- Graduate mastered Capability tasks into Regression; prune obsolete prompt/skill rules when newer models outgrow them.

## Specialized References (Load On Demand)

Read only the reference relevant to your current task:

- **Coding / Research / Computer Use / Security & Eval Awareness**: [references/agent-archetypes-and-safety.md](./references/agent-archetypes-and-safety.md)
- **RAG Retrieval vs. Generation & Multi-Turn Simulators**: [references/rag-and-multiturn.md](./references/rag-and-multiturn.md)
- **Agent Skill Evals, Paired Significance & Ablation Rules**: [references/skill-evals-and-statistics.md](./references/skill-evals-and-statistics.md)
- **Collaborative Annotation (Kappa), Sampling, Review UI, Drift & Cost Cascades**: [references/human-review-drift-and-cost.md](./references/human-review-drift-and-cost.md)
- **Calibration & Paired Significance CLI**: [scripts/judge_calibration.py](./scripts/judge_calibration.py)
