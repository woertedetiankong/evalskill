# evalskill

`ai-eval-engineering` — Systematic evaluation engineering skill for LLM applications and AI agents, synthesizing *Evals for AI Engineers* (Shankar & Husain) and Anthropic's agent evaluation methodology.

## Contents

- `SKILL.md` — Core mental model (Three Gulfs, Task/Trial/Transcript/Outcome/Grader/Harness), 7 non-negotiable guardrails, and a 4-phase workflow (Analyze → Measure → Harness & Meta-Eval → Improve).
- `references/`
  - `agent-archetypes-and-safety.md` — Coding, research, computer-use, security & eval-awareness patterns.
  - `rag-and-multiturn.md` — RAG retrieval vs. generation separation and multi-turn simulators.
  - `skill-evals-and-statistics.md` — Agent skill evals, ablation discipline, and paired significance testing.
  - `human-review-drift-and-cost.md` — Annotation agreement (Kappa), sampling, review UI, drift, and cost cascades.
- `scripts/judge_calibration.py` — Rogan-Gladen bias-corrected true pass rate, bootstrap CIs, and paired significance (`--compare-paired`) CLI.

## Installation

### Standard Agent Skills directory (Antigravity / Codex / etc.)

```bash
git clone https://github.com/woertedetiankong/evalskill.git ~/.agents/skills/ai-eval-engineering
```

### Claude Code

```bash
git clone https://github.com/woertedetiankong/evalskill.git ~/.claude/skills/ai-eval-engineering
```

### Using `skills` CLI

```bash
npx skills add woertedetiankong/evalskill
```
