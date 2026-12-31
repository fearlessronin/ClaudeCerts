# surface_check

Reads a policy file and reports which configured surface satisfies it. A surface satisfies a policy when two things hold: its residency verdict is PASS, and every required feature is `supported` on its provider. Both come from `ccarp/config.yaml`.

It is offline and makes no model call.

## Run

```
python -m ccarp.apps.surface_check.run --policy ccarp/apps/surface_check/samples/policy_us_only.yaml
```

Policy file format:

```yaml
name: contract-analysis-us
residency: us-only      # a policy name from config.yaml: us-only or none
requires:               # feature names from config.yaml
  - tool_use
  - prompt_caching
```

## Bedrock model ID and inference profile formats

Bedrock model IDs take three forms. The prefix sets where requests can be routed.

| Form | Example | Routing |
|------|---------|---------|
| Bare model ID | `anthropic.claude-haiku-4-5-20251001-v1:0` | Stays in the region you call. No profile prefix. |
| `us.` profile | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | Cross-region inference within US regions: us-east-1, us-east-2 or us-west-2. |
| `global.` profile | `global.anthropic.claude-haiku-4-5-20251001-v1:0` | Can route to any commercial region, including outside the US. |

Two other prefixes exist in Bedrock, `eu.` and `apac.`. They are not used in this lab. Under a US-only policy, the residency guard fails any `global.` ID and any ID with no `us.` prefix.

## Files

- `check.py`: loads the policy and config, then evaluates each surface.
- `run.py`: the CLI.
- `samples/policy_us_only.yaml`: an example policy.
- `test_check.py`: offline tests.
