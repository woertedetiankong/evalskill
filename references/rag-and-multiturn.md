# RAG & Multi-Turn Evaluation Guide

Reference for decoupling retrieval vs. generation quality in RAG systems and evaluating multi-turn conversational agents (*Evals for AI Engineers* Ch. 6–7).

## 1. RAG Evaluation: Always Decouple Retrieval from Generation

Never rely solely on end-to-end answer scores for RAG—when an answer is wrong, you must know whether the retriever missed the right chunk or the generator ignored/distorted it.

### Step A: Synthetic Query-Answer Generation & Filtering
When real logs are scarce, generate synthetic `(query, gold_chunk_id, expected_facts)` pairs from your corpus:
- Push beyond naive single-fact lookups: create **multi-hop**, **constraint-heavy**, **paraphrased**, and **unanswerable** (abstention) queries.
- **Filter synthetic pairs**: Discard questions that are unanswerable from the chunk, leak verbatim phrasing too obviously, or duplicate existing queries.

### Step B: Retrieval Quality Metrics (Deterministic Code)
Evaluate the retriever independently over `k` retrieved chunks:
- **`Recall@k`**: Fraction of relevant chunks retrieved in top `k` (most critical when downstream LLM has generous context—if Recall@k is low, generation cannot recover).
- **`Precision@k`**: Fraction of top-`k` chunks that are relevant (important for reducing distraction and token cost).
- **`MRR` (Mean Reciprocal Rank)**: Position of the *first* relevant chunk (ideal when one single authoritative passage answers the query).
- **`NDCG@k`**: Graded relevance accounting for rank order (ideal when multiple ranked passages matter).

Use these metrics to run controlled **chunking ablations** (chunk size, overlap, header-aware/semantic splitting, hybrid BM25 + dense retrieval, reranking) without spending generation tokens.

### Step C: Generation Quality (Given Retrieved Context)
Once retrieval is measured, evaluate generation with focused binary judges:
- **Context Faithfulness / Groundedness**: Is every claim in the answer supported by the retrieved chunks (zero fabricated citations or numbers)?
- **Answer Completeness / Relevance**: Did it answer the user's actual question using the retrieved evidence, or abstain cleanly when the context lacks the answer?

## 2. Multi-Turn Conversational Evaluation

Evaluate multi-turn agents at **three levels**:
1. **Turn Level**: Individual turn correctness (tool choice, slot filling, formatting, groundedness).
2. **Session Level**: Did the overall user goal succeed across the full conversation? (A session fails if Turn 2 breaks Turn 1's commitment.)
3. **Coherence, Memory & Persistence**:
   - Coreference resolution across turns (`"Make it 4pm instead"`).
   - Cross-day timestamp grounding (earlier `"tomorrow"` must resolve relative to when *that* turn was sent, not today).
   - Persistence across simulated process restarts (save → close store → reload → continue turn).
   - Explicit reset/erasure commands (e.g., `/new`) verified directly against storage **Outcome**.
   - **No redundant re-fetching**: If Turn 1 already fetched calendar/records into history, Turn 2 follow-ups should reuse `ToolReturn` context rather than burning duplicate tool calls.

### Practical Multi-Turn Testing Techniques
- **Fixed Scripted Turns** (best for Regression): Deterministic 2–5 turn sequences testing memory, revision, restart, and reset.
- **User Simulators** (best for Capability exploration): An LLM playing a constrained user persona with hidden goals/edge-case behaviors (impatient, ambiguous, changing mind mid-stream). Always cap max turns and inspect transcripts for simulator drift.
- **Stratify by Conversation Length**: Bucket pass rates by turn count (`1-2`, `3-5`, `6+` turns) to spot context degradation and token/request-limit blowups early.
- **Perturbation Testing**: Vary phrasing, language (e.g., English vs. Chinese), typos, or turn order to verify generalization rather than brittle prompt memorization.
