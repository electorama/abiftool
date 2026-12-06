#!/usr/bin/env python3
'''abiflib/version.py - report the abiftool version'''

# Copyright (c) 2026 Rob Lanphier
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# Versioning (see docs/release-checklist.org):
# - a release is X.Y.Z or X.Y.ZrcN, set in pyproject.toml in a commit
#   tagged vX.Y.Z[rcN]
# - between releases, main carries the next version with .dev0
# - a git checkout reports e.g. 0.35.0.dev0+g81d7907, with .dirty for
#   uncommitted changes, unless HEAD is the clean release tag

import os
import re
import subprocess

_CHECKOUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pyproject_version():
    """Return the version in the checkout's pyproject.toml, if abiftool's."""
    try:
        with open(os.path.join(_CHECKOUT, 'pyproject.toml')) as f:
            text = f.read()
    except OSError:
        return None
    if not re.search(r'^name\s*=\s*"abiftool"', text, flags=re.MULTILINE):
        return None
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    return m.group(1) if m else None


def _git(*args):
    result = subprocess.run(['git', '-C', _CHECKOUT, *args],
                            capture_output=True, text=True, timeout=10)
    return result.stdout.strip() if result.returncode == 0 else None


def _git_label(version):
    """Return the local version label for a checkout, '' at a clean tag."""
    if not os.path.exists(os.path.join(_CHECKOUT, '.git')):
        return None
    try:
        head = _git('rev-parse', '--short', 'HEAD')
        if not head:
            return None
        dirty = bool(_git('status', '--porcelain', '--untracked-files=no'))
        tags = (_git('tag', '--points-at', 'HEAD') or '').split()
    except (OSError, subprocess.SubprocessError):
        return None
    if not dirty and f"v{version}" in tags:
        return ''
    return f"g{head}" + (".dirty" if dirty else "")


def abiftool_version():
    """Return the abiftool version, labeled with the git hash in a checkout."""
    version = _pyproject_version()
    if version:
        label = _git_label(version)
        return f"{version}+{label}" if label else version
    try:
        from importlib.metadata import version as dist_version, PackageNotFoundError
    except ImportError:
        return "unknown"
    try:
        return dist_version('abiftool')
    except PackageNotFoundError:
        return "unknown"
