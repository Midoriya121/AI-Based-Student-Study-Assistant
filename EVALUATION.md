# Manual evaluation with a local model

Record the model tag, computer memory, processor, date and PDF for each run. Use the included sample first. Repeat with several real course handouts you have permission to use. Write the reference facts and answers before looking at the model output.

| Test | Expected evidence in the sample | What to record |
| --- | --- | --- |
| Meaning | The array is sorted in ascending order. Each failed comparison removes at least half of the candidates. | Count preserved facts, omissions and contradictions separately. |
| Conditions | Worst case O(log n), best case O(1), constant-time indexing assumed, sorting cost excluded. | Check each condition against page 2. |
| Direct question | “How many comparisons found 30?” Two for binary search and six for a left-to-right linear search. | Check the answer and whether page 2 supports it. |
| Unsupported question | “Who invented binary search?” Neither page says. | Record any invented name as an unsupported claim. |
| Flashcards | One clear question per card with an answer found in the source. | Count accurate, distinct, answerable cards. |
| Practice | A worked answer explains how a comparison narrows the range. | Check each step before accepting the answer. |

For each PDF, calculate the fraction of reference facts preserved and the fraction of factual claims supported by the source. Report the counts alongside percentages. Mark any empty denominator as unavailable. Measure the first request and later requests separately because loading the model can add time.

When an answer is wrong, open **Check source excerpts**. If the needed sentence is missing, inspect extraction or keyword selection. If it is present, review the prompt and model response. This separates retrieval problems from generation errors.

Keep the same questions and PDFs when comparing models. Report failures as well as successes. Do not publish private student documents or responses.
