"""Run one tree on the mock world and in Unity, and show where the two worlds differ.

    python compare_worlds.py tree.xml --scene scene6 --unity-mode object
    python compare_worlds.py --run data/runs/<mode>/<run id> --unity-mode arm
    python compare_worlds.py --suite tests/world_trees --unity-mode object

Each tree runs on a fresh MockWorld and on UnityWorld after a reset. The output gives both
statuses, the events side by side, every object whose final state differs, the faults of
each world, and one verdict line: SAME, or DIFFERENT with the number of differences.
Everything is saved to data/world_checks/<timestamp>.json.

With --suite every <scene>.xml in the folder is run on its scene; before each one you are
asked to open that scene in Unity and press Enter.

Nothing here decides which world is right.
"""

import argparse
import datetime
import itertools
import json
import sys
from pathlib import Path

import config
from core.run_context import RunContext
from modules.executor import execute
from modules.mock_world import MockWorld
from modules.scene import load_scene
from modules.unity_client import UnityError
from modules.unity_world import UnityWorld
from modules.worlds import TIME_SCALES, UNITY_MODES

CHECKS_DIR = config.DATA_DIR / 'world_checks'
COMPARED_FIELDS = ('on', 'closed_by', 'holds_liquid', 'liquid_color', 'spilled')


# --- Comparing -----------------------------------------------------------------------

def events_of(result):
    return [event for entry in result['trace'] for event in entry['events']]


def compare_results(mock, unity):
    """The differences between two executor results of the same tree on the same scene."""
    differences = []
    if mock['status'] != unity['status']:
        differences.append({'what': 'status', 'mock': mock['status'],
                            'unity': unity['status']})

    rows = []
    for n, (m, u) in enumerate(itertools.zip_longest(events_of(mock), events_of(unity)),
                               start=1):
        row = {'n': n,
               'action': (m or u)['action'],
               'arguments': (m or u)['arguments'],
               'mock': None if m is None else m['action_happened'],
               'unity': None if u is None else u['action_happened'],
               'unity_world': None if u is None else u.get('world'),
               'code': '' if u is None else u.get('code', ''),
               'mock_reason': '' if m is None else m['reason'],
               'unity_reason': '' if u is None else u['reason'],
               'duration_s': None if u is None else u.get('duration_s')}
        row['same'] = (m is not None and u is not None and m['action'] == u['action']
                       and m['arguments'] == u['arguments']
                       and m['action_happened'] == u['action_happened'])
        if not row['same']:
            differences.append({'what': f'event {n}', 'mock': _event_text(m),
                                'unity': _event_text(u)})
        rows.append(row)

    mock_objects = {o['id']: o for o in mock['final_table']['objects']}
    unity_objects = {o['id']: o for o in unity['final_table']['objects']}
    objects = []
    for object_id in mock_objects:
        m, u = mock_objects[object_id], unity_objects.get(object_id)
        if u is None:
            continue
        for name in COMPARED_FIELDS:
            if m.get(name) != u.get(name):
                entry = {'object': object_id, 'field': name, 'mock': m.get(name),
                         'unity': u.get(name)}
                objects.append(entry)
                differences.append({'what': f'{object_id}.{name}', 'mock': m.get(name),
                                    'unity': u.get(name)})

    faults = {'mock': [f'{f["action"]}: {f["fault"]}' for f in mock['final_table']['faults']],
              'unity': [f'{f["action"]}: {f["fault"]}' for f in unity['final_table']['faults']]}
    if sorted(faults['mock']) != sorted(faults['unity']):
        differences.append({'what': 'faults', 'mock': faults['mock'], 'unity': faults['unity']})

    return {'status': {'mock': mock['status'], 'unity': unity['status'],
                       'same': mock['status'] == unity['status']},
            'events': rows, 'objects': objects, 'faults': faults,
            'differences': differences,
            'verdict': 'SAME' if not differences else 'DIFFERENT'}


def _event_text(event):
    if event is None:
        return '(no event)'
    arguments = ', '.join(f'{k}={v}' for k, v in event['arguments'].items())
    return (f'{event["action"]}({arguments}) '
            f'{"done" if event["action_happened"] else "refused"}')


def compare(tree_xml, scene_number, unity_mode, time_scale, client=None):
    """Run the tree on both worlds. Returns the comparison, or one with 'error' set."""
    scene = load_scene(scene_number)
    record = {'scene': scene_number, 'unity_mode': unity_mode, 'time_scale': time_scale,
              'tree': tree_xml}
    mock = execute(tree_xml, MockWorld.from_scene(scene))
    record['mock_result'] = mock
    try:
        world = UnityWorld.from_scene(scene, client=client, mode=unity_mode,
                                      time_scale=time_scale)
    except UnityError as error:
        record.update(error=str(error), verdict='ERROR')
        return record
    try:
        unity = execute(tree_xml, world)
    finally:
        world.disconnect()
    record['unity_result'] = unity
    record.update(compare_results(mock, unity))
    return record


# --- Printing ------------------------------------------------------------------------

