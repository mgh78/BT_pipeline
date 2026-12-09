"""Load the pipeline's ontology (ontology/ontology.json) and answer questions about it.

Standard library only, and no import of config: config itself reads its type lists from
here. Everything that needs to know what objects are, what they can do, or what an action
needs goes through this module:

    is_a(t, x)                  does an object of type t match a request for x?
    concrete_types()            every type perception may report
    is_graspable(t)             the disposition graspable; without it a type is fixed
    has_disposition(t, name)    graspable, pour_container, closable (inherited down)
    applies(property, t)        does the property apply to type t? (applies_to)
    types_where(property)       the types a property applies to
    fits(closure_t, container_t)
    refusal(action, **args)     the first precondition the action breaks, or None
    disposition_properties()    the properties a tree may use that are derived from a disposition
    expand(text)                fill [[any: …]] / [[all: …]] with the matching types
    areas()                     the area names a tree may use (locations, without the root)
    area_of(position)           the cell a position {'x', 'y'} lies in
    is_in(area, other)          does area lie in other? (directly or through other areas)
    perception_type_text()      prompts/shared/object_types.txt
    locations_text()            prompts/shared/locations.txt
    generic_actions_text()      prompts/shared/generic_actions.txt
    physical_facts_text()       prompts/shared/physical_facts.txt
    actions_text()              every action with its rules as text (not used by a prompt)

The four prompt parts are generated files: after changing ontology.json run
    python -m modules.ontology --write
tests/test_ontology.py fails while one of them is out of date.
"""
import json
import re
import sys
import textwrap
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ONTOLOGY_FILE = REPO / 'ontology' / 'ontology.json'
OBJECT_TYPES_PROMPT = REPO / 'prompts' / 'shared' / 'object_types.txt'
LOCATIONS_PROMPT = REPO / 'prompts' / 'shared' / 'locations.txt'
GENERIC_ACTIONS_PROMPT = REPO / 'prompts' / 'shared' / 'generic_actions.txt'
PHYSICAL_FACTS_PROMPT = REPO / 'prompts' / 'shared' / 'physical_facts.txt'
PLACEHOLDER = re.compile(r'\[\[(any|all):\s*([^\]]+?)\s*\]\]')
WIDTH = 88                                   # the line width of the other prompt files
ROOT = 'object'
AREA_ROOT = 'table'
CHECKS = ('is_a', 'different', 'property', 'disposition', 'lacks_disposition', 'fits',
          'whole_number_at_least')


class OntologyError(ValueError):
    pass


# --- Loading and checking the file ----------------------------------------------------

@lru_cache(maxsize=None)
def load(path=ONTOLOGY_FILE):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    nodes = {}                                   # name -> {parent, kind, description, dispositions}

    def walk(node, parent):
        name = node['_name']
        if name in nodes:
            raise OntologyError(f'{name!r} appears twice in the taxonomy')
        if node.get('kind') not in ('class', 'type'):
            raise OntologyError(f'{name!r}: kind must be "class" or "type"')
        nodes[name] = {'parent': parent, 'kind': node['kind'],
                       'description': node.get('description', ''),
                       'dispositions': list(node.get('dispositions', []))}
        for child in node.get('children', []):
            walk(child, name)

    walk(data['taxonomy'], None)
    if data['taxonomy']['_name'] != ROOT:
        raise OntologyError(f'the taxonomy must start at {ROOT!r}')

    dispositions = {k: v for k, v in data['dispositions'].items() if not k.startswith('_')}
    properties = {k: v for k, v in data['properties'].items() if not k.startswith('_')}
    relations = {k: v for k, v in data['relations'].items() if not k.startswith('_')}
    actions = {k: v for k, v in data['actions'].items() if not k.startswith('_')}
    onto = {'nodes': nodes, 'dispositions': dispositions, 'properties': properties,
            'relations': relations, 'actions': actions,
            'actions_intro': data['actions'].get('_intro', ''),
            'dispositions_use': data['dispositions'].get('_use', ''),
            'locations': {k: v for k, v in data['locations'].items() if not k.startswith('_')}}
    _validate(onto)
    return onto


def _ancestors(nodes, name):
    while name is not None:
        yield name
        name = nodes[name]['parent']


def _validate(onto):
    nodes, caps = onto['nodes'], onto['dispositions']
    for name in (*nodes, *caps):
        words = name.split()
        if 'and' in words or 'or' in words or words[0] == 'not':
            raise OntologyError(f'{name!r}: a name may not hold the words "and" or "or" or '
                                f'start with "not", because placeholders use them')
    for name in set(nodes) & set(caps):
        raise OntologyError(f'{name!r} is both a taxonomy node and a disposition')
    _validate_locations(onto['locations'], set(nodes) | set(caps))
    for name, node in nodes.items():
        for cap in node['dispositions']:
            if cap not in caps:
                raise OntologyError(f'{name!r}: unknown disposition {cap!r}')
        if node['kind'] == 'class' and not any(nodes[c]['kind'] == 'type' for c in nodes
                     if name in _ancestors(nodes, c)):
            raise OntologyError(f'class {name!r} has no type below it')
    types = [n for n, v in nodes.items() if v['kind'] == 'type']
    for prop, spec in onto['properties'].items():
        if 'applies_to' not in spec:
            raise OntologyError(f'property {prop!r} has no applies_to')
        for entry in spec['applies_to']:
            if entry in nodes and entry in caps:
                raise OntologyError(f'{prop!r}: applies_to {entry!r} is both a taxonomy node '
                                    f'and a disposition')
            if entry not in nodes and entry not in caps:
                raise OntologyError(f'{prop!r}: applies_to {entry!r} is neither a taxonomy '
                                    f'node nor a disposition')
        if 'default' not in spec and not all(_applies(nodes, spec, t) for t in types):
            raise OntologyError(f'property {prop!r} does not apply to every type and has '
                                f'no default')
    for fact in onto['relations']['fits']['facts']:
        c, t = fact['closure'], fact['container']
        if nodes.get(c, {}).get('kind') != 'type' or not _is_a(nodes, c, 'closure'):
            raise OntologyError(f'fits: {c!r} is not a closure type')
        if nodes.get(t, {}).get('kind') != 'type' or 'closable' not in _caps(nodes, t):
            raise OntologyError(f'fits: {t!r} is not a closable type')
    for action, spec in onto['actions'].items():
        args = set(spec['arguments'])
        for pre in spec['preconditions']:
            check = [k for k in pre if k in CHECKS]
            if len(check) != 1 or 'refusal' not in pre:
                raise OntologyError(f'{action}: each precondition needs one check and a refusal')
            body = pre[check[0]]
            used = set(body) if check[0] == 'different' else {
                body[k] for k in ('arg', 'closure', 'container') if k in body}
            if not used <= args:
                raise OntologyError(f'{action}: unknown argument in {pre}')
            if check[0] == 'is_a' and body['class'] not in nodes:
                raise OntologyError(f'{action}: unknown class {body["class"]!r}')
            if check[0] == 'property' and body['name'] not in onto['properties']:
                raise OntologyError(f'{action}: unknown property {body["name"]!r}')
            if check[0] in ('disposition', 'lacks_disposition') and body['name'] not in caps:
                raise OntologyError(f'{action}: unknown disposition {body["name"]!r}')
    for prop, spec in onto['properties'].items():
        if 'disposition' in spec and spec['disposition'] not in caps:
            raise OntologyError(f'property {prop!r}: unknown disposition {spec["disposition"]!r}')
    for action, spec in onto['actions'].items():
        if not spec.get('prompt'):
            raise OntologyError(f'{action}: no prompt sentence')
    derived = [p for p, spec in onto['properties'].items() if 'disposition' in spec]
    use = onto['dispositions_use']
    if derived and '{names}' not in use:
        raise OntologyError('dispositions._use must say {names}')
    for name in re.findall(r'type="([^"]+)"', use):
        if name not in nodes:
            raise OntologyError(f'dispositions._use: unknown type {name!r}')
    for prop in re.findall(r'(\w+)="True"', use):
        if prop not in derived:
            raise OntologyError(f'dispositions._use: {prop!r} is not a disposition property')
    for where, text in _texts(onto):
        for word, expr in PLACEHOLDER.findall(text):
            try:
                selected = _select(nodes, caps, expr)
            except OntologyError as error:
                raise OntologyError(f'{where}: [[{word}: {expr}]]: {error}') from None
            if not selected:
                raise OntologyError(f'{where}: [[{word}: {expr}]] matches no type')


