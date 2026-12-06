"""Our own ForEach (modules/bt_nodes.py): it runs its child once for every item, and does
nothing when the list is empty. py_trees' own ForEach ticks its child once even then.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import os
import sys

import py_trees
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules import bt_nodes, xml_tree  # noqa: E402
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.scene import load_scene  # noqa: E402

SUCCESS = py_trees.common.Status.SUCCESS
FAILURE = py_trees.common.Status.FAILURE


@pytest.fixture(autouse=True)
def clean_blackboard():
    py_trees.blackboard.Blackboard.clear()
    yield
    py_trees.blackboard.Blackboard.clear()


def document(*nodes):
    body = '\n'.join(f'      {node}' for node in nodes)
    return ('<root main_tree_to_execute="MainTree">\n'
            '  <BehaviorTree ID="MainTree">\n'
            '    <Sequence name="Root" memory="true">\n'
            f'{body}\n'
            '    </Sequence>\n'
            '  </BehaviorTree>\n'
            '</root>\n')


def run(xml, scene_number):
    return execute(xml, MockWorld.from_scene(load_scene(scene_number)))


def events(result):
    return [event for tick in result['trace'] for event in tick['events']]


class Record(py_trees.behaviour.Behaviour):
    """A child that writes down the item under key, and fails on the item fail_on."""

    def __init__(self, name, key, seen, fail_on=None):
        super().__init__(name=name)
        self.key, self.seen, self.fail_on = key, seen, fail_on
        self.client = self.attach_blackboard_client(name=name)
        self.client.register_key(key=key, access=py_trees.common.Access.READ)

    def update(self):
        item = self.client.get(self.key)
        self.seen.append(item)
        return FAILURE if item == self.fail_on else SUCCESS


def tick_until_done(root):
    tree = py_trees.trees.BehaviourTree(root)
    for _ in range(50):
        tree.tick()
        if root.status in (SUCCESS, FAILURE):
            return root.status
    raise AssertionError('the tree did not finish')


def set_list(key, items):
    writer = py_trees.blackboard.Client(name='Writer')
    writer.register_key(key=key, access=py_trees.common.Access.WRITE)
    writer.set(key, items)


# --- 1. Two objects: the child runs twice ---------------------------------------------

def test_two_objects_run_the_child_twice_with_each_in_turn():
    set_list('items', ['blue_cube', 'red_cube'])
    seen = []
    loop = bt_nodes.ForEach(name='ForEachItem', child=Record('Record', 'target', seen),
                            source_key='items', target_key='target')
    assert tick_until_done(loop) == SUCCESS
    assert seen == ['blue_cube', 'red_cube']


def test_a_find_all_of_two_objects_places_both():
    result = run(document(
        '<FindAll name="FindCubes" key="cubes" type="cube"/>',
        '<FindOne name="FindBox" key="box" type="box" color="red"/>',
        '<ForEach name="ForEachCube" source_key="cubes" target_key="target">'
        '<Place name="PlaceCube" obj="{target}" location="{box}"/></ForEach>'), 'scene1')
    assert result['status'] == 'SUCCESS'
    assert [e['arguments']['obj'] for e in events(result)] == ['blue_cube', 'red_cube']


# --- 2. and 3. An empty list: nothing happens, and the loop succeeds ------------------

def test_an_empty_list_with_a_child_that_uses_the_target_succeeds():
    result = run(document(
        '<FindAll name="FindCups" key="cups" type="cup"/>',
        '<FindOne name="FindBox" key="box" type="box"/>',
        '<ForEach name="ForEachCup" source_key="cups" target_key="cup">'
        '<Place name="PlaceCup" obj="{cup}" location="{box}"/></ForEach>'), 'scene1')
    assert result['status'] == 'SUCCESS'
    assert 'error' not in result
    assert events(result) == []


def test_an_empty_list_with_a_child_that_does_not_use_the_target_does_nothing():
    result = run(document(
        '<FindAll name="FindCups" key="cups" type="cup"/>',
        '<FindOne name="FindCube" key="cube" type="cube" color="blue"/>',
        '<FindOne name="FindBox" key="box" type="box" color="red"/>',
        '<ForEach name="ForEachCup" source_key="cups" target_key="cup">'
        '<Place name="PlaceCube" obj="{cube}" location="{box}"/></ForEach>'), 'scene1')
    assert result['status'] == 'SUCCESS'
    assert events(result) == []
    cube = next(o for o in result['final_table']['objects'] if o['id'] == 'blue_cube')
    assert cube['on'] != 'red_box'


# --- 4. A failing child ends the loop ---------------------------------------------------

def test_a_child_that_fails_on_the_second_item_fails_the_loop():
    set_list('items', ['first', 'second', 'third'])
    seen = []
    loop = bt_nodes.ForEach(name='ForEachItem',
                            child=Record('Record', 'target', seen, fail_on='second'),
                            source_key='items', target_key='target')
    assert tick_until_done(loop) == FAILURE
    assert seen == ['first', 'second']


# --- 5. A ForEach inside a ForEach --------------------------------------------------------

def test_a_for_each_inside_a_for_each():
    set_list('rows', [['a', 'b'], [], ['c']])
    seen = []
    inner = bt_nodes.ForEach(name='ForEachCell', child=Record('Record', 'cell', seen),
                             source_key='row', target_key='cell')
    outer = bt_nodes.ForEach(name='ForEachRow', child=inner,
                             source_key='rows', target_key='row')
    assert tick_until_done(outer) == SUCCESS
    assert seen == ['a', 'b', 'c']


# --- 6. Every built tree uses our ForEach -------------------------------------------------

LOOP = document('<FindAll name="FindCubes" key="cubes" type="cube"/>',
                '<FindOne name="FindBox" key="box" type="box"/>',
                '<ForEach name="ForEachCube" source_key="cubes" target_key="cube">'
                '<Place name="PlaceCube" obj="{cube}" location="{box}"/></ForEach>')


def _loops(root):
    return [node for node in root.iterate() if node.name == 'ForEachCube']


def test_the_check_builds_our_for_each():
    _, built, _ = xml_tree.check_xml(LOOP)
    [loop] = _loops(built)
    assert isinstance(loop, bt_nodes.ForEach)
    assert isinstance(loop, py_trees.decorators.Decorator)


def test_a_tree_built_for_a_world_uses_our_for_each():
    world = MockWorld.from_scene(load_scene('scene1'))
    [loop] = _loops(xml_tree.build_tree(LOOP, bt_nodes.registry(world)))
    assert isinstance(loop, bt_nodes.ForEach)
    assert type(loop).__name__ == 'ForEach'


# --- 7. The judged mode's tree from the live check on scene2_2 ---------------------------

POUR_BY_TYPE = document(
    '<FindAll name="FindLiquidMeasuringCylinders" key="measuringCylinders" '
    'type="measuring cylinder" holds_liquid="True"/>',
    '<ForEach name="ForEachLiquidMeasuringCylinder" source_key="measuringCylinders" '
    'target_key="measuringCylinder"><Sequence name="PourMeasuringCylinderIntoBowl" '
    'memory="true"><FindOne name="FindBowlForMeasuringCylinder" key="measuringCylinderBowl" '
    'type="bowl"/><Pour name="PourMeasuringCylinder" source="{measuringCylinder}" '
    'target="{measuringCylinderBowl}"/></Sequence></ForEach>',
    '<FindAll name="FindLiquidBottles" key="bottles" type="bottle" holds_liquid="True"/>',
    '<ForEach name="ForEachLiquidBottle" source_key="bottles" target_key="bottle">'
    '<Sequence name="PourBottleIntoBowl" memory="true"><FindOne name="FindBowlForBottle" '
    'key="bottleBowl" type="bowl"/><Pour name="PourBottle" source="{bottle}" '
    'target="{bottleBowl}"/></Sequence></ForEach>',
    '<FindAll name="FindLiquidCups" key="cups" type="cup" holds_liquid="True"/>',
    '<ForEach name="ForEachLiquidCup" source_key="cups" target_key="cup">'
    '<Sequence name="PourCupIntoBowl" memory="true"><FindOne name="FindBowlForCup" '
    'key="cupBowl" type="bowl"/><Pour name="PourCup" source="{cup}" target="{cupBowl}"/>'
    '</Sequence></ForEach>')


def test_the_judged_modes_pour_tree_on_scene2_2_succeeds():
    result = run(POUR_BY_TYPE, 'scene2_2')
    assert result['status'] == 'SUCCESS', result.get('error')
    assert 'error' not in result
    objects = {o['id']: o for o in result['final_table']['objects']}
    for number in (1, 2, 3):
        assert not objects[f'transparent_measuring_cylinder_{number}']['holds_liquid']
    assert objects['yellow_bowl']['liquid_color'] == 'mixed'
    assert [e['arguments']['source'] for e in events(result)] == [
        'transparent_measuring_cylinder_1', 'transparent_measuring_cylinder_2',
        'transparent_measuring_cylinder_3']
