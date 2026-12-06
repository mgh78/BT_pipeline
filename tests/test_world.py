"""The world interface the tree's nodes use.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import dataclasses
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from modules import ontology  # noqa: E402
from modules.world import World, WorldObject, apply_in_use  # noqa: E402


def test_field_names_are_the_perception_properties():
    # The properties derived from a disposition are no fields on purpose: the ontology
    # answers them from the type, and nothing is stored.
    fields = {f.name for f in dataclasses.fields(WorldObject)}
    derived = set(ontology.disposition_properties())
    wanted = {'type', *config.PERCEPTION_COLOR_PROPERTIES, *config.PERCEPTION_BOOLEAN_PROPERTIES}
    assert wanted - derived <= fields
    obj = WorldObject(id='red_cube', type='cube', color='red')
    for name in derived:
        assert getattr(obj, name) is False


def test_world_cannot_be_instantiated():
    with pytest.raises(TypeError):
        World()


def test_repr_is_the_id_and_as_dict_is_json_ready():
    obj = WorldObject(id='red_cube', type='cube', color='red',
                      position={'x': 0.6, 'y': 0.05, 'z': 0.03})
    assert repr(obj) == 'red_cube'
    assert repr([obj]) == '[red_cube]'
    data = json.loads(json.dumps(obj.as_dict()))
    assert data['id'] == 'red_cube' and data['position']['y'] == 0.05 and data['on'] is None


# --- in_use ---------------------------------------------------------------------------

def test_a_new_object_is_not_in_use():
    assert WorldObject(id='cap', type='test tube cap', color='yellow').in_use is False
    assert WorldObject(id='cap', type='test tube cap', color='yellow').as_dict()['in_use'] is False


def test_apply_in_use_marks_exactly_the_caps_that_close_something():
    tube_1 = WorldObject(id='tube_1', type='test tube', color='transparent',
                         closed=True, closed_by='cap_2')
    tube_2 = WorldObject(id='tube_2', type='test tube', color='transparent')
    cap_1 = WorldObject(id='cap_1', type='test tube cap', color='yellow', in_use=True)
    cap_2 = WorldObject(id='cap_2', type='test tube cap', color='yellow')
    objects = [tube_1, tube_2, cap_1, cap_2]
    apply_in_use(objects)
    assert {o.id: o.in_use for o in objects} == {
        'tube_1': False, 'tube_2': False, 'cap_1': False, 'cap_2': True}
