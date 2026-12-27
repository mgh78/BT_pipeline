"""Run one tree on one version of a table and say whether the table is right after it.

Used by the runner and by tests/test_evaluation.py, so both count a result the same way:

| The tree says | The table is   | outcome         |
|---------------|----------------|-----------------|
| SUCCESS       | right          | right           |
| SUCCESS       | wrong          | goal_mismatch   |
| anything else | right or wrong | failure         |
| no tree       | -              | no_tree         |

Only ``right`` counts as a success.
"""

from evaluation import hard_set, study_set
from modules.executor import execute
from modules.mock_world import MockWorld

OUTCOMES = ('right', 'goal_mismatch', 'failure', 'no_tree')

_HARD = {command.number for command in hard_set.COMMANDS}


def set_module(command):
    """The module a command comes from: hard_set for H1 to H36, study_set otherwise. It has
    the command's tables and its result check."""
    return hard_set if command.number in _HARD else study_set


def is_correct(command, start, end, events):
    """The result check of the command's own set."""
    return set_module(command).is_correct(command, start, end, events)


def run_tree(command, tree_xml, objects):
    """Run tree_xml on a mock world made of objects (one version). Returns
    {'tree_status', 'table_right', 'outcome'}; tree_status is the executor's status."""
    world = MockWorld(objects)
    result = execute(tree_xml, world)
    events = [event for tick in result['trace'] for event in tick['events']]
    right = is_correct(command, objects, world.objects, events)
    if result['status'] != 'SUCCESS':
        outcome = 'failure'
    else:
        outcome = 'right' if right else 'goal_mismatch'
    return {'tree_status': result['status'], 'table_right': right, 'outcome': outcome}


NO_TREE = {'tree_status': 'NO_TREE', 'table_right': None, 'outcome': 'no_tree'}
