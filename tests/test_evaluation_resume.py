"""A resume may add rounds to a run, and nothing else."""

import argparse
import json

import pytest

from evaluation import jobs, store


def _run(tmp_path, rounds=1):
    """A results folder as store.create leaves it, without running anything."""
    folder = tmp_path / 'hard_x'
    store.create(folder, argparse.Namespace(set='hard', rounds=rounds, fake=True,
                                            max_calls=None))
    return folder


def _resume(folder, **given):
    args = {'set': None, 'rounds': None, 'fake': True, 'max_calls': None, **given}
    return store.open_for_resume(folder, argparse.Namespace(**args))


def test_a_resume_with_more_rounds_raises_the_rounds_and_the_job_count(tmp_path):
    folder = _run(tmp_path)
    settings = _resume(folder, rounds=2)
    assert settings['rounds'] == 2
    assert settings['jobs'] == 2 * len(jobs.SETS['hard']) * 12 == 864
    assert settings['resumes'][-1]['rounds'] == {'from': 1, 'to': 2}
    saved = json.loads((folder / 'settings.json').read_text(encoding='utf-8'))
    assert saved['rounds'] == 2 and saved['jobs'] == 864
    # A later resume without --rounds keeps the 2 rounds.
    assert _resume(folder)['rounds'] == 2


def test_a_resume_cannot_remove_rounds_or_change_the_set(tmp_path):
    folder = _run(tmp_path, rounds=2)
    with pytest.raises(store.StoreError, match='add rounds, not remove them'):
        _resume(folder, rounds=1)
    with pytest.raises(store.StoreError, match='--set hard'):
        _resume(folder, set='study')
    assert json.loads((folder / 'settings.json').read_text(encoding='utf-8'))['rounds'] == 2


def test_more_rounds_do_not_excuse_another_change(tmp_path, monkeypatch):
    folder = _run(tmp_path)
    monkeypatch.setattr(store.config, 'BT_GENERATION_MODEL', 'another-model')
    with pytest.raises(store.StoreError, match='model'):
        _resume(folder, rounds=2)
    assert json.loads((folder / 'settings.json').read_text(encoding='utf-8'))['rounds'] == 1


def test_a_resume_commits_once_as_resumed_and_then_only_the_new_rounds(tmp_path, monkeypatch):
    """The runner on the practice set with the fake API: round 1, then a resume to 2 rounds.
    The rounds that were complete before the resume are not committed again."""
    import sys
    from evaluation import run
    from modules import llm
    monkeypatch.setitem(sys.modules, 'openai', sys.modules.get('openai'))
    monkeypatch.setattr(llm, 'load_api_key', llm.load_api_key)   # install_fake replaces both
    monkeypatch.setattr(store, 'RESULTS_DIR', tmp_path)
    monkeypatch.setattr(store, 'require_committed_code', lambda: None)
    commits = []
    monkeypatch.setattr(store, 'finish_round',
                        lambda folder, name, number, settings: commits.append(f'round {number}'))
    real_resume = store.commit_resume
    monkeypatch.setattr(store, 'commit_resume', lambda folder, name, settings: commits.append(
        'resumed with %s rounds' % settings['resumes'][-1]['rounds']['to'])
        or real_resume(folder, name, settings))
    monkeypatch.setattr(run, 'say', lambda text: None)

    assert run.main(['--set', 'practice', '--rounds', '1', '--name', 'r', '--fake']) == 0
    assert run.main(['--name', 'r', '--resume', '--rounds', '2', '--fake']) == 0
    assert commits == ['round 1', 'resumed with 2 rounds', 'round 2']
    assert sum(1 for _ in (tmp_path / 'r' / 'jobs').rglob('job.json')) == 2 * 6 * 12


def test_the_resume_commit_says_resumed_and_the_new_number_of_rounds(tmp_path, monkeypatch):
    folder = _run(tmp_path)
    settings = _resume(folder, rounds=5)
    settings['fake'] = False
    messages = []
    monkeypatch.setattr(store, 'commit_results',
                        lambda results_dir, message: messages.append(message))
    store.commit_resume(folder, 'hard_x', settings)
    settings['resumes'][-1].pop('rounds')
    store.commit_resume(folder, 'hard_x', settings)
    assert messages == ['Results: hard_x, resumed with 5 rounds', 'Results: hard_x, resumed']
