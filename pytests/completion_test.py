import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(('current', 'words', 'expected'), [
    ('--conta', ['--conta'], ['--container']),
    ('--fr', ['--fr'], ['--from']),
    ('--fromf', ['--fromf'], []),
    ('s', ['--from', 's'], ['sfjson', 'stlcvr', 'sftxt']),
    ('s', ['--fromfmt', 's'], ['sfjson', 'stlcvr', 'sftxt']),
    ('jso', ['-t', 'jso'], ['json']),
    ('jso', ['--to', '=', 'jso'], ['json']),
    ('--to=jso', ['--to=jso'], ['--to=json']),
    ('', ['--to', '='], None),
    ('pairw', ['-m', 'IRV', '--modifier', 'pairw'], ['pairwise']),
    ('ballot with', ['--container', 'ballot with'], [':files']),
    ('ballot', ['ballot'], [':files']),
    ('--ballot', ['--', '--ballot'], [':files']),
    ('', ['--width', ''], []),
])
def test_completion_protocol(current, words, expected):
    cli = Path(__file__).resolve().parents[1] / 'abiftool.py'
    result = subprocess.run(
        [sys.executable, str(cli), '--complete', str(len(words)),
         current, str(cli), *words],
        capture_output=True, text=True, check=True,
    )
    assert result.stderr == ''
    if expected is None:
        assert 'json' in result.stdout.splitlines()
        assert ':files' not in result.stdout.splitlines()
    else:
        assert result.stdout.splitlines() == expected
