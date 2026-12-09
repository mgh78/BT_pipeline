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
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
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


def test_which_properties_apply_to_which_types():
    assert ontology.applies('closed', 'test tube')
    assert not ontology.applies('closed', 'package')
    assert ontology.applies('holds_liquid', 'bowl')
    assert not ontology.applies('holds_liquid', 'box')
    assert ontology.types_where('marked') == ['package']
    assert ontology.types_where('color') == ontology.concrete_types()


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
    ('a property without applies_to',
     lambda d: d['properties']['marked'].pop('applies_to'),
     'has no applies_to'),
    ('an applies_to that is no node and no disposition',
     lambda d: d['properties']['marked'].update(applies_to=['spoon']),
     'neither a taxonomy node nor a disposition'),
    ('a name that is both a node and a disposition',
     lambda d: d['dispositions'].update(package={'description': 'x'}),
     'both a taxonomy node and a disposition'),
    ('a property that does not apply to everything and has no default',
     lambda d: d['properties']['closed'].pop('default'),
     'does not apply to every type and has no default'),
    ('a placeholder with an unknown name',
     lambda d: d['actions']['Shake'].update(prompt='shakes a [[any: spoon]].'),
     "'spoon' is neither a taxonomy node nor a disposition"),
    ('a placeholder that matches no type',
     lambda d: d['actions']['Shake'].update(prompt='shakes a [[any: block and pour_container]].'),
     'matches no type'),
    ('a property with an unknown disposition',
     lambda d: d['properties']['closable'].update(disposition='flies'),
     "unknown disposition 'flies'"),
    ('an action without prompt',
     lambda d: d['actions']['Shake'].pop('prompt'),
     'Shake: no prompt sentence'),
])
def test_a_broken_ontology_is_refused(tmp_path, name, change, message):
    with pytest.raises(ontology.OntologyError, match=message):
        ontology.load(_broken(tmp_path, change))


def _rename_cap(name):
    def change(d):
        closure = next(n for n in d['taxonomy']['children'] if n['_name'] == 'closure')
        closure['children'][0]['_name'] = name
    return change


def _add_to_close_prompt(text):
    return lambda d: d['actions']['Close'].update(prompt=d['actions']['Close']['prompt'] + text)


NAME_WORDS = ('a name may not hold the words "and" or "or" or start with "not", because '
              'placeholders use them')


@pytest.mark.parametrize('change, message', [
    (_rename_cap('cap and lid'), NAME_WORDS),
    (_rename_cap('not a cap'), NAME_WORDS),
    (_rename_cap('salt or pepper'), NAME_WORDS),
    (lambda d: d['dispositions'].update(bowl={'description': 'x'}),
     "'bowl' is both a taxonomy node and a disposition"),
    (_add_to_close_prompt(' [[all: nothing_here]]'),
     "Close.prompt: [[all: nothing_here]]: 'nothing_here' is neither a taxonomy node nor a "
     "disposition"),
    (_add_to_close_prompt(' [[any: closable and receptacle]]'),
     'Close.prompt: [[any: closable and receptacle]] matches no type'),
], ids=['and', 'not', 'or', 'node and disposition', 'unknown name', 'no type'])
def test_names_and_placeholders_the_loader_refuses(tmp_path, change, message):
    with pytest.raises(ontology.OntologyError, match=re.escape(message)):
        ontology.load(_broken(tmp_path, change))


# --- 2. The scenes ---------------------------------------------------------------------

def _scene_objects(scene_number):
    return [world_rules.from_scene_object(o) for o in load_scene(scene_number).objects]


@pytest.mark.parametrize('scene_number', config.SCENES)
def test_every_scene_object_is_in_the_ontology(scene_number):
    for obj in _scene_objects(scene_number):
        assert obj.type in ontology.concrete_types(), obj.id
        assert ontology.is_graspable(obj.type) == obj.graspable, obj.id


def _off_defaults(objects):
    """Each property that does not apply to an object's type but is not its default."""
    get = lambda o, k: o[k] if isinstance(o, dict) else getattr(o, k)  # noqa: E731
    return [(get(o, 'id'), prop, get(o, prop))
            for o in objects for prop, spec in ontology.load()['properties'].items()
            if not ontology.applies(prop, get(o, 'type')) and get(o, prop) != spec['default']]


