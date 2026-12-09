"""What every world shares: how an object is built from a scene, how objects are found and
ordered, and the physical rules that refuse an action.

The mock world (modules/mock_world.py) and the Unity world (modules/unity_world.py) both
call these functions, so they find the same objects in the same order and refuse the same
actions with the same sentences. The rules follow prompts/shared/generic_actions.txt and
prompts/shared/physical_facts.txt, and where Unity is stricter, the Unity simulation.
"""

import config
from modules import ontology
from modules.world import Outcome, WorldObject

_MISSING = object()   # a property no object has never matches

# --- Rule tables ----------------------------------------------------------------

# Containers that can pour and can be poured into. Test tubes can do neither in the
# Unity simulation. From ontology/ontology.json: the types with the disposition
# pour_container.
POUR_CONTAINERS = tuple(ontology.types_with('pour_container'))

# Which cap or lid type closes which object types. From ontology/ontology.json: the
# relation fits.
CAPS_FIT = {}                         # closure type -> the container types it closes
for fact in ontology.load()['relations']['fits']['facts']:
    CAPS_FIT[fact['closure']] = CAPS_FIT.get(fact['closure'], ()) + (fact['container'],)

# How each position orders the objects. The second key makes a tie always the same.
ORDERS = {
    None: lambda o: (o.position['y'], o.position['x']),
    'leftmost': lambda o: (o.position['y'], o.position['x']),
    'rightmost': lambda o: (-o.position['y'], o.position['x']),
    'backmost': lambda o: (o.position['x'], o.position['y']),
    'frontmost': lambda o: (-o.position['x'], o.position['y']),
}

# Each action's rules, checked in order: (test, reason when the test fails). A test gets
# the world (anything with an ``objects`` list) and the action's arguments; the reason is
# formatted with the arguments, or is a function of the world and the arguments.
PLACE_RULES = [
    (lambda w, obj, location: obj.graspable,
     '{obj} is fixed and cannot be grasped'),
    (lambda w, obj, location: not location.graspable,
     '{location} is not a place to put things'),
    (lambda w, obj, location: obj.id != location.id,
     '{obj} cannot be placed on itself'),
    (lambda w, obj, location: closed_by_cap(w.objects, obj.id) is None,
     lambda w, obj, location: f'{obj.id} closes {closed_by_cap(w.objects, obj.id)} and '
                              f'cannot be moved on its own'),
]

POUR_RULES = [
    (lambda w, source, target: source.graspable,
     '{source} is fixed and cannot be grasped'),
    (lambda w, source, target: source.holds_liquid,
     '{source} holds no liquid'),
    (lambda w, source, target: not source.closed,
     '{source} is closed and cannot be poured from'),
    (lambda w, source, target: source.id != target.id,
     '{source} cannot be poured into itself'),
    (lambda w, source, target: source.type in POUR_CONTAINERS,
     '{source} cannot pour'),
    (lambda w, source, target: target.type in POUR_CONTAINERS,
     '{target} cannot be poured into'),
    (lambda w, source, target: not target.closed,
     '{target} is closed; nothing can be poured into a closed container'),
]

SHAKE_RULES = [
    (lambda w, obj, times: obj.graspable,
     '{obj} is fixed and cannot be grasped'),
    (lambda w, obj, times: isinstance(times, int) and not isinstance(times, bool) and times >= 1,
     '{obj} cannot be shaken {times} times; times must be a whole number of 1 or more'),
]

CLOSE_RULES = [
    (lambda w, obj, closing_obj: obj.type in CAPS_FIT.get(closing_obj.type, ()),
     '{closing_obj} is not a cap or lid that fits {obj}'),
    (lambda w, obj, closing_obj: closing_obj.graspable,
     '{closing_obj} is fixed and cannot be grasped'),
    (lambda w, obj, closing_obj: not obj.closed,
     '{obj} is already closed'),
    (lambda w, obj, closing_obj: closed_by_cap(w.objects, closing_obj.id) is None,
     '{closing_obj} already closes another container; one cap closes one container'),
]

RULES = {'Place': PLACE_RULES, 'Pour': POUR_RULES, 'Shake': SHAKE_RULES,
         'Close': CLOSE_RULES}


def closed_by_cap(objects, cap_id):
    """The id of the container this cap closes, or None. A cap's place is recorded only in
    the container's closed_by: a cap is not in or on a location, so its `on` says nothing
    about it (SIM_PROTOCOL.md)."""
    for obj in objects:
        closed_by = obj['closed_by'] if isinstance(obj, dict) else obj.closed_by
        if closed_by == cap_id:
            return obj['id'] if isinstance(obj, dict) else obj.id
    return None


# --- Building objects -------------------------------------------------------------

def from_scene_object(scene_object):
    """The WorldObject of one SceneObject, mapped as the judge prompt describes."""
    words = scene_object.name.split()
    return WorldObject(
        id=scene_object.id,
        type=' '.join(word for word in words if word != 'marked'),
        color=scene_object.color.lower(),
        liquid_color=scene_object.liquid_color.lower() if scene_object.holds_liquid else '',
        graspable=not scene_object.is_location,
        holds_liquid=scene_object.holds_liquid,
        closed=False,
        marked='marked' in words,
        position=dict(scene_object.position),
    )


# --- Finding objects ----------------------------------------------------------------

def colour_matches(wanted, actual):
    """True when the colours are equal, or actual ends with wanted as a whole word."""
    wanted, actual = wanted.lower(), actual.lower()
    return wanted == actual or (bool(wanted) and actual.endswith(' ' + wanted))


def matches(obj, properties):
    """Colours match loosely (see colour_matches); a type matches its own name and every
    class above it in the ontology (ontology.is_a); an area matches the object's cell and
    every area that cell lies in (ontology.is_in); everything else must be equal."""
    for name, value in properties.items():
        actual = getattr(obj, name, _MISSING)
        if actual is _MISSING:
            return False
        if name in config.PERCEPTION_COLOR_PROPERTIES:
            if not colour_matches(value, actual):
                return False
        elif name == 'type':
            if not ontology.is_a(actual, value):
                return False
        elif name == 'area':
            if not ontology.is_in(actual, value):
                return False
        elif actual != value:
            return False
    return True


def perceive(objects, properties, position=None):
    """The objects that have all these properties, in the order of ORDERS[position]."""
    found = [o for o in objects if matches(o, properties)]
    return sorted(found, key=ORDERS[position])


# --- Refusing actions ---------------------------------------------------------------

def resolve(world, arguments):
    """The action's arguments with every WorldObject replaced by the world's own object.

    Returns (resolved, outcome): outcome is a refusal when an object is not on the table,
    otherwise None.
    """
    resolved = {}
    for name, value in arguments.items():
        if isinstance(value, WorldObject):
            own = next((o for o in world.objects if o.id == value.id), None)
            if own is None:
                return resolved, Outcome(action_happened=False,
                                         reason=f'{value.id} is not on the table')
            value = own
        resolved[name] = value
    return resolved, None


def refusal(world, action, resolved):
    """The Outcome that refuses this action, by the first rule it breaks; None if none."""
    for test, reason in RULES[action]:
        if not test(world, **resolved):
            text = reason(world, **resolved) if callable(reason) else reason.format(**resolved)
            return Outcome(action_happened=False, reason=text)
    return None


def event_arguments(arguments):
    """An action's arguments as an event records them: objects by their id."""
    return {name: value.id if isinstance(value, WorldObject) else value
            for name, value in arguments.items()}
