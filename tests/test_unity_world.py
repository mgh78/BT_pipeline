"""The Unity world and its client, against a fake Unity that speaks the protocol.

No test needs Unity. FakeUnity is a TCP server on a free port, in a thread. It keeps the
objects of a real scene (load_scene) and carries out actions with the mock world's rules,
so it answers like Unity would; options make it answer wrongly on purpose.

    ../contextual-asr/venv/bin/python -m pytest tests -q
"""

import json
import os
import socket
import struct
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
from modules.executor import execute  # noqa: E402
from modules.mock_world import MockWorld  # noqa: E402
from modules.scene import load_scene  # noqa: E402
from modules.unity_client import UnityClient, UnityError  # noqa: E402
from modules.unity_world import UnityWorld  # noqa: E402
from test_executor import SCENE6_GRASPABLE, SCENE6_TREE  # noqa: E402

HEADER = struct.Struct('>I')
POSITIONS = [None, 'leftmost', 'rightmost', 'backmost', 'frontmost']


class FakeUnity:
    """A protocol server holding one scene, acting with the mock world's rules."""

    def __init__(self, scene_number, hello=None, state_patch=None, act=None, split=False,
                 big_state=False):
        self.scene_number = scene_number
        self.world = MockWorld.from_scene(load_scene(scene_number))
        self.hello = {'protocol': 1, 'scene': scene_number, 'scene_key': scene_number,
                      'modes': ['object', 'arm'],
                      'actions': ['place', 'pour', 'shake', 'close'], 'time_scale': 1.0,
                      **(hello or {})}
        self.state_patch = state_patch
        self.act_override = act
        self.split = split
        self.big_state = big_state
        self.requests = []
        self._server = socket.create_server(('127.0.0.1', 0))
        self.port = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def client(self):
        return UnityClient(host='127.0.0.1', port=self.port)

    def acts(self):
        return [r for r in self.requests if r['cmd'] == 'act']

    def stop(self):
        self._server.close()

    # --- The server ---------------------------------------------------------------

    def _serve(self):
        while True:
            try:
                connection, _ = self._server.accept()
            except OSError:
                return
            with connection:
                while True:
                    request = self._receive(connection)
                    if request is None:
                        break
                    self.requests.append(request)
                    response = self._answer(request, connection)
                    if response is None:          # the connection was dropped on purpose
                        break
                    self._send(connection, response)

    def _receive(self, connection):
        header = self._read(connection, HEADER.size)
        if header is None:
            return None
        body = self._read(connection, HEADER.unpack(header)[0])
        return json.loads(body.decode('utf-8'))

    @staticmethod
    def _read(connection, count):
        data = b''
        while len(data) < count:
            chunk = connection.recv(count - len(data))
            if not chunk:
                return None
            data += chunk
        return data

    def _send(self, connection, response):
        body = json.dumps(response).encode('utf-8')
        message = HEADER.pack(len(body)) + body
        if self.split:
            middle = len(message) // 2
            connection.sendall(message[:middle])
            time.sleep(0.05)
            connection.sendall(message[middle:])
        else:
            connection.sendall(message)

    def _answer(self, request, connection):
        reply = {'id': request['id'], 'ok': True}
        cmd = request['cmd']
        if cmd == 'hello':
            return {**reply, **self.hello}
        if cmd == 'set_time_scale':
            return {**reply, 'time_scale': request['value']}
        if cmd == 'reset':
            self.world = MockWorld.from_scene(load_scene(self.scene_number))
            return reply
        if cmd == 'state':
            reply['objects'] = self.state()
            if self.big_state:
                reply['details'] = 'x' * 2_000_000
            return reply
        if cmd == 'act':
            # An act answer carries action_happened instead of ok.
            if self.act_override:
                override = self.act_override(request, connection)
                if override is None:
                    return None
                return {'id': request['id'], 'objects': self.state(), **override}
            return {'id': request['id'], **self.carry_out(request), 'objects': self.state()}
        return {'id': request['id'], 'ok': False, 'code': 'unknown_command',
                'reason': f'{cmd} is not a command'}

    def carry_out(self, request):
        objects = {o.id: o for o in self.world.objects}
        action = request['action']
        if action == 'place':
            outcome = self.world.place(objects[request['obj']], objects[request['location']])
        elif action == 'pour':
            outcome = self.world.pour(objects[request['source']], objects[request['target']])
        elif action == 'shake':
            outcome = self.world.shake(objects[request['obj']], request['times'])
        else:
            outcome = self.world.close(objects[request['obj']], objects[request['cap']])
        return {'action_happened': outcome.action_happened,
                'code': '' if outcome.action_happened else 'invalid_arguments',
                'reason': outcome.reason if not outcome.action_happened else '',
                'fault': outcome.fault, 'duration_s': 1.5, 'details': {}}

    def state(self):
        entries = []
        for obj in self.world.objects:
            entries.append({
                'id': obj.id, 'position': dict(obj.position), 'on': obj.on or '',
                'closed_by': obj.closed_by or '',
                'fill': 0.5 if obj.holds_liquid else 0.0,
                'liquid_name': obj.liquid_color if obj.holds_liquid else '',
                'liquids': list(self.world._liquids.get(obj.id, [])),
                'spilled': obj.spilled, 'at_rest': True, 'held': False})
        if self.state_patch:
            entries = self.state_patch(entries)
        return entries


