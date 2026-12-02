from abiflib import (
    convert_abif_to_jabmod,
    IRV_dict_from_jabmod,
    abiflib_test_log
)
import pathlib
import pytest
from abiftestfuncs import *
from abiflib.irv_tally import IRV_result_from_abifmodel, get_IRV_report


def test_irv_separates_blank_exhausted_and_overvoted_ballots():
    jabmod = convert_abif_to_jabmod('4:A\n3:B\n1:C\n2:A=B\n3:\n')
    result = IRV_result_from_abifmodel(jabmod)
    irv = result['irv_dict']
    first, final = irv['roundmeta']

    assert irv['winner'] == ['A']
    assert (first['startingqty'], final['startingqty']) == (13, 11)
    assert (first['blankqty'], final['blankqty']) == (3, 3)
    assert (first['exhaustedqty'], final['exhaustedqty']) == (0, 1)
    assert (first['overvoteqty'], final['overvoteqty']) == (2, 0)
    assert result['blank_ballots'] == 3
    assert result['overvote_ballots'] == 2
    assert result['final_round_exhausted'] == 1
    assert result['final_round_counted'] == 7
    assert result['total_ballots'] == 13
    assert 'Blank ballots: 3\n  Exhausted votes: 1' in get_IRV_report(irv)


@pytest.mark.parametrize(
    'cmd_args, inputfile, pattern',
    [
        # irv test001
        pytest.param(
            ['-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-scores.abif',
            r"Chat: 15",
            id='irv_textout_001'),
        # irv test002
        pytest.param(
            ['-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-STAR.abif',
            r'The IRV winner is Knox',
            id='irv_textout_002'),
        # irv test003
        pytest.param(
            ['-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-STAR-score-difference.abif',
            r"Knox: 17",
            id='irv_textout_003'),
        # irv test004
        pytest.param(
            ['-t', 'text', '-m', 'IRV'],
            'testdata/commasep/tn-example-scores-and-commas.abif',
            r"Knox: 58",
            id='irv_textout_004'),
        # irv test005
        pytest.param(
            ['-t', 'text', '-m', 'IRV'],
            'testdata/burl2009/burl2009.abif',
            r'The IRV winner is Kiss',
            id='irv_textout_005'),
        # irv test006
        # FIXME - There are a number of interpretations of this
        # example.  The abiftool implmementation of IRV/RCV may need
        # to be tweaked to match the popular usage of IRV/RCV.
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/commasep/jman722-example.abif',
            r'The IRV winner is Georgie',
            id='irv_textout_006'),
        # irv test007
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-overvote-02.abif',
            r"Memph: 42",
            id='irv_textout_007'),
        # irv test008
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-overvote-02.abif',
            r"Total starting votes: 100",
            id='irv_textout_008'),
        # irv test009
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-overvote-02.abif',
            r"Total counted votes: 83",
            id='irv_textout_009'),
        # irv test010
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-overvote-02.abif',
            r'Overvotes: 17',
            id='irv_textout_010'),
        # irv test011
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-overvote-02.abif',
            r'Eliminated this round: Chat, Knox, Nash',
            id='irv_textout_011'),
        # irv test012
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/commasep/jman722-example.abif',
            r'Total starting votes: 24',
            id='irv_textout_012'),
        # irv test013
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/mock-elections/tennessee-example-irv-tie.abif',
            r'The IRV winners are Knox and Memph',
            id='irv_textout_013'),
        # irv test014
        pytest.param(
            ['-f', 'abif', '-t', 'irvjson'],
            'testdata/mock-elections/tennessee-example-irv-tie.abif',
            r'Knoxville, TN and Memphis, TN',
            id='irv_textout_014'),
        # irv test015
        pytest.param(
            ['-f', 'abif', '-t', 'irvjson'],
            'testdata/burl2009/burl2009.abif',
            r'Bob Kiss \(Progressive\)',
            id='irv_textout_015'
        ),
        # irv test016 - Test that countedqty equals sum of candidate votes in final round
        pytest.param(
            ['-f', 'abif', '-t', 'text', '-m', 'IRV'],
            'testdata/burl2009/burl2009.abif',
            r'Total counted votes: 8374',
            id='irv_textout_016'
        )
    ]
)
def test_IRV_text_output(cmd_args, inputfile, pattern):
    print(inputfile)
    from pathlib import Path
    print(Path(inputfile).read_text())
    assert check_regex_in_output(cmd_args, inputfile, pattern)


