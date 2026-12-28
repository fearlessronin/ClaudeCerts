# Study notes

## ex1: Support agent

### Tried

### Broke

### Exam rule it shows

## ex3: Extraction

### Tried

- Batch first pass, then synchronous retries by part (only the failing chunk is re-sent).

### Broke

- Confidence merge: the minimum across chunks counted parts that did not have the field, so every score fell to 0.
- Placeholder conflicts: `UNKNOWN` and `unclear` from chunks counted as disagreements.
- Retrying the whole long document: Haiku often failed the re-send.
- `invoice_date` on a purchase order: the model filled in the order date. The field was poorly defined; the fix was the definition and a prompt rule, not a retry.

### Exam rule it shows

- Retries fix format errors, not missing information. A retry cannot make a document contain a value it does not have.
- A schema does not catch invented values. Required fields push the model to fill them, so check values against the source (the grounding check) and route nulls to a person.
- Check accuracy for each document type, not only overall.

## ex4: Research

### Tried

### Broke

### Exam rule it shows
