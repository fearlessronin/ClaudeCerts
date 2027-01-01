"""Build the two Lab 2.1 tables from the saved results: one per model, and healthy against each fault."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ccarp.apps.token_meter.meter import CallStats, summarise
from ccarp.labs.lab2_1_tokens.run import MODELS
from ccarp.labs.lab2_1_tokens.scoring import FIELDS, accuracy


def read_results(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _fields_for_accuracy(row: dict[str, Any]) -> dict[str, bool]:
    fields = row.get("fields") or {}
    return {name: bool(fields.get(name, False)) for name in FIELDS}


def _stats(rows: list[dict[str, Any]]) -> list[CallStats]:
    return [CallStats(model=r["model"], input_tokens=r["input_tokens"], output_tokens=r["output_tokens"],
                      cache_write_tokens=r["cache_write_tokens"], cache_read_tokens=r["cache_read_tokens"],
                      latency_s=r["latency_s"], cost_usd=r["cost_usd"], stop_reason=r["stop_reason"],
                      text=r.get("text", ""))
            for r in rows if not r.get("error")]


def model_table(rows: list[dict[str, Any]]) -> str:
    lines = [("| Model | Contracts | Accuracy | Cache hit rate | Median latency (s) | Slowest (s) | "
              "Cost per contract ($) | Cost per 1,000 contracts ($) | Errors |"),
             "|---|---|---|---|---|---|---|---|---|"]
    for model in MODELS:
        mine = [r for r in rows if r["model"] == model]
        if not mine:
            lines.append(f"| {model} | 0 | not run | | | | | | |")
            continue
        figures = summarise(_stats(mine))
        acc = accuracy([_fields_for_accuracy(r) for r in mine])
        errors = sum(1 for r in mine if r.get("error"))
        lines.append(f"| {model} | {len(mine)} | {acc:.1%} | {figures['cache_hit_rate']:.1%} | "
                     f"{figures['median_latency_s']} | {figures['slowest_latency_s']} | "
                     f"{figures['cost_per_call_usd']:.5f} | {figures['cost_per_1000_calls_usd']:.2f} | {errors} |")
    return "\n".join(lines)


def fault_table(healthy: list[dict[str, Any]], faults: dict[str, list[dict[str, Any]]]) -> str:
    lines = [("| Run | Model | Contracts | Cache-write tokens per call | Cache-read tokens per call | "
              "Cost per call ($) | Cost vs healthy, same model | Accuracy |"),
             "|---|---|---|---|---|---|---|---|"]
    runs = [("healthy", healthy)] + sorted(faults.items())
    healthy_cost = {m: _mean_cost(healthy, m) for m in MODELS}
    for label, rows in runs:
        for model in MODELS:
            mine = [r for r in rows if r["model"] == model and not r.get("error")]
            if not mine:
                continue
            write = sum(r["cache_write_tokens"] for r in mine) / len(mine)
            read = sum(r["cache_read_tokens"] for r in mine) / len(mine)
            cost = _mean_cost(rows, model)
            base = healthy_cost.get(model)
            versus = f"{cost / base:.2f}x" if base else "n/a"
            acc = accuracy([_fields_for_accuracy(r) for r in mine])
            lines.append(f"| {label} | {model} | {len(mine)} | {write:.0f} | {read:.0f} | "
                         f"{cost:.5f} | {versus} | {acc:.1%} |")
    return "\n".join(lines)


def _mean_cost(rows: list[dict[str, Any]], model: str) -> float:
    mine = [r for r in rows if r["model"] == model and not r.get("error")]
    return sum(r["cost_usd"] for r in mine) / len(mine) if mine else 0.0


def write_tables(fixtures_dir: Path) -> Path:
    healthy = read_results(fixtures_dir / "healthy" / "results.jsonl")
    faults = {}
    for folder in sorted(fixtures_dir.glob("fault-*")):
        faults[folder.name] = read_results(folder / "results.jsonl")
    text = "## Table 1: the three models (healthy run)\n\n" + model_table(healthy) + \
        "\n\n## Table 2: healthy against each fault\n\n" + fault_table(healthy, faults) + "\n"
    out = fixtures_dir / "tables.md"
    out.write_text(text, encoding="utf-8")
    return out
