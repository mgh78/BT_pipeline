"""The hard commands: one tree can do each of them on all 10 versions of its table."""

import pytest

from evaluation import hard_set, hard_trees
from modules.executor import execute
from modules.mock_world import MockWorld


def right_on(command, tree):
    """The numbers of the versions on which the tree does the command."""
    right = []
    for number, (_, objects, _) in enumerate(hard_set.tables(command), 1):
        world = MockWorld(objects)
        result = execute(tree, world)
        events = [e for tick in result['trace'] for e in tick['events']]
        if result['status'] == 'SUCCESS' and hard_set.is_correct(command, objects, world.objects, events):
            right.append(number)
    return right


def test_the_set_is_complete():
    assert [c.number for c in hard_set.COMMANDS] == [f'H{n}' for n in range(1, 37)]
    assert all(len(hard_set.versions(table)) == 10 for table in hard_set.TABLES)


@pytest.mark.parametrize('command', hard_set.COMMANDS, ids=lambda c: c.number)
def test_the_correct_tree_is_right_on_all_versions(command):
    assert right_on(command, hard_trees.RIGHT[command.number]) == list(range(1, 11))


@pytest.mark.parametrize('command', hard_set.COMMANDS, ids=lambda c: c.number)
def test_the_wrong_trees_are_found(command):
    assert len(right_on(command, hard_trees.SIMPLE[command.number])) < 10
    today = right_on(command, hard_trees.TODAY[command.number])
    assert 1 in today and len(today) < 10


def test_the_model_sees_what_the_robot_sees():
    command = next(c for c in hard_set.COMMANDS if c.number == 'H21')
    _, objects, scene = hard_set.tables(command)[0]
    text = scene.objects_block()
    assert len(scene.objects) == len(objects)
    assert text.count('closed') == 2 and text.count('in use') == 2
