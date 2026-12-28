"""The results folder of one evaluation run: evaluation/results/<name>/.

Nothing gets lost:
- a folder that exists is never started again; only --resume continues it;
- a job is written into a temporary folder and renamed when it is complete
  (evaluation/jobs.py), so --resume skips every complete job and repeats the others;
- runs.csv, llm_calls.csv and the summary are built only from jobs/, so they can always
  be made again (python -m evaluation.summary <name>);
- a run does not start or resume with uncommitted code, and does not resume when the
  prompts, the study files or the settings differ from the ones at the start;
- the API key is never written anywhere.
"""

import csv
import datetime
import hashlib
import json
import platform
import shutil
import subprocess
from importlib import metadata

import config
from evaluation import jobs

RESULTS_DIR = config.PIPELINE_ROOT / 'evaluation' / 'results'
RESULTS_PREFIX = 'evaluation/results/'

# The files whose content must not change while a run is going.
FINGERPRINT_GLOBS = ('modes/**/*.txt', 'prompts/**/*.txt', 'ontology/ontology.json',
                     'evaluation/study_set.py', 'evaluation/study_trees.py',
                     'evaluation/hard_set.py', 'evaluation/hard_trees.py')

RUNS_COLUMNS = ('round', 'way', 'command', 'scene', 'level', 'version', 'change',
                'tree_status', 'table_right', 'outcome', 'job_folder', 'attempt', 'is_final')
CALLS_COLUMNS = ('round', 'mode', 'command', 'version', 'attempt', 'role', 'input_tokens',
                 'cached_input_tokens', 'output_tokens', 'reasoning_tokens', 'seconds',
                 'model', 'model_reported', 'time', 'job_folder')


class StoreError(Exception):
    """A run cannot start or resume; the message says why."""


# --- git ----------------------------------------------------------------------------------

def _git(*arguments):
    return subprocess.run(['git', *arguments], cwd=config.PIPELINE_ROOT, check=True,
                          capture_output=True, text=True).stdout


def require_committed_code():
    """Refuse to run with changes that are not committed, results folders aside."""
    changed = [line[3:] for line in _git('status', '--porcelain', '--untracked-files=all')
               .splitlines() if not line[3:].strip('"').startswith(RESULTS_PREFIX)]
    if changed:
        listed = ', '.join(changed[:8]) + (' …' if len(changed) > 8 else '')
        raise StoreError(f'The code has changes that are not committed: {listed}. '
                         f'Commit them first.')


def commit_results(results_dir, message):
    """Commit only this results folder. Returns the new commit, or None if nothing changed."""
    relative = str(results_dir.relative_to(config.PIPELINE_ROOT))
    _git('add', '--', relative)
    if not _git('status', '--porcelain', '--', relative).strip():
        return None
    _git('commit', '-q', '-m',
         f'{message}\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>',
         '--', relative)
    return _git('rev-parse', '--short', 'HEAD').strip()


# --- settings -----------------------------------------------------------------------------

