# evalskill

`ai-eval-engineering`: a skill that teaches a coding agent to build, audit, run and read evals for LLM apps and agents.
Made from Anthropic's public articles on evaluation, *Evals for AI Engineers* (Shankar and Husain) and use in practice,
in our own words.

- `SKILL.md`: the seven steps, from finding failures to comparing two versions.
- `references/`: loaded when a step needs them (few users and judges, kinds of agents and safety, retrieval and conversations, skills and statistics).
- `scripts/judge_calibration.py`: the numbers. Standard library only.
- `tests/`: `python -m unittest discover tests`

## Install

```bash
git clone https://github.com/woertedetiankong/evalskill.git ~/.claude/skills/ai-eval-engineering   # Claude Code
git clone https://github.com/woertedetiankong/evalskill.git ~/.agents/skills/ai-eval-engineering   # Codex, Antigravity and others
npx skills add woertedetiankong/evalskill                                                          # the `skills` command
```

## Sources

Anthropic: Demystifying evals for AI agents (2026-01-09), A statistical approach to model evals (2024-11-19), Infrastructure
noise in agentic coding evals (2026-02-05), Eval awareness in Claude Opus 4.6's BrowseComp performance (2026-03-06), Improving
skill-creator (2026-03-03), How Anthropic enables self-service data analytics with Claude (2026-06-03), Building strong
safety evaluations (2026-11-13). Statistics: Rogan and Gladen 1978; McNemar 1947; Wilson 1927; pass^k as in tau-bench.

## License

MIT, see [LICENSE](LICENSE).
