"""The Unity simulation as a world: the same interface as the mock world, carried out in Unity.

What an object is (type, colour, graspable, marked) comes from the scene files, built by
the same function the mock world uses. What changes (position, what it is on, its cap, its
liquid, whether it spilled) comes from Unity's ``state`` after every request. Finding and
ordering objects, and refusing an action that breaks a rule, use the same code as the mock
world (modules/world_rules.py): a refused action is never sent to Unity.

Every action blocks until Unity answers, which in arm mode can take minutes. The nodes
still return only SUCCESS or FAILURE.

The protocol is update/SIM_PROTOCOL.md; the connection is modules/unity_client.py.
"""

import copy
import math

import config
from core import logging_setup
from modules import world_rules
from modules.unity_client import UnityClient, UnityError
from modules.world import Outcome, World, apply_in_use

log = logging_setup.get_logger('unity_world')

PROTOCOL = 1
KNOWN_FAULTS = ('spill', 'disturbed')

# How each action's arguments are named in the protocol's `act` request.
ACT_FIELDS = {
    'Place': ('place', {'obj': 'obj', 'location': 'location'}),
    'Pour': ('pour', {'source': 'source', 'target': 'target'}),
    'Shake': ('shake', {'obj': 'obj', 'times': 'times'}),
    'Close': ('close', {'obj': 'obj', 'closing_obj': 'cap'}),
}


class UnityWorld(World):
    """The objects of one scene, kept in step with Unity's state."""

    def __init__(self, objects, client, mode, time_scale, scene_key):
        self.objects = list(objects)
        self.client = client
        self.mode = mode
        self.time_scale = time_scale
        self.scene_key = scene_key
        self.faults = []
        self._events = []

    @classmethod
    def from_scene(cls, scene, client=None, mode=None, time_scale=None):
        """Connect, check that Unity has this scene open, reset it, and read its state.

        Raises UnityError, with a sentence that says what to do, when Unity cannot be
        reached, has another scene open, speaks another protocol, lacks the mode, or its
        objects are not exactly this scene's objects.
        """
        client = client or UnityClient()
        mode = mode or config.UNITY_ACTION_MODE
        time_scale = config.UNITY_TIME_SCALE if time_scale is None else time_scale
        client.connect()
        try:
            hello = _ok(client.request('hello'), 'hello')
            if hello.get('protocol') != PROTOCOL:
                raise UnityError(f'Unity speaks protocol {hello.get("protocol")!r}, but the '
                                 f'pipeline speaks protocol {PROTOCOL}. Use the same '
                                 f'SIM_PROTOCOL.md on both sides.')
            if mode not in (hello.get('modes') or []):
                raise UnityError(f'Unity does not offer the {mode!r} mode (it offers '
                                 f'{", ".join(hello.get("modes") or []) or "none"}).')
            if hello.get('scene_key') != scene.number:
                raise UnityError(f'Unity has {hello.get("scene_key")} open, but this run is '
                                 f'for {scene.number}. Open {scene.number} in Unity and '
                                 f'press Play.')
            _ok(client.request('set_time_scale', value=float(time_scale)), 'set_time_scale')
            _ok(client.request('reset'), 'reset')
            state = _ok(client.request('state'), 'state')['objects']
            _check_objects(scene, state)
        except Exception:
            client.close()
            raise

        world = cls([world_rules.from_scene_object(o) for o in scene.objects],
                    client, mode, time_scale, scene.number)
        world._apply(state)
        log.info('Unity world ready: %s, %s mode, time scale %s', scene.number, mode,
                 time_scale)
        return world

    def disconnect(self):
        """Close the connection to Unity. (close() is the Close action.)"""
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.disconnect()

    # --- Unity's state -------------------------------------------------------------

    def _apply(self, state):
        """Copy what changes from Unity's state onto the objects (the static fields stay)."""
        by_id = {entry['id']: entry for entry in state}
        for obj in self.objects:
            entry = by_id.get(obj.id)
            if entry is None:
                continue
            obj.position = dict(entry['position'])
            obj.on = entry.get('on') or None
            obj.closed_by = entry.get('closed_by') or None
            obj.closed = obj.closed_by is not None
            obj.holds_liquid = entry.get('fill', 0) > 0.001
            obj.liquid_color = entry.get('liquid_name', '')
            obj.spilled = bool(entry.get('spilled'))
        apply_in_use(self.objects)

    def _refresh(self):
        self._apply(_ok(self.client.request('state'), 'state')['objects'])

    # --- Perception ----------------------------------------------------------------

    def perceive(self, properties, position=None):
        self._refresh()
        return world_rules.perceive(self.objects, properties, position)

    def matches(self, obj, properties):
        self._refresh()
        own = next((o for o in self.objects if o.id == obj.id), obj)
        return world_rules.matches(own, properties)

    # --- Actions -------------------------------------------------------------------

    def place(self, obj, location):
        return self._act('Place', obj=obj, location=location)

    def pour(self, source, target):
        return self._act('Pour', source=source, target=target)

    def shake(self, obj, times):
        return self._act('Shake', obj=obj, times=times)

    def close(self, obj, closing_obj):
        return self._act('Close', obj=obj, closing_obj=closing_obj)

    def _act(self, action, **arguments):
        """Refuse by the shared rules, or send the action to Unity and wait for it."""
        resolved, outcome = world_rules.resolve(self, arguments)
        if outcome is None:
            outcome = world_rules.refusal(self, action, resolved)
        if outcome is not None:
            return self._record(action, arguments, outcome, code='', duration_s=0.0,
                                world='pipeline')

        name, fields = ACT_FIELDS[action]
        request = {fields[key]: value for key, value
                   in world_rules.event_arguments(resolved).items()}
        try:
            response = self.client.request('act', action=name, mode=self.mode, **request)
        except UnityError as error:
            return self._record(action, arguments,
                                Outcome(action_happened=False, reason=str(error)),
                                code='connection', duration_s=0.0, world='unity')
        if 'action_happened' not in response:
            # An act answer carries action_happened, not ok (SIM_PROTOCOL.md).
            return self._record(action, arguments, Outcome(
                action_happened=False,
                reason=f'Unity answered "act" without action_happened. Use the same '
                       f'SIM_PROTOCOL.md on both sides.'),
                code=response.get('code', '') or 'protocol', duration_s=0.0, world='unity')
        if response.get('objects'):
            self._apply(response['objects'])
        outcome = Outcome(action_happened=response['action_happened'] is True,
                          reason=response.get('reason', '') or '',
                          fault=_fault(response.get('fault', '')))
        return self._record(action, arguments, outcome, code=response.get('code', '') or '',
                            duration_s=float(response.get('duration_s', 0.0) or 0.0),
                            world='unity')

    def _record(self, action, arguments, outcome, **extra):
        if outcome.fault:
            self.faults.append({'action': action, 'fault': outcome.fault,
                                'reason': outcome.reason})
        self._events.append({
            'action': action,
            'arguments': world_rules.event_arguments(arguments),
            'action_happened': outcome.action_happened,
            'reason': outcome.reason,
            'fault': outcome.fault,
            **extra,
        })
        log.info('%s %s: %s %s', action, world_rules.event_arguments(arguments),
                 'done' if outcome.action_happened else 'refused', outcome.reason)
        return outcome

    # --- State ---------------------------------------------------------------------

    def snapshot(self):
        return {'objects': [o.as_dict() for o in self.objects],
                'faults': copy.deepcopy(self.faults),
                'world': 'unity', 'mode': self.mode, 'time_scale': self.time_scale}

    def take_events(self):
        events, self._events = self._events, []
        return events


