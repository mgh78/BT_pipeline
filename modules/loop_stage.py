"""The pipeline stage that runs the generation loop.

Scene and Command stay a straight sequence; this one stage replaces what used to be
Generator → Syntax check, and adds the semantic judge and the repairs:

    Scene → Command → [ Generator → Syntax check → Judge ] → Graph

It owns the artifacts of every attempt, so nothing a run produces is overwritten when
a tree is sent back for repair.
"""

import datetime

import config
from core import logging_setup
from core.pipeline import Stage, StageError, StageStatus
from modules import loop, modes
from modules.generator import BTGenerator, as_document
from modules.judge import SemanticJudge, form_summary
from modules.tester import SyntaxTestStage

# Which run statuses count as a success for the stage's own state.
SUCCESS = {'accepted', 'no_judge'}

# What to tell the user for each way a run can end.
STATUS_TEXT = {
    'accepted': 'the judge accepted the tree',
    'no_judge': 'no judge in this mode — the tree was not judged',
    'failed_judge_cap': 'the judge rejected every tree',
    'failed_syntax_cap': 'no tree passed the syntax check',
    'judge_error': 'the judge never returned a valid form',
    'error': 'the run stopped with an error',
}


class GenerationLoopStage(Stage):
    """Generate, check and judge until a tree is accepted or a cap is reached."""

    name = 'loop'
    title = 'Generation loop'
    description = 'Generate a tree, check it, judge it, and repair it until it is accepted.'

    def execute(self, context, payload):
        scene = payload.get('scene_object')
        if scene is None:
            raise StageError('Run the scene stage first.')

        command = (payload.get('command') or '').strip()
        if not command:
            raise StageError('There is no command to generate a tree from.')
        payload['generator_input'] = command

        mode = modes.get(payload.get('mode') or config.DEFAULT_MODE)
        payload['mode'], payload['mode_title'] = mode.id, mode.title
        self.log.info('mode: %s', mode.title)
        # Without the ontology the prompts leave out its classes, dispositions and areas,
        # and the syntax check refuses them.
        use_ontology = payload.get('ontology', True) is not False
        payload['ontology'] = use_ontology
        self.log.info('ontology: %s', 'with' if use_ontology else 'without')

        generator = BTGenerator(
            mode,
            model=payload.get('generation_model'),
            reasoning_effort=payload.get('generation_reasoning_effort'),
            use_ontology=use_ontology)
        tester = SyntaxTestStage()
        artifacts = {}

        # In a mode without a judge a syntax failure is still sent back to the generator,
        # but nothing judges the tree that finally runs.
        judge = (SemanticJudge(mode, model=payload.get('judge_model'),
                               reasoning_effort=payload.get('judge_reasoning_effort'),
                               use_ontology=use_ontology)
                 if mode.uses_judge else None)
        if judge is None:
            self.log.info('no judge in this mode')

        # --- The four things the loop needs ---------------------------------

        def attempt_folder(attempt):
            return f'attempts/{attempt["n"]:02d}'

        def generate(message, attempt):
            folder = attempt_folder(attempt)
            return generator.ask(message, scene, context,
                                 tag=f'{folder}/generation')

        def syntax_check(tree_xml, attempt):
            folder = attempt_folder(attempt)
            checks, tree, _ = tester.check(tree_xml, use_ontology=use_ontology)
            passed = tester.passed(checks)
            # Kept for the window, which lets you look at any attempt, not only the
            # accepted one.
            attempt['checks'] = checks
            attempt['tree'] = tree

            artifacts[f'attempt {attempt["n"]} tree'] = context.write_text(
                f'{folder}/tree.xml', tree_xml + '\n')
            context.write_json(f'{folder}/tester_report.json', {
                'passed': passed,
                'checks': [check.as_dict() for check in checks],
            })
            return passed, tree, checks

        def ask_judge(message, attempt, call):
            folder = attempt_folder(attempt)
            if call == 0:
                context.write_text(f'{folder}/judge_outline.txt', attempt['outline'])
            return judge.ask(message, scene, context,
                             tag=f'{folder}/judge/{call + 1:02d}')

        # --- Run it ---------------------------------------------------------

        def on_update(record, attempt):
            self._write_attempt_form(context, attempt, artifacts)
            payload['loop_record'] = record
            observer = payload.get('on_loop_update')
            if observer:
                observer(record, attempt)

        record = loop.run_generation_loop(
            command=command,
            generate=generate,
            syntax_check=syntax_check,
            judge=ask_judge if judge else None,
            extract_code=generator.extract_code,
            on_update=on_update)

        payload['loop_record'] = record
        payload['generator'] = generator.describe()
        payload['judge'] = judge.describe() if judge else None
        result = self._report(context, payload, record, artifacts)
        payload['loop_summary'] = loop_summary(record, payload)
        return result

    # --- Artifacts and the result ----------------------------------------

    @staticmethod
    def _write_attempt_form(context, attempt, artifacts):
        """Save an attempt's judgement form as soon as it exists."""
        if not attempt or attempt.get('judge_form') is None:
            return
        folder = f'attempts/{attempt["n"]:02d}'
        path = context.write_json(f'{folder}/judge_form.json', attempt['judge_form'])
        artifacts[f'attempt {attempt["n"]} judge form'] = path

    def _report(self, context, payload, record, artifacts):
        status = record['status']
        counts = record['counts']
        attempts = record['attempts']

        accepted = record['accepted_tree']
        if accepted is not None:
            last = attempts[-1]
            payload['tree'] = accepted
            payload['code'] = last['code']
            payload['answer'] = last['generator_reply']
            artifacts['behavior tree'] = context.write_text(
                'bt.xml', as_document(last['code'], payload))

        # What the window shows when no attempt is selected: the last tree that was
        # written, and the checks it got.
        for attempt in reversed(attempts):
            if attempt.get('code'):
                payload.setdefault('code', attempt['code'])
                payload['checks'] = attempt.get('checks', [])
                break
        else:
            payload['checks'] = []
            if attempts:
                payload['answer'] = attempts[-1].get('generator_reply')

        for attempt in attempts:
            self.log.info('attempt %d: %s%s%s', attempt['n'], attempt['kind'],
                          '' if attempt.get('syntax_passed') is None
                          else f', syntax {"passed" if attempt["syntax_passed"] else "failed"}',
                          '' if attempt.get('judge_form') is None
                          else f', judge {form_summary(attempt["judge_form"])}')

        if status == 'accepted':
            summary = (f'accepted after {len(attempts)} attempt'
                       f'{"s" if len(attempts) != 1 else ""}')
        elif status == 'no_judge':
            summary = 'tree built, not judged — no judge in this mode'
        else:
            summary = f'{status} — {STATUS_TEXT.get(status, "")}'

        detail = {
            'mode': payload['mode_title'],
            'ontology': 'with' if payload.get('ontology', True) else 'without',
            'creator prompt': payload['generator']['prompt'],
            'status': status,
            'attempts': len(attempts),
            'command sent': payload.get('generator_input'),
            **{key.replace('_', ' '): value for key, value in counts.items()},
            'generator': f'{payload["generator"]["model"]} '
                         f'(temperature {payload["generator"]["temperature"]})',
            'judge': (f'{payload["judge"]["model"]} '
                      f'(temperature {payload["judge"]["temperature"]}'
                      f'{", structured output" if payload["judge"]["structured_output"] else ""})'
                      if payload.get('judge') else 'none — this mode has no judge'),
        }
        for attempt in attempts:
            detail[f'attempt {attempt["n"]}'] = self._attempt_line(
                attempt, payload.get('judge') is not None)

        summary = f'{payload["mode_title"]}: {summary}'
        succeeded = status in SUCCESS
        return self.result(
            StageStatus.PASSED if succeeded else StageStatus.FAILED,
            summary=summary, detail=detail, artifacts=artifacts,
            error=None if succeeded else STATUS_TEXT.get(status, status))

    @staticmethod
    def _attempt_line(attempt, judged=True):
        if attempt['kind'] == 'no_code':
            return ('no code in the reply' if not judged
                    else 'no code in the reply, asked again')
        if attempt.get('syntax_passed') is False:
            return 'tree written, syntax check failed'
        if not judged:
            return 'tree written, syntax check passed, not judged'
        return f'tree written, syntax check passed, {form_summary(attempt.get("judge_form"))}'


