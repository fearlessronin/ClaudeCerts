# Exercise 3: Structured extraction

Extracts fields from 12 fictional invoices and receipts into a fixed schema, checks the output in code, retries failures once, routes uncertain results to a human, and runs the first pass through the Message Batches API.

Run: `python run.py` (default model `claude-haiku-5-5`, cap $0.50)

## What it does

1. **First pass as one batch.** Each document is one request, custom_id = filename. Long documents are split into parts, custom_id = `filename#n`, and merged afterwards.
2. **Validate in code.** Three kinds of check:
   - **format**: the output matches the pydantic schema (required keys, ISO dates, enum values).
   - **semantic**: line items sum to `stated_total` within $0.01, unless `conflict_detected` is true.
   - **grounding**: a non-null `stated_total` appears in the document text. This catches a total the model invented.
3. **Synchronous retries, one per failing unit.** The unit is a part: a chunk of a long document, or the whole document if it is not split. A part with no output or a malformed output is retried alone. A merged document that fails validation gets one whole-document retry, unless a part was already retried. The retry gets the text, the failed output, and the specific errors.
4. **Record the retry outcome:**
   - `fixed`: the retry passed.
   - `format`: the retry still breaks the schema.
   - `information_absent`: the retry still states a total the document does not contain.
   - `other`: a semantic failure remains.
   - `budget_skipped` or `api_error`: the retry did not run.
5. **Route to human review:** any field with confidence below 0.7, any `conflict_detected`, any null required field (`vendor`, `document_type`, `stated_total`), and any document with no valid extraction.
6. **Accuracy** against `labels.json`, by document type and by field.

The tool is forced with `tool_choice`, and the answer is read only from the `extract_invoice` `tool_use` block. Text in the response is ignored.

## Files

- `docs/`: 12 fictional documents in varied layouts. Each one tests something specific (see below).
- `labels.json`: the correct answers for those 12 documents. These are my reading of the fixtures, and they need checking before the accuracy numbers mean anything.
- `schema.py`: the pydantic model and the matching tool `input_schema`. `test_schema.py` checks that the two agree.
- `extraction_prompts.py`: the system prompt, the date rules, and two few-shot examples (a table and a narrative). The examples are separate from `docs/`, so the labelled fixtures are not answers the model has already seen.
- `extract.py`: builds the request (the same one for batch and sync) and reads the `tool_use` block.
- `validate.py`: format, semantic, and grounding checks; splitting and merging for long documents.
- `retry.py`: the feedback message and the outcome classification.
- `batch.py`: submit, poll, and collect results by `custom_id`.
- `pipeline.py`: plans the requests, runs the batch, validates, retries, and records.
- `cost.py`, `pricing.json`: cost estimates, the budget cap, and the per-run cost log.
- `review.py`: routing, and accuracy by document type and field.
- `run.py`: the command-line entry point. Writes `runs/<timestamp>/results.json` and `cost.json`.
- `fakes.py`: test doubles for the client. Not a test module.
- Tests (offline, mocked client): `test_schema.py`, `test_validate.py`, `test_extract.py`, `test_retry.py`, `test_batch.py`, `test_pipeline.py`, `test_review.py`, `test_cost.py`.

## Fixtures

| File | What it tests | Expected |
|---|---|---|
| 01-northwind-table | Clean table, ISO dates, PO number | No issues |
| 02-blueharbor-table-mdy | `03/01/26` | Read as 2026-03-01 (MM/DD/YY) |
| 03-crescent-narrative | "payment due thirty days after delivery" | `due_date` null, not calculated |
| 04-corner-cafe-receipt | Receipt, no due date | `due_date` null |
| 05-lakeside-no-due | Invoice, no due date, no payment terms | `due_date` null |
| 06-pioneer-mismatch | Line items sum to 265.00, total says 275.00 | `conflict_detected` true, routed |
| 07-atlas-master-agreement | Total "as per master agreement" | `stated_total` null, routed |
| 08-northwind-credit-note | Credit note type | `credit_note` |
| 09-riverside-po | Purchase order, not in the enum | `other` with detail "purchase order" |
| 10-maplegrove-long | 60 line items over 3 pages | Split, merged, total checked |
| 11-greenfield-narrative | `Jan 3 2026`, explicit due date in prose | Both dates parsed |
| 12-bayview-receipt | Receipt, ISO date, customer PO | `po_number` filled |

