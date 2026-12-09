"""Inspect manifest references and tracked ABIF files without changing them."""

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys


SECTIONS = {
    "errors": "Manifest errors",
    "missing": "Missing references",
    "ambiguous": "Ambiguous references",
    "no-output": "Entries without ballot output",
    "unreferenced": "Unreferenced ballots",
    "suspect": "Suspect ABIF files",
    "duplicates": "Possible duplicate ballot groups",
}


SLOW = ("suspect", "duplicates")


def section_list(value):
    names = [name.strip() for name in value.split(",") if name.strip()]
    unknown = [name for name in names if name not in SECTIONS]
    if unknown or not names:
        raise argparse.ArgumentTypeError(
            f"unknown section {', '.join(unknown) or value!r}; choose from {', '.join(SECTIONS)}")
    return names


def register(subparsers):
    parser = subparsers.add_parser("analyze", help=__doc__)
    parser.add_argument("--bifhub-root", type=Path, help="Path to a bifhub checkout")
    parser.add_argument("--verbose", action="store_true", help="List every item in each section")
    parser.add_argument("--limit", type=int, default=5, metavar="N",
                        help="Items to list per section without --verbose (default: 5)")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--all", action="store_true",
                       help="Also parse every ballot file for the slow sections: " + ", ".join(SLOW))
    which.add_argument("--section", type=section_list, metavar="NAMES",
                       help="Comma-separated sections to analyze. Names: " + ", ".join(SECTIONS))
    parser.set_defaults(func=run_analyze)


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True
    ).stdout


