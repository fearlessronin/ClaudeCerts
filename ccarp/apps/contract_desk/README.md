# contract_desk

Reads one contract, extracts four fields (counterparty, effective date, termination clause, liability cap, all nullable), and calls two mock tools: `lookup_counterparty` and `update_record`. It shows the same agent on two runtimes.

## Runtimes and what you own

| Runtime | What it is | You own | Anthropic hosts |
|---------|-----------|---------|-----------------|
| `messages_loop` | A hand-written Messages API loop in `messages_loop.py`. It branches on `stop_reason` and stops after 8 turns. | The loop, the tool dispatch, the session state (here, one run's in-memory store), retries, and the sandbox for any tool that does real work. | Only the model. |
| `agent_sdk` | The Claude Agent SDK in `agent_sdk_runner.py`. It runs the loop and the Claude Code process. | The tools (as in-process MCP tools), the permission policy (`dontAsk` with an allow-list), the environment, and the data custody of anything the process writes. | The model. The SDK runs locally, so the agent process and its files are yours. |

Both runtimes call the same mock functions in `tools.py`, so the outputs can be compared.

## Run

Offline (prints the plan, makes no call):

```
python -m ccarp.apps.contract_desk.run --surface bedrock_us --runtime messages_loop --policy us-only --file ccarp/apps/contract_desk/samples/contract_1.txt
```

Live (calls the model, needs credentials for that surface):

```
python -m ccarp.apps.contract_desk.run --live --surface anthropic_api --runtime agent_sdk --file ccarp/apps/contract_desk/samples/contract_1.txt
```

Each live run writes a JSONL trace to `ccarp/apps/contract_desk/runs/` (gitignored). Samples are synthetic.

## Files

- `tools.py`: tool schemas, the mock counterparty list, and the in-memory record store.
- `messages_loop.py`: the Messages API loop, with the iteration guard.
- `agent_sdk_runner.py`: the Agent SDK setup: environment for each provider, in-process tools, and options.
- `desk.py`: the shared flow: residency check, runtime call, field extraction.
- `run.py`: the CLI.
- `samples/`: four synthetic contracts. Each is missing or stating different fields on purpose.
- `test_*.py`: offline tests with a fake client.
