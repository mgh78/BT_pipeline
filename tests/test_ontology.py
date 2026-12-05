"""The ontology (ontology/ontology.json, modules/ontology.py).

Three things are checked:
1. The file loads, and the loader refuses a broken file.
2. The ontology agrees with the scenes: every object's type is in it, and its graspable
   comes out the same as the scene's role.
3. The ontology's action rules refuse exactly the actions world_rules refuses, with the
   same sentences, on every scene and many states. This keeps the two from drifting apart
   while the worlds still carry their own copy of the rules.
"""
import copy
import json
import random
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from modules import ontology, world_rules  # noqa: E402
from modules.scene import load_scene  # noqa: E402
from modules.world import WorldObject, apply_in_use  # noqa: E402


# --- 1. Loading ----------------------------------------------------------------------

def test_the_ontology_loads():
    onto = ontology.load()
    assert onto['nodes']['object']['parent'] is None
    assert set(onto['actions']) == {'Place', 'Pour', 'Shake', 'Close'}


def test_classes_and_types():
    assert ontology.is_a('cube', 'block') and ontology.is_a('cuboid', 'block')
    assert ontology.is_a('foam test tube holder', 'tube_holder')
    assert ontology.is_a('foam test tube holder', 'carrier')
    assert not ontology.is_a('foam test tube holder', 'test tube holder')
    assert not ontology.is_a('palette', 'receptacle')
    assert not ontology.is_a('spoon', 'object')            # unknown names never match
    assert 'block' not in ontology.concrete_types()        # a class is never a type
    assert ontology.is_graspable('test tube') and not ontology.is_graspable('bowl')


def test_container_is_not_a_name_of_the_ontology():
    # Removed: no scene has one, and "container" is a normal word in the prompts.
    assert not ontology.known('container')
    assert 'container' not in config.PERCEPTION_TYPES
    assert 'container' not in config.SUPPORT_OBJECTS


def test_dispositions_are_the_facts_of_the_unity_simulation():
    # Containers with a pouring spout in Unity; only test tubes take a cap.
    assert set(ontology.types_with('pour_container')) == {
        'measuring cylinder', 'bowl', 'bottle', 'cup', 'mortar'}
    assert ontology.types_with('closable') == ['test tube']
    assert ontology.fits('test tube cap', 'test tube')
    assert not ontology.fits('test tube cap', 'measuring cylinder')


def _broken(tmp_path, change):
    data = json.loads(ontology.ONTOLOGY_FILE.read_text(encoding='utf-8'))
    change(data)
    path = tmp_path / 'broken.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


def _block(data):
    return next(n for n in data['taxonomy']['children'] if n['_name'] == 'block')


@pytest.mark.parametrize('name, change, message', [
    ('a type twice',
     lambda d: _block(d)['children'].append({'_name': 'cube', 'kind': 'type', 'children': []}),
     'appears twice'),
    ('an unknown disposition',
     lambda d: _block(d)['children'][0].update(dispositions=['flies']),
     'unknown disposition'),
    ('a class with no type',
     lambda d: d['taxonomy']['children'].append({'_name': 'tool', 'kind': 'class', 'children': []}),
     'has no type below it'),
    ('a fits fact that is no closure',
     lambda d: d['relations']['fits']['facts'].append({'closure': 'cube', 'container': 'test tube'}),
     'is not a closure type'),
    ('a precondition with an unknown property',
     lambda d: d['actions']['Shake']['preconditions'].append(
         {'property': {'arg': 'obj', 'name': 'hot', 'equals': False}, 'refusal': 'x'}),
     'unknown property'),
])
def test_a_broken_ontology_is_refused(tmp_path, name, change, message):
    with pytest.raises(ontology.OntologyError, match=message):
        ontology.load(_broken(tmp_path, change))


# --- 2. The scenes ---------------------------------------------------------------------

def _scene_objects(scene_number):
    return [world_rules.from_scene_object(o) for o in load_scene(scene_number).objects]


@pytest.mark.parametrize('scene_number', config.SCENES)
def test_every_scene_object_is_in_the_ontology(scene_number):
    for obj in _scene_objects(scene_number):
        assert obj.type in ontology.concrete_types(), obj.id
        assert ontology.is_graspable(obj.type) == obj.graspable, obj.id


