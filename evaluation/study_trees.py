"""For every command of study_set.py: one correct tree, and typical wrong trees.

The correct trees show that every command can be done on all 10 versions. The wrong trees
are mistakes a tree writer can make; most of them do the right thing on the original scene.
No language model wrote these trees.
"""

_n = [0]


def _name(kind):
    _n[0] += 1
    return f'{kind}{_n[0]}'


def _attrs(a):
    return ''.join(f' {k}="{v}"' for k, v in a.items())


def one(key, **a): return f'<FindOne name="{_name("FindOne")}" key="{key}"{_attrs(a)}/>'
def all_(key, **a): return f'<FindAll name="{_name("FindAll")}" key="{key}"{_attrs(a)}/>'
def each(key, item, *body): return f'<ForEach name="{_name("ForEach")}" source_key="{key}" target_key="{item}">{seq(*body)}</ForEach>'
def seq(*c): return c[0] if len(c) == 1 else f'<Sequence name="{_name("Steps")}" memory="true">{"".join(c)}</Sequence>'
def sel(*c): return f'<Selector name="{_name("Choice")}" memory="true">{"".join(c)}</Selector>'
def put(o, l): return f'<Place name="{_name("Place")}" obj="{{{o}}}" location="{{{l}}}"/>'
def pour(s, t): return f'<Pour name="{_name("Pour")}" source="{{{s}}}" target="{{{t}}}"/>'
def shake(o, n): return f'<Shake name="{_name("Shake")}" obj="{{{o}}}" times="{n}"/>'
def close(o, c): return f'<Close name="{_name("Close")}" obj="{{{o}}}" closing_obj="{{{c}}}"/>'
def has(o, p, v): return f'<HasProperty name="{_name("Has")}" obj="{{{o}}}" property="{p}" value="{v}"/>'
def not_(c): return f'<Inverter name="{_name("Not")}">{c}</Inverter>'
def count(k, n, how='exactly'): return f'<HasCount name="{_name("Count")}" key="{k}" count="{n}" comparison="{how}"/>'


def tree(*c):
    return ('<root main_tree_to_execute="MainTree"><BehaviorTree ID="MainTree"><Sequence name="Root" memory="true">'
            + ''.join(c) + '</Sequence></BehaviorTree></root>')


MC = 'measuring cylinder'
COLOURS = ('red', 'blue', 'green', 'yellow', 'white', 'grey', 'brown')
cap = lambda tube: (one('cap', type='test tube cap', in_use='False'), close(tube, 'cap'))
box = lambda c='red', k='b': one(k, type='box', color=c)
move = lambda what, to, k='xs', i='x': (all_(k, **what), each(k, i, put(i, to)))


def same_colour(colours):
    out = []
    for c in colours:
        out += [all_(f'{c}s', type='cube', color=c), each(f'{c}s', f'{c}One', box(c, f'{c}Box'), put(f'{c}One', f'{c}Box'))]
    return tree(*out)


