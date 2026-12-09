# bifmgr.py

`util/bifmgr.py` is a planned abiftool utility for producing ABIF election files from their published sources and for maintaining a local checkout of bifhub, the separate repository of ABIF election files and `.elsrc.yml` source manifests. It will use abiflib to convert and inspect ballots.

This document records the design as understood on 2026-12-06, after RobLa's answers in [Open questions](#open-questions). Planning tasks live in the sibling `bifhub-planning` repository.

## Goals

1. **abiftool works on its own.** A fresh abiftool checkout can download and convert a small set of elections without bifhub, using one or two manifests that ship with abiftool.
2. **Anyone can reproduce the published files.** With bifhub's manifests, anyone can regenerate every `.abif` file that abif.electorama.com serves, byte for byte. abiftool users are encouraged to check out bifhub too, possibly only the part for the elections they care about, such as one city.
3. **RobLa curates bifhub.** bifhub holds committed copies of the files, organized by source, with manifests that record provenance and election IDs.

## Manifests replace fetchspecs

RobLa intends to deprecate abiftool's fetchspecs (2026-12-06). The `.elsrc.yml` manifest becomes both the recipe and the catalog:

- **Recipe:** where each input comes from and how each file is converted (`srcfmt`, `contest_string`, `contestid`, `archive_subfile` and so on).
- **Catalog:** which files bifhub holds, their provenance, and their election IDs.

Today's manifests are exports of the fetchspecs and drop some converter inputs, so they cannot yet replay every conversion. Each fetchspec becomes a complete manifest; then the fetchspecs go.

