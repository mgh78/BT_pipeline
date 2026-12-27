"""For every command of hard_set.py: one correct tree, and two typical wrong trees.

- RIGHT[number]: does the command on all 10 versions of its table. It shows that one tree
  CAN do it. These trees are long, because the language has no counter and no "except".
- SIMPLE[number]: the short tree that a writer makes who follows the prompt and does not see
  the difficulty.
- TODAY[number]: a tree that fits the original table and uses what is on it (how many
  objects, which colours), so it can fail when the table changes.

No language model wrote these trees. They are only for tests.
"""

from evaluation.study_trees import MC, all_, close, count, each, has, not_, one, pour, put, seq, sel, shake, tree

COLOURS = ('red', 'blue', 'green', 'yellow', 'white', 'grey', 'brown', 'black', 'orange', 'purple')
MANY = 20                # more than there are objects of one sort on any table
_used = [0]


def _key(word):
    """A new key: every key may be stored only once in a tree."""
    _used[0] += 1
    return f'{word}{_used[0]}'


def ok(child):
    return f'<FailureIsSuccess name="{_key("Ok")}">{child}</FailureIsSuccess>'


# --- Building blocks of the correct trees ---------------------------------------------

def loop(items, body):
    """For every object of the list items: body(its key), one node or a tuple of nodes."""
    key = _key('item')
    nodes = body(key)
    return each(items, key, *(nodes if isinstance(nodes, tuple) else (nodes,)))


def when(items, n, *steps):
    """The steps, but only if the list items has n or more objects."""
    return sel(seq(count(items, n, 'at least'), *steps), count(items, n - 1, 'at most'))


def numbered(name, items, n=MANY, **what):
    """Stores the 1st, 2nd, 3rd ... object as name1, name2, name3 ... before anything moves.
    items: the list of all of them."""
    return [when(items, k, one(f'{name}{k}', nth=k, **what)) for k in range(1, n + 1)]


def more(a, b, n=MANY):
    """A condition: the list a has more objects than the list b."""
    return sel(*[seq(count(a, k, 'at least'), count(b, k - 1, 'at most')) for k in range(1, n + 1)])


def all_but(spared, items, body, n=MANY, **what):
    """body for all objects of the list items except the last `spared` ones of the order in what."""
    cases = [count(items, spared, 'at most')]
    for size in range(spared + 1, n + 1):
        rest = _key('rest')
        cases.append(seq(count(items, size), all_(rest, limit=size - spared, **what), loop(rest, body)))
    return sel(*cases)


def close_if_open(tube):
    cap = _key('cap')
    return sel(has(tube, 'closed', 'True'),
               seq(has(tube, 'closed', 'False'), one(cap, type='test tube cap', in_use='False'), close(tube, cap)))


def not_white(item, step): return sel(has(item, 'color', 'white'), step)


def cubes_left_of(colour, to):
    """Every cube before the box of this colour, in the list `all`, goes to `to`. The loop stops
    at the box, because its child fails there."""
    return ok(loop('all', lambda o: (
        sel(not_(has(o, 'type', 'box')), not_(has(o, 'color', colour))),
        sel(not_(has(o, 'type', 'cube')), put(o, to)))))


left_crate, right_crate = lambda: one('L', type='crate', position='leftmost'), lambda: one('R', type='crate', position='rightmost')
the_box = lambda c='red', k='B': one(k, type='box', color=c)
crate, bowl, palette, foam = (lambda: one('C', type='crate'), lambda: one('W', type='bowl'),
                              lambda: one('P', type='palette'), lambda: one('F', type='foam test tube holder'))
CUBE, TUBE, CAP = dict(type='cube'), dict(type='test tube'), dict(type='test tube cap')
FULL, EMPTY = dict(type=MC, holds_liquid='True'), dict(type=MC, holds_liquid='False')
OPEN, SHUT, FREE = dict(TUBE, closed='False'), dict(TUBE, closed='True'), dict(CAP, in_use='False')
LEFT, RIGHT = dict(position='leftmost'), dict(position='rightmost')


