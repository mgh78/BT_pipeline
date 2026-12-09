"""The world a behavior tree acts on: what an object is, and what a world can do.

The tree's nodes only ever talk to a ``World``. The mock world (``modules/mock_world.py``)
and, later, the Unity simulator both implement it, so one can replace the other without
touching the nodes.
"""

import abc
from dataclasses import asdict, dataclass, field

from modules import ontology


@dataclass(repr=False)
class WorldObject:
    """One object on the table.

    The field names are the perception property names (prompts/perception.txt), so a
    node can read a property with ``getattr(obj, property)``.
    """

    id: str
    type: str
    color: str
    liquid_color: str = ''        # '' when it holds no liquid
    graspable: bool = True
    holds_liquid: bool = False
    closed: bool = False
    in_use: bool = False          # a cap or lid that already closes a container (apply_in_use)
    marked: bool = False
    position: dict = field(default_factory=dict)   # {'x', 'y', 'z'} in metres
    on: str | None = None         # id of the object it was placed on or in
    closed_by: str | None = None  # id of the cap that closes it
    spilled: bool = False         # liquid was spilled from it

    def __repr__(self):
        return self.id

    def __getattr__(self, name):
        """The properties derived from a disposition of the type (pour_container, closable),
        and area, derived from the position: nothing is stored, the ontology answers. Only
        called for names that are no field."""
        if name in ontology.disposition_properties():
            return ontology.has_disposition(self.__dict__.get('type', ''), name)
        if name == 'area':                    # worked out from the position, never stored
            return ontology.area_of(self.__dict__.get('position'))
        raise AttributeError(f'{type(self).__name__!s} has no attribute {name!r}')

    def as_dict(self):
        """Every field as plain JSON-ready data."""
        return asdict(self)


def apply_in_use(objects):
    """Set every object's in_use: True exactly when some other object's closed_by is its id.

    The one rule for in_use, called by both worlds after anything that can change closed_by.
    Works on WorldObjects.
    """
    closing = {obj.closed_by for obj in objects if obj.closed_by}
    for obj in objects:
        obj.in_use = obj.id in closing


@dataclass
class Outcome:
    """The result of an action.

    ``action_happened`` is False when the action could not be carried out; ``reason`` then
    says why in one sentence that names the objects, and nothing has changed. ``fault``
    names something that went physically wrong although the action was carried out (for
    example "spill"); '' otherwise. The world reports what happened; the tree's nodes
    decide whether a fault fails them (config.MOCK_SPILL_FAILS_ACTION).
    """

    action_happened: bool
    reason: str = ''
    fault: str = ''


class World(abc.ABC):
    """What a world can do. The tree's nodes use only these methods."""

    @abc.abstractmethod
    def perceive(self, properties: dict, position: str | None = None) -> list[WorldObject]:
        """Every object that has all these properties, in order (see the ordering rule).

        The ordering rule, as in modes/static_creator_dynamic_judge/judge_prompt.txt, with a
        second key so a tie always has the same answer:
        - without position: scan order, lowest y first, then lowest x;
        - "leftmost": lowest y first, then lowest x;
        - "rightmost": highest y first, then lowest x;
        - "backmost": lowest x first, then lowest y (back is the robot's side);
        - "frontmost": highest x first, then lowest y.
        """

    @abc.abstractmethod
    def matches(self, obj: WorldObject, properties: dict) -> bool:
        """True when obj has all these properties, by the same rule perceive() uses."""

    @abc.abstractmethod
    def place(self, obj: WorldObject, location: WorldObject) -> Outcome:
        """Put obj at location."""

    @abc.abstractmethod
    def pour(self, source: WorldObject, target: WorldObject) -> Outcome:
        """Pour the liquid in source into target."""

    @abc.abstractmethod
    def shake(self, obj: WorldObject, times: int) -> Outcome:
        """Shake obj the given number of times."""

    @abc.abstractmethod
    def close(self, obj: WorldObject, closing_obj: WorldObject) -> Outcome:
        """Close obj with closing_obj."""

    @abc.abstractmethod
    def snapshot(self) -> dict:
        """The whole table as JSON-ready data: every object's as_dict(), and every fault so far."""

    @abc.abstractmethod
    def take_events(self) -> list[dict]:
        """The actions carried out since the last call, oldest first, then forget them.
        Each is {'action', 'arguments', 'action_happened', 'reason', 'fault'}."""