# number -> (the correct tree, {the mistake: the wrong tree})
TREES = {
    1: (tree(box('blue'), *move(dict(type='cube'), 'b')),
        {'only two cubes': tree(box('blue'), *move(dict(type='cube', limit=2), 'b')),
         'every graspable object': tree(box('blue'), *move(dict(graspable='True'), 'b'))}),
    2: (same_colour(COLOURS),
        {'one blue and one red cube': tree(one('c', type='cube', color='blue'), box('blue'), put('c', 'b'),
                                          one('d', type='cube', color='red'), box('red', 'e'), put('d', 'e'))}),
    3: (tree(one('c', type='cube', position='rightmost'), one('b', type='box', position='leftmost'), put('c', 'b')),
        {'the red cube into the red box': tree(one('c', type='cube', color='red'), box(), put('c', 'b'))}),
    4: (tree(all_('xs', type='cube'), sel(seq(count('xs', 1), box(), one('c', type='cube'), put('c', 'b')),
                                          seq(not_(count('xs', 1)), box('blue', 'd'), each('xs', 'x', put('x', 'd'))))),
        {'no condition, all into the blue box': tree(box('blue'), *move(dict(type='cube'), 'b'))}),
    5: (tree(one('c', type=MC, holds_liquid='True', position='rightmost'), one('b', type='bowl'), pour('c', 'b')),
        {'the rightmost cylinder, full or not': tree(one('c', type=MC, position='rightmost'), one('b', type='bowl'), pour('c', 'b')),
         'the green liquid': tree(one('c', liquid_color='green'), one('b', type='bowl'), pour('c', 'b'))}),
    6: (tree(one('c', liquid_color='green'), one('b', type='bowl'), pour('c', 'b')),
        {'the rightmost cylinder': tree(one('c', type=MC, position='rightmost'), one('b', type='bowl'), pour('c', 'b'))}),
    7: (tree(one('b', type='bowl'), all_('xs', type=MC),
             each('xs', 'x', sel(seq(has('x', 'holds_liquid', 'True'), pour('x', 'b')), has('x', 'holds_liquid', 'False')), shake('x', 2))),
        {'also pours empty cylinders': tree(one('b', type='bowl'), all_('xs', type=MC), each('xs', 'x', pour('x', 'b'), shake('x', 2))),
         'shakes only the ones it poured': tree(one('b', type='bowl'), all_('xs', type=MC, holds_liquid='True'), each('xs', 'x', pour('x', 'b'), shake('x', 2)))}),
    8: (tree(one('c', type=MC, position='leftmost'), one('b', type='bowl'), pour('c', 'b'), shake('c', 3)),
        {'the black liquid': tree(one('c', liquid_color='black'), one('b', type='bowl'), pour('c', 'b'), shake('c', 3)),
         'then shakes the first empty cylinder': tree(one('c', type=MC, position='leftmost'), one('b', type='bowl'), pour('c', 'b'), one('d', holds_liquid='False', type=MC, position='rightmost'), shake('d', 3))}),
    9: (tree(one('b', type='bowl'), all_('xs', type=MC, holds_liquid='True'),
             each('xs', 'x', sel(has('x', 'liquid_color', 'red'), pour('x', 'b')))),
        {'also pours empty cylinders': tree(one('b', type='bowl'), all_('xs', type=MC), each('xs', 'x', sel(has('x', 'liquid_color', 'red'), pour('x', 'b')))),
         'black and green': tree(one('b', type='bowl'), one('c', liquid_color='black'), pour('c', 'b'), one('d', liquid_color='green', type=MC), pour('d', 'b'))}),
    10: (tree(one('b', type='bowl'), all_('xs', type=MC, position='leftmost', limit=2), each('xs', 'x', pour('x', 'b'))),
         {'black and green': tree(one('b', type='bowl'), one('c', liquid_color='black'), pour('c', 'b'), one('d', liquid_color='green', type=MC), pour('d', 'b')),
          'all except red': tree(one('b', type='bowl'), all_('xs', type=MC, holds_liquid='True'), each('xs', 'x', sel(has('x', 'liquid_color', 'red'), pour('x', 'b'))))}),
    11: (tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), pour('r', 'k'), one('b', type='bowl'), pour('k', 'b')),
         {'rightmost into leftmost': tree(one('r', type=MC, position='rightmost'), one('k', type=MC, position='leftmost'), pour('r', 'k'), one('b', type='bowl'), pour('k', 'b')),
          'searches black again after mixing': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), pour('r', 'k'), one('m', type=MC, liquid_color='black'), one('b', type='bowl'), pour('m', 'b'))}),
    12: (tree(one('b', type='bowl'), all_('xs', type=MC, holds_liquid='True'),
              sel(seq(count('xs', 3, 'at least'), one('r', type=MC, liquid_color='red'), pour('r', 'b')),
                  seq(count('xs', 2, 'at most'), each('xs', 'x', pour('x', 'b'))))),
         {'no condition, only red': tree(one('b', type='bowl'), one('r', type=MC, liquid_color='red'), pour('r', 'b')),
          'counts all cylinders': tree(one('b', type='bowl'), all_('xs', type=MC),
                                       sel(seq(count('xs', 3, 'at least'), one('r', type=MC, liquid_color='red'), pour('r', 'b')),
                                           seq(count('xs', 2, 'at most'), each('xs', 'x', pour('x', 'b')))))}),
    13: (tree(box(), all_('xs', type='cube'), each('xs', 'x', sel(has('x', 'color', 'red'), put('x', 'b')))),
         {'blue and green cubes': tree(box(), *move(dict(type='cube', color='blue'), 'b'), *move(dict(type='cube', color='green'), 'b', 'ys', 'y'))}),
    14: (tree(box(), one('c', type='cube', color='blue'), put('c', 'b'), one('d', type='cube', color='green'), put('d', 'b')),
         {'any green object': tree(box(), one('c', color='blue', graspable='True'), put('c', 'b'), one('d', color='green', graspable='True'), put('d', 'b')),
          'all blue and green cubes': tree(box(), *move(dict(type='cube', color='blue'), 'b'), *move(dict(type='cube', color='green'), 'b', 'ys', 'y'))}),
    15: (tree(box(), all_('xs', type='cube', position='frontmost', limit=3), each('xs', 'x', put('x', 'b'))),
         {'the frontmost graspable objects': tree(box(), all_('xs', graspable='True', position='frontmost', limit=3), each('xs', 'x', put('x', 'b'))),
          'cubes in the front area': tree(box(), all_('xs', type='cube', position='frontmost', area='front'), each('xs', 'x', put('x', 'b')))}),
    16: (tree(box(), all_('gs', type='cube', color='green'),
              sel(seq(count('gs', 2, 'at least'), each('gs', 'g', put('g', 'b'))),
                  seq(count('gs', 1, 'at most'), *move(dict(type='cube', color='blue'), 'b')))),
         {'exactly two green cubes': tree(box(), all_('gs', type='cube', color='green'),
              sel(seq(count('gs', 2), each('gs', 'g', put('g', 'b'))), seq(not_(count('gs', 2)), *move(dict(type='cube', color='blue'), 'b')))),
          'no condition, all green cubes': tree(box(), *move(dict(type='cube', color='green'), 'b'))}),
    17: (tree(all_('xs', type='cuboid'), one('r', type='crate', position='rightmost'), one('l', type='crate', position='leftmost'),
              each('xs', 'x', sel(seq(has('x', 'color', 'red'), put('x', 'r')), seq(not_(has('x', 'color', 'red')), put('x', 'l'))))),
         {'red and brown cuboids': tree(one('r', type='crate', position='rightmost'), one('l', type='crate', position='leftmost'),
                                        *move(dict(type='cuboid', color='red'), 'r'), *move(dict(type='cuboid', color='brown'), 'l', 'ys', 'y'))}),
    18: (tree(one('c', type='cuboid', position='backmost'), one('d', type='cuboid', position='frontmost'),
              one('r', type='crate', position='rightmost'), one('l', type='crate', position='leftmost'), put('c', 'r'), put('d', 'l')),
         {'backmost and frontmost red cuboid': tree(one('c', type='cuboid', color='red', position='backmost'), one('d', type='cuboid', color='red', position='frontmost'),
              one('r', type='crate', position='rightmost'), one('l', type='crate', position='leftmost'), put('c', 'r'), put('d', 'l'))}),
    19: (tree(one('r', type='crate', position='rightmost'), all_('xs', type='cuboid', color='red', limit=3), each('xs', 'x', put('x', 'r'))),
         {'three red objects': tree(one('r', type='crate', position='rightmost'), all_('xs', color='red', graspable='True', position='frontmost', limit=3), each('xs', 'x', put('x', 'r')))}),
    20: (tree(one('r', type='crate', position='rightmost'), all_('ws', type='cuboid', color='brown'),
              sel(seq(count('ws', 1, 'at least'), each('ws', 'w', put('w', 'r'))),
                  seq(count('ws', 0), *move(dict(type='cuboid', color='red'), 'r')))),
         {'no condition, the brown cuboid': tree(one('r', type='crate', position='rightmost'), one('w', type='cuboid', color='brown'), put('w', 'r'))}),
    21: (tree(one('k', type=MC, liquid_color='black'), one('r', type=MC, liquid_color='red'), pour('k', 'r')),
         {'leftmost into rightmost': tree(one('k', type=MC, position='leftmost'), one('r', type=MC, position='rightmost'), pour('k', 'r'))}),
    22: (tree(one('s', type=MC, position='leftmost', nth=2), one('f', type=MC, position='leftmost'), pour('s', 'f')),
         {'green into black': tree(one('s', type=MC, liquid_color='green'), one('f', type=MC, liquid_color='black'), pour('s', 'f')),
          'any vessel with liquid': tree(one('s', type='liquid_vessel', position='leftmost', nth=2), one('f', type='liquid_vessel', position='leftmost'), pour('s', 'f'))}),
    23: (tree(all_('es', type=MC, holds_liquid='False'),
              sel(seq(count('es', 1, 'at least'), one('e', type=MC, holds_liquid='False'), one('r', type=MC, liquid_color='red'), pour('r', 'e')), count('es', 0))),
         {'does nothing': tree(all_('es', type=MC, holds_liquid='False'), count('es', 0)),
          'no condition': tree(one('e', type=MC, holds_liquid='False'), one('r', type=MC, liquid_color='red'), pour('r', 'e'))}),
    24: (tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), pour('r', 'k'), shake('r', 4)),
         {'then shakes the rightmost empty cylinder': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), pour('r', 'k'), one('e', type=MC, holds_liquid='False', position='rightmost'), shake('e', 4)),
          'rightmost into leftmost': tree(one('r', type=MC, position='rightmost'), one('k', type=MC, position='leftmost'), pour('r', 'k'), shake('r', 4))}),
    25: (tree(box('blue'), *move(dict(type='package', area='left'), 'b')),
         {'all packages': tree(box('blue'), *move(dict(type='package'), 'b')),
          'the five leftmost packages': tree(box('blue'), *move(dict(type='package', position='leftmost', limit=5), 'b'))}),
    26: (tree(one('p', type='package', marked='True', position='frontmost'), one('l', type='palette'), put('p', 'l')),
         {'the frontmost package': tree(one('p', type='package', position='frontmost'), one('l', type='palette'), put('p', 'l')),
          'the leftmost marked package': tree(one('p', type='package', marked='True', position='leftmost'), one('l', type='palette'), put('p', 'l'))}),
    27: (tree(all_('ms', type='package', marked='True'),
              sel(seq(count('ms', 2), one('l', type='palette'), each('ms', 'm', put('m', 'l'))),
                  seq(not_(count('ms', 2)), box('blue'), *move(dict(type='package'), 'b')))),
         {'no condition, all marked': tree(one('l', type='palette'), *move(dict(type='package', marked='True'), 'l')),
          'at least two': tree(all_('ms', type='package', marked='True'),
              sel(seq(count('ms', 2, 'at least'), one('l', type='palette'), each('ms', 'm', put('m', 'l'))),
                  seq(count('ms', 1, 'at most'), box('blue'), *move(dict(type='package'), 'b'))))}),
    28: (tree(one('l', type='palette'), *move(dict(type='package', marked='True'), 'l'), *move(dict(type='package', marked='False'), 'l', 'ys', 'y')),
         {'every other graspable object counts as unmarked': tree(one('l', type='palette'), *move(dict(type='package', marked='True'), 'l'), *move(dict(graspable='True', marked='False'), 'l', 'ys', 'y')),
          'two marked and three others': tree(one('l', type='palette'), *move(dict(type='package', marked='True', limit=2), 'l'), *move(dict(type='package', marked='False', limit=3), 'l', 'ys', 'y'))}),
    29: (tree(box(), *move(dict(type='cube'), 'b'), one('c', type='crate'), *move(dict(type='cuboid'), 'c', 'ys', 'y')),
         {'the red ones are the cuboids': tree(box(), all_('xs', type='block'), one('c', type='crate'), each('xs', 'x', sel(seq(has('x', 'color', 'red'), put('x', 'c')), seq(not_(has('x', 'color', 'red')), put('x', 'b')))))}),
    30: (tree(one('c', type='crate'), all_('xs', type='block'), each('xs', 'x', sel(has('x', 'color', 'red'), put('x', 'c')))),
         {'all cubes': tree(one('c', type='crate'), *move(dict(type='cube'), 'c')),
          'every graspable object that is not red': tree(one('c', type='crate'), all_('xs', graspable='True'), each('xs', 'x', sel(has('x', 'color', 'red'), put('x', 'c')))),
          'blue, green and yellow blocks': tree(one('c', type='crate'), *move(dict(type='block', color='blue'), 'c'), *move(dict(type='block', color='green'), 'c', 'ys', 'y'), *move(dict(type='block', color='yellow'), 'c', 'zs', 'z'))}),
    31: (tree(one('l', type='cube', position='leftmost'), one('r', type='cube', position='rightmost'), box(), put('l', 'b'), one('c', type='crate'), put('r', 'c')),
         {'searches the rightmost cube after the first move': tree(one('l', type='cube', position='leftmost'), box(), put('l', 'b'), one('r', type='cube', position='rightmost'), one('c', type='crate'), put('r', 'c')),
          'leftmost and rightmost block': tree(one('l', type='block', position='leftmost'), one('r', type='block', position='rightmost'), box(), put('l', 'b'), one('c', type='crate'), put('r', 'c'))}),
    32: (tree(all_('xs', type='cuboid'), box(), one('c', type='crate'),
              each('xs', 'x', sel(seq(has('x', 'area', 'front'), put('x', 'b')), seq(not_(has('x', 'area', 'front')), put('x', 'c'))))),
         {'front into the box, then all cuboids into the crate': tree(box(), *move(dict(type='cuboid', area='front'), 'b'), one('c', type='crate'), *move(dict(type='cuboid'), 'c', 'ys', 'y')),
          'the three frontmost, then the center': tree(box(), *move(dict(type='cuboid', position='frontmost', limit=3), 'b'), one('c', type='crate'), *move(dict(type='cuboid', area='center'), 'c', 'ys', 'y'))}),
    33: (tree(all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t'))),
         {'closes every tube, open or not': tree(all_('ts', type='test tube'), each('ts', 't', *cap('t'))),
          'every open vessel': tree(all_('ts', type='liquid_vessel', closed='False'), each('ts', 't', *cap('t'))),
          'three tubes': tree(all_('ts', type='test tube', closed='False', limit=3), each('ts', 't', *cap('t')))}),
    34: (tree(one('t', type='test tube', position='leftmost'), sel(has('t', 'closed', 'True'), seq(has('t', 'closed', 'False'), *cap('t'))),
              shake('t', 3), one('h', type='foam test tube holder'), put('t', 'h')),
         {'always closes first': tree(one('t', type='test tube', position='leftmost'), *cap('t'), shake('t', 3), one('h', type='foam test tube holder'), put('t', 'h')),
          'never closes': tree(one('t', type='test tube', position='leftmost'), shake('t', 3), one('h', type='foam test tube holder'), put('t', 'h'))}),
    35: (tree(one('h', type='foam test tube holder'), *move(dict(type='test tube cap', in_use='False'), 'h')),
         {'all caps': tree(one('h', type='foam test tube holder'), *move(dict(type='test tube cap'), 'h')),
          'yellow caps': tree(one('h', type='foam test tube holder'), *move(dict(color='yellow', in_use='False', graspable='True'), 'h'))}),
    36: (tree(all_('cs', type='test tube cap', in_use='False'),
              sel(seq(count('cs', 3, 'at least'), all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t'))), count('cs', 2, 'at most'))),
         {'counts all caps': tree(all_('cs', type='test tube cap'),
              sel(seq(count('cs', 3, 'at least'), all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t'))), count('cs', 2, 'at most'))),
          'no condition': tree(all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t')))}),
    'P1': (tree(one('c', type='cube', position='leftmost'), box(), put('c', 'b')),
           {'the blue cube': tree(one('c', type='cube', color='blue'), box(), put('c', 'b'))}),
    'P2': (tree(all_('xs', type='cube', area='front'),
                sel(seq(count('xs', 3, 'at least'), box(), each('xs', 'x', put('x', 'b'))), count('xs', 2, 'at most'))),
           {'no condition': tree(box(), *move(dict(type='cube', area='front'), 'b')),
            'the three frontmost': tree(box(), *move(dict(type='cube', position='frontmost', limit=3), 'b'))}),
    'P3': (tree(one('l', type=MC, position='leftmost'), one('r', type=MC, position='rightmost'), pour('l', 'r')),
           {'black into red': tree(one('l', type=MC, liquid_color='black'), one('r', type=MC, liquid_color='red'), pour('l', 'r'))}),
    'P4': (tree(one('b', type='crate'), *move(dict(type='block'), 'b')),
           {'only ten blocks': tree(one('b', type='crate'), *move(dict(type='block', limit=10), 'b')),
            'every graspable object': tree(one('b', type='crate'), *move(dict(graspable='True'), 'b'))}),
    'P5': (tree(all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t')),
                one('h', type='foam test tube holder'), all_('us', type='test tube'), each('us', 'u', put('u', 'h'))),
           {'closes every tube, open or not': tree(all_('ts', type='test tube'), each('ts', 't', *cap('t')),
                one('h', type='foam test tube holder'), all_('us', type='test tube'), each('us', 'u', put('u', 'h')))}),
    'P6': (tree(all_('ts', type='test tube', closed='False'), each('ts', 't', *cap('t')),
                all_('us', type='test tube'), each('us', 'u', shake('u', 2))),
           {'shakes them open': tree(all_('us', type='test tube'), each('us', 'u', shake('u', 2)))}),
}