@pytest.mark.parametrize('scene_number', config.SCENES)
def test_a_property_that_does_not_apply_has_its_default_in_every_scene(scene_number):
    assert _off_defaults(MockWorld.from_scene(load_scene(scene_number)).objects) == []


WORLD_TREES = sorted((Path(__file__).parent / 'world_trees').glob('*.xml'))


@pytest.mark.parametrize('path', WORLD_TREES, ids=lambda p: p.stem)
def test_a_property_that_does_not_apply_has_its_default_after_the_world_trees(path):
    result = execute(path.read_text(), MockWorld.from_scene(load_scene(path.stem)))
    assert result['status'] == 'SUCCESS'
    assert _off_defaults(result['final_table']['objects']) == []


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

@pytest.mark.parametrize('path', list(ontology.GENERATED), ids=lambda p: p.name)
def test_the_generated_prompt_parts_are_up_to_date(path):
    written = path.read_text(encoding='utf-8')
    assert written == ontology.generated_text(path), \
        f'{path.name} is out of date: run python -m modules.ontology --write'


@pytest.mark.parametrize('text, expected', [
    ('[[any: graspable and pour_container]]', 'measuring cylinder, bottle or cup'),
    ('[[any: liquid_vessel and not pour_container]]', 'test tube'),
    ('[[all: pour_container and not graspable]]', 'bowl and mortar'),
    ('[[any: not graspable]]',
     'box, crate, bowl, mortar, palette, test tube holder or foam test tube holder'),
])
def test_expand_fills_a_placeholder_with_the_matching_types(text, expected):
    assert ontology.expand(text) == expected


def test_generic_actions_names_every_type_that_can_pour():
    text = ' '.join(ontology.GENERIC_ACTIONS_PROMPT.read_text(encoding='utf-8').split())
    for t in ontology.types_with('pour_container'):
        assert t in text, t


def test_physical_facts_has_one_bullet_per_fact():
    facts = [rule['fact'] for spec in ontology.load()['actions'].values()
             for rule in (*spec['preconditions'], *spec.get('effects', [])) if 'fact' in rule]
    lines = ontology.PHYSICAL_FACTS_PROMPT.read_text(encoding='utf-8').splitlines()
    assert len([line for line in lines if line.startswith('- ')]) == len(facts) > 0


USE = ("{names} come from the object's type. Ask for it in the find node with one of "
       "these properties.")


@pytest.mark.parametrize('change, message', [
    (lambda d: d['dispositions'].pop('_use'), 'dispositions._use must say {names}'),
    (lambda d: d['dispositions'].update(_use='Ask for it in the find node.'),
     'dispositions._use must say {names}'),
    (lambda d: d['dispositions'].update(_use=USE + ' For example type="vessel".'),
     "dispositions._use: unknown type 'vessel'"),
    (lambda d: d['dispositions'].update(_use=USE + ' For example holds_liquid="True".'),
     "dispositions._use: 'holds_liquid' is not a disposition property"),
    (lambda d: d['dispositions'].update(_use=USE + ' For example every [[any: nothing_here]].'),
     "dispositions._use: [[any: nothing_here]]: 'nothing_here' is neither a taxonomy node "
     "nor a disposition"),
], ids=['missing', 'no names', 'unknown type', 'not a disposition', 'placeholder'])
def test_a_broken_disposition_sentence_is_refused(tmp_path, change, message):
    with pytest.raises(ontology.OntologyError, match=re.escape(message)):
        ontology.load(_broken(tmp_path, change))


def test_the_example_of_the_disposition_sentence_works_on_scene2_2():
    use = ontology.load()['dispositions_use']
    assert 'type="receptacle" pour_container="True"' in use
    found = MockWorld.from_scene(load_scene('scene2_2')).perceive(
        {'type': 'receptacle', 'pour_container': True})
    assert [o.id for o in found] == ['yellow_bowl']


def test_physical_facts_has_three_facts():
    # "Nothing can be poured into a closed container" left: its rule never fails with the
    # current types, so it carries a note instead of a fact.
    lines = ontology.PHYSICAL_FACTS_PROMPT.read_text(encoding='utf-8').splitlines()
    assert len([line for line in lines if line.startswith('- ')]) == 3