abiftool ships a few manifests of its own (location to be decided; see [Open questions](#open-questions)). bifmgr reads manifests from there and from a bifhub checkout, through the same code.

## Layout

bifhub's top level has two directories (RobLa, 2026-12-06):

- **`primary/`** holds data from the publisher of the official results, one directory per source, for example `primary/vote.nyc/` for New York City, `primary/sfelections.org/`, and the Debian elections.
- **`secondary/`** holds data republished by someone else, which may duplicate elections in `primary/`, for example `secondary/bolson.org/`, `secondary/preflib.org/`, and the St. Louis CVRs that Felix Sargent publishes on GitHub (`fsargent/approval-vote`).

abiftool's `localabif/` stays, as a mirror of bifhub's layout: the same `primary/` and `secondary/` tree under a different root. Its older per-collection directories (`localabif/newyork/`, `localabif/bolson-nameq/` and so on) give way to that layout as each collection moves. bifhub's own copy of the old `localabif/` tree is retired.

Because the two trees have the same shape, a file's path below the root is the same in both, and `abifloc_subdir` names a directory under either root. `abifloc` is a bare filename relative to `abifloc_subdir` (bifhub-planning t0008).

Recommendation (Claude): keep each manifest inside the source directory it describes, for example `primary/vote.nyc/vote.nyc.elsrc.yml`, rather than all together in `00election-sources/`. Then a sparse checkout of one source directory (`git sparse-checkout set primary/vote.nyc`) brings that source's recipe, catalog and ballots together, which serves goal 2's one-city user. `abifloc_subdir` could then default to the manifest's own directory.

## What lives where

| Thing | Lives in | Role |
| --- | --- | --- |
| Bundled manifests | abiftool, a few | Recipe and catalog for the elections abiftool needs on its own, such as its test data |
| Manifests | bifhub, one per source | Recipe and catalog for everything abif.electorama.com serves |
| Download cache | abiftool `downloads/` (untracked) | Raw inputs such as CVR zips and tarballs |
| Converted output | abiftool `localabif/` (untracked) | The mirror of bifhub |
| Committed ballots | bifhub `primary/`, `secondary/` | The published copies |
| Fetchspecs | abiftool `fetchspecs/` | Deprecated; converted to manifests, then removed |

## Verbs

Run the read-only analyzer from the abiftool checkout:

```sh
python3 util/bifmgr.py analyze --bifhub-root ~/src/bifhub
```

From inside bifhub, the command can infer the checkout from the current Git root.
The report uses the working tree for manifests and ballot contents and Git's
index for the list of ballot files. It distinguishes source-only entries from
missing references, and checks for legacy checkout-relative path matches
alongside the current `abifloc_subdir` rule. Files outside a sparse checkout
are counted separately. Duplicate-ballot groups are review leads.

The command exits successfully when it produces a report, even if the report
contains findings. Setup or command failures return a nonzero status.

| Verb | Reads | Writes | User |
| --- | --- | --- | --- |
| `download` | manifests | `downloads/` | anyone; uses the network |
| `convert` | manifests, `downloads/` | `localabif/` | anyone; offline and repeatable |
| `stage` | manifests, `downloads/` | a bifhub working tree | RobLa |
| `analyze` | a bifhub checkout | nothing | anyone; read-only checks |

- **`convert` and `stage` are the same conversion with different targets.** `convert` writes under `localabif/`; `stage` writes under a bifhub checkout and also updates each manifest's batch record (generator version from `abiftool.py --version`, input checksums). `stage` writes every file, changed or not, and never commits: RobLa reviews `git diff` and commits.
- **`analyze`** (bifhub-planning t0004) reports missing or ambiguous manifest references, unreferenced ballots, suspect ABIF files, and possible duplicates, and leaves the checkout untouched. By default it skips the slow sections, `suspect` and `duplicates`, which parse every ballot file; `--all` includes them and `--section a,b` picks sections. It lists the first 5 items per section; `--limit N` and `--verbose` change that (bifhub-planning t0011). A later check could compare a fresh `convert` against bifhub to prove goal 2.
- **Choosing manifests:** each verb takes manifest paths, or a source directory such as `primary/vote.nyc`, so a user who only cares about one city works only with that source.
- Recommendation (Claude): record the generator version in the manifest, not inside each `.abif` file, so a converter change that leaves a file's ballots alone does not change its bytes.

## Relation to fetchmgr.py and abiflib

`fetchmgr.py` currently downloads and converts from fetchspecs; `--local-only` converts from the cache. Long term, `download` and `convert` live in `bifmgr.py` (RobLa, 2026-12-06).

- **Into abiflib:** the per-format conversion now in `fetchmgr.py`'s `process_extfilelist()` (the `if srcfmt == ...` chain, the nameq tarball reader and similar) should become an abiflib function that converts one manifest entry to ABIF text. `bifmgr.py convert` and `bifmgr.py stage` call it.
- **`fetchmgr.py`** keeps working from fetchspecs until the manifests can replay everything, then retires with them. The test suite's hint to run `./fetchmgr.py fetchspecs/*` changes to the bifmgr equivalent.
- **Check for each step:** regenerate and require byte-identical output, as done for the NYC and Bolson conversions in bifhub-planning t0005 and t0008.

## First steps

1. **`analyze`** (bifhub-planning t0004), starting from the inventory prototype in bifhub-planning `scripts/abif_inventory.py`.
2. **Extract the converter** into abiflib without changing output.
3. **Make one manifest a complete recipe** (Debian is small and primary), and **build `download` and `convert`** on it, checking byte-identical output against `fetchmgr.py`.
4. **Pilot `stage` on Debian** (bifhub-planning t0003): staged into a bifhub checkout, rerun to show identical output.
5. **Move sources one at a time,** primary first, ending with `secondary/`. Each move completes the source's manifest, stages its files into the new layout, removes the old bifhub copies, and retires its fetchspec.
6. **Bundle abiftool's own manifests** once the format settles, and retire `fetchmgr.py` when the last fetchspec goes.

## Open questions

1. How should `bifmgr.py analyze` find the local bifhub checkout?

    - Recommendation (Codex): Start with an explicit path. From the abiftool root, the proposed invocation is `python3 util/bifmgr.py analyze --bifhub-root ~/src/bifhub`. With no flag, find the Git root of the current directory and verify it contains `00election-sources/`. If discovery fails, show how to pass the flag. An invalid explicit path should produce an error.
    - A saved checkout path or an environment variable could simplify repeated runs from abiftool or another directory. If a saved setting becomes useful, an explicit setup command could record an existing checkout for later invocations.
    - Recommendation (Claude): Agree, and use the same discovery for `stage`. If manifests move into source directories, verify a `primary/` or `secondary/` directory instead of `00election-sources/`, so a sparse checkout is still recognized.
    - RobLa:

2. Should `download` and `convert` live in `bifmgr.py`, or stay in `fetchmgr.py`?

    - Recommendation (Claude): `bifmgr.py`, with the converters moved to a shared module.
    - RobLa (2026-12-06): "download and convert should live in bifmgr.py long term, though there's probably some functionality currently in fetchmgr.py that should live in abiflib."

3. What are the source directory names?

    - RobLa (2026-12-06): `vote.nyc` for New York City. Possibly push everything down a level, under `primary/` and `secondary/`. Bolson, PrefLib and the St. Louis CVRs from Felix Sargent belong in `secondary/`.
    - Still open: names for Alaska, Debian (now `debian-elections/`) and the electorama ABIF test files, and whether a directory is named for a hostname or a jurisdiction (bifhub-planning `docs/bifhub.md`, open question 1).

4. Should `stage` refuse to replace files whose ballots changed?

    - Recommendation (Claude): refuse unless given `--force`.
    - RobLa (2026-12-06): "stage should definitely push everything." In many ways `stage` is `convert` with a different target, because `localabif/` should mirror bifhub.

5. Does `localabif/` need a different default location or name, now that it mirrors bifhub?

    - Recommendation (Claude): keep `localabif/` as the default root, since awt and the tests read it, and let `convert --root DIR` override it.
    - RobLa:

6. Do fetchspecs stay as the recipe?

    - Recommendation (Claude, earlier the same day): yes, so the recipe ships with abiftool.
    - RobLa (2026-12-06): no. Deprecate fetchspecs; ship one or two bifhub manifests with abiftool so it is self-contained, and encourage abiftool users to check out bifhub too, perhaps only one city's part.

7. Which manifests should ship with abiftool, and where?

    - Recommendation (Claude): the ones the test suite needs, such as the small Tennessee example and Debian, in the same `primary/` and `secondary/` layout under a directory like `abiftool/manifests/`. bifmgr then treats that directory as one more manifest root. Keep bifhub's copy as the master, and add an `analyze` check that the bundled copies match it.
    - RobLa:

8. Should manifests live in their source directories instead of `00election-sources/`?

    - Recommendation (Claude): yes; see [Layout](#layout). It is what makes a one-city sparse checkout self-sufficient.
    - RobLa:
