"""Find nodes and HasProperty that ask for a class of the ontology, on the real scenes.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules import xml_tree  # noqa: E402
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.scene import load_scene  # noqa: E402
from modules.world import WorldObject  # noqa: E402


def world(scene_number):
    return MockWorld.from_scene(load_scene(scene_number))


def ids(objects):
    return sorted(o.id for o in objects)


def document(*nodes):
    """An XML tree whose root Sequence holds ``nodes``."""
    body = '\n'.join(f'      {node}' for node in nodes)
    return ('<root main_tree_to_execute="MainTree">\n'
            '  <BehaviorTree ID="MainTree">\n'
            '    <Sequence name="Root" memory="true">\n'
            f'{body}\n'
            '    </Sequence>\n'
            '  </BehaviorTree>\n'
            '</root>\n')


def blocking(text):
    checks, _, _ = xml_tree.check_xml(text)
    return [check for check in checks if check.blocking]


# --- Finding by class ---------------------------------------------------------------------

@pytest.mark.parametrize('scene_number, expected', [
    ('scene1', ['blue_cube', 'red_cube']),
    ('scene4', ['brown_cuboid', 'red_cuboid_1', 'red_cuboid_2', 'red_cuboid_3',
                'red_cuboid_4']),
    ('scene7', ['blue_cube_1', 'blue_cube_2', 'green_cube_1', 'green_cube_2', 'red_cuboid_1',
                'red_cuboid_2', 'red_cuboid_3', 'red_cuboid_4', 'red_cuboid_5',
                'yellow_cube']),
])
def test_block_finds_every_cube_and_cuboid(scene_number, expected):
    assert ids(world(scene_number).perceive({'type': 'block'})) == expected


def test_receptacle_finds_the_box_and_the_crate_but_not_the_palette():
    assert ids(world('scene7').perceive({'type': 'receptacle'})) == ['dark_green_crate',
                                                                    'red_box']


def test_tube_holder_finds_both_holders():
    assert ids(world('scene8').perceive({'type': 'tube_holder'})) == [
        'grey_test_tube_holder', 'white_foam_test_tube_holder']


def test_a_type_still_finds_only_that_type():
    assert ids(world('scene8').perceive({'type': 'test tube holder'})) == [
        'grey_test_tube_holder']


def test_has_property_accepts_a_class():
    result = execute(document(
        '<FindOne name="FindCube" key="cube" type="cube"/>',
        '<HasProperty name="CubeIsBlock" obj="{cube}" property="type" value="block"/>'),
        world('scene1'))
    assert result['status'] == 'SUCCESS'


# --- The syntax check ---------------------------------------------------------------------

def test_the_check_accepts_a_class():
    assert blocking(document('<FindAll name="FindBlocks" key="blocks" type="block"/>')) == []


@pytest.mark.parametrize('value', ['spoon', 'object'])
def test_the_check_refuses_an_unknown_name_and_the_root(value):
    problems = blocking(document(f'<FindOne name="FindSpoon" key="spoon" type="{value}"/>'))
    assert problems
    message = ' '.join(problem.message for problem in problems)
    # The check names the line, as for every property: 'line 4: type="spoon" is not …'.
    assert (f'line 4: type="{value}" is not a type or class the robot knows '
            f'(types: cube, cuboid, ') in message
    assert '; classes: block, liquid_vessel, ' in message


# --- A whole tree -------------------------------------------------------------------------

def blocks_into(colour):
    return document(
        f'<FindOne name="FindBox" key="box" type="box" color="{colour}"/>',
        '<FindAll name="FindBlocks" key="blocks" type="block"/>',
        '<ForEach name="ForEachBlock" source_key="blocks" target_key="block">'
        '<Place name="PlaceBlock" obj="{block}" location="{box}"/></ForEach>')


@pytest.mark.parametrize('scene_number, colour, box, count', [
    ('scene7', 'red', 'red_box', 10),
    ('scene1', 'blue', 'blue_box', 2),
])
def test_every_block_goes_into_the_box(scene_number, colour, box, count):
    result = execute(blocks_into(colour), world(scene_number))
    assert result['status'] == 'SUCCESS'
    blocks = [o for o in result['final_table']['objects'] if o['type'] in ('cube', 'cuboid')]
    assert len(blocks) == count
    assert all(o['on'] == box for o in blocks)


# --- The properties derived from a disposition ---------------------------------------------

CYLINDERS = ['transparent_measuring_cylinder_1', 'transparent_measuring_cylinder_2',
             'transparent_measuring_cylinder_3']


def test_pour_container_finds_the_cylinders_and_the_bowl():
    assert ids(world('scene2_2').perceive({'pour_container': True})) == [*CYLINDERS,
                                                                        'yellow_bowl']


def test_test_tubes_cannot_pour():
    assert world('scene8').perceive({'pour_container': True}) == []


def test_closable_finds_the_test_tubes():
    assert ids(world('scene8').perceive({'closable': True})) == [
        'transparent_test_tube_1', 'transparent_test_tube_2', 'transparent_test_tube_3']


@pytest.mark.parametrize('scene_number, type_name, status', [
    ('scene2_2', 'measuring cylinder', 'SUCCESS'),
    ('scene8', 'test tube', 'FAILURE'),
])
def test_has_property_asks_for_a_disposition(scene_number, type_name, status):
    result = execute(document(
        f'<FindOne name="FindVessel" key="vessel" type="{type_name}"/>',
        '<HasProperty name="VesselCanPour" obj="{vessel}" property="pour_container" '
        'value="True"/>'), world(scene_number))
    assert result['status'] == status


def test_the_derived_properties_are_not_stored():
    snapshot = WorldObject(id='red_cube', type='cube', color='red').as_dict()
    assert 'pour_container' not in snapshot and 'closable' not in snapshot


def test_the_check_accepts_a_disposition():
    assert blocking(document(
        '<FindAll name="FindVessels" key="vessels" pour_container="True"/>')) == []


def test_the_check_refuses_a_disposition_that_is_not_true_or_false():
    problems = blocking(document(
        '<FindAll name="FindVessels" key="vessels" pour_container="maybe"/>'))
    assert 'must be True or False' in ' '.join(problem.message for problem in problems)


POUR_EVERY_VESSEL = '''<root main_tree_to_execute="MainTree"><BehaviorTree ID="MainTree"><Sequence name="Root" memory="true">
  <FindAll name="FindVessels" key="vessels" type="liquid_vessel" holds_liquid="True" pour_container="True"/>
  <ForEach name="ForEachVessel" source_key="vessels" target_key="vessel">
    <Sequence name="PourVessel" memory="true">
      <FindOne name="FindBowl" key="bowl" type="bowl"/>
      <Pour name="PourIntoBowl" source="{vessel}" target="{bowl}"/>
    </Sequence>
  </ForEach>
</Sequence></BehaviorTree></root>
'''


def test_every_vessel_that_can_pour_is_poured_into_the_bowl():
    result = execute(POUR_EVERY_VESSEL, world('scene2_2'))
    assert result['status'] == 'SUCCESS'
    objects = {o['id']: o for o in result['final_table']['objects']}
    assert all(not objects[c]['holds_liquid'] for c in CYLINDERS)
    assert objects['yellow_bowl']['holds_liquid']
    assert objects['yellow_bowl']['liquid_color'] == 'mixed'