def _moment(seconds):
    """A loop timestamp as a readable string, or None when it never happened."""
    if not seconds:
        return None
    return datetime.datetime.fromtimestamp(seconds).isoformat(timespec='milliseconds')


def loop_summary(record, payload):
    """The part of ``summary.json`` that describes the loop.

    ``ground_truth`` is left null on purpose: it is filled in by hand with "correct" or
    "faulty" until the simulation exists, and without it the judge cannot be evaluated.
    """
    if record is None:
        return None
    return {
        'status': record['status'],
        'counts': record['counts'],
        'mode': {'id': payload.get('mode'), 'title': payload.get('mode_title')},
        'ontology': payload.get('ontology', True),
        'models': {'generator': payload.get('generator'), 'judge': payload.get('judge')},
        'caps': {
            'syntax_failure_limit': config.SYNTAX_FAILURE_LIMIT,
            'judge_rejection_limit': config.JUDGE_REJECTION_LIMIT,
            'judge_format_retries': config.JUDGE_FORMAT_RETRIES,
        },
        'times': {
            't_command': _moment(payload.get('t_command')),
            't_first_valid_tree': _moment(record['times']['first_valid_tree']),
            't_accepted': _moment(record['times']['accepted']),
        },
        'attempts': [
            {
                'n': attempt['n'],
                'kind': attempt['kind'],
                'syntax_passed': attempt.get('syntax_passed'),
                'judge_form': attempt.get('judge_form'),
                'ground_truth': attempt.get('ground_truth'),
            }
            for attempt in record['attempts']
        ],
    }
