"""Which world a tree is run on: the one place that builds it.

``run_tree.py`` and the window's Execution tab both call :func:`build_world`, so they choose
between the mock world and Unity the same way. A Unity world holds a connection; call
:func:`release` when the run is over.
"""

import config
from modules.mock_world import MockWorld
from modules.scene import load_scene
from modules.unity_client import UnityError  # noqa: F401 - re-exported for the callers
from modules.unity_world import UnityWorld

WORLDS = ('mock', 'unity')
UNITY_MODES = ('object', 'arm')
TIME_SCALES = (1, 2, 3, 4)


def settings(world=None, unity_mode=None, time_scale=None):
    """The execution settings, with the config's defaults for what is not given."""
    world = world or config.EXECUTION_WORLD
    if world not in WORLDS:
        raise ValueError(f'Unknown world {world!r}: use one of {", ".join(WORLDS)}.')
    chosen = {'world': world, 'unity_mode': None, 'time_scale': None}
    if world == 'unity':
        chosen['unity_mode'] = unity_mode or config.UNITY_ACTION_MODE
        chosen['time_scale'] = config.UNITY_TIME_SCALE if time_scale is None else time_scale
        if chosen['unity_mode'] not in UNITY_MODES:
            raise ValueError(f'Unknown Unity mode {chosen["unity_mode"]!r}: use object or arm.')
        if chosen['time_scale'] not in TIME_SCALES:
            raise ValueError(f'The time scale must be 1, 2, 3 or 4, not {chosen["time_scale"]!r}.')
    return chosen


def build_world(scene_number, world=None, unity_mode=None, time_scale=None):
    """A fresh world of this scene: the mock world, or Unity after a reset.

    Returns (world, settings). Raises UnityError when Unity cannot be reached, has the
    wrong scene open, or its objects are not the scene's.
    """
    chosen = settings(world, unity_mode, time_scale)
    scene = load_scene(scene_number)
    if chosen['world'] == 'unity':
        return (UnityWorld.from_scene(scene, mode=chosen['unity_mode'],
                                      time_scale=chosen['time_scale']), chosen)
    return MockWorld.from_scene(scene), chosen


def release(world):
    """Close a Unity world's connection; nothing to do for the mock world."""
    if isinstance(world, UnityWorld):
        world.disconnect()


def describe(chosen):
    """One line for the settings: 'mock', or 'unity, object mode, time scale 1'."""
    if chosen['world'] != 'unity':
        return 'mock'
    return f'unity, {chosen["unity_mode"]} mode, time scale {chosen["time_scale"]}'