def _validate_locations(loc, taken):
    """The location layer: three names per direction, sorted lines, every cell once, and
    every group holding exactly the cells of its row or column."""
    areas = loc['areas']
    for direction in ('rows', 'columns'):
        spec = loc[direction]
        if len(spec['names']) != 3 or len(spec['lines']) != 2 or \
                not spec['lines'][0] < spec['lines'][1]:
            raise OntologyError(f'locations.{direction}: needs three names and two lines in '
                                f'increasing order')
    rows, cols = loc['rows']['names'], loc['columns']['names']
    if AREA_ROOT not in areas or areas[AREA_ROOT]['is_in']:
        raise OntologyError(f'locations: the root {AREA_ROOT!r} must exist and lie in nothing')
    cells = {}
    for name, spec in areas.items():
        if name in taken:
            raise OntologyError(f'area {name!r} is also a taxonomy node or a disposition')
        for parent in spec['is_in']:
            if parent not in areas:
                raise OntologyError(f'area {name!r}: is_in unknown area {parent!r}')
        if name != AREA_ROOT and not spec['is_in']:
            raise OntologyError(f'area {name!r} lies in no area')
        if spec.get('row') not in (None, *rows) or spec.get('column') not in (None, *cols):
            raise OntologyError(f'area {name!r}: unknown row or column')
        if 'row' in spec and 'column' in spec:
            cells[(spec['row'], spec['column'])] = name
        elif name != AREA_ROOT and 'row' not in spec and 'column' not in spec:
            raise OntologyError(f'area {name!r} has neither a row nor a column')
    if len(cells) != 9 or sum(1 for s in areas.values() if 'row' in s and 'column' in s) != 9:
        raise OntologyError('locations: every row and column must make exactly one cell')
    for name, spec in areas.items():
        if ('row' in spec) == ('column' in spec):
            continue                                   # a cell, or the root
        key, value = ('row', spec['row']) if 'row' in spec else ('column', spec['column'])
        for cell_spec_name, cell_spec in areas.items():
            if 'row' in cell_spec and 'column' in cell_spec:
                inside = _area_in(areas, cell_spec_name, name)
                if inside != (cell_spec[key] == value):
                    raise OntologyError(f'area {name!r} must hold exactly the cells with '
                                        f'{key} {value!r}; check {cell_spec_name!r}')


def _area_in(areas, area, other):
    """True when area is other or lies in it through is_in."""
    todo, seen = [area], set()
    while todo:
        a = todo.pop()
        if a == other:
            return True
        if a not in seen:
            seen.add(a)
            todo.extend(areas[a]['is_in'])
    return False


def _texts(onto):
    """Every text that may hold a placeholder, with where it is (for error messages)."""
    yield 'actions._intro', onto['actions_intro']
    yield 'dispositions._use', onto['dispositions_use']
    for prop, spec in onto['properties'].items():
        if 'prompt' in spec:
            yield f'property {prop}', spec['prompt']
    for action, spec in onto['actions'].items():
        yield f'{action}.prompt', spec.get('prompt', '')
        for rule in (*spec['preconditions'], *spec.get('effects', [])):
            if 'fact' in rule:
                yield f'{action} fact', rule['fact']


def _select(nodes, caps, expr):
    """The concrete types, in taxonomy order, that match a placeholder expression.

    expr: conditions joined with ' or '; a condition: terms joined with ' and '; a term:
    a taxonomy node or a disposition, optionally after 'not'. Refuses unknown names.
    """
    types = [n for n, v in nodes.items() if v['kind'] == 'type']

    def term_holds(t, term):
        words = term.split()
        negate = words[0] == 'not'
        name = ' '.join(words[1:] if negate else words)
        if name not in nodes and name not in caps:
            raise OntologyError(f'{name!r} is neither a taxonomy node nor a disposition')
        holds = _is_a(nodes, t, name) if name in nodes else name in _caps(nodes, t)
        return holds != negate

    conditions = [[term.strip() for term in cond.split(' and ')] for cond in expr.split(' or ')]
    return [t for t in types if any(all(term_holds(t, term) for term in cond)
                                    for cond in conditions)]


