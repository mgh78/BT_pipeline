"""The study set: the commands, 10 versions of every scene, and the correct result of each.

Goes into the BT_pipeline repository (it imports modules.world and modules.ontology).

- versions(scene, objects): the 10 versions of a scene, as (name, objects) pairs. objects
  are the WorldObjects the mock world makes from the scene, MockWorld.from_scene(...).objects.
- scene_of(scene, objects): the same version as a Scene, so that a prompt can show it to the
  model: scene_of(...).objects_block() is its object list.
- COMMANDS: the 36 commands of the study. PRACTICE: 6 commands for the small test, which are
  not part of the study. goal(objects) works out the correct result from the objects of
  the version the tree runs on, so one rule covers all 10 versions.
- is_correct(command, start, end, events): True when a run did exactly what was asked:
  every object ends where it should, every other object is untouched, no action was
  refused and nothing spilled.
"""

import copy
import dataclasses
from collections import Counter, namedtuple

from modules import ontology
from modules.scene import SceneObject
from modules.world import WorldObject, apply_in_use

FIXED = ('box', 'crate', 'bowl', 'mortar', 'palette', 'test tube holder',
         'foam test tube holder')

# --- Changing a scene -------------------------------------------------------------


def _new(id, type, color, x, y, liquid='', **more):
    return WorldObject(id=id, type=type, color=color, liquid_color=liquid,
                       holds_liquid=bool(liquid), graspable=type not in FIXED,
                       position={'x': x, 'y': y, 'z': 0.03}, **more)


def _add(*new):
    return lambda objects: objects + [copy.deepcopy(o) for o in new]


def _remove(*ids):
    return lambda objects: [o for o in objects if o.id not in ids]


def _move(**places):
    """Objects at other places on the table; they no longer stand in or on anything."""
    def change(objects):
        for o in objects:
            if o.id in places:
                x, y = places[o.id]
                o.position = {'x': x, 'y': y, 'z': o.position['z']}
                o.on = None
        return objects
    return change


def _swap(a, b):
    def change(objects):
        by_id = {o.id: o for o in objects}
        by_id[a].position, by_id[b].position = by_id[b].position, by_id[a].position
        return objects
    return change


def _colour(**colours):
    def change(objects):
        for o in objects:
            o.color = colours.get(o.id, o.color)
        return objects
    return change


def _liquid(**liquids):
    """Other liquids; '' makes the container empty."""
    def change(objects):
        for o in objects:
            if o.id in liquids:
                o.liquid_color = liquids[o.id]
                o.holds_liquid = bool(liquids[o.id])
        return objects
    return change


def _inside(target, *ids):
    """Objects that are already in or on the target."""
    def change(objects):
        place = next(o for o in objects if o.id == target).position
        for o in objects:
            if o.id in ids:
                o.on, o.position = target, dict(place)
        return objects
    return change


def _closed(**caps):
    """Test tubes that are already closed: tube id = cap id."""
    def change(objects):
        for o in objects:
            if o.id in caps:
                o.closed, o.closed_by = True, caps[o.id]
        apply_in_use(objects)
        return objects
    return change


def _all(*changes):
    def change(objects):
        for one in changes:
            objects = one(objects)
        return objects
    return change


CYL = 'transparent_measuring_cylinder_'
TUBE = 'transparent_test_tube_'
CAP = 'yellow_test_tube_cap_'


def _cylinder(n, liquid, x, y):
    return _new(f'{CYL}{n}', 'measuring cylinder', 'transparent', x, y, liquid)


def _tube(id, liquid, x, y):
    return _new(id, 'test tube', 'transparent', x, y, liquid)


