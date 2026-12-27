"""The study set of the evaluation: commands, table versions and the result check."""

import pytest

from evaluation.outcomes import run_tree
from evaluation.study_set import COMMANDS, PRACTICE, scene_of, versions
from evaluation.study_trees import TREES
from modules.mock_world import MockWorld
from modules.scene import load_scene

ALL = COMMANDS + PRACTICE
SCENES = sorted({command.scene for command in ALL})


def _versions(scene_number):
    return versions(scene_number, MockWorld.from_scene(load_scene(scene_number)).objects)


def test_the_study_has_36_commands_and_6_practice_commands():
    assert len(COMMANDS) == 36 and len(PRACTICE) == 6
    assert all(len(_versions(scene)) == 10 for scene in SCENES)


@pytest.mark.parametrize('command', ALL, ids=[str(c.number) for c in ALL])
def test_the_correct_tree_is_right_on_all_10_versions(command):
    correct, _ = TREES[command.number]
    for number, (change, objects) in enumerate(_versions(command.scene), 1):
        result = run_tree(command, correct, objects)
        assert result['outcome'] == 'right', (number, change, result)


def test_only_ten_blocks_is_wrong_on_version_3_only_and_says_success_there():
    command = next(c for c in PRACTICE if c.number == 'P4')
    wrong = TREES['P4'][1]['only ten blocks']
    results = [run_tree(command, wrong, objects) for _, objects in _versions('scene7')]
    assert [r['outcome'] for r in results] == ['right'] * 2 + ['goal_mismatch'] + ['right'] * 7
    assert results[2]['tree_status'] == 'SUCCESS'


@pytest.mark.parametrize('scene_number', SCENES)
def test_version_1_is_shown_as_the_scene_file_lists_it(scene_number):
    scene = load_scene(scene_number)
    _, objects = _versions(scene_number)[0]
    assert scene_of(scene, objects).objects_block() == scene.objects_block()
