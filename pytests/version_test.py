"""Tests for abiflib.version and abiftool.py --version."""

import subprocess
import sys
from pathlib import Path

import pytest

from abiflib import version as abifversion


def _git(repo, *args):
    return subprocess.run(
        ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.com', *args],
        capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A throwaway abiftool-like checkout with one commit at 1.2.0."""
    (tmp_path / 'pyproject.toml').write_text('[project]\nname = "abiftool"\nversion = "1.2.0"\n')
    _git(tmp_path, 'init', '-q')
    _git(tmp_path, 'add', 'pyproject.toml')
    _git(tmp_path, 'commit', '-q', '-m', 'release')
    monkeypatch.setattr(abifversion, '_CHECKOUT', str(tmp_path))
    return tmp_path


def test_version_untagged_has_hash(checkout):
    head = _git(checkout, 'rev-parse', '--short', 'HEAD')
    assert abifversion.abiftool_version() == f'1.2.0+g{head}'


def test_version_at_clean_release_tag_is_plain(checkout):
    _git(checkout, 'tag', 'v1.2.0')
    assert abifversion.abiftool_version() == '1.2.0'


def test_version_dirty_checkout(checkout):
    _git(checkout, 'tag', 'v1.2.0')
    (checkout / 'pyproject.toml').write_text(
        '[project]\nname = "abiftool"\nversion = "1.2.0"\n# edited\n')
    head = _git(checkout, 'rev-parse', '--short', 'HEAD')
    assert abifversion.abiftool_version() == f'1.2.0+g{head}.dirty'


def test_version_without_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(abifversion, '_CHECKOUT', str(tmp_path))
    assert abifversion.abiftool_version()  # installed metadata or "unknown"


def test_cli_version_flag():
    cli = Path(__file__).resolve().parents[1] / 'abiftool.py'
    result = subprocess.run([sys.executable, str(cli), '--version'],
                            capture_output=True, text=True, check=True)
    assert result.stdout.startswith('abiftool ')
    assert result.stdout.split()[1] == abifversion.abiftool_version()
