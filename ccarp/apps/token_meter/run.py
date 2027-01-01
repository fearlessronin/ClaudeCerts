"""CLI for the token meter. The offline calculator runs with --project. No model is called.

Usage:
  python -m ccarp.apps.token_meter.run --project --model haiku_4_5 --prefix-tokens 4600 --calls-per-hour 60
  python -m ccarp.apps.token_meter.run --project --model sonnet_5_6 --calls-per-hour 2
"""

from __future__ import annotations

import argparse

from ccarp.apps.token_meter.calc import cheapest, compare
from ccarp.core.config import load_config, load_model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Token meter: project cache cost for a repeated prompt.")
    parser.add_argument("--project", action="store_true", help="run the offline calculator (required)")
    parser.add_argument("--model", default="haiku_4_5", help="a model name from config.yaml")
    parser.add_argument("--prefix-tokens", type=int, default=4600, help="cacheable prefix: instructions and reference")
    parser.add_argument("--suffix-tokens", type=int, default=300, help="uncached part: the item")
    parser.add_argument("--output-tokens", type=int, default=200, help="output per call")
    parser.add_argument("--calls-per-hour", type=int, required=False, default=60)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.project:
        print("Nothing to do. Add --project for the offline calculator.")
        return 0
    model = load_model(load_config(), args.model)
    strategies = compare(model, args.prefix_tokens, args.suffix_tokens, args.output_tokens, args.calls_per_hour)
    print(f"model={model.name} ({model.model_id}) prefix={args.prefix_tokens} suffix={args.suffix_tokens} "
          f"output={args.output_tokens} calls/hour={args.calls_per_hour}")
    print(f"{'strategy':16} {'writes/h':>9} {'reads/h':>8} {'$/hour':>10} {'$/1000 calls':>13}")
    for strategy in strategies:
        print(f"{strategy.name:16} {strategy.writes_per_hour:>9} {strategy.reads_per_hour:>8} "
              f"{strategy.cost_per_hour_usd:>10.5f} {strategy.cost_per_1000_calls_usd:>13.4f}")
    best = cheapest(strategies)
    no_cache = strategies[0]
    if best is no_cache:
        print("Caching costs more than it saves at this call rate: send no cache breakpoint.")
    else:
        saving = 1 - best.cost_per_hour_usd / no_cache.cost_per_hour_usd
        print(f"Cheapest: {best.name}, saving {saving:.0%} against no cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