def _is_a(nodes, t, x):
    return t in nodes and x in nodes and x in _ancestors(nodes, t)


def _caps(nodes, t):
    return {c for a in _ancestors(nodes, t) for c in nodes[a]['dispositions']}


def _applies(nodes, spec, t):
    return any(_is_a(nodes, t, e) or e in _caps(nodes, t) for e in spec['applies_to'])


# --- Questions about types ------------------------------------------------------------

def is_a(t, x):
    """True when type t is x or lies below x. Unknown names are never a match."""
    return _is_a(load()['nodes'], t, x)


def known(name):
    return name in load()['nodes']


def concrete_types():
    return [n for n, v in load()['nodes'].items() if v['kind'] == 'type']


def classes():
    return [n for n, v in load()['nodes'].items() if v['kind'] == 'class']


def children(name):
    return [n for n, v in load()['nodes'].items() if v['parent'] == name]


def is_graspable(t):
    return has_disposition(t, 'graspable')


def dispositions(t):
    return _caps(load()['nodes'], t) if known(t) else set()


def has_disposition(t, name):
    return name in dispositions(t)


def types_with(disposition):
    return [t for t in concrete_types() if has_disposition(t, disposition)]


def applies(prop, t):
    """True when property prop applies to type t: t is_a one of its applies_to nodes or
    has one of its applies_to dispositions. Elsewhere it always has its default."""
    onto = load()
    return known(t) and _applies(onto['nodes'], onto['properties'][prop], t)


def types_where(prop):
    """The concrete types property prop applies to, in taxonomy order."""
    return [t for t in concrete_types() if applies(prop, t)]


def disposition_properties():
    """The properties a tree may use that are derived from a disposition (pour_container,
    closable). graspable is not among them: perception reports it for every object."""
    return [p for p, spec in load()['properties'].items() if 'disposition' in spec]


def areas():
    """The area names a tree may use: every area of locations except the root."""
    return [a for a in load()['locations']['areas'] if a != AREA_ROOT]


def _third(value, spec):
    """The row or column name of a value; a value exactly on a line is the middle name."""
    low, high = spec['lines']
    first, middle, last = spec['names']
    return first if value < low else last if value > high else middle


def area_of(position):
    """The cell a position lies in, e.g. 'front left'; None without a position."""
    if not position or 'x' not in position or 'y' not in position:
        return None
    loc = load()['locations']
    row = _third(position[loc['rows']['axis']], loc['rows'])
    col = _third(position[loc['columns']['axis']], loc['columns'])
    return next(name for name, spec in loc['areas'].items()
                if spec.get('row') == row and spec.get('column') == col)


def is_in(area, other):
    """True when area is other or lies in it, directly or through other areas.
    Unknown names are never a match."""
    found = load()['locations']['areas']
    return area in found and other in found and _area_in(found, area, other)


def expand(text):
    """Replace every [[any: X]] / [[all: X]] with the types that match X."""
    onto = load()

    def fill(match):
        word = 'or' if match.group(1) == 'any' else 'and'
        return _names(_select(onto['nodes'], onto['dispositions'], match.group(2)), word)

    return PLACEHOLDER.sub(fill, text)


def fits(closure_type, container_type):
    return any(is_a(closure_type, f['closure']) and is_a(container_type, f['container'])
               for f in load()['relations']['fits']['facts'])


def static_properties():
    return [n for n, p in load()['properties'].items() if p['change'] == 'static']


# --- Checking an action ---------------------------------------------------------------

def _value(obj, name):
    return obj[name] if isinstance(obj, dict) else getattr(obj, name)


def _id_or_value(value):
    if isinstance(value, (int, float, str)) or value is None:
        return value
    return _value(value, 'id')


def _holds(pre, args):
    if 'is_a' in pre:
        b = pre['is_a']
        return is_a(_value(args[b['arg']], 'type'), b['class'])
    if 'different' in pre:
        a, b = pre['different']
        return _value(args[a], 'id') != _value(args[b], 'id')
    if 'property' in pre:
        b = pre['property']
        return _value(args[b['arg']], b['name']) == b['equals']
    if 'disposition' in pre:
        b = pre['disposition']
        return has_disposition(_value(args[b['arg']], 'type'), b['name'])
    if 'lacks_disposition' in pre:
        b = pre['lacks_disposition']
        return not has_disposition(_value(args[b['arg']], 'type'), b['name'])
    if 'fits' in pre:
        b = pre['fits']
        return fits(_value(args[b['closure']], 'type'), _value(args[b['container']], 'type'))
    if 'whole_number_at_least' in pre:
        b = pre['whole_number_at_least']
        v = args[b['arg']]
        return isinstance(v, int) and not isinstance(v, bool) and v >= b['min']
    raise OntologyError(f'unknown precondition {pre}')


