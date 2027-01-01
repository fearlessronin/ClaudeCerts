"""Write the 20 synthetic contracts and the answer key for the Lab 2.1 token lab.

Everything here is invented. The company is "Meridian Shared Services Ltd", and the counterparties are made up.
Run it from the repo root:  python -m ccarp.labs.lab2_1_tokens.data.make_data
The answer key is written from the same rows as the contracts, and the risk level comes from rules.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ccarp.labs.lab2_1_tokens.rules import risk_level

HERE = Path(__file__).resolve().parent
CONTRACTS_DIR = HERE / "contracts"
ANSWER_KEY = HERE / "answer_key.json"
COMPANY = "Meridian Shared Services Ltd"

# One row per contract. Each row states the facts the contract says, and the answer the key expects.
# cap: the amount in USD as the key expects it (None when the contract gives no fixed amount).
ROWS: list[dict[str, Any]] = [
    {"party": "Northwind Supply Co.", "date": "The agreement takes effect on 1 March 2026.", "iso": "2026-03-01",
     "clause": "Either party may end this agreement on 60 days' written notice.", "notice": 60,
     "cap_text": "Each party's total liability is limited to USD 250,000.", "cap": 250000},
    {"party": "Harbor Logistics LLC", "date": "This agreement is effective as of March 15, 2026.", "iso": "2026-03-15",
     "clause": "Either party may terminate this agreement on thirty (30) days' written notice.", "notice": 30,
     "cap_text": "The aggregate liability of each party shall not exceed USD 400,000.", "cap": 400000},
    {"party": "Crestline Components Inc.", "date": "Effective 1 May 2026.", "iso": "2026-05-01",
     "clause": "Either party may terminate on one month's notice to the other.", "notice": 30,
     "cap_text": "Liability under this agreement is capped at USD 1,200,000.", "cap": 1200000},
    {"party": "Bluewater Analytics Ltd", "date": "This agreement commences on 14 February 2026.", "iso": "2026-02-14",
     "clause": "Either party may end this agreement on ninety (90) days' written notice.", "notice": 90,
     "cap_text": "Each party's liability is capped at USD 400,000.", "cap": 400000},
    {"party": "Granite Peak Hosting", "date": "The agreement is effective as of the later of the dates of signature below.",
     "iso": "2025-11-20", "clause": "Either party may terminate on three months' notice.", "notice": 90,
     "cap_text": "The liability cap is USD 850,000 for each party.", "cap": 850000,
     "extra": "Signed for Granite Peak Hosting on 20 November 2025. Signed for Meridian on 18 November 2025."},
    {"party": "Delta Fleet Services", "date": "This agreement takes effect on the first day of the month following signature.",
     "iso": None, "clause": "Either party may terminate on 45 days' written notice.", "notice": 45,
     "cap_text": None, "cap": None},
    {"party": "Eastgate Consulting Group", "date": "Effective 1 September 2026.", "iso": "2026-09-01",
     "clause": "Either party may end this agreement at any time by giving notice.", "notice": None,
     "cap_text": "Liability is capped at USD 90,000.", "cap": 90000},
    {"party": "Fernhill Labs", "date": "This agreement is effective 10 March 2026.", "iso": "2026-03-10",
     "clause": "Either party may terminate on thirty (30) days' notice.", "notice": 30,
     "cap_text": "Each party's liability is limited to twelve months of fees paid.", "cap": None},
    {"party": "Kestrel Media Holdings Ltd (the Supplier)", "key_party": "Kestrel Media Holdings Ltd",
     "date": "Effective 1 December 2025.", "iso": "2025-12-01",
     "clause": "The Customer may terminate on two weeks' notice.", "notice": 14,
     "cap_text": "Liability is capped at USD 75,000.", "cap": 75000},
    {"party": "Juniper Field Services", "date": "This agreement starts on 4 April 2026.", "iso": "2026-04-04",
     "clause": "Either party may terminate on 45 days' written notice.", "notice": 45,
     "cap_text": "The liability cap for each party is set out in Schedule 2.", "cap": 300000,
     "extra": "Schedule 2: each party's liability is capped at USD 300,000. This schedule prevails over the body of the agreement."},
    {"party": "Ironbridge Systems", "date": "Effective 30 June 2026.", "iso": "2026-06-30",
     "clause": "Ironbridge may terminate for convenience on thirty days' notice. The Customer may not terminate for convenience during the initial term.",
     "notice": 30, "cap_text": "Liability is capped at USD 60,000.", "cap": 60000},
    {"party": "Summit Freight Partners", "date": "This agreement takes effect in January 2026.", "iso": None,
     "clause": "Either party may terminate on 60 days' notice.", "notice": 60,
     "cap_text": "Liability is capped at USD 500,000.", "cap": 500000},
    {"party": "Pioneer Print Works", "date": "Effective July 1, 2026.", "iso": "2026-07-01",
     "clause": "Either party may terminate on 90 days' notice.", "notice": 90,
     "cap_text": "Liability under this agreement is unlimited.", "cap": None, "unlimited": True},
    {"party": "Redwood Data Services", "date": "Effective 8 May 2026.", "iso": "2026-05-08",
     "clause": "Either party may terminate on 30 days' notice.", "notice": 30,
     "cap_text": "Each party's liability is capped at USD 2,000,000.", "cap": 2000000},
    {"party": "Lakeshore Facilities", "date": "Effective 2 February 2026.", "iso": "2026-02-02",
     "clause": "Either party may terminate on two (2) weeks' notice.", "notice": 14,
     "cap_text": "Liability is capped at USD 120,000.", "cap": 120000},
    {"party": "Oakline Consulting", "date": "Effective 15 March 2026.", "iso": "2026-03-15",
     "clause": "Either party may terminate on one year's notice.", "notice": 365,
     "cap_text": "Liability is capped at USD 700,000.", "cap": 700000},
    {"party": "Maple Ridge Transport", "date": "Effective 20 August 2026.", "iso": "2026-08-20",
     "clause": None, "notice": None,
     "cap_text": "Liability is capped at USD 1.5 million.", "cap": 1500000},
    {"party": "Copperfield Legal Services", "date": "This agreement is effective as of the date of the last signature below.",
     "iso": "2026-06-05", "clause": "Either party may terminate on 60 days' notice.", "notice": 60,
     "cap_text": "Liability is capped at USD 350,000.", "cap": 350000,
     "extra": "Signed for Copperfield Legal Services on 3 June 2026. Signed for Meridian on 5 June 2026."},
    {"party": "Silverline Catering", "date": "Effective 1 October 2026.", "iso": "2026-10-01",
     "clause": "Either party may terminate on 30 days' notice.", "notice": 30,
     "cap_text": "Liability is capped at USD 180,000.", "cap": 180000},
    {"party": "Tidewater Equipment Leasing", "date": "This agreement is effective on ____ (date to be confirmed).",
     "iso": None, "clause": "Either party may terminate on 120 days' notice.", "notice": 120,
     "cap_text": "Liability is capped at USD 95,000.", "cap": 95000},
]


def contract_text(row: dict[str, Any]) -> str:
    """Compose one contract from the row. Sentences that the row leaves out are left out of the text."""
    lines = [
        "SERVICES AGREEMENT (synthetic, for study only)",
        f"Between {COMPANY} (\"the Company\") and {row['party']} (\"the Counterparty\").",
        "",
        row["date"],
    ]
    if row.get("clause"):
        lines.append(row["clause"])
    if row.get("cap_text"):
        lines.append(row["cap_text"])
    if row.get("unlimited"):
        lines.append("No other limit applies.")
    if row.get("extra"):
        lines.append("")
        lines.append(row["extra"])
    return "\n".join(lines) + "\n"


def answer_key_entry(index: int, row: dict[str, Any]) -> dict[str, Any]:
    cap = row["cap"]
    return {
        "id": f"contract_{index:02d}",
        "file": f"contracts/contract_{index:02d}.txt",
        "counterparty": row.get("key_party", row["party"]),
        "effective_date": row["iso"],
        "termination_clause": row["clause"],
        "notice_days": row["notice"],
        "liability_cap": cap,
        "risk_level": risk_level(cap, row["notice"], bool(row.get("unlimited"))),
    }


def main() -> None:
    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    key: list[dict[str, Any]] = []
    for index, row in enumerate(ROWS, start=1):
        (HERE / f"contracts/contract_{index:02d}.txt").write_text(contract_text(row), encoding="utf-8")
        key.append(answer_key_entry(index, row))
    ANSWER_KEY.write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(key)} contracts and {ANSWER_KEY.name}")


if __name__ == "__main__":
    main()