def test_the_prompt_part_says_which_objects_a_property_applies_to():
    text = ontology.perception_type_text()
    assert '- Some properties only apply to some objects.' in text
    assert '    marked: only package (default False)' in text
    assert '    closed: only test tube (default False)' in text
    assert '    in_use: only test tube cap (default False)' in text
    assert 'liquid_color, holds_liquid: only test tube, measuring cylinder, bottle, cup, bowl\n' \
           '        and mortar (default "", False)' in text


# --- 5. The location layer -------------------------------------------------------------

def test_areas_are_the_nine_cells_and_four_groups_without_the_root():
    assert len(ontology.areas()) == 13
    assert 'table' not in ontology.areas()


@pytest.mark.parametrize('position, area', [
    ({'x': 0.669, 'y': -0.366}, 'front left'),
    ({'x': 0.283, 'y': -0.20}, 'center'),           # on both lines: the middle thirds
    ({'x': 0.284, 'y': 0.201}, 'middle right'),
    ({}, None),
    (None, None),
])
def test_area_of_a_position(position, area):
    assert ontology.area_of(position) == area


def test_is_in():
    assert all(ontology.is_in('front left', a) for a in ('front', 'left', 'table'))
    assert not ontology.is_in('middle left', 'front')
    around_center = [a for a in (*ontology.areas(), 'table')
                     if a != 'center' and ontology.is_in('center', a)]
    assert around_center == ['table']
    assert not ontology.is_in('spoon', 'table')
    assert not ontology.is_in('front left', 'spoon')


# Each scene object's area (update/SCENES.md): the objects named, and the area of all others.
SCENE_AREAS = {
    'scene1': ({'blue_box': 'middle right', 'red_box': 'back right',
                'blue_cube': 'front center', 'red_cube': 'front center'}, None),
    'scene2_1': ({'yellow_bowl': 'front center'}, 'middle right'),
    'scene2_2': ({'yellow_bowl': 'front center'}, 'middle right'),
    'scene3': ({'red_box': 'center', 'blue_cube_2': 'front right',
                'red_cube_2': 'front right'}, 'middle right'),
    'scene4': ({'red_cuboid_3': 'front right', 'red_cuboid_4': 'front right'},
               'middle right'),
    'scene5': ({}, 'front center'),
    'scene6': ({'blue_box': 'back right', 'white_marked_package_1': 'front left',
                'white_package_3': 'front left', 'brown_palette': 'middle right'},
               'middle left'),
    'scene7': ({'red_box': 'back left', 'dark_green_crate': 'middle right',
                'blue_cube_1': 'center', 'blue_cube_2': 'center', 'red_cuboid_1': 'center',
                'red_cuboid_4': 'center', 'brown_palette': 'center'}, 'front center'),
    'scene8': ({'white_foam_test_tube_holder': 'front center',
                'yellow_test_tube_cap_3': 'front right'}, 'middle right'),
}


def test_scene_areas_cover_every_scene():
    assert sorted(SCENE_AREAS) == sorted(config.SCENES)


@pytest.mark.parametrize('scene_number', config.SCENES)
def test_the_area_of_every_scene_object(scene_number):
    named, others = SCENE_AREAS[scene_number]
    objects = MockWorld.from_scene(load_scene(scene_number)).objects
    assert set(named) <= {o.id for o in objects}
    for obj in objects:
        assert obj.area == named.get(obj.id, others), obj.id


def _areas(d):
    return d['locations']['areas']


@pytest.mark.parametrize('change, message', [
    (lambda d: _areas(d).pop('center'), 'every row and column must make exactly one cell'),
    (lambda d: _areas(d)['front left'].update(is_in=['front']),
     "area 'left' must hold exactly the cells with column 'left'"),
    (lambda d: _areas(d)['front'].update(is_in=['table', 'kitchen']),
     "area 'front': is_in unknown area 'kitchen'"),
    (lambda d: _areas(d).update(box={'row': 'back', 'is_in': ['table']}),
     "area 'box' is also a taxonomy node or a disposition"),
    (lambda d: d['locations']['rows'].update(lines=[0.567, 0.283]),
     'locations.rows: needs three names and two lines in increasing order'),
], ids=['missing cell', 'group without its cell', 'unknown is_in', 'named like a type',
        'lines not increasing'])
def test_a_broken_locations_section_is_refused(tmp_path, change, message):
    with pytest.raises(ontology.OntologyError, match=re.escape(message)):
        ontology.load(_broken(tmp_path, change))
