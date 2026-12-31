"""CLI: which configured surface satisfies a policy file. Offline only; it makes no model call.

Usage:
  python -m ccarp.apps.surface_check.run --policy ccarp/apps/surface_check/samples/policy_us_only.yaml
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ccarp.apps.surface_check.check import load_and_evaluate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check which surface satisfies a policy.")
    parser.add_argument("--policy", type=Path, required=True, help="policy YAML file")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    requirements, rows = load_and_evaluate(args.policy)
    print(f"policy: {requirements.name} (residency {requirements.residency}, requires {', '.join(requirements.requires) or 'nothing'})")
    for row in rows:
        mark = "SATISFIES" if row.satisfies else "fails"
        print(f"\n{row.surface}: {mark}")
        print(f"  residency: {row.residency}: {row.residency_reason}")
        for feature, status in row.features.items():
            print(f"  {feature}: {status}")
    satisfying = [row.surface for row in rows if row.satisfies]
    print(f"\nsurfaces that satisfy the policy: {', '.join(satisfying) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