@pytest.fixture
def fake():
    started = []

    def start(scene_number, **options):
        server = FakeUnity(scene_number, **options)
        started.append(server)
        return server

    yield start
    for server in started:
        server.stop()


def unity(server, scene_number=None, **kwargs):
    return UnityWorld.from_scene(load_scene(scene_number or server.scene_number),
                                 client=server.client(), **kwargs)


def by_id(world, object_id):
    return next(o for o in world.objects if o.id == object_id)


# --- framing -------------------------------------------------------------------------

def test_a_response_in_two_pieces_is_read_whole(fake):
    world = unity(fake('scene1', split=True))
    mock = MockWorld.from_scene(load_scene('scene1'))
    assert [o.id for o in world.perceive({'type': 'cube'})] == \
        [o.id for o in mock.perceive({'type': 'cube'})]
    assert world.place(by_id(world, 'red_cube'), by_id(world, 'red_box')).action_happened


def test_a_large_state_is_read_whole(fake):
    world = unity(fake('scene6', big_state=True))
    assert len(world.perceive({})) == len(load_scene('scene6').objects)


def test_each_request_gets_the_next_id(fake):
    server = fake('scene1')
    with server.client() as client:
        first, second = client.request('hello'), client.request('state')
    assert (first['id'], second['id']) == (1, 2)
    assert [r['id'] for r in server.requests] == [1, 2]


def test_a_refused_request_is_returned_not_raised(fake):
    with fake('scene1').client() as client:
        response = client.request('jump')
    assert response['ok'] is False and response['code'] == 'unknown_command'


def test_unity_not_running_is_a_clear_error():
    with socket.socket() as probe:                  # a port nothing listens on
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    with pytest.raises(UnityError, match='not reachable on 127.0.0.1:.*press Play'):
        UnityClient(port=port).request('hello')


# --- building the world: hello and the object check ----------------------------------

def test_a_wrong_scene_is_refused_naming_both(fake):
    server = fake('scene4')
    with pytest.raises(UnityError, match='Unity has scene4 open, but this run is for scene1'):
        unity(server, 'scene1')


def test_a_wrong_protocol_is_refused(fake):
    with pytest.raises(UnityError, match='protocol 2.*protocol 1'):
        unity(fake('scene1', hello={'protocol': 2}))


def test_an_unsupported_mode_is_refused(fake):
    with pytest.raises(UnityError, match="does not offer the 'arm' mode"):
        unity(fake('scene1', hello={'modes': ['object']}), mode='arm')


def test_reset_and_time_scale_are_sent_first(fake):
    server = fake('scene1')
    unity(server, time_scale=3)
    assert [r['cmd'] for r in server.requests] == ['hello', 'set_time_scale', 'reset', 'state']
    assert server.requests[1]['value'] == 3.0


def moved(entries):
    for entry in entries:
        if entry['id'] == 'red_cube':
            entry['position'] = {**entry['position'], 'x': entry['position']['x'] + 0.10}
    return entries


def test_an_object_10_cm_away_is_named(fake):
    with pytest.raises(UnityError, match=r'red_cube is 10\.0 cm from its position'):
        unity(fake('scene1', state_patch=moved))