def refusal(action, **args):
    """The refusal sentence of the first precondition this action breaks, or None.

    Arguments are objects with the perception properties as attributes (WorldObject) or
    dicts with the same keys, plus plain values such as times.
    """
    for pre in load()['actions'][action]['preconditions']:
        if not _holds(pre, args):
            return pre['refusal'].format(**{k: _id_or_value(v) for k, v in args.items()})
    return None


# --- Prompt text ----------------------------------------------------------------------

def _names(items, word='and'):
    items = list(items)
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + f' {word} ' + items[-1]


def perception_type_text():
    """The type and graspable lines of the perception prompt, generated from the taxonomy,
    and which objects the other properties apply to.

    This is the text of prompts/shared/object_types.txt, which perception.txt includes.
    """
    nodes, lines = load()['nodes'], []

    def shown(name):
        desc = nodes[name]['description']
        return f'{name} ({desc})' if desc else name

    def walk(name, depth):
        kids, pad = children(name), '  ' * depth
        if kids and all(not children(k) for k in kids):
            lines.extend(textwrap.wrap(f'{shown(name)}: {", ".join(shown(k) for k in kids)}',
                                       WIDTH, initial_indent=pad, subsequent_indent=pad + '    '))
            return
        lines.extend(textwrap.wrap(shown(name) + (':' if kids else ''), WIDTH,
                                   initial_indent=pad, subsequent_indent=pad + '    '))
        for k in kids:
            walk(k, depth + 1)

    def bullet(text):
        return textwrap.wrap(text, WIDTH, initial_indent='- ', subsequent_indent='  ')

    def para(text):
        return textwrap.wrap(text, WIDTH, initial_indent='  ', subsequent_indent='  ')

    for top in children(ROOT):
        walk(top, 2)
    cls = _names(c for c in classes() if c != ROOT)
    grasp = _names(n for n in children(ROOT) if 'graspable' in nodes[n]['dispositions'])
    fixed = _names(n for n in children(ROOT) if 'graspable' not in dispositions(n))

    groups = {}                              # the covered types -> the properties
    for prop in load()['properties']:
        covered = tuple(types_where(prop))
        if covered != tuple(concrete_types()):
            groups.setdefault(covered, []).append(prop)
    some, order = [], concrete_types()
    for covered, props in sorted(groups.items(), key=lambda g: order.index(g[0][0])):
        defaults = ', '.join(_shown_value(load()['properties'][p]['default']) for p in props)
        some.extend(textwrap.wrap(f'{", ".join(props)}: only {_names(covered)} '
                                  f'(default {defaults})', WIDTH,
                                  initial_indent='    ', subsequent_indent='        '))
    return '\n'.join([
        *bullet('type: what the object is. Types form a hierarchy: each type belongs to every '
                'class above it, and a find node with a type finds objects of that type and '
                'of every type below it.'),
        *lines,
        *para(f'The classes ({cls}) only group types: perception never reports them as an '
              "object's type, but a find node may ask for one. Use the most specific name "
              'that means what the user said, and only names from this list.'),
        *bullet(f'graspable: True for objects the robot can pick up: every {grasp}. False '
                f'for every {fixed}: these are fixed in place and are places to put things.'),
        *[line for prop in disposition_properties()
          for line in bullet(f'{prop}: {expand(load()["properties"][prop]["prompt"])}')],
        *para(expand(load()['dispositions_use'].replace(
            '{names}', _names(disposition_properties())).strip())),
        *bullet('Some properties only apply to some objects. For every other object they '
                'are always their default:'),
        *some,
    ])


