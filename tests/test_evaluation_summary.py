"""The evaluation summary counts only what was run: a run that is not complete."""

from evaluation import summary

MODES = ('static_creator', 'static_creator_dynamic_judge')


def _job(mode, round_number, command, right_versions, version=None):
    results = [{'way': mode, 'version': v, 'change': '', 'attempt': 1, 'is_final': True,
                'tree_status': 'SUCCESS', 'table_right': v in right_versions,
                'outcome': 'right' if v in right_versions else 'goal_mismatch'}
               for v in range(1, 11)]
    return (f'jobs/{mode}/round_{round_number}/command_{command}', {
        'mode': mode, 'round': round_number, 'command': command, 'level': 'easy',
        'version': version, 'status': 'no_judge', 'results': results,
        'counts': {'generator_calls': 1, 'judge_calls': 0},
        'attempts': [{'kind': 'code'}],
        'llm_calls': [{'input_tokens': 100, 'cached_input_tokens': 0, 'output_tokens': 10,
                       'reasoning_tokens': 0, 'seconds': 1.0}]})


def test_a_run_with_one_of_five_rounds_counts_only_the_finished_round():
    # Round 1 of 5: command 1 right on all 10 versions, command 2 on 9 of them.
    settings = {'name': 'partial', 'set': 'study', 'rounds': 5, 'commands': ['1', '2'],
                'jobs': 2 * 5 * 12, 'model': 'gpt-6-luna', 'fake': False,
                'prices_per_million_tokens': {'gpt-6-luna': {'input': 0.1, 'cached_input': 0.01,
                                                             'output': 0.5}}}
    found = [_job(mode, 1, '1', range(1, 11)) for mode in MODES]
    found += [_job(mode, 1, '2', range(2, 11)) for mode in MODES]
    m = summary.metrics(settings, found)
    for mode in MODES:
        assert m['main'][mode]['right_on_all_10'] == 0.5          # 1 of 2, not 1 of 10
        assert m['main'][mode]['success_rate'] == 19 / 20
        assert m['main'][mode]['waiting_seconds_for_10_tables'] == 1.0
        assert m['main'][mode]['spread'] is None
    text = summary.markdown(settings, found, m)
    assert text.splitlines()[0] == 'Not complete: 4 of 120 jobs'
    assert '| Right on all 10 versions | 50.0% | 50.0% |' in text