Document 09's `invoice_date` is labelled null, because a purchase order has an order date, not an invoice date. A model that fills it in will show as a miss in the accuracy table.

## Batch timing: how often to submit for a 30-hour SLA

A batch can take up to 24 hours to process. Suppose batches are submitted every T hours. A document that arrives just after a batch is submitted waits up to T hours for the next batch, then up to 24 hours to process:

    worst case = T + 24 ≤ 30  →  T ≤ 6 hours

So submit a batch at least every 6 hours (four a day).

A second batch round for retries would add another 24 hours, which cannot fit in 30. That is why the retry is synchronous. The first pass is the only part governed by the batch timing.

## Budget and cost

- `--max-budget-usd` (default 0.50) is checked before the first batch is submitted, and before each retry. A retry that would go over the cap is skipped and recorded as `budget_skipped`.
- The estimate uses the request size for input and `max_tokens` for output, so it is an upper bound. The logged cost uses the real token counts from each response.
- `pricing.json` holds the Claude Haiku 5.5 rates for prompts up to 100,000 tokens, from the pricing page (fetched 2026-12-28): $0.10 per million input tokens, $0.50 per million output, and a 50% batch discount. Recheck them if the pricing changes.
- `python run.py --estimate-only` prints the projected first-pass cost without calling the API.

## Run commands

    python run.py                          # Haiku, $0.50 cap
    python run.py --model claude-sonnet-5-5 --max-budget-usd 2
    python run.py --estimate-only

Offline tests (no key, no network):

    python -m pytest ex3-extraction -q

## Results

Three runs in a row, same code, same fixtures (`runs/20261228-140431`, `-140636`, `-140840`):

- First pass: 12 of 12 documents passed validation in each run. No retries were needed.
- Routed to review in each run: 06 (conflict_detected), 07 (null stated_total), 10 (document_type confidence 0.30).
- Accuracy in each run: 12 of 12 on vendor, document_type, due_date, po_number, stated_total, and conflict_detected. invoice_date was 11 of 12 until the field was clarified: the model filled in the order date on the purchase order (09). The description now says a purchase order has no invoice date, and the run with that change (`runs/20261228-142143`) scores 12 of 12. The earlier three runs are unchanged and are a record of the old definition.
- Cost: $0.0035 per run, from the logged token counts at the real rates. The first-pass estimate is about $0.15, because the estimate reserves the full output limit for every request. It is a deliberate upper bound, so the cap is conservative.

Earlier runs before the fixes below were not clean. The dollar figures in those early logs used placeholder rates and are overstated about tenfold; their token counts are still valid.
- Long document 10 failed in two runs. The model wrote `UNKNOWN` for vendor in chunks that lack the header, wrote `unclear` for document_type, and once returned `line_items` as a string. The merge now treats placeholders as missing, and malformed chunks are retried.
- Document 07 failed in one run: the schema required an amount for a line item with no printed amount. Line-item amounts are now nullable.
- The whole-document retry re-sent the long document, and Haiku sometimes failed it. Retries now work on the failing part only.

Three identical runs are a small sample. They show the pipeline is stable on these 12 documents, not that it will be stable on others.

## Known limits

- The corpus is fictional, and `labels.json` is my reading of it, not an independent check.
- Confidence is the model's own estimate. The accuracy table is how you check whether a low score actually predicts an error.
- With 12 documents, the accuracy-by-type numbers rest on very few documents. Treat them as a smoke test, not a benchmark.
- Long documents are merged with a simple rule: first non-null value wins, and disagreement sets `conflict_detected`. Chunk-level conflict flags are ignored, because a part may hold some line items but not the total.
- Retries are synchronous, so a retry is not batched. That is a cost trade-off, not a limit of the API.
- A document with several bad parts can use several part retries. The retry of a part is not checked against the rest of the document until the merge.
- The `information_absent` retry outcome has only been tested offline. No live run has produced it, so the live model's behavior on that path is unverified.
- The model is not deterministic. Three clean runs on these fixtures do not rule out failures on other documents or other days. Run it several times before trusting a number.
