"""One job of the evaluation: write one tree with the pipeline's own loop, then test it.

A job is one call of ``GenerationLoopStage`` (the same loop the window uses), for one
command, in one mode, in one round, and for the Dynamic creator one version of the table:

| Mode                           | Jobs per command and round | Table the LLM sees           | Tree tested on  |
|--------------------------------|----------------------------|------------------------------|-----------------|
| static_creator                 | 1                          | none                         | all 10 versions |
| static_creator_dynamic_judge   | 1                          | the judge sees version 1     | all 10 versions |
| dynamic_creator                | 10, one per version        | the creator sees its version | its version     |

A fourth way needs no LLM call: ``dynamic_creator_one_tree`` takes the Dynamic creator's
tree of version 1 and tests it on all 10 versions. The job of version 1 does that test.

In the Static creator & Dynamic judge mode every tree that passed the syntax check is
tested on all 10 versions, not only the final one, so the judge's effect can be measured.
"""

import datetime
import json
import shutil
import time
from collections import namedtuple
from pathlib import Path

import config
from evaluation import hard_set, outcomes
from evaluation.study_set import COMMANDS, PRACTICE, scene_of, versions
from modules.loop_stage import GenerationLoopStage
from modules.mock_world import MockWorld
from modules.scene import load_scene

MODES = ('static_creator', 'static_creator_dynamic_judge', 'dynamic_creator')
WAYS = ('static_creator', 'static_creator_dynamic_judge', 'dynamic_creator',
        'dynamic_creator_one_tree')
VERSIONS = 10

SETS = {'practice': PRACTICE, 'study': COMMANDS, 'hard': hard_set.COMMANDS}

Job = namedtuple('Job', 'round mode command version')   # version: None or 1..10


def jobs_of_command(round_number, command):
    """The 12 jobs of one command in one round, in the fixed order (shuffled by the runner)."""
    jobs = [Job(round_number, 'static_creator', command, None),
            Job(round_number, 'static_creator_dynamic_judge', command, None)]
    jobs += [Job(round_number, 'dynamic_creator', command, v) for v in range(1, VERSIONS + 1)]
    return jobs


def folder_of(job):
    """The job's folder, relative to the results folder."""
    path = Path('jobs') / job.mode / f'round_{job.round}' / f'command_{job.command.number}'
    return path / f'version_{job.version:02d}' if job.version else path


def calls_range(commands, rounds):
    """The lowest and highest number of LLM calls without syntax repairs or format retries:
    a judge job takes 2 calls when its first tree is accepted and 6 when it is rejected
    JUDGE_REJECTION_LIMIT times."""
    per_command_low = 1 + 2 + VERSIONS
    per_command_high = 1 + 2 * config.JUDGE_REJECTION_LIMIT + VERSIONS
    n = len(commands) * rounds
    return n * per_command_low, n * per_command_high


def worst_case_calls(job):
    """The most LLM calls one job can make: syntax repairs and judge format retries too."""
    if job.mode != 'static_creator_dynamic_judge':
        return config.SYNTAX_FAILURE_LIMIT
    creator = config.SYNTAX_FAILURE_LIMIT - 1 + config.JUDGE_REJECTION_LIMIT
    judge = config.JUDGE_REJECTION_LIMIT * (1 + config.JUDGE_FORMAT_RETRIES)
    return creator + judge


# --- The tables -----------------------------------------------------------------------

_tables = {}


def tables_of(command):
    """[(what changes, objects, scene)] for the 10 versions of the command's table, made
    once per table. objects go into MockWorld(objects); scene is what the LLM is shown.

    The practice and study sets use the lab scenes (load_scene, study_set.versions); the
    hard set has its own tables, with no scene file and no photo (hard_set.tables)."""
    source = outcomes.set_module(command)
    key = (source.__name__, command.scene)
    if key not in _tables:
        if source is hard_set:
            _tables[key] = hard_set.tables(command)
        else:
            scene = load_scene(command.scene)
            start = MockWorld.from_scene(scene).objects
            _tables[key] = [(change, objects, scene_of(scene, objects))
                            for change, objects in versions(command.scene, start)]
    return _tables[key]


def shown_table(command, version):
    """Version ``version`` (1..10) of the command's table as a Scene: what the LLM sees."""
    return tables_of(command)[version - 1][2]


# --- The job's folder -------------------------------------------------------------------

class JobContext:
    """The write methods of RunContext, for one job's folder.

    ``llm_calls`` is filled by ``modules.llm.ask``: one entry per call, with its tokens.
    The long system prompt is not saved with every call: it is saved once in the results
    folder's ``prompts/``, and the call's folder gets ``system_prompt.ref`` naming that file.
    """

    def __init__(self, directory, prompts_dir):
        self.directory = Path(directory)
        self.prompts_dir = Path(prompts_dir)
        self.llm_calls = []

    def path(self, name):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def write_text(self, name, text):
        if Path(name).name == 'system_prompt.txt':
            return self._write_prompt(name, str(text))
        path = self.path(name)
        path.write_text(str(text), encoding='utf-8')
        return path

    def write_json(self, name, payload):
        path = self.path(name)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str),
                        encoding='utf-8')
        return path

    def _write_prompt(self, name, text):
        import hashlib
        role = 'judge' if '/judge/' in f'/{name}' else 'creator'
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]
        prompt = self.prompts_dir / f'{role}_{digest}.txt'
        if not prompt.exists():
            self.prompts_dir.mkdir(parents=True, exist_ok=True)
            prompt.write_text(text, encoding='utf-8')
        self.path(str(Path(name).with_suffix('.ref'))).write_text(
            f'prompts/{prompt.name}\n', encoding='utf-8')
        return prompt


