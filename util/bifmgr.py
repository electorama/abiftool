#!/usr/bin/env python3
"""Inspect and maintain a local bifhub checkout."""

import argparse

from bifmgr_cmds import analyze


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze.register(subparsers)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
