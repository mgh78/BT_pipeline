"""A world in plain Python: one of the pipeline's scenes, and the physical rules.

The rules are in modules/world_rules.py, shared with the Unity world. Each action checks
its rules in order and refuses with the first one that is broken, changing nothing;
otherwise it changes the table. Every call is recorded as an event.

The world reports what really happened: a spill is an action that happened with a fault.
Whether a fault fails the node is decided by the node (modules/bt_nodes.py).
"""

import copy

import config
from core import logging_setup
from modules import world_rules
from modules.world import Outcome, World, apply_in_use
# Kept importable from here, where they used to live.
from modules.world_rules import (CAPS_FIT, ORDERS, POUR_CONTAINERS, colour_matches,  # noqa: F401
                                 from_scene_object)

log = logging_setup.get_logger('mock_world')

# Objects that already stand in or on another object when the scene starts. The scene files
# do not record this. These entries come from the Unity scenes, which measure which objects
# start inside a location (scene8 was first written by hand, from its photo, and agrees).
INITIAL_ON = {
    'scene4': {'brown_cuboid': 'dark_green_crate_1', 'red_cuboid_1': 'dark_green_crate_1',
               'red_cuboid_2': 'dark_green_crate_1', 'red_cuboid_3': 'dark_green_crate_1',
               'red_cuboid_4': 'dark_green_crate_1'},
    'scene7': {obj: 'brown_palette' for obj in (
        'blue_cube_1', 'blue_cube_2', 'green_cube_1', 'green_cube_2', 'yellow_cube',
        'red_cuboid_1', 'red_cuboid_2', 'red_cuboid_3', 'red_cuboid_4', 'red_cuboid_5')},
    'scene8': {
        'transparent_test_tube_1': 'grey_test_tube_holder',
        'transparent_test_tube_2': 'grey_test_tube_holder',
        'transparent_test_tube_3': 'grey_test_tube_holder',
    },
}


class MockWorld(World):
    """A list of WorldObjects that the actions change."""

    def __init__(self, objects):
        self.objects = copy.deepcopy(list(objects))
        self.faults = []
        self._events = []
        # Every liquid that has reached each object, in order, as Unity's `liquids`: a
        # container is "mixed" once two different liquids have reached it, even if the
        # first was poured out in between.
        self._liquids = {o.id: [o.liquid_color] if o.holds_liquid and o.liquid_color else []
                         for o in self.objects}

    @classmethod
    def from_scene(cls, scene):
        objects = [from_scene_object(o) for o in scene.objects]
        initial_on = INITIAL_ON.get(scene.number, {})
        for obj in objects:
            obj.on = initial_on.get(obj.id)
            if obj.type not in config.PERCEPTION_TYPES:
                log.warning('%s: %s has the type %r, which the robot does not perceive',
                            scene.number, obj.id, obj.type)
        return cls(objects)

    # --- Perception -------------------------------------------------------------

    def perceive(self, properties, position=None):
        return world_rules.perceive(self.objects, properties, position)

    def matches(self, obj, properties):
        """Colours match loosely (see world_rules.colour_matches); the rest must be equal."""
        return world_rules.matches(obj, properties)

    # --- Actions ----------------------------------------------------------------

    def place(self, obj, location):
        def effect(obj, location):
            obj.on = location.id
            obj.position = dict(location.position)
            return Outcome(action_happened=True)
        return self._act('Place', effect, obj=obj, location=location)

    def pour(self, source, target):
        def effect(source, target):
            reached = self._liquids.setdefault(target.id, [])
            for name in self._liquids.get(source.id) or [source.liquid_color]:
                if name and name not in reached:
                    reached.append(name)
            target.liquid_color = 'mixed' if len(reached) > 1 else source.liquid_color
            target.holds_liquid = True
            source.holds_liquid = False
            source.liquid_color = ''
            return Outcome(action_happened=True)
        return self._act('Pour', effect, source=source, target=target)

    def shake(self, obj, times):
        def effect(obj, times):
            if not obj.holds_liquid or obj.closed:
                return Outcome(action_happened=True)
            obj.spilled = True
            return Outcome(action_happened=True, fault='spill',
                           reason=f'{obj.id} was shaken while open and spilled')
        return self._act('Shake', effect, obj=obj, times=times)

    def close(self, obj, closing_obj):
        def effect(obj, closing_obj):
            obj.closed = True
            obj.closed_by = closing_obj.id
            # The cap is lifted onto the container. `on` means a location, as in
            # SIM_PROTOCOL.md, and a container is not one: the cap's place is recorded
            # only in the container's closed_by.
            closing_obj.on = None
            apply_in_use(self.objects)
            return Outcome(action_happened=True)
        return self._act('Close', effect, obj=obj, closing_obj=closing_obj)

    def _act(self, action, effect, **arguments):
        """Check the rules in order, then carry out the effect; record the event."""
        resolved, outcome = world_rules.resolve(self, arguments)
        if outcome is None:
            outcome = world_rules.refusal(self, action, resolved)
        if outcome is None:
            outcome = effect(**resolved)
        if outcome.fault:
            self.faults.append({'action': action, 'fault': outcome.fault,
                                'reason': outcome.reason})
        self._events.append({
            'action': action,
            'arguments': world_rules.event_arguments(arguments),
            'action_happened': outcome.action_happened,
            'reason': outcome.reason,
            'fault': outcome.fault,
        })
        return outcome

    def _by_id(self, object_id):
        for obj in self.objects:
            if obj.id == object_id:
                return obj
        return None

    # --- State ------------------------------------------------------------------

    def snapshot(self):
        return {'objects': [o.as_dict() for o in self.objects],
                'faults': copy.deepcopy(self.faults)}

    def take_events(self):
        events, self._events = self._events, []
        return events