def test_a_missing_object_is_named(fake):
    patch = lambda entries: [e for e in entries if e['id'] != 'blue_box']  # noqa: E731
    with pytest.raises(UnityError, match='missing in Unity: blue_box'):
        unity(fake('scene1', state_patch=patch))


def test_an_extra_object_is_named(fake):
    def patch(entries):
        extra = dict(entries[0], id='green_cube')
        return entries + [extra]
    with pytest.raises(UnityError, match='in Unity but not in scene1: green_cube'):
        unity(fake('scene1', state_patch=patch))


def test_the_static_fields_come_from_the_scene_files(fake):
    world = unity(fake('scene6'))
    mock = MockWorld.from_scene(load_scene('scene6'))
    for got, want in zip(world.objects, mock.objects):
        assert (got.id, got.type, got.color, got.graspable, got.marked) == (
            want.id, want.type, want.color, want.graspable, want.marked)


# --- perceive --------------------------------------------------------------------------

@pytest.mark.parametrize('scene_number', ['scene1', 'scene3', 'scene6'])
@pytest.mark.parametrize('position', POSITIONS)
def test_perceive_agrees_with_the_mock_world(fake, scene_number, position):
    world = unity(fake(scene_number))
    mock = MockWorld.from_scene(load_scene(scene_number))
    for properties in ({}, {'graspable': True}, {'color': 'blue'}):
        assert [o.id for o in world.perceive(properties, position)] == \
            [o.id for o in mock.perceive(properties, position)]


@pytest.mark.parametrize('scene_number', ['scene1', 'scene3', 'scene6', 'scene7'])
@pytest.mark.parametrize('area', ['front', 'left', 'center'])
def test_an_area_agrees_with_the_mock_world(fake, scene_number, area):
    world = unity(fake(scene_number))
    mock = MockWorld.from_scene(load_scene(scene_number))
    assert [o.id for o in world.perceive({'area': area})] == \
        [o.id for o in mock.perceive({'area': area})]


def test_pour_container_agrees_with_the_mock_world(fake):
    world = unity(fake('scene2_2'))
    mock = MockWorld.from_scene(load_scene('scene2_2'))
    found = [o.id for o in world.perceive({'pour_container': True})]
    assert found == [o.id for o in mock.perceive({'pour_container': True})]
    assert len(found) == 4


def test_perceive_reads_unitys_state_each_time(fake):
    server = fake('scene1')
    world = unity(server)
    server.world.place(by_id(server.world, 'red_cube'), by_id(server.world, 'red_box'))
    assert world.perceive({'type': 'cube', 'color': 'red'})[0].on == 'red_box'


# --- actions ---------------------------------------------------------------------------

def test_place_updates_on_and_position_from_unity(fake):
    server = fake('scene1')
    world = unity(server)
    cube, box = by_id(world, 'red_cube'), by_id(world, 'red_box')
    outcome = world.place(cube, box)
    assert outcome.action_happened and outcome.fault == ''
    assert cube.on == 'red_box' and cube.position == box.position
    assert server.acts()[-1] == {'id': server.acts()[-1]['id'], 'cmd': 'act',
                                 'action': 'place', 'mode': 'object',
                                 'obj': 'red_cube', 'location': 'red_box'}
    event = world.take_events()[0]
    assert event['world'] == 'unity' and event['code'] == '' and event['duration_s'] == 1.5


def test_a_place_unity_could_not_finish_keeps_its_reason_and_code(fake):
    def not_there(request, connection):
        return {'action_happened': False, 'code': 'not_in_location', 'fault': '', 'duration_s': 4.0,
                'reason': 'red_cube fell off red_box'}
    world = unity(fake('scene1', act=not_there))
    outcome = world.place(by_id(world, 'red_cube'), by_id(world, 'red_box'))
    assert not outcome.action_happened and outcome.reason == 'red_cube fell off red_box'
    event = world.take_events()[0]
    assert event['code'] == 'not_in_location' and event['world'] == 'unity'


def test_placing_a_box_is_refused_without_asking_unity(fake):
    server = fake('scene1')
    world = unity(server)
    outcome = world.place(by_id(world, 'red_box'), by_id(world, 'blue_box'))
    assert not outcome.action_happened and outcome.reason == 'red_box is fixed and cannot be grasped'
    assert server.acts() == []
    assert world.take_events()[0]['world'] == 'pipeline'