def format_comparison(record):
    lines = [f'=== {record["scene"]} ({record["unity_mode"]} mode, time scale '
             f'{record["time_scale"]}) ' + '=' * 30]
    if record.get('error'):
        lines += [f'Mock:  {record["mock_result"]["status"]}', f'Unity: {record["error"]}',
                  'Verdict: ERROR']
        return '\n'.join(lines)
    status = record['status']
    lines.append(f'Status   mock {status["mock"]:<8} unity {status["unity"]:<8} '
                 f'{"same" if status["same"] else "DIFFERENT"}')
    lines.append('')
    lines.append(f'{"#":>2}  {"action":<56} {"mock":<8} {"unity":<8} {"code":<16} seconds')
    for row in record['events']:
        arguments = ', '.join(f'{v}' for v in row['arguments'].values())
        action = f'{row["action"]}({arguments})'
        unity = _ok_word(row['unity'])
        if row['unity_world'] == 'pipeline':
            unity += '*'
        seconds = '' if row['duration_s'] is None else f'{row["duration_s"]:.1f}'
        mark = '' if row['same'] else '  <-'
        lines.append(f'{row["n"]:>2}  {action[:56]:<56} {_ok_word(row["mock"]):<8} '
                     f'{unity:<8} {row["code"]:<16} {seconds}{mark}')
        for who in ('mock', 'unity'):
            if not row['same'] and row[f'{who}_reason']:
                lines.append(f'      {who}: {row[f"{who}_reason"]}')
    if any(row['unity_world'] == 'pipeline' for row in record['events']):
        lines.append('    * refused by the pipeline\'s rules; not sent to Unity')
    lines.append('')
    if record['objects']:
        lines.append('Objects that differ at the end:')
        for entry in record['objects']:
            lines.append(f'  {entry["object"]}.{entry["field"]}: mock {entry["mock"]!r}, '
                         f'unity {entry["unity"]!r}')
    else:
        lines.append('Objects that differ at the end: none')
    faults = record['faults']
    lines.append(f'Faults   mock: {", ".join(faults["mock"]) or "none"}    '
                 f'unity: {", ".join(faults["unity"]) or "none"}')
    count = len(record['differences'])
    lines.append('Verdict: SAME' if not count else f'Verdict: DIFFERENT ({count} difference'
                 f'{"s" if count != 1 else ""})')
    return '\n'.join(lines)


def _ok_word(value):
    return {True: 'done', False: 'refused', None: '-'}[value]


def summary_table(records):
    lines = ['', f'{"scene":<10} {"mock":<9} {"unity":<9} {"verdict":<10} differences']
    for record in records:
        if record.get('error'):
            lines.append(f'{record["scene"]:<10} {record["mock_result"]["status"]:<9} '
                         f'{"-":<9} {"ERROR":<10} {record["error"]}')
            continue
        what = '; '.join(f'{d["what"]}: mock {d["mock"]} / unity {d["unity"]}'
                         for d in record['differences']) or '-'
        lines.append(f'{record["scene"]:<10} {record["status"]["mock"]:<9} '
                     f'{record["status"]["unity"]:<9} {record["verdict"]:<10} {what}')
    return '\n'.join(lines)


def save(records, arguments):
    CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    path = CHECKS_DIR / f'{stamp}.json'
    path.write_text(json.dumps({'created_at': stamp, 'arguments': arguments,
                                'comparisons': records}, indent=2, default=str),
                    encoding='utf-8')
    return path


# --- The command ---------------------------------------------------------------------

def read_arguments(argv=None):
    parser = argparse.ArgumentParser(description='Run one tree on the mock world and in Unity.')
    parser.add_argument('tree', nargs='?', type=Path, help='an XML file; needs --scene')
    parser.add_argument('--scene', choices=config.SCENES, help='the scene to run it on')
    parser.add_argument('--run', help="a run folder or run id: its bt.xml, on that run's scene")
    parser.add_argument('--suite', type=Path, metavar='FOLDER',
                        help='every <scene>.xml in the folder, each on its scene')
    parser.add_argument('--unity-mode', choices=UNITY_MODES, default=config.UNITY_ACTION_MODE)
    parser.add_argument('--time-scale', type=int, choices=TIME_SCALES,
                        default=config.UNITY_TIME_SCALE)
    arguments = parser.parse_args(argv)
    given = sum(bool(x) for x in (arguments.tree, arguments.run, arguments.suite))
    if given != 1:
        parser.error('give one of: an XML file with --scene, --run, or --suite')
    if arguments.tree and not arguments.scene:
        parser.error('an XML file needs --scene')
    return arguments, parser


def suite_jobs(folder):
    """(scene, path) for every <scene>.xml in the folder, in the order of config.SCENES."""
    jobs = [(scene, folder / f'{scene}.xml') for scene in config.SCENES
            if (folder / f'{scene}.xml').is_file()]
    if not jobs:
        raise SystemExit(f'{folder} holds no <scene>.xml file')
    return jobs


def main(argv=None):
    arguments, parser = read_arguments(argv)
    if arguments.suite:
        jobs = suite_jobs(arguments.suite)
    elif arguments.run:
        stored = RunContext.find(arguments.run)
        if stored is None or not (stored.directory / 'bt.xml').is_file():
            parser.error(f'there is no run {arguments.run} with a bt.xml')
        scene = json.loads((stored.directory / 'summary.json').read_text())['scene']
        jobs = [(scene, stored.directory / 'bt.xml')]
    else:
        if not arguments.tree.is_file():
            parser.error(f'{arguments.tree} does not exist')
        jobs = [(arguments.scene, arguments.tree)]

    records = []
    for scene, path in jobs:
        if arguments.suite:
            try:
                input(f'\nOpen {scene} in Unity and press Play, then press Enter. ')
            except EOFError:
                print()
        record = compare(path.read_text(encoding='utf-8'), scene, arguments.unity_mode,
                         arguments.time_scale)
        record['file'] = str(path)
        records.append(record)
        print(format_comparison(record))
    if len(records) > 1:
        print(summary_table(records))
    saved = save(records, {k: str(v) for k, v in vars(arguments).items()})
    print(f'\nSaved to {saved}')
    return 0 if all(r.get('verdict') == 'SAME' for r in records) else 1


if __name__ == '__main__':
    sys.exit(main())
