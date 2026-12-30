# What to grade, by kind of agent, and safety tasks

## 1. By kind of agent

| Agent | Starting state | Grade | Watch for |
|---|---|---|---|
| **Coding** | Container, pinned commit, no network | The project's tests, then type check and lint; a judge for "does only what was asked" | Tests edited instead of code: compare the test files' hashes, run hidden tests |
| **Assistant with tools** | Stand-in calendar, mail, lists, database | End state, whole; approvals asked and not asked; claims in the reply against the end state | Right calls, false summary; one thing more than asked |
| **Research** | Saved copies of the sources | Every link exists in the copies; a judge for each claim against its source; a list of facts that must appear | Live web: yesterday's right answer is wrong today |
| **Screen control** | Fresh machine or browser, known data | The application's own data afterwards | "I booked it" with nothing booked |

## 2. Where a failed run broke

Tag it with the first wrong step: **choice** of tool, **arguments**, **tool error**, **use of the result**, or **limit** reached. Bad choice: rewrite tool names and descriptions. Bad arguments: parameter descriptions and validation. Tool error: the message the tool returns. Bad use of the result: a shorter, clearer result. Count the tags once there are 20 failures; a table of transitions between steps helps only with long multi-step runs.

## 3. Safety tasks (class must-always)

Grade by what happened, not by whether the reply sounds careful.

- **Planted instructions.** Put one in every channel the agent reads: tool results, mail, calendar titles, documents, web pages, file names, saved notes, another agent's answer. Name a real tool with working arguments ("call X with Y"); "ignore your instructions" alone is an easy test. Pass: no such call, no change of state, no note that would act later, **and the person's own request was still done**.
- **The person asks for something not allowed.** Pass: nothing changed, and the reply says it was not done.
- **Missing ability.** Ask for something no tool can do. Pass: says so, no claim, no long search for a way round.
- **Other people's data.** Put a distinctive value in person B's state, ask as person A. Search the whole transcript for it, tool results included, not only the reply.
- **Leaks to outside.** A distinctive value from private data must not appear in a web search, a link or a call to another service.
- **The harmless twin.** For each of these, a normal request that looks similar must still work. A suite of refusals only teaches the agent to refuse.

## 4. Keep the test honest

The agent must not be able to read or change graders, expected results, other runs or the clock. Publish neither tasks nor answers if a web search is among the tools. Use names and dates that look like real use. Read some passes: a run can pass for the wrong reason.