# Scene -> versions 2 to 10 (version 1 is the original): (what changes, the change).
CHANGES = {
    'scene1': [
        ('the blue cube is gone', _remove('blue_cube')),
        ('one more blue and one more red cube', _add(
            _new('blue_cube_2', 'cube', 'blue', 0.30, -0.45),
            _new('red_cube_2', 'cube', 'red', 0.45, -0.30))),
        ('the cubes are at other places', _move(blue_cube=(0.72, 0.10), red_cube=(0.20, -0.40))),
        ('the two boxes are swapped', _swap('blue_box', 'red_box')),
        ('the two cubes have swapped colours', _colour(blue_cube='red', red_cube='blue')),
        ('a blue cuboid is added', _add(_new('blue_cuboid', 'cuboid', 'blue', 0.70, 0.20))),
        ('a green box is added on the left', _add(_new('green_box', 'box', 'green', 0.25, -0.45))),
        ('no red cube: both cubes are blue', _colour(red_cube='blue')),
        ('the blue cube is already in the blue box', _inside('blue_box', 'blue_cube')),
    ],
    'scene2_1': [
        ('the cylinder with the black liquid is gone', _remove(CYL + '1')),
        ('two more full cylinders (red, yellow)', _add(
            _cylinder(3, 'red', 0.425, -0.30), _cylinder(4, 'yellow', 0.30, 0.45))),
        ('the cylinders are at other places', _move(**{CYL + '1': (0.70, 0.40), CYL + '2': (0.25, -0.35)})),
        ('the bowl is at another place', _move(yellow_bowl=(0.25, -0.30))),
        ('other liquids: dark green on the left, red on the right',
         _liquid(**{CYL + '1': 'dark green', CYL + '2': 'red'})),
        ('an open test tube with red liquid is added', _add(_tube('extra_tube', 'red', 0.30, -0.40))),
        ('a grey mortar is added', _add(_new('grey_mortar', 'mortar', 'grey', 0.35, -0.35))),
        ('no black liquid: dark green on the left, the right cylinder is empty',
         _liquid(**{CYL + '1': 'dark green', CYL + '2': ''})),
        ('a third cylinder was already poured into the bowl', _all(
            _add(_cylinder(3, '', 0.43, 0.47)), _liquid(yellow_bowl='red'))),
    ],
    'scene2_2': [
        ('the cylinder with the green liquid is gone', _remove(CYL + '2')),
        ('two more full cylinders (yellow, blue)', _add(
            _cylinder(4, 'yellow', 0.425, -0.30), _cylinder(5, 'blue', 0.425, 0.48))),
        ('the cylinders are at other places', _move(**{
            CYL + '1': (0.70, 0.45), CYL + '2': (0.20, -0.10), CYL + '3': (0.30, -0.40)})),
        ('the bowl is at another place', _move(yellow_bowl=(0.25, -0.35))),
        ('other liquids: red, yellow, black from left to right',
         _liquid(**{CYL + '1': 'red', CYL + '2': 'yellow', CYL + '3': 'black'})),
        ('an open test tube with blue liquid is added', _add(_tube('extra_tube', 'blue', 0.30, -0.45))),
        ('a grey mortar is added', _add(_new('grey_mortar', 'mortar', 'grey', 0.35, -0.35))),
        ('no green liquid: this cylinder is empty and stands on the far right', _all(
            _liquid(**{CYL + '2': ''}), _move(**{CYL + '2': (0.425, 0.47)}))),
        ('a fourth cylinder was already poured into the bowl', _all(
            _add(_cylinder(4, '', 0.425, 0.47)), _liquid(yellow_bowl='blue'))),
    ],
    'scene3': [
        ('one blue and one green cube are gone', _remove('blue_cube_1', 'green_cube_2')),
        ('three more cubes (yellow, green, blue)', _add(
            _new('yellow_cube', 'cube', 'yellow', 0.50, -0.30),
            _new('green_cube_3', 'cube', 'green', 0.20, -0.30),
            _new('blue_cube_3', 'cube', 'blue', 0.75, -0.10))),
        ('the cubes are at other places', _move(
            blue_cube_1=(0.15, -0.45), blue_cube_2=(0.55, -0.40), green_cube_1=(0.76, -0.20),
            green_cube_2=(0.20, 0.25), red_cube_1=(0.66, 0.40), red_cube_2=(0.45, -0.25))),
        ('the red box is at another place', _move(red_box=(0.60, -0.35))),
        ('three cubes have other colours (yellow, brown, white)', _colour(
            blue_cube_1='yellow', green_cube_1='brown', red_cube_1='white')),
        ('a green cuboid is added', _add(_new('green_cuboid', 'cuboid', 'green', 0.80, -0.20))),
        ('a blue box is added on the left', _add(_new('blue_box', 'box', 'blue', 0.30, -0.40))),
        ('no red cubes', _remove('red_cube_1', 'red_cube_2')),
        ('one red cube is already in the red box', _inside('red_box', 'red_cube_1')),
    ],
    'scene4': [
        ('one red cuboid is gone', _remove('red_cuboid_2')),
        ('one more red and one blue cuboid', _add(
            _new('red_cuboid_5', 'cuboid', 'red', 0.20, -0.30),
            _new('blue_cuboid', 'cuboid', 'blue', 0.70, -0.30))),
        ('the cuboids are at other places', _move(
            brown_cuboid=(0.75, -0.10), red_cuboid_1=(0.60, -0.40), red_cuboid_2=(0.15, -0.20),
            red_cuboid_3=(0.30, -0.45), red_cuboid_4=(0.20, 0.10))),
        ('the crates are at other places, the cuboids lie on the table', _all(
            _move(dark_green_crate_1=(0.65, -0.10), dark_green_crate_2=(0.30, -0.35)),
            _move(brown_cuboid=(0.441, 0.234), red_cuboid_1=(0.370, 0.234), red_cuboid_2=(0.510, 0.234),
                  red_cuboid_3=(0.582, 0.234), red_cuboid_4=(0.656, 0.234)))),
        ('one red cuboid is now blue', _colour(red_cuboid_1='blue')),
        ('a red cube is added', _add(_new('red_cube', 'cube', 'red', 0.80, -0.20))),
        ('a grey crate is added on the far left', _add(_new('grey_crate', 'crate', 'grey', 0.50, -0.35))),
        ('no brown cuboid', _remove('brown_cuboid')),
        ('the brown cuboid is already in the rightmost crate', _inside('dark_green_crate_2', 'brown_cuboid')),
    ],
    'scene5': [
        ('the cylinder with the green liquid is gone', _remove(CYL + '2')),
        ('two more full cylinders (blue, yellow)', _add(
            _cylinder(4, 'blue', 0.604, -0.30), _cylinder(5, 'yellow', 0.604, 0.30))),
        ('the cylinders are at other places', _move(**{
            CYL + '1': (0.70, -0.05), CYL + '2': (0.40, 0.35), CYL + '3': (0.30, -0.35)})),
        ('only the cylinder with the red liquid is at another place', _move(**{CYL + '3': (0.25, -0.40)})),
        ('other liquids: red, black, yellow from left to right',
         _liquid(**{CYL + '1': 'red', CYL + '2': 'black', CYL + '3': 'yellow'})),
        ('an open test tube with blue liquid is added', _add(_tube('extra_tube', 'blue', 0.604, -0.30))),
        ('an empty cylinder is added on the right', _add(_cylinder(4, '', 0.604, 0.30))),
        ('no green liquid: this cylinder is empty and stands on the far right', _all(
            _liquid(**{CYL + '2': ''}), _move(**{CYL + '2': (0.604, 0.25)}))),
        ('a fourth cylinder was already poured into the middle one, which is now mixed', _all(
            _add(_cylinder(4, '', 0.604, 0.30)), _liquid(**{CYL + '2': 'mixed'}))),
    ],
    'scene6': [
        ('one marked and one unmarked package are gone', _remove('white_marked_package_2', 'white_package_1')),
        ('one more marked package, and one unmarked package on the right', _add(
            _new('white_marked_package_3', 'package', 'white', 0.30, -0.45, marked=True),
            _new('white_package_4', 'package', 'white', 0.75, 0.45))),
        ('the packages are at other places', _move(
            white_marked_package_1=(0.75, 0.30), white_marked_package_2=(0.20, -0.45),
            white_package_1=(0.80, 0.50), white_package_2=(0.70, -0.45), white_package_3=(0.30, -0.30))),
        ('the blue box and the palette are swapped', _swap('blue_box', 'brown_palette')),
        ('three packages are brown', _colour(
            white_marked_package_1='brown', white_package_1='brown', white_package_2='brown')),
        ('a white cube is added', _add(_new('white_cube', 'cube', 'white', 0.80, -0.35))),
        ('a red box is added', _add(_new('red_box', 'box', 'red', 0.80, 0.45))),
        ('no unmarked packages', _remove('white_package_1', 'white_package_2', 'white_package_3')),
        ('one unmarked package is already in the blue box', _inside('blue_box', 'white_package_1')),
    ],
    'scene7': [
        ('one cube and two cuboids are gone', _remove('blue_cube_1', 'red_cuboid_2', 'red_cuboid_5')),
        ('three more blocks (white cube, blue cuboid, white cuboid)', _add(
            _new('white_cube', 'cube', 'white', 0.15, -0.50),
            _new('blue_cuboid', 'cuboid', 'blue', 0.15, 0.10),
            _new('white_cuboid', 'cuboid', 'white', 0.75, 0.45))),
        ('the blocks are at other places', _move(
            blue_cube_1=(0.12, -0.50), blue_cube_2=(0.12, -0.10), green_cube_1=(0.12, 0.12),
            green_cube_2=(0.12, 0.50), yellow_cube=(0.75, -0.46), red_cuboid_1=(0.76, -0.30),
            red_cuboid_2=(0.76, 0.30), red_cuboid_3=(0.75, 0.46), red_cuboid_4=(0.47, -0.36),
            red_cuboid_5=(0.24, 0.02))),
        ('the red box and the crate are swapped', _swap('red_box', 'dark_green_crate')),
        ('five blocks have other colours', _colour(
            blue_cube_1='red', blue_cube_2='yellow', red_cuboid_1='green', red_cuboid_2='blue',
            yellow_cube='white')),
        ('a white package is added', _add(_new('white_package', 'package', 'white', 0.15, -0.50))),
        ('a blue box is added', _add(_new('blue_box', 'box', 'blue', 0.62, -0.43))),
        ('no green blocks', _remove('green_cube_1', 'green_cube_2')),
        ('one cube and one cuboid are already in the red box',
         _inside('red_box', 'blue_cube_1', 'red_cuboid_1')),
    ],
    'scene8': [
        ('one test tube and one cap are gone', _remove(TUBE + '3', CAP + '3')),
        ('one more test tube (blue liquid) and one more cap', _add(
            _new(TUBE + '4', 'test tube', 'transparent', 0.427, 0.325, 'blue', on='grey_test_tube_holder'),
            _new(CAP + '4', 'test tube cap', 'yellow', 0.655, 0.378))),
        ('the test tubes and the caps are at other places', _move(**{
            TUBE + '1': (0.25, -0.40), TUBE + '2': (0.70, -0.30), TUBE + '3': (0.20, 0.10),
            CAP + '1': (0.75, 0.10), CAP + '2': (0.30, -0.10), CAP + '3': (0.75, -0.45)})),
        ('the foam holder is at another place', _move(white_foam_test_tube_holder=(0.25, -0.35))),
        ('other liquids (blue, yellow), and all caps are red', _all(
            _liquid(**{TUBE + '1': 'blue', TUBE + '2': 'yellow'}),
            _colour(**{CAP + '1': 'red', CAP + '2': 'red', CAP + '3': 'red'}))),
        ('a measuring cylinder with black liquid is added', _add(_cylinder(1, 'black', 0.45, -0.35))),
        ('a white test tube holder is added', _add(
            _new('white_test_tube_holder', 'test tube holder', 'white', 0.30, -0.40))),
        ('no open test tube: all three are closed, no cap is unused', _closed(**{
            TUBE + '1': CAP + '1', TUBE + '2': CAP + '2', TUBE + '3': CAP + '3'})),
        ('the leftmost test tube is already closed', _closed(**{TUBE + '1': CAP + '1'})),
    ],
}


