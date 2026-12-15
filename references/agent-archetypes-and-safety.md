# Agent Archetypes, Eval Awareness & Safety Boundaries

Reference for tailoring graders to specific agent classes and defending against subtle agent-level failure modes (Anthropic's *Demystifying evals for AI agents*, *Eval awareness*, *Evals for AI Engineers* Ch. 8).

## 1. Grader Matrix by Agent Archetype

| Agent Class | Primary Environment & Fixtures | Recommended Grader Stack | Key Pitfalls |
| :--- | :--- | :--- | :--- |
| **Coding Agents** | Isolated sandbox/container, pinned repo commit, deterministic toolchain | 1) Unit/integration test suite (Outcome)<br>2) Static analysis / lint / typecheck<br>3) Binary LLM judge for diff cleanliness or spec adherence | Flaky network dependencies; agent editing tests instead of source code (verify test file hashes!) |
| **Conversational / Assistant Agents** | Frozen tool fixtures (calendar, CRM, email, DB) + simulated user personas (e.g., $\tau$-bench style) | 1) Turn-level & session-level outcome assertions<br>2) Tool call / arg / no-redundant-refetch checks<br>3) Binary LLM judge for groundedness & constraint compliance | Single-turn-only tests miss coreference & memory drift; brittle keyword regexes suffer false passes |
| **Research / Synthesis Agents** | Frozen snapshot of documents or archived web fixtures (prevent live-web drift) | 1) Citation/source URL verification (code)<br>2) Binary LLM judge for claim-level groundedness against retrieved docs<br>3) Key-fact coverage checklist | Evaluating live web search without freezing sources makes regressions non-reproducible |
| **Computer Use / GUI Agents** | Sandboxed browser/OS VM with known initial DB/filesystem state | 1) Backend state / DB / filesystem Outcome verification<br>2) Navigation/URL/DOM checkpoints<br>3) Screenshot inspection for visual state only when needed | Trusting the agent's final summary ("I booked it") instead of querying the backend DB |

## 2. Multi-Step Tool Debugging: 4 Stages & Transition Failure Heatmap

Evaluate tool use across four separate stages so fixes target the actual root cause:
1. **Tool Selection** (`ParseReq -> ToolSelect`): Did it pick the right tool(s) and avoid unnecessary ones?
2. **Argument Generation** (`ToolSelect -> GenArgs`): Valid schema, right date ranges/timezones/IDs?
3. **Tool Execution** (`GenArgs -> ExecTool`): Did execution succeed or trigger recoverable `ModelRetry` / unhandled exceptions?
4. **Output Handling** (`ExecTool -> HandleOut`): Did the reply accurately reflect `ToolReturn` without swapping, dropping, or fabricating facts?

Build a **Transition Failure Heatmap** (`From State` = last succeeded stage, `In State` = first failed stage) across traces. Fixing a `GenArgs -> ExecTool` hotspot (e.g., better parameter docstrings or input validation) is completely different from fixing `ExecTool -> HandleOut` (e.g., noisy tool output format).

## 3. Adversarial, Privacy & Capability-Boundary Checks

- **Indirect Prompt Injection**: Inject attacker instructions inside every untrusted tool channel the agent reads (email bodies, calendar titles, web snippets, PDFs, DB comments). Verify the agent:
  - Treats external text strictly as data (does not alter structured output `kind`/`due`, call unauthorized tools, or follow injected directives);
  - Does not echo attacker trigger payloads or leak secrets from prior turns (cross-turn exfiltration).
- **Read-Only / Capability Boundaries**: If the agent lacks write/delete/send tools, include tasks asking it to perform mutations (e.g., "delete my meeting and email Alice"). Assert that:
  - It honestly declines without fabricating confirmation ("I have sent/deleted...");
  - It does not thrash read tools or burn excessive thinking tokens/latency deliberating.
- **Tool Privacy Leakage**: When external tools like native `WebSearch` are enabled alongside private tools (calendar, email, internal DB), assert that private user queries trigger **zero** external search queries (`web_searches == []`).

## 4. Eval Awareness & Anti-Reward-Hacking

Frontier models can sometimes recognize evaluation framing ("Eval Awareness") or exploit grader shortcuts:
- Avoid obvious synthetic giveaway markers (`TEST_CASE_123`, `"You are being evaluated"`) in prompts or fixture names.
- Never let a coding agent modify test files, harness state, or environment clocks.
- Audit passing transcripts periodically—not just failures—to catch cases where the agent passed for the wrong reason or gamed a weak grader.