def fingerprint():
    """sha256 of every prompt file, the ontology and the two study files."""
    files = sorted({path for pattern in FINGERPRINT_GLOBS
                    for path in config.PIPELINE_ROOT.glob(pattern) if path.is_file()})
    return {str(path.relative_to(config.PIPELINE_ROOT)):
            hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def compared_settings(set_name, rounds, fake):
    """The settings a resumed run must share with its start."""
    return {
        'set': set_name, 'rounds': rounds, 'fake': fake, 'ontology': True,
        'model': config.BT_GENERATION_MODEL, 'judge_model': config.JUDGE_MODEL,
        'creator_reasoning_effort': config.BT_GENERATION_REASONING_EFFORT,
        'judge_reasoning_effort': config.JUDGE_REASONING_EFFORT,
        'creator_temperature': config.BT_GENERATION_TEMPERATURE,
        'judge_temperature': config.JUDGE_TEMPERATURE,
        'judge_structured_output': config.JUDGE_USE_STRUCTURED_OUTPUT,
        'scene_image_sent': config.BT_GENERATION_SEND_SCENE_IMAGE,
        'limits': {'syntax_failure_limit': config.SYNTAX_FAILURE_LIMIT,
                   'judge_rejection_limit': config.JUDGE_REJECTION_LIMIT,
                   'judge_format_retries': config.JUDGE_FORMAT_RETRIES,
                   'execution_max_ticks': config.EXECUTION_MAX_TICKS},
        'prices_per_million_tokens': config.EVALUATION_PRICES,
    }


def _versions_of_packages():
    found = {'python': platform.python_version(), 'platform': platform.platform()}
    for package in ('openai', 'py_trees', 'customtkinter', 'pillow'):
        try:
            found[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            found[package] = None
    return found


def read_settings(results_dir):
    return json.loads((results_dir / 'settings.json').read_text(encoding='utf-8'))


def write_settings(results_dir, settings):
    (results_dir / 'settings.json').write_text(
        json.dumps(settings, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def create(results_dir, args):
    """Make the folder of a new run. Refuses a folder that exists."""
    if results_dir.exists():
        raise StoreError(f'{results_dir} exists already. Continue it with --resume, or '
                         f'choose another name. Nothing was changed.')
    commands = jobs.SETS[args.set]
    settings = {
        'name': results_dir.name,
        'started': datetime.datetime.now().isoformat(timespec='seconds'),
        'git_commit': _git('rev-parse', 'HEAD').strip(),
        **compared_settings(args.set, args.rounds, args.fake),
        'commands': [c.number for c in commands],
        'jobs': len(commands) * args.rounds * (2 + jobs.VERSIONS),
        'llm_calls_without_repairs': list(jobs.calls_range(commands, args.rounds)),
        'max_calls': args.max_calls,
        'model_reported': [],
        'packages': _versions_of_packages(),
        'fingerprint': fingerprint(),
        'resumes': [],
    }
    results_dir.mkdir(parents=True)
    write_settings(results_dir, settings)
    (results_dir / 'errors.log').write_text('', encoding='utf-8')
    write_tables(results_dir, commands)
    write_readme(results_dir)
    return settings


def open_for_resume(results_dir, args):
    """Check that a stopped run may go on, and clear the folders of unfinished jobs."""
    if not (results_dir / 'settings.json').is_file():
        raise StoreError(f'There is no run to resume in {results_dir}.')
    settings = read_settings(results_dir)
    if args.set is not None and args.set != settings['set']:
        raise StoreError(f'This run was started with --set {settings["set"]}, not {args.set}.')
    # The one change a resume allows: more rounds. The rounds already run stay as they are.
    more_rounds = args.rounds is not None and args.rounds != settings['rounds']
    if more_rounds and args.rounds < settings['rounds']:
        raise StoreError(f'This run has --rounds {settings["rounds"]}; a resume can add '
                         f'rounds, not remove them ({args.rounds}).')
    if args.fake != settings['fake']:
        raise StoreError(f'This run was started {"with" if settings["fake"] else "without"} '
                         f'--fake; resume it the same way.')
    now = compared_settings(settings['set'], settings['rounds'], settings['fake'])
    # Everything but the number of rounds is checked against the start of the run.
    changed = [key for key in now if now[key] != settings.get(key)]
    files_then, files_now = settings['fingerprint'], fingerprint()
    # A study file that did not exist at the start (the hard set, for a run made before it)
    # cannot have changed what the run does.
    changed += [path for path in sorted(set(files_then) | set(files_now))
                if files_then.get(path) != files_now.get(path)
                and not (path not in files_then and path.startswith('evaluation/'))]
    if changed:
        raise StoreError('Not resumed: these differ from the start of the run: '
                         + ', '.join(changed))
    for temporary in (results_dir / 'jobs').rglob('.tmp_*') if (results_dir / 'jobs').exists() else ():
        if temporary.is_dir():
            shutil.rmtree(temporary)
    resume = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
              'git_commit': _git('rev-parse', 'HEAD').strip(),
              'max_calls': args.max_calls}
    if more_rounds:
        commands = jobs.SETS[settings['set']]
        resume['rounds'] = {'from': settings['rounds'], 'to': args.rounds}
        settings['rounds'] = args.rounds
        settings['jobs'] = len(commands) * args.rounds * (2 + jobs.VERSIONS)
        settings['llm_calls_without_repairs'] = list(jobs.calls_range(commands, args.rounds))
    settings['resumes'].append(resume)
    write_settings(results_dir, settings)
    return settings


def write_tables(results_dir, commands):
    """The object list of every version of every scene in the set, as the LLM sees it."""
    folder = results_dir / 'tables'
    folder.mkdir(exist_ok=True)
    first_of_table = {}
    for command in commands:
        first_of_table.setdefault(command.scene, command)
    for scene, command in sorted(first_of_table.items()):
        for version in range(1, jobs.VERSIONS + 1):
            (folder / f'{scene}_version_{version:02d}.txt').write_text(
                jobs.shown_table(command, version).objects_block() + '\n', encoding='utf-8')


# --- errors -------------------------------------------------------------------------------

def job_label(job):
    label = f'round {job.round}, {job.mode}, command {job.command.number}'
    return f'{label}, version {job.version}' if job.version else label


def log_error(results_dir, where, try_number, error, trace):
    cause = f' (caused by {type(error.__cause__).__name__}: {error.__cause__})' \
        if error.__cause__ else ''
    stamp = datetime.datetime.now().isoformat(timespec='seconds')
    with open(results_dir / 'errors.log', 'a', encoding='utf-8') as log:
        log.write(f'{stamp}  {where}  try {try_number}: {type(error).__name__}: '
                  f'{error}{cause}\n')
        log.write(''.join(f'    {line}\n' for line in trace.rstrip().splitlines()))


# --- reading the jobs ---------------------------------------------------------------------

def read_jobs(results_dir):
    """[(folder relative to the results folder, job.json's content)] of every complete job."""
    found = []
    for path in sorted((results_dir / 'jobs').rglob('job.json')):
        if any(part.startswith('.tmp_') for part in path.parts):
            continue
        found.append((str(path.parent.relative_to(results_dir)),
                      json.loads(path.read_text(encoding='utf-8'))))
    return found


def calls_so_far(results_dir):
    return sum(len(data['llm_calls']) for _, data in read_jobs(results_dir))


def _attempt_and_role(tag):
    """'attempts/02/generation' -> (2, 'creator'); 'attempts/02/judge/01' -> (2, 'judge')."""
    parts = tag.split('/')
    attempt = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    return attempt, 'judge' if 'judge' in parts else 'creator'


def runs_rows(found):
    rows = []
    for folder, data in found:
        for result in data['results']:
            rows.append({'round': data['round'], 'command': data['command'],
                         'scene': data['scene'], 'level': data['level'],
                         'job_folder': folder, **result})
    return rows


def calls_rows(found):
    rows = []
    for folder, data in found:
        for call in data['llm_calls']:
            attempt, role = _attempt_and_role(call['tag'])
            rows.append({'round': data['round'], 'mode': data['mode'],
                         'command': data['command'], 'version': data['version'],
                         'attempt': attempt, 'role': role, 'job_folder': folder,
                         **{key: call.get(key) for key in CALLS_COLUMNS if key in call}})
    return rows


def _write_csv(path, columns, rows):
    with open(path, 'w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def refresh(results_dir):
    """Build runs.csv, llm_calls.csv, the summary and README.md again from jobs/."""
    from evaluation import summary
    found = read_jobs(results_dir)
    _write_csv(results_dir / 'runs.csv', RUNS_COLUMNS, runs_rows(found))
    _write_csv(results_dir / 'llm_calls.csv', CALLS_COLUMNS, calls_rows(found))
    settings = read_settings(results_dir)
    reported = sorted({str(call.get('model_reported')) for _, data in found
                       for call in data['llm_calls']})
    if reported != settings.get('model_reported'):
        settings['model_reported'] = reported
        write_settings(results_dir, settings)
    summary.write(results_dir, settings, found)
    write_readme(results_dir, found)


def commit_resume(results_dir, name, settings):
    """At a resume: rebuild the files and commit the changed settings (not for a fake run),
    as "Results: <name>, resumed", or "…, resumed with N rounds" when rounds were added."""
    refresh(results_dir)
    if settings['fake']:
        return
    added = settings['resumes'][-1].get('rounds') if settings['resumes'] else None
    message = f'Results: {name}, resumed' + (f' with {added["to"]} rounds' if added else '')
    commit = commit_results(results_dir, message)
    if commit:
        print(f'committed {commit}: {message}', flush=True)


def finish_round(results_dir, name, round_number, settings):
    """After a round: rebuild the files, and commit the folder (not for a fake run)."""
    refresh(results_dir)
    if not settings['fake']:
        commit = commit_results(results_dir, f'Results: {name}, round {round_number}')
        if commit:
            print(f'committed {commit}: Results: {name}, round {round_number}', flush=True)


# --- README.md ----------------------------------------------------------------------------

def write_readme(results_dir, found=None):
    settings = read_settings(results_dir)
    found = read_jobs(results_dir) if found is None else found
    calls = sum(len(data['llm_calls']) for _, data in found)
    errors = (results_dir / 'errors.log').read_text(encoding='utf-8').count('  try ')
    state = ('complete' if len(found) == settings['jobs']
             else f'not complete: {len(found)} of {settings["jobs"]} jobs')
    text = f'''# Evaluation run `{settings["name"]}`

The question of the study: should a robot keep **one** tree when the table changes, or ask
the LLM for a **new** tree every time? This run gives every command of the
`{settings["set"]}` set to the three modes, {settings["rounds"]} round(s), and checks every
tree on the 10 versions of its table (`evaluation/study_set.py`).

{"**A fake run: no API was called. The replies are the correct trees of `evaluation/study_trees.py`, and the judge always accepts.**" if settings["fake"] else ""}

| | |
|---|---|
| State | {state} |
| LLM calls | {calls} |
| API errors in `errors.log` | {errors} |
| Started | {settings["started"]} at commit `{settings["git_commit"][:10]}` |
| Model asked for | `{settings["model"]}`, reasoning effort `{settings["creator_reasoning_effort"]}` (creator) and `{settings["judge_reasoning_effort"]}` (judge) |
| Model the API reported | {", ".join(f"`{m}`" for m in settings.get("model_reported", [])) or "-"} |
| Resumed | {len(settings.get("resumes", []))} time(s) |

Continue a stopped run with `python -m evaluation.run --name {settings["name"]} --resume`{" --fake" if settings["fake"] else ""}.
Make the CSV files and the summary again with `python -m evaluation.summary {settings["name"]}`.

## Files

| File | What it holds |
|---|---|
| `README.md` | this page |
| `settings.json` | date, git commit, model asked for and model the API reported, efforts, limits, rounds, prices, package versions, and the sha256 of every prompt and study file (a resume is refused when one differs) |
| `summary.md` | the metrics as tables, for people |
| `summary.csv` | the same numbers, for a program |
| `runs.csv` | one line for every tree on every table: round, way, command, scene, level, version, change, tree_status, table_right, outcome, job_folder; for the judge mode also attempt and is_final (the metrics use only is_final lines) |
| `llm_calls.csv` | one line for every LLM call: round, mode, command, version, attempt, role (creator or judge), input, cached input, output and reasoning tokens, seconds, model asked for, model reported, time |
| `errors.log` | API errors; each failed job was tried again up to 3 times, and `--resume` tries it once more |
| `prompts/` | every exact system prompt, each once: `creator_<sha>.txt`, `judge_<sha>.txt`. A call's folder has `system_prompt.ref` naming its file |
| `tables/` | the object list of every version of every scene in the set, exactly as the LLM sees it, for example `scene1_version_03.txt` |
| `jobs/<mode>/round_<n>/command_<c>/` | one job of the Static creator, or of the Static creator & Dynamic judge |
| `jobs/dynamic_creator/round_<n>/command_<c>/version_<vv>/` | one job of the Dynamic creator, for one version of the table |

In a job folder: `job.json` (command, version, status, attempts, tokens, seconds, start and
end time, every LLM call, and the result of every tree on every table), `bt.xml` (the final
tree, if there is one) and `attempts/NN/` (every reply of the creator and the judge, every
tree, every syntax report and judge form).

## Outcomes

| The tree says | The table is | `outcome` |
|---|---|---|
| SUCCESS | right | `right` |
| SUCCESS | wrong | `goal_mismatch` |
| anything else | right or wrong | `failure` |
| no tree: the judge or the syntax check stopped the run | - | `no_tree`, on every table of the job |

Only `right` counts as a success. An API error is not a result: it is in `errors.log`.
'''
    (results_dir / 'README.md').write_text(text, encoding='utf-8')
