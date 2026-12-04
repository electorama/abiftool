"""Tests for NYC 2025 primary CVR contest matching in abiflib.nycdem_fmt."""

import pytest

from abiflib.nycdem_fmt import _match_contest_rank_columns, _primary_label

# Header shapes copied from the 2025-07-17 NYC primary CVR
HEADERS = [
    'Cast Vote Record',
    'Precinct',
    'DEM Mayor Choice 1 of 5 Citywide (026916)',
    'DEM Mayor Choice 2 of 5 Citywide (226916)',
    'DEM Comptroller Choice 1 of 5 Citywide (026914)',
    'REP Comptroller Choice 1 of 5 Citywide (026942)',
    'DEM Borough President Choice 1 of 4 New York (026918)',
    'DEM Borough President Choice 1 of 5 Kings (026919)',
    'DEM Council Member Choice 1 of 3 1st Council District (027001)',
    'DEM Council Member Choice 1 of 3 10th Council District (027101)',
    'DEM Council Member Choice 1 of 5 47th Council District (027147)',
    'REP Council Member Choice 1 of 5 47th Council District (027247)',
    'REP Council Member Choice 1 of 5 48th Council District (027248)',
    'DEM Delegates to the Judicial Convention 28th Assembly District (027026)',
]


@pytest.mark.parametrize("contest,expected", [
    pytest.param('DEM Mayor', [2, 3], id='nyc_citywide'),
    pytest.param('REP Comptroller', [5], id='nyc_rep_citywide'),
    pytest.param('DEM Manhattan Borough President', [6], id='nyc_bp_county'),
    pytest.param('DEM Brooklyn Borough President', [7], id='nyc_bp_kings'),
    pytest.param('DEM Queens Borough President', [], id='nyc_bp_not_held'),
    pytest.param('DEM Council Member District 01', [8], id='nyc_council_d01'),
    pytest.param('DEM Council Member District 47', [10], id='nyc_dem_d47'),
    pytest.param('REP Council Member District 47', [11], id='nyc_rep_d47'),
    pytest.param('REP Council Member District 01', [], id='nyc_rep_not_held'),
    pytest.param('DEM Council Member District 48', [], id='nyc_dem_not_held'),
])
def test_match_contest_rank_columns(contest, expected):
    """Each contest matches only its own party, office and jurisdiction."""
    got = _match_contest_rank_columns(HEADERS, contest)
    assert got == [HEADERS[i] for i in expected]


@pytest.mark.parametrize("contest,expected", [
    pytest.param('DEM Mayor', 'NYC 2025 Democratic Primary', id='nyc_title_dem'),
    pytest.param('REP Comptroller', 'NYC 2025 Republican Primary',
                 id='nyc_title_rep'),
    pytest.param('Mayor', 'NYC 2025 Primary', id='nyc_title_no_party'),
])
def test_primary_label(contest, expected):
    assert _primary_label(contest) == expected