# --- Running a job ----------------------------------------------------------------------

def _rows(way, command, tree_xml, version_numbers, attempt, is_final):
    """Test one tree on the given versions: one row per version."""
    all_versions = tables_of(command)
    rows = []
    for v in version_numbers:
        change, objects, _ = all_versions[v - 1]
        result = (outcomes.run_tree(command, tree_xml, objects) if tree_xml is not None
                  else dict(outcomes.NO_TREE))
        rows.append({'way': way, 'version': v, 'change': change, 'attempt': attempt,
                     'is_final': is_final, **result})
    return rows


def _attempt_entry(attempt):
    form = attempt.get('judge_form')
    return {'n': attempt['n'], 'kind': attempt['kind'],
            'syntax_passed': attempt.get('syntax_passed'),
            'syntax_errors': attempt.get('syntax_errors'),
            'judge_verdict': form['verdict'] if form else None,
            'judge_errors': form['errors'] if form else None,
            'judge_reason': form['reason'] if form else None,
            'judge_calls': len(attempt.get('judge_replies') or [])}


def run_job(job, directory, prompts_dir):
    """Write the tree of one job into ``directory`` and test it. Returns job.json's content.

    An exception (an API error, for example) is not caught here: the runner retries the
    job, and the folder of a job that did not finish is thrown away.
    """
    command = job.command
    shown = shown_table(command, job.version or 1)
    context = JobContext(directory, prompts_dir)
    payload = {
        'scene_object': shown, 'scene': command.scene, 'command': command.text,
        'mode': job.mode, 'ontology': True,
        'generation_model': config.BT_GENERATION_MODEL, 'judge_model': config.JUDGE_MODEL,
        'generation_reasoning_effort': config.BT_GENERATION_REASONING_EFFORT,
        'judge_reasoning_effort': config.JUDGE_REASONING_EFFORT,
    }
    started = datetime.datetime.now()
    clock = time.time()
    GenerationLoopStage().execute(context, payload)
    record = payload['loop_record']
    attempts = record['attempts']
    final = attempts[-1] if record['accepted_tree'] is not None else None
    final_code = final['code'] if final else None
    if final_code is None and (directory / 'bt.xml').exists():
        (directory / 'bt.xml').unlink()

    all_versions = list(range(1, VERSIONS + 1))
    rows = []
    if job.mode == 'static_creator':
        rows = _rows(job.mode, command, final_code, all_versions,
                     final['n'] if final else None, True)
    elif job.mode == 'static_creator_dynamic_judge':
        for attempt in attempts:
            if attempt.get('syntax_passed'):
                rows += _rows(job.mode, command, attempt['code'], all_versions, attempt['n'],
                              final is not None and attempt['n'] == final['n'])
        if final is None:
            rows += _rows(job.mode, command, None, all_versions, None, True)
    else:
        rows = _rows(job.mode, command, final_code, [job.version],
                     final['n'] if final else None, True)
        if job.version == 1:
            rows += _rows('dynamic_creator_one_tree', command, final_code, all_versions,
                          final['n'] if final else None, True)

    calls = context.llm_calls
    return {
        'round': job.round, 'mode': job.mode, 'command': command.number,
        'command_text': command.text, 'scene': command.scene, 'level': command.level,
        'version': job.version,
        'change': tables_of(command)[job.version - 1][0] if job.version else None,
        'table_shown': (f'tables/{command.scene}_version_{job.version or 1:02d}.txt'
                        if job.mode != 'static_creator' else None),
        'status': record['status'], 'counts': record['counts'],
        'attempts': [_attempt_entry(a) for a in attempts],
        'final_attempt': final['n'] if final else None,
        'tokens': {key: sum(c.get(key) or 0 for c in calls) for key in
                   ('input_tokens', 'cached_input_tokens', 'output_tokens',
                    'reasoning_tokens')},
        'llm_seconds': round(sum(c.get('seconds') or 0 for c in calls), 3),
        'wall_seconds': round(time.time() - clock, 3),
        'started': started.isoformat(timespec='seconds'),
        'finished': datetime.datetime.now().isoformat(timespec='seconds'),
        'llm_calls': calls,
        'results': rows,
    }


def write_job(job, results_dir):
    """Run a job in a temporary folder and rename it when it is complete.

    Returns job.json's content. A job whose folder already holds job.json is complete and
    is never run again. On an exception the temporary folder is removed and the exception
    goes to the caller.
    """
    final_dir = results_dir / folder_of(job)
    temporary = final_dir.parent / f'.tmp_{final_dir.name}'
    if temporary.exists():
        shutil.rmtree(temporary)
    temporary.mkdir(parents=True)
    try:
        data = run_job(job, temporary, results_dir / 'prompts')
        (temporary / 'job.json').write_text(
            json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding='utf-8')
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    temporary.rename(final_dir)
    return data


def is_complete(job, results_dir):
    return (results_dir / folder_of(job) / 'job.json').is_file()
