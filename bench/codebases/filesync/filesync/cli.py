from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import archive, remote, sync


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="filesync")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("sync", "pack", "restore"):
        cmd = sub.add_parser(name)
        cmd.add_argument("source", type=Path)
        cmd.add_argument("target", type=Path)
    push = sub.add_parser("push")
    push.add_argument("archive", type=Path)
    push.add_argument("remote")
    args = parser.parse_args(argv)

    if args.command == "sync":
        copied = sync.sync(args.source, args.target)
        print(f"{len(copied)} file(s) copied")
    elif args.command == "pack":
        print(f"{archive.pack(args.source, args.target)} file(s) packed")
    elif args.command == "restore":
        print(f"{archive.restore(args.source, args.target)} file(s) restored")
    else:
        remote.push(args.archive, args.remote)
        print("pushed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