def checkout_root(explicit):
    try:
        root = Path(os.fsdecode(git(explicit or Path.cwd(), "rev-parse",
                                    "--show-toplevel").rstrip(b"\n")))
    except subprocess.CalledProcessError:
        raise ValueError("could not find a Git checkout; pass --bifhub-root PATH") from None

    if explicit is not None and explicit.resolve() != root:
        raise ValueError("--bifhub-root must point to the root of the checkout")
    if not (root / "00election-sources").is_dir():
        raise ValueError(f"{root} has no 00election-sources/ directory; pass --bifhub-root PATH")
    return root


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("expected a checkout-relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"path must stay inside the checkout: {value!r}")
    return path


def manifest_references(root, tracked, sections):
    import yaml

    referenced = set()
    manifests = sorted((root / "00election-sources").glob("*.elsrc.yml"))
    for path in manifests:
        label = path.relative_to(root).as_posix()
        try:
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not isinstance(document, dict) or not isinstance(document.get("elections"), list):
                raise ValueError("expected a mapping with an elections list")
            base = relative_path(document.get("abifloc_subdir", "."))
        except (OSError, ValueError, yaml.YAMLError) as exc:
            sections["Manifest errors"].append(f"{label}: {exc}")
            continue

        for index, entry in enumerate(document["elections"], 1):
            location = f"{label} election {index}"
            try:
                if not isinstance(entry, dict):
                    raise ValueError("expected an election mapping")
                value = entry.get("abifloc")
                if value is None:
                    sections["Entries without ballot output"].append(location)
                    continue
                filename = relative_path(value)
                if filename.suffix != ".abif":
                    raise ValueError(f"expected an ABIF path: {value!r}")
            except ValueError as exc:
                sections["Manifest errors"].append(f"{location}: {exc}")
                continue

            target = (base / filename).as_posix()
            # Check the former checkout-relative interpretation for diagnostics.
            legacy_target = filename.as_posix()
            if target in tracked:
                referenced.add(target)
                if legacy_target != target and legacy_target in tracked:
                    sections["Ambiguous references"].append(
                        f"{location}: {target} (current), {legacy_target} (legacy)"
                    )
            else:
                hint = f" (legacy match: {legacy_target})" if legacy_target in tracked else ""
                sections["Missing references"].append(f"{location}: {target}{hint}")
    return len(manifests), referenced


def ballot_signature(model):
    # Unique display names allow comparison across converters that rename tokens.
    # Include the token when names collide, and keep repeated ranked marks.
    candidates = model["candidates"]
    name_counts = collections.Counter(candidates.values())
    labels = {
        token: (name, token if name_counts[name] > 1 else "")
        for token, name in candidates.items()
    }
    ballots = collections.Counter()
    for line in model["votelines"]:
        marks = line.get("ranked_marks")
        if marks is None:
            marks = line["prefs"].items()
        ballot = sorted(
            json.dumps((labels[token], data.get("rank"), data.get("rating")))
            for token, data in marks
        )
        ballots[tuple(ballot)] += line["qty"]
    payload = json.dumps((sorted(labels.values()), sorted(ballots.items())))
    return hashlib.sha256(payload.encode("utf-8")).digest()


def inspect_ballots(root, paths, sections):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from abiflib.core import convert_abif_to_jabmod

    duplicates = collections.defaultdict(list)
    for name in paths:
        path = root / name
        try:
            if path.is_symlink() and not path.exists():
                sections["Suspect ABIF files"].append(f"{name}: dangling symlink")
                continue
            if root not in path.resolve().parents:
                sections["Suspect ABIF files"].append(f"{name}: points outside the checkout")
                continue
            source = path.read_text(encoding="utf-8")
        except (OSError, ValueError, RuntimeError) as exc:
            sections["Suspect ABIF files"].append(f"{name}: {exc}")
            continue

        try:
            model = convert_abif_to_jabmod(source)
            count = sum(line["qty"] for line in model["votelines"])
            if count <= 0:
                problem = "zero ballots"
                if "TODO: Implement actual ballot data conversion" in source:
                    problem = "placeholder stub"
                sections["Suspect ABIF files"].append(f"{name}: {problem}")
            else:
                duplicates[ballot_signature(model)].append(name)
        except Exception as exc:
            sections["Suspect ABIF files"].append(f"{name}: {type(exc).__name__}: {exc}")

    return [paths for paths in duplicates.values() if len(paths) > 1]


def run_analyze(args):
    try:
        root = checkout_root(args.bifhub_root)
        entries = git(root, "ls-files", "-t", "-z", "--", "*.abif").split(b"\0")
        tracked = {os.fsdecode(entry[2:]) for entry in entries if entry}
        present = {os.fsdecode(entry[2:]) for entry in entries if entry and not entry.startswith(b"S ")}
        sections = {title: [] for title in SECTIONS.values()}
        count, referenced = manifest_references(root, tracked, sections)
        sections["Unreferenced ballots"] = sorted(present - referenced)
        if args.section:
            names = args.section
        else:
            names = [name for name in SECTIONS if args.all or name not in SLOW]
        if any(name in SLOW for name in names):
            groups = inspect_ballots(root, sorted(present), sections)
            sections["Possible duplicate ballot groups"] = [", ".join(g) for g in groups]
    except (OSError, ValueError, subprocess.CalledProcessError, ImportError) as exc:
        print(f"bifmgr.py analyze: {exc}", file=sys.stderr)
        return 1

    print(f"bifhub: {root}")
    print(f"Checked {len(present)} tracked ABIF files and {count} manifests "
          f"({len(tracked - present)} ABIF files outside the sparse checkout).")
    shown = [SECTIONS[name] for name in names]
    truncated = False
    for title in shown:
        findings = sections[title]
        print(f"\n{title} ({len(findings)})")
        listed = findings if args.verbose else findings[:max(args.limit, 0)]
        for finding in listed:
            print(f"  {finding}")
        if len(listed) < len(findings):
            print(f"  ... {len(findings) - len(listed)} more")
            truncated = True
    if truncated:
        print("\nUse --verbose to list everything.")
    if not args.all and not args.section:
        print("Skipped the slow sections (" + ", ".join(SLOW) + "); use --all to include them.")
    return 0