def locations_text():
    """prompts/shared/locations.txt: the area property, generated from locations.
    perception.txt includes it."""
    loc = load()['locations']
    found = loc['areas']
    cells = [a for a, s in found.items() if 'row' in s and 'column' in s]
    groups = [a for a, s in found.items() if a != AREA_ROOT and ('row' in s) != ('column' in s)]
    example = groups[0]
    inside = [c for c in cells if _area_in(found, c, example)]
    rows, cols = loc['rows'], loc['columns']

    def line(spec, i):
        return f'{spec["axis"]} {"<" if i == 0 else ">"} {spec["lines"][0 if i == 0 else 1]:g}'

    return '\n'.join(textwrap.wrap(
        f'- area: where the object stands on the table. {loc["view"]} The table is split '
        f'into thirds each way, which gives nine areas: {", ".join(cells)}. '
        f'{_names(groups)} are areas too: each holds '
        f'the three areas along that side, so area="{example}" finds objects in '
        f'{_names(inside)}. An object\'s area changes when it is moved. Use area for a '
        f'part of the table ("on the {cols["names"][0]} side", "in the {rows["names"][2]} '
        f'of the table"), and position to compare objects with each other ("the cube on '
        f'the {cols["names"][0]}", "the {cols["names"][0]}most cube"). In the robot\'s '
        f'coordinates (metres): '
        f'{cols["names"][0]} is {line(cols, 0)}, {cols["names"][2]} is {line(cols, 2)}, '
        f'{rows["names"][0]} is {line(rows, 0)} and {rows["names"][2]} is {line(rows, 2)}; '
        f'an object exactly on a line is in the {rows["names"][1]} or {cols["names"][1]} '
        f'third.',
        WIDTH, initial_indent='', subsequent_indent='  '))


def _shown_value(value):
    """A default as the prompt writes values: True/False, and "" for an empty text."""
    return str(value) if isinstance(value, bool) else json.dumps(value)


def _wrap_bullet(text):
    return textwrap.wrap(text, WIDTH, initial_indent='- ', subsequent_indent='  ')


def generic_actions_text():
    """prompts/shared/generic_actions.txt: what each action does and takes."""
    onto = load()
    lines = ['Actions', *textwrap.wrap(expand(onto['actions_intro']), WIDTH)]
    for name, spec in onto['actions'].items():
        args = ', '.join(('name', *spec['arguments']))
        lines.extend(_wrap_bullet(f'{name}({args}): {expand(spec["prompt"])}'))
    return '\n'.join(lines)


def physical_facts_text():
    """prompts/shared/physical_facts.txt: the facts of the action rules, in action order."""
    lines = ['Physical facts']
    for spec in load()['actions'].values():
        for rule in (*spec['preconditions'], *spec.get('effects', [])):
            if 'fact' in rule:
                lines.extend(_wrap_bullet(expand(rule['fact'])))
    return '\n'.join(lines)


GENERATED = {OBJECT_TYPES_PROMPT: perception_type_text,
             LOCATIONS_PROMPT: locations_text,
             GENERIC_ACTIONS_PROMPT: generic_actions_text,
             PHYSICAL_FACTS_PROMPT: physical_facts_text}


def generated_text(path):
    """The text a generated prompt file must hold."""
    return GENERATED[path]() + '\n'


def actions_text():
    """Every action with what its arguments must be and its rules, for a prompt."""
    out = ['Actions']
    for name, spec in load()['actions'].items():
        args = ', '.join(spec['arguments'])
        out.append(f'- {name}(name, {args}): {spec["description"]}.')
        for arg, kind in spec['arguments'].items():
            out.append(f'    {arg}: {kind}')
        for pre in spec['preconditions']:
            out.append('    refused with: ' + pre['refusal'].replace('{', '').replace('}', ''))
    caps = load()['dispositions']
    out.append('Dispositions:')
    for cap, spec in caps.items():
        out.append(f'- {cap} ({", ".join(types_with(cap))}): {spec["description"]}')
    return '\n'.join(out)


if __name__ == '__main__':
    # python -m modules.ontology           print the four generated prompt parts
    # python -m modules.ontology --write   write them to prompts/shared/
    load()
    for path in GENERATED:
        if '--write' in sys.argv:
            path.write_text(generated_text(path), encoding='utf-8')
            print(f'wrote {path.relative_to(REPO)}')
        else:
            print(f'===== {path.relative_to(REPO)}')
            print(generated_text(path))
