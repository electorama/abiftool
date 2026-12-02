import io
import json
import zipfile

from abiflib.core import (
    consolidate_jabmod_voteline_objects,
    convert_abif_to_jabmod,
    convert_jabmod_to_abif,
)
from abiflib.irv_tally import IRV_dict_from_jabmod
from abiflib.pairwise_tally import pairwise_count_dict
from abiflib.sfjson_fmt import convert_sfjson_to_jabmod


def test_repeated_ranks_survive_cvr_and_abif_conversion():
    container = io.BytesIO()
    with zipfile.ZipFile(container, 'w') as archive:
        files = {
            'CandidateManifest.json': {'List': [
                {'Id': 1, 'ContestId': 6, 'Description': 'Peltola'},
                {'Id': 2, 'ContestId': 6, 'Description': 'Heikes'},
            ]},
            'ContestManifest.json': {'List': [
                {'Id': 6, 'Description': 'Senate', 'NumOfRanks': 3},
            ]},
            'ElectionEventManifest.json': {'List': [{'Description': 'Test'}]},
            'CvrExport_0.json': {'Sessions': [
                {'Original': {'Cards': [{'Contests': [{
                    'Id': 6,
                    'Marks': [
                        {'CandidateId': cand, 'Rank': rank}
                        for cand, rank in marks
                    ],
                }]}]}}
                for marks in (
                    [(1, 1), (2, 2), (1, 3)],
                    [(1, 3), (2, 2), (1, 1)],
                    [(1, 1), (2, 2)],
                )
            ]},
        }
        for name, data in files.items():
            archive.writestr(name, json.dumps(data))

    imported = convert_sfjson_to_jabmod(container, contestid=6)
    expected_first_round = {'Peltola': 3, 'Heikes': 0}
    expected_pairwise = {
        'Peltola': {'Peltola': None, 'Heikes': 3},
        'Heikes': {'Peltola': 0, 'Heikes': None},
    }
    assert IRV_dict_from_jabmod(imported)['rounds'][0] == expected_first_round
    assert pairwise_count_dict(imported) == expected_pairwise
    consolidated = consolidate_jabmod_voteline_objects(imported)
    abif = convert_jabmod_to_abif(consolidated)
    expected_votelines = ['2:Peltola>Heikes>Peltola', '1:Peltola>Heikes']
    assert abif.splitlines()[-2:] == expected_votelines
    parsed = convert_abif_to_jabmod(abif)
    assert IRV_dict_from_jabmod(parsed)['rounds'][0] == expected_first_round
    assert pairwise_count_dict(parsed) == expected_pairwise
    assert convert_jabmod_to_abif(parsed).splitlines()[-2:] == expected_votelines


def test_repeated_candidate_ballot_transfers_to_next_candidate():
    parsed = convert_abif_to_jabmod('1:Peltola>Heikes>Peltola\n2:Heikes\n2:Sullivan\n')
    assert IRV_dict_from_jabmod(parsed)['rounds'] == [
        {'Peltola': 1, 'Heikes': 2, 'Sullivan': 2},
        {'Heikes': 3, 'Sullivan': 2},
    ]
