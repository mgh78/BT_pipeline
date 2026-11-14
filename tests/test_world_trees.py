"""The trees in tests/world_trees/, and compare_worlds.py against the fake Unity.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compare_worlds  # noqa: E402
import config  # noqa: E402
from modules import xml_tree  # noqa: E402
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.scene import load_scene  # noqa: E402
from test_unity_world import FakeUnity  # noqa: E402

FOLDER = Path(__file__).parent / 'world_trees'
FILES = sorted(FOLDER.glob('*.xml'))


def test_there_is_one_tree_per_scene():
    assert sorted(path.stem for path in FILES) == sorted(config.SCENES)


@pytest.mark.parametrize('path', FILES, ids=lambda p: p.stem)
def test_every_tree_passes_the_check_and_runs_on_the_mock(path):
    tree = path.read_text()
    checks, _, _ = xml_tree.check_xml(tree)
    assert xml_tree.passed(checks), [c.message for c in checks if c.blocking]
    for tag in ('Inverter', 'Retry', 'Repeat', 'Timeout', 'FailureIsSuccess'):
        assert f'<{tag}' not in tree
    result = execute(tree, MockWorld.from_scene(load_scene(path.stem)))
    assert result['status'] == 'SUCCESS', result.get('error')


def final(path):
    result = execute(path.read_text(), MockWorld.from_scene(load_scene(path.stem)))
    return {o['id']: o for o in result['final_table']['objects']}, result


def test_what_the_trees_do_on_the_mock():
    objects, _ = final(FOLDER / 'scene2_2.xml')
    assert objects['yellow_bowl']['liquid_color'] == 'mixed'
    objects, _ = final(FOLDER / 'scene4.xml')
    assert sum(o['on'] == 'dark_green_crate_2' for o in objects.values()) == 2
    objects, _ = final(FOLDER / 'scene5.xml')
    assert objects['transparent_measuring_cylinder_2']['liquid_color'] == 'mixed'
    objects, result = final(FOLDER / 'scene8.xml')
    assert [f['fault'] for f in result['final_table']['faults']] == ['spill']
    assert objects['transparent_test_tube_1']['closed_by']


@pytest.mark.parametrize('path', FILES, ids=lambda p: p.stem)
def test_a_unity_that_follows_the_mock_rules_is_the_same(path):
    server = FakeUnity(path.stem)
    try:
        record = compare_worlds.compare(path.read_text(), path.stem, 'object', 1,
                                        client=server.client())
    finally:
        server.stop()
    assert record['verdict'] == 'SAME', record['differences']
    assert 'Verdict: SAME' in compare_worlds.format_comparison(record)


def test_a_different_unity_is_reported():
    def not_there(request, connection):
        return {'action_happened': False, 'code': 'not_in_location', 'fault': '',
                'reason': 'red_cube fell off red_box', 'duration_s': 3.0}
    server = FakeUnity('scene1', act=not_there)
    try:
        record = compare_worlds.compare((FOLDER / 'scene1.xml').read_text(), 'scene1',
                                        'object', 1, client=server.client())
    finally:
        server.stop()
    assert record['verdict'] == 'DIFFERENT'
    assert record['status'] == {'mock': 'SUCCESS', 'unity': 'FAILURE', 'same': False}
    assert record['events'][0]['code'] == 'not_in_location'
    text = compare_worlds.format_comparison(record)
    assert 'DIFFERENT' in text and 'red_cube fell off red_box' in text


def test_unity_not_running_is_an_error_not_a_crash(monkeypatch):
    import socket
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        monkeypatch.setattr(config, 'UNITY_PORT', probe.getsockname()[1])
    record = compare_worlds.compare((FOLDER / 'scene1.xml').read_text(), 'scene1', 'object', 1)
    assert record['verdict'] == 'ERROR' and 'not reachable' in record['error']
    assert 'Verdict: ERROR' in compare_worlds.format_comparison(record)