def versions(scene, objects):
    """The 10 versions of a scene: [(what changes, objects), ...], the original first."""
    result = [('nothing: the original scene', copy.deepcopy(objects))]
    for name, change in CHANGES[scene]:
        result.append((name, change(copy.deepcopy(objects))))
    return result


# --- Showing a version to the model -------------------------------------------------

@dataclasses.dataclass
class _ListedObject(SceneObject):
    """A SceneObject whose line also says "closed" and "in use". The robot perceives both,
    so a model that is shown the table must see them too."""

    facts: tuple = ()

    def as_line(self):
        head, position = super().as_line().rsplit(', position ', 1)
        return ', '.join([head, *self.facts]) + f', position {position}'


def scene_of(scene, objects):
    """A version as a Scene. scene: the original from load_scene(); objects: the version's
    WorldObjects. The ids are made anew by load_scene's rule: a cube that is yellow in this
    version must not be listed as blue_cube_1. The trees never use ids, so the ids of the
    mock world can stay as they are. For the original scene the list is load_scene's list."""
    fill = {o.id: o.fill_amount for o in scene.objects}
    named = [(('marked ' if o.marked else '') + o.type, o) for o in objects]
    named.sort(key=lambda pair: (pair[0], pair[1].color, round(pair[1].position['y'], 3),
                                 round(pair[1].position['x'], 3)))
    base = [f'{o.color} {name}'.replace(' ', '_') for name, o in named]
    seen, listed = Counter(), []
    for id, (name, o) in zip(base, named):
        seen[id] += 1
        usual = 0.67 if o.type == 'test tube' else 0.5
        listed.append(_ListedObject(
            id=f'{id}_{seen[id]}' if base.count(id) > 1 else id, name=name, color=o.color,
            role='graspable' if o.graspable else 'valid location', liquid_color=o.liquid_color,
            fill_amount=(fill.get(o.id) or usual) if o.holds_liquid else 0.0,
            position=dict(o.position),
            facts=('closed',) * o.closed + ('in use',) * o.in_use))
    return dataclasses.replace(scene, objects=listed)


# --- Working out the correct result -------------------------------------------------

def _is(o, type=None, color=None, liquid=None, **fields):
    """The same matching as the robot's: classes include their types, "green" includes
    "dark green"."""
    def colour(wanted, actual):
        return actual == wanted or actual.endswith(' ' + wanted)
    return ((type is None or ontology.is_a(o.type, type))
            and (color is None or colour(color, o.color))
            and (liquid is None or colour(liquid, o.liquid_color))
            and all(getattr(o, name) == value for name, value in fields.items()))


def every(objects, **what):
    return [o for o in objects if _is(o, **what)]


def the(objects, **what):
    found = every(objects, **what)
    assert len(found) == 1, f'"the" object is not unique: {what} -> {found}'
    return found[0]


def ordered(objects, end):
    key = {'leftmost': lambda o: o.position['y'], 'rightmost': lambda o: -o.position['y'],
           'backmost': lambda o: o.position['x'], 'frontmost': lambda o: -o.position['x']}[end]
    return sorted(objects, key=key)


def goal(pour=(), shake=(), close=(), pour_in_order=False, test=None):
    """What must have happened. pour: [(source, target)]; shake: [(object, times)]; close:
    the containers that get a cap; test(end, events): an extra rule. Everything that is
    not named must be untouched. _goal_places adds the objects that must be moved."""
    return {'place': {}, 'pour': [(a.id, b.id) for a, b in pour], 'pour_in_order': pour_in_order,
            'shake': {o.id: times for o, times in shake}, 'close': {o.id for o in close}, 'test': test}


def _pairs(objects, location):
    return [(o, location) for o in objects]


def _goal_places(pairs, **more):
    result = goal(**more)
    result['place'] = {o.id: location.id for o, location in pairs}
    return result


def _before(first, second):
    """A test: every event of first(event) comes before every event of second(event)."""
    def test(end, events):
        a = [i for i, e in enumerate(events) if first(e)]
        b = [i for i, e in enumerate(events) if second(e)]
        return not a or not b or max(a) < min(b)
    return test


_pour_before_shake = _before(lambda e: e['action'] == 'Pour', lambda e: e['action'] == 'Shake')


def is_correct(command, start, end, events):
    """True when the run did exactly what the command asks. start: the objects before the
    run; end: the objects after it; events: every action, as World.take_events() returns
    them."""
    want = command.goal(copy.deepcopy(start))
    if any(not e['action_happened'] or e['fault'] for e in events):
        return False
    before, after = {o.id: o for o in start}, {o.id: o for o in end}
    pours = [(e['arguments']['source'], e['arguments']['target']) for e in events if e['action'] == 'Pour']
    if want['pour_in_order']:
        if pours != want['pour']:
            return False
    elif Counter(pours) != Counter(want['pour']):
        return False
    shakes = Counter()
    for e in events:
        if e['action'] == 'Shake':
            shakes[e['arguments']['obj']] += int(e['arguments']['times'])
    if dict(shakes) != want['shake']:
        return False
    closed = {i for i in after if after[i].closed and not before[i].closed}
    if closed != want['close']:
        return False
    if want['place'] is not None:
        for i, o in after.items():
            # a cap that now closes a tube is no longer in or on a location
            if o.on != want['place'].get(i, before[i].on) and not o.in_use:
                return False
    return want['test'] is None or want['test'](after, events)


# --- The commands -------------------------------------------------------------------

Command = namedtuple('Command', 'number scene level text result goal')
COMMANDS = []
PRACTICE = []


def command(number, scene, level, text, result):
    def register(rule):
        group = PRACTICE if str(number).startswith('P') else COMMANDS
        group.append(Command(number, scene, level, text, result, rule))
        return rule
    return register


def _in(o, area): return ontology.is_in(ontology.area_of(o.position), area)
def _box(o, color): return the(o, type='box', color=color)
def _crate(o, end): return ordered(every(o, type='crate'), end)[0]
def _cyl(o, **what): return every(o, type='measuring cylinder', **what)


# Scene 1

@command(1, 'scene1', 'easy', 'Put all cubes into the blue box.',
         'Every cube is in the blue box.')
def _(o): return _goal_places(_pairs(every(o, type='cube'), _box(o, 'blue')))


@command(2, 'scene1', 'hard', 'Put every cube into the box that has the same colour as the cube.',
         'Every cube is in the box of its own colour.')
def _(o): return _goal_places([(c, _box(o, c.color)) for c in every(o, type='cube')])


@command(3, 'scene1', 'medium', 'Put the rightmost cube into the leftmost box.',
         'Only the cube furthest to the right has moved. It is in the box furthest to the left.')
def _(o): return _goal_places([(ordered(every(o, type='cube'), 'rightmost')[0],
                                ordered(every(o, type='box'), 'leftmost')[0])])


@command(4, 'scene1', 'medium',
         'If there is exactly one cube, put it into the red box. Otherwise, put all cubes into the blue box.',
         'One cube: it is in the red box. Any other number: all cubes are in the blue box.')
def _(o):
    cubes = every(o, type='cube')
    return _goal_places(_pairs(cubes, _box(o, 'red' if len(cubes) == 1 else 'blue')))


# Scene 2_1

@command(5, 'scene2_1', 'medium',
         'Pour the rightmost measuring cylinder that still holds liquid into the bowl.',
         'Of the cylinders with liquid, the one furthest to the right is empty now. The others are untouched.')
def _(o): return goal(pour=[(ordered(_cyl(o, holds_liquid=True), 'rightmost')[0], the(o, type='bowl'))])


@command(6, 'scene2_1', 'easy', 'Pour the green liquid into the bowl.',
         'Only the container with the green liquid was poured into the bowl.')
def _(o): return goal(pour=[(the(o, liquid='green'), the(o, type='bowl'))])


@command(7, 'scene2_1', 'hard',
         'Empty every measuring cylinder into the bowl, and then shake each of them two times.',
         'All cylinders are empty, and each was shaken 2 times, always after it was emptied. '
         'A cylinder that was empty from the start is only shaken.')
def _(o):
    def after_own_pour(end, events):
        poured, full = set(), {c.id for c in _cyl(o, holds_liquid=True)}
        for e in events:
            if e['action'] == 'Pour':
                poured.add(e['arguments']['source'])
            if e['action'] == 'Shake' and e['arguments']['obj'] in full - poured:
                return False
        return True
    return goal(pour=[(c, the(o, type='bowl')) for c in _cyl(o, holds_liquid=True)],
                shake=[(c, 2) for c in _cyl(o)], test=after_own_pour)


@command(8, 'scene2_1', 'medium',
         'Pour the leftmost measuring cylinder into the bowl, and then shake that cylinder three times.',
         'The leftmost cylinder is empty and was shaken 3 times after that. Nothing else happened.')
def _(o):
    c = ordered(_cyl(o), 'leftmost')[0]
    return goal(pour=[(c, the(o, type='bowl'))], shake=[(c, 3)], test=_pour_before_shake)


# Scene 2_2

@command(9, 'scene2_2', 'medium',
         'Pour every measuring cylinder into the bowl, except the one with the red liquid.',
         'The cylinder with the red liquid is untouched. All other cylinders are empty.')
def _(o): return goal(pour=[(c, the(o, type='bowl')) for c in _cyl(o, holds_liquid=True)
                            if not _is(c, liquid='red')])


@command(10, 'scene2_2', 'easy',
         'Pour the two leftmost measuring cylinders into the bowl and leave the others alone.',
         'The two cylinders furthest to the left are empty. The others are untouched.')
def _(o): return goal(pour=[(c, the(o, type='bowl')) for c in ordered(_cyl(o), 'leftmost')[:2]])


@command(11, 'scene2_2', 'hard',
         'Pour the red liquid into the cylinder with the black liquid. Then pour that cylinder into the bowl.',
         'First red into black, then this mixture into the bowl. Both cylinders are empty.')
def _(o):
    red, black = the(o, type='measuring cylinder', liquid='red'), the(o, type='measuring cylinder', liquid='black')
    return goal(pour=[(red, black), (black, the(o, type='bowl'))], pour_in_order=True)


@command(12, 'scene2_2', 'hard',
         'If more than two measuring cylinders hold liquid, pour only the red liquid into the bowl. '
         'Otherwise, empty all measuring cylinders into the bowl.',
         'Three or more full cylinders: only the red one was poured. Two or fewer: all are empty.')
def _(o):
    full = _cyl(o, holds_liquid=True)
    return goal(pour=[(c, the(o, type='bowl')) for c in full if len(full) <= 2 or _is(c, liquid='red')])


# Scene 3

@command(13, 'scene3', 'medium', 'Put all cubes that are not red into the red box.',
         'Every cube with another colour than red is in the red box. The red cubes are untouched.')
def _(o): return _goal_places(_pairs([c for c in every(o, type='cube') if c.color != 'red'], _box(o, 'red')))


@command(14, 'scene3', 'medium', 'Put one blue cube and one green cube into the red box.',
         'Exactly one blue and one green cube have moved into the red box. It does not matter which ones.')
def _(o):
    box, start = _box(o, 'red').id, {x.id: x for x in o}

    def one_each(end, events):
        moved = [start[i] for i in end if end[i].on != start[i].on]
        return (all(end[m.id].on == box and m.type == 'cube' for m in moved)
                and sorted(m.color for m in moved) == ['blue', 'green'])
    result = goal(test=one_each)
    result['place'] = None
    return result


@command(15, 'scene3', 'medium', 'Put the three frontmost cubes into the red box, the frontmost one first.',
         'The three cubes closest to the front are in the red box, placed in this order.')
def _(o):
    three = ordered(every(o, type='cube'), 'frontmost')[:3]
    return _goal_places(_pairs(three, _box(o, 'red')), test=lambda end, events: [
        e['arguments']['obj'] for e in events if e['action'] == 'Place'] == [c.id for c in three])


@command(16, 'scene3', 'hard',
         'If there are at least two green cubes, put all green cubes into the red box. '
         'Otherwise, put all blue cubes into the red box.',
         'Two or more green cubes: all green cubes are in the red box. Fewer: all blue cubes are.')
def _(o):
    green = every(o, type='cube', color='green')
    return _goal_places(_pairs(green if len(green) >= 2 else every(o, type='cube', color='blue'), _box(o, 'red')))


# Scene 4

@command(17, 'scene4', 'medium',
         'Put the red cuboids into the rightmost crate and all other cuboids into the leftmost crate.',
         'All red cuboids are in the crate furthest to the right, all others in the one furthest to the left.')
def _(o): return _goal_places([(c, _crate(o, 'rightmost' if c.color == 'red' else 'leftmost'))
                               for c in every(o, type='cuboid')])


@command(18, 'scene4', 'medium',
         'Put the backmost cuboid into the rightmost crate and the frontmost cuboid into the leftmost crate.',
         'Two cuboids were placed: the one closest to the robot and the one closest to the camera.')
def _(o):
    cuboids = every(o, type='cuboid')
    return _goal_places([(ordered(cuboids, 'backmost')[0], _crate(o, 'rightmost')),
                         (ordered(cuboids, 'frontmost')[0], _crate(o, 'leftmost'))])


@command(19, 'scene4', 'easy', 'Put three of the red cuboids into the rightmost crate.',
         'Exactly three red cuboids have moved into the crate furthest to the right. It does not matter which ones.')
def _(o):
    crate, start = _crate(o, 'rightmost').id, {x.id: x for x in o}

    def three(end, events):
        moved = [start[i] for i in end if end[i].on != start[i].on]
        return len(moved) == 3 and all(end[m.id].on == crate and m.type == 'cuboid' and m.color == 'red'
                                       for m in moved)
    result = goal(test=three)
    result['place'] = None
    return result


@command(20, 'scene4', 'hard',
         'If there is a brown cuboid, put it into the rightmost crate. '
         'If there is none, put all red cuboids into the rightmost crate.',
         'With a brown cuboid: only this one is placed. Without: all red cuboids are placed.')
def _(o):
    brown = every(o, type='cuboid', color='brown')
    return _goal_places(_pairs(brown or every(o, type='cuboid', color='red'), _crate(o, 'rightmost')))


# Scene 5

@command(21, 'scene5', 'easy', 'Pour the black liquid into the measuring cylinder with the red liquid.',
         'The black cylinder is empty, and the one with the red liquid is mixed.')
def _(o): return goal(pour=[(the(o, type='measuring cylinder', liquid='black'),
                             the(o, type='measuring cylinder', liquid='red'))])


@command(22, 'scene5', 'medium', 'Pour the second measuring cylinder from the left into the leftmost one.',
         'Only these two cylinders are used. The second one is empty.')
def _(o):
    first, second = ordered(_cyl(o), 'leftmost')[:2]
    return goal(pour=[(second, first)])


@command(23, 'scene5', 'medium',
         'If one of the measuring cylinders is empty, pour the red liquid into it. If none is empty, do nothing.',
         'With an empty cylinder: it holds the red liquid now. Without: nothing has changed.')
def _(o):
    empty = _cyl(o, holds_liquid=False)
    return goal(pour=[(the(o, type='measuring cylinder', liquid='red'), empty[0])] if empty else [])


@command(24, 'scene5', 'hard',
         'Pour the red liquid into the measuring cylinder with the black liquid. '
         'Then shake the cylinder that held the red liquid four times.',
         'The red cylinder is empty and was shaken 4 times after that. The other one was not shaken.')
def _(o):
    red = the(o, type='measuring cylinder', liquid='red')
    return goal(pour=[(red, the(o, type='measuring cylinder', liquid='black'))], shake=[(red, 4)],
                test=_pour_before_shake)


# Scene 6

@command(25, 'scene6', 'medium', 'Put all packages that are on the left side of the table into the blue box.',
         'Every package in the left third of the table is in the blue box. The others are untouched.')
def _(o): return _goal_places(_pairs([p for p in every(o, type='package') if _in(p, 'left')],
                                     _box(o, 'blue')))


@command(26, 'scene6', 'easy', 'Put the frontmost marked package onto the palette.',
         'Only one package has moved: of the marked ones, the one closest to the front.')
def _(o): return _goal_places([(ordered(every(o, type='package', marked=True), 'frontmost')[0],
                                the(o, type='palette'))])


@command(27, 'scene6', 'hard',
         'If exactly two packages are marked, put both of them onto the palette. '
         'Otherwise, put all packages into the blue box.',
         'Exactly two marked packages: both are on the palette. Any other number: all packages are in the blue box.')
def _(o):
    marked = every(o, type='package', marked=True)
    if len(marked) == 2:
        return _goal_places(_pairs(marked, the(o, type='palette')))
    return _goal_places(_pairs(every(o, type='package'), _box(o, 'blue')))


@command(28, 'scene6', 'medium', 'Put all packages onto the palette, first the marked ones and then the others.',
         'All packages are on the palette. Every marked one was placed before every unmarked one.')
def _(o):
    marked = {p.id for p in every(o, type='package', marked=True)}
    return _goal_places(_pairs(every(o, type='package'), the(o, type='palette')),
                        test=_before(lambda e: e['arguments']['obj'] in marked,
                                     lambda e: e['arguments']['obj'] not in marked))


# Scene 7

@command(29, 'scene7', 'easy', 'Put the cubes into the red box and the cuboids into the crate.',
         'All cubes are in the red box, all cuboids are in the crate.')
def _(o): return _goal_places(_pairs(every(o, type='cube'), _box(o, 'red'))
                              + _pairs(every(o, type='cuboid'), the(o, type='crate')))


@command(30, 'scene7', 'medium', 'Put every block that is not red into the crate.',
         'Every cube and cuboid with another colour than red is in the crate. The red ones are untouched.')
def _(o): return _goal_places(_pairs([b for b in every(o, type='block') if b.color != 'red'],
                                     the(o, type='crate')))


@command(31, 'scene7', 'hard', 'Put the leftmost cube into the red box and the rightmost cube into the crate.',
         'Two different cubes were placed: the ones that were furthest to the left and to the right '
         'before the robot started.')
def _(o):
    cubes = every(o, type='cube')
    return _goal_places([(ordered(cubes, 'leftmost')[0], _box(o, 'red')),
                         (ordered(cubes, 'rightmost')[0], the(o, type='crate'))])


@command(32, 'scene7', 'hard',
         'Put the cuboids in the front third of the table into the red box and all other cuboids into the crate.',
         'Cuboids that were in the front third are in the red box, all other cuboids are in the crate.')
def _(o): return _goal_places([(c, _box(o, 'red') if _in(c, 'front') else the(o, type='crate'))
                               for c in every(o, type='cuboid')])


# Scene 8

@command(33, 'scene8', 'medium', 'Close all test tubes that are still open.',
         'Every test tube is closed, each with its own cap.')
def _(o): return goal(close=every(o, type='test tube', closed=False))


@command(34, 'scene8', 'hard',
         'Shake the leftmost test tube three times without spilling anything, and then put it onto the foam holder.',
         'The leftmost tube is closed, was shaken 3 times while closed, and stands on the foam holder. Nothing spilled.')
def _(o):
    tube = ordered(every(o, type='test tube'), 'leftmost')[0]
    return _goal_places([(tube, the(o, type='foam test tube holder'))], shake=[(tube, 3)],
                        close=[] if tube.closed else [tube],
                        test=_before(lambda e: e['action'] == 'Shake', lambda e: e['action'] == 'Place'))


@command(35, 'scene8', 'medium', 'Put all unused caps onto the foam holder.',
         'Every cap that does not close a test tube is on the foam holder. Caps on tubes are untouched.')
def _(o): return _goal_places(_pairs(every(o, type='test tube cap', in_use=False),
                                     the(o, type='foam test tube holder')))


@command(36, 'scene8', 'hard',
         'If there are at least three unused caps, close all open test tubes. Otherwise, do nothing.',
         'Three or more unused caps: every test tube is closed. Fewer: nothing has changed.')
def _(o):
    enough = len(every(o, type='test tube cap', in_use=False)) >= 3
    return goal(close=every(o, type='test tube', closed=False) if enough else [])


# --- Practice commands, for the small test only -------------------------------------
# From TEST_COMMANDS.md (its numbers 17, 25, 22, 1, 29 and 28).

@command('P1', 'scene1', 'easy', 'Put the cube on the left into the red box.',
         'Only the cube furthest to the left has moved. It is in the red box.')
def _(o): return _goal_places([(ordered(every(o, type='cube'), 'leftmost')[0], _box(o, 'red'))])


@command('P2', 'scene3', 'hard',
         'If at least three cubes are in the front of the table, put them into the red box.',
         'Three or more cubes in the front third: these cubes are in the red box. Fewer: nothing has changed.')
def _(o):
    front = [c for c in every(o, type='cube') if _in(c, 'front')]
    return _goal_places(_pairs(front if len(front) >= 3 else [], _box(o, 'red')))


@command('P3', 'scene5', 'easy', 'Pour the left cylinder into the right cylinder.',
         'Only the leftmost cylinder was poured, into the rightmost one.')
def _(o):
    cylinders = ordered(_cyl(o), 'leftmost')
    return goal(pour=[(cylinders[0], cylinders[-1])])


@command('P4', 'scene7', 'medium', 'Put all blocks onto the crate.',
         'Every cube and every cuboid is on the crate.')
def _(o): return _goal_places(_pairs(every(o, type='block'), the(o, type='crate')))


@command('P5', 'scene8', 'medium', 'Close every test tube, then put them onto the foam holder.',
         'Every test tube is closed with its own cap and stands on the foam holder.')
def _(o):
    tubes = every(o, type='test tube')
    return _goal_places(_pairs(tubes, the(o, type='foam test tube holder')),
                        close=[t for t in tubes if not t.closed])


@command('P6', 'scene8', 'hard', 'Shake every test tube two times.',
         'Every test tube was shaken 2 times while it was closed. Nothing spilled.')
def _(o):
    tubes = every(o, type='test tube')
    return goal(shake=[(t, 2) for t in tubes], close=[t for t in tubes if not t.closed])