def test_a_spill_reaches_the_outcome_and_the_faults(fake):
    world = unity(fake('scene8'))
    tube = by_id(world, 'transparent_test_tube_1')
    outcome = world.shake(tube, 2)
    assert outcome.action_happened and outcome.fault == 'spill'
    assert tube.spilled
    assert world.snapshot()['faults'] == [
        {'action': 'Shake', 'fault': 'spill', 'reason': outcome.reason}]


def test_spill_and_disturbed_keep_the_comma_form(fake):
    def both(request, connection):
        return {'action_happened': True, 'code': '', 'reason': 'spilled and knocked a cap',
                'fault': 'spill,disturbed', 'duration_s': 2.0}
    world = unity(fake('scene8', act=both))
    outcome = world.shake(by_id(world, 'transparent_test_tube_1'), 1)
    assert outcome.fault == 'spill,disturbed'


def test_busy_is_a_failed_action(fake):
    def busy(request, connection):
        return {'action_happened': False, 'code': 'busy', 'reason': 'another action is running',
                'fault': ''}
    world = unity(fake('scene1', act=busy))
    outcome = world.place(by_id(world, 'red_cube'), by_id(world, 'red_box'))
    assert not outcome.action_happened and world.take_events()[0]['code'] == 'busy'


def test_a_dropped_connection_is_a_failed_action_not_an_exception(fake):
    world = unity(fake('scene1', act=lambda request, connection: None))
    outcome = world.place(by_id(world, 'red_cube'), by_id(world, 'red_box'))
    assert not outcome.action_happened and 'connection to Unity' in outcome.reason
    assert world.take_events()[0]['code'] == 'connection'


def test_an_act_answer_is_read_from_action_happened_not_ok(fake):
    # An old-style answer with ok and no action_happened is not taken as done.
    old = lambda request, connection: {'ok': True, 'code': '', 'reason': '', 'fault': ''}  # noqa: E731
    world = unity(fake('scene1', act=old))
    outcome = world.place(by_id(world, 'red_cube'), by_id(world, 'red_box'))
    assert not outcome.action_happened and 'without action_happened' in outcome.reason


def test_the_snapshot_says_where_it_ran(fake):
    world = unity(fake('scene1'), mode='arm', time_scale=2)
    snapshot = world.snapshot()
    assert (snapshot['world'], snapshot['mode'], snapshot['time_scale']) == ('unity', 'arm', 2)


def test_the_refusal_for_a_closing_cap_names_the_tube_in_both_worlds(fake):
    expected = ('yellow_test_tube_cap_1 closes transparent_test_tube_1 and cannot be moved '
                'on its own')
    unity_world = unity(fake('scene8'))
    mock_world = MockWorld.from_scene(load_scene('scene8'))
    for world in (unity_world, mock_world):
        tube, cap = by_id(world, 'transparent_test_tube_1'), by_id(world, 'yellow_test_tube_cap_1')
        assert world.close(tube, cap).action_happened
        assert cap.on is None and tube.closed_by == cap.id
        outcome = world.place(cap, by_id(world, 'grey_test_tube_holder'))
        assert not outcome.action_happened and outcome.reason == expected


# --- a whole tree ------------------------------------------------------------------------

@pytest.mark.parametrize('tree', [SCENE6_TREE, SCENE6_GRASPABLE])
def test_a_tree_runs_the_same_on_the_fake_unity_and_the_mock(fake, tree):
    on_unity = execute(tree, unity(fake('scene6')))
    on_mock = execute(tree, MockWorld.from_scene(load_scene('scene6')))
    assert on_unity['status'] == on_mock['status']
    assert [o['on'] for o in on_unity['final_table']['objects']] == \
        [o['on'] for o in on_mock['final_table']['objects']]


def test_the_timeouts_come_from_the_config(monkeypatch, fake):
    monkeypatch.setattr(config, 'UNITY_REQUEST_TIMEOUT_S', 0.2)

    def slow(request, connection):
        time.sleep(1.0)
        return {'action_happened': True}
    monkeypatch.setattr(config, 'UNITY_ACTION_TIMEOUT_S', 0.2)
    world = unity(fake('scene1', act=slow))
    outcome = world.place(by_id(world, 'red_cube'), by_id(world, 'red_box'))
    assert not outcome.action_happened and 'did not answer "act" within 0.2 s' in outcome.reason
