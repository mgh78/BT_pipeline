"""Choosing the world a tree runs on (modules/worlds.py), without Unity.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import os
import socket
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.worlds import UnityError, build_world, describe, settings  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def test_the_mock_world_is_the_default():
    world, chosen = build_world('scene1')
    assert isinstance(world, MockWorld)
    assert chosen == {'world': 'mock', 'unity_mode': None, 'time_scale': None}
    assert describe(chosen) == 'mock'


def test_unity_settings_take_the_config_defaults():
    chosen = settings('unity')
    assert chosen == {'world': 'unity', 'unity_mode': config.UNITY_ACTION_MODE,
                      'time_scale': config.UNITY_TIME_SCALE}
    assert describe(settings('unity', 'arm', 3)) == 'unity, arm mode, time scale 3'


@pytest.mark.parametrize('arguments', [('moon',), ('unity', 'wheel'), ('unity', 'arm', 5)])
def test_wrong_settings_are_refused(arguments):
    with pytest.raises(ValueError):
        settings(*arguments)


def test_unity_not_running_is_a_unity_error(monkeypatch):
    monkeypatch.setattr(config, 'UNITY_PORT', free_port())
    with pytest.raises(UnityError, match='not reachable'):
        build_world('scene1', 'unity')


def test_run_tree_says_unity_is_not_reachable(tmp_path):
    tree = tmp_path / 'tree.xml'
    tree.write_text('<root main_tree_to_execute="MainTree"><BehaviorTree ID="MainTree">'
                    '<Sequence name="Root" memory="true">'
                    '<FindOne name="FindCube" key="cube" type="cube"/>'
                    '</Sequence></BehaviorTree></root>')
    code = (f'import config; config.UNITY_PORT = {free_port()}; import sys; '
            f'sys.argv = ["run_tree.py", {str(tree)!r}, "--scene", "scene1", '
            f'"--world", "unity"]; '
            f'import runpy; runpy.run_path("run_tree.py", run_name="__main__")')
    done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True,
                          text=True)
    assert done.returncode != 0
    assert 'Unity is not reachable' in done.stderr and 'press Play' in done.stderr
    assert 'Traceback' not in done.stderr