def _between():
    """From the first of the two boxes to the second one, everything goes into the crate."""
    either = lambda o: (has(o, 'type', 'box'), sel(has(o, 'color', 'red'), has(o, 'color', 'blue')))
    n, cases = 18, []
    for i in range(1, n):
        steps = [seq(sel(not_(has(f'o{k}', 'type', 'box')), seq(not_(has(f'o{k}', 'color', 'red')), not_(has(f'o{k}', 'color', 'blue')))),
                     put(f'o{k}', 'C')) for k in range(i + 1, n)]
        cases.append(seq(count('all', i, 'at least'), *either(f'o{i}'), ok(seq(*steps)) if steps else count('all', i, 'at least')))
    return tree(crate(), all_('all', **LEFT), *numbered('o', 'all', n, **LEFT), sel(*cases))


def _by_colour(steps, **what):
    """steps(colour, the list of all objects of this colour), for every colour."""
    out = []
    for c in COLOURS:
        out += [all_(f'{c}List', color=c, **what)]
    for c in COLOURS:
        out += [steps(c, f'{c}List')]
    return out


RIGHT_ = RIGHT           # "from the right", used below where RIGHT is the table of trees

RIGHT = {
    'H1': tree(all_('ls', area='left', **CUBE), all_('rs', area='right', **CUBE), left_crate(), right_crate(),
               loop('ls', lambda x: put(x, 'R')), loop('rs', lambda x: put(x, 'L'))),
    'H2': tree(right_crate(), all_('xs', **CUBE), all_but(1, 'xs', lambda x: put(x, 'R'), **CUBE, **RIGHT_)),
    'H3': tree(left_crate(), right_crate(), all_('xs', **CUBE), *numbered('c', 'xs', **CUBE, **LEFT),
               *[when('xs', k, put(f'c{k}', 'L' if k % 2 else 'R')) for k in range(1, MANY + 1)]),
    'H4': tree(left_crate(), all_('xs', **CUBE), sel(count('xs', 1, 'at most'), *[
        seq(count('xs', n), all_(f'half{n}', limit=n // 2, **CUBE), loop(f'half{n}', lambda x: put(x, 'L')))
        for n in range(2, MANY + 1)])),
    'H5': tree(crate(), all_('rs', color='red', **CUBE), all_('bs', color='blue', **CUBE), *numbered('r', 'rs', color='red', **CUBE), *[
        sel(seq(count('rs', k, 'at least'), count('bs', k, 'at least'), put(f'r{k}', 'C')),
            count('rs', k - 1, 'at most'), count('bs', k - 1, 'at most')) for k in range(1, MANY + 1)]),
    'H6': tree(crate(), *[all_(f'{c}List', color=c, **CUBE) for c in COLOURS],
               sel(*[seq(count(f'{c}List', k, 'at least'), loop(f'{c}List', lambda x: put(x, 'C')))
                     for k in range(MANY, 0, -1) for c in COLOURS])),
    'H7': tree(crate(), *_by_colour(lambda c, items: all_but(1, items, lambda x: put(x, 'C'), color=c, **CUBE), **CUBE)),
    'H8': tree(crate(), one('first', **CUBE, **LEFT), *[all_(f'{c}List', color=c, **CUBE) for c in COLOURS],
               sel(*[seq(has('first', 'color', c), all_but(1, f'{c}List', lambda x: put(x, 'C'), color=c, **CUBE, **RIGHT_))
                     for c in COLOURS])),
    'H9': tree(the_box(), all_('all', **LEFT), cubes_left_of('red', 'B')),
    'H10': tree(crate(), sel(*[seq(one(f'a{k}', nth=k, **LEFT), has(f'a{k}', 'type', 'box'), has(f'a{k}', 'color', 'red'),
                                  one(f'b{k}', nth=k + 1, **LEFT), put(f'b{k}', 'C')) for k in range(1, MANY)])),
    'H11': _between(),
    # From the rightmost box to the leftmost one: a cube ends in the last box it was put into.
    'H12': tree(all_('all', **LEFT), all_('bs', type='box'), *[
        when('bs', k, one(f'b{k}', type='box', nth=k, **RIGHT_), sel(*[
            seq(has(f'b{k}', 'color', c), cubes_left_of(c, f'b{k}')) for c in COLOURS])) for k in range(1, 5)]),
    'H13': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'),
                one('g', type=MC, liquid_color='green'), bowl(), pour('r', 'k'), pour('k', 'g'), pour('g', 'W')),
    'H14': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), one('h', type='cup'),
                pour('r', 'h'), pour('k', 'r'), pour('h', 'k')),
    'H15': tree(all_('xs', type=MC), *numbered('c', 'xs', type=MC, **LEFT), *[
        when('xs', k, sel(seq(has(f'c{k - 1}', 'holds_liquid', 'True'), pour(f'c{k - 1}', f'c{k}')),
                          has(f'c{k - 1}', 'holds_liquid', 'False'))) for k in range(2, MANY + 1)]),
    'H16': tree(bowl(), all_('xs', type=MC), *numbered('c', 'xs', type=MC, **LEFT), *[
        when('xs', k, sel(seq(has(f'c{k}', 'holds_liquid', 'True'), pour(f'c{k}', f'c{k - 1}' if k > 1 else 'W')),
                          has(f'c{k}', 'holds_liquid', 'False'))) for k in range(1, MANY + 1)]),
    'H17': tree(all_('es', **EMPTY), all_('fs', **FULL), *numbered('e', 'es', **EMPTY), *numbered('f', 'fs', **FULL),
                *[when('es', k, pour(f'f{k}', f'e{k}')) for k in range(1, MANY + 1)]),
    'H18': tree(all_('rs', type=MC, liquid_color='red'), *numbered('r', 'rs', type=MC, liquid_color='red', **LEFT),
                *[when('rs', k, pour(f'r{k}', 'r1')) for k in range(2, MANY + 1)]),
    'H19': tree(all_('es', **EMPTY), all_('fs', **FULL), bowl(),
                sel(seq(sel(*[seq(count('es', k), count('fs', 2 * k, 'at least')) for k in range(MANY // 2)]),
                        loop('fs', lambda x: pour(x, 'W'))), loop('es', lambda x: shake(x, 2)))),
    'H20': tree(all_('es', **EMPTY), all_('fs', limit=2, **FULL, **LEFT), bowl(),
                loop('fs', lambda x: pour(x, 'W')), loop('es', lambda x: shake(x, 2))),
    'H21': tree(all_('shut', **SHUT), all_('open', **OPEN), foam(), loop('open', lambda t: (close_if_open(t), shake(t, 2))),
                loop('shut', lambda t: put(t, 'F'))),
    'H22': tree(all_('ts', **TUBE), *[when('ts', k, one(f't{k}', nth=k, **TUBE, **LEFT), close_if_open(f't{k}'), shake(f't{k}', k))
                                      for k in range(1, MANY + 1)]),
    'H23': tree(all_('ts', **TUBE), all_('rs', liquid_color='red', **TUBE), *numbered('r', 'rs', liquid_color='red', **TUBE, **LEFT),
                loop('ts', lambda t: sel(has(t, 'liquid_color', 'red'), seq(close_if_open(t), shake(t, 2)))),
                *[when('rs', k, close_if_open(f'r{k}'), shake(f'r{k}', 2)) for k in range(2, MANY + 1)]),
    'H24': tree(all_('open', **OPEN), all_('ts', **TUBE), loop('ts', close_if_open),
                loop('ts', lambda t: sel(seq(has(t, 'liquid_color', 'red'), shake(t, 3)),
                                         seq(not_(has(t, 'liquid_color', 'red')), shake(t, 1)))),
                foam(), loop('open', lambda t: put(t, 'F')), the_box(), all_('left', **FREE), loop('left', lambda c: put(c, 'B'))),
    'H25': tree(all_('open', **OPEN), all_('caps', **FREE),
                sel(more('open', 'caps'), loop('open', close_if_open))),
    'H26': tree(all_('open', **OPEN), all_('caps', **FREE), the_box(), *numbered('p', 'caps', **FREE), *[
        sel(seq(count('caps', k, 'at least'), count('open', k - 1, 'at most'), put(f'p{k}', 'B')),
            count('caps', k - 1, 'at most'), count('open', k, 'at least')) for k in range(1, MANY + 1)]),
    'H27': tree(all_('open', **OPEN, **LEFT), loop('open', lambda t: (
        all_('free', **FREE), sel(seq(count('free', 1, 'at least'), close_if_open(t)), count('free', 0))))),
    'H28': tree(foam(), all_('open', **OPEN), all_('shut', **SHUT), all_but(1, 'open', lambda t: put(t, 'F'), **OPEN),
                all_but(1, 'shut', lambda t: put(t, 'F'), **SHUT)),
    'H29': tree(all_('bs', type='box'), all_('xs', **CUBE), *numbered('b', 'bs', 6, type='box'), *numbered('c', 'xs', **CUBE),
                *[when('bs', k, put(f'c{k}', f'b{k}')) for k in range(1, 7)]),
    'H30': tree(all_('bs', type='box'), all_('xs', **CUBE), *numbered('b', 'bs', 6, type='box', **LEFT), *numbered('c', 'xs', **CUBE, **LEFT),
                sel(*[seq(count('bs', n), *[when('xs', k, put(f'c{k}', f'b{(k - 1) % n + 1}')) for k in range(1, MANY + 1)])
                      for n in range(1, 7)])),
    'H31': tree(crate(), *[x for c in COLOURS for x in (
        all_(f'{c}Cubes', color=c, **CUBE), all_(f'{c}Boxes', type='box', color=c),
        sel(seq(count(f'{c}Boxes', 1, 'at least'), the_box(c, f'{c}Box'), loop(f'{c}Cubes', lambda x, c=c: put(x, f'{c}Box'))),
            seq(count(f'{c}Boxes', 0), loop(f'{c}Cubes', lambda x: put(x, 'C')))))]),
    'H32': tree(all_('bs', type='box'), all_('xs', **CUBE), *numbered('b', 'bs', 6, type='box'), *numbered('c', 'xs', **CUBE),
                *[when('bs', k, put(f'c{2 * k - 1}', f'b{k}'), put(f'c{2 * k}', f'b{k}')) for k in range(1, 7)]),
    'H33': tree(the_box(), crate(), palette(), the_box('blue', 'U'), all_('xs', **CUBE), all_('ys', type='cuboid'),
                all_('ms', type='package', marked='True'), all_('ps', type='package', marked='False'),
                loop('xs', lambda x: not_white(x, put(x, 'B'))),
                all_but(1, 'ys', lambda x: not_white(x, put(x, 'C')), type='cuboid', **RIGHT_),
                loop('ms', lambda x: not_white(x, put(x, 'P'))), loop('ps', lambda x: not_white(x, put(x, 'U')))),
    # All packages go into the blue box first, and then the two marked ones onto the palette.
    'H34': tree(all_('ms', type='package', marked='True'), sel(
        seq(count('ms', 2, 'at least'), all_('two', type='package', marked='True', position='frontmost', limit=2),
            all_('ps', type='package'), the_box('blue', 'U'), loop('ps', lambda x: put(x, 'U')), palette(), loop('two', lambda x: put(x, 'P'))),
        seq(count('ms', 1), the_box(), loop('ms', lambda x: put(x, 'B'))), count('ms', 0)),
                all_('open', **OPEN), loop('open', close_if_open)),
    'H35': tree(all_('xs', type='block'), all_('rs', type='block', color='red'), crate(), loop('rs', lambda x: put(x, 'C')),
                sel(seq(sel(*[seq(count('rs', r), count('xs', r + 3, 'at least')) for r in range(MANY)]), the_box('blue', 'U'),
                        loop('xs', lambda x: sel(has(x, 'color', 'red'), put(x, 'U')))),
                    seq(palette(), loop('xs', lambda x: sel(has(x, 'color', 'red'), put(x, 'P')))))),
    'H36': tree(one('r', type=MC, liquid_color='red'), *[all_(f'{c}List', type=MC, liquid_color=c) for c in COLOURS[1:]],
                all_('xs', type=MC), bowl(), palette(), loop('xs', lambda x: pour(x, 'W')), shake('r', 3),
                *[loop(f'{c}List', lambda x: put(x, 'P')) for c in COLOURS[1:]]),
}


# --- Typical wrong trees ----------------------------------------------------------------

def every_one(body, key='xs', **what): return all_(key, **what), loop(key, body)
def cap_on(tube): return one('cap', **FREE), close(tube, 'cap')
def close_all(): return every_one(cap_on, 'open', **OPEN)
def pick(key, n, **what): return one(key, nth=n, **what)


SIMPLE = {
    'H1': tree(right_crate(), *every_one(lambda x: put(x, 'R'), area='left', **CUBE),
               left_crate(), *every_one(lambda x: put(x, 'L'), 'ys', area='right', **CUBE)),
    'H2': tree(right_crate(), *every_one(lambda x: put(x, 'R'), **CUBE, **RIGHT_)),
    'H3': tree(left_crate(), right_crate(), all_('xs', **CUBE), *[
        when('xs', k, pick(f'c{k}', k, **CUBE, **LEFT), put(f'c{k}', 'L' if k % 2 else 'R')) for k in range(1, 11)]),
    'H4': tree(left_crate(), all_('xs', **CUBE), sel(*[
        seq(count('xs', n), all_(f'half{n}', limit=n // 2, **CUBE), loop(f'half{n}', lambda x: put(x, 'L')))
        for n in (2, 4, 6, 8)])),
    'H5': tree(crate(), *every_one(lambda b: (one('r', color='red', **CUBE), put('r', 'C')), color='blue', **CUBE)),
    'H6': tree(crate(), *[all_(f'{c}List', color=c, **CUBE) for c in COLOURS[:4]],
               sel(*[seq(count(f'{c}List', k, 'at least'), loop(f'{c}List', lambda x: put(x, 'C')))
                     for k in (5, 4, 3, 2, 1) for c in COLOURS[:4]])),
    'H7': tree(crate(), *[x for c in COLOURS[:8] for x in (
        all_(f'{c}List', color=c, **CUBE), when(f'{c}List', 2, pick(f'{c}Two', 2, color=c, **CUBE), put(f'{c}Two', 'C')))]),
    'H8': tree(crate(), one('first', **CUBE, **LEFT), sel(*[
        seq(has('first', 'color', c), *every_one(lambda x: put(x, 'C'), f'{c}List', color=c, **CUBE)) for c in COLOURS[:8]])),
    'H9': tree(the_box(), *every_one(lambda x: put(x, 'B'), area='left', **CUBE)),
    'H10': tree(crate(), one('x', graspable='True', area='center', **LEFT), put('x', 'C')),
    'H11': tree(crate(), *every_one(lambda x: put(x, 'C'), graspable='True', area='center')),
    'H12': tree(the_box(), *every_one(lambda x: put(x, 'B'), area='left', **CUBE),
                the_box('blue', 'U'), *every_one(lambda x: put(x, 'U'), 'ys', area='center', **CUBE)),
    'H13': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), pour('r', 'k'),
                one('k2', type=MC, liquid_color='black'), one('g', type=MC, liquid_color='green'), pour('k2', 'g'),
                one('g2', type=MC, liquid_color='green'), bowl(), pour('g2', 'W')),
    'H14': tree(one('r', type=MC, liquid_color='red'), one('h', type='cup'), pour('r', 'h'),
                one('k', type=MC, liquid_color='black'), one('e', **EMPTY), pour('k', 'e'), one('e2', **EMPTY), pour('h', 'e2')),
    'H15': tree(*every_one(lambda x: (one('to', **FULL, **RIGHT_), pour(x, 'to')), **FULL, **LEFT)),
    'H16': tree(bowl(), one('a', **FULL, **LEFT), pour('a', 'W'),
                *every_one(lambda x: (one('to', **EMPTY, **LEFT), pour(x, 'to')), **FULL, **LEFT)),
    'H17': tree(*every_one(lambda x: (one('f', **FULL), pour('f', x)), **EMPTY)),
    'H18': tree(one('to', type=MC, liquid_color='red', **LEFT),
                *every_one(lambda x: pour(x, 'to'), type=MC, liquid_color='red')),
    'H19': tree(all_('fs', **FULL), all_('es', **EMPTY),
                sel(seq(count('fs', 3, 'at least'), bowl(), loop('fs', lambda x: pour(x, 'W'))),
                    seq(count('fs', 2, 'at most'), loop('es', lambda x: shake(x, 2))))),
    'H20': tree(bowl(), *every_one(lambda x: pour(x, 'W'), limit=2, **FULL, **LEFT), *every_one(lambda x: shake(x, 2), 'es', **EMPTY)),
    'H21': tree(*every_one(lambda t: (*cap_on(t), shake(t, 2)), 'open', **OPEN), foam(), *every_one(lambda t: put(t, 'F'), 'shut', **SHUT)),
    'H22': tree(*close_all(), pick('a', 1, **TUBE, **LEFT), shake('a', 1), pick('b', 2, **TUBE, **LEFT), shake('b', 2),
                pick('c', 3, **TUBE, **LEFT), shake('c', 3)),
    'H23': tree(*close_all(), *every_one(lambda t: sel(has(t, 'liquid_color', 'red'), shake(t, 2)), 'ts', **TUBE)),
    'H24': tree(*close_all(), *every_one(lambda t: sel(seq(has(t, 'liquid_color', 'red'), shake(t, 3)),
                                                       seq(not_(has(t, 'liquid_color', 'red')), shake(t, 1))), 'ts', **TUBE),
                foam(), *every_one(lambda t: put(t, 'F'), 'open2', **OPEN), the_box(), *every_one(lambda c: put(c, 'B'), 'left', **FREE)),
    'H25': tree(*close_all()),
    'H26': tree(the_box(), *every_one(lambda c: put(c, 'B'), **FREE)),
    'H27': tree(*every_one(cap_on, 'open', **OPEN, **LEFT)),
    'H28': tree(foam(), *every_one(lambda t: put(t, 'F'), **TUBE)),
    'H29': tree(*every_one(lambda b: (one('c', **CUBE), put('c', b)), type='box')),
    'H30': tree(*every_one(lambda b: (one('c', **CUBE, **LEFT), put('c', b)), type='box', **LEFT)),
    'H31': tree(*[x for c in COLOURS[:8] for x in (all_(f'{c}Cubes', color=c, **CUBE),
                                                  loop(f'{c}Cubes', lambda x, c=c: (the_box(c, f'{c}Box'), put(x, f'{c}Box'))))]),
    'H32': tree(*every_one(lambda b: every_one(lambda c: put(c, b), 'two', limit=2, **CUBE), type='box')),
    'H33': tree(the_box(), *every_one(lambda x: not_white(x, put(x, 'B')), **CUBE),
                crate(), *every_one(lambda x: not_white(x, put(x, 'C')), 'ys', type='cuboid'),
                palette(), *every_one(lambda x: not_white(x, put(x, 'P')), 'ms', type='package', marked='True'),
                the_box('blue', 'U'), *every_one(lambda x: not_white(x, put(x, 'U')), 'ps', type='package', marked='False')),
    'H34': tree(all_('ms', type='package', marked='True'), sel(
        seq(count('ms', 2, 'at least'), palette(),
            *every_one(lambda x: put(x, 'P'), 'two', type='package', marked='True', position='frontmost', limit=2),
            the_box('blue', 'U'), *every_one(lambda x: put(x, 'U'), 'ps', type='package', marked='False')),
        seq(count('ms', 1), the_box(), one('m', type='package', marked='True'), put('m', 'B')), count('ms', 0)), *close_all()),
    'H35': tree(crate(), *every_one(lambda x: put(x, 'C'), 'rs', type='block', color='red'), all_('xs', type='block'),
                sel(seq(count('xs', 3, 'at least'), the_box('blue', 'U'), loop('xs', lambda x: sel(has(x, 'color', 'red'), put(x, 'U')))),
                    seq(count('xs', 2, 'at most'), palette(), loop('xs', lambda x: sel(has(x, 'color', 'red'), put(x, 'P')))))),
    'H36': tree(bowl(), *every_one(lambda x: pour(x, 'W'), type=MC), one('r', type=MC, liquid_color='red'), shake('r', 3),
                palette(), *every_one(lambda x: sel(has(x, 'liquid_color', 'red'), put(x, 'P')), 'ys', type=MC)),
}

TODAY = {
    'H1': tree(all_('ls', limit=2, **CUBE, **LEFT), all_('rs', limit=2, **CUBE, **RIGHT_), left_crate(), right_crate(),
               loop('ls', lambda x: put(x, 'R')), loop('rs', lambda x: put(x, 'L'))),
    'H2': tree(right_crate(), *every_one(lambda x: put(x, 'R'), limit=5, **CUBE, **RIGHT_)),
    'H3': tree(left_crate(), right_crate(), *[pick(f'c{k}', k, **CUBE, **LEFT) for k in range(1, 7)],
               *[put(f'c{k}', 'L' if k % 2 else 'R') for k in range(1, 7)]),
    'H4': tree(left_crate(), *every_one(lambda x: put(x, 'L'), limit=3, **CUBE)),
    'H5': tree(crate(), *every_one(lambda x: put(x, 'C'), limit=2, color='red', **CUBE)),
    'H6': tree(crate(), *every_one(lambda x: put(x, 'C'), color='green', **CUBE)),
    'H7': tree(crate(), *every_one(lambda x: put(x, 'C'), 'rs', color='red', limit=2, **CUBE),
               *every_one(lambda x: put(x, 'C'), 'bs', color='blue', limit=1, **CUBE),
               *every_one(lambda x: put(x, 'C'), 'gs', color='green', limit=3, **CUBE)),
    'H8': tree(crate(), *[pick(f'x{k}', k, color='green', **CUBE, **LEFT) for k in (2, 3, 4)], *[put(f'x{k}', 'C') for k in (2, 3, 4)]),
    'H9': tree(the_box(), *every_one(lambda x: put(x, 'B'), limit=3, **CUBE, **LEFT)),
    'H10': tree(crate(), pick('x', 7, **LEFT), put('x', 'C')),
    'H11': tree(crate(), *[pick(f'o{k}', k, **LEFT) for k in (7, 8, 9)], *[put(f'o{k}', 'C') for k in (7, 8, 9)]),
    'H12': tree(the_box(), the_box('blue', 'U'), *[pick(f'c{k}', k, **CUBE, **LEFT) for k in range(1, 6)],
                *[put(f'c{k}', 'B' if k < 4 else 'U') for k in range(1, 6)]),
    'H13': tree(pick('r', 2, type=MC, **LEFT), pick('k', 5, type=MC, **LEFT), pick('g', 1, type=MC, **LEFT), bowl(),
                pour('r', 'k'), pour('k', 'g'), pour('g', 'W')),
    'H14': tree(pick('r', 2, type=MC, **LEFT), pick('k', 5, type=MC, **LEFT), one('h', type='cup'),
                pour('r', 'h'), pour('k', 'r'), pour('h', 'k')),
    'H15': tree(*[pick(f'c{k}', k, type=MC, **LEFT) for k in range(1, 6)], *[pour(f'c{k}', f'c{k + 1}') for k in range(1, 5)]),
    'H16': tree(bowl(), *[pick(f'c{k}', k, type=MC, **LEFT) for k in range(1, 6)],
                pour('c1', 'W'), pour('c2', 'c1'), pour('c4', 'c3'), pour('c5', 'c4')),
    'H17': tree(pick('e1', 1, **EMPTY), pick('e2', 2, **EMPTY), pick('f1', 1, **FULL), pick('f2', 2, **FULL), pour('f1', 'e1'), pour('f2', 'e2')),
    'H18': tree(*[pick(f'r{k}', k, type=MC, liquid_color='red', **LEFT) for k in (1, 2, 3)], pour('r2', 'r1'), pour('r3', 'r1')),
    'H19': tree(bowl(), *every_one(lambda x: pour(x, 'W'), **FULL)),
    'H20': tree(bowl(), pick('e1', 1, **EMPTY), pick('e2', 2, **EMPTY), *every_one(lambda x: pour(x, 'W'), limit=2, **FULL, **LEFT),
                shake('e1', 2), shake('e2', 2)),
    'H21': tree(pick('s1', 1, **SHUT), pick('s2', 2, **SHUT), *every_one(lambda t: (*cap_on(t), shake(t, 2)), 'open', **OPEN), foam(),
                put('s1', 'F'), put('s2', 'F')),
    'H22': tree(*close_all(), *[x for k in range(1, 5) for x in (pick(f't{k}', k, **TUBE, **LEFT), shake(f't{k}', k))]),
    'H23': tree(*every_one(lambda t: (close_if_open(t), shake(t, 2)), limit=3, **TUBE, **RIGHT_)),
    'H24': tree(all_('open', **OPEN), loop('open', cap_on), *every_one(lambda t: shake(t, 3), 'rs', liquid_color='red', **TUBE),
                *[x for c in ('blue', 'yellow') for x in every_one(lambda t: shake(t, 1), f'{c}List', liquid_color=c, **TUBE)],
                foam(), loop('open', lambda t: put(t, 'F')), the_box(), *every_one(lambda c: put(c, 'B'), 'left', limit=2, **FREE)),
    'H25': tree(all_('caps', **FREE), sel(seq(count('caps', 3, 'at least'), *close_all()), count('caps', 2, 'at most'))),
    'H26': tree(the_box(), *every_one(lambda c: put(c, 'B'), limit=2, **FREE)),
    'H27': tree(*every_one(cap_on, 'open', limit=3, **OPEN, **LEFT)),
    'H28': tree(foam(), *every_one(lambda t: put(t, 'F'), 'os', limit=2, **OPEN), *every_one(lambda t: put(t, 'F'), 'ss', limit=1, **SHUT)),
    'H29': tree(*[pick(f'c{k}', k, **CUBE, **LEFT) for k in (1, 2, 3)], *[pick(f'b{k}', k, type='box', **LEFT) for k in (1, 2, 3)],
                *[put(f'c{k}', f'b{k}') for k in (1, 2, 3)]),
    'H30': tree(*[pick(f'c{k}', k, **CUBE, **LEFT) for k in range(1, 9)], *[pick(f'b{k}', k, type='box', **LEFT) for k in (1, 2, 3)],
                *[put(f'c{k}', f'b{(k - 1) % 3 + 1}') for k in range(1, 9)]),
    'H31': tree(crate(), *[x for c in ('red', 'blue', 'green') for x in (
        the_box(c, f'{c}Box'), *every_one(lambda x, c=c: put(x, f'{c}Box'), f'{c}List', color=c, **CUBE))],
                *every_one(lambda x: put(x, 'C'), 'ys', color='yellow', **CUBE), *every_one(lambda x: put(x, 'C'), 'ws', color='white', **CUBE)),
    'H32': tree(*[pick(f'c{k}', k, **CUBE, **LEFT) for k in range(1, 7)], *[pick(f'b{k}', k, type='box', **LEFT) for k in (1, 2, 3)],
                *[put(f'c{k}', f'b{(k + 1) // 2}') for k in range(1, 7)]),
    'H33': tree(the_box(), crate(), palette(), the_box('blue', 'U'),
                *every_one(lambda x: put(x, 'B'), 'xs', color='red', **CUBE), *every_one(lambda x: put(x, 'C'), 'ys', type='cuboid', color='red'),
                *every_one(lambda x: put(x, 'P'), 'ms', type='package', marked='True', color='brown'),
                *every_one(lambda x: put(x, 'U'), 'ps', type='package', marked='False', color='brown')),
    'H34': tree(palette(), the_box('blue', 'U'), all_('two', type='package', marked='True', position='frontmost', limit=2),
                one('third', type='package', marked='True', position='backmost'), put('third', 'U'), loop('two', lambda x: put(x, 'P')),
                *every_one(lambda x: put(x, 'U'), 'ps', type='package', marked='False'), *close_all()),
    'H35': tree(crate(), *every_one(lambda x: put(x, 'C'), 'rs', type='block', color='red'), palette(),
                *[x for c in ('white', 'green') for x in every_one(lambda x: put(x, 'P'), f'{c}List', type='block', color=c)]),
    'H36': tree(one('r', type=MC, liquid_color='red'), one('k', type=MC, liquid_color='black'), one('g', type=MC, liquid_color='green'),
                bowl(), *every_one(lambda x: pour(x, 'W'), type=MC), shake('r', 3), palette(), put('k', 'P'), put('g', 'P')),
}
