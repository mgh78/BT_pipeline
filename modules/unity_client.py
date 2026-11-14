"""The client side of the simulation protocol (update/SIM_PROTOCOL.md).

Unity is the server; this connects to it, sends one request at a time and waits for the
answer. Every message, both ways, is a 4-byte big-endian length followed by that many bytes
of UTF-8 JSON.

``request()`` returns Unity's response whether its success field is true or false (``ok``,
or ``action_happened`` for ``act``): a refused action is an answer. It raises ``UnityError`` only when there is no valid answer at all: Unity cannot
be reached, the connection drops, the reply is not JSON or carries the wrong id, or the
timeout passes.
"""

import json
import socket
import struct

import config

HEADER = struct.Struct('>I')


class UnityError(Exception):
    """No valid answer from Unity. The message says what to do about it."""


class UnityClient:
    """One connection to Unity. Use it as a context manager, or call connect() and close()."""

    def __init__(self, host=None, port=None):
        self.host = host or config.UNITY_HOST
        self.port = port or config.UNITY_PORT
        self._socket = None
        self._next_id = 1

    @property
    def address(self):
        return f'{self.host}:{self.port}'

    # --- Connecting ----------------------------------------------------------------

    def connect(self):
        if self._socket is not None:
            return self
        try:
            self._socket = socket.create_connection(
                (self.host, self.port), timeout=config.UNITY_REQUEST_TIMEOUT_S)
        except OSError as error:
            raise UnityError(f'Unity is not reachable on {self.address}. Open the scene in '
                             f'Unity and press Play. ({error})') from None
        return self

    def close(self):
        if self._socket is not None:
            try:
                self._socket.close()
            finally:
                self._socket = None

    def __enter__(self):
        return self.connect()

    def __exit__(self, *_exc):
        self.close()

    # --- Requests --------------------------------------------------------------------

    def request(self, cmd, **fields):
        """Send one request and return Unity's response dict, refused or not."""
        self.connect()
        request_id = self._next_id
        self._next_id += 1
        timeout = (config.UNITY_ACTION_TIMEOUT_S if cmd == 'act'
                   else config.UNITY_REQUEST_TIMEOUT_S)
        body = json.dumps({'id': request_id, 'cmd': cmd, **fields}).encode('utf-8')
        try:
            self._socket.settimeout(timeout)
            self._socket.sendall(HEADER.pack(len(body)) + body)
            length, = HEADER.unpack(self._read(HEADER.size))
            raw = self._read(length)
        except socket.timeout:
            self.close()
            raise UnityError(f'Unity did not answer "{cmd}" within {timeout} s. Check that '
                             f'the scene is still in Play and not paused.') from None
        except OSError as error:
            self.close()
            raise UnityError(f'The connection to Unity on {self.address} was lost during '
                             f'"{cmd}". Check that Unity is still in Play, then run again. '
                             f'({error})') from None
        try:
            response = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            self.close()
            raise UnityError(f'Unity answered "{cmd}" with something that is not valid '
                             f'JSON ({error}). Check that both sides use the same '
                             f'SIM_PROTOCOL.md.') from None
        if not isinstance(response, dict) or response.get('id') != request_id:
            got = response.get('id') if isinstance(response, dict) else None
            self.close()
            raise UnityError(f'Unity answered request {request_id} ("{cmd}") with the id '
                             f'{got!r}. Restart Play in Unity and run again.')
        return response

    def _read(self, count):
        """Exactly ``count`` bytes; a message may arrive in several reads."""
        chunks, received = [], 0
        while received < count:
            chunk = self._socket.recv(min(count - received, 65536))
            if not chunk:
                raise ConnectionError('Unity closed the connection')
            chunks.append(chunk)
            received += len(chunk)
        return b''.join(chunks)