# --- Helpers ----------------------------------------------------------------------

def _ok(response, cmd):
    """The response of a command that must succeed (every command but act has ``ok``);
    UnityError otherwise."""
    if not response.get('ok'):
        raise UnityError(f'Unity refused "{cmd}" ({response.get("code", "")}): '
                         f'{response.get("reason", "")}'.rstrip(': '))
    return response


def _fault(text):
    """The protocol's fault, keeping spill and disturbed in its comma-separated form."""
    parts = [part.strip() for part in (text or '').split(',') if part.strip()]
    return ','.join(part for part in parts if part in KNOWN_FAULTS)


def _check_objects(scene, state):
    """Unity's ids are exactly the scene's, each within the position tolerance."""
    expected = {o.id: o for o in scene.objects}
    found = {entry['id']: entry for entry in state}
    problems = []
    missing = sorted(set(expected) - set(found))
    extra = sorted(set(found) - set(expected))
    if missing:
        problems.append(f'missing in Unity: {", ".join(missing)}')
    if extra:
        problems.append(f'in Unity but not in {scene.number}: {", ".join(extra)}')
    tolerance = config.UNITY_POSITION_TOLERANCE_M
    for object_id in sorted(set(expected) & set(found)):
        want, got = expected[object_id].position, found[object_id]['position']
        distance = math.dist([want[a] for a in 'xyz'], [got[a] for a in 'xyz'])
        if distance > tolerance:
            problems.append(f'{object_id} is {distance * 100:.1f} cm from its position in '
                            f'the scene file (allowed {tolerance * 100:.0f} cm)')
    if problems:
        raise UnityError(f'Unity\'s objects do not match {scene.number}: '
                         + '; '.join(problems) + '.')
