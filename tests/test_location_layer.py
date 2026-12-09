"""The location layer in trees: find nodes and HasProperty with area, on the mock world.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules import ontology, world_rules, xml_tree  # noqa: E402
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.scene import load_scene  # noqa: E402
from modules.world import WorldObject  # noqa: E402


def world(scene_number):
    return MockWorld.from_scene(load_scene(scene_number))


def document(*nodes):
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
    return [check.message for check in checks if check.blocking]


# --- Worlds and nodes ------------------------------------------------------------------

def test_find_all_packages_in_the_front():
    found = world('scene6').perceive({'type': 'package', 'area': 'front'})
    assert sorted(o.id for o in found) == ['white_marked_package_1', 'white_package_3']


def _after_place(value):
    return execute(document(
        '<FindOne name="FindPackage" key="package" type="package" marked="True" area="front"/>',
        '<FindOne name="FindPalette" key="palette" type="palette"/>',
        '<Place name="PlacePackage" obj="{package}" location="{palette}"/>',
        f'<HasProperty name="PackageArea" obj="{{package}}" property="area" value="{value}"/>'),
        world('scene6'))


def test_the_area_changes_after_place():
    moved = _after_place('middle right')
    assert moved['status'] == 'SUCCESS'
    package = next(o for o in moved['final_table']['objects']
                   if o['id'] == 'white_marked_package_1')
    assert package['on'] == 'brown_palette'
    assert _after_place('front')['status'] == 'FAILURE'


def test_area_is_not_stored():
    obj = WorldObject(id='red_cube', type='cube', color='red',
                      position={'x': 0.7, 'y': 0.0, 'z': 0.0})
    assert obj.area == 'front center'
    assert 'area' not in obj.as_dict()


def test_an_object_without_a_position_is_in_no_area():
    obj = WorldObject(id='red_cube', type='cube', color='red')
    assert obj.area is None
    assert not any(world_rules.matches(obj, {'area': area}) for area in ontology.areas())


FRONT_BLOCKS = document(
    '<FindAll name="FindFrontBlocks" key="blocks" type="block" area="front"/>',
    '<ForEach name="ForEachBlock" source_key="blocks" target_key="block">'
    '<Sequence name="PlaceBlock" memory="true">'
    '<FindOne name="FindRedBox" key="redBox" type="box" color="red"/>'
    '<Place name="PlaceBlockInBox" obj="{block}" location="{redBox}"/></Sequence></ForEach>')


def test_every_block_in_the_front_goes_into_the_red_box():
    result = execute(FRONT_BLOCKS, world('scene7'))
    assert result['status'] == 'SUCCESS'
    in_box = sorted(o['id'] for o in result['final_table']['objects'] if o['on'] == 'red_box')
    assert in_box == ['green_cube_1', 'green_cube_2', 'red_cuboid_2', 'red_cuboid_3',
                      'red_cuboid_5', 'yellow_cube']


# --- The syntax check --------------------------------------------------------------------

@pytest.mark.parametrize('area', ['front left', 'left'])
def test_the_check_accepts_an_area(area):
    assert blocking(document(f'<FindAll name="FindCubes" key="cubes" area="{area}"/>')) == []


@pytest.mark.parametrize('area', ['left side', 'table', 'middle'])
def test_the_check_refuses_a_name_that_is_no_area(area):
    messages = ' '.join(blocking(document(
        f'<FindAll name="FindCubes" key="cubes" area="{area}"/>')))
    assert (f'area="{area}" is not an area of the table (areas: '
            f'{", ".join(ontology.areas())})') in messages


def test_the_check_refuses_the_old_order_names():
    messages = ' '.join(blocking(document(
        '<FindOne name="FindCube" key="cube" type="cube" position="nearest"/>')))
    assert 'position="nearest" is not one of leftmost, rightmost, backmost, frontmost' in messages
