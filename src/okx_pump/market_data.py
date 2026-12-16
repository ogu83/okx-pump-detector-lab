"""Fetch and verify the approved OKX Stage 0 development snapshot."""

import argparse
from pathlib import Path

from .market_data_archives import fetch
from .market_data_build import build
from .market_data_verify import verify
from .market_data_build_v2 import build_v2
from .market_data_verify_v2 import verify_v2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("fetch", "build", "verify", "build-v2", "verify-v2"):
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
        if command == "build-v2":
            sub.add_argument("--previous", type=Path, default=Path("data/snapshots/stage-0-dev"))
            sub.set_defaults(snapshot=Path("data/snapshots/stage-0-dev-v2"))
        if command == "verify-v2":
            sub.add_argument("--previous", type=Path, default=Path("data/snapshots/stage-0-dev"))
            sub.add_argument("--replay", type=Path, default=Path("data/snapshots/stage-0-dev-v2-replay"))
            sub.add_argument("--evidence", type=Path, default=Path("data/verification/stage-0-v2"))
            sub.set_defaults(snapshot=Path("data/snapshots/stage-0-dev-v2"))
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.raw)
    elif args.command == "build":
        build(args.raw, args.snapshot, follow=args.follow_fetch)
    elif args.command == "build-v2":
        build_v2(args.raw, args.previous, args.snapshot)
    elif args.command == "verify-v2":
        verify_v2(args.raw, args.previous, args.snapshot, args.replay, args.evidence)
    else:
        verify(args.raw, args.snapshot, args.replay, args.evidence, args.report)


if __name__ == "__main__":
    main()
