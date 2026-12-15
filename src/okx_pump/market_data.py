"""Fetch and verify the approved OKX Stage 0 development snapshot."""

import argparse
from pathlib import Path

from .market_data_archives import fetch
from .market_data_build import build
from .market_data_verify import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("fetch", "build", "verify"):
        sub = commands.add_parser(command)
        sub.add_argument("--raw", type=Path, default=Path("data/raw"))
        if command != "fetch":
            sub.add_argument("--snapshot", type=Path, default=Path("data/snapshots/stage-0-dev"))
        if command == "build":
            sub.add_argument("--follow-fetch", action="store_true", help="build from each ZIP as it is pinned")
        if command == "verify":
            sub.add_argument("--replay", type=Path, default=Path("data/snapshots/stage-0-dev-replay"))
            sub.add_argument("--evidence", type=Path, default=Path("data/verification/stage-0"))
            sub.add_argument("--report", type=Path, default=Path("docs/stage-0-verification.md"))
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.raw)
    elif args.command == "build":
        build(args.raw, args.snapshot, follow=args.follow_fetch)
    else:
        verify(args.raw, args.snapshot, args.replay, args.evidence, args.report)


if __name__ == "__main__":
    main()
