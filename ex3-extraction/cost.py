"""Cost estimates, the per-run budget cap, and the per-run cost log.

Rates come from pricing.json. The values there are placeholders until you check them against the
current pricing page. Budget decisions and logged dollar figures are only as accurate as those rates.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from extract import Usage

PRICING_FILE = Path(__file__).resolve().parent / "pricing.json"


class BudgetExceeded(Exception):
    """The next request would take the run over --max-budget-usd."""


@dataclass(frozen=True)
class Pricing:
    input_per_mtok: float
    output_per_mtok: float
    batch_discount: float

    def usd(self, usage: Usage, batch: bool) -> float:
        raw = usage.input_tokens * self.input_per_mtok + usage.output_tokens * self.output_per_mtok
        factor = self.batch_discount if batch else 1.0
        return raw * factor / 1_000_000


def load_pricing(path: Path = PRICING_FILE) -> Pricing:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Pricing(
        input_per_mtok=float(data["input_per_mtok"]),
        output_per_mtok=float(data["output_per_mtok"]),
        batch_discount=float(data["batch_discount"]),
    )


def estimate_usd(params: dict[str, Any], pricing: Pricing, batch: bool) -> float:
    """Upper-bound estimate before a call: input tokens about 1 per 4 characters of the request,
    output at max_tokens."""
    input_tokens = len(json.dumps(params, ensure_ascii=False)) // 4
    return pricing.usd(Usage(input_tokens, int(params["max_tokens"])), batch)


def check_budget(spent: float, estimate: float, cap: float, what: str) -> None:
    if spent + estimate > cap:
        raise BudgetExceeded(
            f"{what} would bring spend to about ${spent + estimate:.4f}, over the cap of ${cap:.2f}"
        )


@dataclass
class CostLog:
    entries: list[dict[str, Any]] = field(default_factory=list)

    def add(self, name: str, stage: str, usage: Usage, usd: float) -> None:
        self.entries.append({"name": name, "stage": stage, **asdict(usage), "usd": round(usd, 6)})

    @property
    def total_usd(self) -> float:
        return round(sum(e["usd"] for e in self.entries), 6)

    def as_dict(self, cap: float, model: str) -> dict[str, Any]:
        return {"model": model, "cap_usd": cap, "total_usd": self.total_usd, "requests": self.entries}
