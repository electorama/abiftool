# bifmgr.py

`util/bifmgr.py` is a planned abiftool utility for inspecting and maintaining a local checkout of bifhub, the separate repository of ABIF election files and `.elsrc.yml` source manifests. It will use abiflib to inspect ballots.

## First version

The first subcommand, `analyze`, will report missing or ambiguous manifest references, unreferenced ballots, and suspect ABIF files. It will leave the bifhub checkout untouched. This is task t0004 in the sibling `bifhub-planning` repository, which also contains the inventory prototype.

The next experiment is a staged offline import of one cached Debian tally (planning task t0003). It will reuse abiftool's converter, show the proposed destination and changes, and verify that a rerun produces the same output.

## Open questions

1. How should `bifmgr.py analyze` find the local bifhub checkout?

    - Recommendation (Codex): Start with an explicit path. From the abiftool root, the proposed invocation is `python3 util/bifmgr.py analyze --bifhub-root ~/src/bifhub`. With no flag, find the Git root of the current directory and verify it contains `00election-sources/`. If discovery fails, show how to pass the flag. An invalid explicit path should produce an error.
    - A saved checkout path or an environment variable could simplify repeated runs from abiftool or another directory. If a saved setting becomes useful, an explicit setup command could record an existing checkout for later invocations.
    - RobLa:
