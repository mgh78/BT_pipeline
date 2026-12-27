"""The hard set: 36 commands on which a tree writer can really fail, on 9 larger tables.

The 36 commands of study_set.py were solved almost always (97 to 99 % right in round 1), so
they cannot show a difference between the ways. These commands are built on what the tree
language does not have, and on what the creator prompt makes easy to get wrong. Six kinds of
difficulty, six commands each (the field level):

- remember: the words describe the table before the robot started, but its own first steps
  change the table. The prompt says "find each object right before the first step that uses
  it", which is too late here.
- all but: everything except one object. The language has no "except".
- in turn: one for each, in turn, two by two. The language has no counter and no "next one".
- numbers: the right number depends on the table (half, as many as, the most). HasCount compares
  a list only with a fixed number.
- relation: the right objects depend on another object (left of it, next to it, between, the
  same colour). The language has no such question.
- long: many steps with exceptions, or a chain whose length depends on the table.

Every command can be done by ONE tree on all 10 versions of its table: hard_trees.py has
such a tree for each. So a wrong result is a mistake of the tree writer, not of the task.

- COMMANDS: the 36 commands, H1 to H36.
- tables(command): the 10 versions of its table: [(what changes, objects, scene), ...].
  objects are the WorldObjects for MockWorld(objects); scene is what the model is shown.
- is_correct(command, start, end, events): did the run do exactly what was asked?

The 10 versions follow the same 10 kinds of change as study_set.py. The tables are not
lab scenes: there is no photo and no Unity scene of them.
"""

import copy
from collections import Counter

from evaluation.study_set import (Command, _add, _all, _before, _colour, _goal_places, _in,
                                  _inside, _is, _liquid, _move, _new, _pairs, _remove, _swap,
                                  every, goal, ordered, scene_of, the)
from modules.scene import Scene
from modules.world import apply_in_use

MC = 'measuring cylinder'

# --- Making objects ---------------------------------------------------------------


def _cube(id, x, y): return _new(id, 'cube', id.split('_')[0], x, y)
def _cuboid(id, x, y): return _new(id, 'cuboid', id.split('_')[0], x, y)
def _package(id, x, y, marked=False): return _new(id, 'package', id.split('_')[0], x, y, marked=marked)
def _location(id, type, color, x, y, liquid=''): return _new(id, type, color, x, y, liquid)
def _cyl(id, liquid, x, y): return _new(id, MC, 'transparent', x, y, liquid)
def _tube(id, liquid, x, y, on=None): return _new(id, 'test tube', 'transparent', x, y, liquid, on=on)
def _cap(id, x, y): return _new(id, 'test tube cap', 'yellow', x, y)


def _capped(**caps):
    """Test tubes that are already closed: tube id = cap id. The cap sits on the tube."""
    def change(objects):
        by_id = {o.id: o for o in objects}
        for tube, cap in caps.items():
            by_id[tube].closed, by_id[tube].closed_by = True, cap
            by_id[cap].position = dict(by_id[tube].position)
        apply_in_use(objects)
        return objects
    return change


# --- The 9 tables: (the objects, versions 2 to 10 as (what changes, the change)) -------

GREY, FOAM = 'grey_test_tube_holder', 'white_foam_test_tube_holder'

TABLES = {
    # Two crates, one on each side, and cubes everywhere.
    'crates': ([
        _location('dark_green_crate', 'crate', 'dark green', 0.42, -0.43),
        _location('grey_crate', 'crate', 'grey', 0.42, 0.43),
        _cube('red_cube_1', 0.20, -0.32), _cube('blue_cube_1', 0.68, -0.25),
        _cube('green_cube_1', 0.55, -0.09), _cube('red_cube_2', 0.72, 0.07),
        _cube('yellow_cube_1', 0.22, 0.26), _cube('blue_cube_2', 0.66, 0.34),
    ], [
        ('the yellow cube is gone', _remove('yellow_cube_1')),
        ('seven more cubes', _add(
            _cube('white_cube_1', 0.12, -0.50), _cube('green_cube_2', 0.78, -0.46),
            _cube('yellow_cube_2', 0.72, -0.38), _cube('white_cube_2', 0.14, -0.22),
            _cube('green_cube_3', 0.76, 0.23), _cube('red_cube_3', 0.14, 0.39),
            _cube('yellow_cube_3', 0.74, 0.50))),
        ('the cubes are at other places', _move(
            red_cube_1=(0.70, 0.40), blue_cube_1=(0.15, 0.31), green_cube_1=(0.66, -0.36),
            red_cube_2=(0.25, 0.23), yellow_cube_1=(0.60, -0.06), blue_cube_2=(0.12, -0.25))),
        ('the two crates are swapped', _swap('dark_green_crate', 'grey_crate')),
        ('four cubes have other colours', _colour(
            red_cube_1='white', blue_cube_1='yellow', yellow_cube_1='red', blue_cube_2='brown')),
        ('two cuboids are added on the left', _add(
            _cuboid('red_cuboid', 0.75, -0.52), _cuboid('green_cuboid', 0.30, -0.28))),
        ('a red box is added on the far left', _add(
            _location('red_box', 'box', 'red', 0.72, -0.53))),
        ('no cube on the right side', _remove('yellow_cube_1', 'blue_cube_2')),
        ('one cube is already in the right crate', _inside('grey_crate', 'blue_cube_2')),
    ]),

    # Cubes of many colours and one crate.
    'colours': ([
        _location('grey_crate', 'crate', 'grey', 0.80, -0.56),
        _cube('green_cube_1', 0.30, -0.50), _cube('red_cube_1', 0.60, -0.43),
        _cube('blue_cube_1', 0.20, -0.36), _cube('green_cube_2', 0.75, -0.29),
        _cube('red_cube_2', 0.45, -0.22), _cube('yellow_cube', 0.15, -0.14),
        _cube('green_cube_3', 0.65, -0.06), _cube('blue_cube_2', 0.35, 0.02),
        _cube('red_cube_3', 0.72, 0.10), _cube('green_cube_4', 0.22, 0.18),
        _cuboid('green_cuboid', 0.55, 0.27),
    ], [
        ('two red cubes are gone', _remove('red_cube_2', 'red_cube_3')),
        ('eight more cubes (three red, five blue)', _add(
            _cube('red_cube_4', 0.55, -0.53), _cube('blue_cube_3', 0.80, -0.47),
            _cube('red_cube_5', 0.38, -0.40), _cube('blue_cube_4', 0.55, -0.33),
            _cube('red_cube_6', 0.28, -0.26), _cube('blue_cube_5', 0.80, -0.18),
            _cube('blue_cube_6', 0.48, -0.10), _cube('blue_cube_7', 0.80, 0.06))),
        ('the cubes are at other places', _move(
            yellow_cube=(0.62, -0.51), blue_cube_1=(0.25, -0.44), red_cube_1=(0.74, -0.35),
            green_cube_1=(0.40, -0.27), green_cube_2=(0.18, -0.19), red_cube_2=(0.68, -0.11),
            green_cube_3=(0.34, -0.03), blue_cube_2=(0.76, 0.05), green_cube_4=(0.22, 0.13),
            red_cube_3=(0.60, 0.21))),
        ('the crate is on the far right', _move(grey_crate=(0.42, 0.47))),
        ('new colours: orange, purple, white, black', _colour(
            red_cube_1='orange', red_cube_2='orange', green_cube_1='orange', green_cube_2='white',
            green_cube_3='white', green_cube_4='black', blue_cube_1='purple', blue_cube_2='purple')),
        ('three blue cuboids are added', _add(
            _cuboid('blue_cuboid_1', 0.62, -0.55), _cuboid('blue_cuboid_2', 0.80, 0.00),
            _cuboid('blue_cuboid_3', 0.32, 0.30))),
        ('a red box and one more blue cube', _add(
            _location('red_box', 'box', 'red', 0.12, 0.36), _cube('blue_cube_3', 0.80, 0.14))),
        ('no red cubes', _remove('red_cube_1', 'red_cube_2', 'red_cube_3')),
        ('the green cuboid is already in the crate', _inside('grey_crate', 'green_cuboid')),
    ]),

    # Everything stands in one row, from left to right.
    'row': ([
        _cube('blue_cube_1', 0.42, -0.52), _cuboid('green_cuboid', 0.42, -0.43),
        _cube('yellow_cube_1', 0.42, -0.34), _cuboid('white_cuboid', 0.42, -0.25),
        _cube('red_cube', 0.42, -0.16), _location('red_box', 'box', 'red', 0.42, -0.04),
        _cube('green_cube', 0.42, 0.08), _cuboid('yellow_cuboid', 0.42, 0.17),
        _cube('blue_cube_2', 0.42, 0.26), _location('blue_box', 'box', 'blue', 0.42, 0.37),
        _cube('white_cube_1', 0.42, 0.46), _location('dark_green_crate', 'crate', 'dark green', 0.42, 0.56),
    ], [
        ('two cubes are gone', _remove('yellow_cube_1', 'green_cube')),
        ('five more blocks', _add(
            _cube('white_cube_2', 0.42, -0.475), _cuboid('red_cuboid', 0.42, -0.385),
            _cube('yellow_cube_2', 0.42, -0.205), _cuboid('blue_cuboid', 0.42, 0.125),
            _cube('red_cube_2', 0.42, 0.215))),
        ('the blocks are at other places, no cube is left of the red box', _move(
            white_cuboid=(0.42, -0.43), yellow_cuboid=(0.42, -0.30), green_cuboid=(0.42, -0.17),
            blue_cube_1=(0.42, 0.07), yellow_cube_1=(0.42, 0.13), red_cube=(0.42, 0.19),
            green_cube=(0.42, 0.25), blue_cube_2=(0.42, 0.46), white_cube_1=(0.42, 0.30))),
        ('the red and the blue box are swapped', _swap('red_box', 'blue_box')),
        ('five blocks have other colours', _colour(
            blue_cube_1='red', yellow_cube_1='green', white_cuboid='blue', red_cube='white',
            blue_cube_2='yellow')),
        ('two packages are added', _add(
            _package('white_package', 0.42, -0.475), _package('brown_package', 0.42, 0.125))),
        ('a green box stands where the green cuboid was', _all(
            _remove('green_cuboid'), _add(_location('green_box', 'box', 'green', 0.42, -0.43)))),
        ('nothing stands between the two boxes, and the red one is on the right', _all(
            _remove('green_cube', 'yellow_cuboid', 'blue_cube_2'), _swap('red_box', 'blue_box'))),
        ('the green cube is already in the crate', _inside('dark_green_crate', 'green_cube')),
    ]),

    # Measuring cylinders in one row, every liquid only once, one is empty; an empty cup and a bowl.
    'cylinders': ([
        _cyl('cylinder_1', 'green', 0.42, -0.45), _cyl('cylinder_2', 'red', 0.42, -0.31),
        _cyl('cylinder_3', '', 0.42, -0.17), _cyl('cylinder_4', 'blue', 0.42, -0.03),
        _cyl('cylinder_5', 'black', 0.42, 0.11), _new('white_cup', 'cup', 'white', 0.70, 0.30),
        _location('yellow_bowl', 'bowl', 'yellow', 0.42, 0.42),
    ], [
        ('the cylinder with the blue liquid is gone', _remove('cylinder_4')),
        ('three more full cylinders (yellow, brown, white)', _add(
            _cyl('cylinder_6', 'yellow', 0.42, -0.38), _cyl('cylinder_7', 'brown', 0.42, 0.04),
            _cyl('cylinder_8', 'white', 0.42, 0.20))),
        ('the cylinders are at other places', _move(
            cylinder_1=(0.42, 0.06), cylinder_2=(0.42, 0.20), cylinder_3=(0.42, -0.10),
            cylinder_4=(0.42, -0.42), cylinder_5=(0.42, -0.26))),
        ('the bowl is at another place', _move(yellow_bowl=(0.70, -0.45))),
        ('other liquids: black, yellow, empty, red, green from left to right', _liquid(
            cylinder_1='black', cylinder_2='yellow', cylinder_4='red', cylinder_5='green')),
        ('an open test tube with blue liquid is added on the far left', _add(
            _tube('test_tube', 'blue', 0.42, -0.54))),
        ('one more empty cylinder on the right', _add(_cyl('cylinder_6', '', 0.42, 0.25))),
        ('no blue liquid: this cylinder is empty, too', _liquid(cylinder_4='')),
        ('a cylinder on the far left was already poured into the bowl', _all(
            _add(_cyl('cylinder_0', '', 0.42, -0.54)), _liquid(yellow_bowl='yellow'))),
    ]),

    # Measuring cylinders in one row, some with the same liquid, some empty.
    'liquids': ([
        _cyl('cylinder_1', 'red', 0.42, -0.48), _cyl('cylinder_2', '', 0.42, -0.32),
        _cyl('cylinder_3', 'blue', 0.42, -0.16), _cyl('cylinder_4', 'red', 0.42, 0.00),
        _cyl('cylinder_5', '', 0.42, 0.16), _cyl('cylinder_6', 'red', 0.42, 0.32),
        _location('yellow_bowl', 'bowl', 'yellow', 0.75, 0.42),
    ], [
        ('two cylinders are gone, one with blue and one with red liquid', _remove('cylinder_3', 'cylinder_6')),
        ('five more cylinders: red, yellow and three empty ones', _add(
            _cyl('cylinder_7', 'red', 0.42, -0.40), _cyl('cylinder_8', 'yellow', 0.42, 0.08),
            _cyl('cylinder_9', '', 0.42, -0.24), _cyl('cylinder_10', '', 0.42, -0.08),
            _cyl('cylinder_11', '', 0.42, 0.24))),
        ('the cylinders are at other places', _move(
            cylinder_1=(0.42, 0.28), cylinder_2=(0.42, -0.45), cylinder_3=(0.42, 0.10),
            cylinder_4=(0.42, -0.25), cylinder_5=(0.42, -0.05), cylinder_6=(0.42, 0.44))),
        ('the bowl is at another place', _move(yellow_bowl=(0.75, -0.42))),
        ('other liquids: blue, black, red, red', _liquid(
            cylinder_1='blue', cylinder_3='black', cylinder_4='red', cylinder_6='red')),
        ('an open test tube with blue liquid and an empty cup are added', _add(
            _tube('test_tube', 'blue', 0.70, -0.52), _new('white_cup', 'cup', 'white', 0.70, -0.10))),
        ('two more empty cylinders', _add(
            _cyl('cylinder_7', '', 0.42, -0.24), _cyl('cylinder_8', '', 0.42, 0.08))),
        ('no red liquid and no empty cylinder', _liquid(
            cylinder_1='yellow', cylinder_2='brown', cylinder_4='green', cylinder_5='yellow', cylinder_6='black')),
        ('the cylinder with the blue liquid was already poured into the bowl',
         _liquid(cylinder_3='', yellow_bowl='blue')),
    ]),

    # Test tubes, open and closed, with more than enough caps.
    'tubes': ([
        _location(GREY, 'test tube holder', 'grey', 0.42, -0.27),
        _location(FOAM, 'foam test tube holder', 'white', 0.42, 0.25),
        _location('red_box', 'box', 'red', 0.72, 0.42),
        _tube('test_tube_1', 'red', 0.42, -0.39, GREY), _tube('test_tube_2', 'blue', 0.42, -0.31, GREY),
        _tube('test_tube_3', 'yellow', 0.42, -0.23, GREY), _tube('test_tube_4', 'red', 0.42, -0.15, GREY),
        _cap('cap_1', 0, 0), _cap('cap_2', 0, 0), _cap('cap_3', 0.72, -0.45), _cap('cap_4', 0.76, -0.30),
        _cap('cap_5', 0.70, -0.12), _cap('cap_6', 0.75, 0.04),
    ], [
        ('one open test tube is gone', _remove('test_tube_3')),
        ('three more test tubes (two open, one closed) and more caps', _all(_add(
            _tube('test_tube_5', 'blue', 0.42, -0.47), _tube('test_tube_6', 'red', 0.42, -0.07),
            _tube('test_tube_7', 'yellow', 0.42, 0.01), _cap('cap_7', 0, 0), _cap('cap_8', 0.80, -0.20),
            _cap('cap_9', 0.68, 0.14)), _capped(test_tube_7='cap_7'))),
        ('the test tubes and the caps are at other places', _all(_move(
            test_tube_1=(0.30, 0.02), test_tube_2=(0.55, -0.44), test_tube_3=(0.25, -0.12),
            test_tube_4=(0.60, -0.30), cap_3=(0.75, 0.10), cap_4=(0.15, -0.35), cap_5=(0.80, -0.50),
            cap_6=(0.70, 0.22)), _capped(test_tube_2='cap_1', test_tube_4='cap_2'))),
        ('the foam holder is on the far left', _move(**{FOAM: (0.20, -0.52)})),
        ('other liquids: blue, red, red, yellow', _liquid(
            test_tube_1='blue', test_tube_2='red', test_tube_3='red', test_tube_4='yellow')),
        ('a measuring cylinder with red liquid is added on the far left', _add(
            _cyl('cylinder_1', 'red', 0.42, -0.53))),
        ('a white test tube holder is added', _add(
            _location('white_test_tube_holder', 'test tube holder', 'white', 0.20, 0.05))),
        ('no open test tube', _capped(test_tube_1='cap_3', test_tube_3='cap_4')),
        ('one closed test tube is already on the foam holder', _all(
            _inside(FOAM, 'test_tube_4'), _capped(test_tube_4='cap_2'))),
    ]),

    # Test tubes and caps; sometimes there are too few caps.
    'caps': ([
        _location(GREY, 'test tube holder', 'grey', 0.42, -0.27),
        _location(FOAM, 'foam test tube holder', 'white', 0.42, 0.25),
        _location('red_box', 'box', 'red', 0.72, 0.42),
        _tube('test_tube_1', 'red', 0.42, -0.43, GREY), _tube('test_tube_2', 'blue', 0.42, -0.35, GREY),
        _tube('test_tube_3', 'blue', 0.42, -0.27, GREY), _tube('test_tube_4', 'red', 0.42, -0.19, GREY),
        _tube('test_tube_5', 'yellow', 0.42, -0.11, GREY),
        _cap('cap_1', 0, 0), _cap('cap_2', 0, 0), _cap('cap_3', 0.72, -0.45), _cap('cap_4', 0.76, -0.30),
        _cap('cap_5', 0.70, -0.15), _cap('cap_6', 0.74, 0.02), _cap('cap_7', 0.80, 0.16),
    ], [
        ('three caps are gone', _remove('cap_5', 'cap_6', 'cap_7')),
        ('five more open test tubes and two more caps', _add(
            _tube('test_tube_6', 'yellow', 0.42, -0.51), _tube('test_tube_7', 'red', 0.42, -0.03),
            _tube('test_tube_8', 'blue', 0.42, 0.05), _tube('test_tube_9', 'red', 0.42, 0.13),
            _tube('test_tube_10', 'yellow', 0.20, -0.23), _cap('cap_8', 0.80, -0.08), _cap('cap_9', 0.68, 0.10))),
        ('the test tubes and the caps are at other places', _all(_move(
            test_tube_1=(0.25, 0.10), test_tube_2=(0.60, -0.10), test_tube_3=(0.30, -0.45),
            test_tube_4=(0.55, 0.02), test_tube_5=(0.20, -0.30), cap_3=(0.75, 0.20), cap_4=(0.80, -0.40),
            cap_5=(0.15, -0.05), cap_6=(0.70, -0.52), cap_7=(0.78, 0.30)), _capped(test_tube_2='cap_1', test_tube_5='cap_2'))),
        ('the foam holder and the box are swapped', _swap(FOAM, 'red_box')),
        ('other liquids, and all caps are red', _all(
            _liquid(test_tube_1='yellow', test_tube_3='red', test_tube_5='blue'),
            _colour(cap_1='red', cap_2='red', cap_3='red', cap_4='red', cap_5='red', cap_6='red', cap_7='red'))),
        ('three more open test tubes and a bottle with red liquid', _add(
            _tube('test_tube_6', 'yellow', 0.42, -0.51), _tube('test_tube_7', 'red', 0.42, -0.03),
            _tube('test_tube_8', 'blue', 0.20, 0.00), _new('white_bottle', 'bottle', 'white', 0.20, -0.52, 'red'))),
        ('a white test tube holder with four more open test tubes', _add(
            _location('white_test_tube_holder', 'test tube holder', 'white', 0.20, -0.30),
            *[_tube(f'test_tube_{n}', liquid, 0.20, y, 'white_test_tube_holder') for n, liquid, y in
              ((6, 'red', -0.40), (7, 'blue', -0.33), (8, 'yellow', -0.24), (9, 'blue', -0.17))])),
        ('no open test tube', _capped(test_tube_1='cap_3', test_tube_3='cap_4', test_tube_4='cap_5')),
        ('one more test tube is already closed', _capped(test_tube_1='cap_3')),
    ]),

    # Several boxes and many cubes.
    'boxes': ([
        _location('red_box', 'box', 'red', 0.42, -0.40), _location('blue_box', 'box', 'blue', 0.42, 0.00),
        _location('green_box', 'box', 'green', 0.42, 0.40), _location('grey_crate', 'crate', 'grey', 0.12, 0.20),
        _cube('red_cube_1', 0.70, -0.50), _cube('blue_cube_1', 0.22, -0.34), _cube('yellow_cube', 0.66, -0.26),
        _cube('green_cube_1', 0.74, -0.14), _cube('red_cube_2', 0.24, -0.05), _cube('white_cube', 0.68, 0.10),
        _cube('blue_cube_2', 0.76, 0.28), _cube('green_cube_2', 0.70, 0.48),
    ], [
        ('the yellow cube is gone', _remove('yellow_cube')),
        ('five more cubes', _add(
            _cube('brown_cube', 0.20, -0.45), _cube('red_cube_3', 0.80, -0.20), _cube('blue_cube_3', 0.62, -0.02),
            _cube('yellow_cube_2', 0.80, 0.18), _cube('green_cube_3', 0.62, 0.34))),
        ('the cubes are at other places', _move(
            red_cube_1=(0.68, 0.33), blue_cube_1=(0.74, -0.20), yellow_cube=(0.22, 0.50), green_cube_1=(0.20, -0.30),
            red_cube_2=(0.66, 0.05), white_cube=(0.72, -0.46), blue_cube_2=(0.28, -0.12), green_cube_2=(0.62, 0.14))),
        ('the boxes are at other places', _move(
            red_box=(0.42, 0.40), blue_box=(0.42, -0.40), green_box=(0.42, 0.00))),
        ('four cubes have new colours (orange, purple)', _colour(
            red_cube_1='orange', blue_cube_1='purple', white_cube='orange', green_cube_2='red')),
        ('two cuboids are added', _add(_cuboid('red_cuboid', 0.80, -0.54), _cuboid('blue_cuboid', 0.80, 0.40))),
        ('a yellow box is added', _add(_location('yellow_box', 'box', 'yellow', 0.80, 0.06))),
        ('the red and the green box are gone', _remove('red_box', 'green_box')),
        ('the white cube is already in the crate', _inside('grey_crate', 'white_cube')),
    ]),

    # A full table: blocks, packages, cylinders, test tubes.
    'mixed': ([
        _location('red_box', 'box', 'red', 0.15, -0.45), _location('blue_box', 'box', 'blue', 0.15, 0.45),
        _location('dark_green_crate', 'crate', 'dark green', 0.40, -0.50),
        _location('brown_palette', 'palette', 'brown', 0.40, 0.50),
        _location('yellow_bowl', 'bowl', 'yellow', 0.15, -0.15),
        _location(FOAM, 'foam test tube holder', 'white', 0.15, 0.15),
        _cube('red_cube_1', 0.62, -0.42), _cube('white_cube', 0.55, 0.30), _cube('red_cube_2', 0.72, 0.12),
        _cuboid('green_cuboid', 0.78, -0.33), _cuboid('red_cuboid_1', 0.52, -0.24),
        _cuboid('red_cuboid_2', 0.64, 0.40),
        _package('brown_marked_package_1', 0.74, -0.08, True), _package('white_marked_package', 0.60, 0.18, True),
        _package('brown_marked_package_2', 0.45, 0.36, True), _package('brown_package', 0.82, 0.44),
        _package('white_package', 0.50, -0.36),
        _cyl('cylinder_1', 'red', 0.36, -0.10), _cyl('cylinder_2', 'black', 0.36, 0.05),
        _cyl('cylinder_3', 'green', 0.36, 0.24),
        _tube('test_tube_1', 'blue', 0.28, 0.32), _tube('test_tube_2', 'red', 0.28, 0.38),
        _cap('cap_1', 0, 0), _cap('cap_2', 0.50, 0.02), _cap('cap_3', 0.50, -0.12),
    ], [
        ('two marked packages, one cube and one cylinder are gone', _remove(
            'white_marked_package', 'brown_marked_package_2', 'white_cube', 'cylinder_3')),
        ('seven more objects', _add(
            _package('white_marked_package_2', 0.80, 0.06, True), _package('brown_marked_package_3', 0.66, -0.18, True),
            _package('brown_package_2', 0.84, -0.44), _cuboid('yellow_cuboid', 0.58, -0.54),
            _cuboid('red_cuboid_3', 0.70, 0.52), _cube('green_cube', 0.84, -0.22),
            _cyl('cylinder_4', 'yellow', 0.36, -0.30))),
        ('the blocks, packages and cylinders are at other places', _move(
            red_cube_1=(0.70, 0.35), white_cube=(0.62, -0.30), red_cube_2=(0.55, -0.44), green_cuboid=(0.60, 0.42),
            red_cuboid_1=(0.80, 0.10), red_cuboid_2=(0.46, -0.18),
            brown_marked_package_1=(0.52, 0.28), white_marked_package=(0.82, -0.25), brown_marked_package_2=(0.68, 0.02),
            brown_package=(0.64, -0.08), white_package=(0.78, 0.46), cylinder_1=(0.36, 0.26),
            cylinder_2=(0.36, -0.28), cylinder_3=(0.36, -0.02))),
        ('the two boxes are swapped, and the crate and the palette too', _all(
            _swap('red_box', 'blue_box'), _swap('dark_green_crate', 'brown_palette'))),
        ('other colours and other liquids', _all(
            _colour(red_cube_1='white', white_cube='yellow', red_cuboid_1='blue', green_cuboid='white',
                    brown_marked_package_1='white', white_marked_package='brown', white_package='brown'),
            _liquid(cylinder_1='black', cylinder_2='yellow', cylinder_3='red'))),
        ('a white cuboid, a red package and a cup with red liquid are added', _add(
            _cuboid('white_cuboid', 0.80, 0.26), _package('red_package', 0.84, -0.02),
            _new('white_cup', 'cup', 'white', 0.28, -0.32, 'red'))),
        ('a green box and a grey mortar are added', _add(
            _location('green_box', 'box', 'green', 0.84, -0.52), _location('grey_mortar', 'mortar', 'grey', 0.15, 0.30))),
        ('no marked packages and no red blocks', _remove(
            'brown_marked_package_1', 'white_marked_package', 'brown_marked_package_2', 'red_cube_1', 'red_cube_2',
            'red_cuboid_1', 'red_cuboid_2')),
        ('one red cuboid is already in the crate, and all test tubes are closed', _all(
            _inside('dark_green_crate', 'red_cuboid_1'), _capped(test_tube_1='cap_2'))),
    ]),
}

# The test tubes that are closed from the start.
_START = {'tubes': _capped(test_tube_2='cap_1', test_tube_4='cap_2'),
          'caps': _capped(test_tube_2='cap_1', test_tube_5='cap_2'),
          'mixed': _capped(test_tube_2='cap_1')}


def versions(table):
    """The 10 versions of a table: [(what changes, objects), ...], the original first."""
    objects, changes = TABLES[table]
    start = _START.get(table, lambda same: same)(copy.deepcopy(objects))
    return [('nothing: the original table', start)] + [
        (name, change(copy.deepcopy(start))) for name, change in changes]


def tables(command):
    """The 10 versions of the command's table: [(what changes, objects, scene), ...]."""
    empty = Scene(number=command.scene, objects=[], json_path=None, image_path=None, raw={})
    return [(name, objects, scene_of(empty, objects)) for name, objects in versions(command.scene)]


# --- The result check ---------------------------------------------------------------

def is_correct(command, start, end, events):
    """As study_set.is_correct. A part of the goal that is None is not checked here: the
    command's own test checks it, because more than one result is right."""
    want = command.goal(copy.deepcopy(start))
    if any(not e['action_happened'] or e['fault'] for e in events):
        return False
    before, after = {o.id: o for o in start}, {o.id: o for o in end}
    if want['pour'] is not None:
        pours = _pours(events)
        if want['pour_in_order'] and pours != want['pour']:
            return False
        if Counter(pours) != Counter(want['pour']):
            return False
    shakes = Counter()
    for e in events:
        if e['action'] == 'Shake':
            shakes[e['arguments']['obj']] += int(e['arguments']['times'])
    if dict(shakes) != want['shake']:
        return False
    if want['close'] is not None:
        if {i for i in after if after[i].closed and not before[i].closed} != want['close']:
            return False
    if want['place'] is not None:
        for i, o in after.items():
            # a cap that now closes a tube is no longer in or on a location
            if o.on != want['place'].get(i, before[i].on) and not o.in_use:
                return False
    return want['test'] is None or bool(want['test'](after, events))


def _pours(events):
    return [(e['arguments']['source'], e['arguments']['target']) for e in events if e['action'] == 'Pour']


def _choice(start, allowed, location_of, counts, **more):
    """A goal with more than one right result: which objects move is open, how many is not.

    allowed: the objects that may move. location_of(o): where o must go when it moves.
    counts(moved): True when the moved objects are the right number of each sort.
    """
    before, may = {o.id: o for o in start}, {o.id for o in allowed}

    def test(end, events):
        moved = [before[i] for i, o in end.items() if o.on != before[i].on and not o.in_use]
        return (all(o.id in may and end[o.id].on in location_of(o) for o in moved) and counts(moved, end))
    result = goal(test=test, **more)
    result['place'] = None
    return result


# --- The commands ---------------------------------------------------------------------

COMMANDS = []


def command(number, table, kind, text, result):
    def register(rule):
        COMMANDS.append(Command(f'H{number}', table, kind, text, result, rule))
        return rule
    return register


def _box(o, color): return the(o, type='box', color=color)
def _end(o, type, end): return ordered(every(o, type=type), end)[0]
def _full(o): return ordered(every(o, type=MC, holds_liquid=True), 'leftmost')
def _empty(o): return ordered(every(o, type=MC, holds_liquid=False), 'leftmost')
def _open(o): return ordered(every(o, type='test tube', closed=False), 'leftmost')
def _shut(o): return ordered(every(o, type='test tube', closed=True), 'leftmost')
def _free_caps(o): return every(o, type='test tube cap', in_use=False)
def _y(o): return o.position['y']


# Table: crates

@command(1, 'crates', 'remember',
         'Put the cubes from the left side of the table into the right crate, and the cubes from the '
         'right side of the table into the left crate.',
         'Cubes that were in the left third are in the right crate, cubes that were in the right third are in '
         'the left crate. The cubes in the middle are untouched.')
def _(o):
    cubes, left, right = every(o, type='cube'), _end(o, 'crate', 'leftmost'), _end(o, 'crate', 'rightmost')
    return _goal_places(_pairs([c for c in cubes if _in(c, 'left')], right)
                        + _pairs([c for c in cubes if _in(c, 'right')], left))


@command(2, 'crates', 'all but', 'Put all cubes into the right crate, except the leftmost cube.',
         'Only the cube furthest to the left is untouched. All other cubes are in the right crate.')
def _(o): return _goal_places(_pairs(ordered(every(o, type='cube'), 'leftmost')[1:], _end(o, 'crate', 'rightmost')))


@command(3, 'crates', 'in turn',
         'Put the cubes into the two crates in turn, from left to right: the first cube into the left crate, '
         'the second cube into the right crate, the third cube into the left crate, and so on.',
         'Counted from the left: cubes 1, 3, 5, ... are in the left crate, cubes 2, 4, 6, ... in the right one.')
def _(o):
    crates = [_end(o, 'crate', 'leftmost'), _end(o, 'crate', 'rightmost')]
    return _goal_places([(c, crates[i % 2]) for i, c in enumerate(ordered(every(o, type='cube'), 'leftmost'))])


@command(4, 'crates', 'numbers',
         'Put half of the cubes into the left crate. If the number of cubes is odd, round down.',
         'Half of the cubes (6 of 13, 3 of 6, 2 of 5) are in the left crate, it does not matter which ones. The others '
         'are untouched.')
def _(o):
    cubes, left = every(o, type='cube'), _end(o, 'crate', 'leftmost').id
    return _choice(o, cubes, lambda c: {left}, lambda moved, end: len(moved) == len(cubes) // 2)


# Table: colours

@command(5, 'colours', 'numbers',
         'Put as many red cubes into the crate as there are blue cubes. If there are fewer red cubes than blue ones, '
         'put all red cubes into the crate.',
         'The number of red cubes in the crate is the number of blue cubes, or all red cubes if there are fewer. It does '
         'not matter which ones. The blue cubes are untouched.')
def _(o):
    red, blue, crate = every(o, type='cube', color='red'), every(o, type='cube', color='blue'), the(o, type='crate').id
    return _choice(o, red, lambda c: {crate}, lambda moved, end: len(moved) == min(len(red), len(blue)))


@command(6, 'colours', 'numbers',
         'Find the most common colour of the cubes, and put all cubes with this colour into the crate.',
         'All cubes of the colour that most cubes have are in the crate. The others are untouched.')
def _(o):
    cubes = every(o, type='cube')
    (colour, first), *rest = Counter(c.color for c in cubes).most_common()
    assert not rest or rest[0][1] < first, 'two colours are equally common'
    return _goal_places(_pairs([c for c in cubes if c.color == colour], the(o, type='crate')))


@command(7, 'colours', 'all but',
         'Leave one cube of every colour on the table, and put all the other cubes into the crate.',
         'Of every colour exactly one cube is untouched, it does not matter which one. All others are in the crate.')
def _(o):
    cubes, crate = every(o, type='cube'), the(o, type='crate').id
    want = Counter({colour: n - 1 for colour, n in Counter(c.color for c in cubes).items()})
    return _choice(o, cubes, lambda c: {crate},
                   lambda moved, end: +Counter(c.color for c in moved) == +want)


@command(8, 'colours', 'relation',
         'Put all cubes that have the same colour as the leftmost cube into the crate, but leave the leftmost '
         'cube itself where it is.',
         'The other cubes with the colour of the leftmost cube are in the crate. The leftmost cube is untouched.')
def _(o):
    first, *rest = ordered(every(o, type='cube'), 'leftmost')
    return _goal_places(_pairs([c for c in rest if c.color == first.color], the(o, type='crate')))


# Table: row

@command(9, 'row', 'relation', 'Put all cubes that stand to the left of the red box into the red box.',
         'Every cube further to the left than the red box is in the red box. All other objects are untouched.')
def _(o):
    box = _box(o, 'red')
    return _goal_places(_pairs([c for c in every(o, type='cube') if _y(c) < _y(box)], box))


@command(10, 'row', 'relation', 'Put the object that stands directly to the right of the red box into the crate.',
         'Only the next object to the right of the red box has moved. It is in the crate.')
def _(o):
    box = _box(o, 'red')
    neighbour = min((x for x in o if _y(x) > _y(box)), key=_y)
    assert neighbour.graspable
    return _goal_places([(neighbour, the(o, type='crate'))])


@command(11, 'row', 'relation', 'Put everything that stands between the red box and the blue box into the crate.',
         'All objects between the two boxes are in the crate. All other objects are untouched.')
def _(o):
    low, high = sorted((_y(_box(o, 'red')), _y(_box(o, 'blue'))))
    return _goal_places(_pairs([x for x in o if low < _y(x) < high], the(o, type='crate')))


@command(12, 'row', 'relation',
         'Put every cube into the next box on its right. Cubes that have no box on their right stay where they are.',
         'Every cube is in the box that was the nearest one on its right side.')
def _(o):
    boxes = ordered(every(o, type='box'), 'leftmost')
    pairs = [(c, [b for b in boxes if _y(b) > _y(c)][:1]) for c in every(o, type='cube')]
    return _goal_places([(c, right[0]) for c, right in pairs if right])


# Table: cylinders

@command(13, 'cylinders', 'remember',
         'Pour the red liquid into the measuring cylinder with the black liquid. Then pour this mixture into the '
         'measuring cylinder with the green liquid, and then pour that cylinder into the bowl.',
         'Three pours in this order: red into black, this one into green, this one into the bowl.')
def _(o):
    red, black, green = (the(o, type=MC, liquid=c) for c in ('red', 'black', 'green'))
    return goal(pour=[(red, black), (black, green), (green, the(o, type='bowl'))], pour_in_order=True)


@command(14, 'cylinders', 'remember',
         'Swap the red and the black liquid, so that each of them ends up in the measuring cylinder where the '
         'other one was. Use the empty cup as a helper.',
         'The red liquid is where the black one was, and the black one where the red one was. The cup is empty again.')
def _(o):
    a, b = the(o, type=MC, liquid='red').id, the(o, type=MC, liquid='black').id
    cup = the(o, type='cup').id
    result = goal(test=lambda end, events: _pours(events) in ([(a, cup), (b, a), (cup, b)], [(b, cup), (a, b), (cup, a)]))
    result['pour'] = None
    return result


@command(15, 'cylinders', 'long',
         'Pour the leftmost measuring cylinder into the next one on its right, then that one into the next one, and '
         'so on, until all the liquid is in the rightmost measuring cylinder.',
         'From left to right, every cylinder was poured into its right neighbour. Only the rightmost one holds liquid. '
         'A cylinder that is empty when it is its turn is skipped.')
def _(o):
    row, pours = ordered(every(o, type=MC), 'leftmost'), []
    full = {c.id for c in row if c.holds_liquid}
    for source, target in zip(row, row[1:]):
        if source.id in full:
            pours.append((source, target))
            full.add(target.id)
    return goal(pour=pours, pour_in_order=True)


@command(16, 'cylinders', 'long',
         'Move every liquid one measuring cylinder to the left: pour the leftmost one into the bowl, then the second '
         'one into the leftmost one, then the third one into the second one, and so on.',
         'From left to right, every cylinder was poured into its left neighbour, the leftmost one into the bowl. '
         'A cylinder that was empty from the start is skipped.')
def _(o):
    row = ordered(every(o, type=MC), 'leftmost')
    return goal(pour=[(c, left) for left, c in zip([the(o, type='bowl')] + row, row) if c.holds_liquid],
                pour_in_order=True)


# Table: liquids

@command(17, 'liquids', 'in turn',
         'Pour one measuring cylinder that holds liquid into each empty measuring cylinder, and never use the same '
         'one twice.',
         'Every cylinder that was empty got the liquid of exactly one cylinder that was full from the start. '
         'It does not matter which one.')
def _(o):
    full, empty = {c.id for c in _full(o)}, sorted(c.id for c in _empty(o))
    assert len(full) >= len(empty)

    def pairs(end, events):
        sources, targets = zip(*_pours(events)) if _pours(events) else ((), ())
        return sorted(targets) == empty and set(sources) <= full and len(set(sources)) == len(sources)
    result = goal(test=pairs)
    result['pour'] = None
    return result


@command(18, 'liquids', 'all but',
         'Collect all the red liquid in the leftmost measuring cylinder that holds red liquid.',
         'All other cylinders with red liquid were poured into the leftmost one of them. Nothing else happened.')
def _(o):
    red = [c for c in _full(o) if _is(c, liquid='red')]
    return goal(pour=[(c, red[0]) for c in red[1:]])


@command(19, 'liquids', 'numbers',
         'If at least twice as many measuring cylinders hold liquid as are empty, pour all that hold liquid into the '
         'bowl. Otherwise, shake every empty one two times.',
         'At least twice as many full as empty cylinders (for example 4 and 2): all full ones were poured into the bowl. '
         'Otherwise (for example 6 and 5): every empty one was shaken 2 times, and nothing was poured.')
def _(o):
    if len(_full(o)) >= 2 * len(_empty(o)):
        return goal(pour=[(c, the(o, type='bowl')) for c in _full(o)])
    return goal(shake=[(c, 2) for c in _empty(o)])


@command(20, 'liquids', 'remember',
         'Pour the two leftmost measuring cylinders that hold liquid into the bowl. Then shake every measuring '
         'cylinder two times that was already empty at the start.',
         'First two cylinders were emptied. Then only the cylinders that were empty before that were shaken, each 2 times.')
def _(o):
    return goal(pour=[(c, the(o, type='bowl')) for c in _full(o)[:2]], shake=[(c, 2) for c in _empty(o)],
                test=_before(lambda e: e['action'] == 'Pour', lambda e: e['action'] == 'Shake'))


# Table: tubes

@command(21, 'tubes', 'remember',
         'Close the open test tubes and shake them two times. Put the other test tubes onto the foam holder.',
         'Tubes that were open are closed and were shaken 2 times. Only the tubes that were closed from the start '
         'are on the foam holder. Nothing spilled.')
def _(o):
    return _goal_places(_pairs(_shut(o), the(o, type='foam test tube holder')),
                        close=_open(o), shake=[(t, 2) for t in _open(o)])


@command(22, 'tubes', 'in turn',
         'Shake the leftmost test tube once, the second one from the left two times, the third one three times, '
         'and so on. Nothing may spill.',
         'Counted from the left, test tube number n was shaken n times. All open ones were closed first.')
def _(o):
    tubes = ordered(every(o, type='test tube'), 'leftmost')
    return goal(close=_open(o), shake=[(t, n) for n, t in enumerate(tubes, 1)])


@command(23, 'tubes', 'all but',
         'Shake every test tube two times, except the leftmost one with red liquid. Nothing may spill.',
         'All test tubes were shaken 2 times while they were closed. Only the leftmost one with red liquid was not '
         'shaken; it does not matter if it was closed.')
def _(o):
    tubes = ordered(every(o, type='test tube'), 'leftmost')
    spared = [t for t in tubes if _is(t, liquid='red')][:1]
    shaken = [t for t in tubes if t not in spared]
    must, may = {t.id for t in shaken if not t.closed}, {t.id for t in tubes if not t.closed}
    start = {t.id for t in tubes if t.closed}

    def closed(end, events):
        now = {i for i, x in end.items() if x.closed} - start
        return must <= now <= may
    result = goal(shake=[(t, 2) for t in shaken], test=closed)
    result['close'] = None
    return result


@command(24, 'tubes', 'long',
         'Shake the test tubes with red liquid three times and all other test tubes once. Nothing may spill. Then put '
         'every test tube that was open at the start onto the foam holder, and all caps that are still unused into the box.',
         'First every tube was shaken 3 times (red) or once while it was closed. Then the tubes that were open at the '
         'start were put onto the foam holder, and the caps that are left over into the box.')
def _(o):
    tubes, opened, caps = every(o, type='test tube'), _open(o), _free_caps(o)
    before, box, spare = {c.id: c.on for c in caps}, _box(o, 'red').id, len(caps) - len(opened)

    def caps_away(end, events):
        left = [i for i in before if not end[i].in_use]
        others = {x.id: x.on for x in o if x.id not in before and x not in opened}
        return (len(left) == spare and all(end[i].on == box for i in left)
                and all(end[t.id].on == the(o, type='foam test tube holder').id for t in opened)
                and all(end[i].on == on for i, on in others.items() if not end[i].in_use)
                and _before(lambda e: e['action'] == 'Shake', lambda e: e['action'] == 'Place')(end, events))
    result = goal(close=opened, shake=[(t, 3 if _is(t, liquid='red') else 1) for t in tubes], test=caps_away)
    result['place'] = None
    return result


# Table: caps

@command(25, 'caps', 'numbers',
         'If there are enough unused caps to close every open test tube, close all of them. Otherwise, close none.',
         'Enough caps: every test tube is closed. Too few caps: nothing has changed.')
def _(o): return goal(close=_open(o) if len(_free_caps(o)) >= len(_open(o)) else [])


@command(26, 'caps', 'all but',
         'Keep one unused cap for every open test tube, and put all other unused caps into the box.',
         'As many unused caps as there are open test tubes are untouched, it does not matter which ones. '
         'The rest is in the box.')
def _(o):
    caps, box = _free_caps(o), _box(o, 'red').id
    extra = max(0, len(caps) - len(_open(o)))
    return _choice(o, caps, lambda c: {box}, lambda moved, end: len(moved) == extra)


@command(27, 'caps', 'numbers', 'Close as many open test tubes as possible, beginning on the left.',
         'Every unused cap closes one test tube, from left to right, until there is no open test tube or no unused '
         'cap left.')
def _(o): return goal(close=_open(o)[:len(_free_caps(o))])


@command(28, 'caps', 'all but',
         'Put the test tubes onto the foam holder, but leave one open and one closed test tube where they are.',
         'One open and one closed test tube are untouched, it does not matter which ones. All others are on the '
         'foam holder.')
def _(o):
    foam = the(o, type='foam test tube holder').id
    n_open, n_shut = max(0, len(_open(o)) - 1), max(0, len(_shut(o)) - 1)
    return _choice(o, _open(o) + _shut(o), lambda t: {foam},
                   lambda moved, end: (sum(not t.closed for t in moved), sum(t.closed for t in moved)) == (n_open, n_shut))


# Table: boxes

def _so_many_in_each(o, number):
    cubes, boxes = every(o, type='cube'), [b.id for b in every(o, type='box')]
    assert len(cubes) >= number * len(boxes)
    return _choice(o, cubes, lambda c: set(boxes),
                   lambda moved, end: Counter(end[c.id].on for c in moved) == Counter({b: number for b in boxes}))


@command(29, 'boxes', 'in turn', 'Put exactly one cube into each box.',
         'Every box got exactly one cube, it does not matter which one. All other cubes are untouched.')
def _(o): return _so_many_in_each(o, 1)


@command(30, 'boxes', 'in turn',
         'Deal the cubes out to the boxes, always from left to right: the first cube into the first box, the second '
         'cube into the second box, and so on. After the last box, start again with the first box, until every cube '
         'is in a box.',
         'Cube number n, counted from the left, is in the box whose turn it was.')
def _(o):
    boxes = ordered(every(o, type='box'), 'leftmost')
    return _goal_places([(c, boxes[i % len(boxes)]) for i, c in enumerate(ordered(every(o, type='cube'), 'leftmost'))])


@command(31, 'boxes', 'relation',
         'Put every cube into the box that has the same colour. Cubes that have no box of their own colour go into '
         'the crate.',
         'Every cube is in the box of its own colour, or in the crate if there is no such box.')
def _(o):
    return _goal_places([(c, (every(o, type='box', color=c.color) or [the(o, type='crate')])[0])
                         for c in every(o, type='cube')])


@command(32, 'boxes', 'in turn', 'Put exactly two cubes into each box.',
         'Every box got exactly two cubes, it does not matter which ones. All other cubes are untouched.')
def _(o): return _so_many_in_each(o, 2)


# Table: mixed

@command(33, 'mixed', 'long',
         'Tidy up the table: put the cubes into the red box, the cuboids into the crate, the marked packages onto the '
         'palette and the other packages into the blue box. But leave everything that is white where it is, and also '
         'the leftmost cuboid.',
         'Every cube, cuboid and package is at its place. White objects and the leftmost cuboid are untouched.')
def _(o):
    spared = ordered(every(o, type='cuboid'), 'leftmost')[:1]
    pairs = (_pairs(every(o, type='cube'), _box(o, 'red')) + _pairs(every(o, type='cuboid'), the(o, type='crate'))
             + _pairs(every(o, type='package', marked=True), the(o, type='palette'))
             + _pairs(every(o, type='package', marked=False), _box(o, 'blue')))
    return _goal_places([(x, to) for x, to in pairs if x.color != 'white' and x not in spared])


@command(34, 'mixed', 'long',
         'If there are two or more marked packages, put the two frontmost ones of them onto the palette and all other '
         'packages into the blue box. If there is exactly one marked package, put only this one into the red box. If '
         'there is none, leave the packages alone. After that, close all open test tubes.',
         'Two or more marked packages: the two marked ones closest to the front are on the palette, all other packages '
         'are in the blue box. One: only this one is in the red box. None: no package has moved. Then all test tubes '
         'were closed.')
def _(o):
    marked, packages = ordered(every(o, type='package', marked=True), 'frontmost'), every(o, type='package')
    pairs = []
    if len(marked) >= 2:
        pairs = (_pairs(marked[:2], the(o, type='palette'))
                 + _pairs([p for p in packages if p not in marked[:2]], _box(o, 'blue')))
    elif marked:
        pairs = [(marked[0], _box(o, 'red'))]
    return _goal_places(pairs, close=_open(o), test=_before(lambda e: e['action'] == 'Place',
                                                           lambda e: e['action'] == 'Close'))


@command(35, 'mixed', 'long',
         'If at least three blocks are not red, put all blocks that are not red into the blue box. Otherwise, put them '
         'onto the palette. The red blocks go into the crate in both cases.',
         'Red cubes and cuboids are in the crate. The others are in the blue box if there are three or more of them, '
         'otherwise on the palette.')
def _(o):
    red = every(o, type='block', color='red')
    others = [b for b in every(o, type='block') if b not in red]
    return _goal_places(_pairs(red, the(o, type='crate'))
                        + _pairs(others, _box(o, 'blue') if len(others) >= 3 else the(o, type='palette')))


@command(36, 'mixed', 'remember',
         'Pour all measuring cylinders into the bowl. Then shake the one that held the red liquid three times, and put '
         'all the others onto the palette.',
         'First all cylinders were emptied. Then the one that held the red liquid was shaken 3 times, and the others '
         'were put onto the palette.')
def _(o):
    red, palette = the(o, type=MC, liquid='red'), the(o, type='palette')
    others = [c for c in every(o, type=MC) if c is not red]
    return _goal_places(_pairs(others, palette), pour=[(c, the(o, type='bowl')) for c in every(o, type=MC)],
                        shake=[(red, 3)], test=_before(lambda e: e['action'] == 'Pour',
                                                       lambda e: e['action'] != 'Pour'))