# --- 3. The action rules agree with world_rules ----------------------------------------

class _World:
    """Anything with .objects is a world for world_rules.refusal."""
    def __init__(self, objects):
        self.objects = objects


def _all_types_table():
    """One object of every type, so types that no scene has are checked too."""
    objects = [WorldObject(id=t.replace(' ', '_') + '_1', type=t, color='red',
                           graspable=ontology.is_graspable(t),
                           position={'x': 0.1 * i, 'y': 0.0, 'z': 0.0})
               for i, t in enumerate(ontology.concrete_types())]
    objects += [WorldObject(id='test_tube_cap_2', type='test tube cap', color='red',
                            position={'x': 2.0, 'y': 0.0, 'z': 0.0}),
                WorldObject(id='test_tube_2', type='test tube', color='red',
                            graspable=True, position={'x': 2.1, 'y': 0.0, 'z': 0.0})]
    return objects


def _random_state(objects, rnd):
    """Fill and empty containers, close some tubes with caps, close some pour containers."""
    objects = copy.deepcopy(objects)
    for obj in objects:
        if ontology.is_a(obj.type, 'liquid_vessel') or ontology.has_disposition(obj.type, 'pour_container'):
            obj.holds_liquid = rnd.random() < 0.5
            obj.liquid_color = 'red' if obj.holds_liquid else ''
    caps = [o for o in objects if ontology.is_a(o.type, 'closure')]
    tubes = [o for o in objects if ontology.has_disposition(o.type, 'closable')]
    rnd.shuffle(caps)
    rnd.shuffle(tubes)
    for cap, tube in zip(caps, tubes):
        if rnd.random() < 0.5:
            tube.closed, tube.closed_by = True, cap.id
    for obj in objects:
        if ontology.has_disposition(obj.type, 'pour_container') and rnd.random() < 0.2:
            obj.closed = True
    apply_in_use(objects)
    return objects


# world_rules names the container a cap closes; the ontology's sentence says "a container".
_PLACE_IN_USE = re.compile(r'^(\S+) closes \S+ and cannot be moved on its own$')


def _same(code, onto):
    if code == onto:
        return True
    match = code and _PLACE_IN_USE.match(code)
    return bool(match) and onto == f'{match.group(1)} closes a container and cannot be moved on its own'


@pytest.mark.parametrize('table', [*config.SCENES, 'all types'])
def test_the_ontology_refuses_exactly_what_world_rules_refuses(table):
    base = _all_types_table() if table == 'all types' else _scene_objects(table)
    rnd = random.Random(7)
    seen = {}
    for _ in range(40):
        objects = _random_state(base, rnd)
        world = _World(objects)
        calls = []
        for a in objects:
            calls.append(('Shake', {'obj': a, 'times': rnd.choice([0, 1, 2, -1, True, 2.0, 3])}))
            for b in objects:
                calls += [('Place', {'obj': a, 'location': b}),
                          ('Pour', {'source': a, 'target': b}),
                          ('Close', {'obj': a, 'closing_obj': b})]
        for action, args in calls:
            outcome = world_rules.refusal(world, action, args)
            code = outcome.reason if outcome else None
            onto = ontology.refusal(action, **args)
            shown = {k: getattr(v, 'id', v) for k, v in args.items()}
            assert _same(code, onto), f'{action} {shown}: world_rules={code!r}, ontology={onto!r}'
            seen[(action, code is None)] = True
    # Every action was both allowed and refused at least once, so the check means something.
    if table == 'all types':
        assert all(seen.get((a, ok)) for a in ('Place', 'Pour', 'Shake', 'Close') for ok in (True, False))


# --- 4. The generated prompt part ------------------------------------------------------

def test_the_object_types_prompt_is_generated_from_the_ontology():
    """Run `python -m modules.ontology --write` after changing ontology/ontology.json."""
    written = ontology.OBJECT_TYPES_PROMPT.read_text(encoding='utf-8')
    assert written == ontology.perception_type_text() + '\n'
