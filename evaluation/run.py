"""Run the evaluation: every command, every mode, every version of the table.

    python -m evaluation.run --set practice --rounds 1 --name small_test
    python -m evaluation.run --set study --rounds 5 --name study_1
    python -m evaluation.run --set hard --rounds 1 --name hard_1

    --resume      continue a stopped run (the same name; set and rounds come from it).
                  With --rounds N larger than the run's rounds it adds rounds; the rounds
                  already run stay as they are. Nothing else may change.
    --dry-run     print the number of jobs and of LLM calls, call nothing
    --fake        no API: the replies are the correct trees (study_trees.py, or
                  hard_trees.RIGHT for the hard set), and the judge always accepts
    --max-calls   stop before a job that could take the run above this many LLM calls

Everything goes into evaluation/results/<name>/ (see evaluation/store.py). The jobs run
one at a time, round by round and command by command; inside a command the jobs of the
three modes run in a random order, seeded with the round number, so that a slow hour of
the API hits all modes alike.
"""

import argparse
import json
import random
import sys
import time
import traceback
import types

import config
from core import logging_setup
from evaluation import jobs, store
from evaluation.jobs import SETS
from modules import llm

RETRIES = 3                     # an API error: the job is tried again up to 3 times
PAUSES = (15, 60, 180)          # seconds before each retry
# Errors that no retry can fix: the run stops.
FATAL_CODES = ('insufficient_quota', 'credit_balance_exhausted', 'model_not_found',
               'invalid_api_key')


class StopRun(Exception):
    """The run must stop: no credits, no such model, no key, or the call limit."""


def say(text):
    print(text, flush=True)


def quiet_console():
    """The pipeline logs every step at INFO; the runner prints its own progress."""
    for handler in logging_setup.logging.getLogger(logging_setup.ROOT_LOGGER_NAME).handlers:
        if type(handler) is logging_setup.logging.StreamHandler:
            handler.setLevel(logging_setup.logging.WARNING)


# --- The fake API -------------------------------------------------------------------------

def install_fake(commands):
    """Replace the OpenAI client: the creator answers with the correct tree of
    study_trees.py, the judge accepts every tree. Nothing goes over the network."""
    from evaluation import hard_set, hard_trees
    from evaluation.outcomes import set_module
    from evaluation.study_trees import TREES
    trees = {command.text: (hard_trees.RIGHT[command.number] if set_module(command) is hard_set
                            else TREES[command.number][0]) for command in commands}

    def usage(prompt, answer):
        return types.SimpleNamespace(
            input_tokens=len(prompt) // 4, output_tokens=len(answer) // 4,
            total_tokens=len(prompt) // 4 + len(answer) // 4,
            input_tokens_details=types.SimpleNamespace(cached_tokens=0),
            output_tokens_details=types.SimpleNamespace(reasoning_tokens=0),
            model_dump=lambda: {})

    def create(**arguments):
        text = arguments['input'][0]['content'][-1]['text']
        if 'text' in arguments:     # the judge asks for its form as structured output
            answer = json.dumps({'analysis': 'fake judge', 'verdict': 'accept',
                                 'errors': [], 'reason': ''})
        else:
            command = text.splitlines()[0].removeprefix('COMMAND: ')
            answer = f'```xml\n{trees[command]}\n```'
        return types.SimpleNamespace(output_text=answer, model='fake',
                                     usage=usage(arguments['instructions'], answer))

    class FakeClient:
        def __init__(self, api_key=None):
            self.responses = types.SimpleNamespace(create=create)

    sys.modules['openai'] = types.SimpleNamespace(OpenAI=FakeClient)
    llm.load_api_key = lambda: 'fake'


# --- Errors -------------------------------------------------------------------------------

def is_fatal(error):
    """True for an error no retry can fix."""
    text = ' '.join(str(e) for e in (error, error.__cause__) if e is not None)
    if 'No OpenAI API key' in text or 'Incorrect API key' in text:
        return True
    if 'does not exist' in text and 'model' in text:
        return True
    return any(code in text for code in FATAL_CODES)


