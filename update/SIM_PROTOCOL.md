# The simulation protocol: pipeline ↔ Unity

This file is the contract between the two repositories. **An identical copy lives in both:**

| Repo | Path |
|---|---|
| Unity (`verbbot-unity`) | `Assets/Code/Simulation/SIM_PROTOCOL.md` |
| Pipeline (BT_pipeline) | `update/SIM_PROTOCOL.md` |

Neither side may change it alone. If something here does not work, stop and report it.

## Connection

- Unity is the **server**. When a scene is in Play mode it listens on `127.0.0.1:8053`.
- The pipeline is the **client**. It connects at the start of an execution and disconnects
  at the end.
- One client at a time. After a client disconnects, the next one can connect without
  restarting Play.
- **Framing, both directions:** a 4-byte big-endian unsigned length, then that many bytes of
  UTF-8 JSON (one object). A message may arrive in several socket reads.

## Requests and responses

Every request is a JSON object with `id` (an integer chosen by the client) and `cmd`.
Every response repeats the `id` and has a success field:

- `act` responses have **`action_happened`** (true/false). It is the same field as
  `Outcome.action_happened` in the pipeline.
- Every other response has `ok` (true/false).

When the success field is false, the response also has `code` (a fixed word, see the table
at the end) and `reason` (one plain sentence that names the objects). This holds for every
failure of an `act` request, including `busy`, `bad_request` and `unknown_object`.

Unity handles one request at a time, in order. A request that arrives while an action is
running gets `code: "busy"`, with `action_happened: false` for an `act` request and
`ok: false` for any other.

**Positions** are in metres in the robot base frame: right-handed, z up, x from near to far,
y from left (−) to right (+). This is the frame of the scene files and of `SCENES.md`.

## Object ids

Unity's labels **are** the pipeline's ids: the ids of `SCENES.md`, made by the numbering
rule in `NOTES.md` (Unity repo). Every object in the state carries its `id`. The pipeline
checks that Unity's ids are exactly the ids of `load_scene()` for the same scene, and that
each object is within 3 cm of the scene file's position. There is no id assignment step.

## Commands

### `hello`

Request: `{"id": 1, "cmd": "hello"}`

Response:

```json
{"id": 1, "ok": true,
 "protocol": 1,
 "scene": "Scene_2_1",
 "scene_key": "scene2_1",
 "modes": ["object", "arm"],
 "actions": ["place", "pour", "shake", "close"],
 "time_scale": 1.0}
```

`scene_key` is the scene name lowercased with every `_` removed except the one before a
sub-number: `Scene1` → `scene1`, `Scene_2_1` → `scene2_1`, `Scene8` → `scene8`. It is the
key the pipeline uses in `config.SCENES`.

### `state`

Request: `{"id": 2, "cmd": "state"}`

Response: `{"id": 2, "ok": true, "objects": [ … ]}`, one entry per object:

```json
{"id": "transparent_test_tube_1",
 "position": {"x": 0.427, "y": 0.244, "z": 0.086},
 "on": "grey_test_tube_holder",
 "closed_by": "",
 "fill": 0.67,
 "liquid_name": "transparent red",
 "liquids": ["transparent red"],
 "spilled": false,
 "at_rest": true,
 "held": false}
```

| Field | Meaning |
|---|---|
| `on` | id of the location the object is in or on, or `""` |
| `closed_by` | id of the cap on it, or `""` |
| `fill` | 0…1; `0` for objects without a liquid container |
| `liquid_name` | lowercase: `black`, `dark green`, `red`, `transparent red`; `"mixed"` when two or more different liquids reached it; `""` when it holds none |
| `liquids` | every liquid name that reached it, without repeats, in order |
| `spilled` | true once liquid was lost from it by a spill (Shake while open, or a Pour fault); stays true until `reset` |
| `held` | moved by a running action right now |

The state carries only what changes. What an object **is** (type, colour, graspable,
marked) comes from the scene files on the pipeline side.

### `reset`

Request: `{"id": 3, "cmd": "reset"}`

Puts the scene back as it was when Play started, including liquids, caps, `liquids` and
`spilled`. The response comes when everything is at rest, or after 10 s with `ok: false,
code: "timeout"`.

### `act`

One action. The response comes **when the action is over**, which can take minutes in arm
mode. The client must wait.

| `action` | Fields |
|---|---|
| `place` | `obj`, `location` |
| `pour` | `source`, `target` |
| `shake` | `obj`, `times` (integer ≥ 1) |
| `close` | `obj`, `cap` |

Plus `mode`: `"object"` or `"arm"`.

```json
{"id": 4, "cmd": "act", "action": "place", "mode": "arm",
 "obj": "red_cube", "location": "red_box"}
```

Response:

```json
{"id": 4, "action_happened": true, "code": "", "reason": "", "fault": "",
 "duration_s": 31.2,
 "details": { … },
 "objects": [ …the full state after the action, as in `state`… ]}
```

- `action_happened: false` means the action was refused or did not reach its goal (`code`
  says which). A refused action changes nothing. So a Place answered with
  `not_in_location` has `action_happened: false`, although the object was moved.
- `action_happened: true` means the action reached its goal. Something may still have gone
  wrong physically; that is `fault`.
- `fault` is set when the action was carried out but something went wrong physically:
  `"spill"` (liquid lost) or `"disturbed"` (another object moved more than 1 cm). Both can
  appear, comma-separated: `"spill,disturbed"`.
- `details` is free-form diagnostics for logs. The client must not depend on it.
- `objects` is present on every `act` response, refused or not.

### `set_time_scale`

Request: `{"id": 5, "cmd": "set_time_scale", "value": 2.0}`. Allowed values: 1, 2, 3, 4.
Response: `{"id": 5, "ok": true, "time_scale": 2.0}`. It is refused with `busy` while an
action runs.

## Codes

| `code` | When |
|---|---|
| `busy` | another request is running |
| `unknown_command` | `cmd` is not one of the commands above |
| `bad_request` | a field is missing or has the wrong type |
| `unknown_object` | an id is not in the scene |
| `unknown_mode` | `mode` is not `object` or `arm`, or that action has no version in that mode |
| `invalid_arguments` | the action's rules refuse these objects (e.g. placing a box, pouring from a closed container) |
| `too_wide` | arm mode: the object does not fit the open gripper |
| `no_ik_solution` | arm mode: a pose cannot be reached |
| `grasp_failed` | arm mode: the object is not held after closing the gripper |
| `dropped` | arm mode: the object was lost while carried |
| `location_full` | Place: no free point in the location |
| `not_in_location` | Place: carried out, but the object did not end up there |
| `not_poured` | Pour: no liquid reached the target |
| `not_closed` | Close: the cap did not sit on the opening |
| `timeout` | the action or reset took longer than its limit |
| `error` | an exception inside Unity; `reason` has the message |