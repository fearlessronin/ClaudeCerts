# ADR 001: Deployment surface and agent runtime for the contract assistant

Status: accepted for the Lab 1.1 scenario (31 Dec 2026). Drafted by Claude from the Lab 1.1 results and revised on the owner's instruction. Evidence: [lab 1.1 summary](../labs/lab1_1_surface/fixtures/summary.md) and [feature matrix](../labs/lab1_1_surface/fixtures/feature_matrix.csv).

## Context

A contract-analysis assistant reads customer contracts and extracts four fields: counterparty, effective date, termination clause and liability cap. It calls two internal tools, a counterparty lookup and a record update. Contract text is customer data, and the legal team requires that data and model inputs stay in the US (the scenario in exam sample 1). The team also wants newly released Claude features soon, and the platform team would rather not own session state.

## Decision drivers

1. **Residency (hard constraint).** Every model call must route only within the US. A `us.` Bedrock profile passes. A `global.` profile fails. The Anthropic API passes only with `inference_geo` set to `us`. That setting was not tested on Haiku 4.5 in this lab, so the API route is unproven for this model.
2. **Feature availability.** The features the product needs must work on the chosen surface. In the lab, tool use, prompt caching, extended thinking and citations worked on both Bedrock and the Anthropic API. Web search and batches did not work on Bedrock.
3. **Cost per contract.** Measured per contract in the lab: about $0.004 with the hand-written loop and about $0.014 with the Agent SDK, on the same task.
4. **Control over the agent loop and tools.** The team wants to own the tool permissions and the loop's limits.

## Options considered

**A. Bedrock, `us.` profile, us-east-2, hand-written Messages loop.**
- Gives: residency PASS, the features the product needs, and the lowest cost per contract. The loop, the stop rules and the iteration limit are ours.
- Costs: we own the loop, retries and session state. Web search is not available on this surface.
- Constraint failed: none, for the features in use.

**B. Bedrock, `us.` profile, Claude Agent SDK.**
- Gives: the SDK runs the loop, and tools are restricted through an allow-list (`dontAsk` mode).
- Costs: about three and a half times the cost per contract, on the same task. The SDK runs a local Claude Code process, so the process and its files are ours to host and secure.
- Constraint failed: none, but the cost is higher.

**C. Anthropic API, Haiku 4.5, default routing.**
- Gives: the same models, and the same features as Bedrock, plus web search.
- Costs: the default routing is global. It fails the residency constraint.
- Constraint failed: residency.

**D. Anthropic API with `inference_geo: us`.**
- Gives: US routing on the API, with the same features as C.
- Costs: the docs say `inference_geo` needs Claude 4.6 or later, and earlier models return a 400 error. The lab ran it once on Haiku 5.5 (contract 1, 1 Jan 2027), and Haiku 4.5 was not tested with it. US-only routing costs 1.1x on every price. It also has no Bedrock-style account boundary, so the data-residency evidence sits with Anthropic's contract.
- Constraint failed: not tested.

## Decision

**Option A for production: Bedrock, `us.` profile, us-east-2, with a hand-written Messages loop.** It is the only tested option that passes residency, supports the features the product uses, and keeps per-contract cost lowest. The Agent SDK (option B) is a fallback if the team later needs its built-in tooling and accepts the higher cost.

## Trade-offs accepted

- Feature lag: web search and batches are not available on Bedrock. If the product needs them, it must use a different surface or a different design.
- Ownership: the team owns the agent loop, retries, and session state. That is more code to maintain.
- Account setup: Bedrock needed an account-level use-case approval before the first call. A new account or region can face the same gate.
- Haiku 4.5 is the model tested across the full contract set. Haiku 5.5 (`anthropic_us`) is priced from the pricing page (checked 1 Jan 2027) and ran once on contract 1. Its residency PASS and its cost are not yet tested across the contract set.

## Residual risk

- **Routing change.** The `us.` profile routes within US regions, and AWS can change which regions a profile covers. The residency guard in the lab checks the model ID, not AWS's current routing table. Someone should review the profile's routing when AWS changes it.
- **Model-ID drift.** A `global.` ID could be used by mistake. The guard logs a VIOLATION but does not block, so the current design relies on people reading the logs. A blocking check should be added before production.
- **Small test set.** The result rests on four synthetic contracts. Real contracts may fail in ways these do not show.
- **Cost estimates.** The per-contract costs come from the lab's own estimates. The Anthropic API prices in `config.yaml` were checked against the pricing page on 1 Jan 2027. The Bedrock prices and any regional premium are still unverified, and all costs should be checked against the invoice.
- **Owner:** the team that runs this service, to review the guard logs and the routing notes each quarter.