@pytest.mark.parametrize(
    'abif_filename',
    ['testdata/mock-elections/tennessee-example-scores.abif'],
    ids=['irv_multicall_001'],
)
def test_IRV_multiple_calls(abif_filename):
    abiftext = pathlib.Path(abif_filename).read_text()
    jabmod = convert_abif_to_jabmod(abiftext)
    call001 = IRV_dict_from_jabmod(jabmod)
    call002 = IRV_dict_from_jabmod(jabmod)
    outstr = f"{len(call001['rounds'])=}\n"
    outstr += f"{len(call002['rounds'])=}\n"
    abiflib_test_log(outstr)

    assert len(call001['rounds']) == len(call002['rounds'])


# Additional IRV tests moved from core_test.py
# These tests use JSON output format to verify IRV calculation logic

irv_json_testlist = [
    # TEST IRV_005:
    # Test IRV with the SF 2018 special election, checking if the winner is correct
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/california/sf2018special-results.abif',
        'is_equal',
        ["roundmeta", -1, "winner"],
        ["LONDON_BREED"],
        id='irv_json_005'
    ),
    # TEST IRV_006:
    # Test IRV with the SF 2018 special election, checking for eliminated candidates
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/california/sf2018special-results.abif',
        'is_equal',
        ["roundmeta", -1, "eliminated"],
        ["MARK_LENO"],
        id='irv_json_006'
    ),
    # TEST IRV_007:
    # Test IRV with the SF 2018 special election, checking for starting quantity of votes
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/california/sf2018special-results.abif',
        'is_equal',
        ["roundmeta", -1, "startingqty"],
        254016,
        id='irv_json_007'
    ),
    # TEST IRV_008:
    # Test IRV with the SF 2018 special election, checking the final count of votes for the winner
    # FIXME - the report from the city says Breed won with 115977 in the final round, but my
    # count shows 116020
    # SF Report:
    #  https://www.sfelections.org/results/20180605/data/20180627/mayor/20180627_mayor.pdf
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/california/sf2018special-results.abif',
        'is_equal',
        ["rounds", -1, "LONDON_BREED"],
        116020,
        id='irv_json_008'
    ),
    # TEST IRV_009:
    # Test IRV with the SF 2018 special election, checking if a WRITE_IN candidate is present
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/california/sf2018special-results.abif',
        'is_equal',
        ["roundmeta", 0, "eliminated", 3],
        r'WRITE_IN',
        id='irv_json_009'
    ),
    # TEST IRV_010:
    # Test IRV with a mock election, checking if it uses 14 rounds as expected
    pytest.param(
        ['-f', 'abif', '-t', 'irvjson'],
        'testdata/mock-elections/mock-twotie.abif',
        'contains',
        ["roundmeta", 13, "all_eliminated"],
        r'F',
        id='irv_json_010'
    ),
    # TEST IRV_016:
    # Test the deprecated '-t irvjson' parameter, which will be replaced by "-t json -m IRV" combo
    pytest.param(['-f', 'abif', '-t', 'irvjson'],
                 'testdata/mock-elections/tennessee-example-simple.abif',
                 'is_equal',
                 ["winner", 0],
                 "Knox",
                 id='irv_json_016'),
    # TEST IRV_017:
    # Test the modern "-t json -m IRV" combo
    pytest.param(['-f', 'abif', '-t', 'json', '-m', 'IRV'],
                 'testdata/mock-elections/tennessee-example-simple.abif',
                 'is_equal',
                 ["winner", 0],
                 "Knox",
                 id='irv_json_017'),
]


@pytest.mark.parametrize(
    'cmd_args, inputfile, testtype, keylist, value', irv_json_testlist
)
def test_irv_json_output(cmd_args, inputfile, testtype, keylist, value):
    """Test IRV JSON output format"""
    run_json_output_test_from_abif(cmd_args, inputfile, testtype, keylist, value)
