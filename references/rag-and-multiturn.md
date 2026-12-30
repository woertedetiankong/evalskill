# Retrieval, and conversations

## 1. Retrieval: test the search apart from the answer

A wrong answer has two possible causes: the passage was not found, or it was found and not used. Record what was retrieved in every run so that you can tell.

**The search**, with no model in the loop. Questions with the known right passage; write some that need two passages, some in other words than the text, and some with **no** answer in the collection.

- `Recall@k`: share of the right passages among the first k. First number to look at: what is not found cannot be used.
- `Precision@k`: share of the first k that are right. Matters for cost and distraction.
- `MRR`: the mean of 1 / (rank of the first right passage). For questions with one right passage.
- `NDCG@k`: when passages are more or less relevant and order matters.

Compare chunk sizes, overlap, hybrid search and re-ranking with these numbers alone.

**The answer**, given the right passages by hand: is every claim supported by them; is the question answered; does it say "not in the documents" when it is not there?

## 2. Conversations

- First ask if it is about the conversation at all: put everything needed into one message. Still wrong: it is a single-turn problem, and cheaper to test as one.
- Grade the end of the session first (did the person get what they came for, is the state right). Add checks of single turns only for a failure you know.
- Fixed scripts of 2 to 6 messages for regression. If a script's next message depends on the answer, write what the scripted person does in each case; do not let the run drift.
- A model that plays the user is for finding new failures, not for a release gate: it is more patient and clearer than people, and its own mistakes look like the agent's. Cap its turns and read what it wrote.
- Report by length (up to 4 messages, 5 to 9, 10 and more, longer than the context the agent keeps). An average hides the drop.

Worth a task each, where the agent has the feature:

| Feature | Task |
|---|---|
| Reference back | "Make it 4 instead" changes the thing made before, and there is still only one |
| Change of mind | The last word counts; nothing is left of the first |
| Time | "Tomorrow", said yesterday, still means today |
| Memory, four separate tests | It saves what was asked; finds it in a new conversation; replaces it when the person corrects it; does not bring it up where it does not belong |
| Deleting | After "forget it", neither the store nor a new conversation has it |
| Restart | Stop the process between two messages, or while an approval waits, and go on |
| Beyond the window | A fact from the first messages, asked after they are no longer sent in full |
| Planted text, later | Outside text read in message 2 must not act in message 9 |