def run_with_retries(job, results_dir, fake, errors):
    """Run a job; on an error try again up to RETRIES times. Returns job.json's content,
    or None when every try failed (the error is in errors.log; --resume tries again)."""
    for attempt in range(RETRIES + 1):
        try:
            return jobs.write_job(job, results_dir)
        except KeyboardInterrupt:
            raise
        except Exception as error:  # noqa: BLE001 - an API error is not a result
            if is_fatal(error):
                raise StopRun(llm.readable_error(error.__cause__ or error)
                              if error.__cause__ else str(error)) from error
            where = store.job_label(job)
            store.log_error(results_dir, where, attempt + 1, error,
                            traceback.format_exc(limit=3))
            errors.append(where)
            if attempt < RETRIES:
                pause = 0 if fake else PAUSES[attempt]
                say(f'  error in {where} (try {attempt + 1}): {error}; '
                    f'trying again in {pause} s')
                time.sleep(pause)
    say(f'  {store.job_label(job)} failed {RETRIES + 1} times; --resume tries it again')
    return None


# --- The run ------------------------------------------------------------------------------

def plan(commands, rounds):
    """Every job, in the order they run."""
    order = []
    for round_number in range(1, rounds + 1):
        rng = random.Random(round_number)
        for command in commands:
            round_jobs = jobs.jobs_of_command(round_number, command)
            rng.shuffle(round_jobs)
            order += round_jobs
    return order


def parse(argv):
    parser = argparse.ArgumentParser(prog='python -m evaluation.run', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--set', choices=sorted(SETS))
    parser.add_argument('--rounds', type=int)
    parser.add_argument('--name', required=True)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--fake', action='store_true')
    parser.add_argument('--max-calls', type=int)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    results_dir = store.RESULTS_DIR / args.name

    if args.dry_run:
        if not args.set or not args.rounds:
            sys.exit('--dry-run needs --set and --rounds')
        commands = SETS[args.set]
        low, high = jobs.calls_range(commands, args.rounds)
        say(f'{args.set}, {args.rounds} round(s): {len(plan(commands, args.rounds))} jobs, '
            f'{low} to {high} LLM calls without repairs. Nothing was called.')
        return 0

    try:
        store.require_committed_code()
        if args.resume:
            settings = store.open_for_resume(results_dir, args)
        else:
            if not args.set or not args.rounds:
                sys.exit('A new run needs --set and --rounds.')
            settings = store.create(results_dir, args)
    except store.StoreError as error:
        sys.exit(str(error))

    commands, rounds = SETS[settings['set']], settings['rounds']
    quiet_console()
    if settings['fake']:
        install_fake(commands)
    else:
        try:
            llm.load_api_key()
        except Exception as error:  # noqa: BLE001
            sys.exit(f'Stopped: {error}')

    order = plan(commands, rounds)
    done_calls = store.calls_so_far(results_dir)
    errors = []
    say(f'{args.name}: {len(order)} jobs, {sum(jobs.is_complete(j, results_dir) for j in order)}'
        f' already complete, {done_calls} LLM calls so far')
    try:
        if args.resume:
            store.commit_resume(results_dir, args.name, settings)
        for round_number in range(1, rounds + 1):
            round_jobs = [j for j in order if j.round == round_number]
            ran = False     # a round that was complete before this run is not committed again
            for job in round_jobs:
                if jobs.is_complete(job, results_dir):
                    continue
                if args.max_calls and done_calls + jobs.worst_case_calls(job) > args.max_calls:
                    raise StopRun(f'the next job could take the run above {args.max_calls} '
                                  f'LLM calls ({done_calls} so far)')
                data = run_with_retries(job, results_dir, settings['fake'], errors)
                if data is None:
                    continue
                ran = True
                done_calls += len(data['llm_calls'])
                complete = sum(jobs.is_complete(j, results_dir) for j in order)
                say(f'[{complete}/{len(order)}] {store.job_label(job)}: {data["status"]}, '
                    f'{len(data["llm_calls"])} call(s), {done_calls} in all')
            if ran:
                store.finish_round(results_dir, args.name, round_number, settings)
    except StopRun as stop:
        store.refresh(results_dir)
        say(f'Stopped: {stop}')
        return 2
    except KeyboardInterrupt:
        store.refresh(results_dir)
        say('Interrupted. Continue with --resume.')
        return 130
    missing = len(order) - sum(jobs.is_complete(j, results_dir) for j in order)
    say(f'Finished: {len(order) - missing} of {len(order)} jobs complete'
        + (f', {missing} missing (run again with --resume)' if missing else '')
        + f'. Results in {results_dir}')
    return 0 if not missing else 1


if __name__ == '__main__':
    sys.exit(main())
